"""VoltGrid -> PSS(R)E RAW v36 export (D8).

Produces the sequential, comment-headed RAW dialect that PSS(R)E 36 writes
(and that ``voltengine.solvers.raw_import`` reads back): system-wide header,
then BUS / LOAD / FIXED SHUNT / GENERATOR / BRANCH / TRANSFORMER sections
terminated by a single ``Q``. Per-unit impedances use the grid system base
(``grid.sn_mva``, written as SBASE in the header).

Known conversions / losses (each reported in the returned notes list):

- Bus numbers: trailing integer of the VoltGrid bus id when present
  (``bus-101`` -> 101), else a unique sequential number from 1000.
- Slack: buses with an in-service external grid (or a ``slack`` generator)
  become IDE=3; buses with in-service synchronous generators become IDE=2.
- Static generators and storages have no basic-data equivalent: they are
  exported as loads (static gens as negative PL injection, storages at
  their signed p_mw), preserving net injection but not device semantics.
- ``parallel > 1`` lines/transformers collapse to one branch/record with
  scaled impedance and rating.
- Transformers export with ``CW=2, CZ=2`` using rated winding voltages
  (``NOMV1=vn_hv_kv``, ``NOMV2=vn_lv_kv``) and tap-adjusted ``WINDV1``/
  ``WINDV2`` in kV so both rated-voltage mismatches vs bus BASKV and
  per-unit impedance bases round-trip cleanly and match PSS/E ``tpunty=0``.
- Zero-sequence data, switchgear and the external-grid short-circuit
  strength (beyond MBASE at a slack bus with a generator record) are not
  represented in RAW (zero sequence lives in the paired SEQ file).
- Motors: induction motors export as CIMIND records (operating point from
  pn/efficiency/cos_phi, locked-rotor impedance split across stator/rotor
  leakage branches); synchronous motors export as generator records with
  negative PG/QG.
- Generator QG exports as 0 unless solved load-flow results are attached
  to the grid; PSS(R)E re-solves reactive dispatch itself.

Sequence export mapping (pandapower 3.5.6 IEC 60909 -> PSS/E SEQ v36):

| pandapower source | PSS/E sequence record | Mapping / limitation |
|---|---|---|
| line r0/x0/c0 | branch zero-sequence (R0, X0, B0) | Convert ohms and shunt susceptance to system pu; missing fields fall back as pandapower does (r0/x0 from positive sequence, c0 from c1). |
| transformer vk0/vkr0 + vector_group | transformer zero-sequence winding record | Encode grounded-wye/delta blocking from the two clock-letter connections; impedance is vk0/vkr0 on transformer MVA base. |
| three-winding transformer vk0/vkr0 pairs (else vk pairs) | 3W zero-sequence transformer record | Star-equivalent branches Z01/Z02/Z03 on system base (CZ0=CZG=1); three-digit CC per winding (2 earthed star, 1 series star, 4 delta/open, mirroring pandapower). |
| external-grid x0x_max/r0x0_max | zero-sequence source bus record | Z0 magnitude is X0/X1 times positive-sequence source magnitude; R0/X0 = r0x0_max. |
| synchronous generator xdss_pu/rdss_ohm (+xdp_pu) | generator Z2 record | pandapower stamps this impedance in the sequence source model; SEQ Z2 is converted from the generator MVA base to system base; ZXPDV carries xdp_pu when set (PSS/E transient-reactance ANSI mode). For Z0, pandapower stamps a fixed 1000+j1000 pu shunt rather than a physical generator zero-sequence model. |
| induction motor lrc_pu/rx | induction machine record | SEQ ILR2IR = lrc_pu, RTOX = rx (R/X); this record, not the RAW CIMIND detail, drives PSS/E fault contribution. |
| synchronous motor xdss_pu/rx | generator Z2 record | As synchronous generator, exported as a negative-output machine. |
| loads, inverter sources, storage, shunts, switches | none | pandapower IEC SC sequence-network builder does not include these as sequence sources; closed connectivity is reflected by RAW topology. |

PSS/E SEQ dialect details for winding grounding and source impedances are emitted
as v36 records. Unrepresentable VoltGrid generator Z0 and separate negative-
sequence machine data are explicitly noted; PSS/E uses Z2=Z1 for these machines.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.bus_fusion import (
    connected_windings,
    fuse_buses,
    name_some,
    open_ends,
    reachable_buses,
    supply_buses,
    switch_off_dead_parts,
)

_FREQUENCY_HZ = 50.0


def _bus_numbers(grid: VoltGrid) -> dict[str, int]:
    numbers: dict[str, int] = {}
    used: set[int] = set()
    fallback = 1000
    for bus in grid.buses:
        match = re.search(r"(\d+)$", bus.id or "")
        number = int(match.group(1)) if match else 0
        if number <= 0 or number in used:
            while fallback in used:
                fallback += 1
            number = fallback
            fallback += 1
        used.add(number)
        numbers[bus.id] = number
    return numbers


def _qname(name: str | None, width: int = 40) -> str:
    text = re.sub(r"[^A-Za-z0-9 _.\-]", " ", name or "").strip()[:width]
    return f"'{text:<{width}}'" if width else f"'{text}'"


def _ckt(count: int) -> str:
    return f"'{count} '"[:4]


def _solved_voltages(grid: VoltGrid) -> dict[str, tuple[float, float]]:
    results = (grid.results or {}).get("load_flow")
    buses = getattr(results, "buses", None)
    if not buses:
        return {}
    out: dict[str, tuple[float, float]] = {}
    for bus_id, bus_result in buses.items():
        vm = getattr(bus_result, "vm_pu", None)
        va = getattr(bus_result, "va_degree", None)
        if vm is not None and math.isfinite(vm):
            out[bus_id] = (float(vm), float(va or 0.0))
    return out


def _shift_start_angles(grid: VoltGrid, roots: dict[str, float]) -> dict[str, float]:
    """Starting angle per bus that follows the transformer phase shifts from the slack.

    PSS/E does not converge from all-zero angles across a large shift (a 150 deg
    three-winding LV winding, tested on PSS/E 36.7), so unsolved exports start
    each bus at the sum of the shifts on its path (LV lags HV by the shift).
    """
    adj: dict[str, list[tuple[str, float]]] = {}

    def link(a: str, b: str, delta_b_minus_a: float) -> None:
        adj.setdefault(a, []).append((b, delta_b_minus_a))
        adj.setdefault(b, []).append((a, -delta_b_minus_a))

    for ln in grid.lines:
        if ln.in_service:
            link(ln.from_bus, ln.to_bus, 0.0)
    for t in grid.transformers:
        if t.in_service:
            link(t.hv_bus, t.lv_bus, -float(t.shift_degree))
    ends = open_ends(grid)
    for t3 in grid.transformers3w:
        if t3.in_service:
            lag = {t3.hv_bus: 0.0, t3.mv_bus: t3.shift_mv_degree, t3.lv_bus: t3.shift_lv_degree}
            first, *rest = connected_windings(t3, ends)
            for bus in rest:
                link(first, bus, float(lag[first]) - float(lag[bus]))
    ang = dict(roots)
    stack = list(roots)
    while stack:
        u = stack.pop()
        for v, d in adj.get(u, ()):
            if v not in ang:
                ang[v] = ((ang[u] + d + 180.0) % 360.0) - 180.0
                stack.append(v)
    return ang


def _switched_state(grid: VoltGrid) -> VoltGrid:
    """Copy of ``grid`` with everything that open switches or dead buses disconnect out of service.

    A RAW file has no switches on lines and transformers, only a status per record.
    """
    return switch_off_dead_parts(grid, [b.id for b in grid.buses if b.in_service])


def _three_winding_status(trafo, ends: set[tuple[str, str, str]], off_buses: set[str]) -> int:
    """PSS/E STAT: 1 all windings in, 4/2/3 only winding 1/2/3 out, 0 the whole unit out."""
    if not trafo.in_service:
        return 0
    windings = (trafo.hv_bus, trafo.mv_bus, trafo.lv_bus)
    connected = connected_windings(trafo, ends)
    out = [k for k, b in enumerate(windings) if b not in connected or b in off_buses]
    if not out:
        return 1
    return {0: 4, 1: 2, 2: 3}[out[0]] if len(out) == 1 else 0


def _induction_rx(motor, vn_kv: float) -> float:
    """Locked-rotor R/X ratio for an induction motor (mirrors the pandapower
    bridge default ``_iec_motor_rx``): explicit ``motor.rx`` wins, else the
    IEC 60909 size/voltage defaults."""
    if motor.rx is not None:
        return float(motor.rx)
    if vn_kv <= 1.0:
        return 0.42
    poles = int(motor.poles) if motor.poles else 4
    pole_pairs = max(poles // 2, 1)
    mw_per_pair = float(motor.pn_mech_mw) / pole_pairs
    return 0.10 if mw_per_pair >= 1.0 else 0.15


def _motor_operating_point(motor) -> tuple[float, float, float]:
    """(electrical input MW, input Mvar, rated MVA) for a Motor element."""
    eff = max(float(motor.efficiency_percent) / 100.0, 1e-6)
    cos_phi = min(max(float(motor.cos_phi), 1e-6), 1.0)
    loading = float(motor.loading_percent or 100.0) / 100.0
    p_in = float(motor.pn_mech_mw) * loading / eff
    q_in = p_in * math.tan(math.acos(cos_phi))
    s_rated = float(motor.pn_mech_mw) / eff / cos_phi
    return p_in, q_in, s_rated


def _zero_seq_cc_3w(vector_group: str) -> int:
    """PSS/E three-digit zero-sequence connection code for a 3W transformer.

    One digit per winding (HV, MV, LV), following the per-winding two-winding
    codes against the zero-sequence star point, mirroring pandapower's model
    (and PSS/E's own IEC TR 60909 test-network SEQ): 2 = earthed star
    (ground path at the winding bus), 1 = star with series path to the star
    point only, 4 = delta or otherwise open in zero sequence.
    """
    tokens = re.findall(r"YN|yn|ZN|zn|Y|y|Z|z|D|d", re.sub(r"\d+", "", vector_group or ""))
    digits = []
    for tok in tokens[:3]:
        if tok in ("YN", "yn", "ZN", "zn"):
            digits.append(2)
        elif tok in ("D", "d"):
            digits.append(4)
        else:
            digits.append(1)
    while len(digits) < 3:
        digits.append(4)
    return digits[0] * 100 + digits[1] * 10 + digits[2]


# RAW section chain emitted when the grid has induction motors: PSS/E reads
# INDUCTION MACHINE DATA only in its standard position (after GNE DATA), so
# the intervening sections are terminated empty, as in PSS/E's own files.
_RAW_TAIL_TO_INDUCTION = [
    "@! I,   ISW,    PDES,     PTOL,    'ARNAME'",
    "0 / END OF AREA DATA, BEGIN TWO-TERMINAL DC DATA",
    "@!  'NAME',   MDC,    RDC,     SETVL,    VSCHD,    VCMOD,    RCOMP,   DELTI,METER   DCVMIN,CCCITMX,CCCACC",
    "@! IPR,NBR,  ANMXR,  ANMNR,   RCR,    XCR,   EBASR,  TRR,    TAPR,   TMXR,   TMNR,   STPR,    ICR,NDR,   IFR,   ITR,'IDR', XCAPR",
    "@! IPI,NBI,  ANMXI,  ANMNI,   RCI,    XCI,   EBASI,  TRI,    TAPI,   TMXI,   TMNI,   STPI,    ICI,NDI,   IFI,   ITI,'IDI', XCAPI",
    "0 / END OF TWO-TERMINAL DC DATA, BEGIN VSC DC LINE DATA",
    "@!  'NAME',   MDC,  RDC,   O1,  F1,    O2,  F2,    O3,  F3,    O4,  F4",
    "@!IBUS,TYPE,MODE,  DCSET,  ACSET,  ALOSS,  BLOSS,MINLOSS,  SMAX,   IMAX,   PWF,     MAXQ,   MINQ, VSREG,NREG, RMPCT",
    "0 / END OF VSC DC LINE DATA, BEGIN IMPEDANCE CORRECTION DATA",
    "@!I,  T1,   Re(F1), Im(F1),   T2,   Re(F2), Im(F2),   T3,   Re(F3), Im(F3),   T4,   Re(F4), Im(F4),   T5,   Re(F5), Im(F5),   T6,   Re(F6), Im(F6)",
    "@!    T7,   Re(F7), Im(F7),   T8,   Re(F8), Im(F8),   T9,   Re(F9), Im(F9),   T10, Re(F10),Im(F10),   T11, Re(F11),Im(F11),   T12, Re(F12),Im(F12)",
    "@!      ...",
    "0 / END OF IMPEDANCE CORRECTION DATA, BEGIN MULTI-TERMINAL DC DATA",
    "@!  'NAME',    NCONV,NDCBS,NDCLN,  MDC, VCONV,   VCMOD, VCONVN",
    "@! IB, N,  ANGMX,  ANGMN,   RC,     XC,     EBAS,   TR,    TAP,    TMXR,   TMNR,   TSTP,   SETVL,   DCPF,  MARG,CNVCOD",
    "@!IDC, IB,AREA,ZONE,   'DCNAME',  IDC2, RGRND,OWNER",
    "@!IDC,JDC,'DCCKT',MET,  RDC,      LDC",
    "0 / END OF MULTI-TERMINAL DC DATA, BEGIN MULTI-SECTION LINE DATA",
    "@!   I,     J,'ID',MET,DUM1,  DUM2,  DUM3,  DUM4,  DUM5,  DUM6,  DUM7,  DUM8,  DUM9",
    "0 / END OF MULTI-SECTION LINE DATA, BEGIN ZONE DATA",
    "@! I,   'ZONAME'",
    "0 / END OF ZONE DATA, BEGIN INTER-AREA TRANSFER DATA",
    "@!ARFROM,ARTO,'TRID',PTRAN",
    "0 / END OF INTER-AREA TRANSFER DATA, BEGIN OWNER DATA",
    "@! I,   'OWNAME'",
    "0 / END OF OWNER DATA, BEGIN FACTS DEVICE DATA",
    "@!  'NAME',         I,     J,MODE,PDES,   QDES,  VSET,   SHMX,   TRMX,   VTMN,   VTMX,   VSMX,    IMX,   LINX,   RMPCT,OWNER,  SET1,    SET2,VSREF, FCREG,NREG,   'MNAME'",
    "0 / END OF FACTS DEVICE DATA, BEGIN SWITCHED SHUNT DATA",
    "@!   I,'ID',MODSW,ADJM,ST, VSWHI,  VSWLO, SWREG,NREG, RMPCT,   'RMIDNT',     BINIT,               'N A M E'                  ,S1,N1,    B1, S2,N2,    B2, S3,N3,    B3, S4,N4,    B4, S5,N5,    B5, S6,N6,    B6, S7,N7,    B7, S8,N8,    B8",
    "0 / END OF SWITCHED SHUNT DATA, BEGIN GNE DATA",
    "@!  'NAME',        'MODEL',     NTERM,BUS1...BUSNTERM,NREAL,NINTG,NCHAR",
    "@!ST,OWNER,NMETR",
    "@! REAL1...REAL(MIN(10,NREAL))",
    "@! INTG1...INTG(MIN(10,NINTG))",
    "@! CHAR1...CHAR(MIN(10,NCHAR))",
    "0 / END OF GNE DATA, BEGIN INDUCTION MACHINE DATA",
]
_RAW_TAIL_AFTER_INDUCTION = [
    "0 / END OF INDUCTION MACHINE DATA, BEGIN LOAD TYPE DATA",
    "@! 'NAME', 'DESCRIPTION'",
    "0 / END OF LOAD TYPE DATA, BEGIN INTERFACE DATA",
    "@! '               NAME                  ',   I,TYPE,RATMAX1, RATMAX2, RATMAX3, RATMAX4, RATMAX5, RATMAX6 ,RATMAX7, RATMAX8, RATMAX9, RATMAX10,RATMAX11,RATMAX12,RATMIN1, RATMIN2, RATMIN3, RATMIN4, RATMIN5, RATMIN6 ,RATMIN7, RATMIN8, RATMIN9, RATMIN10,RATMIN11,RATMIN12",
    "0 / END OF INTERFACE DATA, BEGIN INTERFACE ELEMENT DATA",
    "@!                        'NAME'           TYPE,  IBUS,   JBUS,   KBUS, 'DEVNAMEID',DIRECTION, METER, WF",
    "0 / END OF INTERFACE ELEMENT DATA, BEGIN SUBSTATION DATA",
    "0 / END OF SUBSTATION DATA",
]


def _raw_vector_group(trafo, bus_hv_vn: float, bus_lv_vn: float) -> str:
    """The group for VECGRP: high-voltage winding first, blank when it was only assumed.

    A unit whose ``hv_bus`` has the lower voltage is read back the other way round,
    so its windings change places and its clock turns back.
    """
    group = (trafo.vector_group or "").replace("'", "").strip()
    if trafo.tags.get("vector_group_assumed") == trafo.vector_group:
        return ""
    if bus_hv_vn < bus_lv_vn:
        match = re.fullmatch(r"(YN|ZN|Y|Z|D)(yn|zn|y|z|d)(\d*)", group, re.IGNORECASE)
        if match:
            clock = str(-int(match[3]) % 12) if match[3] else ""
            group = f"{match[2].upper()}{match[1].lower()}{clock}"
    return group[:12]


def _raw_vector_group_3w(trafo) -> str:
    """The group for VECGRP: windings from the highest voltage down, blank when it was only assumed."""
    from voltengine.solvers.raw_import import reorder_group_3w

    if trafo.tags.get("vector_group_assumed") == trafo.vector_group:
        return ""
    group = (trafo.vector_group or "").replace("'", "").strip()
    vns = (trafo.vn_hv_kv, trafo.vn_mv_kv, trafo.vn_lv_kv)
    order = sorted(range(3), key=lambda w: -vns[w])
    if order != [0, 1, 2]:
        shifts = (0.0, trafo.shift_mv_degree, trafo.shift_lv_degree)
        group = reorder_group_3w(group, order, shifts) or ""
    return group[:12]


def _assumed_group_note(grid: VoltGrid) -> str | None:
    assumed = [
        t for t in (*grid.transformers, *grid.transformers3w)
        if t.in_service and t.tags.get("vector_group_assumed") == t.vector_group
    ]
    if not assumed:
        return None
    names = ", ".join(t.name or t.id for t in assumed)
    return (
        "The imported file gives no vector group for these transformers, so one that fits "
        "their phase shift was assumed. It is left blank in the RAW file. The sequence file "
        f"uses the assumed one: {names}."
    )


def grid_to_raw_text(grid: VoltGrid) -> tuple[str, list[str]]:
    """Export ``grid`` as PSS(R)E RAW v36 text; returns (text, notes)."""
    notes: list[str] = []
    fusion = fuse_buses(grid)
    if fusion.merged_switch_count or fusion.open_bus_switches:
        note = f"{fusion.merged_switch_count} closed bus switch(es) merged into single buses"
        if fusion.open_bus_switches:
            note += "; open ones left out: " + ", ".join(fusion.open_bus_switches)
        notes.append(note + ".")
    if fusion.collapsed_branch_ids:
        notes.append(
            "Left out because both ends are on one bus: "
            + ", ".join(fusion.collapsed_branch_ids) + "."
        )
    if fusion.tied_transformers3w:
        notes.append(
            "Three-winding transformers with two windings on one bus, written as equivalent "
            "two-winding units: " + ", ".join(fusion.tied_transformers3w) + "."
        )
    grid = _switched_state(fusion.reduced_grid)
    ends = open_ends(grid)
    off_buses = {b.id for b in grid.buses if not b.in_service}
    if off_buses:
        notes.append(
            f"Out of service with everything on them ({len(off_buses)}): {name_some(grid, off_buses)}."
        )
    switched_out = {sw.element for sw in grid.switches if sw.element_type != "bus" and not sw.closed}
    if switched_out:
        notes.append(
            "Written as disconnected because a switch is open: " + ", ".join(sorted(switched_out)) + "."
        )
    supplies = supply_buses(grid)
    unsupplied = {b.id for b in grid.buses if b.in_service} - reachable_buses(grid, supplies)
    if supplies and unsupplied:
        notes.append(
            f"No supply reaches these buses ({len(unsupplied)}): {name_some(grid, unsupplied)}. "
            "PSS/E may ask to disconnect them before it solves."
        )
    sbase = float(grid.sn_mva or 100.0)
    freq = float(grid.frequency_hz or _FREQUENCY_HZ)
    numbers = _bus_numbers(grid)
    solved = _solved_voltages(grid)
    bus_by_id = {b.id: b for b in grid.buses}

    ext_by_bus = {e.bus: e for e in grid.external_grids if e.in_service}
    gens_by_bus: dict[str, list] = {}
    for gen in grid.generators:
        gens_by_bus.setdefault(gen.bus, []).append(gen)
    slack_buses = set(ext_by_bus)
    for gen in grid.generators:
        if gen.slack and gen.in_service:
            slack_buses.add(gen.bus)
    if len(slack_buses) > 1:
        notes.append(
            f"{len(slack_buses)} slack buses exported as IDE=3; "
            "PSS/E allows one swing bus per area -- check areas"
        )

    start_angles = _shift_start_angles(
        grid,
        {b: (float(ext_by_bus[b].va_degree) if b in ext_by_bus else 0.0) for b in sorted(slack_buses)},
    )

    def bus_vm_va(bus_id: str) -> tuple[float, float]:
        if bus_id in solved:
            return solved[bus_id]
        ext = ext_by_bus.get(bus_id)
        if ext is not None:
            return float(ext.vm_pu), float(ext.va_degree)
        va0 = start_angles.get(bus_id, 0.0)
        for gen in gens_by_bus.get(bus_id, []):
            if gen.in_service:
                return float(gen.vm_pu), va0
        return 1.0, va0

    def zone_of(bus) -> int:
        try:
            return int(str(bus.zone))
        except (TypeError, ValueError):
            return 1

    lines: list[str] = []
    lines.append("@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ")
    lines.append(f"0,  {sbase:.2f}, 36,     0,     1, {freq:.2f}     / VoltEngine RAW export, PT = MW limit")
    lines.append((_qname(grid.name or grid.id, 120)[1:-1].strip() or "VoltEngine grid"))
    lines.append("Exported from VoltEngine (VoltGrid) - PSS(R)E RAW v36 format")

    # ---- buses -------------------------------------------------------------
    lines.append("0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA")
    for bus in grid.buses:
        number = numbers[bus.id]
        if bus.id in off_buses:
            ide = 4
        elif bus.id in slack_buses:
            ide = 3
        elif any(g.in_service for g in gens_by_bus.get(bus.id, [])) or any(
            m.in_service for m in grid.motors if m.bus == bus.id and m.kind == "synchronous"
        ):
            ide = 2
        else:
            ide = 1
        vm, va = bus_vm_va(bus.id)
        lines.append(
            f"{number:>6},'{_qname(bus.name or bus.id, 12)[1:-1]:<12}',"
            f"{bus.vn_kv:9.4f},{ide},   1,{zone_of(bus):>3},  1,"
            f"{vm:9.5f},{va:9.4f},1.10000,0.90000,1.10000,0.90000"
        )

    # ---- loads (incl. static gens / storages as signed injections) ---------
    lines.append("0 / END OF BUS DATA, BEGIN LOAD DATA")
    load_counters: dict[str, int] = {}

    def emit_load(bus_id: str, p_mw: float, q_mvar: float, stat: int, scale: float, name: str) -> None:
        load_counters[bus_id] = load_counters.get(bus_id, 0) + 1
        ident = _ckt(load_counters[bus_id])
        lines.append(
            f"{numbers[bus_id]:>6},{ident},{stat},   1,  1,"
            f"{p_mw:10.3f},{q_mvar:10.3f},     0.000,     0.000,     0.000,     0.000,"
            f"   1,{scale:g},  0,     0.000,     0.000,    0,'            ',{_qname(name)}"
        )

    for load in grid.loads:
        # SCALE in the record is a yes/no flag, so the scaling factor goes into the power.
        scale = float(load.scaling)
        emit_load(load.bus, load.p_mw * scale, load.q_mvar * scale,
                  1 if load.in_service else 0, 1.0, load.name)
    n_sg = 0
    for sg in grid.static_generators:
        n_sg += 1
        scale = float(sg.scaling)
        emit_load(sg.bus, -sg.p_mw * scale, -sg.q_mvar * scale,
                  1 if sg.in_service else 0, 1.0, sg.name)
    n_st = 0
    for st in grid.storages:
        n_st += 1
        emit_load(st.bus, st.p_mw, 0.0, 1 if st.in_service else 0, 1.0, st.name)
    if n_sg or n_st:
        notes.append(
            f"{n_sg} static generator(s) and {n_st} storage(s) exported as "
            "signed load injections (device semantics not preserved)"
        )

    # ---- fixed shunts ------------------------------------------------------
    lines.append("0 / END OF LOAD DATA, BEGIN FIXED SHUNT DATA")
    shunt_counters: dict[str, int] = {}
    for shunt in grid.shunts:
        if shunt.p_mw == 0.0 and shunt.q_mvar == 0.0:
            notes.append(f"shunt {shunt.id}: GL=BL=0 skipped")
            continue
        shunt_counters[shunt.bus] = shunt_counters.get(shunt.bus, 0) + 1
        ident = _ckt(shunt_counters[shunt.bus])
        lines.append(
            f"{numbers[shunt.bus]:>6},{ident},{1 if shunt.in_service else 0},"
            f"{shunt.p_mw:10.3f},{-shunt.q_mvar:10.3f},{_qname(shunt.name)}"
        )

    # ---- voltage droop control + generators ---------------------------------
    lines.append("0 / END OF FIXED SHUNT DATA, BEGIN VOLTAGE DROOP CONTROL DATA")
    lines.append("0 / END OF VOLTAGE DROOP CONTROL DATA, BEGIN GENERATOR DATA")
    gen_counters: dict[str, int] = {}
    for gen in grid.generators:
        if gen.bus in slack_buses and gen.bus in ext_by_bus:
            notes.append(
                f"generator {gen.id} at slack bus with external grid: "
                "exported anyway (importer folds it into the external grid)"
            )
        gen_counters[gen.bus] = gen_counters.get(gen.bus, 0) + 1
        ident = _ckt(gen_counters[gen.bus])
        qt = float(gen.max_q_mvar) if gen.max_q_mvar is not None else 0.0
        qb = float(gen.min_q_mvar) if gen.min_q_mvar is not None else 0.0
        vn_kv = float(gen.vn_kv) if gen.vn_kv is not None else float(bus_by_id[gen.bus].vn_kv)
        sn_mva = float(gen.sn_mva)
        if gen.xdss_pu is not None:
            zx = float(gen.xdss_pu)
            zr = (
                float(gen.rdss_ohm) * sn_mva / (vn_kv * vn_kv)
                if gen.rdss_ohm is not None
                else 0.0
            )
        else:
            zx = 0.0
            zr = 0.0
        lines.append(
            f"{numbers[gen.bus]:>6},{ident},{gen.p_mw:10.3f},     0.000,"
            f"{qt:10.3f},{qb:10.3f},{gen.vm_pu:9.5f},{numbers[gen.bus]:>6},   0,"
            f"{sn_mva:10.3f},{zr:11.5E},{zx:11.5E},0.00000E+0,0.00000E+0,1.00000,"
            f"{1 if gen.in_service else 0},  100.0,{gen.mw_limit():10.3f},     0.000,0,"
            f" 11,0.6667,   1,0.3333"
        )
    for ext in grid.external_grids:
        if not ext.in_service:
            continue
        s_sc = ext.s_sc_max_mva if ext.s_sc_max_mva is not None else ext.s_sc_min_mva
        rx = ext.rx_max if ext.rx_max is not None else ext.rx_min
        if s_sc is not None and s_sc > 0:
            if rx is None:
                rx = 0.1
                notes.append(
                    f"external grid {ext.id}: rx_max missing; exported equivalent machine with rx=0.1"
                )
            mbase = float(s_sc)
            zx = 1.0 / math.sqrt(1.0 + float(rx) * float(rx))
            zr = float(rx) * zx
        else:
            mbase = 1000.0
            zr = 0.0
            zx = 0.0
            notes.append(
                f"external grid {ext.id}: s_sc_max_mva missing; "
                "exported equivalent machine with MBASE=1000 MVA, ZR=ZX=0"
            )
        gen_counters[ext.bus] = gen_counters.get(ext.bus, 0) + 1
        ident = _ckt(gen_counters[ext.bus])
        pt = max(mbase * 0.9, 9999.0)
        lines.append(
            f"{numbers[ext.bus]:>6},{ident},     0.000,     0.000,"
            f"  9999.000, -9999.000,{ext.vm_pu:9.5f},{numbers[ext.bus]:>6},   0,"
            f"{mbase:10.3f},{zr:11.5E},{zx:11.5E},0.00000E+0,0.00000E+0,1.00000,"
            f"1,  100.0,{pt:10.3f},     0.000,0,"
            f" 11,0.6667,   1,0.3333"
        )
    for motor in grid.motors:
        if motor.kind != "synchronous":
            continue
        p_in, q_in, s_rated = _motor_operating_point(motor)
        if motor.xdss_pu is not None:
            zx = float(motor.xdss_pu)
            if motor.rx is not None:
                rx_ratio = float(motor.rx)
            else:
                vn_m = float(motor.vn_kv) if motor.vn_kv is not None else bus_by_id[motor.bus].vn_kv
                rx_ratio = 0.15 if vn_m <= 1.0 else (0.05 if s_rated >= 100.0 else 0.07)
            zr = rx_ratio * zx
        else:
            zx = 0.0
            zr = 0.0
            notes.append(
                f"synchronous motor {motor.id}: xdss_pu missing; "
                "exported generator record with ZR=ZX=0"
            )
        gen_counters[motor.bus] = gen_counters.get(motor.bus, 0) + 1
        ident = _ckt(gen_counters[motor.bus])
        lines.append(
            f"{numbers[motor.bus]:>6},{ident},{-p_in:10.3f},{-q_in:10.3f},"
            f"{-q_in:10.3f},{-q_in:10.3f},1.00000,{numbers[motor.bus]:>6},   0,"
            f"{s_rated:10.3f},{zr:11.5E},{zx:11.5E},0.00000E+00,0.00000E+00,1.00000,"
            f"{1 if motor.in_service else 0},  100.0,  9999.000, -9999.000,0,"
            f" 11,0.6667,   1,0.3333"
        )

    sync = [m.id for m in grid.motors if m.kind == "synchronous"]
    if sync:
        notes.append(
            "Synchronous motors written as machines with negative output and fixed reactive power: "
            f"{name_some(grid, sync)}."
        )

    # ---- switching device ratings + branches -------------------------------
    lines.append("0 / END OF GENERATOR DATA, BEGIN SWITCHING DEVICE RATING SET DATA")
    lines.append("0 / END OF SWITCHING DEVICE RATING SET DATA, BEGIN BRANCH DATA")
    # One circuit id per pair of buses, whichever way round a line or transformer is drawn.
    circuits: dict[tuple[int, int], int] = {}
    for line in grid.lines:
        i, j = numbers[line.from_bus], numbers[line.to_bus]
        key = (min(i, j), max(i, j))
        circuits[key] = circuits.get(key, 0) + 1
        par = max(int(line.parallel or 1), 1)
        vn_from = bus_by_id[line.from_bus].vn_kv
        zbase = vn_from * vn_from / sbase
        r_pu = line.r_ohm_per_km * line.length_km / zbase / par
        x_pu = line.x_ohm_per_km * line.length_km / zbase / par
        b_pu = 2.0 * math.pi * freq * line.c_nf_per_km * 1e-9 * line.length_km * zbase * par
        rate1 = math.sqrt(3.0) * vn_from * line.max_i_ka * par
        lines.append(
            f"{i:>6},{j:>6},{_ckt(circuits[key])},"
            f"{r_pu:12.5E},{x_pu:12.5E},{b_pu:12.5E},{_qname(line.name)},"
            f"{rate1:9.2f},   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,"
            f" 0.00000, 0.00000, 0.00000, 0.00000,{1 if line.in_service else 0}, 0,   1,{line.length_km:g},"
            f"   1,1.0000"
        )
        if par > 1:
            notes.append(f"line {line.id}: parallel={par} collapsed into one branch")

    # ---- system switching devices + transformers ---------------------------
    lines.append("0 / END OF BRANCH DATA, BEGIN SYSTEM SWITCHING DEVICE DATA")
    lines.append("0 / END OF SYSTEM SWITCHING DEVICE DATA, BEGIN TRANSFORMER DATA")
    for trafo in grid.transformers:
        i, j = numbers[trafo.hv_bus], numbers[trafo.lv_bus]
        key = (min(i, j), max(i, j))
        circuits[key] = circuits.get(key, 0) + 1
        par = max(int(trafo.parallel or 1), 1)
        sn = float(trafo.sn_mva) * par
        r_pu = float(trafo.vkr_percent) / 100.0
        x_pu = math.sqrt(max(float(trafo.vk_percent) ** 2 - float(trafo.vkr_percent) ** 2, 0.0)) / 100.0
        bus_hv_vn = bus_by_id[trafo.hv_bus].vn_kv
        bus_lv_vn = bus_by_id[trafo.lv_bus].vn_kv
        vn_hv = float(trafo.vn_hv_kv)
        vn_lv = float(trafo.vn_lv_kv)
        tap_pos = int(trafo.tap_pos or 0) - int(trafo.tap_neutral or 0)
        tap_step = float(trafo.tap_step_percent or 0.0) / 100.0
        tap_mult = 1.0 + tap_pos * tap_step
        if (trafo.tap_side or "hv") == "lv":
            windv1 = vn_hv
            windv2 = vn_lv * tap_mult
        else:
            windv1 = vn_hv * tap_mult
            windv2 = vn_lv
        mismatch = (vn_lv / bus_lv_vn) / (vn_hv / bus_hv_vn)
        if abs(mismatch - 1.0) > 1e-12 or tap_pos != 0:
            notes.append(
                f"transformer {trafo.id}: CW=2 rated nominals {vn_hv:g}/{vn_lv:g} kV "
                f"(bus bases {bus_hv_vn:g}/{bus_lv_vn:g} kV), tap_mult={tap_mult:.5f}"
            )
        shift = float(trafo.shift_degree)
        ang1 = ((shift + 180.0) % 360.0) - 180.0
        vecgrp = _raw_vector_group(trafo, bus_hv_vn, bus_lv_vn)
        lines.append(
            f"{i:>6},{j:>6},     0,{_ckt(circuits[key])}, 2, 2, 1,"
            f" 0.00000E+00, 0.00000E+00,2,{_qname(trafo.name)},"
            f"{1 if trafo.in_service else 0},   1,1.0000,   0,1.0000,   0,1.0000,   0,1.0000,'{vecgrp:<12}'"
        )
        lines.append(f"{r_pu:12.5E},{x_pu:12.5E},{sn:9.2f},0,0,0,0,0,0,0,0")
        lines.append(
            f"{windv1:10.5f},{vn_hv:9.5f},{ang1:9.3f},{sn:9.2f},   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,"
            f" 0,      0,   0,1.10000,0.90000,1.10000,0.90000,   5,  0,0.00000,0.00000, 0.000"
        )
        lines.append(f"{windv2:10.5f},{vn_lv:9.5f},  0.000")
        if par > 1:
            notes.append(f"transformer {trafo.id}: parallel={par} collapsed into one record")

    trafo3w_counts: dict[tuple[int, int, int], int] = {}
    for trafo in grid.transformers3w:
        # PSS/E v36 three-winding record, five lines: I,J,K header (CW=2: winding
        # voltages in kV; CZ=2: R/X in pu on each pair's SBASE), then R/X/SBASE for
        # pairs 1-2, 2-3, 3-1, then one line per winding. VoltGrid pair vk/vkr are
        # already on min(Sn_a, Sn_b), which is written as that pair's SBASE.
        # Winding angles are relative to the star point: ANG1 = 0, ANG2 = -shift_mv,
        # ANG3 = -shift_lv (MV/LV lag HV by their shift, as for two windings).
        i, j, k = (numbers[trafo.hv_bus], numbers[trafo.mv_bus], numbers[trafo.lv_bus])
        sns = (float(trafo.sn_hv_mva), float(trafo.sn_mv_mva), float(trafo.sn_lv_mva))

        def _pair_pu(r_pct: float, z_pct: float, base: float) -> tuple[float, float, float]:
            r = float(r_pct) / 100.0
            x = math.sqrt(max(float(z_pct) ** 2 - float(r_pct) ** 2, 0.0)) / 100.0
            return r, x, base

        hm = _pair_pu(trafo.vkr_hv_percent, trafo.vk_hv_percent, min(sns[0], sns[1]))
        ml = _pair_pu(trafo.vkr_mv_percent, trafo.vk_mv_percent, min(sns[1], sns[2]))
        lh = _pair_pu(trafo.vkr_lv_percent, trafo.vk_lv_percent, min(sns[0], sns[2]))
        stat = _three_winding_status(trafo, ends, off_buses)
        key3 = tuple(sorted((i, j, k)))
        trafo3w_counts[key3] = trafo3w_counts.get(key3, 0) + 1
        vecgrp3 = _raw_vector_group_3w(trafo)
        lines.append(
            f"{i:>6},{j:>6},{k:>6},{_ckt(trafo3w_counts[key3])}, 2, 2, 1, 0.00000E+00, 0.00000E+00,2,{_qname(trafo.name)},"
            f"{stat},   1,1.0000,   0,1.0000,   0,1.0000,   0,1.0000,'{vecgrp3:<12}'"
        )
        lines.append(
            f"{hm[0]:12.5E},{hm[1]:12.5E},{hm[2]:9.2f},{ml[0]:12.5E},{ml[1]:12.5E},{ml[2]:9.2f},"
            f"{lh[0]:12.5E},{lh[1]:12.5E},{lh[2]:9.2f},1.00000,   0.000"
        )

        def _wrap(deg: float) -> float:
            return ((deg + 180.0) % 360.0) - 180.0

        tap_pos = int(trafo.tap_pos or 0) - int(trafo.tap_neutral or 0)
        if tap_pos != 0:
            notes.append(f"transformer3w {trafo.id}: tap position not exported (nominal ratio written)")
        winding_data = (
            (trafo.vn_hv_kv, sns[0], 0.0),
            (trafo.vn_mv_kv, sns[1], _wrap(-float(trafo.shift_mv_degree))),
            (trafo.vn_lv_kv, sns[2], _wrap(-float(trafo.shift_lv_degree))),
        )
        for vn, sn, angle in winding_data:
            lines.append(
                f"{float(vn):10.5f},{float(vn):9.5f},{angle:9.3f},{sn:9.2f},"
                "   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,   0.00,"
                " 0,      0,   0,1.10000,0.90000,1.10000,0.90000,   5,  0,0.00000,0.00000, 0.000"
            )
        if any(value is not None for value in (trafo.vk0_hv_percent, trafo.vk0_mv_percent, trafo.vk0_lv_percent)):
            notes.append(f"transformer3w {trafo.id}: zero-sequence values are not represented in RAW transformer record")

    lines.append("0 / END OF TRANSFORMER DATA, BEGIN AREA DATA")
    ind_motors = [m for m in grid.motors if m.kind == "induction" and m.in_service]
    if ind_motors:
        lines.extend(_RAW_TAIL_TO_INDUCTION)
        ind_counters: dict[str, int] = {}
        for motor in ind_motors:
            p_in, _q_in, s_rated = _motor_operating_point(motor)
            vn_m = float(motor.vn_kv) if motor.vn_kv is not None else float(bus_by_id[motor.bus].vn_kv)
            rx_ratio = _induction_rx(motor, vn_m)
            x_lr = 1.0 / float(motor.lrc_pu)
            r_half = rx_ratio * x_lr / 2.0
            x_half = x_lr / 2.0
            ind_counters[motor.bus] = ind_counters.get(motor.bus, 0) + 1
            ident = _ckt(ind_counters[motor.bus])
            lines.append(
                f"{numbers[motor.bus]:>6},\"{ident.strip(chr(39)).strip()}\", 1, 1, 2,   1,   1,   1, '                                        ', 1, 1,"
                f"{s_rated:8.3f},{vn_m:9.3f},1,{p_in:8.4f},  1.000,  1.000,  1.000,  1.000,  1.000,"
                f"{r_half:.5E},{x_half:.5E},3.00000,{r_half:.5E},{x_half:.5E},{r_half:.5E},{x_half:.5E},0.00000,"
                f"1.000,0.000,1.200,0.000,0.000,0.000,1.000"
            )
        lines.extend(_RAW_TAIL_AFTER_INDUCTION)
    assumed_note = _assumed_group_note(grid)
    if assumed_note:
        notes.append(assumed_note)
    lines.append("Q")
    return "\n".join(lines) + "\n", notes


def write_raw_file(grid: VoltGrid, path: str | Path) -> list[str]:
    """Write ``grid`` to ``path`` as PSS(R)E RAW; returns exporter notes."""
    text, notes = grid_to_raw_text(grid)
    Path(path).write_text(text, encoding="utf-8")
    return notes


def _zero_seq_cc(vector_group: str) -> int:
    """PSS/E two-winding zero-sequence connection code (CC) for an IEC group.

    Winding 1 is the RAW I bus (HV), winding 2 the J bus (LV), as written by
    :func:`grid_to_raw_text`. Mirrors pandapower's IEC 60909 zero-sequence
    transformer model: only an earthed star (``YN``/``yn``) opposite a delta,
    or two earthed stars, carries zero-sequence current.

    - ``YNyn``: CC=1, series path between the buses.
    - ``YNd``: CC=2, path to ground at the HV (I) bus, LV side open.
    - ``Dyn``: CC=3, path to ground at the LV (J) bus, HV side open.
    - anything else (``Yyn``, ``YNy``, ``Yd``, ``Dy``, ``Dd``): CC=4, no path.
    """
    m = re.match(r"^\s*(YN|Y|D|Z|ZN)(yn|y|d|z|zn)", vector_group or "", re.IGNORECASE)
    if not m:
        return 4
    hv, lv = m.group(1), m.group(2)
    hv_grounded = hv.upper() in ("YN", "ZN")
    lv_grounded = lv.lower() in ("yn", "zn")
    hv_delta = hv.upper() == "D"
    lv_delta = lv.lower() == "d"
    if hv_grounded and lv_grounded:
        return 1
    if hv_grounded and lv_delta:
        return 2
    if hv_delta and lv_grounded:
        return 3
    return 4


def grid_to_seq_text(grid: VoltGrid, *, transient_machine_reactance: bool = False) -> str:
    """Export PSS/E v36 sequence data (.seq) paired with :func:`write_raw_file`.

    Bus numbers, machine ids and circuit ids follow the RAW writer exactly.
    Each element mirrors what pandapower 3.5.6's IEC 60909 calculation
    assumes, so a PSS/E comparison measures the solver rather than data:

    | VoltGrid element | pandapower assumption | SEQ record |
    |---|---|---|
    | Generator (xdss_pu, rdss_ohm, xdp_pu) | Z2 = Z1 = R''+jX''; zero sequence 1000+j1000 pu shunt (isolated) | machine: ZPOS = ZNEG = R''+jX'' on MBASE, ZXPDV = xdp_pu when set; ZX0 = X'', earthed through ZRG + jZXG = 9999 + j9999 pu (isolated in the R-only and X-only networks too, which ANSI reduces separately) |
    | External grid (S''k, rx, x0x, r0x0) | X0 = x0x*X1, R0 = r0x0*X0, Z2 = Z1 | equivalent swing machine on MBASE = S''k, solidly earthed |
    | Line (r0/x0/c0, fallback r/x/c) | as given | zero-seq non-transformer branch, system pu |
    | Transformer2W (vk0, vkr0, vector_group) | earthed star vs delta per group | zero-seq transformer, CZ0 = 1 (system pu), CC from :func:`_zero_seq_cc` |
    | Transformer3W (vk0 pairs else vk pairs, vector_group) | star-equivalent zero sequence | zero-seq 3W transformer, CZ0 = CZG = 1 (system pu), three-digit CC from :func:`_zero_seq_cc_3w`; required for PSS/E to build its zero-seq network at all |
    | Motor induction (lrc_pu, rx) | locked-rotor source | induction machine: ILR2IR = lrc_pu, RTOX = rx (R/X) |
    | Motor synchronous (xdss_pu, xdp_pu, rx) | generator-like source | machine record as Generator (negative output in RAW) |
    | Loads, static generators, storage | not in IEC 60909 sequence networks | none (run IECS with loadop=2) |

    With ``transient_machine_reactance`` the generator/synchronous-motor
    ZXPPDV field carries X′d (``xdp_pu``) instead of X″d: PSS/E ``ansi_3``
    builds its symmetrical-current network from ZXPPDV regardless of
    ``OPTIONS(1)``, so this is the SEQ equivalent of VoltEngine's ANSI
    delayed (30-cycle) network. Used only to build delayed-network
    PSS/E reference data.
    """
    grid = _switched_state(fuse_buses(grid).reduced_grid)
    sbase = float(grid.sn_mva or 100.0)
    freq = float(grid.frequency_hz or _FREQUENCY_HZ)
    numbers = _bus_numbers(grid)
    bus_vn = {b.id: float(b.vn_kv) for b in grid.buses}
    ext_by_bus = {e.bus for e in grid.external_grids if e.in_service}
    out = [
        "@!IC, REV",
        "0,     36           / VoltEngine sequence export",
        "0 / END OF SYSTEM-WIDE DATA, BEGIN GENERATOR DATA",
    ]

    # ---- machines (same order and ids as the RAW generator block) --------
    gen_counters: dict[str, int] = {}
    for gen in grid.generators:
        gen_counters[gen.bus] = gen_counters.get(gen.bus, 0) + 1
        ident = _ckt(gen_counters[gen.bus])
        if gen.xdss_pu is None:
            continue
        sn = float(gen.sn_mva)
        vn = float(gen.vn_kv) if gen.vn_kv is not None else bus_vn[gen.bus]
        zx = float(gen.xdss_pu)
        zxdp = float(gen.xdp_pu) if gen.xdp_pu is not None else zx
        zxppdv = zxdp if transient_machine_reactance else zx
        zr = float(gen.rdss_ohm) * sn / (vn * vn) if gen.rdss_ohm is not None else 0.0
        out.append(
            f"{numbers[gen.bus]:>6},{ident},{zr:.8g},{zxppdv:.8g},{zxdp:.8g},{zx:.8g},"
            f"{zr:.8g},{zx:.8g},0,{zx:.8g},1,9999,9999,0"
        )
    for ext in grid.external_grids:
        if not ext.in_service:
            continue
        gen_counters[ext.bus] = gen_counters.get(ext.bus, 0) + 1
        ident = _ckt(gen_counters[ext.bus])
        s_sc = ext.s_sc_max_mva if ext.s_sc_max_mva is not None else ext.s_sc_min_mva
        if not s_sc or s_sc <= 0:
            continue
        rx = float(ext.rx_max if ext.rx_max is not None else (ext.rx_min if ext.rx_min is not None else 0.1))
        x1 = 1.0 / math.sqrt(1.0 + rx * rx)  # on MBASE = S''k (matches RAW ZSORCE)
        r1 = rx * x1
        x0 = x1 * float(ext.x0x_max if ext.x0x_max is not None else 1.0)
        r0 = x0 * float(ext.r0x0_max if ext.r0x0_max is not None else rx)
        out.append(
            f"{numbers[ext.bus]:>6},{ident},{r1:.8g},{x1:.8g},{x1:.8g},{x1:.8g},"
            f"{r1:.8g},{x1:.8g},{r0:.8g},{x0:.8g},1,0,0,0"
        )
    for motor in grid.motors:
        if motor.kind != "synchronous":
            continue
        gen_counters[motor.bus] = gen_counters.get(motor.bus, 0) + 1
        ident = _ckt(gen_counters[motor.bus])
        if motor.xdss_pu is None:
            continue
        _p_in, _q_in, s_rated = _motor_operating_point(motor)
        zx = float(motor.xdss_pu)
        zxdp = float(motor.xdp_pu) if motor.xdp_pu is not None else zx
        zxppdv = zxdp if transient_machine_reactance else zx
        if motor.rx is not None:
            rx_ratio = float(motor.rx)
        else:
            vn_m = float(motor.vn_kv) if motor.vn_kv is not None else bus_vn[motor.bus]
            rx_ratio = 0.15 if vn_m <= 1.0 else (0.05 if s_rated >= 100.0 else 0.07)
        zr = rx_ratio * zx
        out.append(
            f"{numbers[motor.bus]:>6},{ident},{zr:.8g},{zxppdv:.8g},{zxdp:.8g},{zx:.8g},"
            f"{zr:.8g},{zx:.8g},0,{zx:.8g},1,9999,9999,0"
        )
    out.append("0 / END OF GENERATOR DATA, BEGIN LOAD DATA")
    out.append("0 / END OF LOAD DATA, BEGIN ZERO SEQ. NON-TRANSFORMER BRANCH DATA")

    # ---- lines: same circuit ids as the RAW branch block -----------------
    circuits: dict[tuple[int, int], int] = {}
    for line in grid.lines:
        i, j = numbers[line.from_bus], numbers[line.to_bus]
        key = (min(i, j), max(i, j))
        circuits[key] = circuits.get(key, 0) + 1
        par = max(int(line.parallel or 1), 1)
        zbase = bus_vn[line.from_bus] ** 2 / sbase
        r0 = float(line.r0_ohm_per_km if line.r0_ohm_per_km is not None else line.r_ohm_per_km)
        x0 = float(line.x0_ohm_per_km if line.x0_ohm_per_km is not None else line.x_ohm_per_km)
        c0 = float(line.c0_nf_per_km if line.c0_nf_per_km is not None else line.c_nf_per_km)
        b0 = 2.0 * math.pi * freq * c0 * 1e-9 * line.length_km * zbase * par
        out.append(
            f"{i:>6},{j:>6},{_ckt(circuits[key])},"
            f"{r0 * line.length_km / zbase / par:.8g},{x0 * line.length_km / zbase / par:.8g},{b0:.8g},"
            "0,0,0,0,0,0"
        )
    out.append("0 / END OF ZERO SEQ. NON-TRANSFORMER BRANCH DATA, BEGIN ZERO SEQ. MUTUAL DATA")
    out.append("0 / END OF ZERO SEQ. MUTUAL DATA, BEGIN ZERO SEQ. TRANSFORMER DATA")

    # ---- transformers: system-base zero-sequence impedance ----------------
    for trafo in grid.transformers:
        i, j = numbers[trafo.hv_bus], numbers[trafo.lv_bus]
        key = (min(i, j), max(i, j))
        circuits[key] = circuits.get(key, 0) + 1
        par = max(int(trafo.parallel or 1), 1)
        vk0 = float(trafo.vk0_percent if trafo.vk0_percent is not None else trafo.vk_percent)
        vkr0 = float(trafo.vkr0_percent if trafo.vkr0_percent is not None else trafo.vkr_percent)
        scale = sbase / float(trafo.sn_mva) / par  # own-base pu -> system pu, parallel units
        r0 = vkr0 / 100.0 * scale
        x0 = math.sqrt(max(vk0 * vk0 - vkr0 * vkr0, 0.0)) / 100.0 * scale
        cc = _zero_seq_cc(trafo.vector_group or "Dyn11")
        out.append(
            f"{i:>6},{j:>6},     0,{_ckt(circuits[key])},1,1,{cc},"
            f"0,0,{r0:.8g},{x0:.8g},0,0,0,0,0,0"
        )

    # ---- three-winding transformers: star-equivalent zero sequence --------
    # PSS/E builds an (empty) zero-sequence network even for 3ph ANSI work
    # and fails outright ("Maximum size = 0") when no record exists at all;
    # the star branches below also carry the SLG model. Pair impedances use
    # the zero-sequence pairs when all are present, else positive-sequence.
    trafo3w_counts: dict[tuple[int, int, int], int] = {}
    for trafo in grid.transformers3w:
        i, j, k = numbers[trafo.hv_bus], numbers[trafo.mv_bus], numbers[trafo.lv_bus]
        key = tuple(sorted((i, j, k)))
        trafo3w_counts[key] = trafo3w_counts.get(key, 0) + 1
        sns = (float(trafo.sn_hv_mva), float(trafo.sn_mv_mva), float(trafo.sn_lv_mva))

        def _pair_sys(z_pct: float, r_pct: float, base_a: float, base_b: float) -> complex:
            scale = sbase / min(base_a, base_b)
            return complex(
                float(r_pct) / 100.0 * scale,
                math.sqrt(max(float(z_pct) ** 2 - float(r_pct) ** 2, 0.0)) / 100.0 * scale,
            )

        use0 = all(
            v is not None
            for v in (trafo.vk0_hv_percent, trafo.vk0_mv_percent, trafo.vk0_lv_percent,
                      trafo.vkr0_hv_percent, trafo.vkr0_mv_percent, trafo.vkr0_lv_percent)
        )
        if use0:
            z12 = _pair_sys(trafo.vk0_hv_percent, trafo.vkr0_hv_percent, sns[0], sns[1])
            z23 = _pair_sys(trafo.vk0_mv_percent, trafo.vkr0_mv_percent, sns[1], sns[2])
            z31 = _pair_sys(trafo.vk0_lv_percent, trafo.vkr0_lv_percent, sns[0], sns[2])
        else:
            z12 = _pair_sys(trafo.vk_hv_percent, trafo.vkr_hv_percent, sns[0], sns[1])
            z23 = _pair_sys(trafo.vk_mv_percent, trafo.vkr_mv_percent, sns[1], sns[2])
            z31 = _pair_sys(trafo.vk_lv_percent, trafo.vkr_lv_percent, sns[0], sns[2])
        z1 = (z12 + z31 - z23) / 2.0
        z2 = (z12 + z23 - z31) / 2.0
        z3 = (z23 + z31 - z12) / 2.0
        cc = _zero_seq_cc_3w(trafo.vector_group or "YNyn0d5")
        out.append(
            f"{i:>6},{j:>6},{k:>6},'{_ckt(trafo3w_counts[key])}',1,1,{cc},"
            f"0,0,{z1.real:.8g},{z1.imag:.8g},0,0,{z2.real:.8g},{z2.imag:.8g},"
            f"0,0,{z3.real:.8g},{z3.imag:.8g},0,0"
        )
    out.append("0 / END OF ZERO SEQ. TRANSFORMER DATA, BEGIN ZERO SEQ. SWITCHED SHUNT DATA")
    out.append("0 / END OF ZERO SEQ. SWITCHED SHUNT DATA, BEGIN ZERO SEQ. FIXED SHUNT DATA")
    out.append("0 / END OF ZERO SEQ. FIXED SHUNT DATA, BEGIN INDUCTION MACHINE DATA")
    ind_counters: dict[str, int] = {}
    for motor in grid.motors:
        if motor.kind != "induction" or not motor.in_service:
            continue
        vn_m = float(motor.vn_kv) if motor.vn_kv is not None else bus_vn[motor.bus]
        ind_counters[motor.bus] = ind_counters.get(motor.bus, 0) + 1
        ident = _ckt(ind_counters[motor.bus])
        out.append(
            f"{numbers[motor.bus]:>6},{ident},1,0,{float(motor.lrc_pu):.6g},"
            f"{_induction_rx(motor, vn_m):.6g},0,0,0,0,0,0,0,0,0,0"
        )
    out.append("0 / END OF INDUCTION MACHINE DATA, BEGIN NON-CONVENTIONAL SOURCE TABLE DATA")
    out.append("0 / END OF NON-CONVENTIONAL SOURCE TABLE DATA, BEGIN NON-CONVENTIONAL SOURCE MACHINE DATA")
    out.append("0 / END OF NON-CONVENTIONAL SOURCE MACHINE DATA")
    out.append("Q")
    return "\n".join(out) + "\n"


def write_seq_file(grid: VoltGrid, path: str | Path, *, transient_machine_reactance: bool = False) -> list[str]:
    """Write paired PSS/E v36 sequence data to ``path``; returns exporter notes."""
    Path(path).write_text(
        grid_to_seq_text(grid, transient_machine_reactance=transient_machine_reactance),
        encoding="utf-8",
    )
    note = _assumed_group_note(_switched_state(fuse_buses(grid).reduced_grid))
    return [note] if note else []


__all__ = ["grid_to_raw_text", "write_raw_file", "grid_to_seq_text", "write_seq_file"]
