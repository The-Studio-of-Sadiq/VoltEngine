"""Pandapower-backed load-flow and IEC 60909 study entry points."""

from __future__ import annotations

import math
import re
import time

import pandapower as pp
import pandapower.shortcircuit as sc

from voltengine.cgm.models import (
    BranchResult,
    BusResult,
    ShortCircuitBusResult,
    StudyResults,
    Transformer2W,
    Transformer3W,
    Transformer3WBranchResult,
    Violation,
    VoltGrid,
)
from voltengine.solvers.bus_fusion import (
    connected_windings,
    fault_infeed_buses,
    fuse_buses,
    isolated_buses as _isolated_buses,
    open_branches,
    open_ends,
    reachable_buses,
    supply_buses,
)
from voltengine.solvers.pandapower_bridge import connected_unit_transformers, iec_sync_motor_rx, to_pandapower


def _finite_or_none(value) -> float | None:
    if value is None:
        return None
    try:
        val = float(value)
    except (TypeError, ValueError):
        return None
    return val if math.isfinite(val) else None


def _missing_zero_sequence(grid: VoltGrid) -> list[str]:
    """Name grid elements and fields missing zero-sequence data for 1ph faults.

    IEC 60909 single-phase-to-earth faults need zero-sequence data for every
    in-service source (x0x_max, r0x0_max), line (r0_ohm_per_km, x0_ohm_per_km,
    c0_nf_per_km), 2-winding transformer (vk0_percent, vkr0_percent) and
    3-winding transformer (vk0_hv_percent, vk0_mv_percent, vk0_lv_percent,
    vkr0_hv_percent, vkr0_mv_percent, vkr0_lv_percent). Returns one message
    fragment per incomplete element, empty when nothing is missing.
    """
    missing: list[str] = []
    for source in grid.external_grids:
        if not source.in_service:
            continue
        fields = [name for name in ("x0x_max", "r0x0_max") if getattr(source, name) is None]
        if fields:
            missing.append(f"external grid {source.id}: {', '.join(fields)}")
    for line in grid.lines:
        if not line.in_service:
            continue
        fields = [
            name
            for name in ("r0_ohm_per_km", "x0_ohm_per_km", "c0_nf_per_km")
            if getattr(line, name) is None
        ]
        if fields:
            missing.append(f"line {line.id}: {', '.join(fields)}")
    for trafo in grid.transformers:
        if not trafo.in_service:
            continue
        fields = [name for name in ("vk0_percent", "vkr0_percent") if getattr(trafo, name) is None]
        if fields:
            missing.append(f"transformer {trafo.id}: {', '.join(fields)}")
    for t3 in grid.transformers3w:
        if not t3.in_service:
            continue
        fields = [
            name
            for name in (
                "vk0_hv_percent",
                "vk0_mv_percent",
                "vk0_lv_percent",
                "vkr0_hv_percent",
                "vkr0_mv_percent",
                "vkr0_lv_percent",
            )
            if getattr(t3, name) is None
        ]
        if fields:
            missing.append(f"transformer3w {t3.id}: {', '.join(fields)}")
    return missing


def _live_two_winding_transformers(grid: VoltGrid) -> list[Transformer2W]:
    """In-service two-winding transformers on a live bus and not switched off."""
    opened = open_branches(grid)
    live = reachable_buses(grid, supply_buses(grid))
    return [
        trafo
        for trafo in grid.transformers
        if trafo.in_service and trafo.hv_bus in live and ("transformer", trafo.id) not in opened
    ]


def _assumed_vector_group_message(grid: VoltGrid) -> str | None:
    """Name the live transformers whose vector group the importer assumed, or None."""
    live = reachable_buses(grid, supply_buses(grid))
    three_winding = [
        t3
        for t3 in grid.transformers3w
        if t3.in_service and live & {t3.hv_bus, t3.mv_bus, t3.lv_bus}
    ]
    names = [
        tr.name or tr.id
        for tr in (*_live_two_winding_transformers(grid), *three_winding)
        if tr.tags.get("vector_group_assumed") == tr.vector_group
    ]
    if not names:
        return None
    return (
        "The imported file gives no vector group for these transformers, so one that fits their phase "
        "shift was assumed. The earth-fault current depends on it and the real one can change this "
        f"result. Enter it in the transformer editor: {', '.join(names)}."
    )


