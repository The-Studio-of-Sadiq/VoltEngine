"""ANDES RMS transient stability (GENCLS classical, GENROU detailed).

GPL ISOLATION: ANDES (https://github.com/CURENT/andes) is GPL-licensed and is
an *optional* dependency of VoltEngine (extra ``dynamics`` in pyproject.toml).
It is imported lazily inside :func:`run_andes` only; importing this module,
the rest of ``voltengine``, and the classical solver in
``voltengine.solvers.dynamics`` never require ANDES.

Detailed RMS mode (task_now Step 5): generators with synchronous-reactance
data (``Generator.xd_pu`` set, or ``detailed=True``) use ANDES ``GENROU``
(two-axis round-rotor machine with damper windings) plus an IEEE ``EXST1``
exciter and a steam ``TGOV1`` governor instead of classical ``GENCLS``.
Mapping: xd/x'd/x''d/T'd0/T''d0 from ``xd_pu``/``xdp_pu``/``xdss_pu``/
``t_dp0_s``/``t_dpp0_s``; q-axis defaults xq = 0.9 xd, xq1 = 1.5 x'd,
xq2 = x''d, Tq10 = T'd0/20, Tq20 = 0.05 s; leakage xl = min(0.15, 0.8 x''d);
ra = 0; no saturation (kp = kw = S10 = 0, S12 = 1). EXST1/TGOV1 defaults are
the ANDES Kundur two-area case values. All overridable per generator via
``machine_params[gid]`` keys ``xd/xq/xd1/xd2/xq1/xq2/xl/ra/Td10/Td20/Tq10/Tq20``
plus nested ``exciter``/``governor`` dicts. GENROU ``M = 2*H`` (verified on
an SMIB: stable swing, ~0.94 s period for the test case in
``tests/test_dynamics_andes_detailed.py``).

Model mapping (VoltGrid -> ANDES 2.0, verified empirically against
andes 2.0.0 in the repo venv):

- Buses -> ANDES ``Bus`` (integer idx 1..N, ``Vn`` = ``vn_kv``).
- Lines -> ANDES ``Line`` with ``Sn`` = system base, so r/x/b are given in
  pu on the system base: ``z_pu = z_ohm * base_mva / Vn_kv**2`` per circuit
  (``r_ohm_per_km * length_km / parallel``), ``b_pu`` from
  ``c_nf_per_km * length_km * parallel`` converted F -> S (``B = 2*pi*f*C``)
  -> pu (``B * Vn_kv**2 / base_mva``).
- Transformers -> ANDES ``Line`` with ``trans=1`` (ANDES 2.0 has no separate
  Trxf2 device; ``Line`` is its transformer branch). Impedance from
  ``vkr_percent`` / ``vk_percent`` on the transformer ``sn_mva`` base,
  converted to the system base and divided by ``parallel``. Tap is the
  nominal ratio relative to the bus voltage bases,
  ``(vn_hv/vn_lv) / (Vn_bus_hv/Vn_bus_lv)`` (1.0 when the transformer
  ratings match the bus voltages); vector-group phase shift is ignored,
  as in ``solvers/dynamics.py``.
- Synchronous generators -> ANDES ``PV`` (static setpoint: ``p0``/``q0`` in
  system-base pu, ``v0`` = ``vm_pu``; ``q0`` from ``cos_phi`` when set,
  else 0) linked by a classical ``GENCLS``. GENCLS ``M = 2*H`` with
  ``H`` default 5.0 s, ``D`` default 1.0 (both on the machine base; ANDES
  scales power-like parameters to the system base), ``xd1`` from ``xdp_pu``,
  else ``xdss_pu``, else 0.25 pu (machine base). Per-generator
  ``H``/``D``/``xd1`` overrides via ``machine_params``. Messages name the
  machines that got a default. A machine that only a three-winding
  transformer connects to the slack bus is refused.
- External grid -> ANDES ``Slack`` (``v0``/``a0`` from ``vm_pu``/``va_degree``).
  If no in-service external grid exists, the first generator's bus becomes
  the Slack (its ``p``/``q`` setpoints from schedule) and that machine's
  GENCLS links to the Slack device. The same linking is used for a
  generator sitting on the external-grid slack bus: experiments with
  ANDES 2.0.0 show a separate PV + Slack pair on one bus freezes the
  linked GENCLS, while linking GENCLS to the Slack device works.
  Additional external grids become static ``PV`` voltage supports.
- Loads -> ANDES ``PQ`` (``p0``/``q0`` in system-base pu, ``scaling``
  applied). Motors -> ANDES ``PQ`` via ``motors_as_loads`` (no motor
  dynamics; synchronous motors are not simulated as swinging machines).
  Static generators -> ``PQ`` with negative load (constant-power
  injection, no inverter dynamics). Storage -> ``PQ`` (charging = load).
  VoltGrid ``Shunt`` -> ANDES ``Shunt`` (``g`` = p_pu, ``b`` = -q_pu).
  Open (``closed=False``) line/transformer switches take the element out
  of service, as in ``solvers/dynamics.py``.

Events (list of dicts):

- ``{"type": "fault", "bus": <bus id>, "t_on": 1.0, "t_off": 1.15, "z": 0.05}``
  applied with ANDES ``Fault`` (shunt reactance ``z`` pu on the system
  base at the bus between ``t_on`` and ``t_off``; ``t_off`` omitted = fault
  stays on). ``time_s``/``clear_time_s``/``impedance_pu`` are accepted as
  aliases.
- ``{"type": "trip", "element": "line"|"transformer", "id": <id>, "t": 2.0}``
  applied with ANDES ``Toggle`` on the corresponding ``Line`` device.

TDS is run with ANDES's own stability ``criteria`` disabled
(``TDS.config.criteria = 0``) and fixed step ``dt``: the separation and the
``stable`` verdict are computed here from the full series (experiments on
ANDES 2.0.0: unstable cases integrate to ``tf`` with rotor-angle separation
growing far past 180 deg, rather than stopping at the criteria limit).
If ANDES nevertheless busts (step reduced to zero, e.g. a near-bolted
fault), the partial series stored up to the bust is returned with
``converged=False`` and ``stable=False``.

Returns a plain dict (same spirit as ``solvers/dynamics.py``):
``{"converged", "pflow_converged", "tds_converged", "t", "gen_angle_deg",
"gen_speed_pu", "bus_vm_pu", "max_angle_separation_deg", "stable",
"loss_of_synchronism", "messages", "solver"}``.
``gen_speed_pu`` is the ANDES GENCLS/GENROU ``omega`` state (absolute pu of
rated frequency, ~1.0 at synchronism). ``machine_models`` records the ANDES
machine model used per generator (``GENCLS`` or ``GENROU``); series are
downsampled to at most 2000 points. ``max_angle_separation_deg`` is the maximum over
time of (max delta - min delta), with the angle of the external grid included when
there is one; for a single machine without a grid, the maximum absolute deviation of
delta from its initial value. ``loss_of_synchronism`` uses ``out_of_step`` from
``solvers/dynamics.py`` against a centre (the external grid angle when present,
else the inertia-and-rating-weighted centre of inertia): a machine is lost if it is
ever more than 180 deg from the centre, or if among the remaining machines (plus
the grid angle when present) the end separation exceeds 180 deg and the machine is
more than 90 deg from the centre at the end. A swing passing 180 deg between two
machines that returns is not a loss; a single machine without a grid has nothing
to lose step with. ``stable`` is ``tds completed and no machine lost synchronism``.
"""

