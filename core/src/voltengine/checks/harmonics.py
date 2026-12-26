"""Harmonic frequency scan (voltage distortion at buses).

Two methods are provided:

1. ``harmonic_scan`` — simplified screening scan (magnitude-only, conservative).
   All harmonic current injections are treated as magnitude-only (phase = 0
   reference) and voltages are summed as absolute magnitudes, which yields
   conservative (high-side) THD estimates compared to a phasor-accurate scan.

2. ``harmonic_frequency_scan`` — phasor-accurate frequency scan (new in D2).
   Solves Zbus * I_h per harmonic order with complex current injections,
   producing complex bus harmonic voltages. THD is computed by quadrature
   summation of |V_h|. Driving-point impedance Z(h) at injection buses and
   resonance peaks (local maxima of |Z| across orders) are also reported.

Approximations (documented explicitly, apply to both unless noted):
- No load harmonic damping (loads are open-circuit at harmonic frequencies).
- No resonance modelling beyond network impedance (no frequency sweep).
- Transformer magnetising impedance neglected.
- Shunt capacitors: susceptance scaled by harmonic order h (B_h = h * B_1);
  reactors and resistive shunts are kept at fundamental values.
  (Grid shunt elements from the model are skipped to avoid sign ambiguity
  between capacitive/inductive; only branch charging capacitance is scaled.)
- Skin effect on branch resistance: R(h) = R_1 * sqrt(h).
- Inductive reactance scales linearly: X(h) = X_1 * h.
- Transformer leakage: same scaling (R*sqrt(h), X*h).
- External grid / generator source impedance: R_s + j*h*X_s.
- Motors (``grid.motors``): in-service motors are modelled as linear shunts to
  earth regardless of ``loading_percent``, not as sources. Induction motors
  use locked-rotor impedance ``|Z_1| = 1 / lrc_pu`` on rated MVA
  ``pn_mech_mw / (efficiency_percent / 100) / cos_phi`` and rated voltage
  (``motor.vn_kv`` or the bus voltage), with R/X from ``motor.rx`` or IEC
  60909 defaults, converted to the bus voltage base and 100 MVA base.
  Synchronous motors use ``X_1 = xdss_pu`` (or ``1 / lrc_pu`` when unset)
  with R/X from ``motor.rx`` or IEC 60909 synchronous defaults. Both scale with
  harmonic order as ``Z(h) = R_1 * sqrt(h) + j * h * X_1``. Loads with
  ``kind="motor"`` stay open-circuit.
- The fundamental-frequency load current of motors belongs in the maximum load
  current IL of the IEEE 519 check at fundamental frequency, which the app
  already does; this module uses motors only as an impedance and adds no
  harmonic current for them, so nothing is counted twice.
- Prefault voltage is nominal (1.0 p.u. phase-to-ground); no load-flow voltage.
- Three-phase balanced system only; zero/negative sequence not modelled.

Use for screening and order-of-magnitude estimates only.
"""

from __future__ import annotations

import copy
import math
from typing import TYPE_CHECKING

import numpy as np

from voltengine.solvers.bus_fusion import expand_bus_results, fuse_buses, name_some

if TYPE_CHECKING:
    from voltengine.cgm.models import VoltGrid

_BASE_MVA = 100.0
_DEFAULT_ORDERS = (5, 7, 11, 13, 17, 19, 23, 25)


def _open_branches(grid: "VoltGrid") -> set[tuple[str, str]]:
    opened = set()
    for switch in grid.switches:
        if switch.closed or switch.element_type == "bus":
            continue
        opened.add((switch.element_type, switch.element))
    return opened


