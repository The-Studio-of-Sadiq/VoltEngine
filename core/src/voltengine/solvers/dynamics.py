"""Classical-model transient stability (multi-machine swing equations).

Honoured as an *RMS classical model*, NOT EMT: every in-service synchronous
machine is a constant-magnitude voltage behind its transient reactance (E'
behind x'd) swinging against a Kron-reduced network. External grids are a
constant voltage behind the impedance of their fault level, or an infinite bus
(fixed voltage at the busbar) when no fault level is entered. Loads are constant
shunt admittances from the initial load-flow operating point. The swing
equations are integrated with fixed-step RK4, rebuilding the reduced network for
every fault segment.

Documented approximations (RMS classical model, engineering study grade):
- Generator q comes from the load-flow bus balance (corrected for loads,
  motors, static generators, storages, and shunts on the bus) and is shared
  by MVA rating on buses without an external grid, so a no-fault case starts
  at equilibrium and delta stays flat. The p of a slack generator comes from
  the same balance. Where an external grid shares the bus
  or the balance cannot be determined, q falls back to gen.cos_phi
  (q = p * tan(acos(cos_phi)), or 0 when unset). Generator current at the
  terminal is I = conj(S / V) with S = p + jq on the 100 MVA base; internal
  voltage E = V + j * xd_100 * I.
- Pe at the internal node equals the LF-injected real power at t = 0 when
  the reduced network matches the load flow, so the no-fault case starts at an
  equilibrium and delta stays flat. A machine for which they differ is named
  in a message.
- Loads and motors are not dynamic: Yload = conj(S / 100) / |V|^2 at the LF
  voltage, folded into Ybus as fixed shunts (constant impedance approximation)
  with load scaling applied as in solvers/pandapower_bridge.py. Synchronous
  motors are converted to loads as well, not simulated as swinging machines.
- Network is branch-only: lines (r/x per km * length / parallel) and
  two-winding transformers (vk/vkr on own rating, converted to 100 MVA),
  as in solvers/ansi_sc.py, but WITHOUT source shunts. Line impedances use
  the from_bus voltage base, with half the line charging at each end.
  Transformers have their tap and off-nominal ratio; their magnetising
  branch is ignored.
- Transformer phase shifts are taken out of all angles, not put into the
  network: a winding shift must not count as rotor angle in the 180 deg test.
  Only a shift that does not cancel around a loop stays in the network.
- Fault windows add a shunt 1 / (j * z_pu) at the faulted bus (z_pu on the
  100 MVA base); a bolted fault (0 impedance) uses 1e-6 pu; the reduced
  matrix is rebuilt per segment.
- Swing: M_i = 2 * H_i * Sn_i / 100 (100 MVA base),
  omega_dot = (omega0 / M_i) * (Pm - Pe - D * omega_i), delta_dot = omega_i,
  omega0 = 2 * pi * frequency_hz, Pm_i = p / 100, all integrated with RK4.
- H, D and x'd come from machine_params ("H", "D", "xd_pu"), else from the
  generator, else a default that a message names. In machine_params D has the
  unit of the swing equation above (pu of 100 MVA per rad/s). The D of the
  generator, and its default of 1, is in pu power per pu speed on the machine
  base, as in dynamics_andes.py, so it is multiplied by Sn_i / (100 * omega0).
  Without x'd the study uses x''d.
- External-grid fault levels: ``grid_impedances`` converts ``s_sc_min_mva``
  (else ``s_sc_max_mva``) to ``|Z| = 100 / level`` pu on 100 MVA without IEC
  60909 factor ``c``, using ``rx_min`` with the minimum level or ``rx_max`` with
  the maximum level (falling back to the other one, else 0). Several
  in-service grids on one busbar combine in parallel; if any has no fault
  level, the busbar stays an ideal source. For a busbar with Z, the internal
  node behind Z is retained at ``E = V + Z * I``, where ``V`` is the load-flow
  bus voltage (with ``turn`` removed) and ``I = (ybus @ V_all)[bus]`` minus
  the generator currents ``conj(S / V)`` on that bus, so the run starts in
  balance even when unmodelled elements sit there. The angle of E is the
  reference angle for branch choice, ``out_of_step``, and spread.
- Angles are never wrapped. Each connected network is judged on its own
  against a centre: the external grid angle if present, else the average
  weighted by inertia constant times rating (the centre of inertia). A machine
  is lost if it is ever more than 180 deg from the centre, or if among the
  remaining machines (plus the grid angle when present) the largest difference
  at the end of the run exceeds 180 deg and the machine is more than 90 deg
  from the centre at the end. A swing passing 180 deg between two machines that
  returns is not a loss; a single machine without a grid has nothing to lose
  step with. There is no verdict for a machine that only a three-winding
  transformer connects to a supply, because that unit is not in the network.
"""

from __future__ import annotations

import math

import numpy as np

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.bus_fusion import live_network, name_some, reachable_buses, supply_buses
from voltengine.solvers.motor_loads import motor_impedance_note, motors_as_loads
from voltengine.solvers.studies import run_load_flow