from __future__ import annotations

import math

import numpy as np

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.bus_fusion import live_network, name_some, reachable_buses, supply_buses
from voltengine.solvers.dynamics import (
    FAULT_AT_GRID,
    SWING_RECOVERED_MESSAGE,
    apart_at_end_message,
    apart_only_at_end,
    cut_off_message,
    estimated_rating_message,
    out_of_step,
    overrated_message,
    single_island_message,
)
from voltengine.solvers.motor_loads import motor_impedance_note, motors_as_loads

_DEFAULT_H = 5.0
_DEFAULT_D = 1.0
_DEFAULT_XD1 = 0.25
_MAX_POINTS = 2000
_MIN_Z_FAULT = 1e-3
_X_GRID_BUS = 1e-4  # pu, between the external grid and a machine on its bus

# IEEE EXST1 exciter defaults (ANDES Kundur two-area case values).
_EXST1_DEFAULTS = {
    "TR": 0.02, "VIMAX": 0.2, "VIMIN": 0.0, "TC": 1.0, "TB": 1.0, "KA": 50.0,
    "TA": 0.05, "VRMAX": 8.0, "VRMIN": -3.0, "KC": 0.2, "KF": 0.1, "TF": 1.0,
}
# Steam TGOV1 governor defaults (ANDES Kundur two-area case values; valve
# limits in pu on machine base instead of the case file's MW-scaled values).
_TGOV1_DEFAULTS = {
    "R": 0.05, "wref0": 1.0, "VMAX": 1.2, "VMIN": 0.0,
    "T1": 0.49, "T2": 2.1, "T3": 7.0, "Dt": 0.0,
}


def _empty_result(messages: list[str], *, pflow_converged: bool = False) -> dict:
    return {
        "converged": False,
        "pflow_converged": bool(pflow_converged),
        "tds_converged": False,
        "t": [],
        "gen_angle_deg": {},
        "gen_speed_pu": {},
        "bus_vm_pu": {},
        "max_angle_separation_deg": 0.0,
        "machine_models": {},
        "detailed_machines": [],
        "stable": False,
        "loss_of_synchronism": [],
        "messages": list(messages),
        "solver": "andes",
    }


def _gen_q_mvar(p_mw: float, cos_phi: float | None) -> float:
    if cos_phi:
        return float(p_mw) * float(math.tan(math.acos(float(cos_phi))))
    return 0.0


