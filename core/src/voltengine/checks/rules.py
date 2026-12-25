"""Evaluate user supplied operating and IEC 60909 limits."""

from __future__ import annotations

from collections import defaultdict, deque
import math

from voltengine.cgm.models import Violation
from voltengine.solvers.bus_fusion import fuse_buses
from voltengine.solvers.motor_loads import motors_as_loads


def _violation(rule: str, element: str, severity: str, value: float, limit: float, message: str):
    return Violation(
        rule=rule,
        element=element,
        severity=severity,
        value=float(value),
        limit=float(limit),
        message=message,
    )


def evaluate_load_flow(grid, results, rules: dict) -> list[Violation]:
    """Check voltage bands, equipment thermal limits and LV voltage drops."""
    violations = []
    config = rules.get("load_flow", {}) if isinstance(rules, dict) else {}
    voltage = config.get("bus_voltage_pu", {})
    normal_min = voltage.get("normal_min")
    normal_max = voltage.get("normal_max")
    warning_min = voltage.get("warning_min", normal_min)
    warning_max = voltage.get("warning_max", normal_max)

    fusion = fuse_buses(grid)
    bus_by_id = {bus.id: bus for bus in grid.buses}
    # For buses of kind "node", report once per fused group (on the busbar if the
    # group has one, otherwise on the single representative node).
    reported_node_rep: dict[str, str] = {}
    for bus_id in results.buses:
        bus = bus_by_id.get(bus_id)
        if bus is None or bus.kind != "node":
            continue
        rep = fusion.bus_map.get(bus_id, bus_id)
        rep_bus = bus_by_id.get(rep)
        if rep_bus is not None and rep_bus.kind == "busbar" and rep in results.buses:
            continue
        if rep not in reported_node_rep:
            reported_node_rep[rep] = rep if rep in results.buses else bus_id

    for bus_id, result in results.buses.items():
        bus = bus_by_id.get(bus_id)
        if bus is not None and bus.kind == "node":
            rep = fusion.bus_map.get(bus_id, bus_id)
            if reported_node_rep.get(rep) != bus_id:
                continue
        if normal_min is not None and result.vm_pu < normal_min:
            severity = "critical" if result.vm_pu < warning_min else "warning"
            violations.append(
                _violation(
                    "load_flow.bus_voltage_pu", bus_id, severity, result.vm_pu,
                    normal_min, "Bus voltage is below its normal band.",
                )
            )
        if normal_max is not None and result.vm_pu > normal_max:
            severity = "critical" if result.vm_pu > warning_max else "warning"
            violations.append(
                _violation(
                    "load_flow.bus_voltage_pu", bus_id, severity, result.vm_pu,
                    normal_max, "Bus voltage is above its normal band.",
                )
            )

    thermal = config.get("thermal_loading_percent", {})
    for collection, warning_key, critical_key in (
        (results.lines, "cable_warning", "cable_critical"),
        (results.transformers, "transformer_warning", "transformer_critical"),
        (getattr(results, "transformers3w", {}), "transformer_warning", "transformer_critical"),
    ):
        warning = thermal.get(warning_key)
        critical = thermal.get(critical_key)
        if warning is None and critical is None:
            continue
        for element_id, result in collection.items():
            if critical is not None and result.loading_percent > critical:
                severity, limit = "critical", critical
            elif warning is not None and result.loading_percent > warning:
                severity, limit = "warning", warning
            else:
                continue
            violations.append(
                _violation(
                    "load_flow.thermal_loading_percent", element_id, severity,
                    result.loading_percent, limit, "Equipment thermal loading exceeds its limit.",
                )
            )

    drop_rules = config.get("voltage_drop_percent", {})
    line_by_id = {line.id: line for line in grid.lines}
    for line_id, result in results.lines.items():
        line = line_by_id.get(line_id)
        if line is None:
            continue
        buses = {bus.id: bus for bus in grid.buses}
        if buses[line.from_bus].vn_kv <= 1.0 and buses[line.to_bus].vn_kv <= 1.0:
            limit = drop_rules.get("lv_power_feeder_max")
            if limit is not None:
                drop = abs(results.buses[line.from_bus].vm_pu - results.buses[line.to_bus].vm_pu) * 100
                if drop > limit:
                    violations.append(
                        _violation(
                            "load_flow.voltage_drop_percent", line_id, "warning", drop,
                            limit, "LV cable voltage drop exceeds its limit.",
                        )
                    )

    total_limit = drop_rules.get("total_from_transformer_max")
    if total_limit is not None:
        _evaluate_total_lv_drop(grid, results, total_limit, violations)
    _evaluate_breaker_overload(grid, results, violations)
    return violations


