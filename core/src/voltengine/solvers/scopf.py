"""Security-constrained OPF (D6) — preventive iterative screening method
and DC-linearised LP formulation.

Method (screening-grade, not a full simultaneous SCOPF):
1. Solve base-case OPF (:func:`voltengine.solvers.opf.run_opf`).
2. Apply the dispatch and screen all N-1 contingencies with AC load flow.
3. For the worst violated contingency, compute a corrective redispatch:
   shift active power between controllable generators from the bus with
   the highest PTDF for the overloaded branch to the bus with the lowest
   (counterflow), respecting nameplate limits. Repeat (re-screening)
   until secure or the iteration/edge budget is exhausted.
4. Optionally screen N-1-1 pairs (worst single contingencies × second
   outages, capped) on the corrected dispatch — screening only.

Infeasible contingencies caused by topology (islanding) cannot be fixed
by redispatch and are reported as such.

LP formulation (method="lp-dc"):
- Variables: preventive base-case dispatch + per-contingency corrective
  redispatch (delta from base) + optional load-shed slack.
- Constraints: DC power balance via PTDF (from dc_load_flow), branch
  limits in base case and post-contingency with corrective action,
  generator Pmin/Pmax.
- Objective: generation cost (existing cost fields) + shed penalty.
- Returns same top-level shape as run_scopf plus method="lp-dc",
  solver status, shed amounts.
"""

from __future__ import annotations

import copy
from typing import Any

import numpy as np
from scipy.optimize import linprog

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.bus_fusion import (
    NO_SUPPLY,
    isolated_buses,
    live_network,
    name_some,
    no_supply_message,
    supply_buses,
    switch_off_dead_parts,
)
from voltengine.solvers.contingency import (
    BRANCH_NAMES,
    _get_element,
    _some,
    _summarize_results,
    outage_grid,
    run_contingencies,
    screening_gaps,
    slack_excess,
    slack_rating_messages,
)
from voltengine.solvers.dc_load_flow import _three_winding_links, build_dc_network, _reduced_inverse
from voltengine.solvers.motor_loads import motors_as_loads
from voltengine.solvers.opf import mw_limit_messages, priced_storage_ids, run_opf
from voltengine.solvers.sensitivities import flow_sensitivities
from voltengine.solvers.studies import run_load_flow

# Messages show one decimal, so a branch counts as overloaded from the first value shown as 100.1 %.
OVERLOAD_PERCENT = 100.05


def _apply_dispatch(grid: VoltGrid, dispatch_mw: dict[str, float]) -> VoltGrid:
    clone = VoltGrid.model_validate(copy.deepcopy(grid.model_dump(mode="json")))
    for gen in clone.generators:
        if gen.id in dispatch_mw and not gen.slack:
            gen.p_mw = max(0.0, float(dispatch_mw[gen.id]))
    for sg in clone.static_generators:
        if sg.id in dispatch_mw:
            sg.p_mw = max(0.0, float(dispatch_mw[sg.id]))
            sg.q_mvar *= sg.scaling
            sg.scaling = 1.0
    return clone


def _limits(grid: VoltGrid) -> dict[str, tuple[float, float]]:
    """(min_p_mw, max_p_mw) per controllable generator element id."""
    out: dict[str, tuple[float, float]] = {}
    for gen in grid.generators:
        if gen.in_service and not gen.slack:
            out[gen.id] = (0.0, gen.mw_limit())
    for sg in grid.static_generators:
        if sg.in_service:
            out[sg.id] = (0.0, float(sg.p_mw) * float(sg.scaling))
    return out


def _curtailment_messages(grid: VoltGrid, dispatch_mw: dict[str, float]) -> list[str]:
    """Report each in-service static generator curtailed below its present output."""
    msgs: list[str] = []
    for sg in grid.static_generators:
        if not sg.in_service or sg.id not in dispatch_mw:
            continue
        available = float(sg.p_mw) * float(sg.scaling)
        dispatched = float(dispatch_mw[sg.id])
        curtailed = available - dispatched
        if curtailed > 1e-3:
            msgs.append(
                f"{sg.id} is curtailed by {curtailed:.1f} MW "
                f"(from {available:.1f} MW to {dispatched:.1f} MW)."
            )
    return msgs


def _bus_of(grid: VoltGrid, element_id: str) -> str | None:
    for gen in (*grid.generators, *grid.static_generators):
        if gen.id == element_id:
            return gen.bus
    return None


def _worst_violation(screen: dict) -> dict | None:
    worst = None
    for case in screen.get("contingencies", []):
        if not case.get("converged") or case.get("isolated_buses"):
            continue  # topology-infeasible: redispatch cannot fix
        # The DC model has no sensitivity for three-winding units, so no redispatch for them.
        by_kind = case.get("max_loading_by_kind", {})
        score = max(by_kind.get("line", 0.0), by_kind.get("transformer", 0.0))
        if score > OVERLOAD_PERCENT and (worst is None or score > worst[0]):
            worst = (score, case)
    return worst[1] if worst else None


def _overloaded_branch(grid: VoltGrid, case: dict) -> tuple[str, float, float, float] | None:
    """(branch_id, flow_mva, limit_mva, flow_sign) for the most overloaded branch."""
    outage = outage_grid(grid, case["kind"], case["element_id"])
    results = run_load_flow(outage)
    if not results.converged:
        return None
    best: tuple[float, str, float, float, float] | None = None
    rows = {**results.lines, **results.transformers}
    for branch_id, row in rows.items():
        if row.loading_percent is None or row.loading_percent <= OVERLOAD_PERCENT:
            continue
        flow = (row.p_from_mw**2 + row.q_from_mvar**2) ** 0.5
        limit = flow * 100.0 / row.loading_percent if row.loading_percent > 0 else flow
        sign = 1.0 if row.p_from_mw >= 0 else -1.0
        if best is None or row.loading_percent > best[0]:
            best = (row.loading_percent, branch_id, flow, limit, sign)
    if best is None:
        return None
    return best[1], best[2], best[3], best[4]