def _downsample_indices(n: int, limit: int = _MAX_POINTS) -> np.ndarray:
    if n <= limit:
        return np.arange(n)
    stride = int(math.ceil(n / limit))
    idx = np.arange(0, n, stride)
    if idx[-1] != n - 1:
        idx = np.append(idx, n - 1)
    return idx


def _slack_bus(grid: VoltGrid) -> list[str]:
    """The bus that ``run_andes`` makes the slack: the first external grid, else the first slack
    generator, else the first machine."""
    live = {b.id for b in grid.buses if b.in_service}
    machines = [g.bus for g in grid.generators if g.in_service and g.bus in live]
    return (supply_buses(grid) or machines)[:1]


def run_andes(
    grid: VoltGrid,
    events: list[dict] | None = None,
    *,
    tf: float = 10.0,
    dt: float = 0.01,
    base_mva: float = 100.0,
    machine_params: dict | None = None,
    detailed: bool | None = None,
) -> dict:
    """ANDES RMS transient stability for a VoltGrid.

    See the module docstring for the model mapping, event format and the
    returned dict shape. Raises RuntimeError (with an install hint) when
    ANDES is not installed, and ValueError for malformed events.

    ``detailed``: None (default) uses GENROU+EXST1+TGOV1 for generators with
    ``xd_pu`` set and GENCLS for the rest; True/False forces the mode for all
    machines (per-generator ``machine_params[gid]["detailed"]`` wins).
    """
    try:
        import andes
    except ImportError as exc:
        raise RuntimeError(
            "ANDES is required for run_andes but is not installed. "
            "Install it with: pip install 'voltengine[dynamics]' "
            "(or: pip install 'andes>=2.0,<3.0'). The classical solver in "
            "voltengine.solvers.dynamics needs no ANDES."
        ) from exc

    if tf <= 0 or dt <= 0 or base_mva <= 0:
        raise ValueError("tf, dt and base_mva must be positive")
    events = list(events or [])
    machine_params = machine_params or {}
    # ANDES reports 1.0 pu at a bus nothing reaches, so only the part around the
    # slack bus chosen below goes into the system.
    orig_grid = grid
    part = live_network(motors_as_loads(orig_grid), _slack_bus)
    grid = part.grid
    messages: list[str] = list(part.messages) + motor_impedance_note(orig_grid, part.live)
    freq = float(grid.frequency_hz)

    buses = [b for b in grid.buses if b.in_service]
    if not buses:
        return _empty_result(["No in-service buses."])
    bus_by_id = {b.id: b for b in buses}
    bus_idx = {b.id: k + 1 for k, b in enumerate(buses)}

    gens = [g for g in grid.generators if g.in_service and g.bus in bus_idx]
    if not gens:
        return _empty_result([*messages, "No in-service synchronous generators."])

    opened = {
        (sw.element_type, sw.element)
        for sw in grid.switches
        if not sw.closed and sw.element_type != "bus"
    }

    ext_grid = next(
        (eg for eg in grid.external_grids if eg.in_service and eg.bus in bus_idx), None
    )
    slack_linked_gen_id: str | None = None
    if ext_grid is not None:
        slack_bus_id = ext_grid.bus
        slack_v0 = float(ext_grid.vm_pu)
        slack_a0 = math.radians(float(ext_grid.va_degree))
        slack_p0_pu = 0.0
        slack_q0_pu = 0.0
    else:
        first = next((g for g in gens if g.slack), gens[0])
        if not first.slack:
            messages.append(
                f"No external grid or slack generator is in service: {first.name or first.id} "
                "is assumed to hold the voltage."
            )
        slack_bus_id = first.bus
        slack_v0 = float(first.vm_pu)
        slack_a0 = 0.0
        slack_p0_pu = float(first.p_mw) / base_mva
        slack_q0_pu = _gen_q_mvar(first.p_mw, first.cos_phi) / base_mva
        slack_linked_gen_id = first.id

    ss = andes.System(
        config={"mva": float(base_mva), "freq": freq}, no_output=True
    )

    for bus in buses:
        is_slack_bus = bus.id == slack_bus_id
        ss.add(
            "Bus",
            idx=bus_idx[bus.id],
            name=bus.name or bus.id,
            Vn=float(bus.vn_kv),
            v0=slack_v0 if is_slack_bus else 1.0,
            a0=slack_a0 if is_slack_bus else 0.0,
            vmax=1.5,
            vmin=0.5,
        )

    ss.add(
        "Slack",
        idx="Slack_1",
        bus=bus_idx[slack_bus_id],
        Sn=float(base_mva),
        Vn=float(bus_by_id[slack_bus_id].vn_kv),
        v0=slack_v0,
        a0=slack_a0,
        p0=slack_p0_pu,
        q0=slack_q0_pu,
    )
    for eg in grid.external_grids:
        if not eg.in_service or eg.bus not in bus_idx or eg is ext_grid:
            continue
        ss.add(
            "PV",
            idx=f"{eg.id}__pv",
            bus=bus_idx[eg.bus],
            Sn=float(base_mva),
            Vn=float(bus_by_id[eg.bus].vn_kv),
            p0=0.0,
            q0=0.0,
            v0=float(eg.vm_pu),
            vmax=1.5,
            vmin=0.5,
        )

    modelled = grid.model_copy(update={"transformers3w": []})
    at_slack = reachable_buses(modelled, [slack_bus_id])
    cut_off = [g.id for g in gens if g.bus not in at_slack]
    if cut_off:
        return _empty_result([*messages, cut_off_message(orig_grid, cut_off)])

    assumed: dict[str, list[str]] = {}

    def assume(text: str, gen_id: str) -> None:
        assumed.setdefault(text, []).append(gen_id)

    gencls_idx_by_gen: dict[str, str] = {}
    machine_model_by_gen: dict[str, str] = {}
    weights_by_gen: dict[str, float] = {}
    for g in gens:
        bus = bus_by_id[g.bus]
        mp = {k: v for k, v in (machine_params.get(g.id) or {}).items() if v is not None}
        h_s = float(mp.get("H", g.h_s if g.h_s is not None else _DEFAULT_H))
        weights_by_gen[g.id] = h_s * float(g.sn_mva)
        if "H" not in mp and g.h_s is None:
            assume(f"No inertia constant was entered, so {_DEFAULT_H:g} s was used", g.id)
        d_coeff = float(mp.get("D", g.d_pu if g.d_pu is not None else _DEFAULT_D))
        if "D" not in mp and g.d_pu is None:
            assume(
                f"No damping was entered, so {_DEFAULT_D:g} per unit power per unit speed "
                "on the machine rating was used",
                g.id,
            )
        gen_bus, v_set = bus_idx[g.bus], float(g.vm_pu)
        p_pu, q_pu = float(g.p_mw) / base_mva, _gen_q_mvar(g.p_mw, g.cos_phi) / base_mva
        if ext_grid is not None and g.bus == slack_bus_id:
            # On the grid's own bus ANDES would put the machine in place of the grid. A bus of its
            # own behind a negligible reactance keeps both; its voltage gives the entered Mvar.
            gen_bus = len(buses) + 1 + len(gencls_idx_by_gen)
            v_set = abs(slack_v0 + 1j * _X_GRID_BUS * complex(p_pu, -q_pu) / slack_v0)
            ss.add(
                "Bus", idx=gen_bus, name=f"{g.id}__bus", Vn=float(bus.vn_kv),
                v0=v_set, a0=slack_a0, vmax=1.5, vmin=0.5,
            )
            ss.add(
                "Line", idx=f"{g.id}__link", bus1=gen_bus, bus2=bus_idx[g.bus], Sn=float(base_mva),
                Vn1=float(bus.vn_kv), Vn2=float(bus.vn_kv), fn=freq, r=0.0, x=_X_GRID_BUS, b=0.0,
                g=0.0, trans=0, tap=1.0,
            )
        if g.id == slack_linked_gen_id:
            gen_ref = "Slack_1"
        else:
            gen_ref = f"{g.id}__pv"
            ss.add(
                "PV",
                idx=gen_ref,
                bus=gen_bus,
                Sn=float(g.sn_mva),
                Vn=float(bus.vn_kv),
                p0=p_pu,
                q0=q_pu,
                v0=v_set,
                vmax=1.5,
                vmin=0.5,
            )
        gen_detailed = bool(
            mp.get("detailed", detailed if detailed is not None else g.xd_pu is not None)
        )
        # "xd_pu" is the transient reactance here, as in the classical study.
        xdp = mp.get("xd1")
        if xdp is None:
            entered = (g.xdp_pu, mp.get("xd_pu")) if gen_detailed else (mp.get("xd_pu"), g.xdp_pu)
            xdp = next((x for x in entered if x is not None), None)
        if xdp is None and g.xdss_pu is not None:
            xdp = g.xdss_pu
            assume(
                "No transient reactance was entered, so the subtransient reactance was used, "
                "which can make the result too favourable",
                g.id,
            )
        elif xdp is None:
            xdp = _DEFAULT_XD1
            assume(f"No transient reactance was entered, so {_DEFAULT_XD1:g} per unit was used", g.id)
        xdp = float(xdp)
        if gen_detailed:
            dyn_idx = f"{g.id}__genrou"
            for key, value, text in (
                ("xd", g.xd_pu, "No synchronous reactance was entered, so 6 times the transient reactance was used"),
                ("xd2", g.xdss_pu, "No subtransient reactance was entered, so 0.85 times the transient reactance was used"),
                ("Td10", g.t_dp0_s, "No transient time constant was entered, so 8 s was used"),
                ("Td20", g.t_dpp0_s, "No subtransient time constant was entered, so 0.03 s was used"),
            ):
                if key not in mp and value is None:
                    assume(text, g.id)
            typical = [
                name
                for name, given in (
                    ("quadrature axis", {"xq", "xq1", "xq2", "Tq10", "Tq20"} <= set(mp)),
                    ("exciter", _EXST1_DEFAULTS.keys() <= (mp.get("exciter") or {}).keys()),
                    ("governor", _TGOV1_DEFAULTS.keys() <= (mp.get("governor") or {}).keys()),
                )
                if not given
            ]
            if typical:
                assume(f"Typical values were used for data not given on the {', '.join(typical)}", g.id)
            xd = float(mp.get("xd", g.xd_pu if g.xd_pu is not None else 6.0 * xdp))
            xd2 = float(mp.get("xd2", g.xdss_pu if g.xdss_pu is not None else 0.85 * xdp))
            td10 = float(mp.get("Td10", g.t_dp0_s if g.t_dp0_s is not None else 8.0))
            ss.add(
                "GENROU",
                idx=dyn_idx,
                bus=gen_bus,
                gen=gen_ref,
                Sn=float(g.sn_mva),
                Vn=float(bus.vn_kv),
                fn=freq,
                D=d_coeff,
                M=2.0 * h_s,
                ra=float(mp.get("ra", 0.0)),
                xl=float(mp.get("xl", min(0.15, 0.8 * xd2))),
                xq=float(mp.get("xq", 0.9 * xd)),
                kp=float(mp.get("kp", 0.0)),
                kw=float(mp.get("kw", 0.0)),
                S10=float(mp.get("S10", 0.0)),
                S12=float(mp.get("S12", 1.0)),
                xd=xd,
                xd1=xdp,
                xd2=xd2,
                xq1=float(mp.get("xq1", 1.5 * xdp)),
                xq2=float(mp.get("xq2", xd2)),
                Td10=td10,
                Td20=float(mp.get("Td20", g.t_dpp0_s if g.t_dpp0_s is not None else 0.03)),
                Tq10=float(mp.get("Tq10", td10 / 20.0)),
                Tq20=float(mp.get("Tq20", 0.05)),
            )
            exc = {**_EXST1_DEFAULTS, **(mp.get("exciter") or {})}
            exc = {k: v for k, v in exc.items() if k in _EXST1_DEFAULTS}
            ss.add("EXST1", idx=f"{g.id}__exciter", syn=dyn_idx, **exc)
            gov = {**_TGOV1_DEFAULTS, **(mp.get("governor") or {})}
            gov = {k: v for k, v in gov.items() if k in _TGOV1_DEFAULTS}
            ss.add("TGOV1", idx=f"{g.id}__governor", syn=dyn_idx, **gov)
            machine_model_by_gen[g.id] = "GENROU"
        else:
            dyn_idx = f"{g.id}__gencls"
            ss.add(
                "GENCLS",
                idx=dyn_idx,
                bus=gen_bus,
                gen=gen_ref,
                Sn=float(g.sn_mva),
                Vn=float(bus.vn_kv),
                fn=freq,
                D=d_coeff,
                M=2.0 * h_s,
                xd1=xdp,
            )
            machine_model_by_gen[g.id] = "GENCLS"
        gencls_idx_by_gen[g.id] = dyn_idx
    messages += overrated_message(orig_grid, gens)
    messages += estimated_rating_message(orig_grid, gens)
    messages += [f"{text}: {name_some(orig_grid, ids)}." for text, ids in assumed.items()]

    for ld in grid.loads:
        if not ld.in_service or ld.bus not in bus_idx:
            continue
        scale = float(ld.scaling)
        ss.add(
            "PQ",
            idx=ld.id,
            bus=bus_idx[ld.bus],
            Vn=float(bus_by_id[ld.bus].vn_kv),
            p0=float(ld.p_mw) * scale / base_mva,
            q0=float(ld.q_mvar) * scale / base_mva,
            vmax=1.5,
            vmin=0.5,
        )

    for sg in grid.static_generators:
        if not sg.in_service or sg.bus not in bus_idx:
            continue
        scale = float(sg.scaling)
        ss.add(
            "PQ",
            idx=f"{sg.id}__pq",
            bus=bus_idx[sg.bus],
            Vn=float(bus_by_id[sg.bus].vn_kv),
            p0=-float(sg.p_mw) * scale / base_mva,
            q0=-float(sg.q_mvar) * scale / base_mva,
            vmax=1.5,
            vmin=0.5,
        )

    for st in grid.storages:
        if not st.in_service or st.bus not in bus_idx:
            continue
        ss.add(
            "PQ",
            idx=f"{st.id}__pq",
            bus=bus_idx[st.bus],
            Vn=float(bus_by_id[st.bus].vn_kv),
            p0=float(st.p_mw) / base_mva,
            q0=0.0,
            vmax=1.5,
            vmin=0.5,
        )

    for sh in grid.shunts:
        if not sh.in_service or sh.bus not in bus_idx:
            continue
        ss.add(
            "Shunt",
            idx=sh.id,
            bus=bus_idx[sh.bus],
            Sn=float(base_mva),
            Vn=float(bus_by_id[sh.bus].vn_kv),
            g=float(sh.p_mw) / base_mva,
            b=-float(sh.q_mvar) / base_mva,
        )

    branch_idx_by_grid_id: dict[str, str] = {}
    for ln in grid.lines:
        if (
            not ln.in_service
            or ("line", ln.id) in opened
            or ln.from_bus not in bus_idx
            or ln.to_bus not in bus_idx
        ):
            continue
        vn_from = float(bus_by_id[ln.from_bus].vn_kv)
        z_base = vn_from**2 / base_mva
        parallel = max(int(ln.parallel), 1)
        r_pu = float(ln.r_ohm_per_km) * float(ln.length_km) / parallel / z_base
        x_pu = float(ln.x_ohm_per_km) * float(ln.length_km) / parallel / z_base
        c_farad = (
            float(ln.c_nf_per_km) * 1e-9 * float(ln.length_km) * parallel
        )
        b_pu = 2.0 * math.pi * freq * c_farad * z_base
        ss.add(
            "Line",
            idx=ln.id,
            bus1=bus_idx[ln.from_bus],
            bus2=bus_idx[ln.to_bus],
            Sn=float(base_mva),
            Vn1=vn_from,
            Vn2=float(bus_by_id[ln.to_bus].vn_kv),
            fn=freq,
            r=r_pu,
            x=max(x_pu, 1e-8),
            b=b_pu,
            g=0.0,
            trans=0,
            tap=1.0,
        )
        branch_idx_by_grid_id[ln.id] = ln.id

    for tr in grid.transformers:
        if (
            not tr.in_service
            or ("transformer", tr.id) in opened
            or tr.hv_bus not in bus_idx
            or tr.lv_bus not in bus_idx
        ):
            continue
        parallel = max(int(tr.parallel), 1)
        r_own = float(tr.vkr_percent) / 100.0
        x_own = (
            math.sqrt(max(float(tr.vk_percent) ** 2 - float(tr.vkr_percent) ** 2, 0.0))
            / 100.0
        )
        scale = (base_mva / float(tr.sn_mva)) / parallel
        hv_bus = bus_by_id[tr.hv_bus]
        lv_bus = bus_by_id[tr.lv_bus]
        tap = (float(tr.vn_hv_kv) / float(tr.vn_lv_kv)) / (
            float(hv_bus.vn_kv) / float(lv_bus.vn_kv)
        )
        ss.add(
            "Line",
            idx=tr.id,
            bus1=bus_idx[tr.hv_bus],
            bus2=bus_idx[tr.lv_bus],
            Sn=float(base_mva),
            Vn1=float(hv_bus.vn_kv),
            Vn2=float(lv_bus.vn_kv),
            fn=freq,
            r=r_own * scale,
            x=max(x_own * scale, 1e-8),
            b=0.0,
            g=0.0,
            trans=1,
            tap=tap,
            phi=0.0,
        )
        branch_idx_by_grid_id[tr.id] = tr.id

    n_fault = 0
    n_toggle = 0
    fault_windows: list[tuple[str, float | None]] = []
    for ev in events:
        if not isinstance(ev, dict):
            raise ValueError(f"event must be a dict, got {type(ev).__name__}")
        etype = str(ev.get("type", "")).lower()
        if etype == "fault":
            bus_id = part.fusion.bus_map.get(ev.get("bus"))
            if ev.get("bus") in part.elsewhere:
                raise ValueError(
                    f"The faulted bus is fed by another supply, which is not simulated: {ev.get('bus')!r}"
                )
            if bus_id not in bus_idx:
                raise ValueError(
                    f"fault event references a bus that is unknown or has no supply: {ev.get('bus')!r}"
                )
            t_on = ev.get("t_on", ev.get("time_s", ev.get("t")))
            if t_on is None:
                raise ValueError("fault event requires t_on")
            t_on = float(t_on)
            t_off = ev.get("t_off", ev.get("clear_time_s", ev.get("tc")))
            z_fault = float(ev.get("z", ev.get("impedance_pu", ev.get("xf", 0.05))))
            if z_fault <= 0:
                raise ValueError("fault impedance z must be positive")
            if ext_grid is not None and bus_id == slack_bus_id and FAULT_AT_GRID not in messages:
                messages.append(FAULT_AT_GRID)
            if z_fault < _MIN_Z_FAULT:
                messages.append(
                    f"The fault impedance was raised to {_MIN_Z_FAULT:g} per unit, because ANDES can "
                    "fail to recover the voltage after a fault closer to zero."
                )
                z_fault = _MIN_Z_FAULT
            kwargs: dict = {}
            if t_off is not None:
                t_off = float(t_off)
                if t_off <= t_on:
                    raise ValueError("fault t_off must be after t_on")
                kwargs["tc"] = t_off
            ss.add(
                "Fault",
                idx=f"Fault_{n_fault}",
                bus=bus_idx[bus_id],
                tf=t_on,
                xf=z_fault,
                rf=0.0,
                **kwargs,
            )
            n_fault += 1
            fault_windows.append((bus_id, t_off))
        elif etype == "trip":
            element = str(ev.get("element", "")).lower()
            if element not in ("line", "transformer"):
                raise ValueError(
                    f"trip event element must be 'line' or 'transformer', got {element!r}"
                )
            eid = ev.get("id", ev.get("element_id"))
            if eid not in branch_idx_by_grid_id:
                raise ValueError(f"trip event references unknown {element} id {eid!r}")
            t_trip = ev.get("t", ev.get("time_s"))
            if t_trip is None:
                raise ValueError("trip event requires t")
            ss.add(
                "Toggle",
                idx=f"Toggle_{n_toggle}",
                model="Line",
                dev=branch_idx_by_grid_id[eid],
                t=float(t_trip),
            )
            n_toggle += 1
        else:
            raise ValueError(
                f"unsupported event type {etype!r}; use 'fault' or 'trip'"
            )

    if not ss.setup():
        return _empty_result([*messages, "ANDES system setup failed."])

    pflow_ok = bool(ss.PFlow.run())
    if not pflow_ok:
        return _empty_result([*messages, "ANDES power flow did not converge."])

    ss.TDS.config.tf = float(tf)
    ss.TDS.config.tstep = float(dt)
    ss.TDS.config.fixt = 1
    ss.TDS.config.shrinkt = 1
    ss.TDS.config.criteria = 0
    ss.TDS.config.no_tqdm = 1

    tds_ok = False
    try:
        tds_ok = bool(ss.TDS.run())
    except Exception as exc:
        messages.append(f"ANDES TDS raised {type(exc).__name__}: {exc}")
        tds_ok = False
    if not tds_ok:
        err = str(getattr(ss.TDS, "err_msg", "") or "").strip()
        msg = "ANDES TDS did not complete."
        if err:
            msg = f"{msg} {err}"
        messages.append(msg)

    t_arr, gen_angle, gen_speed, bus_vm = _extract_series(ss, gencls_idx_by_gen, bus_idx)
    finite = all(
        bool(np.isfinite(np.asarray(series, dtype=float)).all())
        for group in (gen_angle, gen_speed, bus_vm)
        for series in group.values()
    )
    if not finite:
        messages.append("ANDES gave results that are not finite numbers.")
        tds_ok = False
    if ext_grid is not None:
        # The grid keeps its angle, so machines that slip together have lost synchronism too.
        grid_deg = math.degrees(slack_a0)
        separation = _separation_deg({**gen_angle, "": np.full(len(t_arr), grid_deg)})
        ref_rad = slack_a0
    else:
        separation = _separation_deg(gen_angle)
        ref_rad = None

    loss: list[str] = []
    if len(t_arr) > 0:
        angles_rad = np.column_stack(
            [np.deg2rad(np.asarray(gen_angle[g.id], dtype=float)) for g in gens]
        )
        weights = [weights_by_gen[g.id] for g in gens]
        lost_idx = out_of_step(angles_rad, weights, ref=ref_rad)
        loss = [gens[i].id for i in lost_idx]
        if tds_ok and loss and apart_only_at_end(angles_rad, weights, lost_idx, ref=ref_rad) == lost_idx:
            messages.append(apart_at_end_message(orig_grid, loss))

    dead = _not_recovered(t_arr, bus_vm, fault_windows) if n_toggle == 0 else []
    if dead:
        messages.append(
            f"ANDES did not find the voltage again after the fault was cleared: {name_some(orig_grid, dead)} "
            "stayed at zero. That is an error of the calculation, so do not rely on this result. Use a "
            "higher fault impedance or the simplified stability study."
        )

    single_island = ext_grid is None and len(gens) == 1
    if tds_ok and not loss and not single_island and separation > 180.0:
        messages.append(SWING_RECOVERED_MESSAGE)
    if single_island and len(t_arr) > 0:
        messages.append(single_island_message(orig_grid, [gens[0].id]))

    keep = _downsample_indices(len(t_arr))
    result = {
        "converged": bool(pflow_ok and tds_ok),
        "pflow_converged": True,
        "tds_converged": bool(tds_ok),
        "t": [float(x) for x in t_arr[keep]],
        "gen_angle_deg": {
            gid: [float(x) for x in np.asarray(series)[keep]]
            for gid, series in gen_angle.items()
        },
        "gen_speed_pu": {
            gid: [float(x) for x in np.asarray(series)[keep]]
            for gid, series in gen_speed.items()
        },
        "bus_vm_pu": part.spread(
            {
                bid: [float(x) for x in np.asarray(series)[keep]]
                for bid, series in bus_vm.items()
            }
        ),
        "max_angle_separation_deg": float(separation),
        "machine_models": dict(machine_model_by_gen),
        "detailed_machines": sorted(g for g, m in machine_model_by_gen.items() if m == "GENROU"),
        "stable": bool(tds_ok and not loss),
        "loss_of_synchronism": loss,
        "messages": messages,
        "solver": f"andes-{getattr(andes, '__version__', 'unknown')}",
    }
    return result