def _core_magnetising(grid: VoltGrid, net, ids) -> list[str]:
    """Set the zero-sequence magnetising impedance where none was entered; name units whose fault current needs it.

    The bridge takes a small value (100 % of the zero-sequence impedance). In a YNyn unit the
    neutral current flows in both windings, so there the core must not carry any of it. With a
    neutral current in one winding only, the core value sets the fault current.
    """
    from voltengine.solvers.opendss_lf import _with_neutral_path  # imports this module

    earthed = [e.bus for e in grid.external_grids if e.in_service]
    for t3 in grid.transformers3w:
        windings = re.findall(r"yn|zn|y|z|d", (t3.vector_group or "").lower())
        if t3.in_service and "d" in windings:
            earthed += [b for b, w in zip((t3.hv_bus, t3.mv_bus, t3.lv_bus), windings) if w == "yn"]
    with_path = _with_neutral_path(grid, earthed)
    named = []
    for trafo in _live_two_winding_transformers(grid):
        group = re.sub(r"[\d\s]", "", trafo.vector_group or "").lower()
        if "mag0_percent" in trafo.tags or group not in ("ynyn", "yyn", "yny", "yzn"):
            continue
        if group == "yzn":
            # The zigzag winding balances the neutral current itself, so it does not need the core.
            net.trafo.at[ids.pp_ref(trafo.id), "vector_group"] = "Dyn"
        elif group == "ynyn" and trafo.hv_bus in with_path:
            net.trafo.at[ids.pp_ref(trafo.id), "mag0_percent"] = 1e6
        else:
            named.append(f"{trafo.name or trafo.id} ({trafo.vector_group})")
    return named


def _without_loading(results: StudyResults, grid: VoltGrid) -> list[str]:
    """Three-winding units on a live bus for which the load flow gives no loading at all."""
    if not results.converged:
        return []
    ends = open_ends(grid)
    live = {bus for bus, row in results.buses.items() if math.isfinite(row.vm_pu)}
    return [
        t3.id
        for t3 in grid.transformers3w
        if t3.in_service
        and live & set(connected_windings(t3, ends))
        and not math.isfinite(getattr(results.transformers3w.get(t3.id), "loading_percent", math.nan))
    ]


def _three_winding_loading(t3: Transformer3W, row) -> float:
    """Loading of the fullest winding in percent; NaN when no winding has a current.

    pandapower gives none when one winding has no voltage, so it then comes from
    the currents in the other windings.
    """
    loading = float(row.loading_percent)
    if math.isfinite(loading) or not t3.in_service:
        return loading
    loadings = (
        100.0 * float(i_ka) * math.sqrt(3.0) * vn_kv / sn_mva
        for i_ka, vn_kv, sn_mva in (
            (row.i_hv_ka, t3.vn_hv_kv, t3.sn_hv_mva),
            (row.i_mv_ka, t3.vn_mv_kv, t3.sn_mv_mva),
            (row.i_lv_ka, t3.vn_lv_kv, t3.sn_lv_mva),
        )
    )
    return max((x for x in loadings if math.isfinite(x)), default=math.nan)


