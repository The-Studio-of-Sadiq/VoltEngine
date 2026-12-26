"""Optimal Power Flow (OPF) solver backed by pandapower."""

from __future__ import annotations

import time
from typing import Any

import pandapower as pp

from voltengine.cgm.models import BusResult, BranchResult, StudyResults, VoltGrid
from voltengine.solvers.bus_fusion import name_some, switch_off_dead_parts
from voltengine.solvers.motor_loads import motors_as_loads
from voltengine.solvers.pandapower_bridge import IdMap, to_pandapower
from voltengine.solvers.studies import _isolated_buses


def _apply_costs_and_bounds(net, ids: IdMap, grid: VoltGrid, costs: dict[str, Any] | None) -> None:
    """Attach polynomial costs and set OPF bounds for controllable elements."""
    ext_grid_cost = 50.0
    gen_base_cost = 10.0

    if costs:
        ext_grid_cost = costs.get("ext_grid", ext_grid_cost)
        gen_costs = costs.get("generators", {})
    else:
        gen_costs = {}

    for i, eg in enumerate(grid.external_grids):
        if not eg.in_service:
            continue
        idx = ids.pp_ref(eg.id)
        price = ext_grid_cost
        pp.create_poly_cost(net, idx, "ext_grid", cp1_eur_per_mw=price, cq1_eur_per_mvar=0.0)
        net.ext_grid.at[idx, "min_p_mw"] = 0.0
        net.ext_grid.at[idx, "max_p_mw"] = 1e6
        net.ext_grid.at[idx, "min_q_mvar"] = -1e6
        net.ext_grid.at[idx, "max_q_mvar"] = 1e6
        net.ext_grid.at[idx, "controllable"] = True

    for i, gen in enumerate(grid.generators):
        if not gen.in_service:
            continue
        idx = ids.pp_ref(gen.id)
        price = gen_costs.get(gen.id, ext_grid_cost if gen.slack else gen_base_cost + i * 10.0)
        pp.create_poly_cost(net, idx, "gen", cp1_eur_per_mw=price, cq1_eur_per_mvar=0.0)
        sn = gen.sn_mva
        net.gen.at[idx, "min_p_mw"] = 0.0
        net.gen.at[idx, "max_p_mw"] = gen.mw_limit()
        if gen.min_q_mvar is not None:
            net.gen.at[idx, "min_q_mvar"] = float(gen.min_q_mvar)
        else:
            net.gen.at[idx, "min_q_mvar"] = -float(sn)
        if gen.max_q_mvar is not None:
            net.gen.at[idx, "max_q_mvar"] = float(gen.max_q_mvar)
        else:
            net.gen.at[idx, "max_q_mvar"] = float(sn)
        net.gen.at[idx, "min_vm_pu"] = 0.95
        net.gen.at[idx, "max_vm_pu"] = 1.05
        net.gen.at[idx, "controllable"] = True

    for i, sgen in enumerate(grid.static_generators):
        if not sgen.in_service:
            continue
        idx = ids.pp_ref(sgen.id)
        # Static generators are must-take (fixed output) by default
        # Only make controllable if explicitly priced in costs
        sgen_costs = costs.get("static_generators", {}) if costs else {}
        if sgen.id in sgen_costs:
            price = sgen_costs[sgen.id]
            pp.create_poly_cost(net, idx, "sgen", cp1_eur_per_mw=price, cq1_eur_per_mvar=0.0)
            sn = sgen.sn_mva if sgen.sn_mva is not None else sgen.p_mw * 1.2
            net.sgen.at[idx, "min_p_mw"] = 0.0
            # Sun and wind limit the unit to its present output, not to its rating.
            net.sgen.at[idx, "max_p_mw"] = float(sgen.p_mw) * float(sgen.scaling)
            net.sgen.at[idx, "min_q_mvar"] = -float(sn)
            net.sgen.at[idx, "max_q_mvar"] = float(sn)
            net.sgen.at[idx, "controllable"] = True
        else:
            net.sgen.at[idx, "controllable"] = False


def _extract_dispatch(net, ids: IdMap, grid: VoltGrid) -> dict[str, float]:
    """Read post-OPF active power dispatch for controllable elements."""
    dispatch: dict[str, float] = {}

    for eg in grid.external_grids:
        if not eg.in_service:
            continue
        idx = ids.pp_ref(eg.id)
        if idx in net.res_ext_grid.index:
            dispatch[eg.id] = float(net.res_ext_grid.loc[idx, "p_mw"])

    for gen in grid.generators:
        if not gen.in_service or gen.slack:
            continue
        idx = ids.pp_ref(gen.id)
        if idx in net.res_gen.index:
            # The solver can return a tiny negative value for a unit at 0 MW.
            dispatch[gen.id] = max(0.0, float(net.res_gen.loc[idx, "p_mw"]))

    for sgen in grid.static_generators:
        if not sgen.in_service:
            continue
        idx = ids.pp_ref(sgen.id)
        if idx in net.res_sgen.index:
            dispatch[sgen.id] = float(net.res_sgen.loc[idx, "p_mw"])

    return dispatch