def _build_ybus_harmonic(
    grid: "VoltGrid",
    h: int,
    case: str = "max",
) -> tuple[list[str], dict[str, float], np.ndarray, set[str], list[str]]:
    """Build per-unit Ybus for harmonic order h on 100 MVA base.

    Returns (bus_ids, vn_kv_map, Ybus, source_buses, errors).
    """
    buses = [bus for bus in grid.buses if bus.in_service]
    index = {bus.id: i for i, bus in enumerate(buses)}
    vn = {bus.id: bus.vn_kv for bus in buses}
    n = len(buses)
    ybus = np.zeros((n, n), dtype=complex)
    errors: list[str] = []

    def add_branch(a: str, b: str, z_pu: complex) -> None:
        if a not in index or b not in index or abs(z_pu) == 0:
            return
        y = 1.0 / z_pu
        ia, ib = index[a], index[b]
        ybus[ia, ia] += y
        ybus[ib, ib] += y
        ybus[ia, ib] -= y
        ybus[ib, ia] -= y

    def add_shunt(bus_id: str, z_pu: complex) -> None:
        if bus_id in index and abs(z_pu) != 0:
            ybus[index[bus_id], index[bus_id]] += 1.0 / z_pu

    def z_pu_from_ohm(z_ohm: complex, vn_kv: float) -> complex:
        return z_ohm * _BASE_MVA / (vn_kv * vn_kv)

    opened = _open_branches(grid)
    sqrt_h = math.sqrt(h)

    for line in grid.lines:
        if not line.in_service or ("line", line.id) in opened:
            continue
        r1 = line.r_ohm_per_km * line.length_km / max(line.parallel, 1)
        x1 = line.x_ohm_per_km * line.length_km / max(line.parallel, 1)
        z_ohm = complex(r1 * sqrt_h, x1 * h)
        add_branch(line.from_bus, line.to_bus, z_pu_from_ohm(z_ohm, vn.get(line.from_bus, 1.0)))

    for trafo in grid.transformers:
        if not trafo.in_service or ("transformer", trafo.id) in opened:
            continue
        r_pu_own = trafo.vkr_percent / 100.0
        x_pu_own = float(math.sqrt(max(trafo.vk_percent**2 - trafo.vkr_percent**2, 0.0))) / 100.0
        r_pu_h = r_pu_own * sqrt_h * _BASE_MVA / trafo.sn_mva
        x_pu_h = x_pu_own * h * _BASE_MVA / trafo.sn_mva
        z_pu = complex(r_pu_h, x_pu_h) / max(trafo.parallel, 1)
        add_branch(trafo.hv_bus, trafo.lv_bus, z_pu)

    source_buses: set[str] = set()
    for ext in grid.external_grids:
        if not ext.in_service or ext.bus not in index:
            continue
        s_sc = ext.s_sc_max_mva if case == "max" else ext.s_sc_min_mva
        if s_sc is None:
            errors.append(
                f"External grid {ext.id} has no {'s_sc_max_mva' if case == 'max' else 's_sc_min_mva'}."
            )
            continue
        rx = (ext.rx_max if case == "max" else ext.rx_min) or 0.0
        z_mag = _BASE_MVA / s_sc
        x_pu_1 = z_mag / float(math.sqrt(1.0 + rx * rx))
        r_pu_1 = rx * x_pu_1
        r_pu_h = r_pu_1
        x_pu_h = x_pu_1 * h
        add_shunt(ext.bus, complex(r_pu_h, x_pu_h))
        source_buses.add(ext.bus)

    for gen in grid.generators:
        if not gen.in_service or gen.bus not in index or gen.xdss_pu is None:
            continue
        x_pu_1 = gen.xdss_pu * _BASE_MVA / gen.sn_mva
        if gen.rdss_ohm:
            r_pu_1 = z_pu_from_ohm(complex(gen.rdss_ohm, 0.0), gen.vn_kv or vn[gen.bus]).real
        else:
            r_pu_1 = abs(complex(0.0, x_pu_1)) / 10.0
        r_pu_h = r_pu_1 * sqrt_h
        x_pu_h = x_pu_1 * h
        add_shunt(gen.bus, complex(r_pu_h, x_pu_h))
        source_buses.add(gen.bus)

    for sgen in grid.static_generators:
        if not sgen.in_service or sgen.bus not in index or not sgen.sn_mva:
            continue
        x_pu_1 = _BASE_MVA / (sgen.k_sc * sgen.sn_mva)
        r_pu_1 = x_pu_1 * 0.05
        r_pu_h = r_pu_1 * sqrt_h
        x_pu_h = x_pu_1 * h
        add_shunt(sgen.bus, complex(r_pu_h, x_pu_h))
        source_buses.add(sgen.bus)

    for storage in grid.storages:
        if not storage.in_service or storage.bus not in index or not storage.sn_mva:
            continue
        x_pu_1 = _BASE_MVA / (1.2 * storage.sn_mva)
        r_pu_1 = x_pu_1 * 0.05
        r_pu_h = r_pu_1 * sqrt_h
        x_pu_h = x_pu_1 * h
        add_shunt(storage.bus, complex(r_pu_h, x_pu_h))
        source_buses.add(storage.bus)

    active_motors = [m for m in grid.motors if m.in_service and m.bus in index]
    if active_motors:
        from voltengine.solvers.pandapower_bridge import _iec_motor_rx, iec_sync_motor_rx

        for motor in active_motors:
            vn_bus = vn[motor.bus]
            vn_motor = float(motor.vn_kv) if motor.vn_kv is not None else vn_bus
            s_mva = (
                float(motor.pn_mech_mw)
                / (float(motor.efficiency_percent) / 100.0)
                / float(motor.cos_phi)
            )
            if motor.kind == "induction":
                rx = _iec_motor_rx(motor, vn_motor)
                z_mag = 1.0 / float(motor.lrc_pu)
                x1_motor = z_mag / math.sqrt(1.0 + rx * rx)
                r1_motor = rx * x1_motor
            else:
                rx = (
                    float(motor.rx)
                    if motor.rx is not None
                    else iec_sync_motor_rx(motor, vn_motor)
                )
                x1_motor = (
                    float(motor.xdss_pu)
                    if motor.xdss_pu is not None
                    else 1.0 / float(motor.lrc_pu)
                )
                r1_motor = rx * x1_motor
            base_scale = (_BASE_MVA / s_mva) * (vn_motor / vn_bus) ** 2
            r1 = r1_motor * base_scale
            x1 = x1_motor * base_scale
            add_shunt(motor.bus, complex(r1 * sqrt_h, x1 * h))

    for line in grid.lines:
        if not line.in_service or ("line", line.id) in opened or line.c_nf_per_km == 0:
            continue
        vn_from = vn.get(line.from_bus, 1.0)
        b_1 = (
            line.c_nf_per_km
            * 1e-9
            * 2
            * math.pi
            * float(grid.frequency_hz or 50.0)
            * line.length_km
            * max(line.parallel, 1)
        )
        b_h = b_1 * h
        y_shunt = 1j * b_h * (vn_from * vn_from) / _BASE_MVA
        if line.from_bus in index:
            ybus[index[line.from_bus], index[line.from_bus]] += y_shunt / 2.0
        if line.to_bus in index:
            ybus[index[line.to_bus], index[line.to_bus]] += y_shunt / 2.0

    return [bus.id for bus in buses], vn, ybus, source_buses, errors