def _evaluate_breaker_overload(grid, results, violations: list[Violation]) -> None:
    """Check closed CB switches against ``rated_current_a`` using bus-side branch power.

    Three-winding transformers and bus couplers have no ``BranchResult`` in
    load-flow results and are skipped.
    """
    buses_by_id = {bus.id: bus for bus in grid.buses}
    lines_by_id = {line.id: line for line in grid.lines}
    trafos_by_id = {trafo.id: trafo for trafo in grid.transformers}

    for switch in grid.switches:
        if not switch.closed or switch.kind != "CB" or switch.rated_current_a is None:
            continue
        if switch.element_type in ("transformer3w", "bus"):
            # Three-winding transformers and bus couplers carry no BranchResult.
            continue
        p_mw: float | None = None
        q_mvar: float | None = None
        if switch.element_type == "line":
            line = lines_by_id.get(switch.element)
            branch_res = results.lines.get(switch.element)
            if line is None or not line.in_service or branch_res is None:
                continue
            if switch.bus == line.from_bus:
                p_mw, q_mvar = branch_res.p_from_mw, branch_res.q_from_mvar
            elif switch.bus == line.to_bus:
                p_mw, q_mvar = branch_res.p_to_mw, branch_res.q_to_mvar
        elif switch.element_type == "transformer":
            trafo = trafos_by_id.get(switch.element)
            branch_res = results.transformers.get(switch.element)
            if trafo is None or not trafo.in_service or branch_res is None:
                continue
            if switch.bus == trafo.hv_bus:
                p_mw, q_mvar = branch_res.p_from_mw, branch_res.q_from_mvar
            elif switch.bus == trafo.lv_bus:
                p_mw, q_mvar = branch_res.p_to_mw, branch_res.q_to_mvar

        if p_mw is None or q_mvar is None:
            continue
        bus = buses_by_id.get(switch.bus)
        bus_res = results.buses.get(switch.bus)
        if bus is None or bus_res is None or bus.vn_kv <= 0.0 or bus_res.vm_pu <= 0.0:
            continue
        i_ka = math.hypot(p_mw, q_mvar) / (math.sqrt(3.0) * bus_res.vm_pu * bus.vn_kv)
        current_a = i_ka * 1000.0
        if current_a > switch.rated_current_a:
            percent = 100.0 * current_a / switch.rated_current_a
            violations.append(
                _violation(
                    "load_flow.breaker_loading_percent",
                    switch.id,
                    "critical",
                    percent,
                    100.0,
                    f"Breaker carries {current_a:.0f} A, above its rated current of "
                    f"{switch.rated_current_a:.0f} A.",
                )
            )


def _evaluate_total_lv_drop(grid, results, limit: float, violations: list[Violation]) -> None:
    """Walk the closed in-service LV graph from transformer LV terminals."""
    buses = {bus.id: bus for bus in grid.buses}
    loads_by_bus = defaultdict(list)
    for load in motors_as_loads(grid).loads:
        if load.in_service:
            loads_by_bus[load.bus].append(load.id)

    # A switch open at either terminal removes its associated branch from traversal.
    blocked_lines = set()
    blocked_trafos = set()
    for switch in grid.switches:
        if switch.closed:
            continue
        if switch.element_type == "line":
            blocked_lines.add(switch.element)
        elif switch.element_type == "transformer":
            blocked_trafos.add(switch.element)

    adjacency = defaultdict(list)
    for line in grid.lines:
        if line.in_service and line.id not in blocked_lines:
            adjacency[line.from_bus].append((line.to_bus, line.id))
            adjacency[line.to_bus].append((line.from_bus, line.id))
    for trafo in grid.transformers:
        if trafo.in_service and trafo.id not in blocked_trafos:
            adjacency[trafo.hv_bus].append((trafo.lv_bus, trafo.id))
            adjacency[trafo.lv_bus].append((trafo.hv_bus, trafo.id))
    for switch in grid.switches:
        if (
            switch.element_type == "bus"
            and switch.closed
            and switch.in_service
            and switch.bus in buses
            and switch.element in buses
            and buses[switch.bus].in_service
            and buses[switch.element].in_service
        ):
            adjacency[switch.bus].append((switch.element, switch.id))
            adjacency[switch.element].append((switch.bus, switch.id))

    roots = [trafo.lv_bus for trafo in grid.transformers if trafo.in_service]
    worst_drop_by_load: dict[str, float] = {}
    for root in roots:
        if root not in results.buses:
            continue
        root_vm = results.buses[root].vm_pu
        if root_vm is None or not math.isfinite(root_vm):
            continue
        queue = deque([(root, 0)])
        visited = {root}
        while queue:
            bus_id, depth = queue.popleft()
            if depth and buses[bus_id].vn_kv <= 1.0 and bus_id in loads_by_bus and bus_id in results.buses:
                bus_vm = results.buses[bus_id].vm_pu
                if bus_vm is None or not math.isfinite(bus_vm):
                    continue
                drop = abs(root_vm - bus_vm) * 100
                if drop > limit:
                    for load_id in loads_by_bus[bus_id]:
                        prev = worst_drop_by_load.get(load_id)
                        if prev is None or drop > prev:
                            worst_drop_by_load[load_id] = drop
            for neighbor, _ in adjacency[bus_id]:
                if neighbor not in visited and buses[neighbor].vn_kv <= 1.0:
                    visited.add(neighbor)
                    queue.append((neighbor, depth + 1))
    for load_id, drop in worst_drop_by_load.items():
        violations.append(
            _violation(
                "load_flow.voltage_drop_percent", load_id, "warning",
                drop, limit, "Total LV voltage drop from transformer exceeds its limit.",
            )
        )