_BASE_MVA = 100.0
_DEFAULT_H = 5.0
_DEFAULT_D = 1.0  # pu power per pu speed, machine base
_DEFAULT_XD_PU = 0.25
_BOLTED_FAULT_Z_PU = 1e-6
_PM_TOLERANCE = 1e-3  # of the machine rating
_SUPPORTED_FAULT_KEYS = frozenset(
    {"type", "bus", "time_s", "t_on", "t", "clear_time_s", "t_off", "tc", "impedance_pu", "z", "xf", "on"}
)


def _failure(message: str, earlier: list[str] | None = None) -> dict:
    return {
        "t": [],
        "machines": {},
        "stable": False,
        "max_delta_separation_deg": 0.0,
        "loss_of_synchronism": [],
        "messages": [*(earlier or []), message],
    }


def _load_power(ld) -> complex:
    """P + jQ in MW and Mvar that a load draws, from its phase values when it has them."""
    p = (ld.p_a_mw, ld.p_b_mw, ld.p_c_mw)
    q = (ld.q_a_mvar, ld.q_b_mvar, ld.q_c_mvar)
    if any(v is not None for v in (*p, *q)):
        s = complex(sum(v or 0.0 for v in p), sum(v or 0.0 for v in q))
    else:
        s = complex(ld.p_mw, ld.q_mvar)
    return s * float(ld.scaling)


def generator_powers_from_balance(grid: VoltGrid, lf) -> dict[str, tuple[float, float]]:
    """MW and Mvar of the synchronous generators, from the bus balance of the load flow ``lf``.

    ``grid`` has no motors and no closed bus switches (see ``motors_as_loads`` and
    ``live_network``). Q is shared by rating. P is the entered value, except for slack
    generators: they share what is left, which can be negative. Generators whose bus
    also has an external grid, or no load-flow result, are not in the answer.
    """
    vn = {b.id: float(b.vn_kv) for b in grid.buses}
    ext_buses = {eg.bus for eg in grid.external_grids if eg.in_service}
    by_bus: dict[str, list] = {}
    for g in grid.generators:
        if g.in_service and g.bus not in ext_buses:
            by_bus.setdefault(g.bus, []).append(g)

    powers: dict[str, tuple[float, float]] = {}
    for bus_id, bus_gens in by_bus.items():
        row = lf.buses.get(bus_id)
        if row is None or not all(math.isfinite(x) for x in (row.p_mw, row.q_mvar, row.vm_pu)):
            continue

        def here(items):
            return [el for el in items if el.in_service and el.bus == bus_id]

        # Load-flow bus power is net absorbed (absorbed - injected).
        total = -complex(row.p_mw, row.q_mvar)
        total += sum(_load_power(ld) for ld in here(grid.loads))
        total += sum(float(st.p_mw) for st in here(grid.storages))
        for sh in here(grid.shunts):
            v_ratio = float(row.vm_pu) * vn[bus_id] / float(sh.vn_kv or vn[bus_id])
            total += complex(sh.p_mw, sh.q_mvar) * v_ratio**2
        total -= sum(complex(sg.p_mw, sg.q_mvar) * float(sg.scaling) for sg in here(grid.static_generators))

        sn_all = sum(float(g.sn_mva) for g in bus_gens)
        sn_slack = sum(float(g.sn_mva) for g in bus_gens if g.slack)
        p_slack = total.real - sum(float(g.p_mw) for g in bus_gens if not g.slack)
        for g in bus_gens:
            p = p_slack * float(g.sn_mva) / sn_slack if g.slack else float(g.p_mw)
            powers[g.id] = (p, total.imag * float(g.sn_mva) / sn_all)
    return powers


def _winding_shifts(grid: VoltGrid, transformers: list, roots: list[str]) -> tuple[dict[str, float], dict[str, str]]:
    """How many degrees the transformers between a bus and its root turn the bus voltage back,
    and which root that is. The HV voltage leads the LV voltage by ``shift_degree``."""
    near: dict[str, list[tuple[str, float]]] = {b.id: [] for b in grid.buses if b.in_service}
    for ln in grid.lines:
        if ln.in_service and ln.from_bus in near and ln.to_bus in near:
            near[ln.from_bus].append((ln.to_bus, 0.0))
            near[ln.to_bus].append((ln.from_bus, 0.0))
    for tr in transformers:
        near[tr.hv_bus].append((tr.lv_bus, -float(tr.shift_degree)))
        near[tr.lv_bus].append((tr.hv_bus, float(tr.shift_degree)))
    turn: dict[str, float] = {}
    root_of: dict[str, str] = {}
    for root in (*roots, *near):
        if root in turn:
            continue
        turn[root], root_of[root] = 0.0, root
        todo = [root]
        while todo:
            bus = todo.pop(0)
            for other, step in near[bus]:
                if other not in turn:
                    turn[other], root_of[other] = turn[bus] + step, root
                    todo.append(other)
    return turn, root_of


FAULT_AT_GRID = (
    "The fault is on the busbar of the external grid. The study keeps the voltage there constant, so "
    "the fault hardly disturbs the machines and the result is too favourable. "
    "Enter the fault level of the grid, or fault another busbar."
)