def _not_recovered(t_arr, bus_vm: dict, faults: list[tuple[str, float | None]]) -> list[str]:
    """Faulted buses that stay at zero voltage for 0.1 s although every fault is cleared.

    ANDES can settle on zero voltage there, which also solves its equations. When
    machines really slip, the voltage only touches zero for a moment.
    """
    if not faults or any(t_off is None for _, t_off in faults):
        return []
    cleared = max(t_off for _, t_off in faults)
    t = np.asarray(t_arr, dtype=float)
    out = []
    for bus in dict.fromkeys(bus for bus, _ in faults):
        since = None
        for time, vm in zip(t, np.asarray(bus_vm[bus], dtype=float)):
            if time <= cleared or not abs(vm) < 0.01:
                since = None
                continue
            since = time if since is None else since
            if time - since >= 0.1:
                out.append(bus)
                break
    return out


def _extract_series(ss, gencls_idx_by_gen: dict[str, str], bus_idx: dict[str, int]):
    t_arr = np.asarray(ss.dae.ts.t, dtype=float).ravel()
    n = len(t_arr)
    gen_angle: dict[str, np.ndarray] = {gid: np.zeros(n) for gid in gencls_idx_by_gen}
    gen_speed: dict[str, np.ndarray] = {gid: np.zeros(n) for gid in gencls_idx_by_gen}
    bus_vm: dict[str, np.ndarray] = {bid: np.zeros(n) for bid in bus_idx}
    if n == 0:
        return t_arr, gen_angle, gen_speed, bus_vm

    xs = np.asarray(ss.dae.ts.x, dtype=float)
    ys = np.asarray(ss.dae.ts.y, dtype=float)
    inv_gencls = {v: k for k, v in gencls_idx_by_gen.items()}
    # Both GENCLS and GENROU expose delta/omega states; read whichever exists.
    dyn_ids: list[str] = []
    delta_addr_list: list = []
    omega_addr_list: list = []
    for model in ("GENCLS", "GENROU"):
        try:
            devs = getattr(ss, model)
            ids = [str(x) for x in devs.idx.v]
            d_addr = np.asarray(devs.delta.a).ravel()
            o_addr = np.asarray(devs.omega.a).ravel()
        except Exception:
            continue
        for k, andes_idx in enumerate(ids):
            if andes_idx in inv_gencls:
                dyn_ids.append(andes_idx)
                delta_addr_list.append(d_addr[k] if k < len(d_addr) else -1)
                omega_addr_list.append(o_addr[k] if k < len(o_addr) else -1)
    if xs.ndim == 2 and xs.shape[0] == n:
        for andes_idx, a_delta, a_omega in zip(dyn_ids, delta_addr_list, omega_addr_list):
            gid = inv_gencls.get(andes_idx)
            if gid is None:
                continue
            a_delta = int(a_delta)
            a_omega = int(a_omega)
            if 0 <= a_delta < xs.shape[1]:
                gen_angle[gid] = xs[:, a_delta]
            if 0 <= a_omega < xs.shape[1]:
                gen_speed[gid] = xs[:, a_omega]

    inv_bus = {v: k for k, v in bus_idx.items()}
    try:
        bus_ids_andes = [int(x) for x in ss.Bus.idx.v]
        bus_v_addr = np.asarray(ss.Bus.v.a).ravel()
    except Exception:
        bus_ids_andes, bus_v_addr = [], np.array([])
    if ys.ndim == 2 and ys.shape[0] == n:
        for k, andes_bus_idx in enumerate(bus_ids_andes):
            bid = inv_bus.get(andes_bus_idx)
            if bid is None or k >= len(bus_v_addr):
                continue
            addr = int(bus_v_addr[k])
            if 0 <= addr < ys.shape[1]:
                bus_vm[bid] = ys[:, addr]

    gen_angle_deg = {gid: np.rad2deg(values) for gid, values in gen_angle.items()}
    return t_arr, gen_angle_deg, gen_speed, bus_vm