def _corrective_shift(
    contingency_grid: VoltGrid, branch_id: str, flow_sign: float, excess_mva: float,
    full_step: bool = False,
) -> dict[str, float]:
    """PTDF counterflow shift (MW) relieving *branch_id* by ~*excess_mva*.

    Sensitivities are computed on the contingency network itself (outaged
    element removed). Effect on flow magnitude per MW at a bus is
    ``flow_sign * PTDF[bus]``: increase generation where it is negative,
    decrease where positive. Single-generator moves are allowed (the
    slack picks up the balance in the re-solve).
    """
    ptdf = flow_sensitivities(contingency_grid)["ptdf"].get(branch_id)
    if not ptdf:
        return {}
    gen_ids = {g.id for g in contingency_grid.generators}
    ups: list[tuple[float, str, float]] = []
    downs: list[tuple[float, str, float]] = []
    for gen_id, (p_min, p_max) in _limits(contingency_grid).items():
        bus = _bus_of(contingency_grid, gen_id)
        if bus is None or bus not in ptdf:
            continue
        el = _get_element(
            contingency_grid,
            "generator" if gen_id in gen_ids else "static_generator",
            gen_id,
        )
        p_now = float(el.p_mw) * float(getattr(el, "scaling", 1.0))
        eff = flow_sign * ptdf[bus]
        if eff < -1e-9:
            ups.append((eff, gen_id, p_max - p_now))
        elif eff > 1e-9:
            downs.append((eff, gen_id, p_now - p_min))
    ups = [u for u in ups if u[2] > 1e-9]
    downs = [d for d in downs if d[2] > 1e-9]
    if not ups and not downs:
        return {}
    # Damped move normally: full-excess shifts overshoot when several
    # contingencies interact (relieving one outage can overload another),
    # letting the screening loop converge to a balanced preventive dispatch.
    # Near the limit (small excess) take the full step to avoid asymptotic
    # creep around 100% loading.
    damp = 1.0 if full_step else 0.7
    shift: dict[str, float] = {}
    if ups and downs:
        eff_d, gid_d, avail_d = max(downs)
        eff_u, gid_u, avail_u = min(ups)
        spread = eff_d - eff_u
        if spread <= 1e-9:
            return {}
        move = damp * min(excess_mva / spread, avail_d, avail_u)
        if move > 1e-9:
            shift[gid_d] = -move
            shift[gid_u] = move
    elif ups:
        eff_u, gid_u, avail_u = min(ups)
        move = damp * min(excess_mva / abs(eff_u), avail_u)
        if move > 1e-9:
            shift[gid_u] = move
    else:
        eff_d, gid_d, avail_d = max(downs)
        move = damp * min(excess_mva / eff_d, avail_d)
        if move > 1e-9:
            shift[gid_d] = -move
    return shift


def _compensating_gen(grid: VoltGrid, exclude: set[str], imbalance: float) -> tuple[str, float] | None:
    """(generator id, max offset MW) to counteract *imbalance* (largest headroom)."""
    gen_ids = {g.id for g in grid.generators}
    best: tuple[float, str] | None = None
    for gen_id, (p_min, p_max) in _limits(grid).items():
        if gen_id in exclude:
            continue
        el = _get_element(
            grid, "generator" if gen_id in gen_ids else "static_generator", gen_id
        )
        p_now = float(el.p_mw) * float(getattr(el, "scaling", 1.0))
        headroom = (p_now - p_min) if imbalance > 0 else (p_max - p_now)
        if headroom > 1e-9 and (best is None or headroom > best[0]):
            best = (headroom, gen_id)
    return (best[1], best[0]) if best else None


def _slack_range_shift(
    grid: VoltGrid, limits: dict[str, tuple[float, float]], screen: dict
) -> dict[str, float] | None:
    """Smallest change of dispatch (MW) that keeps the slack generator from 0 to its rating.

    Counts MW only: the slack generator takes over what the units still in service change.
    Empty when no change does it for the base case and every outage together, None when
    several sources share the balance, so that this sum does not apply.
    """
    slack = [g for g in grid.generators if g.in_service and g.slack]
    if len(slack) != 1 or any(e.in_service for e in grid.external_grids):
        return None
    sid, rating = slack[0].id, slack[0].mw_limit()
    gen_ids = {g.id for g in grid.generators}
    units = list(limits)
    if not units:
        return {}
    a_ub, b_ub = [], []
    for case in (screen["base"], *screen["contingencies"]):
        out = case.get("slack_generators", {}).get(sid)
        if out is None:
            continue
        cut = set(case.get("isolated_buses", ()))
        row = np.array(
            [float(u != case.get("element_id") and _bus_of(grid, u) not in cut) for u in units]
        )
        if not row.any():
            continue
        a_ub += [np.concatenate((row, -row)), np.concatenate((-row, row))]
        b_ub += [out["p_mw"], rating - out["p_mw"]]
    if not a_ub:
        return {}
    up, down, weight = [], [], []
    for u in units:
        el = _get_element(grid, "generator" if u in gen_ids else "static_generator", u)
        p_now = float(el.p_mw) * float(getattr(el, "scaling", 1.0))
        up.append((0.0, max(limits[u][1] - p_now, 0.0)))
        down.append((0.0, max(p_now - limits[u][0], 0.0)))
        weight.append(1.0 if u in gen_ids else 10.0)  # Curtail sun and wind last.
    res = linprog(weight * 2, A_ub=np.array(a_ub), b_ub=b_ub, bounds=up + down, method="highs")
    if not res.success:
        return {}
    change = res.x[: len(units)] - res.x[len(units):]
    return {u: float(d) for u, d in zip(units, change) if abs(d) > 1e-6}


def _screen_rank(screen: dict) -> tuple[int, int, float]:
    """Cases without a result, cases with an overload, largest slack excess: lower is better."""
    cases = [screen["base"], *screen["contingencies"]]
    return (
        sum(not c["converged"] for c in cases),
        sum(c["max_loading_percent"] > OVERLOAD_PERCENT for c in cases),
        max((found[0] for c in cases if (found := slack_excess(c))), default=0.0),
    )


def _insecure_reasons(screen: dict) -> list[str]:
    """Why the network is not secure; empty when every case was checked and is within its limits."""
    base, cases = screen["base"], screen["contingencies"]
    reasons = screening_gaps(
        base, cases, screen.get("cases_left_out", 0), screen.get("max_cases")
    )
    if base["max_loading_percent"] > OVERLOAD_PERCENT:
        reasons.append(f"{_loaded(base)} in the base case.")
    over = [c for c in cases if c["max_loading_percent"] > OVERLOAD_PERCENT]
    if over:
        worst = max(over, key=lambda c: c["max_loading_percent"])
        reasons.append(
            f"{_loaded(worst)} after the outage of {worst['element_id']}; "
            f"{len(over)} outage(s) overload something."
        )
    return reasons + slack_rating_messages(base, cases)


def _loaded(summary: dict) -> str:
    name = BRANCH_NAMES[summary["max_loading_kind"]]
    return f"{name} {summary['max_loading_element']} is loaded to {summary['max_loading_percent']:.1f} %"


def _cut_off_note(cases: list[dict]) -> list[str]:
    cut = [
        c["element_id"]
        for c in cases
        if c.get("isolated_buses") and (c.get("converged") or c.get("no_supply_left"))
    ]
    if not cut:
        return []
    return [f"Outages that cut buses off from every supply, not counted as insecure: {_some(cut)}."]


def _voltage_note(cases: list[dict]) -> list[str]:
    converged = [c for c in cases if c.get("converged")]
    if not converged:
        return []
    lowest = min(converged, key=lambda c: c.get("min_vm_pu", float("inf")))
    return [
        f"Secure refers to loading only; the lowest voltage after an outage is "
        f"{lowest['min_vm_pu']:.3f} pu (outage of {lowest['element_id']})."
    ]


def _connected_components(grid: VoltGrid, net) -> list[list[str]]:
    """Connected bus groups in DC network *net* (including three-winding links)."""
    adj: dict[str, list[str]] = {bid: [] for bid in net.bus_ids}
    for br in net.branches:
        adj[br.from_bus].append(br.to_bus)
        adj[br.to_bus].append(br.from_bus)
    for a, b, _ in _three_winding_links(grid):
        if a in adj and b in adj:
            adj[a].append(b)
            adj[b].append(a)
    seen: set[str] = set()
    comps: list[list[str]] = []
    for bid in net.bus_ids:
        if bid in seen:
            continue
        comp: list[str] = []
        stack = [bid]
        seen.add(bid)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nxt in adj[cur]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        comps.append(comp)
    return comps