def _reachable(bus_ids: list[str], grid: "VoltGrid", source_buses: set[str]) -> set[str]:
    adjacency: dict[str, set[str]] = {bus_id: set() for bus_id in bus_ids}
    opened = _open_branches(grid)
    for line in grid.lines:
        if line.in_service and ("line", line.id) not in opened:
            adjacency.get(line.from_bus, set()).add(line.to_bus)
            adjacency.get(line.to_bus, set()).add(line.from_bus)
    for trafo in grid.transformers:
        if trafo.in_service and ("transformer", trafo.id) not in opened:
            adjacency.get(trafo.hv_bus, set()).add(trafo.lv_bus)
            adjacency.get(trafo.lv_bus, set()).add(trafo.hv_bus)
    seen = set(source_buses)
    frontier = list(source_buses)
    while frontier:
        node = frontier.pop()
        for neighbor in adjacency.get(node, ()):
            if neighbor not in seen:
                seen.add(neighbor)
                frontier.append(neighbor)
    return seen


def _motor_messages(grid: "VoltGrid") -> list[str]:
    live_buses = {bus.id for bus in grid.buses if bus.in_service}
    motors = [m for m in grid.motors if m.in_service and m.bus in live_buses]
    if not motors:
        return []
    messages = [
        "Motors count as their locked-rotor or subtransient reactance times the harmonic order: "
        f"{name_some(grid, (m.id for m in motors))}. "
        "A motor fed by a frequency converter does not act like this: "
        "take it out of service in this study. With motors switched off the distortion can be higher."
    ]
    no_xdss = [m for m in motors if m.kind == "synchronous" and m.xdss_pu is None]
    if no_xdss:
        messages.append(
            "No subtransient reactance was entered, so the locked-rotor current was used: "
            f"{name_some(grid, (m.id for m in no_xdss))}."
        )
    return messages