def run_load_flow(
    grid: VoltGrid,
    rules: dict | None = None,
    algorithm: str = "nr",
    enforce_q_lims: bool = False,
    write_back: bool = False,
) -> StudyResults:
    """Solve balanced AC load flow and key results by canonical element IDs."""
    started = time.perf_counter()
    net, ids = to_pandapower(grid)
    results = StudyResults(
        study="load_flow",
        converged=False,
        solver="pandapower",
        solver_version=pp.__version__,
    )
    try:
        pp.runpp(net, algorithm=algorithm, enforce_q_lims=enforce_q_lims)
        results.converged = bool(net.converged)
        if not results.converged:
            results.messages.append(
                "Load flow did not converge: check slack/ext grid, isolated buses: "
                f"{_isolated_buses(grid)}"
            )
        else:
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
            for t3 in grid.transformers3w:
                index = ids.pp_ref(t3.id)
                row = net.res_trafo3w.loc[index]
                results.transformers3w[t3.id] = Transformer3WBranchResult(
                    loading_percent=_three_winding_loading(t3, row),
                    i_hv_ka=float(row.i_hv_ka),
                    i_mv_ka=float(row.i_mv_ka),
                    i_lv_ka=float(row.i_lv_ka),
                    p_hv_mw=float(row.p_hv_mw),
                    p_mv_mw=float(row.p_mv_mw),
                    p_lv_mw=float(row.p_lv_mw),
                    q_hv_mvar=float(row.q_hv_mvar),
                    q_mv_mvar=float(row.q_mv_mvar),
                    q_lv_mvar=float(row.q_lv_mvar),
                    pl_mw=float(row.get("pl_mw", 0.0)),
                    ql_mvar=float(row.get("ql_mvar", 0.0)),
                )
            unchecked = _without_loading(results, grid)
            if unchecked:
                results.messages.append(
                    f"No loading for three-winding transformer(s), not checked: {', '.join(unchecked)}."
                )
    except Exception as exc:  # Solver exceptions are data returned to API clients.
        results.messages.append(f"Load flow failed: {exc}")
    results.elapsed_ms = (time.perf_counter() - started) * 1000
    if rules is not None and results.converged:
        from voltengine.checks.rules import evaluate_load_flow

        results.violations = evaluate_load_flow(grid, results, rules)
    if not enforce_q_lims and results.converged:
        for gen in grid.generators:
            if not gen.in_service:
                continue
            idx = ids.pp_ref(gen.id)
            if idx not in net.res_gen.index:
                continue
            q = float(net.res_gen.loc[idx, "q_mvar"])
            if gen.max_q_mvar is not None and q > gen.max_q_mvar + 1e-6:
                results.violations.append(
                    Violation(
                        rule="load_flow.generator_q_limit",
                        element=gen.id,
                        severity="warning",
                        value=q,
                        limit=float(gen.max_q_mvar),
                        message=(
                            f"Generator needs {q:.3f} Mvar to hold its voltage, above its limit of "
                            f"{gen.max_q_mvar:.3f} Mvar. The study did not enforce the limit."
                        ),
                    )
                )
            elif gen.min_q_mvar is not None and q < gen.min_q_mvar - 1e-6:
                results.violations.append(
                    Violation(
                        rule="load_flow.generator_q_limit",
                        element=gen.id,
                        severity="warning",
                        value=q,
                        limit=float(gen.min_q_mvar),
                        message=(
                            f"Generator needs {q:.3f} Mvar to hold its voltage, below its limit of "
                            f"{gen.min_q_mvar:.3f} Mvar. The study did not enforce the limit."
                        ),
                    )
                )
    if write_back:
        grid.results["load_flow"] = results
    return results


def _power_station_gen_conflicts(grid: VoltGrid) -> list[str]:
    """Power station generators that are not at their unit transformer, or need different factors on one busbar."""
    trafo_ids = connected_unit_transformers(grid)
    if not any(g.in_service and g.tags.get("power_station_trafo") in trafo_ids for g in grid.generators):
        return []
    in_service_buses = {b.id for b in grid.buses if b.in_service}
    bus_vn = {b.id: b.vn_kv for b in grid.buses}
    bus_map = fuse_buses(grid).bus_map
    grouped: dict[str, list] = {}
    for gen in grid.generators:
        if (
            gen.in_service
            and gen.bus in in_service_buses
            and gen.tags.get("power_station_trafo") in trafo_ids
        ):
            grouped.setdefault(bus_map[gen.bus], []).append(gen)

    lv_bus = {t.id: bus_map[t.lv_bus] for t in grid.transformers}
    messages = [
        f"Generator {g.id} is tagged as a power station unit with transformer {g.tags['power_station_trafo']}, "
        "but it is not on the low-voltage busbar of that transformer. Connect it there directly "
        "or remove the power_station_trafo tag."
        for fused_bus, gens in grouped.items()
        for g in gens
        if lv_bus[g.tags["power_station_trafo"]] != fused_bus
    ]
    if messages:
        return messages
    for fused_bus, gens in grouped.items():
        if len(gens) <= 1:
            continue
        keys = {
            (
                g.tags["power_station_trafo"],
                float(g.vn_kv) if g.vn_kv is not None else bus_vn[g.bus],
                None if g.xdss_pu is None else float(g.xdss_pu),
                None if g.cos_phi is None else float(g.cos_phi),
                float(g.tags["pg_percent"]) if "pg_percent" in g.tags else 0.0,
            )
            for g in gens
        }
        if len(keys) > 1:
            names = ", ".join(g.id for g in gens)
            messages.append(
                f"Generators {names} at {fused_bus} are tagged as power station units but share "
                "one busbar with different data or unit transformers. IEC 60909 gives the correction factor for one "
                "generator with its own unit transformer. Enter them as one equivalent generator "
                "or remove the power_station_trafo tag."
            )
    return messages


