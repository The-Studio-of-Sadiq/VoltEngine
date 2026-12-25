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
import math
from typing import Any

import numpy as np
from scipy.optimize import linprog

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.bus_fusion import (
    NO_SUPPLY,
    isolated_buses,
    live_network,
    no_supply_message,
    supply_buses,
    switch_off_dead_parts,
)
from voltengine.solvers.contingency import outage_grid, _get_element, run_contingencies
from voltengine.solvers.dc_load_flow import build_dc_network, _reduced_inverse
from voltengine.solvers.opf import run_opf
from voltengine.solvers.sensitivities import flow_sensitivities
from voltengine.solvers.studies import run_load_flow


def _apply_dispatch(grid: VoltGrid, dispatch_mw: dict[str, float]) -> VoltGrid:
    clone = VoltGrid.model_validate(copy.deepcopy(grid.model_dump(mode="json")))
    for gen in clone.generators:
        if gen.id in dispatch_mw and not gen.slack:
            gen.p_mw = float(dispatch_mw[gen.id])
    for sg in clone.static_generators:
        if sg.id in dispatch_mw:
            sg.p_mw = float(dispatch_mw[sg.id])
            sg.scaling = 1.0
    return clone


def _limits(grid: VoltGrid) -> dict[str, tuple[float, float]]:
    """(min_p_mw, max_p_mw) per controllable generator element id."""
    out: dict[str, tuple[float, float]] = {}
    for gen in grid.generators:
        if gen.in_service and not gen.slack:
            out[gen.id] = (0.0, float(gen.sn_mva))
    for sg in grid.static_generators:
        if sg.in_service and sg.sn_mva:
            out[sg.id] = (0.0, float(sg.sn_mva))
    return out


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
        score = case.get("max_loading_percent", 0.0)
        if score > 100.0 and (worst is None or score > worst[0]):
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
        if row.loading_percent is None or row.loading_percent <= 100.0:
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
        p_now = float(el.p_mw) * float(getattr(el, "scaling", 1.0) or 1.0)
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
        p_now = float(el.p_mw) * float(getattr(el, "scaling", 1.0) or 1.0)
        headroom = (p_now - p_min) if imbalance > 0 else (p_max - p_now)
        if headroom > 1e-9 and (best is None or headroom > best[0]):
            best = (headroom, gen_id)
    return (best[1], best[0]) if best else None


_BASE_FAILED = "The load flow of the base case did not converge, so the network is not secure."