def _separation_deg(gen_angle_deg: dict[str, np.ndarray]) -> float:
    if not gen_angle_deg:
        return 0.0
    series = [np.asarray(s, dtype=float) for s in gen_angle_deg.values() if len(s)]
    if not series:
        return 0.0
    if len(series) == 1:
        return float(np.max(np.abs(series[0] - series[0][0]))) if len(series[0]) else 0.0
    stacked = np.vstack(series)
    return float(np.max(stacked.max(axis=0) - stacked.min(axis=0)))


def _main_stdin_json() -> int:
    """Entry point of the external ANDES runtime (see ``solvers/andes_runtime.py``).

    Reads ``{"grid", "events", "options"}`` as JSON on stdin and writes the
    result dict as one JSON line on stdout (last line; ANDES may print before
    it). Errors come back as ``{"error", "error_type"}`` with exit code 0.
    """
    import json
    import sys

    payload = json.loads(sys.stdin.read())
    try:
        grid = VoltGrid.model_validate(payload["grid"])
        result = run_andes(grid, payload.get("events") or [], **(payload.get("options") or {}))
    except (RuntimeError, ValueError) as exc:
        result = {"error": str(exc), "error_type": type(exc).__name__}
    sys.stdout.write("\n" + json.dumps(result) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    import sys

    if "--stdin-json" in sys.argv:
        raise SystemExit(_main_stdin_json())
    raise SystemExit("usage: python -m voltengine.solvers.dynamics_andes --stdin-json")