def harmonic_scan(
    grid: "VoltGrid",
    injections: dict[str, dict[int, float]],
    case: str = "max",
) -> dict:
    """Harmonic voltage scan at all buses.

    Parameters
    ----------
    grid:
        VoltGrid with buses, branches, sources, and shunt charging.
    injections:
        Mapping ``bus_id -> {harmonic_order (int >= 2): current_A_rms}``.
        Current magnitudes are phase-neutral rms values. All phases are
        referenced to 0 degrees; the scan sums absolute voltage magnitudes
        (conservative, phase-agnostic).
    case:
        ``"max"`` or ``"min"`` for external grid source impedance selection.

    Returns
    -------
    dict with keys:
        - "orders": sorted list of harmonic orders found in injections
        - "buses": {bus_id: {"thd_voltage_percent": float,
                              "v_harmonics": {h: volts_phase_neutral},
                              "worst_order": int or None}}
        - "messages": list of info/warning strings
    """
    all_orders = set()
    for bus_inj in injections.values():
        for h in bus_inj:
            if not isinstance(h, int) or h < 2:
                raise ValueError(f"Harmonic order must be int >= 2, got {h!r}")
            all_orders.add(h)
    orders = sorted(all_orders)
    if not orders:
        return {"orders": [], "buses": {}, "messages": ["No harmonic orders provided."]}

    bus_ids_all = {bus.id for bus in grid.buses if bus.in_service}
    for bus_id in injections:
        if bus_id not in bus_ids_all:
            raise ValueError(f"Injection bus {bus_id!r} not found in grid")

    fusion = fuse_buses(grid)
    work_grid = fusion.reduced_grid
    if fusion.merged_switch_count > 0:
        work_injections: dict[str, dict[int, float]] = {}
        for bus_id, per_order in injections.items():
            rep = fusion.bus_map[bus_id]
            bucket = work_injections.setdefault(rep, {})
            for h, mag in per_order.items():
                bucket[h] = bucket.get(h, 0.0) + float(mag)
    else:
        work_injections = injections

    results: dict[str, dict] = {}
    messages: list[str] = []
    vn: dict[str, float] = {}

    for h in orders:
        bus_ids, vn, ybus, source_buses, errors = _build_ybus_harmonic(work_grid, h, case)
        if errors:
            messages.extend(f"Order {h}: {e}" for e in errors)
        if not source_buses:
            messages.append(f"Order {h}: no source impedance found; skipping.")
            continue

        reachable = _reachable(bus_ids, work_grid, source_buses)
        keep = [i for i, bid in enumerate(bus_ids) if bid in reachable]
        isolated_reps = set(bus_ids) - reachable
        if fusion.merged_switch_count > 0:
            isolated = sorted(
                bid for bid in bus_ids_all if fusion.bus_map[bid] in isolated_reps
            )
        else:
            isolated = sorted(isolated_reps)
        if isolated:
            messages.append(f"Order {h}: buses without source path (skipped): {isolated}")
        if not keep:
            continue

        reduced = ybus[np.ix_(keep, keep)]
        try:
            zbus = np.linalg.inv(reduced)
        except np.linalg.LinAlgError:
            zbus = np.linalg.pinv(reduced)

        i_pu = np.zeros(len(keep), dtype=complex)
        for pos, bus_id in enumerate([bus_ids[i] for i in keep]):
            if bus_id in work_injections and h in work_injections[bus_id]:
                i_a = work_injections[bus_id][h]
                vn_kv = vn[bus_id]
                i_base_a = _BASE_MVA * 1e6 / (math.sqrt(3.0) * vn_kv * 1e3)
                i_pu[pos] = i_a / i_base_a

        v_pu = zbus @ i_pu

        for pos, bus_id in enumerate([bus_ids[i] for i in keep]):
            v_h_pu = abs(v_pu[pos])
            vn_kv = vn[bus_id]
            v_h_v = v_h_pu * (vn_kv * 1e3 / math.sqrt(3.0))
            if bus_id not in results:
                results[bus_id] = {"v_harmonics": {}, "thd_sq_sum": 0.0}
            results[bus_id]["v_harmonics"][h] = float(v_h_v)
            results[bus_id]["thd_sq_sum"] += v_h_v * v_h_v

    for bus_id in list(results.keys()):
        vn_kv = vn.get(bus_id, 0.0)
        if vn_kv == 0.0:
            del results[bus_id]
            continue
        v_fund_v = vn_kv * 1e3 / math.sqrt(3.0)
        thd = math.sqrt(results[bus_id]["thd_sq_sum"]) / v_fund_v * 100.0
        results[bus_id]["thd_voltage_percent"] = float(thd)
        v_harm = results[bus_id]["v_harmonics"]
        worst = max(v_harm, key=v_harm.get) if v_harm else None
        results[bus_id]["worst_order"] = worst
        del results[bus_id]["thd_sq_sum"]

    if fusion.merged_switch_count > 0:
        results = expand_bus_results(results, fusion.bus_map, only_buses=bus_ids_all)

    for bus_id in bus_ids_all:
        if bus_id not in results:
            results[bus_id] = {
                "thd_voltage_percent": 0.0,
                "v_harmonics": {},
                "worst_order": None,
            }

    messages.append(
        "Simplified frequency scan: no load damping, no resonance sweep, "
        "phases aligned worst-case, nominal prefault voltage, shunt capacitors "
        "scaled by h (grid shunt elements skipped). Conservative THD estimate."
    )
    messages.extend(_motor_messages(grid))

    return {
        "orders": orders,
        "buses": results,
        "messages": messages,
    }


