"""Breaker and fuse duty tables derived from short-circuit results."""

from __future__ import annotations

import math

from voltengine.cgm.models import StudyResults, VoltGrid
from voltengine.checks.rules import _side_label, _worst_bus_switch_end


def _duty_message(kind: str, status: str, side_label: str | None) -> str:
    device = "fuse" if kind == "FUSE" else "breaker"
    side = f" on the {side_label} side" if side_label else ""
    if status == "no-duty":
        return f"No fault duty available for this {device}."
    if status == "no-rating":
        return f"No breaking rating specified for this {device}{side}."
    if status == "critical":
        return f"Fault current{side} exceeds the {device} rating."
    if status == "warning":
        return f"Fault current{side} is within the {device} safety margin."
    if status == "making-not-checked":
        return f"Breaking duty{side} is within rating; making duty was not checked."
    return f"Fault duty{side} is within the {device} rating."


def breaker_duty_table(
    grid: VoltGrid, sc_result: StudyResults, margin_percent: float = 10.0
) -> list[dict]:
    """Duty per circuit-breaker and fuse switch, sorted by switch id.

    For a bus switch, takes the worse breaking current and the worse peak of its
    two ends. ``breaking_bus`` and ``making_bus`` name the end each one belongs
    to, ``bus`` the end that governs. Fuses are judged on breaking capacity
    only (never making); disconnectors (DS) and load-break switches (LBS) stay
    unjudged. Pure function: it never mutates ``grid`` or ``sc_result``.
    """
    margin = float(margin_percent) / 100.0
    duties = sc_result.short_circuit or {}
    buses_by_id = {b.id: b for b in grid.buses}
    rows: list[dict] = []
    for switch in sorted(grid.switches, key=lambda item: item.id):
        if switch.kind not in ("CB", "FUSE"):
            continue
        is_bus_switch = switch.element_type == "bus"
        if is_bus_switch:
            br_bus, br_fault = _worst_bus_switch_end(switch, duties)
            mk_bus, mk_fault = _worst_bus_switch_end(switch, duties, by_peak=True)
        else:
            br_bus = mk_bus = switch.bus
            br_fault = mk_fault = duties.get(switch.bus)
        br_ikss = (
            float(br_fault.ikss_ka)
            if br_fault is not None
            and br_fault.ikss_ka is not None
            and math.isfinite(br_fault.ikss_ka)
            else None
        )
        mk_ip = (
            float(mk_fault.ip_ka)
            if mk_fault is not None
            and mk_fault.ip_ka is not None
            and math.isfinite(mk_fault.ip_ka)
            else None
        )
        checked_bus = br_bus or mk_bus or switch.bus
        side_label = _side_label(buses_by_id, checked_bus) if is_bus_switch else None
        is_fuse = switch.kind == "FUSE"
        row = {
            "switch_id": switch.id,
            "kind": switch.kind,
            "bus": checked_bus,
            "breaking_bus": br_bus,
            "making_bus": mk_bus,
            "element": switch.element,
            "ikss_ka": None,
            "ip_ka": None,
            "rated_breaking_ka": switch.rated_breaking_ka,
            "rated_making_ka": None if is_fuse else switch.rated_making_ka,
            "breaking_utilization_percent": None,
            "making_utilization_percent": None,
            "status": "no-duty",
            "message": "",
        }
        if br_fault is None and mk_fault is None:
            row["message"] = _duty_message(switch.kind, "no-duty", side_label)
            rows.append(row)
            continue
        row["ikss_ka"] = br_ikss
        ip_missing = mk_ip is None
        row["ip_ka"] = mk_ip
        duty_missing = br_ikss is None
        if duty_missing or switch.rated_breaking_ka is None:
            row["status"] = "no-duty" if duty_missing else "no-rating"
            row["message"] = _duty_message(switch.kind, row["status"], side_label)
            rows.append(row)
            continue
        br_util = 100.0 * br_ikss / switch.rated_breaking_ka
        row["breaking_utilization_percent"] = br_util
        mk_util: float | None = None
        if not is_fuse and switch.rated_making_ka is not None and not ip_missing:
            mk_util = 100.0 * mk_ip / switch.rated_making_ka
            row["making_utilization_percent"] = mk_util
        if is_bus_switch and mk_util is not None and mk_util > br_util:
            checked_bus = mk_bus
            row["bus"] = checked_bus
            side_label = _side_label(buses_by_id, checked_bus)
        breaking_over = br_ikss > switch.rated_breaking_ka
        making_over = mk_util is not None and mk_util > 100.0
        breaking_near = br_ikss > (1.0 - margin) * switch.rated_breaking_ka
        making_near = mk_util is not None and mk_util > (1.0 - margin) * 100.0
        if breaking_over or making_over:
            row["status"] = "critical"
        elif breaking_near or making_near:
            row["status"] = "warning"
        elif not is_fuse and switch.rated_making_ka is not None and ip_missing:
            row["status"] = "making-not-checked"
        else:
            row["status"] = "ok"
        row["message"] = _duty_message(switch.kind, row["status"], side_label)
        if mk_util is not None and br_bus != mk_bus:
            row["message"] += (
                f" The breaking current of {br_ikss:.2f} kA is on the {_side_label(buses_by_id, br_bus)}"
                f" side, the peak of {mk_ip:.2f} kA on the {_side_label(buses_by_id, mk_bus)} side."
            )
        rows.append(row)
    return rows