def _external_grid_impedance(eg) -> tuple[complex, str, float] | None:
    """Return ``(z_pu_100, kind, level_mva)`` for an external grid, or ``None``."""
    if eg.s_sc_min_mva is not None:
        kind = "min"
        level = float(eg.s_sc_min_mva)
        rx = eg.rx_min if eg.rx_min is not None else eg.rx_max
    elif eg.s_sc_max_mva is not None:
        kind = "max"
        level = float(eg.s_sc_max_mva)
        rx = eg.rx_max if eg.rx_max is not None else eg.rx_min
    else:
        return None
    rx_val = 0.0 if rx is None else float(rx)
    z_mag = _BASE_MVA / level
    x = z_mag / math.sqrt(1.0 + rx_val * rx_val)
    return complex(rx_val * x, x), kind, level


def grid_impedances(grid: VoltGrid) -> tuple[dict[str, complex], list[str]]:
    """Equivalent impedance (pu on 100 MVA) per external-grid busbar and study messages.

    Uses ``s_sc_min_mva``, else ``s_sc_max_mva``, with ``|Z| = 100 / level``
    and no IEC 60909 voltage factor ``c``. Multiple grids on one busbar are
    combined in parallel; if any in-service grid on a busbar has no fault
    level, that busbar stays an ideal source with no impedance and no message.
    """
    live = {b.id for b in grid.buses if b.in_service}
    by_bus: dict[str, list] = {}
    for eg in grid.external_grids:
        if eg.in_service and eg.bus in live:
            by_bus.setdefault(eg.bus, []).append(eg)

    impedances: dict[str, complex] = {}
    by_kind: dict[str, list[str]] = {"min": [], "max": []}
    for bus_id, egs in by_bus.items():
        parsed = [_external_grid_impedance(eg) for eg in egs]
        if any(item is None for item in parsed):
            continue
        impedances[bus_id] = 1.0 / sum(1.0 / z for z, _, _ in parsed)
        for eg, (_, kind, level) in zip(egs, parsed):
            by_kind[kind].append(f"{eg.name or eg.id} ({level:g} MVA)")

    messages: list[str] = []
    if by_kind["min"]:
        messages.append(
            "The external grid is a constant voltage behind the impedance of its minimum fault "
            f"level: {', '.join(by_kind['min'])}."
        )
    if by_kind["max"]:
        messages.append(
            "The external grid is a constant voltage behind the impedance of its maximum fault "
            f"level, because no minimum is entered: {', '.join(by_kind['max'])}. "
            "A weaker grid would give a less favourable result."
        )
    return impedances, messages


def overrated_message(grid: VoltGrid, gens: list) -> list[str]:
    """Message naming the machines that give far more than their rating, as in imported benchmarks."""
    over = [g.id for g in gens if float(g.p_mw) > 1.2 * float(g.sn_mva)]
    if not over:
        return []
    return [
        f"These generators give more power than their rating: {name_some(grid, over)}. Inertia and "
        "reactance depend on the rating, so the result is wrong until the real rating is entered."
    ]


def _has_estimated_rating(gen) -> bool:
    tag = gen.tags.get("estimated_sn_mva")
    if tag is None:
        return False
    try:
        return math.isclose(float(tag), float(gen.sn_mva), rel_tol=1e-6, abs_tol=1e-9)
    except (TypeError, ValueError):
        return False


def estimated_rating_message(grid: VoltGrid, gens: list) -> list[str]:
    """Message naming the machines whose rating is still the estimated value."""
    est = [g.id for g in gens if _has_estimated_rating(g)]
    if not est:
        return []
    return [
        f"The rating of these generators is an estimate, not a published value: {name_some(grid, est)}. "
        "Inertia and reactance depend on it."
    ]


SWING_RECOVERED_MESSAGE = (
    "Two machines were more than 180 degrees apart during the swing but came back together, "
    "so this is not counted as loss of synchronism."
)


def single_island_message(grid: VoltGrid, machine_ids: list[str]) -> str:
    return (
        f"Nothing else is in the network of {name_some(grid, machine_ids)} to lose synchronism with, "
        "so this study says nothing about whether the speed recovers."
    )


def apart_at_end_message(grid: VoltGrid, machine_ids: list[str]) -> str:
    return (
        f"The run ended while these machines were more than 180 degrees apart: {name_some(grid, machine_ids)}. "
        "They count as out of step. Simulate a longer time to see whether they come back together."
    )


def _centre(arr: np.ndarray, weights, ref: float | None) -> np.ndarray:
    if ref is not None:
        return np.full(arr.shape[0], float(ref), dtype=float)
    w = np.asarray(weights, dtype=float)
    return np.average(arr, axis=1, weights=w if w.sum() > 0 else None)


def apart_only_at_end(angles, weights, lost: list[int], ref: float | None = None) -> list[int]:
    """The machines in ``lost`` that never were more than 180 deg from the centre.

    Only the angles at the end of the run speak against them, so a longer run can clear them.
    """
    if not lost:
        return []
    arr = np.asarray(angles, dtype=float)
    centre = _centre(arr, weights, ref)
    return [i for i in lost if not np.any(np.abs(arr[:, i] - centre) > np.pi)]