def _missing_endtemp_lines(grid: VoltGrid) -> list[str]:
    """Lines without an end temperature that can carry fault current in the minimum case.

    A part of the network fed only by generators is calculated as well, so it counts.
    """
    live = reachable_buses(grid, fault_infeed_buses(grid, case="min"))
    opened = open_branches(grid)
    return [
        line.id
        for line in grid.lines
        if line.in_service
        and line.endtemp_degree is None
        and ("line", line.id) not in opened
        and {line.from_bus, line.to_bus} <= live
    ]


def _endtemp_message(missing: list[str]) -> str:
    """Ask for the end temperature of the lines that need one in the minimum case."""
    return (
        "The minimum short-circuit current needs the conductor temperature at the end of "
        "the fault. Enter the conductor end temperature (degrees C) for: "
        f"{', '.join(missing)}."
    )


def _fill_unused_endtemp(net) -> None:
    """Give the lines still without an end temperature 20 degrees; pandapower wants one for all.

    Only after ``_missing_endtemp_lines`` found none: these lines carry no fault current.
    """
    if not net.line.empty:
        if "endtemp_degree" not in net.line.columns:
            net.line["endtemp_degree"] = 20.0
        else:
            net.line["endtemp_degree"] = net.line["endtemp_degree"].fillna(20.0)


