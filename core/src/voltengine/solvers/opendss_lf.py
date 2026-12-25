"""Optional OpenDSS-backed 3-phase unbalanced load flow (D2).

Conventions and limitations (verified empirically against pandapower on a
Dyn11 test case, LV vm within 0.02%):

- Per-unit voltages are computed from each bus's own ``vn_kv``
  (LN base = vn/sqrt(3)); OpenDSS's ``calcVoltageBases`` propagation is
  not relied upon (it silently kept a 12.47 kV default base in tests).
- The slack is a ``Vsource`` at the first in-service external-grid bus
  (else a slack generator's bus), with the external grid's
  ``vm_pu``/``va_degree`` or the generator's ``vm_pu``; without a supply
  nothing is solved. Other synchronous generators are constant-PQ (model 1)
  at the reactive power of the AC load flow; their voltage setpoints are not
  regulated in this unbalanced LF, and a message says so.
- Loads that differ between the phases become one single-phase load per
  phase; ``connection == "delta"`` makes a/b/c the ab/bc/ca branches, as in
  ``unbalanced_lf``. When only some phases are studied, balanced elements
  put their whole power on these phases.
- Shunts are constant-impedance loads (model 2), rated at their own voltage.
- A transformer is a bank of three single-phase units (``x~1`` to ``x~3``) wired
  by ``vector_group``, with the clock number of ``shift_degree``, so voltages and
  angles are comparable phase by phase with the other studies. Its zero-sequence
  impedance is the short-circuit impedance. A star without ``n`` has a floating
  neutral. Behind it, and on the delta side of a unit, balanced elements are
  connected in delta: there is no neutral for them. When an unbalanced load has no path for its neutral current (Yyn), the
  study refuses: the magnetising impedance that sets the voltages is not in the model.
- Zero-sequence line data falls back to R0=3·R1, X0=3·X1, C0=C1 when the
  grid line has no zero-sequence fields.
- Line capacitance uses OpenDSS nanofarads per km (matching ``c_nf_per_km``);
  transformer reactance ``X1`` is percent (this backend: ``%Rs`` split equally
  across both windings + ``X1``).
"""

from __future__ import annotations

import math
import re

from voltengine.cgm.models import _parse_vector_group_clock
from voltengine.solvers.bus_fusion import (
    NO_SUPPLY,
    live_network,
    name_some,
    open_branches,
    reachable_buses,
    supply_buses,
)
from voltengine.solvers.dynamics import generator_powers_from_balance
from voltengine.solvers.motor_loads import motors_as_loads
from voltengine.solvers.studies import run_load_flow

_PHASE_NODE = {"A": 1, "B": 2, "C": 3}
# Outside this band OpenDSS would turn a constant power into a constant impedance.
_CONSTANT_POWER = "model=1 vminpu=0.5 vmaxpu=1.5"


def _dss():
    try:
        import opendssdirect as dss  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "opendssdirect is not installed. Install with: pip install 'voltengine[opendss]'"
        ) from exc
    return dss


def _windings(tr) -> tuple[tuple[bool, bool], tuple[bool, bool], int]:
    """(delta, earthed) of the HV and the LV winding, and the clock number.

    Each phase of a zigzag winding takes the difference of two legs. That equals a
    star here with the opposite winding changed between star and delta.
    """
    match = re.match(r"\s*(YN|ZN|[YDZ])(YN|ZN|[YDZ])", tr.vector_group or "Dyn11", re.IGNORECASE)
    hv, lv = (x.upper() for x in match.groups()) if match else ("YN", "YN")
    delta = ((hv == "D") != ("Z" in lv), (lv == "D") != ("Z" in hv))
    odd = delta[0] != delta[1]
    clocks = (round(tr.shift_degree / 30.0) % 12, _parse_vector_group_clock(tr.vector_group or ""))
    clock = next((c % 12 for c in clocks if c is not None and c % 2 == odd), 11 if odd else 0)
    return (delta[0], "N" in hv and not delta[0]), (delta[1], "N" in lv and not delta[1]), clock