def out_of_step(angles, weights, ref: float | None = None) -> list[int]:
    """Return indices of machines that lose synchronism.

    ``angles`` has shape ``(n_times, n_machines)`` in radians, ``weights``
    holds ``H * Sn`` per machine, and ``ref`` is the constant angle of the
    external grid in radians or ``None``. The rule is in the module docstring.
    """
    arr = np.asarray(angles, dtype=float)
    if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
        return []
    n_machines = arr.shape[1]
    if ref is None and n_machines < 2:
        return []
    centre = _centre(arr, weights, ref)

    lost = {i for i in range(n_machines) if np.any(np.abs(arr[:, i] - centre) > np.pi)}
    keep = [i for i in range(n_machines) if i not in lost]
    if keep:
        end_angles = arr[-1, keep]
        if ref is not None:
            end_angles = np.append(end_angles, float(ref))
        if len(end_angles) >= 2 and float(np.ptp(end_angles)) > np.pi:
            c_end = float(centre[-1])
            lost |= {i for i in keep if abs(float(arr[-1, i]) - c_end) > 0.5 * np.pi}
    return sorted(lost)


def cut_off_message(grid: VoltGrid, machine_ids: list[str]) -> str:
    return (
        "The stability of these generators cannot be judged, because only a three-winding transformer, "
        f"which this study does not model, connects them to a supply: {name_some(grid, machine_ids)}."
    )