def _branch_limit_pu(grid: VoltGrid, element_id: str, base_mva: float) -> float | None:
    """Thermal limit in pu on *base_mva* for a line or two-winding transformer."""
    for line in grid.lines:
        if line.id == element_id:
            vn_kv = next(b.vn_kv for b in grid.buses if b.id == line.from_bus)
            return float(line.max_i_ka * max(line.parallel, 1) * vn_kv * np.sqrt(3.0) / base_mva)
    for trafo in grid.transformers:
        if trafo.id == element_id:
            return float(trafo.sn_mva * max(trafo.parallel, 1) / base_mva)
    return None


def _lp_unit_cost(
    gid: str, idx: int, is_sgen: bool, costs: dict[str, Any]
) -> tuple[float, float]:
    """(objective cost, total_cost_per_hour price) for a generator or static generator."""
    if is_sgen:
        # A price for solar in the table "generators" was always read here, so it still counts.
        for table in (costs.get("static_generators", {}), costs.get("generators", {})):
            if gid in table:
                price = float(table[gid])
                return price, price
        return -1e-3, 0.0
    gen_costs = costs.get("generators", {})
    price = float(gen_costs.get(gid, 10.0 + idx * 10.0))
    return price, price


def _strip_storage_costs(grid: VoltGrid, costs: dict[str, Any] | None) -> dict[str, Any] | None:
    if not costs or not grid.storages:
        return costs
    storage_ids = {st.id for st in grid.storages}
    cleaned = dict(costs)
    for key in ("storages", "storage", "static_generators", "generators"):
        table = cleaned.get(key)
        if isinstance(table, dict):
            kept = {k: v for k, v in table.items() if k not in storage_ids}
            if kept:
                cleaned[key] = kept
            else:
                cleaned.pop(key, None)
    return cleaned or None