def _side_label(buses_by_id: dict, bus_id: str) -> str:
    bus = buses_by_id.get(bus_id)
    if bus is None:
        return bus_id
    return (bus.name or "").strip() or bus_id


def _worst_bus_switch_end(switch, sc_map: dict, *, by_peak: bool = False):
    candidates = [switch.bus]
    if switch.element != switch.bus:
        candidates.append(switch.element)
    best_id = None
    best_fault = None
    best_key = None
    for bid in candidates:
        fault = sc_map.get(bid)
        if fault is None:
            continue
        ik = fault.ikss_ka
        ip = fault.ip_ka
        ik_val = float(ik) if ik is not None and math.isfinite(ik) else None
        ip_val = float(ip) if ip is not None and math.isfinite(ip) else None
        if by_peak:
            if ip_val is None:
                continue
            key = (ip_val, ik_val if ik_val is not None else -1.0)
        else:
            if ik_val is None:
                continue
            key = (ik_val, ip_val if ip_val is not None else -1.0)
        if best_key is None or key > best_key:
            best_key = key
            best_id = bid
            best_fault = fault
    return best_id, best_fault


def evaluate_short_circuit(grid, results, rules: dict) -> list[Violation]:
    """Compare bus fault duties with circuit-breaker and fuse ratings."""
    violations = []
    config = rules.get("short_circuit", {}) if isinstance(rules, dict) else {}
    margin = float(config.get("breaker_duty_safety_margin_percent", 0.0)) / 100.0
    buses_by_id = {bus.id: bus for bus in grid.buses}
    for switch in grid.switches:
        if switch.kind not in ("CB", "FUSE"):
            continue
        is_bus_switch = switch.element_type == "bus"
        if is_bus_switch:
            side_id, fault = _worst_bus_switch_end(switch, results.short_circuit, by_peak=False)
        else:
            side_id = switch.bus
            fault = results.short_circuit.get(switch.bus)
        side_label = _side_label(buses_by_id, side_id) if side_id is not None else ""
        if (
            fault is not None
            and switch.rated_breaking_ka is not None
            and fault.ikss_ka is not None
            and math.isfinite(fault.ikss_ka)
        ):
            rating = switch.rated_breaking_ka
            if fault.ikss_ka > rating:
                if switch.kind == "FUSE":
                    msg = (
                        f"Fault current on the {side_label} side exceeds the fuse breaking rating."
                        if is_bus_switch
                        else "Fault current exceeds the fuse breaking rating."
                    )
                else:
                    msg = (
                        f"Fault current on the {side_label} side exceeds the breaker breaking rating."
                        if is_bus_switch
                        else "Ik'' exceeds the breaker breaking rating."
                    )
                violations.append(
                    _violation(
                        "short_circuit.breaker_duty", switch.id, "critical",
                        fault.ikss_ka, rating, msg,
                    )
                )
            elif fault.ikss_ka > (1.0 - margin) * rating:
                if switch.kind == "FUSE":
                    msg = (
                        f"Fault current on the {side_label} side is close to the fuse breaking rating."
                        if is_bus_switch
                        else "Fault current is close to the fuse breaking rating."
                    )
                else:
                    msg = (
                        f"Fault current on the {side_label} side is within the breaker safety margin."
                        if is_bus_switch
                        else "Ik'' is within the breaker duty safety margin."
                    )
                violations.append(
                    _violation(
                        "short_circuit.breaker_duty", switch.id, "warning",
                        fault.ikss_ka, rating, msg,
                    )
                )
        if switch.kind == "CB" and config.get("require_peak_making_check") and switch.rated_making_ka is not None:
            if is_bus_switch:
                mk_side, mk_fault = _worst_bus_switch_end(switch, results.short_circuit, by_peak=True)
            else:
                mk_side, mk_fault = switch.bus, fault
            if (
                mk_fault is not None
                and mk_fault.ip_ka is not None
                and math.isfinite(mk_fault.ip_ka)
                and mk_fault.ip_ka > switch.rated_making_ka
            ):
                mk_label = _side_label(buses_by_id, mk_side)
                msg = (
                    f"Peak fault current on the {mk_label} side exceeds the breaker making rating."
                    if is_bus_switch
                    else "Peak fault current exceeds the breaker making rating."
                )
                violations.append(
                    _violation(
                        "short_circuit.peak_making", switch.id, "critical",
                        mk_fault.ip_ka, switch.rated_making_ka, msg,
                    )
                )
    return violations
