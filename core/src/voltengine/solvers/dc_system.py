"""Stationary DC systems: battery sizing, charger sizing, DC drop and fault current.

* Battery (lead-acid, Ni-Cd): IEEE Std 485 / IEEE Std 1115 section method
  (random loads are not modelled separately: put them in the duty cycle).
  For each section S (periods 1..S) the cell size is
  F_S = sum_P (A_P - A_{P-1}) * Kt(T_P), T_P = time from the start of period P
  to the end of section S; the uncorrected size is max_S F_S, also checked
  against the random (momentary) load. Kt comes from ``battery.kt_curve`` (the
  manufacturer's discharge table, log-log interpolated), else the built-in
  published table selected by ``battery.kt_table`` or recommended by
  chemistry/end voltage (``kt_tables.py``; Eskom/IEEE/Tiza sources), else a
  Peukert model scaled from the rated capacity, reported as an assumption.
  The result is multiplied by the temperature correction, design margin and
  aging factor (IEEE 485 clause 6).
* Li-ion: energy/Ah based, usable window from float to end voltage (no Kt).
* Charger: IEEE Std 946, A = L + k C / H (k = 1.1 lead-acid, 1.4 Ni-Cd,
  1.05 Li-ion), L = continuous load, C = Ah removed, H = recharge time.
* DC network: radial, from each battery bus over ``dc_lines`` (two-conductor
  loop resistance), voltage at the end of discharge = cells * v_cell_end minus
  the drop of the peak downstream current; bolted fault current at each bus
  = float voltage / (battery internal R + path loop R).
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any

from voltengine.cgm.models import VoltGrid

# IEEE 485 Table 1 (vented lead-acid) cell-size correction factors, interpolated.
_TEMP_TABLE_C = [(-3.9, 1.52), (-1.1, 1.43), (1.7, 1.36), (4.4, 1.30), (7.2, 1.24), (10.0, 1.19),
                 (12.8, 1.14), (15.6, 1.11), (18.3, 1.07), (21.1, 1.04), (23.9, 1.01), (25.0, 1.00)]
_PEUKERT_K = {"lead_acid_vla": 1.25, "lead_acid_vrla": 1.20, "nicd": 1.10}
_RECHARGE_K = {"lead_acid_vla": 1.1, "lead_acid_vrla": 1.1, "nicd": 1.4, "li_ion": 1.05}


def temperature_factor(t_c: float) -> float:
    """IEEE 485 Table 1 cell-size correction (no credit above 25 C)."""
    if t_c >= 25.0:
        return 1.0
    pts = _TEMP_TABLE_C
    if t_c <= pts[0][0]:
        return pts[0][1]
    for (t0, f0), (t1, f1) in zip(pts, pts[1:]):
        if t0 <= t_c <= t1:
            return f0 + (f1 - f0) * (t_c - t0) / (t1 - t0)
    return 1.0


def kt_factor(battery, minutes: float) -> tuple[float, bool]:
    """Kt (rated Ah per discharge ampere) for a discharge of ``minutes``; (Kt, from_curve).

    Source order: ``battery.kt_curve`` (manufacturer), else the named/recommended
    built-in published table (``kt_tables``), else a Peukert model through the
    rated point (reported as an approximation by the caller).
    """
    curve = sorted(battery.kt_curve or [])
    if not curve:
        from voltengine.solvers.kt_tables import kt_points_for

        points, _name = kt_points_for(battery)
        curve = sorted(points or [])
    if curve:
        if len(curve) == 1 or minutes <= curve[0][0]:
            # Kt scales ~ linearly with time below the first tabulated point.
            t0, k0 = curve[0]
            return (k0 * minutes / t0 if minutes < t0 else k0), True
        if minutes >= curve[-1][0]:
            t0, k0 = curve[-2]
            t1, k1 = curve[-1]
        else:
            for (t0, k0), (t1, k1) in zip(curve, curve[1:]):
                if t0 <= minutes <= t1:
                    break
        slope = math.log(k1 / k0) / math.log(t1 / t0)
        return k0 * (minutes / t0) ** slope, True
    # Peukert: I^k t = const through the rated point (C_rated over T_rated hours).
    k = _PEUKERT_K.get(battery.chemistry, 1.2)
    t_h = minutes / 60.0
    t_r = float(battery.capacity_rate_h)
    # I(t) = (C/T_r) * (T_r/t)^(1/k)  ->  Kt = C / I(t) = T_r * (t/T_r)^(1/k)
    return t_r * (t_h / t_r) ** (1.0 / k), False


def _profile(grid: VoltGrid, bus: str, voltage: float) -> tuple[list[tuple[float, float, float]], float, list[str]]:
    """Sum of all non-momentary loads as (start, end, A) periods, plus the random load."""
    notes: list[str] = []
    events: set[float] = set()
    steps: list[tuple[float, float, float]] = []
    random_a = 0.0
    for load in grid.dc_loads:
        if load.dc_bus != bus:
            continue
        for s in load.duty_cycle:
            amps = s.current_a if s.current_a is not None else (s.power_w or 0.0) / voltage
            steps.append((s.start_min, s.start_min + s.duration_min, amps))
            events.update((s.start_min, s.start_min + s.duration_min))
    times = sorted(events)
    periods = []
    for t0, t1 in zip(times, times[1:]):
        a = sum(amp for (s0, s1, amp) in steps if s0 <= t0 and s1 >= t1)
        periods.append((t0, t1, a))
    if periods and periods[0][0] > 0:
        notes.append("duty cycle does not start at t = 0; time before the first step is unloaded")
    return periods, random_a, notes


def size_battery(grid: VoltGrid, battery, recharge_hours: float = 8.0) -> dict[str, Any]:
    v_end = battery.cells * battery.v_cell_end
    periods, random_a, notes = _profile(grid, battery.dc_bus, v_end)
    duty_ah = sum(a * (t1 - t0) / 60.0 for t0, t1, a in periods)
    peak = max((a for *_, a in periods), default=0.0)
    temp = temperature_factor(battery.temperature_c) if battery.chemistry != "li_ion" else 1.0
    from_curve = True
    kt_source_label = "manufacturer curve"
    sections: list[float] = []
    if battery.chemistry == "li_ion":
        usable = 0.8
        uncorrected = duty_ah / usable
        notes.append("Li-ion: Ah-based sizing with 80 % usable depth of discharge (no IEEE 485 Kt method)")
    else:
        prev_a = 0.0
        amps = [a for *_, a in periods]
        for s in range(len(periods)):
            t_end = periods[s][1]
            f = 0.0
            prev_a = 0.0
            for p in range(s + 1):
                t_from = periods[p][0]
                kt, cur = kt_factor(battery, t_end - t_from)
                from_curve = from_curve and cur
                f += (amps[p] - prev_a) * kt
                prev_a = amps[p]
            sections.append(f)
        uncorrected = max(sections, default=0.0)
        if random_a > 0:
            kt1, cur = kt_factor(battery, 1.0)
            from_curve = from_curve and cur
            uncorrected += random_a * kt1
        if not from_curve:
            notes.append(
                f"no kt_curve: Kt from a Peukert model (k = {_PEUKERT_K.get(battery.chemistry, 1.2)}) "
                f"through the {battery.capacity_rate_h:g} h rating; enter the manufacturer's Kt table for design"
            )
        elif not battery.kt_curve:
            from voltengine.solvers.kt_tables import get_kt_table, kt_points_for, table_serves_chemistry

            _points, table_name = kt_points_for(battery)
            if table_name:
                table = get_kt_table(table_name)
                kt_source_label = f"built-in table {table_name}"
                notes.append(
                    f"Kt from built-in published table {table_name} ({table['source']}); "
                    "verify against the selected manufacturer's discharge table for final design"
                )
                if not table_serves_chemistry(table, battery.chemistry):
                    notes.append(
                        f"table {table_name} is for {table['chemistry']} cells but the battery chemistry "
                        f"is {battery.chemistry}"
                    )
                if abs(table["v_cell_end"] - battery.v_cell_end) > 0.03:
                    notes.append(
                        f"table {table_name} is rated to {table['v_cell_end']} V/cell but the battery "
                        f"v_cell_end is {battery.v_cell_end} V/cell"
                    )
                base_rate = table.get("capacity_rate_h")
                if base_rate is not None and float(battery.capacity_rate_h) != float(base_rate):
                    notes.append(
                        f"required Ah is at the table's {base_rate:g} h rating; battery capacity_rate_h is "
                        f"{battery.capacity_rate_h:g} h — set capacity_rate_h to the table base (or convert) "
                        "before comparing installed Ah"
                    )
            else:
                kt_source_label = "approximation"
    required = uncorrected * temp * battery.design_margin * battery.aging_factor
    return {
        "battery_id": battery.id,
        "chemistry": battery.chemistry,
        "duty_ah": duty_ah,
        "peak_a": peak,
        "random_load_a": random_a,
        "periods": [{"start_min": t0, "end_min": t1, "current_a": a} for t0, t1, a in periods],
        "section_sizes_ah": sections,
        "uncorrected_ah": uncorrected,
        "temperature_factor": temp,
        "design_margin": battery.design_margin,
        "aging_factor": battery.aging_factor,
        "required_ah": required,
        "installed_ah": battery.capacity_ah,
        "passed": battery.capacity_ah >= required,
        "kt_source": kt_source_label if battery.chemistry != "li_ion" else "approximation",
        "assumptions": notes,
    }


def size_charger(grid: VoltGrid, charger, recharge_hours: float = 8.0) -> dict[str, Any]:
    battery = next((b for b in grid.batteries if b.dc_bus == charger.dc_bus), None)
    if battery is None:
        raise ValueError(f"No battery on charger DC bus {charger.dc_bus}")
    v_float = battery.cells * battery.v_cell_float
    continuous = 0.0
    for load in grid.dc_loads:
        if load.dc_bus == charger.dc_bus and load.kind == "continuous" and load.duty_cycle:
            continuous += max(
                (s.current_a if s.current_a is not None else (s.power_w or 0.0) / v_float) for s in load.duty_cycle
            )
    periods, random_a, _ = _profile(grid, charger.dc_bus, battery.cells * battery.v_cell_end)
    removed = sum(a * (t1 - t0) / 60.0 for t0, t1, a in periods) + random_a / 60.0
    k = _RECHARGE_K.get(battery.chemistry, 1.1)
    required = continuous + k * removed / recharge_hours
    return {
        "charger_id": charger.id,
        "continuous_load_a": continuous,
        "removed_ah": removed,
        "recharge_hours": recharge_hours,
        "recharge_factor": k,
        "required_a": required,
        "rated_a": charger.rated_a,
        "ac_input_kva": charger.rated_a * v_float / (charger.efficiency_percent / 100.0) / 1000.0,
        "passed": charger.rated_a >= required,
        "assumptions": [f"IEEE 946: A = L + {k} C / H"],
    }


def _radial_paths(grid: VoltGrid, root: str) -> tuple[dict[str, float], dict[str, str | None], dict[str, Any]]:
    """Loop resistance from root to each DC bus, parent bus and line used."""
    adj: dict[str, list[tuple[str, Any]]] = {}
    for ln in grid.dc_lines:
        if not ln.in_service:
            continue
        adj.setdefault(ln.from_dc_bus, []).append((ln.to_dc_bus, ln))
        adj.setdefault(ln.to_dc_bus, []).append((ln.from_dc_bus, ln))
    r_loop = {root: 0.0}
    parent: dict[str, str | None] = {root: None}
    via: dict[str, Any] = {}
    q = deque([root])
    while q:
        u = q.popleft()
        for v, ln in adj.get(u, ()):
            if v not in r_loop:
                r_loop[v] = r_loop[u] + 2.0 * ln.length_m / 1000.0 * ln.r_ohm_per_km
                parent[v] = u
                via[v] = ln
                q.append(v)
    return r_loop, parent, via


def solve_dc_system(grid: VoltGrid, recharge_hours: float = 8.0) -> dict[str, Any]:
    battery_rows = {b.id: size_battery(grid, b, recharge_hours) for b in grid.batteries}
    charger_rows = {c.id: size_charger(grid, c, recharge_hours) for c in grid.chargers}
    buses: dict[str, dict[str, Any]] = {b.id: {"vn_v": b.vn_v} for b in grid.dc_buses}
    lines: dict[str, dict[str, Any]] = {}
    faults: dict[str, float | None] = {}
    messages: list[str] = []
    for bat in grid.batteries:
        r_loop, parent, via = _radial_paths(grid, bat.dc_bus)
        v_float = bat.cells * bat.v_cell_float
        v_end = bat.cells * bat.v_cell_end
        r_bat = (bat.internal_r_mohm or 0.0) * 1e-3 * bat.cells
        if bat.internal_r_mohm is None:
            messages.append(f"battery {bat.id}: no internal_r_mohm; fault currents are limited by cables only")
        # Peak current drawn at each bus, then accumulated up the tree.
        peak_at: dict[str, float] = {}
        for load in grid.dc_loads:
            if load.dc_bus in r_loop and load.duty_cycle:
                peak_at[load.dc_bus] = peak_at.get(load.dc_bus, 0.0) + max(
                    (s.current_a if s.current_a is not None else (s.power_w or 0.0) / v_end) for s in load.duty_cycle
                )
        downstream = dict(peak_at)
        for bus in sorted(r_loop, key=lambda b: -r_loop[b]):
            par = parent[bus]
            if par is not None:
                downstream[par] = downstream.get(par, 0.0) + downstream.get(bus, 0.0)
        v_bus: dict[str, float] = {bat.dc_bus: v_end}
        for bus in sorted(r_loop, key=lambda b: r_loop[b]):
            par = parent[bus]
            if par is None:
                continue
            ln = via[bus]
            i = downstream.get(bus, 0.0)
            r = 2.0 * ln.length_m / 1000.0 * ln.r_ohm_per_km
            v_bus[bus] = v_bus[par] - i * r
            lines[ln.id] = {"current_a": i, "drop_v": i * r, "loading_percent": 100.0 * i / ln.max_i_a}
        for bus, r in r_loop.items():
            ik = v_float / (r_bat + r) if r_bat + r > 0 else None
            faults[bus] = ik
            row = buses.setdefault(bus, {})
            row.update(
                battery=bat.id,
                v_float_v=v_float,
                v_end_of_discharge_v=v_bus.get(bus),
                drop_percent=(100.0 * (v_end - v_bus[bus]) / v_end) if bus in v_bus and v_end else None,
                ik_a=ik,
            )
    per_bus: dict[str, list[str]] = {}
    for bat in grid.batteries:
        per_bus.setdefault(bat.dc_bus, []).append(bat.id)
    for bus, bats in per_bus.items():
        if len(bats) > 1:
            messages.append(
                f"DC bus {bus} has {len(bats)} batteries ({', '.join(bats)}): each is sized for the whole duty "
                "cycle of the bus (conservative for parallel strings)"
            )
    for bus in buses:
        if "battery" not in buses[bus]:
            messages.append(f"DC bus {bus} is not connected to a battery")
    return {
        "batteries": battery_rows,
        "chargers": charger_rows,
        "buses": buses,
        "lines": lines,
        "short_circuit_a": faults,
        "messages": messages,
        "assumptions": [
            "radial DC network; peak load currents for the end-of-discharge voltage drop",
            "bolted DC fault: float voltage over battery internal plus loop cable resistance",
        ],
    }