def _extract_load_flow_summary(net, ids: IdMap, grid: VoltGrid) -> StudyResults:
    """Extract a StudyResults-like summary from converged OPF network."""
    from voltengine.cgm.models import BusResult, BranchResult
    results = StudyResults(
        study="load_flow",
        converged=True,
        solver="pandapower OPF",
        solver_version=pp.__version__,
    )
    for bus in grid.buses:
        index = ids.pp_ref(bus.id)
        row = net.res_bus.loc[index]
        results.buses[bus.id] = BusResult(
            vm_pu=row.vm_pu,
            va_degree=row.va_degree,
            p_mw=row.p_mw,
            q_mvar=row.q_mvar,
        )
    for element, table, target in (
        *((line, "line", results.lines) for line in grid.lines),
        *((trafo, "trafo", results.transformers) for trafo in grid.transformers),
    ):
        index = ids.pp_ref(element.id)
        row = net[f"res_{table}"].loc[index]
        if table == "line":
            current = max(row.i_from_ka, row.i_to_ka)
            p_from, q_from = row.p_from_mw, row.q_from_mvar
            p_to, q_to = row.p_to_mw, row.q_to_mvar
        else:
            current = row.i_hv_ka
            p_from, q_from = row.p_hv_mw, row.q_hv_mvar
            p_to, q_to = row.p_lv_mw, row.q_lv_mvar
        target[element.id] = BranchResult(
            loading_percent=row.loading_percent,
            i_ka=current,
            p_from_mw=p_from,
            q_from_mvar=q_from,
            p_to_mw=p_to,
            q_to_mvar=q_to,
            pl_mw=row.get("pl_mw", p_from + p_to),
            ql_mvar=row.get("ql_mvar", q_from + q_to),
        )
    return results


def _names(ids: list[str]) -> str:
    return ", ".join(ids[:5]) + (f" and {len(ids) - 5} more" if len(ids) > 5 else "")


def _no_solution_reason(grid: VoltGrid, costs: dict[str, Any] | None) -> str | None:
    """Why the slack generator cannot balance the network, from a sum of MW and Mvar without losses."""
    live = switch_off_dead_parts(motors_as_loads(grid))
    gens = [g for g in live.generators if g.in_service]
    slack = [g.id for g in gens if g.slack]
    if not slack or any(e.in_service for e in live.external_grids):
        return None
    loads = [ld for ld in live.loads if ld.in_service]
    stores = [st for st in live.storages if st.in_service]
    sgens = [sg for sg in live.static_generators if sg.in_service]
    priced = (costs or {}).get("static_generators", {})
    load_mw = sum(ld.p_mw * ld.scaling for ld in loads) + sum(max(st.p_mw, 0.0) for st in stores)
    fixed = {sg.id: sg.p_mw * sg.scaling for sg in sgens if sg.id not in priced}
    fixed |= {st.id: -st.p_mw for st in stores if st.p_mw < 0.0}
    fixed_mw = sum(fixed.values())
    if fixed_mw > load_mw:
        units = [uid for uid, p_mw in fixed.items() if p_mw > 0.0]
        return (
            f"{_names(units)} {'gives' if len(units) == 1 else 'give'} {fixed_mw:.4g} MW but the load is "
            f"only {load_mw:.4g} MW. Slack generator {_names(slack)} cannot take in the rest."
        )
    most_mw = (
        fixed_mw
        + sum(g.mw_limit() for g in gens)
        + sum(sg.p_mw * sg.scaling for sg in sgens if sg.id in priced)
    )
    if load_mw > most_mw:
        return f"The load needs {load_mw:.4g} MW but the generators can give only {most_mw:.4g} MW."
    load_mvar = sum(ld.q_mvar * ld.scaling for ld in loads)
    load_mvar += sum(sh.q_mvar for sh in live.shunts if sh.in_service)
    most_mvar = sum(g.sn_mva if g.max_q_mvar is None else g.max_q_mvar for g in gens) + sum(
        sg.sn_mva or sg.p_mw * 1.2 if sg.id in priced else sg.q_mvar * sg.scaling for sg in sgens
    )
    if load_mvar > most_mvar:
        return f"The load needs {load_mvar:.4g} Mvar but the generators can give only {most_mvar:.4g} Mvar."
    return None


def mw_limit_messages(grid: VoltGrid) -> list[str]:
    """Notes for in-service non-slack generators entered above their active-power limit."""
    return [
        f"Generator {gen.name or gen.id} is entered at {gen.p_mw:g} MW, "
        f"above its limit of {gen.max_p_mw:g} MW. This study keeps it at or below the limit."
        for gen in grid.generators
        if gen.in_service
        and not gen.slack
        and gen.max_p_mw is not None
        and gen.p_mw > gen.max_p_mw + 1e-6
    ]