def simulate_transient_stability(
    grid: VoltGrid,
    machine_params: dict | None = None,
    events: list[dict] | None = None,
    t_end_s: float = 3.0,
    dt_s: float = 0.005,
    fault_impedance_pu: float = 0.05,
) -> dict:
    """Classical-model transient stability simulation.

    Returns {"t", "machines": {id: {"delta_deg", "speed_deviation_pu"}},
    "stable", "max_delta_separation_deg", "loss_of_synchronism", "messages"}.
    """
    machine_params = machine_params or {}
    events = events or []
    if float(fault_impedance_pu) < 0.0:
        return _failure("Fault impedance cannot be negative.", [])
    default_fault_z = (
        _BOLTED_FAULT_Z_PU if float(fault_impedance_pu) == 0.0 else float(fault_impedance_pu)
    )
    known_buses = {b.id for b in grid.buses}
    machines = any(g.in_service for g in grid.generators)
    orig_grid = grid
    part = live_network(motors_as_loads(orig_grid))
    grid = part.grid
    messages = list(part.messages) + motor_impedance_note(orig_grid, part.live)
    for label, items in (
        ("Static generators", grid.static_generators),
        ("Storages", grid.storages),
        ("Shunts", grid.shunts),
    ):
        skipped = [el.id for el in items if el.in_service]
        if skipped:
            messages.append(
                f"{label} are not modelled in this study and were left out: {', '.join(skipped)}."
            )

    normalized_events: list[dict] = []
    for ev in events:
        if not isinstance(ev, dict):
            return _failure("Each disturbance event must be a valid event record.", messages)
        etype = ev.get("type")
        if etype is not None and str(etype).lower() != "fault":
            return _failure(
                f"This simplified stability study only simulates bus faults and cannot simulate '{etype}' events.",
                messages,
            )
        if set(ev) - _SUPPORTED_FAULT_KEYS:
            return _failure(
                "This simplified stability study cannot simulate one or more options on a fault event.",
                messages,
            )
        raw_bus = ev.get("bus")
        if not raw_bus:
            return _failure("A fault event must specify which bus is faulted.", messages)
        if raw_bus not in part.live:
            if raw_bus not in known_buses:
                return _failure(f"Unknown bus in fault event: {raw_bus}.", messages)
            return _failure(f"No supply reaches the faulted bus: {raw_bus}.", messages)
        t_on = ev.get("time_s", ev.get("t_on", ev.get("t")))
        if t_on is None:
            return _failure("A fault event must specify a start time.", messages)
        t_on_f = float(t_on)
        t_off = ev.get("clear_time_s", ev.get("t_off", ev.get("tc")))
        t_off_f = float(t_off) if t_off is not None else None
        if t_off_f is not None and t_off_f <= t_on_f:
            return _failure("Fault clearing time must be after fault start time.", messages)
        raw_z = ev.get("impedance_pu", ev.get("z", ev.get("xf")))
        z_f = default_fault_z if raw_z is None else float(raw_z)
        if z_f < 0.0:
            return _failure("Fault impedance cannot be negative.", messages)
        if z_f == 0.0:
            z_f = _BOLTED_FAULT_Z_PU
        normalized_events.append(
            {
                "bus": part.fusion.bus_map[raw_bus],
                "time_s": t_on_f,
                "clear_time_s": t_off_f,
                "impedance_pu": z_f,
                "on": bool(ev.get("on", True)),
            }
        )
    events = normalized_events

    gens = [g for g in grid.generators if g.in_service]
    if not gens:
        if machines:
            return _failure("No supply reaches any synchronous generator, so none can swing.", messages)
        return _failure("No in-service synchronous generators to swing.", messages)

    lf = run_load_flow(grid)
    if not lf.converged:
        return _failure("Load flow did not converge: " + "; ".join(lf.messages), messages)

    # ------------------------------------------------------------------ network
    # Branch-only Ybus on the 100 MVA base (pattern of ansi_sc._build_ybus_pu,
    # without source shunts). Loads enter as constant shunts from the LF point.
    buses = [b for b in grid.buses if b.in_service]
    if not all(math.isfinite(lf.buses[b.id].vm_pu) and lf.buses[b.id].vm_pu > 0 for b in buses):
        return _failure("The load flow gave no voltage at some buses.", messages)
    index = {b.id: k for k, b in enumerate(buses)}
    vn = {b.id: b.vn_kv for b in buses}
    ybus = np.zeros((len(buses), len(buses)), dtype=complex)

    def z_pu(z_ohm: complex, bus_id: str) -> complex:
        return z_ohm * _BASE_MVA / (vn.get(bus_id, 1.0) ** 2)

    opened = {
        (sw.element_type, sw.element)
        for sw in grid.switches
        if not sw.closed and sw.element_type != "bus"
    }

    def add_branch(a: str, b: str, z_pu_: complex) -> None:
        if a not in index or b not in index or abs(z_pu_) == 0:
            return
        ya = 1.0 / z_pu_
        ia, ib = index[a], index[b]
        ybus[ia, ia] += ya
        ybus[ib, ib] += ya
        ybus[ia, ib] -= ya
        ybus[ib, ia] -= ya

    transformers = [
        tr
        for tr in grid.transformers
        if tr.in_service
        and ("transformer", tr.id) not in opened
        and tr.hv_bus in index
        and tr.lv_bus in index
    ]
    supplies = supply_buses(grid)
    turn, root_of = _winding_shifts(grid, transformers, supplies)
    ext_buses = {eg.bus for eg in grid.external_grids if eg.in_service}
    cut_off = [
        g.id
        for g in gens
        if root_of[g.bus] not in ext_buses
        and any(root_of[s] != root_of[g.bus] for s in reachable_buses(grid, [g.bus]) & set(supplies))
    ]
    if cut_off:
        return _failure(cut_off_message(orig_grid, cut_off), messages)

    for ln in grid.lines:
        if not ln.in_service or ("line", ln.id) in opened:
            continue
        z = complex(ln.r_ohm_per_km, ln.x_ohm_per_km) * ln.length_km / max(ln.parallel, 1)
        add_branch(ln.from_bus, ln.to_bus, z_pu(z, ln.from_bus))
        if ln.from_bus in index and ln.to_bus in index:
            c_farad = ln.c_nf_per_km * 1e-9 * ln.length_km * max(ln.parallel, 1)
            b_half = math.pi * float(grid.frequency_hz) * c_farad * vn[ln.from_bus] ** 2 / _BASE_MVA
            ybus[index[ln.from_bus], index[ln.from_bus]] += 1j * b_half
            ybus[index[ln.to_bus], index[ln.to_bus]] += 1j * b_half

    for tr in transformers:
        step = (tr.tap_pos - tr.tap_neutral) * tr.tap_step_percent / 100.0
        hv_pu = tr.vn_hv_kv * (1.0 + step if tr.tap_side == "hv" else 1.0) / vn[tr.hv_bus]
        lv_pu = tr.vn_lv_kv * (1.0 + step if tr.tap_side == "lv" else 1.0) / vn[tr.lv_bus]
        r = tr.vkr_percent / 100.0
        x = float(np.sqrt(max(tr.vk_percent**2 - tr.vkr_percent**2, 0.0))) / 100.0
        z = complex(r, x) * _BASE_MVA / tr.sn_mva / max(tr.parallel, 1) * lv_pu**2
        left_over = float(tr.shift_degree) - (turn[tr.hv_bus] - turn[tr.lv_bus])
        t = hv_pu / lv_pu * np.exp(1j * np.deg2rad(left_over % 360.0))
        ih, il = index[tr.hv_bus], index[tr.lv_bus]
        ybus[ih, ih] += 1.0 / z / abs(t) ** 2
        ybus[il, il] += 1.0 / z
        ybus[ih, il] -= 1.0 / z / np.conj(t)
        ybus[il, ih] -= 1.0 / z / t

    for ld in grid.loads:
        if not ld.in_service or ld.bus not in index:
            continue
        # Load absorbs S = p + jq -> shunt Y = conj(S) / |V|^2 (pu, 100 MVA).
        ybus[index[ld.bus], index[ld.bus]] += np.conj(_load_power(ld) / _BASE_MVA) / lf.buses[ld.bus].vm_pu ** 2

    # --------------------------------------------------------------- machine data
    machine_ids = [g.id for g in gens if g.bus in index]
    gens = [g for g in gens if g.bus in index]
    if not gens:
        return _failure("No in-service synchronous generators on known buses.", messages)

    n_gen = len(gens)
    n_bus = len(buses)
    internal_index = {g.id: n_bus + k for k, g in enumerate(gens)}

    Sn = {g.id: float(g.sn_mva) for g in gens}
    omega0 = 2.0 * np.pi * float(grid.frequency_hz)
    H: dict[str, float] = {}
    D: dict[str, float] = {}
    xd_pu: dict[str, float] = {}
    assumed: dict[str, list[str]] = {}
    for g in gens:
        given = {k: v for k, v in (machine_params.get(g.id) or {}).items() if v is not None}
        h = given.get("H", g.h_s)
        if h is None:
            h = _DEFAULT_H
            assumed.setdefault(
                f"No inertia constant was entered, so {_DEFAULT_H:g} s was used", []
            ).append(g.id)
        if float(h) <= 0.0:
            return _failure(f"The inertia constant of generator {g.name or g.id} must be above zero.", messages)
        d = given.get("D")
        if d is None:
            d_machine = g.d_pu
            if d_machine is None:
                d_machine = _DEFAULT_D
                assumed.setdefault(
                    f"No damping was entered, so {_DEFAULT_D:g} per unit power per unit speed "
                    "on the machine rating was used", []
                ).append(g.id)
            d = d_machine / omega0 * Sn[g.id] / _BASE_MVA
        x = given.get("xd_pu", g.xdp_pu)
        if x is None and g.xdss_pu is not None:
            x = g.xdss_pu
            assumed.setdefault(
                "No transient reactance was entered, so the subtransient reactance was used, "
                "which can make the result too favourable", []
            ).append(g.id)
        elif x is None:
            x = _DEFAULT_XD_PU
            assumed.setdefault(
                f"No transient reactance was entered, so {_DEFAULT_XD_PU:g} per unit was used", []
            ).append(g.id)
        H[g.id] = float(h)
        D[g.id] = float(d)
        xd_pu[g.id] = float(x)
    messages += overrated_message(orig_grid, gens)
    messages += estimated_rating_message(orig_grid, gens)
    messages += [f"{text}: {name_some(orig_grid, ids)}." for text, ids in assumed.items()]
    xd_100 = {g.id: xd_pu[g.id] * _BASE_MVA / Sn[g.id] for g in gens}
    M = {g.id: 2.0 * H[g.id] * Sn[g.id] / _BASE_MVA for g in gens}

    ext_z, ext_msgs = grid_impedances(grid)
    messages += ext_msgs
    # Several grids on one bus share one source: a repeated entry would count its current twice.
    first_e: dict[str, complex] = {}
    for eg in grid.external_grids:
        if not eg.in_service or eg.bus not in index:
            continue
        e_grid = eg.vm_pu * np.exp(1j * np.deg2rad(eg.va_degree - turn[eg.bus]))
        if abs(first_e.setdefault(eg.bus, e_grid) - e_grid) > 1e-9:
            messages.append(
                f"External grids on one busbar have different voltages; {eg.name or eg.id} "
                "follows the first one."
            )
    source_buses = list(first_e)
    z_buses = [bid for bid in source_buses if bid in ext_z]
    ideal_buses = {bid for bid in source_buses if bid not in ext_z}
    ext_internal_index = {bid: n_bus + n_gen + k for k, bid in enumerate(z_buses)}
    n_total = n_bus + n_gen + len(z_buses)
    retained = [internal_index[g.id] for g in gens] + [
        ext_internal_index[bid] if bid in ext_z else index[bid] for bid in source_buses
    ]
    retained_set = set(retained)

    def build_yfull(extra_shunts: dict[str, complex]) -> np.ndarray:
        Y = np.zeros((n_total, n_total), dtype=complex)
        Y[:n_bus, :n_bus] = ybus
        for bus_id, yval in extra_shunts.items():
            if bus_id in index:
                Y[index[bus_id], index[bus_id]] += yval
        for g in gens:
            gi = internal_index[g.id]
            bi = index[g.bus]
            ya = 1.0 / (1j * xd_100[g.id])
            Y[gi, gi] += ya
            Y[bi, bi] += ya
            Y[gi, bi] -= ya
            Y[bi, gi] -= ya
        for bid in z_buses:
            ei = ext_internal_index[bid]
            bi = index[bid]
            ya = 1.0 / ext_z[bid]
            Y[ei, ei] += ya
            Y[bi, bi] += ya
            Y[ei, bi] -= ya
            Y[bi, ei] -= ya
        return Y

    def kron_reduce(Y: np.ndarray) -> np.ndarray:
        elim = [k for k in range(n_total) if k not in retained_set]
        if not elim:
            return Y[np.ix_(retained, retained)]
        Yrr = Y[np.ix_(retained, retained)]
        Yrk = Y[np.ix_(retained, elim)]
        Ykr = Y[np.ix_(elim, retained)]
        Ykk = Y[np.ix_(elim, elim)]
        try:
            Ykk_inv = np.linalg.inv(Ykk)
        except np.linalg.LinAlgError:
            Ykk_inv = np.linalg.pinv(Ykk)
        return Yrr - Yrk @ Ykk_inv @ Ykr

    # ------------------------------------------------------------- initial state
    # E = V + j*xd_100*I, I = conj(S / V), S = p + jq on 100 MVA.
    balanced = generator_powers_from_balance(grid, lf)
    p_by_gen: dict[str, float] = {}
    q_by_gen: dict[str, float] = {}
    gens_by_pf: dict[str, list] = {}
    for g in gens:
        if g.id in balanced:
            p_by_gen[g.id], q_by_gen[g.id] = balanced[g.id]
        else:
            p_by_gen[g.id] = float(g.p_mw)
            q_by_gen[g.id] = float(g.p_mw) * math.tan(math.acos(g.cos_phi)) if g.cos_phi else 0.0
            gens_by_pf.setdefault(g.bus, []).append(g)
        if abs(p_by_gen[g.id] - float(g.p_mw)) > _PM_TOLERANCE * Sn[g.id]:
            messages.append(
                f"Generator {g.name or g.id} balances the network: the {p_by_gen[g.id]:.2f} MW from "
                f"the load flow was used instead of the entered {float(g.p_mw):.2f} MW."
            )
    for bus_id, bus_gens in gens_by_pf.items():
        q_gens_pf = sum(q_by_gen[g.id] for g in bus_gens)
        label = (
            f"Generator {bus_gens[0].name or bus_gens[0].id}"
            if len(bus_gens) == 1
            else f"Generators at {bus_id}"
        )
        # Next to an external grid the grid gives the rest, so the start is balanced all the same.
        why = (
            "because an external grid shares the bus"
            if bus_id in ext_buses
            else "because the load-flow reactive power could not be determined, "
            "so rotor angles may drift without an event"
        )
        messages.append(
            f"{label}: reactive power from its power factor ({q_gens_pf:.1f} Mvar) was used {why}."
        )
    Pm = {g.id: p_by_gen[g.id] / _BASE_MVA for g in gens}

    V_all = np.array(
        [
            float(lf.buses[b.id].vm_pu)
            * np.exp(1j * np.deg2rad(float(lf.buses[b.id].va_degree) - turn[b.id]))
            for b in buses
        ],
        dtype=complex,
    )
    I_gen: dict[str, complex] = {}
    E_gen: dict[str, complex] = {}
    for g in gens:
        V = V_all[index[g.bus]]
        s_pu = complex(p_by_gen[g.id], q_by_gen[g.id]) / _BASE_MVA
        I = np.conj(s_pu / V)
        I_gen[g.id] = I
        E_gen[g.id] = V + 1j * xd_100[g.id] * I

    y_v = ybus @ V_all
    grid_e: dict[str, complex] = {}
    for bid, e_first in first_e.items():
        if bid in ext_z:
            i_gens = sum((I_gen[g.id] for g in gens if g.bus == bid), 0.0j)
            i_bus = y_v[index[bid]] - i_gens
            grid_e[bid] = V_all[index[bid]] + ext_z[bid] * i_bus
        else:
            grid_e[bid] = e_first

    E0_mag: dict[str, float] = {}
    E0_ang: dict[str, float] = {}
    for g in gens:
        E = E_gen[g.id]
        E0_mag[g.id] = float(abs(E))
        # Within 180 deg of the external grid, whatever angle that grid has.
        grid_angle = np.angle(grid_e.get(root_of[g.bus], 1.0))
        E0_ang[g.id] = float(grid_angle + np.angle(E * np.exp(-1j * grid_angle)))

    # ------------------------------------------------------------------- events
    def segment_shunts(mid: float) -> dict[str, complex]:
        shunts: dict[str, float] = {}  # bus -> z_pu (last writer wins)
        for ev in events:
            ct = ev.get("clear_time_s")
            if ct is None:
                continue
            if float(ev["time_s"]) <= mid <= float(ct):
                shunts[ev["bus"]] = float(ev["impedance_pu"])
        state: dict[str, tuple[bool, float]] = {}
        for ev in sorted(
            (e for e in events if e.get("clear_time_s") is None),
            key=lambda e: float(e["time_s"]),
        ):
            if float(ev["time_s"]) > mid:
                break
            state[ev["bus"]] = (bool(ev.get("on", True)), float(ev["impedance_pu"]))
        for bus_id, (on, z) in state.items():
            if on:
                shunts[bus_id] = z
            else:
                shunts.pop(bus_id, None)
        return {bid: 1.0 / (1j * z) for bid, z in shunts.items()}

    times = sorted(
        {float(ev.get("time_s", 0.0)) for ev in events}
        | {float(ev.get("clear_time_s")) for ev in events if ev.get("clear_time_s") is not None}
    )
    times = [t for t in times if 0.0 < t < t_end_s]
    bounds = [0.0] + times + [float(t_end_s)]

    segments: list[tuple[float, float, np.ndarray]] = []
    disturbed = False
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b <= a:
            continue
        mid = 0.5 * (a + b)
        shunts = segment_shunts(mid)
        disturbed = disturbed or bool(shunts)
        segments.append((float(a), float(b), kron_reduce(build_yfull(shunts))))
    if not disturbed:
        messages.append(
            "No fault acts during the simulated time, so nothing disturbs the network and "
            "the result says nothing about stability after a fault."
        )

    elif any(ev["bus"] in ideal_buses and ev.get("on", True) for ev in events):
        messages.append(FAULT_AT_GRID)

    # ------------------------------------------------------------------- integrate
    delta = np.array([E0_ang[g.id] for g in gens], dtype=float)
    omega = np.zeros(n_gen, dtype=float)

    def electrical_power(d: np.ndarray, Yred: np.ndarray) -> np.ndarray:
        E = np.zeros(len(retained), dtype=complex)
        for k, g in enumerate(gens):
            E[k] = E0_mag[g.id] * np.exp(1j * d[k])
        for j, bid in enumerate(source_buses):
            E[n_gen + j] = grid_e[bid]
        I = Yred @ E
        return np.array([float(np.real(E[k] * np.conj(I[k]))) for k in range(n_gen)])

    pe_start = electrical_power(delta, kron_reduce(build_yfull({})))
    drifting = [
        f"{g.name or g.id} ({pe * _BASE_MVA:.2f} MW against {Pm[g.id] * _BASE_MVA:.2f} MW)"
        for g, pe in zip(gens, pe_start)
        if not abs(pe - Pm[g.id]) * _BASE_MVA <= _PM_TOLERANCE * Sn[g.id]
    ]
    if drifting:
        messages.append(
            "The study does not start in balance, so rotor angles drift without an event. Electrical "
            f"power at the start differs from the mechanical power: {', '.join(drifting)}."
        )

    def rhs(d: np.ndarray, w: np.ndarray, Yred: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        Pe = electrical_power(d, Yred)
        d_dot = w.copy()
        w_dot = np.array(
            [(omega0 / M[g.id]) * (Pm[g.id] - Pe[k] - D[g.id] * w[k]) for k, g in enumerate(gens)]
        )
        return d_dot, w_dot

    def rk4(d: np.ndarray, w: np.ndarray, Yred: np.ndarray, h: float) -> tuple[np.ndarray, np.ndarray]:
        k1d, k1w = rhs(d, w, Yred)
        k2d, k2w = rhs(d + 0.5 * h * k1d, w + 0.5 * h * k1w, Yred)
        k3d, k3w = rhs(d + 0.5 * h * k2d, w + 0.5 * h * k2w, Yred)
        k4d, k4w = rhs(d + h * k3d, w + h * k3w, Yred)
        return d + h * (k1d + 2.0 * k2d + 2.0 * k3d + k4d) / 6.0, w + h * (
            k1w + 2.0 * k2w + 2.0 * k3w + k4w
        ) / 6.0

    t_values = [0.0]
    delta_hist = [delta.copy()]
    omega_hist = [omega.copy()]

    t = 0.0
    for a, b, Yred in segments:
        t = a
        while t < b - 1e-12:
            h = min(dt_s, b - t)
            delta, omega = rk4(delta, omega, Yred, h)
            t += h
            t_values.append(t)
            delta_hist.append(delta.copy())
            omega_hist.append(omega.copy())

    # ------------------------------------------------------------------ outcomes
    delta_arr = np.asarray(delta_hist)
    omega_arr = np.asarray(omega_hist)
    if not (np.isfinite(delta_arr).all() and np.isfinite(omega_arr).all()):
        return _failure("The simulation gave rotor angles that are not finite numbers.", messages)
    networks: dict[str, list[int]] = {}
    for k, g in enumerate(gens):
        networks.setdefault(root_of[g.bus], []).append(k)
    max_sep_deg = 0.0
    lost: set[int] = set()
    apart_at_end: list[int] = []
    single_island: list[str] = []
    for root, members in networks.items():
        angles = delta_arr[:, members]
        weights = [H[gens[k].id] * Sn[gens[k].id] for k in members]
        if root in grid_e:
            ref_ang = float(np.angle(grid_e[root]))
            spread = np.column_stack([angles, np.full(len(angles), ref_ang)])
        else:
            ref_ang = None
            spread = angles
            if len(members) == 1:
                single_island.append(gens[members[0]].id)
        max_sep_deg = max(max_sep_deg, float(np.rad2deg(np.ptp(spread, axis=1).max())))
        lost_here = out_of_step(angles, weights, ref=ref_ang)
        lost |= {members[i] for i in lost_here}
        # Certain as soon as any machine of the network is past 180 deg from the centre.
        only_end = apart_only_at_end(angles, weights, lost_here, ref=ref_ang)
        if only_end == lost_here:
            apart_at_end += [members[i] for i in only_end]
    loss = [g.id for k, g in enumerate(gens) if k in lost]
    if not loss and max_sep_deg > 180.0:
        messages.append(SWING_RECOVERED_MESSAGE)
    if apart_at_end:
        messages.append(apart_at_end_message(orig_grid, [gens[k].id for k in apart_at_end]))
    if single_island:
        messages.append(single_island_message(orig_grid, single_island))

    return {
        "t": [float(x) for x in t_values],
        "machines": {
            g.id: {
                "delta_deg": [float(x) for x in np.rad2deg(delta_arr[:, k])],
                "speed_deviation_pu": [float(x) for x in (omega_arr[:, k] / omega0)],
            }
            for k, g in enumerate(gens)
        },
        "stable": bool(len(loss) == 0),
        "max_delta_separation_deg": max_sep_deg,
        "loss_of_synchronism": loss,
        "messages": messages,
    }