def _worst_three_winding(grid: VoltGrid, results) -> tuple[float, str]:
    """Highest loading among the three-winding transformers, and which one it is.

    The load flow gives a unit no loading when the bus of one winding is out of
    service. The currents in its other windings then give it.
    """
    worst = (0.0, "")
    for t3 in grid.transformers3w:
        row = results.transformers3w.get(t3.id)
        if row is None:
            continue
        loadings = [row.loading_percent]
        if not math.isfinite(row.loading_percent):
            loadings = [
                100.0 * i_ka * math.sqrt(3.0) * vn_kv / sn_mva
                for i_ka, vn_kv, sn_mva in (
                    (row.i_hv_ka, t3.vn_hv_kv, t3.sn_hv_mva),
                    (row.i_mv_ka, t3.vn_mv_kv, t3.sn_mv_mva),
                    (row.i_lv_ka, t3.vn_lv_kv, t3.sn_lv_mva),
                )
            ]
        worst = max([worst, *((x, t3.id) for x in loadings if math.isfinite(x))])
    return worst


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
    list[tuple[float, float]],  # bounds
    list[str],  # var_names
    list[dict],  # contingency_infos
    dict,  # base_network
]:
    """Build the LP matrices for DC SCOPF.

    Variables (in order):
    - Base dispatch for each controllable generator (preventive): P_g0
    - For each contingency k:
      - Corrective redispatch for each controllable generator: dP_gk
      - Load shed at each load bus: shed_k (slack variable, heavily penalised)
    """
    base_net = build_dc_network(grid)
    if len(base_net.slack_indices) > 1:
        raise ValueError(
            "The network has separate parts, each with its own supply. "
            "Run the study on one part at a time."
        )
    n_bus = len(base_net.bus_ids)
    bus_index = {bid: i for i, bid in enumerate(base_net.bus_ids)}

    # Controllable generators in base case
    gen_limits = _limits(grid)
    gen_ids = list(gen_limits.keys())
    n_gen = len(gen_ids)
    gen_bus = {gid: _bus_of(grid, gid) for gid in gen_ids}

    # Contingencies to consider (N-1)
    screen = run_contingencies(grid, rules=rules, max_cases=max_cases)
    contingencies = []
    for case in screen.get("contingencies", []):
        if not case.get("converged") or case.get("isolated_buses"):
            continue
        contingencies.append(case)
    n_cont = len(contingencies)

    # For each contingency, build the post-contingency DC network and PTDF
    cont_networks = []
    for case in contingencies:
        og = outage_grid(grid, case["kind"], case["element_id"])
        net = build_dc_network(og)
        X = _reduced_inverse(net)
        # PTDF: dP_branch / dP_inj at each bus
        ptdf = {}
        for br in net.branches:
            i, j = bus_index.get(br.from_bus), bus_index.get(br.to_bus)
            if i is None or j is None:
                continue
            row = (X[i, :] - X[j, :]) / br.x_pu
            ptdf[br.element_id] = {bid: float(row[bus_index[bid]]) for bid in net.bus_ids}
        cont_networks.append({
            "case": case,
            "network": net,
            "ptdf": ptdf,
            "X": X,
        })

    # Branches in base case
    base_branches = base_net.branches

    # --- Variable indexing ---
    # 0..n_gen-1: base dispatch P_g0
    # Then for each contingency k:
    #   n_gen + k*n_gen .. n_gen + (k+1)*n_gen - 1: corrective dP_gk
    #   Then load shed variables (one per load bus in contingency network)
    var_names = []
    # Base dispatch vars
    for gid in gen_ids:
        var_names.append(f"P0_{gid}")

    # For each contingency, corrective dispatch vars
    for k in range(n_cont):
        for gid in gen_ids:
            var_names.append(f"dP{k}_{gid}")

    # Load shed variables per contingency (per load bus in base network)
    load_buses = []
    for load in grid.loads:
        if load.in_service and load.bus in bus_index:
            if load.bus not in load_buses:
                load_buses.append(load.bus)
    for k in range(n_cont):
        for lb in load_buses:
            var_names.append(f"shed{k}_{lb}")

    n_vars = len(var_names)

    # Objective: generation cost + shed penalty
    c = np.zeros(n_vars)
    ext_grid_cost = costs.get("ext_grid", 50.0) if costs else 50.0
    gen_costs = costs.get("generators", {}) if costs else {}
    # Note: external grid is not in gen_limits (not controllable in SCOPF sense)
    # We only cost the controllable generators
    for i, gid in enumerate(gen_ids):
        price = gen_costs.get(gid, 10.0 + i * 10.0)
        c[i] = price
    # Corrective dispatch has zero cost (it's corrective, not preventive cost)
    # Load shed penalty
    for k in range(n_cont):
        for lb_idx, lb in enumerate(load_buses):
            shed_idx = n_gen + n_cont * n_gen + k * len(load_buses) + lb_idx
            c[shed_idx] = shed_penalty

    # Bounds
    bounds = []
    # Base dispatch bounds
    for gid in gen_ids:
        p_min, p_max = gen_limits[gid]
        bounds.append((p_min / base_net.base_mva, p_max / base_net.base_mva))  # per unit on system base
    # Corrective dispatch bounds: can move within [p_min - P0, p_max - P0]
    # But we don't know P0 yet; use symmetric bounds [-sn_mva, sn_mva] in pu
    # We'll enforce P0 + dP within limits via constraints
    for k in range(n_cont):
        for gid in gen_ids:
            sn = gen_limits[gid][1]
            bounds.append((-sn / base_net.base_mva, sn / base_net.base_mva))
    # Load shed bounds: >= 0
    for k in range(n_cont):
        for lb in load_buses:
            bounds.append((0.0, None))

    # --- Constraints ---

    # 1. Base case power balance: sum(P0) = total_load (in pu)
    # DC network injections already encode load - gen (without dispatch)
    # We need: sum of controllable gen P0 + fixed gen + ext_grid = total load
    # In DC model: net.injections_pu includes fixed generation and loads
    # The controllable generators' dispatch is the variable
    A_eq_list = []
    b_eq_list = []
    A_ub_list = []
    b_ub_list = []

    # Power balance for base case: sum(P0_g) + fixed_inj = 0 (on system base)
    # fixed_inj = sum of non-controllable injections (loads, fixed gen, ext_grid)
    # In build_dc_network, injections_pu = gen - load (positive = injection)
    # So we need: sum(controllable_gen_P0_pu) + net.injections_pu_fixed = 0
    # where net.injections_pu_fixed excludes controllable generators
    # Let's compute the fixed injection (loads + non-controllable gen)
    fixed_inj = base_net.injections_pu.copy()
    for i, gid in enumerate(gen_ids):
        bus = gen_bus[gid]
        if bus in bus_index:
            fixed_inj[bus_index[bus]] -= 0  # We'll add P0 as variable
    # Actually, build_dc_network already includes ALL generators' p_mw in injections.
    # We need to subtract the controllable generators' current p_mw and make them variables.
    for gid in gen_ids:
        el = _get_element(grid, "generator" if gid in {g.id for g in grid.generators} else "static_generator", gid)
        p_now = float(el.p_mw) * float(getattr(el, "scaling", 1.0) or 1.0)
        bus = gen_bus[gid]
        if bus in bus_index:
            fixed_inj[bus_index[bus]] -= p_now / base_net.base_mva

    # Base power balance: sum(P0_pu) + sum(fixed_inj) = 0
    row = np.zeros(n_vars)
    for i in range(n_gen):
        row[i] = 1.0
    A_eq_list.append(row)
    b_eq_list.append(-float(fixed_inj.sum()))

    # 2. Base case branch flow limits: |PTDF_base * P0 + PTDF_base * fixed_inj| <= limit
    # PTDF for base network
    base_X = _reduced_inverse(base_net)
    base_ptdf = {}
    for br in base_branches:
        i, j = bus_index[br.from_bus], bus_index[br.to_bus]
        ptdf_row = (base_X[i, :] - base_X[j, :]) / br.x_pu
        base_ptdf[br.element_id] = {bid: float(ptdf_row[bus_index[bid]]) for bid in base_net.bus_ids}

    for br in base_branches:
        limit_pu = (br.max_i_ka * base_net.bus_by_id[br.from_bus].vn_kv * np.sqrt(3) / 1000.0) if hasattr(base_net, 'bus_by_id') else None
        # Compute limit from line/transformer data
        limit_mva = None
        for line in grid.lines:
            if line.id == br.element_id:
                limit_mva = line.max_i_ka * line.parallel * next(b.vn_kv for b in grid.buses if b.id == line.from_bus) * np.sqrt(3)  # kA * kV * sqrt(3) = MVA
                break
        for trafo in grid.transformers:
            if trafo.id == br.element_id:
                limit_mva = trafo.sn_mva
                break
        if limit_mva is None:
            continue
        limit_pu = limit_mva / base_net.base_mva

        # Fixed flow from fixed injections
        fixed_flow = sum(base_ptdf[br.element_id][bid] * fixed_inj[bus_index[bid]] for bid in base_net.bus_ids if bid in bus_index)

        # Inequality: PTDF * P0 <= limit - fixed_flow  and  -PTDF * P0 <= limit + fixed_flow
        row_pos = np.zeros(n_vars)
        row_neg = np.zeros(n_vars)
        for i, gid in enumerate(gen_ids):
            bus = gen_bus[gid]
            if bus in bus_index and bus in base_ptdf[br.element_id]:
                ptdf_val = base_ptdf[br.element_id][bus]
                row_pos[i] = ptdf_val
                row_neg[i] = -ptdf_val
        A_ub_list.append(row_pos)
        b_ub_list.append(limit_pu - fixed_flow)
        A_ub_list.append(row_neg)
        b_ub_list.append(limit_pu + fixed_flow)

    # 3. For each contingency:
    #    Power balance: sum(P0 + dP) + fixed_inj_cont + shed = 0
    #    Branch limits: |PTDF_cont * (P0 + dP) + PTDF_cont * fixed_inj_cont + PTDF_cont * shed| <= limit
    #    Generator limits: p_min <= P0 + dP <= p_max

    for k, cnet in enumerate(cont_networks):
        net = cnet["network"]
        ptdf = cnet["ptdf"]
        case = cnet["case"]

        # Fixed injections in contingency network (loads + non-controllable gen)
        fixed_inj_cont = net.injections_pu.copy()
        for gid in gen_ids:
            el = _get_element(grid, "generator" if gid in {g.id for g in grid.generators} else "static_generator", gid)
            p_now = float(el.p_mw) * float(getattr(el, "scaling", 1.0) or 1.0)
            bus = gen_bus[gid]
            if bus in net.bus_ids:
                idx = net.bus_ids.index(bus)
                fixed_inj_cont[idx] -= p_now / base_net.base_mva

        # Power balance for contingency
        row = np.zeros(n_vars)
        for i in range(n_gen):
            row[i] = 1.0  # P0
        for i in range(n_gen):
            row[n_gen + k * n_gen + i] = 1.0  # dP_k
        # Load shed
        for lb_idx, lb in enumerate(load_buses):
            if lb in net.bus_ids:
                row[n_gen + n_cont * n_gen + k * len(load_buses) + lb_idx] = 1.0
        A_eq_list.append(row)
        b_eq_list.append(-float(fixed_inj_cont.sum()))

        # Generator limits: p_min <= P0 + dP <= p_max
        for i, gid in enumerate(gen_ids):
            p_min, p_max = gen_limits[gid]
            p_min_pu = p_min / base_net.base_mva
            p_max_pu = p_max / base_net.base_mva
            # P0 + dP >= p_min  ->  -P0 - dP <= -p_min
            row_min = np.zeros(n_vars)
            row_min[i] = -1.0
            row_min[n_gen + k * n_gen + i] = -1.0
            A_ub_list.append(row_min)
            b_ub_list.append(-p_min_pu)
            # P0 + dP <= p_max
            row_max = np.zeros(n_vars)
            row_max[i] = 1.0
            row_max[n_gen + k * n_gen + i] = 1.0
            A_ub_list.append(row_max)
            b_ub_list.append(p_max_pu)

        # Branch flow limits for contingency
        for br in net.branches:
            # Find limit
            limit_mva = None
            for line in grid.lines:
                if line.id == br.element_id:
                    limit_mva = line.max_i_ka * line.parallel * next(b.vn_kv for b in grid.buses if b.id == line.from_bus) * np.sqrt(3)
                    break
            for trafo in grid.transformers:
                if trafo.id == br.element_id:
                    limit_mva = trafo.sn_mva
                    break
            if limit_mva is None:
                continue
            limit_pu = limit_mva / base_net.base_mva

            # Fixed flow from fixed injections in contingency
            fixed_flow = 0.0
            for bid, val in fixed_inj_cont.items() if isinstance(fixed_inj_cont, dict) else enumerate(fixed_inj_cont):
                if isinstance(bid, int):
                    bid = net.bus_ids[bid]
                if bid in ptdf.get(br.element_id, {}):
                    fixed_flow += ptdf[br.element_id][bid] * val

            # Inequality constraints
            row_pos = np.zeros(n_vars)
            row_neg = np.zeros(n_vars)
            for i, gid in enumerate(gen_ids):
                bus = gen_bus[gid]
                if bus in net.bus_ids and bus in ptdf.get(br.element_id, {}):
                    ptdf_val = ptdf[br.element_id][bus]
                    row_pos[i] = ptdf_val
                    row_pos[n_gen + k * n_gen + i] = ptdf_val
                    row_neg[i] = -ptdf_val
                    row_neg[n_gen + k * n_gen + i] = -ptdf_val
            # Load shed contribution
            for lb_idx, lb in enumerate(load_buses):
                if lb in net.bus_ids and lb in ptdf.get(br.element_id, {}):
                    ptdf_val = ptdf[br.element_id][lb]
                    shed_idx = n_gen + n_cont * n_gen + k * len(load_buses) + lb_idx
                    row_pos[shed_idx] = ptdf_val
                    row_neg[shed_idx] = -ptdf_val

            A_ub_list.append(row_pos)
            b_ub_list.append(limit_pu - fixed_flow)
            A_ub_list.append(row_neg)
            b_ub_list.append(limit_pu + fixed_flow)

    A_eq = np.array(A_eq_list) if A_eq_list else np.zeros((0, n_vars))
    b_eq = np.array(b_eq_list)
    A_ub = np.array(A_ub_list) if A_ub_list else np.zeros((0, n_vars))
    b_ub = np.array(b_ub_list)

    return c, A_ub, b_ub, A_eq, b_eq, bounds, var_names, contingencies, base_net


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
    part = live_network(grid, models_three_winding=True)
    grid = part.grid
    messages: list[str] = list(part.messages)

    try:
        c, A_ub, b_ub, A_eq, b_eq, bounds, var_names, contingencies, base_net = _build_lp_scopf(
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
    for k, case in enumerate(contingencies):
        shed_dict = {}
        for lb_idx, lb in enumerate(load_buses):
            shed_idx = n_gen + n_cont * n_gen + k * len(load_buses) + lb_idx
            if shed_idx < len(res.x):
                shed_mw = float(res.x[shed_idx] * base_net.base_mva)
                if shed_mw > 1e-3:
                    shed_dict[lb] = shed_mw
        if shed_dict:
            load_shed[f"{case['kind']}_{case['element_id']}"] = shed_dict

    # Screen with preventive + per-contingency corrective dispatch applied
    # (the LP's security claim includes corrective redispatch and shed).
    from voltengine.solvers.contingency import _summarize_results, outage_grid

    dispatched = _apply_dispatch(grid, dispatch_mw)
    base_results = run_load_flow(dispatched, rules=rules)
    corrective_mw: dict[str, dict[str, float]] = {}
    case_summaries = []
    for k, case in enumerate(contingencies):
        key = f"{case['kind']}_{case['element_id']}"
        corrected = dict(dispatch_mw)
        for i, gid in enumerate(gen_ids):
            idx = n_gen + k * n_gen + i
            if idx < len(res.x):
                dp = float(res.x[idx] * base_net.base_mva)
                if abs(dp) > 1e-6:
                    corrected[gid] = corrected.get(gid, 0.0) + dp
                    corrective_mw.setdefault(key, {})[gid] = dp
        case_grid = _apply_dispatch(grid, corrected)
        for lb, shed_mw in load_shed.get(key, {}).items():
            bus_loads = [ld for ld in case_grid.loads if ld.in_service and ld.bus == lb]
            total_p = sum(ld.p_mw for ld in bus_loads)
            if total_p > 0 and shed_mw > 0:
                factor = max(0.0, (total_p - shed_mw) / total_p)
                for ld in bus_loads:
                    ld.p_mw = ld.p_mw * factor
                    ld.q_mvar = ld.q_mvar * factor
        try:
            out_grid = outage_grid(case_grid, case["kind"], case["element_id"])
            results = run_load_flow(out_grid, rules=rules)
            summary = _summarize_results(results, out_grid, rules)
            summary["max_loading_percent"] = max(
                summary["max_loading_percent"], _worst_three_winding(out_grid, results)[0]
            )
            summary.update({
                "element_id": case["element_id"],
                "kind": case["kind"],
                "violation_count": len(results.violations) if rules is not None else 0,
                "violations": [
                    {"rule": v.rule, "element": v.element, "severity": v.severity, "message": v.message}
                    for v in results.violations
                ] if rules is not None else [],
            })
        except Exception as exc:  # noqa: BLE001 - mirror contingency.py per-case error shape
            summary = {
                "element_id": case["element_id"],
                "kind": case["kind"],
                "converged": False,
                "isolated_buses": [],
                "max_loading_percent": 0.0,
                "min_vm_pu": 0.0,
                "max_vm_pu": 0.0,
                "violation_count": 0,
                "violations": [],
                "error": str(exc),
            }
        case_summaries.append(summary)
    screen = {"base": _summarize_results(base_results, dispatched, rules), "contingencies": case_summaries}
    # The LP has no limit for three-winding units, so the load flow has to judge them.
    loading_3w, unit = _worst_three_winding(dispatched, base_results)
    if not base_results.converged:
        messages.append(_BASE_FAILED)
    elif loading_3w > 100.0:
        messages.append(f"Three-winding transformer {unit} is loaded to {loading_3w:.0f} % in the base case.")
    secure = base_results.converged and loading_3w <= 100.0 and _worst_violation(screen) is None

    topo_infeasible = [
        {"kind": c["kind"], "element_id": c["element_id"]}
        for c in screen.get("contingencies", [])
        if not c.get("converged") or c.get("isolated_buses")
    ]

    messages.append(f"LP solver: {res.message} (objective={res.fun:.2f})")
    if load_shed:
        messages.append(f"Load shed required in {len(load_shed)} contingencies")

    result = {
        "study": "scopf",
        "secure": secure,
        "base_opf": {"optimal": bool(base_results.converged), "total_cost_per_hour": float(res.fun), "dispatch_mw": dispatch_mw},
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
        return {
            "study": "scopf",
            "secure": False,
            "base_opf": base_opf,
            "dispatch_mw": {},
            "iterations": [],
            "messages": ["Base-case OPF did not reach optimality; SCOPF aborted.", *base_opf.get("messages", [])],
        }

    dispatch = dict(base_opf.get("dispatch_mw") or {})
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

    base_ok = bool(screen["base"]["converged"])
    if not base_ok:
        messages.append(_BASE_FAILED)
    secure = base_ok and _worst_violation(screen) is None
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

    if check_n_minus_1_1:
        result["n_minus_1_1"] = _screen_pairs(dispatched, rules, max_cases, max_pairs)
    return result


def _screen_pairs(grid: VoltGrid, rules: dict | None, max_cases: int, max_pairs: int) -> dict:
    """Screen N-1-1 pairs among the worst single contingencies (capped)."""
    singles = run_contingencies(grid, rules=rules, max_cases=max_cases)
    ranked = sorted(
        singles.get("contingencies", []),
        key=lambda c: c.get("max_loading_percent", 0.0),
        reverse=True,
    )
    firsts = [c for c in ranked if c.get("converged")][:5] or ranked[:1]
    elements = [
        (c["kind"], c["element_id"])
        for c in singles.get("contingencies", [])
        if c.get("converged")
    ]
    pairs: list[dict[str, Any]] = []
    worst_pair: dict[str, Any] | None = None
    checked = 0
    for first in firsts:
        g1 = outage_grid(grid, first["kind"], first["element_id"])
        for kind, element_id in elements:
            if (kind, element_id) == (first["kind"], first["element_id"]) or checked >= max_pairs:
                continue
            try:
                g2 = outage_grid(g1, kind, element_id)
            except ValueError:
                continue
            checked += 1
            res = run_load_flow(g2, rules=rules)
            summary = {
                "first": {"kind": first["kind"], "element_id": first["element_id"]},
                "second": {"kind": kind, "element_id": element_id},
                "converged": bool(res.converged),
                "max_loading_percent": max(
                    [r.loading_percent or 0.0 for r in (*res.lines.values(), *res.transformers.values())],
                    default=0.0,
                ),
            }
            pairs.append(summary)
            if worst_pair is None or summary["max_loading_percent"] > worst_pair["max_loading_percent"]:
                worst_pair = summary
        if checked >= max_pairs:
            break
    return {
        "pairs_checked": checked,
        "worst_pair": worst_pair,
        "violating_pairs": [p for p in pairs if p["max_loading_percent"] > 100.0],
        "notes": ["N-1-1 screening only (no corrective redispatch for pairs)."],
    }