def run_short_circuit(
    grid: VoltGrid,
    rules: dict | None = None,
    fault: str = "3ph",
    case: str = "max",
    write_back: bool = False,
    standard: str | None = None,
    contact_parting_cycles: float = 3.0,
    thermal_time_s: float = 1.0,
    lv_tol_percent: int = 10,
) -> StudyResults:
    """Calculate fault duties at in-service buses.

    Standard selection: explicit ``standard`` wins, else
    ``rules["short_circuit"]["standard"]`` (e.g. ANSI_C37 from
    pack-ansi-us), else IEC 60909 via pandapower.
    """
    started = time.perf_counter()
    resolved = standard
    if resolved is None and isinstance(rules, dict):
        resolved = (rules.get("short_circuit") or {}).get("standard")
    if resolved == "ANSI_C37":
        from voltengine.solvers.ansi_sc import run_ansi_short_circuit

        return run_ansi_short_circuit(
            grid, rules=rules, fault=fault, case=case,
            write_back=write_back, started=started,
            contact_parting_cycles=contact_parting_cycles,
            thermal_time_s=thermal_time_s,
        )
    net, ids = to_pandapower(grid, mode="short_circuit", lv_tol_percent=lv_tol_percent)
    # The minimum case leaves every motor out, so it needs no motor data either.
    sync_motors = [m for m in grid.motors if m.in_service and m.kind == "synchronous" and case == "max"]
    results = StudyResults(
        study="short_circuit",
        converged=False,
        solver="pandapower IEC 60909",
        solver_version=pp.__version__,
        fault=fault,
        case=case,
    )
    missing = [
        source.id
        for source in grid.external_grids
        if source.in_service
        and (source.s_sc_max_mva is None if case == "max" else source.s_sc_min_mva is None)
    ]
    if not any(source.in_service for source in grid.external_grids):
        results.messages.append(
            "Short-circuit calculation requires an in-service external grid with "
            "short-circuit power data."
        )
    elif missing:
        results.messages.append(
            f"Short-circuit calculation missing the {'maximum' if case == 'max' else 'minimum'} "
            f"short-circuit power for external grid(s): {', '.join(missing)}."
        )
    else:
        missing_z0 = _missing_zero_sequence(grid) if fault == "1ph" else []
        field_labels = {
            "xdss_pu": "subtransient reactance X''d",
            "cos_phi": "rated power factor",
        }
        missing_gens: list[str] = []
        for gen in grid.generators:
            if not gen.in_service:
                continue
            gen_fields = [field_labels[name] for name in ("xdss_pu", "cos_phi") if getattr(gen, name) is None]
            if gen_fields:
                missing_gens.append(f"generator {gen.id}: {', '.join(gen_fields)}")
        missing_gens += [
            f"synchronous motor {m.id}: {field_labels['xdss_pu']}"
            for m in sync_motors
            if m.xdss_pu is None
        ]
        ps_conflicts = _power_station_gen_conflicts(grid)
        missing_endtemp = _missing_endtemp_lines(grid) if case == "min" else []
        if fault == "1ph":
            earthed = [g.id for g in grid.generators if g.in_service and g.neutral_earthing != "isolated"]
            if earthed:
                results.messages.append(
                    "IEC 1ph: generator neutral earthing is not modelled (treated as isolated, so the "
                    f"earth-fault current is underestimated near): {', '.join(earthed)}"
                )
        if missing_z0:
            results.messages.append(
                "1ph short-circuit calculation requires zero-sequence data that is not specified: "
                + "; ".join(missing_z0)
            )
        if missing_gens:
            results.messages.append(
                "Short-circuit calculation needs data that is not specified: "
                + "; ".join(missing_gens)
                + "."
            )
        results.messages.extend(ps_conflicts)
        if missing_endtemp:
            results.messages.append(_endtemp_message(missing_endtemp))
        if not (missing_z0 or missing_gens or ps_conflicts or missing_endtemp):
            try:
                if case == "min":
                    _fill_unused_endtemp(net)
                core_units = _core_magnetising(grid, net, ids) if fault == "1ph" else []
                sc.calc_sc(
                    net,
                    fault=fault,
                    case=case,
                    lv_tol_percent=lv_tol_percent,
                    ip=True,
                    ith=True,
                    tk_s=thermal_time_s,
                )
                results.converged = True
                if core_units:
                    results.messages.append(
                        "The real single-phase fault current through these transformers can be far lower than "
                        "calculated: it has to magnetise the core, and no zero-sequence magnetising impedance "
                        f"was entered, so a low one was assumed: {', '.join(core_units)}. Do not rely "
                        "on it to trip a relay or fuse."
                    )
                if fault == "1ph" and (assumed := _assumed_vector_group_message(grid)):
                    results.messages.append(assumed)
                for bus in grid.buses:
                    index = ids.pp_ref(bus.id)
                    if index not in net.res_bus_sc.index:
                        continue
                    row = net.res_bus_sc.loc[index]
                    results.short_circuit[bus.id] = ShortCircuitBusResult(
                        ikss_ka=row.ikss_ka,
                        ip_ka=_finite_or_none(row.ip_ka),
                        ith_ka=_finite_or_none(row.ith_ka),
                        skss_mw=_finite_or_none(row.get("skss_mw")),
                    )
                default_r_gens = [
                    gen.id
                    for gen in grid.generators
                    if gen.in_service and gen.xdss_pu is not None and gen.rdss_ohm is None
                ]
                if default_r_gens:
                    results.messages.append(
                        "Stator resistance is not specified, so the IEC 60909 typical value was "
                        f"used for generator(s): {', '.join(default_r_gens)}."
                    )
                in_service_buses = {bus.id for bus in grid.buses if bus.in_service}
                dead = set(_isolated_buses(grid))
                counted_sync = [
                    m for m in sync_motors if m.bus in in_service_buses and m.bus not in dead
                ]
                dead_sync = [m for m in sync_motors if m.bus in dead]
                if counted_sync:
                    results.messages.append(
                        "Synchronous motors count like synchronous generators in the initial and peak "
                        "current (voltage regulation assumed); breaking and steady-state currents are "
                        "not calculated: "
                        + ", ".join(m.id for m in counted_sync) + "."
                    )
                if dead_sync:
                    dead_buses = sorted({m.bus for m in dead_sync})
                    results.messages.append(
                        f"No fault current at {', '.join(dead_buses)}: no supply reaches them; "
                        "the synchronous motor(s) there were left out."
                    )
                vn_kv = {bus.id: bus.vn_kv for bus in grid.buses}
                typical_r = [
                    m.id
                    for m in counted_sync
                    if m.rx is None or m.rx > iec_sync_motor_rx(m, m.vn_kv or vn_kv[m.bus])
                ]
                if typical_r:
                    results.messages.append(
                        "The IEC 60909 value of R/X for the peak current (0.15, 0.07 or 0.05 by voltage and "
                        f"size) was used for synchronous motor(s): {', '.join(typical_r)}."
                    )
                has_making_cb = any(
                    sw.kind == "CB"
                    and sw.bus in in_service_buses
                    and sw.rated_making_ka is not None
                    for sw in grid.switches
                )
                if has_making_cb and any(
                    res.ip_ka is None for res in results.short_circuit.values()
                ):
                    results.messages.append(
                        "Breaker making duty was not checked: peak current is not calculated "
                        f"for {fault} faults."
                    )
            except Exception as exc:
                results.messages.append(f"Short-circuit calculation failed: {exc}")
    results.elapsed_ms = (time.perf_counter() - started) * 1000
    if rules is not None and results.converged:
        from voltengine.checks.rules import evaluate_short_circuit

        results.violations = evaluate_short_circuit(grid, results, rules)
    if write_back:
        grid.results["short_circuit"] = results
    return results