def _with_neutral_path(grid, roots) -> set[str]:
    """Buses from which a neutral current can return to ``roots`` or through an earthed star to a delta winding.

    Three-winding units are not looked at.
    """
    roots, links = list(roots), []
    opened = open_branches(grid)
    for tr in grid.transformers:
        if not tr.in_service or ("transformer", tr.id) in opened:
            continue
        (hv_delta, hv_earthed), (lv_delta, lv_earthed), _ = _windings(tr)
        if hv_earthed and lv_earthed:
            links.append(tr)
        elif hv_earthed and lv_delta:
            roots.append(tr.hv_bus)
        elif lv_earthed and hv_delta:
            roots.append(tr.lv_bus)
    return reachable_buses(grid.model_copy(update={"transformers": links, "transformers3w": []}), roots)


def _without_neutral_path(grid, zigzag_roots=()) -> set[str]:
    """Live buses with no way back to the supply or a delta winding for a neutral current."""
    grid = grid.model_copy(update={"transformers3w": []})
    supply = supply_buses(grid)[:1]
    return reachable_buses(grid, supply) - _with_neutral_path(grid, [*supply, *zigzag_roots])


def _not_solved(messages: list[str], slack_bus: str | None = None) -> dict:
    return {
        "converged": False,
        "bus_voltages": {},
        "element_powers": {},
        "losses_kw": 0.0,
        "iterations": 0,
        "messages": messages,
        "slack_bus": slack_bus,
        "solver": "OpenDSS (opendssdirect)",
    }


def _phase_powers(ld) -> list[complex]:
    """P + jQ in kW and kvar of a load on a, b and c (ab, bc and ca for delta)."""
    p = (ld.p_a_mw, ld.p_b_mw, ld.p_c_mw)
    q = (ld.q_a_mvar, ld.q_b_mvar, ld.q_c_mvar)
    if any(v is not None for v in (*p, *q)):
        split = [complex(p_ph or 0.0, q_ph or 0.0) for p_ph, q_ph in zip(p, q)]
    else:
        share = complex(ld.p_mw, ld.q_mvar) / len(ld.phases)
        split = [share if ph in ld.phases else 0j for ph in "abc"]
    return [s * float(ld.scaling) * 1000.0 for s in split]