def _build_lp_scopf(
    grid: VoltGrid,
    costs: dict[str, Any] | None,
    rules: dict | None,
    max_cases: int,
    shed_penalty: float = 1e6,
) -> tuple[
    np.ndarray,  # c (objective)
    np.ndarray,  # A_ub
    np.ndarray,  # b_ub
    np.ndarray,  # A_eq
    np.ndarray,  # b_eq
    list[tuple[float | None, float | None]],  # bounds
    list[str],  # var_names
    list[dict],  # contingency_infos
    dict,  # base_network
    list[str],  # outages the LP cannot handle: they cut off buses or do not converge
    int,  # outages beyond max_cases
    list[str],  # supplying external-grid buses
    dict[str, Any],  # variable offsets & slack metadata
]:
    """Build the LP matrices for DC SCOPF.

    Variables (in order):
    - Base dispatch for each controllable generator (preventive): P_g0
    - For each contingency k:
      - Corrective redispatch for each controllable generator: dP_gk
    - For each contingency k:
      - Load shed at each load bus: shed_k (bounded by bus load)
    - Base external-grid balance per supplying grid bus: P_grid0
    - For each contingency k:
      - External-grid balance per supplying grid bus: P_grid_k
    - Base balance per in-service slack generator: P_slack0
    - For each contingency k:
      - Balance per in-service slack generator: P_slack_k
    - Auxiliary |dP| and (when no costs are given) |P0 - P_now| variables.
    """
    base_net = build_dc_network(grid)
    if len(base_net.slack_indices) > 1:
        raise ValueError(
            "The network has separate parts, each with its own supply. "
            "Run the study on one part at a time."
        )
    bus_index = {bid: i for i, bid in enumerate(base_net.bus_ids)}
    base_mva = base_net.base_mva

    gen_limits = _limits(grid)
    gen_ids = list(gen_limits.keys())
    n_gen = len(gen_ids)
    gen_bus = {gid: _bus_of(grid, gid) for gid in gen_ids}
    gen_set = {g.id for g in grid.generators}
    p_now_pu: dict[str, float] = {}
    for gid in gen_ids:
        el = _get_element(grid, "generator" if gid in gen_set else "static_generator", gid)
        p_now_pu[gid] = float(el.p_mw) * float(getattr(el, "scaling", 1.0)) / base_mva

    grid_buses = list(
        dict.fromkeys(
            eg.bus for eg in grid.external_grids if eg.in_service and eg.bus in bus_index
        )
    )
    n_grid = len(grid_buses)
    slack_gens = [
        g for g in grid.generators if g.in_service and g.slack and g.bus in bus_index
    ]
    n_slack = len(slack_gens)

    screen = run_contingencies(grid, rules=rules, max_cases=max_cases)
    contingencies = []
    unsolvable = []
    cut_off_cases = []
    for case in screen.get("contingencies", []):
        if not case.get("converged") or case.get("isolated_buses"):
            unsolvable.append(case["element_id"])
            cut_off_cases.append(case)
            continue
        contingencies.append(case)
    n_cont = len(contingencies)

    cont_networks = []
    for case in contingencies:
        og = outage_grid(grid, case["kind"], case["element_id"])
        net = build_dc_network(og)
        c_idx = {bid: idx for idx, bid in enumerate(net.bus_ids)}
        X = _reduced_inverse(net)
        ptdf = {}
        for br in net.branches:
            i, j = c_idx.get(br.from_bus), c_idx.get(br.to_bus)
            if i is None or j is None:
                continue
            row = (X[i, :] - X[j, :]) / br.x_pu
            ptdf[br.element_id] = {bid: float(row[c_idx[bid]]) for bid in net.bus_ids}
        cont_networks.append({
            "case": case,
            "og": og,
            "network": net,
            "bus_index": c_idx,
            "ptdf": ptdf,
        })

    base_branches = base_net.branches

    bus_load_mw: dict[str, float] = {}
    load_buses: list[str] = []
    for load in grid.loads:
        if load.in_service and load.bus in bus_index:
            bus_load_mw[load.bus] = bus_load_mw.get(load.bus, 0.0) + float(load.p_mw) * float(load.scaling)
            if load.bus not in load_buses:
                load_buses.append(load.bus)
    n_load = len(load_buses)

    use_costs = bool(costs)

    # --- Variable indexing ---
    off_dp = n_gen
    off_shed = off_dp + n_cont * n_gen
    off_g0 = off_shed + n_cont * n_load
    off_gk = off_g0 + n_grid
    off_s0 = off_gk + n_cont * n_grid
    off_sk = off_s0 + n_slack
    off_dp_abs = off_sk + n_cont * n_slack
    off_dev = off_dp_abs + 2 * n_cont * n_gen
    off_gin = off_dev + (2 * n_gen if not use_costs else 0)
    n_vars = off_gin + (2 * n_grid if use_costs else 0)

    var_names: list[str] = []
    for gid in gen_ids:
        var_names.append(f"P0_{gid}")
    for k in range(n_cont):
        for gid in gen_ids:
            var_names.append(f"dP{k}_{gid}")
    for k in range(n_cont):
        for lb in load_buses:
            var_names.append(f"shed{k}_{lb}")
    for gb in grid_buses:
        var_names.append(f"Pgrid0_{gb}")
    for k in range(n_cont):
        for gb in grid_buses:
            var_names.append(f"Pgrid{k}_{gb}")
    for sg in slack_gens:
        var_names.append(f"Pslack0_{sg.id}")
    for k in range(n_cont):
        for sg in slack_gens:
            var_names.append(f"Pslack{k}_{sg.id}")
    for k in range(n_cont):
        for gid in gen_ids:
            var_names.extend((f"dP{k}_{gid}_pos", f"dP{k}_{gid}_neg"))
    if not use_costs:
        for gid in gen_ids:
            var_names.extend((f"dev_{gid}_pos", f"dev_{gid}_neg"))
    else:
        for gb in grid_buses:
            var_names.extend((f"Pgrid0_{gb}_in", f"Pgrid0_{gb}_out"))

    c = np.zeros(n_vars)
    bounds: list[tuple[float | None, float | None]] = []
    for gid in gen_ids:
        p_min, p_max = gen_limits[gid]
        bounds.append((p_min / base_mva, p_max / base_mva))
    for k in range(n_cont):
        for gid in gen_ids:
            sn = gen_limits[gid][1]
            bounds.append((-sn / base_mva, sn / base_mva))
    for k in range(n_cont):
        for lb in load_buses:
            cap_pu = max(0.0, bus_load_mw.get(lb, 0.0)) / base_mva
            bounds.append((0.0, cap_pu))
    for _ in range(n_grid + n_cont * n_grid):
        bounds.append((None, None))
    for sg in slack_gens:
        bounds.append((0.0, sg.mw_limit() / base_mva))
    for k, case in enumerate(contingencies):
        outaged_id = case["element_id"] if case["kind"] in ("generator", "static_generator") else None
        for sg in slack_gens:
            if sg.id == outaged_id:
                bounds.append((0.0, 0.0))
            else:
                bounds.append((0.0, sg.mw_limit() / base_mva))
    for _ in range(2 * n_cont * n_gen):
        bounds.append((0.0, None))
    if not use_costs:
        for _ in range(2 * n_gen):
            bounds.append((0.0, None))
    else:
        for _ in range(2 * n_grid):
            bounds.append((0.0, None))

    ext_grid_cost = float(costs.get("ext_grid", 50.0)) if use_costs else 0.0
    gen_costs = costs.get("generators", {}) if use_costs else {}
    if use_costs:
        for i, gid in enumerate(gen_ids):
            c[i] = _lp_unit_cost(gid, i, gid not in gen_set, costs)[0]
        for g_idx in range(n_grid):
            c[off_gin + 2 * g_idx] = max(ext_grid_cost, 1e-6)
            c[off_gin + 2 * g_idx + 1] = 1e-6
        for m, sg in enumerate(slack_gens):
            c[off_s0 + m] = float(gen_costs.get(sg.id, ext_grid_cost))
    else:
        for i in range(n_gen):
            c[off_dev + 2 * i] = 1.0
            c[off_dev + 2 * i + 1] = 1.0
    # Preventive-first: penalise post-outage |dP| above base-dispatch costs (except the outaged unit itself).
    base_costs = [abs(x) for x in c[:n_gen]]
    if use_costs and n_grid:
        base_costs.append(abs(ext_grid_cost))
    if use_costs and n_slack:
        base_costs.extend(abs(float(c[off_s0 + m])) for m in range(n_slack))
    dp_weight = min(shed_penalty * 0.1, 1e3 * max([1.0, *base_costs]))
    for k, case in enumerate(contingencies):
        outaged_id = case["element_id"] if case["kind"] in ("generator", "static_generator") else None
        for i, gid in enumerate(gen_ids):
            w = 0.0 if gid == outaged_id else dp_weight
            pos_idx = off_dp_abs + 2 * (k * n_gen + i)
            c[pos_idx] = w
            c[pos_idx + 1] = w
    for idx in range(off_shed, off_shed + n_cont * n_load):
        c[idx] = shed_penalty

    A_eq_list = []
    b_eq_list = []
    A_ub_list = []
    b_ub_list = []

    if not use_costs:
        for i, gid in enumerate(gen_ids):
            row = np.zeros(n_vars)
            row[i] = 1.0
            row[off_dev + 2 * i] = -1.0
            row[off_dev + 2 * i + 1] = 1.0
            A_eq_list.append(row)
            b_eq_list.append(p_now_pu[gid])
    else:
        for g_idx in range(n_grid):
            row = np.zeros(n_vars)
            row[off_g0 + g_idx] = 1.0
            row[off_gin + 2 * g_idx] = -1.0
            row[off_gin + 2 * g_idx + 1] = 1.0
            A_eq_list.append(row)
            b_eq_list.append(0.0)

    for k in range(n_cont):
        for i in range(n_gen):
            row = np.zeros(n_vars)
            row[off_dp + k * n_gen + i] = 1.0
            pos_idx = off_dp_abs + 2 * (k * n_gen + i)
            row[pos_idx] = -1.0
            row[pos_idx + 1] = 1.0
            A_eq_list.append(row)
            b_eq_list.append(0.0)

    # 1. Base case power balance (one connected part)
    fixed_inj = base_net.injections_pu.copy()
    for gid in gen_ids:
        bus = gen_bus[gid]
        if bus in bus_index:
            fixed_inj[bus_index[bus]] -= p_now_pu[gid]
    for sg in slack_gens:
        fixed_inj[bus_index[sg.bus]] -= float(sg.p_mw) / base_mva

    row = np.zeros(n_vars)
    for i in range(n_gen):
        row[i] = 1.0
    for g_idx in range(n_grid):
        row[off_g0 + g_idx] = 1.0
    for m in range(n_slack):
        row[off_s0 + m] = 1.0
    A_eq_list.append(row)
    b_eq_list.append(-float(fixed_inj.sum()))

    # 2. Base case branch flow limits
    base_X = _reduced_inverse(base_net)
    base_ptdf = {}
    for br in base_branches:
        i, j = bus_index[br.from_bus], bus_index[br.to_bus]
        ptdf_row = (base_X[i, :] - base_X[j, :]) / br.x_pu
        base_ptdf[br.element_id] = {bid: float(ptdf_row[bus_index[bid]]) for bid in base_net.bus_ids}

    for br in base_branches:
        limit_pu = _branch_limit_pu(grid, br.element_id, base_mva)
        if limit_pu is None:
            continue
        ptdf_map = base_ptdf[br.element_id]
        fixed_flow = sum(ptdf_map[bid] * fixed_inj[bus_index[bid]] for bid in base_net.bus_ids)

        row_pos = np.zeros(n_vars)
        row_neg = np.zeros(n_vars)
        for i, gid in enumerate(gen_ids):
            bus = gen_bus[gid]
            if bus in ptdf_map:
                val = ptdf_map[bus]
                row_pos[i] += val
                row_neg[i] -= val
        for g_idx, gb in enumerate(grid_buses):
            if gb in ptdf_map:
                val = ptdf_map[gb]
                row_pos[off_g0 + g_idx] += val
                row_neg[off_g0 + g_idx] -= val
        for m, sg in enumerate(slack_gens):
            if sg.bus in ptdf_map:
                val = ptdf_map[sg.bus]
                row_pos[off_s0 + m] += val
                row_neg[off_s0 + m] -= val
        A_ub_list.append(row_pos)
        b_ub_list.append(limit_pu - fixed_flow)
        A_ub_list.append(row_neg)
        b_ub_list.append(limit_pu + fixed_flow)

    # 3. Contingencies
    for k, cnet in enumerate(cont_networks):
        net = cnet["network"]
        og = cnet["og"]
        c_idx = cnet["bus_index"]
        ptdf = cnet["ptdf"]
        case = cnet["case"]
        outaged_gen_id = (
            case["element_id"] if case["kind"] in ("generator", "static_generator") else None
        )

        fixed_inj_cont = net.injections_pu.copy()
        for gid in gen_ids:
            if gid == outaged_gen_id:
                continue  # Already out of service in og, not in net.injections_pu.
            bus = gen_bus[gid]
            if bus in c_idx:
                fixed_inj_cont[c_idx[bus]] -= p_now_pu[gid]
        for sg in slack_gens:
            if sg.id == outaged_gen_id:
                continue
            if sg.bus in c_idx:
                fixed_inj_cont[c_idx[sg.bus]] -= float(sg.p_mw) / base_mva

        # Power balance per connected component (an island without a grid keeps its own balance).
        for comp in _connected_components(og, net):
            comp_set = set(comp)
            row = np.zeros(n_vars)
            for i, gid in enumerate(gen_ids):
                if gen_bus[gid] in comp_set:
                    row[i] = 1.0
                    row[off_dp + k * n_gen + i] = 1.0
            for g_idx, gb in enumerate(grid_buses):
                if gb in comp_set:
                    row[off_gk + k * n_grid + g_idx] = 1.0
            for m, sg in enumerate(slack_gens):
                if sg.bus in comp_set:
                    row[off_sk + k * n_slack + m] = 1.0
            for lb_idx, lb in enumerate(load_buses):
                if lb in comp_set:
                    row[off_shed + k * n_load + lb_idx] = 1.0
            A_eq_list.append(row)
            b_eq_list.append(-float(sum(fixed_inj_cont[c_idx[b]] for b in comp)))

        # Generator limits (outaged generator has zero power).
        for i, gid in enumerate(gen_ids):
            dp_idx = off_dp + k * n_gen + i
            if gid == outaged_gen_id:
                row = np.zeros(n_vars)
                row[i] = 1.0
                row[dp_idx] = 1.0
                A_eq_list.append(row)
                b_eq_list.append(0.0)
                continue
            p_min, p_max = gen_limits[gid]
            row_min = np.zeros(n_vars)
            row_min[i] = -1.0
            row_min[dp_idx] = -1.0
            A_ub_list.append(row_min)
            b_ub_list.append(-p_min / base_mva)
            row_max = np.zeros(n_vars)
            row_max[i] = 1.0
            row_max[dp_idx] = 1.0
            A_ub_list.append(row_max)
            b_ub_list.append(p_max / base_mva)

        # Branch flow limits for contingency
        for br in net.branches:
            limit_pu = _branch_limit_pu(grid, br.element_id, base_mva)
            if limit_pu is None:
                continue
            ptdf_map = ptdf.get(br.element_id, {})
            fixed_flow = sum(ptdf_map.get(bid, 0.0) * fixed_inj_cont[c_idx[bid]] for bid in net.bus_ids)

            row_pos = np.zeros(n_vars)
            row_neg = np.zeros(n_vars)
            for i, gid in enumerate(gen_ids):
                bus = gen_bus[gid]
                if bus in ptdf_map:
                    val = ptdf_map[bus]
                    dp_idx = off_dp + k * n_gen + i
                    row_pos[i] += val
                    row_pos[dp_idx] += val
                    row_neg[i] -= val
                    row_neg[dp_idx] -= val
            for g_idx, gb in enumerate(grid_buses):
                if gb in ptdf_map:
                    val = ptdf_map[gb]
                    gk_idx = off_gk + k * n_grid + g_idx
                    row_pos[gk_idx] += val
                    row_neg[gk_idx] -= val
            for m, sg in enumerate(slack_gens):
                if sg.bus in ptdf_map:
                    val = ptdf_map[sg.bus]
                    sk_idx = off_sk + k * n_slack + m
                    row_pos[sk_idx] += val
                    row_neg[sk_idx] -= val
            for lb_idx, lb in enumerate(load_buses):
                if lb in ptdf_map:
                    val = ptdf_map[lb]
                    shed_idx = off_shed + k * n_load + lb_idx
                    row_pos[shed_idx] += val
                    row_neg[shed_idx] -= val

            A_ub_list.append(row_pos)
            b_ub_list.append(limit_pu - fixed_flow)
            A_ub_list.append(row_neg)
            b_ub_list.append(limit_pu + fixed_flow)

    # 4. Outages that cut buses off: the slack generator must hold the rest in its range, without
    # any corrective action. Only the balance is needed here, and only when it carries it alone.
    n_cut_rows = 0
    if n_slack == 1 and n_grid == 0:
        for case in cut_off_cases:
            if slack_gens[0].id not in case.get("slack_generators", {}):
                continue
            cut = set(case["isolated_buses"])
            row = np.zeros(n_vars)
            for i, gid in enumerate(gen_ids):
                if gid != case["element_id"] and gen_bus[gid] not in cut:
                    row[i] = 1.0
            if not row.any():
                continue
            rest = -float(sum(fixed_inj[i] for b, i in bus_index.items() if b not in cut))
            A_ub_list += [row, -row]
            b_ub_list += [rest, slack_gens[0].mw_limit() / base_mva - rest]
            n_cut_rows += 2

    A_eq = np.array(A_eq_list) if A_eq_list else np.zeros((0, n_vars))
    b_eq = np.array(b_eq_list)
    A_ub = np.array(A_ub_list) if A_ub_list else np.zeros((0, n_vars))
    b_ub = np.array(b_ub_list)

    meta = {
        "off_shed": off_shed,
        "off_g0": off_g0,
        "off_s0": off_s0,
        "n_cut_rows": n_cut_rows,
        "slack_ids": [sg.id for sg in slack_gens],
    }
    return (
        c, A_ub, b_ub, A_eq, b_eq, bounds, var_names, contingencies, base_net,
        unsolvable, screen["cases_left_out"], grid_buses, meta,
    )