def priced_storage_ids(grid: VoltGrid, costs: dict[str, Any] | None) -> list[str]:
    """In-service storage of *grid* that appears in any price table of *costs*."""
    if not costs:
        return []
    priced: set[str] = set()
    for key in ("storages", "storage", "static_generators", "generators"):
        table = costs.get(key)
        if isinstance(table, dict):
            priced.update(table)
    return [st.id for st in grid.storages if st.in_service and st.id in priced]


def run_opf(
    grid: VoltGrid,
    costs: dict[str, Any] | None = None,
    algorithm: str = "nr",
    enforce_q_lims: bool = False,
) -> dict[str, Any]:
    """Solve Optimal Power Flow using pandapower's runopp.

    Args:
        grid: The VoltGrid to optimize.
        costs: Optional cost specification with keys:
            - "ext_grid": $/MWh for all external grids (default 50.0)
            - "generators": {gen_id: $/MWh} for synchronous generators (default 10, 20, 30... in document order;
              a slack generator costs as much as an external grid)
            - "static_generators": {sgen_id: $/MWh} for inverter-based generation (without a price a unit
              runs at the output entered and costs nothing)
        algorithm: Load flow algorithm for OPF inner loop ("nr", "bfsw", etc.).
        enforce_q_lims: Enforce generator Q limits during OPF.

    Returns:
        Dict with keys:
        - "optimal": bool, True if OPF solved to optimality
        - "converged": bool, inner load flow convergence
        - "total_cost_per_hour": price x MW summed over all priced sources, None without a solution
        - "dispatch_mw": {element_id: p_mw} for controllable elements
        - "load_flow": StudyResults summary (only if converged)
        - "messages": list[str]
    """
    started = time.perf_counter()
    net, ids = to_pandapower(grid)

    # Disable transformer phase shifts and tap changers for OPF convergence
    # Phase shifts (e.g., Dyn11 with shift_degree=330) cause OPF to not converge
    for trafo in grid.transformers:
        if not trafo.in_service:
            continue
        idx = ids.pp_ref(trafo.id)
        net.trafo.at[idx, "shift_degree"] = 0.0
        net.trafo.at[idx, "tap_changer_type"] = None

    _apply_costs_and_bounds(net, ids, grid, costs)

    messages: list[str] = mw_limit_messages(grid)
    if storage_ids := priced_storage_ids(grid, costs):
        messages.append(
            f"The price for storage is not used: {name_some(grid, storage_ids)}. "
            "Storage stays at the power entered."
        )
    if any(
        trafo.in_service and trafo.tap_pos != trafo.tap_neutral and trafo.tap_step_percent > 0
        for trafo in grid.transformers
    ):
        messages.append(
            "OPF optimisation ignores transformer tap changers and phase shift; "
            "the final load flow includes them."
        )
    optimal = False
    converged = False
    total_cost = None
    dispatch: dict[str, float] = {}
    load_flow_summary = None

    try:
        pp.runopp(net, algorithm=algorithm, enforce_q_lims=enforce_q_lims)
        opf_converged = bool(getattr(net, "OPF_converged", False))
        if opf_converged:
            optimal = True
            total_cost = float(net.res_cost)
            # Update element setpoints from OPF results for final load flow
            for idx in net.res_gen.index:
                net.gen.at[idx, "p_mw"] = net.res_gen.at[idx, "p_mw"]
            for idx in net.res_ext_grid.index:
                net.ext_grid.at[idx, "p_mw"] = net.res_ext_grid.at[idx, "p_mw"]
            for idx in net.res_sgen.index:
                net.sgen.at[idx, "p_mw"] = net.res_sgen.at[idx, "p_mw"]
                net.sgen.at[idx, "q_mvar"] = net.res_sgen.at[idx, "q_mvar"]
                net.sgen.at[idx, "scaling"] = 1.0
            # Restore transformer phase shifts for final load flow
            for trafo in grid.transformers:
                if not trafo.in_service:
                    continue
                idx = ids.pp_ref(trafo.id)
                net.trafo.at[idx, "shift_degree"] = float(trafo.shift_degree)
                if trafo.tap_step_percent > 0:
                    net.trafo.at[idx, "tap_changer_type"] = "Ratio"
            # Run final load flow to ensure convergence and get correct voltages/flows
            pp.runpp(net, algorithm=algorithm, enforce_q_lims=enforce_q_lims)
            converged = bool(net.converged)
            dispatch = _extract_dispatch(net, ids, grid)
            load_flow_summary = _extract_load_flow_summary(net, ids, grid)
        else:
            messages.append("OPF optimization did not converge")
    except Exception as exc:
        messages.append(f"OPF failed: {exc}")
    if not optimal and (reason := _no_solution_reason(grid, costs)):
        messages.insert(0, reason)

    return {
        "optimal": optimal,
        "converged": converged,
        "total_cost_per_hour": total_cost,
        "dispatch_mw": dispatch,
        "load_flow": load_flow_summary,
        "messages": messages,
        "elapsed_ms": (time.perf_counter() - started) * 1000,
    }