def run_opendss_load_flow(grid, *, phases: str = "ABC") -> dict:
    dss = _dss()
    phases = "".join(c for c in phases.upper() if c in _PHASE_NODE) or "ABC"
    suffix = "." + ".".join(str(_PHASE_NODE[c]) for c in phases)

    if not supply_buses(grid):
        return _not_solved([NO_SUPPLY])
    grid = motors_as_loads(grid)
    original = grid
    part = live_network(grid)
    grid = part.grid
    messages = list(part.messages)
    bus_by_id = {b.id: b for b in grid.buses if b.in_service}
    ext_by_bus = {e.bus: e for e in grid.external_grids if e.in_service}
    slack_bus_id = supply_buses(grid)[0]
    slack_bus = bus_by_id[slack_bus_id]
    ext = ext_by_bus.get(slack_bus_id)
    if ext:
        slack_pu = float(ext.vm_pu)
    else:
        slack_pu = next(
            float(g.vm_pu) for g in grid.generators if g.in_service and g.slack and g.bus == slack_bus_id
        )
    slack_ang = float(ext.va_degree) if ext else 0.0

    def kv_of(bus_id: str, vn_kv: float | None = None) -> float:
        """Rated voltage of an element: line to neutral when it has a single phase."""
        kv = float(vn_kv or bus_by_id[bus_id].vn_kv)
        return kv / math.sqrt(3.0) if len(phases) == 1 else kv

    no_neutral = _without_neutral_path(grid)

    def conn_of(bus_id: str, delta: bool = False) -> str:
        """Connection of a balanced element: in star its phase currents need a neutral."""
        return "delta" if len(phases) == 3 and (delta or bus_id in no_neutral) else "wye"

    if len(phases) < 3:
        messages.append(
            f"Studied phases: {', '.join(phases)}. Three-phase loads and sources put their whole "
            "power on these."
        )

    gens = [g for g in grid.generators if g.in_service and g.bus != slack_bus_id]
    gen_powers: dict[str, tuple[float, float]] = {}
    if gens:
        lf = run_load_flow(grid)
        if lf.converged:
            gen_powers = generator_powers_from_balance(grid, lf)
        known_q = [g.id for g in gens if g.id in gen_powers]
        zero_q = [g.id for g in gens if g.id not in gen_powers]
        if known_q:
            messages.append(
                "The voltage of these generators is not regulated in this study; they run at the "
                f"active and reactive power from the balanced load flow: {name_some(grid, known_q)}."
            )
        if zero_q:
            why = (
                "an external grid shares their busbar"
                if lf.converged
                else "the balanced load flow did not converge"
            )
            messages.append(
                "The voltage of these generators is not regulated in this study; they run without "
                f"reactive power because {why}: {name_some(grid, zero_q)}."
            )

    freq_hz = float(grid.frequency_hz)
    dss.Text.Command("clear")
    try:
        # Set base frequency before creating the circuit; restore 60 Hz afterwards so it does not leak.
        dss.Text.Command(f"set DefaultBaseFrequency={freq_hz}")
        dss.Text.Command(
            f"new circuit.voltengine bus1={slack_bus_id} basekv={slack_bus.vn_kv}"
        )
        # Edit the circuit's built-in Vsource (instead of adding a second Vsource that averages with it)
        # with negligible source impedance (MVAsc=1e9) so the slack bus holds V and angle under load.
        dss.Text.Command(
            f"edit Vsource.source pu={slack_pu} angle={slack_ang} MVAsc3=1e9 MVAsc1=1e9"
        )

        reached = reachable_buses(grid, [slack_bus_id])
        if set(supply_buses(grid)) - reached:
            messages.append(
                "Only the first supply is modelled here: parts fed by another supply show no voltage."
            )
        others = [
            e.name or e.id
            for e in grid.external_grids
            if e.in_service and e.bus != slack_bus_id and e.bus in reached
        ]
        if others:
            messages.append(
                "Only the first supply is modelled here and feeds the whole network. These external "
                f"grids were left out: {', '.join(others)}."
            )

        for ln in grid.lines:
            if not ln.in_service:
                continue
            par = max(int(ln.parallel or 1), 1)
            r0 = ln.r0_ohm_per_km if ln.r0_ohm_per_km is not None else 3 * ln.r_ohm_per_km
            x0 = ln.x0_ohm_per_km if ln.x0_ohm_per_km is not None else 3 * ln.x_ohm_per_km
            c0 = ln.c0_nf_per_km if ln.c0_nf_per_km is not None else ln.c_nf_per_km
            dss.Text.Command(
                f"new line.{ln.id} bus1={ln.from_bus}.1.2.3 bus2={ln.to_bus}.1.2.3 "
                f"r1={ln.r_ohm_per_km / par} x1={ln.x_ohm_per_km / par} "
                f"c1={ln.c_nf_per_km * par} "
                f"r0={r0 / par} x0={x0 / par} c0={c0 * par} "
                f"length={ln.length_km} units=km"
            )

        wrong_shift, zigzag = [], []
        for number, tr in enumerate(grid.transformers):
            if not tr.in_service:
                continue
            par = max(int(tr.parallel or 1), 1)
            hv, lv, clock = _windings(tr)
            if abs((tr.shift_degree - 30.0 * clock + 180.0) % 360.0 - 180.0) > 0.5:
                wrong_shift.append(tr.name or tr.id)
            if "z" in (tr.vector_group or "").lower() and not {tr.hv_bus, tr.lv_bus} & no_neutral:
                zigzag.append(tr.name or tr.id)
            x1 = math.sqrt(max(float(tr.vk_percent) ** 2 - float(tr.vkr_percent) ** 2, 0.0))
            half_r = float(tr.vkr_percent) / 2.0
            tap_hv, tap_lv = 1.0, 1.0
            step = (int(tr.tap_pos or 0) - int(tr.tap_neutral or 0)) * float(tr.tap_step_percent or 0.0) / 100.0
            if (tr.tap_side or "hv") == "lv":
                tap_lv = 1.0 + step
            else:
                tap_hv = 1.0 + step
            iron = tr.pfe_kw / (tr.sn_mva * 1000.0) * 100.0
            # At least 1 ppm, far above the anti-float reactance, so that a floating star point settles.
            magnetising = max(math.sqrt(max(tr.i0_percent**2 - iron**2, 0.0)), 1e-4)
            # In steps of 30 degrees: 4 for each LV phase moved on, 6 for a reversed winding.
            turn = hv[0] - lv[0] + clock
            moved, reverse = next((m, r) for m in range(3) for r in (0, 1) if (4 * m + 6 * r + turn) % 12 == 0)

            def nodes(k: int, winding: tuple[bool, bool], floating: int) -> list[int]:
                delta, earthed = winding
                return [k % 3 + 1, (k + 1) % 3 + 1 if delta else 0 if earthed else floating]

            for k in range(3):
                ends = nodes(k, hv, 4 + 2 * number), nodes(k + moved, lv, 5 + 2 * number)[:: -1 if reverse else 1]
                buses = ",".join(f"{bus}.{a}.{b}" for bus, (a, b) in zip((tr.hv_bus, tr.lv_bus), ends))
                kvs = ",".join(
                    str(kv if delta else kv / math.sqrt(3.0))
                    for kv, (delta, _) in ((tr.vn_hv_kv, hv), (tr.vn_lv_kv, lv))
                )
                kva = tr.sn_mva * 1000.0 * par / 3.0
                dss.Text.Command(
                    f"new transformer.{tr.id}~{k + 1} phases=1 buses=[{buses}] conns=[wye,wye] kvs=[{kvs}] "
                    f"kvas=[{kva},{kva}] %Rs=[{half_r},{half_r}] X1={x1} taps=[{tap_hv},{tap_lv}] "
                    f"%noloadloss={iron} %imag={magnetising} ppm_antifloat=0.01"
                )
        if wrong_shift:
            messages.append(
                "The entered phase shift of these transformers does not fit their vector group; this "
                f"study uses the vector group: {', '.join(wrong_shift)}."
            )
        if zigzag:
            messages.append(
                "This study uses the short-circuit impedance also for the neutral current of these "
                f"transformers with a zigzag winding: {', '.join(zigzag)}."
            )

        cut_loads: list[str] = []
        neutral_load_buses: set[str] = set()
        for ld in grid.loads:
            if not ld.in_service:
                continue
            split = _phase_powers(ld)
            delta = ld.connection == "delta"
            if max(abs(s - split[0]) for s in split) <= 1e-9 * abs(sum(split)):
                total = sum(split)
                dss.Text.Command(
                    f"new load.{ld.id} bus1={ld.bus}{suffix} phases={len(phases)} "
                    f"conn={conn_of(ld.bus, delta)} "
                    f"kv={kv_of(ld.bus)} kw={total.real} kvar={total.imag} {_CONSTANT_POWER}"
                )
                continue
            vn_kv = float(bus_by_id[ld.bus].vn_kv)
            for ends, s in zip(("AB", "BC", "CA") if delta else "ABC", split):
                if not s:
                    continue
                if not set(ends) <= set(phases):
                    cut_loads.append(ld.id)
                    continue
                if not delta:
                    neutral_load_buses.add(ld.bus)
                nodes = ".".join(str(_PHASE_NODE[ph]) for ph in ends)
                # "~" cannot be in an element id, so this name is always free.
                dss.Text.Command(
                    f"new load.{ld.id}~{ends} bus1={ld.bus}.{nodes} phases=1 "
                    f"conn={'delta' if delta else 'wye'} "
                    f"kv={vn_kv if delta else vn_kv / math.sqrt(3.0)} "
                    f"kw={s.real} kvar={s.imag} {_CONSTANT_POWER}"
                )
        if cut_loads:
            messages.append(
                "Load on phases that are not studied was left out: "
                f"{name_some(grid, cut_loads)}."
            )

        for gen in gens:
            p_mw, q_mvar = gen_powers.get(gen.id, (float(gen.p_mw), 0.0))
            dss.Text.Command(
                f"new generator.{gen.id} bus1={gen.bus}{suffix} phases={len(phases)} conn={conn_of(gen.bus)} "
                f"kv={kv_of(gen.bus, gen.vn_kv)} kw={p_mw * 1000.0} kvar={q_mvar * 1000.0} "
                f"{_CONSTANT_POWER}"
            )
        for sg in grid.static_generators:
            if not sg.in_service:
                continue
            scaling = float(sg.scaling)
            dss.Text.Command(
                f"new generator.{sg.id} bus1={sg.bus}{suffix} phases={len(phases)} conn={conn_of(sg.bus)} "
                f"kv={kv_of(sg.bus)} kw={sg.p_mw * scaling * 1000.0} "
                f"kvar={sg.q_mvar * scaling * 1000.0} {_CONSTANT_POWER}"
            )
        for st in grid.storages:
            if not st.in_service:
                continue
            # OpenDSS Generator with negative kw acts as a load (charging).
            dss.Text.Command(
                f"new generator.{st.id} bus1={st.bus}{suffix} phases={len(phases)} conn={conn_of(st.bus)} "
                f"kv={kv_of(st.bus)} kw={-st.p_mw * 1000.0} kvar=0 {_CONSTANT_POWER}"
            )

        for sh in grid.shunts:
            if not sh.in_service or not (sh.p_mw or sh.q_mvar):
                continue
            dss.Text.Command(
                f"new load.{sh.id} bus1={sh.bus}{suffix} phases={len(phases)} conn={conn_of(sh.bus)} "
                f"kv={kv_of(sh.bus, sh.vn_kv)} kw={sh.p_mw * 1000.0} kvar={sh.q_mvar * 1000.0} "
                "model=2 vminpu=0.1 vmaxpu=3"
            )

        if len(phases) < 3:
            equipment = (grid.loads, grid.generators, grid.static_generators, grid.storages, grid.shunts)
            neutral_load_buses = {el.bus for items in equipment for el in items if el.in_service}
        stuck = no_neutral & neutral_load_buses
        # The star point of a zigzag winding does carry a neutral current; only this model cannot.
        zigzag_units = [
            (tr, bus)
            for tr in grid.transformers
            if tr.in_service
            for bus, winding in zip((tr.hv_bus, tr.lv_bus), re.findall("[YZD]N?", (tr.vector_group or "").upper()))
            if winding == "ZN" and bus in no_neutral
        ]
        by_zigzag = stuck - _without_neutral_path(grid, [bus for _, bus in zigzag_units])
        if by_zigzag:
            names = ", ".join(dict.fromkeys(f"{tr.name or tr.id} ({tr.vector_group})" for tr, _ in zigzag_units))
            messages.append(
                "This study cannot model the zigzag winding of these transformers for a load between "
                f"phase and neutral that differs between the phases: {names}. Such a load is at these "
                f"busbars: {name_some(grid, by_zigzag)}."
            )
        stuck -= by_zigzag
        if by_zigzag and not stuck:
            return _not_solved(messages, slack_bus_id)
        if stuck:
            messages.append(
                "The phase voltages cannot be calculated because the load between phase and neutral "
                f"differs between the phases at these busbars: {name_some(grid, stuck)}. No transformer "
                "gives the neutral current a way back; that takes an earthed neutral opposite a delta "
                "winding. In a star-star unit with one neutral, such as Yyn0, this current magnetises "
                "the core, and the network data has no value for that."
            )
            return _not_solved(messages, slack_bus_id)

        dss.Text.Command("calcVoltageBases")
        dss.Text.Command("solve")
        converged = bool(dss.Solution.Converged())
        if not converged:
            messages.append(
                "OpenDSS found no solution, so the voltages shown are not valid. Check for loads that are "
                "too large for the lines and transformers that feed them, and for transformers in parallel or "
                "in a ring whose phase shifts do not match."
            )

        known = {name.lower() for name in dss.Circuit.AllBusNames()}
        bus_voltages: dict[str, dict] = {}
        for bus in bus_by_id.values():
            if bus.id.lower() not in known:  # nothing in the circuit touches this bus
                continue
            dss.Circuit.SetActiveBus(bus.id)
            vals = dss.Bus.VMagAngle()
            node_idx = {int(n): idx for idx, n in enumerate(dss.Bus.Nodes())}
            vm: dict[str, float] = {}
            va: dict[str, float] = {}
            vln: dict[str, float] = {}
            ln_base_v = float(bus.vn_kv) * 1000.0 / math.sqrt(3.0)
            for ph in phases:
                idx = node_idx.get(_PHASE_NODE[ph])
                mag, ang = (0.0, 0.0) if idx is None else (float(vals[2 * idx]), float(vals[2 * idx + 1]))
                vln[ph] = mag
                vm[ph] = mag / ln_base_v if ln_base_v > 0 else 0.0
                va[ph] = ang
            bus_voltages[bus.id] = {"vm_pu": vm, "va_degree": va, "vln_mag": vln}
        if not all(
            math.isfinite(x)
            for row in bus_voltages.values()
            for x in (*row["vln_mag"].values(), *row["va_degree"].values())
        ):
            converged = False
            messages.append("OpenDSS gave voltages that are not finite numbers.")
        bus_voltages = part.spread(bus_voltages)

        element_powers: dict[str, dict[str, float]] = {}
        for kind, elements in (("Line", grid.lines), ("Transformer", grid.transformers)):
            for element in elements:
                if not element.in_service:
                    continue
                try:
                    kw = kvar = 0.0
                    for unit in ("",) if kind == "Line" else ("~1", "~2", "~3"):
                        dss.Circuit.SetActiveElement(f"{kind}.{element.id}{unit}")
                        powers = dss.CktElement.Powers()
                        powers = powers[: len(powers) // 2]  # the first end
                        kw += sum(powers[0::2])
                        kvar += sum(powers[1::2])
                    element_powers[element.id] = {"p_kw": kw, "q_kvar": kvar}
                except Exception:
                    continue

        for element in (*original.lines, *original.transformers):
            if element.id in part.fusion.collapsed_branch_ids and element.in_service:
                element_powers[element.id] = {"p_kw": 0.0, "q_kvar": 0.0}  # both ends on one bus

        try:
            losses = dss.Circuit.Losses()
            losses_kw = float(losses[0]) / 1000.0 if losses else 0.0
        except Exception:
            losses_kw = 0.0
        try:
            iterations = int(dss.Solution.Iterations())
        except Exception:
            iterations = 0
    finally:
        dss.Text.Command("set DefaultBaseFrequency=60")

    return {
        "converged": converged,
        "bus_voltages": bus_voltages,
        "element_powers": element_powers,
        "losses_kw": losses_kw,
        "iterations": iterations,
        "messages": messages,
        "slack_bus": slack_bus_id,
        "solver": "OpenDSS (opendssdirect)",
    }