def run_scopf_lp(
    grid: VoltGrid,
    costs: dict[str, Any] | None = None,
    rules: dict | None = None,
    max_cases: int = 100,
    shed_penalty: float = 1e6,
) -> dict:
    """DC-linearised SCOPF using scipy.optimize.linprog (HiGHS).

    Returns same top-level shape as run_scopf plus:
    - method: "lp-dc"
    - solver_status: linprog result status/message
    - load_shed_mw: {contingency_element_id: {bus_id: mw}}
    """
    if storage_ids := priced_storage_ids(grid, costs):
        msg = (
            f"The linear security study cannot use a price for storage: {name_some(grid, storage_ids)}. "
            "It keeps storage at the power entered. Remove the price to run the study."
        )
        return {
            "study": "scopf",
            "secure": False,
            "base_opf": {"optimal": False, "messages": [msg]},
            "dispatch_mw": {},
            "iterations": [],
            "messages": [msg],
            "method": "lp-dc",
        }
    if not supply_buses(grid):
        return {
            "study": "scopf",
            "secure": False,
            "base_opf": {"optimal": False, "messages": [NO_SUPPLY]},
            "dispatch_mw": {},
            "iterations": [],
            "messages": [NO_SUPPLY],
            "method": "lp-dc",
        }
    part = live_network(motors_as_loads(grid), models_three_winding=True)
    grid = part.grid
    messages: list[str] = list(part.messages) + mw_limit_messages(grid)

    try:
        (c, A_ub, b_ub, A_eq, b_eq, bounds, var_names, contingencies, base_net,
         unsolvable, cases_left_out, grid_buses, meta) = _build_lp_scopf(
            grid, costs, rules, max_cases, shed_penalty
        )
    except ValueError as exc:
        return {
            "study": "scopf",
            "secure": False,
            "base_opf": {"optimal": False, "messages": [str(exc)]},
            "dispatch_mw": {},
            "iterations": [],
            "messages": [*messages, f"LP build failed: {exc}"],
            "method": "lp-dc",
        }

    # Solve LP
    try:
        res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
        if not res.success and meta["n_cut_rows"]:
            # No dispatch suits every outage that cuts buses off; the screening names those left.
            n_ub = len(b_ub) - meta["n_cut_rows"]
            res = linprog(
                c, A_ub=A_ub[:n_ub], b_ub=b_ub[:n_ub], A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs"
            )
    except Exception as exc:
        return {
            "study": "scopf",
            "secure": False,
            "base_opf": {"optimal": False, "messages": [str(exc)]},
            "dispatch_mw": {},
            "iterations": [],
            "messages": [*messages, f"LP solver error: {exc}"],
            "method": "lp-dc",
        }

    if not res.success:
        messages.append(f"LP solver status: {res.message} (code {res.status})")
        # Return what we have
        dispatch_mw = {}
        if res.x is not None:
            n_gen = len(_limits(grid))
            for i, gid in enumerate(_limits(grid).keys()):
                dispatch_mw[gid] = float(res.x[i] * base_net.base_mva)
        return {
            "study": "scopf",
            "secure": False,
            "base_opf": {"optimal": False, "messages": messages},
            "dispatch_mw": dispatch_mw,
            "iterations": [],
            "messages": messages,
            "method": "lp-dc",
            "solver_status": res.message,
            "solver_code": int(res.status),
        }

    # Extract base dispatch
    gen_limits = _limits(grid)
    gen_ids = list(gen_limits.keys())
    n_gen = len(gen_ids)
    n_cont = len(contingencies)

    dispatch_mw = {}
    for i, gid in enumerate(gen_ids):
        dispatch_mw[gid] = float(res.x[i] * base_net.base_mva)

    # Extract load shed per contingency
    load_buses = []
    for load in grid.loads:
        if load.in_service and load.bus in base_net.bus_ids:
            if load.bus not in load_buses:
                load_buses.append(load.bus)

    load_shed = {}
    off_shed = meta["off_shed"]
    for k, case in enumerate(contingencies):
        shed_dict = {}
        for lb_idx, lb in enumerate(load_buses):
            shed_idx = off_shed + k * len(load_buses) + lb_idx
            if shed_idx < len(res.x):
                shed_mw = float(res.x[shed_idx] * base_net.base_mva)
                if shed_mw > 1e-3:
                    shed_dict[lb] = shed_mw
        if shed_dict:
            load_shed[f"{case['kind']}_{case['element_id']}"] = shed_dict

    # Screen with preventive + per-contingency corrective dispatch applied
    # (the LP's security claim includes corrective redispatch and shed).
    dispatched = _apply_dispatch(grid, dispatch_mw)
    base_results = run_load_flow(dispatched, rules=rules)
    corrective_mw: dict[str, dict[str, float]] = {}
    rely_on_corrective: list[str] = []
    case_summaries = []
    for k, case in enumerate(contingencies):
        key = f"{case['kind']}_{case['element_id']}"
        outaged_gen_id = (
            case["element_id"] if case["kind"] in ("generator", "static_generator") else None
        )
        corrected = dict(dispatch_mw)
        for i, gid in enumerate(gen_ids):
            if gid == outaged_gen_id:
                continue
            idx = n_gen + k * n_gen + i
            if idx < len(res.x):
                dp = float(res.x[idx] * base_net.base_mva)
                if abs(dp) > 1e-3:
                    corrected[gid] = corrected.get(gid, 0.0) + dp
                    corrective_mw.setdefault(key, {})[gid] = dp
        case_grid = _apply_dispatch(grid, corrected)
        for lb, shed_mw in load_shed.get(key, {}).items():
            bus_loads = [ld for ld in case_grid.loads if ld.in_service and ld.bus == lb]
            total_p = sum(ld.p_mw * ld.scaling for ld in bus_loads)
            if total_p > 0 and shed_mw > 0:
                factor = max(0.0, (total_p - shed_mw) / total_p)
                for ld in bus_loads:
                    ld.p_mw = ld.p_mw * factor
                    ld.q_mvar = ld.q_mvar * factor
        try:
            out_grid = outage_grid(case_grid, case["kind"], case["element_id"])
            results = run_load_flow(out_grid, rules=rules)
            summary = _summarize_results(results, out_grid, rules)
            summary.update({
                "violation_count": len(results.violations) if rules is not None else 0,
                "violations": [
                    {"rule": v.rule, "element": v.element, "severity": v.severity, "message": v.message}
                    for v in results.violations
                ] if rules is not None else [],
            })
        except Exception as exc:  # noqa: BLE001 - mirror contingency.py per-case error shape
            summary = {
                "converged": False,
                "isolated_buses": [],
                "max_loading_percent": 0.0,
                "max_loading_element": None,
                "min_vm_pu": 0.0,
                "max_vm_pu": 0.0,
                "violation_count": 0,
                "violations": [],
                "error": str(exc),
            }
        case_summaries.append({"element_id": case["element_id"], "kind": case["kind"], **summary})

        changes = corrective_mw.get(key)
        if changes and not load_shed.get(key):
            # The network must also hold until somebody has changed the generation.
            before = run_contingencies(
                dispatched, rules=rules, element_ids=[case["element_id"]], kinds=(case["kind"],)
            )["contingencies"][0]
            slack = slack_excess(before)
            until = []
            if not before["converged"]:
                until.append("no load flow result")
            elif before["max_loading_percent"] > OVERLOAD_PERCENT:
                until.append(f"{before['max_loading_percent']:.1f} %")
            if slack:
                until.append(slack[1][0].lower() + slack[1][1:])
            if until:
                steps = ", ".join(f"{gid} {dp:+.1f} MW" for gid, dp in changes.items())
                rely_on_corrective.append(
                    "Secure only if generation is changed after the outage of "
                    f"{case['element_id']}: {steps} ({'; '.join(until)} until then)."
                )
    if unsolvable:
        # Not in the LP, but judged on its dispatch without corrective action.
        case_summaries += run_contingencies(
            dispatched, rules=rules, element_ids=unsolvable, max_cases=len(unsolvable)
        )["contingencies"]
    screen = {
        "base": _summarize_results(base_results, dispatched, rules),
        "contingencies": case_summaries,
        "cases_left_out": cases_left_out,
        "max_cases": max_cases,
    }
    reasons = _insecure_reasons(screen) + rely_on_corrective
    if load_shed:
        shed_by_case = [
            (case["element_id"], sum(load_shed[f"{case['kind']}_{case['element_id']}"].values()))
            for case in contingencies
            if f"{case['kind']}_{case['element_id']}" in load_shed
        ]
        if shed_by_case:
            eid, mw = max(shed_by_case, key=lambda x: x[1])
            if len(shed_by_case) == 1:
                reasons.append(f"Secure only with load shedding: {mw:.1f} MW after the outage of {eid}.")
            else:
                reasons.append(
                    f"Secure only with load shedding: up to {mw:.1f} MW after the outage of {eid}; "
                    f"{len(shed_by_case)} outage(s) require load shedding."
                )
    secure = not reasons
    messages = (
        reasons
        + _curtailment_messages(grid, dispatch_mw)
        + _cut_off_note(case_summaries)
        + _voltage_note(case_summaries)
        + messages
    )

    topo_infeasible = [
        {"kind": c["kind"], "element_id": c["element_id"]}
        for c in screen.get("contingencies", [])
        if not c.get("converged") or c.get("isolated_buses")
    ]

    messages.append(f"LP solver: {res.message} (objective={res.fun:.2f})")
    if grid_buses:
        messages.append(
            "The external grid has no active-power limit in this model and can supply or absorb "
            "any balance within branch ratings."
        )
    if load_shed:
        messages.append(f"Load shed required in {len(load_shed)} contingencies")

    if costs:
        ext_grid_cost = float(costs.get("ext_grid", 50.0))
        gen_costs = costs.get("generators", {})
        sgen_set = {sg.id for sg in grid.static_generators}
        base_mva = base_net.base_mva
        total_cost_per_hour: float | None = sum(
            _lp_unit_cost(gid, i, gid in sgen_set, costs)[1] * float(res.x[i] * base_mva)
            for i, gid in enumerate(gen_ids)
        )
        total_cost_per_hour += sum(
            ext_grid_cost * max(0.0, float(res.x[meta["off_g0"] + g_idx] * base_mva))
            for g_idx in range(len(grid_buses))
        )
        total_cost_per_hour += sum(
            float(gen_costs.get(sg_id, ext_grid_cost))
            * max(0.0, float(res.x[meta["off_s0"] + m] * base_mva))
            for m, sg_id in enumerate(meta["slack_ids"])
        )
    else:
        total_cost_per_hour = None

    result = {
        "study": "scopf",
        "secure": secure,
        "base_opf": {
            "optimal": bool(base_results.converged),
            "total_cost_per_hour": total_cost_per_hour,
            "lp_objective": float(res.fun),
            "dispatch_mw": dispatch_mw,
        },
        "dispatch_mw": dispatch_mw,
        "screening_after": screen,
        "topology_infeasible_contingencies": topo_infeasible,
        "iterations": [],  # LP is single-shot
        "messages": messages
        + [
            "DC SCOPF (simultaneous LP via HiGHS); linearised model, losses ignored."
        ],
        "method": "lp-dc",
        "solver_status": res.message,
        "solver_code": int(res.status),
        "load_shed_mw": load_shed,
        "corrective_dispatch_mw": corrective_mw,
    }

    return result