def harmonic_frequency_scan(
    grid: "VoltGrid",
    injections: dict[str, dict[int, float]],
    angles: dict[str, dict[int, float]] | None = None,
    orders: list[int] | None = None,
    case: str = "max",
    fundamental_angles: dict[str, float] | None = None,
) -> dict:
    """Phasor-accurate harmonic frequency scan (D2).

    Parameters
    ----------
    grid:
        VoltGrid with buses, branches, sources, and shunt charging.
    injections:
        Mapping ``bus_id -> {harmonic_order (int >= 2): current_A_rms}``.
        Current magnitudes are phase-neutral rms values.
    angles:
        Optional mapping ``bus_id -> {harmonic_order: angle_degrees}`` for
        injection phase angles. When not supplied, the negative of the
        fundamental bus voltage angle from a prior load flow is used
        (via ``fundamental_angles``), else 0 degrees.
    orders:
        Harmonic orders to sweep. Defaults to (5, 7, 11, 13, 17, 19, 23, 25).
    case:
        ``"max"`` or ``"min"`` for external grid source impedance selection.
    fundamental_angles:
        Optional mapping ``bus_id -> angle_degrees`` from a load flow result
        (bus voltage angles). When provided and no angle is given in
        ``angles`` for a specific bus/order, the injection angle defaults to
        the negative of this fundamental angle (convention: current lags
        voltage for lagging PF harmonic sources).

    Returns
    -------
    dict with keys:
        - "orders": sorted list of harmonic orders swept
        - "buses": {bus_id: {"thd_voltage_percent": float,
                              "v_harmonics": {h: {"magnitude_v": float, "angle_deg": float}},
                              "worst_order": int or None,
                              "v_harmonics_complex": {h: complex} (optional, pu)}}
        - "impedance_sweeps": {bus_id: {h: {"z_dp_pu": complex, "z_dp_mag_pu": float}}}
          driving-point impedance at each injection bus per order
        - "resonance_peaks": list of {"bus_id": str, "order": int, "z_mag_pu": float}
          local maxima of |Z_dp| across swept orders per injection bus
        - "method": "phasor"
        - "notes": list of info/warning strings documenting assumptions/limits
    """
    if orders is None:
        orders = list(_DEFAULT_ORDERS)
    else:
        orders = sorted(set(int(h) for h in orders))
        for h in orders:
            if h < 2:
                raise ValueError(f"Harmonic order must be int >= 2, got {h}")

    if angles is None:
        angles = {}

    bus_ids_all = {bus.id for bus in grid.buses if bus.in_service}
    for bus_id in injections:
        if bus_id not in bus_ids_all:
            raise ValueError(f"Injection bus {bus_id!r} not found in grid")

    normalized_injections: dict[str, dict[int, float]] = {}
    for bus_id, per_order in injections.items():
        normalized: dict[int, float] = {}
        for h, mag in per_order.items():
            if isinstance(h, bool):
                raise ValueError(f"Harmonic order must be int >= 2, got {h!r}")
            try:
                hi = int(h)
            except (TypeError, ValueError):
                raise ValueError(f"Harmonic order must be int >= 2, got {h!r}") from None
            if hi != h and not (isinstance(h, str) and h.strip().lstrip("-").isdigit()):
                raise ValueError(f"Harmonic order must be int >= 2, got {h!r}")
            if hi < 2:
                raise ValueError(f"Harmonic order must be int >= 2, got {h!r}")
            normalized[hi] = float(mag)
        normalized_injections[bus_id] = normalized
    injections = normalized_injections

    # Determine injection angles per bus per order
    inj_angles: dict[str, dict[int, float]] = {}
    for bus_id, per_order in injections.items():
        inj_angles[bus_id] = {}
        for h, mag in per_order.items():
            if bus_id in angles and h in angles[bus_id]:
                inj_angles[bus_id][h] = float(angles[bus_id][h])
            elif fundamental_angles and bus_id in fundamental_angles:
                inj_angles[bus_id][h] = -float(fundamental_angles[bus_id])
            else:
                inj_angles[bus_id][h] = 0.0

    fusion = fuse_buses(grid)
    work_grid = fusion.reduced_grid
    if fusion.merged_switch_count > 0:
        complex_sum: dict[str, dict[int, complex]] = {}
        for bus_id, per_order in injections.items():
            rep = fusion.bus_map[bus_id]
            bucket = complex_sum.setdefault(rep, {})
            for h, mag in per_order.items():
                ang_rad = math.radians(inj_angles[bus_id][h])
                bucket[h] = bucket.get(h, 0j) + mag * complex(
                    math.cos(ang_rad), math.sin(ang_rad)
                )
        work_injections: dict[str, dict[int, float]] = {}
        work_angles: dict[str, dict[int, float]] = {}
        for rep, per_order in complex_sum.items():
            work_injections[rep] = {h: abs(z) for h, z in per_order.items()}
            work_angles[rep] = {
                h: math.degrees(math.atan2(z.imag, z.real)) for h, z in per_order.items()
            }
    else:
        work_injections = injections
        work_angles = inj_angles

    results: dict[str, dict] = {}
    impedance_sweeps: dict[str, dict[int, dict]] = {}
    resonance_peaks: list[dict] = []
    messages: list[str] = []
    vn: dict[str, float] = {}

    for h in orders:
        bus_ids, vn, ybus, source_buses, errors = _build_ybus_harmonic(work_grid, h, case)
        if errors:
            messages.extend(f"Order {h}: {e}" for e in errors)
        if not source_buses:
            messages.append(f"Order {h}: no source impedance found; skipping.")
            continue

        reachable = _reachable(bus_ids, work_grid, source_buses)
        keep = [i for i, bid in enumerate(bus_ids) if bid in reachable]
        isolated_reps = set(bus_ids) - reachable
        if fusion.merged_switch_count > 0:
            isolated = sorted(
                bid for bid in bus_ids_all if fusion.bus_map[bid] in isolated_reps
            )
        else:
            isolated = sorted(isolated_reps)
        if isolated:
            messages.append(f"Order {h}: buses without source path (skipped): {isolated}")
        if not keep:
            continue

        reduced = ybus[np.ix_(keep, keep)]
        try:
            zbus = np.linalg.inv(reduced)
        except np.linalg.LinAlgError:
            zbus = np.linalg.pinv(reduced)

        # Build complex injection vector
        i_pu = np.zeros(len(keep), dtype=complex)
        keep_bus_ids = [bus_ids[i] for i in keep]
        for pos, bus_id in enumerate(keep_bus_ids):
            if bus_id in work_injections and h in work_injections[bus_id]:
                i_a = work_injections[bus_id][h]
                vn_kv = vn[bus_id]
                i_base_a = _BASE_MVA * 1e6 / (math.sqrt(3.0) * vn_kv * 1e3)
                i_mag_pu = i_a / i_base_a
                angle_deg = work_angles.get(bus_id, {}).get(h, 0.0)
                i_pu[pos] = i_mag_pu * complex(math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg)))

        v_pu = zbus @ i_pu

        # Store complex voltages and magnitudes
        for pos, bus_id in enumerate(keep_bus_ids):
            v_h_pu = v_pu[pos]
            vn_kv = vn[bus_id]
            v_h_v = abs(v_h_pu) * (vn_kv * 1e3 / math.sqrt(3.0))
            angle_deg = math.degrees(math.atan2(v_h_pu.imag, v_h_pu.real))
            if bus_id not in results:
                results[bus_id] = {"v_harmonics": {}, "v_harmonics_complex": {}, "thd_sq_sum": 0.0}
            results[bus_id]["v_harmonics"][h] = {"magnitude_v": float(v_h_v), "angle_deg": float(angle_deg)}
            results[bus_id]["v_harmonics_complex"][h] = complex(v_h_pu)
            results[bus_id]["thd_sq_sum"] += v_h_v * v_h_v

        # Driving-point impedance at injection buses
        for bus_id in work_injections:
            if h in work_injections[bus_id] and bus_id in keep_bus_ids:
                idx = keep_bus_ids.index(bus_id)
                z_dp_pu = zbus[idx, idx]
                z_mag = abs(z_dp_pu)
                if bus_id not in impedance_sweeps:
                    impedance_sweeps[bus_id] = {}
                impedance_sweeps[bus_id][h] = {"z_dp_pu": complex(z_dp_pu), "z_dp_mag_pu": float(z_mag)}

    # Detect resonance peaks (local maxima of |Z_dp| across orders)
    for bus_id, sweep in impedance_sweeps.items():
        order_list = sorted(sweep.keys())
        for i, h in enumerate(order_list):
            z_mag = sweep[h]["z_dp_mag_pu"]
            is_peak = True
            if i > 0:
                prev_mag = sweep[order_list[i - 1]]["z_dp_mag_pu"]
                if z_mag <= prev_mag:
                    is_peak = False
            if i < len(order_list) - 1:
                next_mag = sweep[order_list[i + 1]]["z_dp_mag_pu"]
                if z_mag <= next_mag:
                    is_peak = False
            if is_peak:
                resonance_peaks.append({"bus_id": bus_id, "order": h, "z_mag_pu": float(z_mag)})

    # Compute THD per bus (quadrature sum of |V_h| / |V1|)
    for bus_id in list(results.keys()):
        vn_kv = vn.get(bus_id, 0.0)
        if vn_kv == 0.0:
            del results[bus_id]
            continue
        v_fund_v = vn_kv * 1e3 / math.sqrt(3.0)
        thd = math.sqrt(results[bus_id]["thd_sq_sum"]) / v_fund_v * 100.0
        results[bus_id]["thd_voltage_percent"] = float(thd)
        v_harm = results[bus_id]["v_harmonics"]
        worst = max(v_harm, key=lambda k: v_harm[k]["magnitude_v"]) if v_harm else None
        results[bus_id]["worst_order"] = worst
        del results[bus_id]["thd_sq_sum"]
        # Remove internal complex voltages from output (keep for debugging if needed)
        if "v_harmonics_complex" in results[bus_id]:
            del results[bus_id]["v_harmonics_complex"]

    if fusion.merged_switch_count > 0:
        results = expand_bus_results(results, fusion.bus_map, only_buses=bus_ids_all)
        orig_sweeps: dict[str, dict[int, dict]] = {}
        for orig_bus in injections:
            rep = fusion.bus_map[orig_bus]
            if rep in impedance_sweeps:
                orig_sweeps[orig_bus] = copy.deepcopy(impedance_sweeps[rep])
        impedance_sweeps = orig_sweeps
        orig_peaks: list[dict] = []
        for orig_bus in injections:
            rep = fusion.bus_map[orig_bus]
            for pk in resonance_peaks:
                if pk["bus_id"] == rep:
                    orig_peaks.append({**pk, "bus_id": orig_bus})
        resonance_peaks = orig_peaks

    for bus_id in bus_ids_all:
        if bus_id not in results:
            results[bus_id] = {
                "thd_voltage_percent": 0.0,
                "v_harmonics": {},
                "worst_order": None,
            }

    messages.append(
        "Phasor frequency scan (D2): solves Zbus*I_h per order with complex "
        "injections. No load damping, no resonance sweep beyond impedance scan, "
        "nominal prefault voltage, shunt capacitors scaled by h (grid shunt "
        "elements skipped). THD by quadrature sum of |V_h|. Resonance peaks are "
        "local maxima of |Z_dp| across swept orders only."
    )
    messages.extend(_motor_messages(grid))

    return {
        "orders": orders,
        "buses": results,
        "impedance_sweeps": impedance_sweeps,
        "resonance_peaks": resonance_peaks,
        "method": "phasor",
        "messages": messages,
    }