def run_scopf(
    grid: VoltGrid,
    costs: dict[str, Any] | None = None,
    rules: dict | None = None,
    max_iterations: int = 10,
    check_n_minus_1_1: bool = False,
    max_pairs: int = 50,
    max_cases: int = 100,
    method: str = "heuristic",
) -> dict:
    """SCOPF dispatcher.

    Parameters
    ----------
    method: "heuristic" (default, iterative screening + PTDF redispatch) or
            "lp" / "lp-dc" (DC-linearised simultaneous LP via HiGHS).
    """
    if method in ("lp", "lp-dc"):
        return run_scopf_lp(grid, costs=costs, rules=rules, max_cases=max_cases)
    # Default heuristic method
    return _run_scopf_heuristic(grid, costs, rules, max_iterations, check_n_minus_1_1, max_pairs, max_cases)


def _run_scopf_heuristic(
    grid: VoltGrid,
    costs: dict[str, Any] | None,
    rules: dict | None,
    max_iterations: int,
    check_n_minus_1_1: bool,
    max_pairs: int,
    max_cases: int,
) -> dict:
    """Preventive SCOPF by iterative OPF + N-1 screening + PTDF redispatch (D6)."""
    messages: list[str] = []
    # A case that isolates buses is not judged, so buses that are dead from the
    # start must not count, or no case would be judged at all.
    dead = isolated_buses(grid)
    if dead:
        messages.append(no_supply_message(grid, dead))
    grid = switch_off_dead_parts(grid)
    base_opf = run_opf(grid, costs=costs)
    if not base_opf.get("optimal"):
        # Still show what the outages do to the network as it was entered.
        screen = run_contingencies(grid, rules=rules, max_cases=max_cases)
        return {
            "study": "scopf",
            "secure": False,
            "base_opf": base_opf,
            "dispatch_mw": {},
            "screening_after": screen,
            "iterations": [],
            "messages": [
                "No optimal dispatch was found for the base case, so the outages were checked with "
                "the generation as entered.",
                *base_opf.get("messages", []),
                *_insecure_reasons(screen),
                *_cut_off_note(screen["contingencies"]),
                *messages,
            ],
            "method": "heuristic",
        }

    dispatch = dict(base_opf.get("dispatch_mw") or {})
    messages.extend(mw_limit_messages(grid))
    if storage_ids := priced_storage_ids(grid, costs):
        messages.append(
            f"The price for storage is not used: {name_some(grid, storage_ids)}. "
            "Storage stays at the power entered."
        )
    dispatched = _apply_dispatch(grid, dispatch)
    screen = run_contingencies(dispatched, rules=rules, max_cases=max_cases)
    iterations: list[dict[str, Any]] = []

    for it in range(1, max_iterations + 1):
        worst = _worst_violation(screen)
        if worst is None:
            break
        branch = _overloaded_branch(dispatched, worst)
        if branch is None:
            messages.append(f"Iteration {it}: could not locate overloaded branch for {worst['element_id']}.")
            break
        branch_id, flow_mva, limit_mva, flow_sign = branch
        contingency_grid = outage_grid(dispatched, worst["kind"], worst["element_id"])
        shift = _corrective_shift(
            contingency_grid,
            branch_id,
            flow_sign,
            flow_mva - limit_mva,
            full_step=(flow_mva - limit_mva) < 0.05 * limit_mva,
        )
        if shift:
            # Rebalance single-sided shifts on the preventive (base) dispatch
            # so total generation stays matched to load; otherwise the slack
            # absorbs the surplus and new violations appear in other cases.
            imbalance = sum(shift.values())
            if abs(imbalance) > 1e-9:
                comp = _compensating_gen(dispatched, set(shift), imbalance)
                if comp is not None:
                    gid, max_offset = comp
                    offset = min(abs(imbalance), max_offset)
                    shift[gid] = shift.get(gid, 0.0) - (offset if imbalance > 0 else -offset)
        if not shift:
            messages.append(
                f"Iteration {it}: no corrective redispatch available for branch {branch_id} "
                f"({worst['kind']} outage {worst['element_id']}); remains insecure."
            )
            iterations.append({"iteration": it, "branch_id": branch_id, "shift_mw": {}, "applied": False})
            break
        for gen_id, delta in shift.items():
            dispatch[gen_id] = dispatch.get(gen_id, 0.0) + delta
        dispatched = _apply_dispatch(grid, dispatch)
        screen = run_contingencies(dispatched, rules=rules, max_cases=max_cases)
        iterations.append(
            {
                "iteration": it,
                "contingency": {"kind": worst["kind"], "element_id": worst["element_id"]},
                "branch_id": branch_id,
                "shift_mw": shift,
                "applied": True,
            }
        )

    # The cheapest dispatch can leave the slack generator near 0 MW, so that losing load makes it
    # negative. Another dispatch is taken only when it is better and overloads nothing more.
    limits = _limits(grid)
    slack_note: list[str] = []
    while (rank := _screen_rank(screen))[2] > 0.0:
        shift = _slack_range_shift(dispatched, limits, screen)
        may_exist = shift is None
        if shift is None:
            # Several sources share the balance: try the dispatch of the linear method instead.
            other = run_scopf_lp(
                grid, costs=_strip_storage_costs(grid, costs), rules=rules, max_cases=max_cases
            )["dispatch_mw"]
            shift = {
                u: d
                for u in limits
                if u in other and abs(d := float(other[u]) - dispatch.get(u, 0.0)) > 1e-3
            }
        if shift and len(iterations) < max_iterations:
            trial = dispatch | {u: dispatch.get(u, 0.0) + d for u, d in shift.items()}
            trial_grid = _apply_dispatch(grid, trial)
            trial_screen = run_contingencies(trial_grid, rules=rules, max_cases=max_cases)
            new_rank = _screen_rank(trial_screen)
            if new_rank[0] <= rank[0] and new_rank[1] <= rank[1] and new_rank[2] < rank[2] - 1e-6:
                dispatch, dispatched, screen = trial, trial_grid, trial_screen
                iterations.append(
                    {"iteration": len(iterations) + 1, "branch_id": None, "shift_mw": shift, "applied": True}
                )
                messages.append(
                    "Generation was moved away from the cheapest dispatch to keep the slack generator "
                    f"within its rating: {', '.join(f'{u} {d:+.1f} MW' for u, d in shift.items())}."
                )
                continue
            may_exist = may_exist or new_rank[1] > rank[1]
        if may_exist:
            slack_note.append(
                "Another dispatch may keep the slack generator within its rating, but this study "
                "did not find one."
            )
        break

    reasons = _insecure_reasons(screen)
    secure = not reasons
    reasons += slack_note
    n11 = _screen_pairs(dispatched, rules, max_cases, max_pairs) if check_n_minus_1_1 else None
    n11_note: list[str] = []
    if n11 and secure and n11["violating_pairs"]:
        wp = n11["worst_pair"]
        if wp["max_loading_percent"] > OVERLOAD_PERCENT:
            n11_note.append(
                f"N-1-1 pair {wp['first']['element_id']} + {wp['second']['element_id']} "
                f"overloads {wp['max_loading_element']} to {wp['max_loading_percent']:.1f} %, "
                "although single outages are within limits."
            )
        over = [(slack_excess(p), p) for p in n11["violating_pairs"] if slack_excess(p)]
        if over:
            (_, text), sp = max(over, key=lambda x: x[0])
            n11_note.append(
                f"{text} after the N-1-1 pair {sp['first']['element_id']} + "
                f"{sp['second']['element_id']}, although single outages are within limits."
            )
    messages = (
        reasons
        + _curtailment_messages(grid, dispatch)
        + _cut_off_note(screen["contingencies"])
        + n11_note
        + _voltage_note(screen["contingencies"])
        + messages
    )
    topo_infeasible = [
        {"kind": c["kind"], "element_id": c["element_id"]}
        for c in screen.get("contingencies", [])
        if not c.get("converged") or c.get("isolated_buses")
    ]

    result: dict[str, Any] = {
        "study": "scopf",
        "secure": secure,
        "base_opf": {k: v for k, v in base_opf.items() if k != "load_flow"},
        "dispatch_mw": dispatch,
        "screening_after": screen,
        "topology_infeasible_contingencies": topo_infeasible,
        "iterations": iterations,
        "messages": messages
        + [
            "Preventive SCOPF (iterative screening + PTDF redispatch); "
            "not a simultaneous optimisation."
        ],
        "method": "heuristic",
    }

    if n11 is not None:
        result["n_minus_1_1"] = n11
    return result


def _screen_pairs(grid: VoltGrid, rules: dict | None, max_cases: int, max_pairs: int) -> dict:
    """Screen N-1-1 pairs among the worst single contingencies (capped)."""
    singles = run_contingencies(grid, rules=rules, max_cases=max_cases)
    ranked = sorted(
        singles.get("contingencies", []),
        key=lambda c: c.get("max_loading_percent", 0.0),
        reverse=True,
    )
    converged_ranked = [c for c in ranked if c.get("converged")]
    firsts = converged_ranked[:5] or ranked[:1]
    elements = [
        (c["kind"], c["element_id"])
        for c in singles.get("contingencies", [])
        if c.get("converged")
    ]
    pairs: list[dict[str, Any]] = []
    worst_pair: dict[str, Any] | None = None
    checked = 0
    left_out = 0
    for first in firsts:
        g1 = None
        for kind, element_id in elements:
            if (kind, element_id) == (first["kind"], first["element_id"]):
                continue
            if checked >= max_pairs:
                left_out += 1
                continue
            if g1 is None:
                g1 = outage_grid(grid, first["kind"], first["element_id"])
            try:
                g2 = outage_grid(g1, kind, element_id)
            except ValueError:
                continue
            checked += 1
            res = run_load_flow(g2, rules=rules)
            loads = _summarize_results(res, g2, rules)
            summary = {
                "first": {"kind": first["kind"], "element_id": first["element_id"]},
                "second": {"kind": kind, "element_id": element_id},
                "converged": bool(res.converged),
                "isolated_buses": loads["isolated_buses"],
                **{
                    k: loads[k]
                    for k in (
                        "max_loading_percent", "max_loading_element", "max_loading_kind",
                        "not_checked", "slack_generators",
                    )
                },
            }
            pairs.append(summary)
            if worst_pair is None or summary["max_loading_percent"] > worst_pair["max_loading_percent"]:
                worst_pair = summary
    notes = ["N-1-1 screening only (no corrective redispatch for pairs)."]
    if left_out:
        notes.append(f"Only {max_pairs} pairs were studied; {left_out} were left out.")
    if len(converged_ranked) > 5:
        notes.append("Only the five worst converged single outages were combined into N-1-1 pairs.")
    return {
        "pairs_checked": checked,
        "pairs_left_out": left_out,
        "worst_pair": worst_pair,
        "violating_pairs": [p for p in pairs if p["max_loading_percent"] > OVERLOAD_PERCENT or slack_excess(p)],
        "unchecked_pairs": [p for p in pairs if not p["converged"] or p["not_checked"]],
        "notes": notes,
    }
