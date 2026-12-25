"""IEEE 1584-2002 incident-energy estimates at buses.

This module implements the **IEEE 1584-2002** empirical closed-form model.
The **IEEE 1584-2018** model is implemented separately in ``arc_flash_2018.py``
and selected with ``edition: "2018"`` on ``POST /checks/arc-flash``.

The 2002 edition has been superseded. Its results are a screening estimate for
comparison and must not be used to choose PPE or for compliance work.

Valid model range: 0.208 to 15 kV, bolted fault current 0.7 to 106 kA,
electrode gap 13 to 153 mm (the range table says 152 mm, the table of typical
gaps 153 mm, so 153 mm is accepted). Above 15 kV the Lee method is used. Outside the
2002 model range no incident energy is reported.

Formulas (IEEE 1584-2002):

    Below 1 kV:
        lg Ia = K + 0.662*lg(Ik) + 0.0966*V + 0.000526*G
                + 0.5588*V*lg(Ik) - 0.00304*G*lg(Ik)
        (K = -0.097 for box, -0.153 for open air; evaluated at Ia and 0.85*Ia)

    1 to 15 kV:
        lg Ia = 0.00402 + 0.983*lg(Ik)

    Normalized energy, incident energy, and arc-flash boundary (1.2 cal/cm^2):
        lg En = K1 + K2 + 1.081*lg(Ia) + 0.0011*G           [En in cal/cm^2]
        E [cal/cm^2] = Cf * En * (t / 0.2) * (610 / D)^x
        E [J/cm^2]   = 4.184 * E [cal/cm^2]
        DB [mm]      = 610 * (Cf * En * (t / 0.2) / 1.2)^(1 / x)

Constants (IEEE 1584-2002):

* K1: -0.555 box/cubicle, -0.792 open air
* K2: -0.113 grounded, 0.0 ungrounded or high-resistance grounded
  (grounded=True lowers the energy by about 23 % versus ungrounded)
* Cf: 1.5 for <= 1 kV, 1.0 for > 1 kV
* Distance exponent x:
  - open air: 2.000 at every voltage
  - box <= 1 kV: 1.641 (motor control centres and panels; LV switchgear is 1.473)
  - box > 1 kV: 0.973 (switchgear)
* Default electrode gaps G: <= 1 kV: 25 mm; > 1 to 5 kV: 102 mm; > 5 kV: 153 mm
* Default working distances D: <= 1 kV: 455 mm; > 1 kV: 910 mm

Below 1 kV, incident energy is evaluated for both the average arcing current
``Ia`` (at ``clearing_time_s``) and the reduced arcing current ``0.85 * Ia``
(at ``clearing_time_min_s``), and the larger incident energy governs.

Between about 0.7 and 1 kV the equation can give an arcing current above the
bolted current. No relay sees more than the bolted current, so
:func:`arcing_current_2002`, which sets the relay times, stops at that value.
The energy keeps the current of the equation, so it is not lowered.

The worked examples of the first two references are reproduced in
core/tests/test_arc_flash.py. Some papers call En a value in J/cm^2 and keep the
factor 4.184 in E; that gives the same energy.

Public references:
* https://selinc.com/api/download/114443/
* https://brainfiller.com/arcflashforum/download/Arc%20Flash%20Calculation%20Guide%20Jim%20Phillips.pdf
* https://library.e.abb.com/public/6e99b3f01a25b4f185256fdb0069507a/Arc%20Flash%20Hazard%20Analysis%20and%20Mitigation%20Paper.pdf
* https://www.cedengineering.com/userfiles/Arc%20Flash%20Calculation%20Methods.pdf
"""

from __future__ import annotations

import math

from voltengine.cgm.models import VoltGrid
from voltengine.checks.arc_flash_2018 import check_range_bounds, lee_energy_and_boundary

_K1_OPEN_AIR = -0.792
_K1_BOX = -0.555
_K2_GROUNDED = -0.113
_K2_UNGROUNDED = 0.0

_NORMALIZED_TIME_S = 0.2
_NORMALIZED_DISTANCE_MM = 610.0
J_PER_CAL = 4.184
BOUNDARY_TARGET_CAL_CM2 = 1.2


def _default_working_distance_mm(v_kv: float) -> float:
    """Default working distances: <= 1 kV is 455 mm, above 1 kV is 910 mm."""
    return 455.0 if v_kv <= 1.0 else 910.0


def _default_gap_mm(v_kv: float) -> float:
    """Default IEEE 1584-2002 conductor gaps by voltage class."""
    if v_kv <= 1.0:
        return 25.0
    if v_kv <= 5.0:
        return 102.0
    return 153.0


def _calculation_factor(v_kv: float) -> float:
    """Cf: 1.5 for systems <= 1 kV, 1.0 above 1 kV."""
    return 1.5 if v_kv <= 1.0 else 1.0


def _distance_exponent(v_kv: float, electrode_config: str) -> float:
    """IEEE 1584-2002 distance exponent x."""
    if electrode_config == "open":
        return 2.0
    if v_kv <= 1.0:
        return 1.641
    return 0.973


def _range_error_2002(
    v_kv: float,
    ik_ka: float,
    gap_mm: float,
    bus_name: str | None = None,
) -> str | None:
    """Validate IEEE 1584-2002 empirical bounds (0.208 to 15 kV)."""
    if v_kv > 15.0:
        return None
    checks = (
        (v_kv * 1000.0, 208.0, None, "voltage", "V"),
        (ik_ka, 0.7, 106.0, "bolted fault current", "kA"),
        (gap_mm, 13.0, 153.0, "conductor gap", "mm"),
    )
    return check_range_bounds(checks, "2002", bus_name)


def _energy_and_boundary_2002(
    ia_ka: float,
    k1: float,
    k2: float,
    gap_mm: float,
    cf: float,
    nf: float,
    d_mm: float,
    t_s: float,
) -> tuple[float, float]:
    """Incident energy (cal/cm^2) and boundary (mm) for one arcing current."""
    en_cal_cm2 = 10.0 ** (k1 + k2 + 1.081 * math.log10(ia_ka) + 0.0011 * gap_mm)
    factor_610 = cf * en_cal_cm2 * (t_s / _NORMALIZED_TIME_S)
    e_cal_cm2 = factor_610 * (_NORMALIZED_DISTANCE_MM / d_mm) ** nf
    boundary_mm = max(
        _NORMALIZED_DISTANCE_MM * (factor_610 / BOUNDARY_TARGET_CAL_CM2) ** (1.0 / nf),
        1.0,
    )
    return e_cal_cm2, boundary_mm


def arcing_current_2002(
    v_kv: float,
    ik_ka: float,
    gap_mm: float | None = None,
    electrode_config: str = "box",
) -> tuple[float, ...]:
    """IEEE 1584-2002 arcing current(s) in kA, never above the bolted current.

    Below 1 kV returns ``(Ia, 0.85 * Ia)``; for 1 to 15 kV returns ``(Ia,)``;
    above 15 kV returns ``(Ib,)``.
    """
    ias = _arcing_equation_2002(v_kv, ik_ka, gap_mm, electrode_config)
    ia = min(ias[0], float(ik_ka))
    return (ia, 0.85 * ia) if len(ias) > 1 else (ia,)


def _arcing_equation_2002(
    v_kv: float,
    ik_ka: float,
    gap_mm: float | None,
    electrode_config: str,
) -> tuple[float, ...]:
    """Arcing current(s) in kA as the 2002 equations give them."""
    v_kv = float(v_kv)
    ik_ka = float(ik_ka)
    if v_kv <= 0.0:
        raise ValueError("v_kv must be positive")
    if ik_ka <= 0.0:
        raise ValueError("ik_ka must be positive")
    cfg = electrode_config.strip().lower()
    if cfg not in ("box", "open"):
        raise ValueError("electrode_config must be 'box' or 'open'")
    if v_kv > 15.0:
        return (ik_ka,)
    if v_kv >= 1.0:
        return (10.0 ** (0.00402 + 0.983 * math.log10(ik_ka)),)
    gap = _default_gap_mm(v_kv) if gap_mm is None else float(gap_mm)
    if gap <= 0.0:
        raise ValueError("gap_mm must be positive")
    k = -0.097 if cfg == "box" else -0.153
    lg_ik = math.log10(ik_ka)
    lg_ia = k + 0.662 * lg_ik + 0.0966 * v_kv + 0.000526 * gap + 0.5588 * v_kv * lg_ik - 0.00304 * gap * lg_ik
    ia = 10.0 ** lg_ia
    return (ia, 0.85 * ia)


def arc_flash_estimate(
    v_kv: float,
    ik_ka: float,
    clearing_time_s: float,
    working_distance_mm: float | None = None,
    electrode_config: str = "box",
    grounded: bool = True,
    gap_mm: float | None = None,
    clearing_time_min_s: float | None = None,
) -> dict:
    """IEEE 1584-2002 incident-energy estimate at a bus (Lee method above 15 kV).

    Parameters
    ----------
    v_kv:
        Bus nominal voltage in kV (drives Cf, x, and default gap/distance).
    ik_ka:
        Bolted 3-phase short-circuit duty in kA rms symmetrical (e.g.
        ``ShortCircuitBusResult.ikss_ka``).
    clearing_time_s:
        Device operating / clearing time in seconds for the average arcing
        current. Below 1 kV, ``arc_duration_s`` reflects the governing case.
    working_distance_mm:
        Distance from arc to worker in mm. Defaults by voltage class
        (<= 1 kV: 455 mm; > 1 kV: 910 mm).
    electrode_config:
        ``"box"`` (cubicle) or ``"open"`` (open air). Defaults ``"box"``.
    grounded:
        System grounding. Defaults True (k2 = -0.113).
    gap_mm:
        Electrode gap in mm. Defaults by voltage class
        (<= 1 kV: 25 mm; > 1 to 5 kV: 102 mm; > 5 kV: 153 mm).
    clearing_time_min_s:
        Device operating / clearing time in seconds for the reduced (85 %)
        arcing current below 1 kV. Defaults to ``clearing_time_s``.

    Returns
    -------
    dict with ``incident_energy_cal_cm2``, ``arc_duration_s``,
    ``boundary_distance_m`` (distance where E = 1.2 cal/cm^2), ``ik_ka``,
    ``v_kv``, ``arcing_current_ka``, ``incident_energy_average_cal_cm2``,
    ``governing_case`` (and ``reduced_arcing_current_ka``,
    ``incident_energy_reduced_cal_cm2`` below 1 kV), ``model``, ``standard``,
    and ``assumptions`` (list of strings).
    """
    v_kv = float(v_kv)
    ik_ka = float(ik_ka)
    clearing_time_s = float(clearing_time_s)
    t_min_s = clearing_time_s if clearing_time_min_s is None else float(clearing_time_min_s)
    if v_kv <= 0.0:
        raise ValueError("v_kv must be positive")
    if ik_ka <= 0.0:
        raise ValueError("ik_ka must be positive")
    if clearing_time_s <= 0.0:
        raise ValueError("clearing_time_s must be positive")
    if t_min_s <= 0.0:
        raise ValueError("clearing_time_min_s must be positive")

    electrode_config = electrode_config.strip().lower()
    if electrode_config not in ("box", "open"):
        raise ValueError("electrode_config must be 'box' or 'open'")

    k1 = _K1_BOX if electrode_config == "box" else _K1_OPEN_AIR
    k2 = _K2_GROUNDED if grounded else _K2_UNGROUNDED
    gap = _default_gap_mm(v_kv) if gap_mm is None else float(gap_mm)
    if gap <= 0.0:
        raise ValueError("gap_mm must be positive")
    d_mm = _default_working_distance_mm(v_kv) if working_distance_mm is None else float(working_distance_mm)
    if d_mm <= 0.0:
        raise ValueError("working_distance_mm must be positive")

    d_source = "entered" if working_distance_mm is not None else "typical value"
    gap_source = "entered" if gap_mm is not None else "typical value"

    if v_kv > 15.0:
        energy_j, afb_mm = lee_energy_and_boundary(v_kv, ik_ka, clearing_time_s, d_mm)
        energy_cal = energy_j / J_PER_CAL
        return {
            "incident_energy_cal_cm2": energy_cal,
            "incident_energy_average_cal_cm2": energy_cal,
            "arc_duration_s": clearing_time_s,
            "boundary_distance_m": afb_mm / 1000.0,
            "ik_ka": ik_ka,
            "v_kv": v_kv,
            "arcing_current_ka": round(ik_ka, 3),
            "governing_case": "average",
            "model": "Lee (above 15 kV; IEEE 1584-2002 model not valid)",
            "standard": "IEEE_1584_2018 pack-declared; Voc above 15 kV uses the Lee method",
            "electrode_config": electrode_config,
            "grounded": grounded,
            "gap_mm": gap,
            "working_distance_mm": d_mm,
            "assumptions": [
                "Voc above 15 kV: Lee method used; IEEE 1584-2002 empirical model is not valid above 15 kV",
                f"working distance D={d_mm:g} mm ({d_source})",
                "1 cal/cm^2 = 4.184 J/cm^2",
                "arc_duration_s equals the supplied clearing time; no automatic cut-off unless max_exposure_s is set",
            ],
        }

    range_error = _range_error_2002(v_kv, ik_ka, gap)
    if range_error is not None:
        raise ValueError(range_error)

    nf = _distance_exponent(v_kv, electrode_config)
    cf = _calculation_factor(v_kv)
    ias = _arcing_equation_2002(v_kv, ik_ka, gap, electrode_config)
    shown_ias = arcing_current_2002(v_kv, ik_ka, gap_mm=gap, electrode_config=electrode_config)

    e_avg, boundary_avg_mm = _energy_and_boundary_2002(
        ias[0], k1, k2, gap, cf, nf, d_mm, clearing_time_s
    )
    governing = "average"
    e_cal_cm2 = e_avg
    boundary_mm = boundary_avg_mm
    arc_duration_s = clearing_time_s
    e_red: float | None = None

    if len(ias) > 1:
        e_red, boundary_red_mm = _energy_and_boundary_2002(
            ias[1], k1, k2, gap, cf, nf, d_mm, t_min_s
        )
        if e_red > e_avg:
            governing = "reduced"
            e_cal_cm2 = e_red
            boundary_mm = boundary_red_mm
            arc_duration_s = t_min_s

    assumptions = [
        "IEEE 1584-2002 empirical closed-form model (not the IEEE 1584-2018 revision)",
        (
            f"k1={k1} ({'box/cubicle' if electrode_config == 'box' else 'open air'}), "
            f"k2={k2} ({'grounded' if grounded else 'ungrounded'}; grounded=True lowers the energy by about 23 % against an ungrounded or high-resistance grounded system)"
        ),
        f"Cf={cf} (1.5 for <= 1 kV, 1.0 above 1 kV)",
        f"electrode gap G={gap:g} mm ({gap_source})",
        f"working distance D={d_mm:g} mm ({d_source})",
        "1 cal/cm^2 = 4.184 J/cm^2",
        "arc_duration_s equals the governing clearing time; no automatic cut-off unless max_exposure_s is set",
    ]
    if electrode_config == "box" and v_kv <= 1.0:
        assumptions.insert(
            3,
            f"distance exponent x={nf}: box up to 1 kV is taken as a motor control centre or panel (x = 1.641); the boundary is longer for low voltage switchgear (x = 1.473)",
        )
    else:
        assumptions.insert(3, f"distance exponent x={nf}")
    if ias[0] > ik_ka:
        assumptions.append(
            f"the arcing current equation gives {ias[0]:.4g} kA, above the bolted current of {ik_ka:.4g} kA: "
            "the bolted current is shown and used for relay times, the energy uses the value of the equation"
        )

    result = {
        "incident_energy_cal_cm2": e_cal_cm2,
        "incident_energy_average_cal_cm2": e_avg,
        "arc_duration_s": arc_duration_s,
        "boundary_distance_m": boundary_mm / 1000.0,
        "ik_ka": ik_ka,
        "v_kv": v_kv,
        "arcing_current_ka": round(shown_ias[0], 3),
        "governing_case": governing,
        "model": "IEEE 1584-2002",
        "standard": "IEEE_1584_2018 pack-declared; estimate uses the 2002 closed-form model, not the 2018 revision",
        "electrode_config": electrode_config,
        "grounded": grounded,
        "gap_mm": gap,
        "working_distance_mm": d_mm,
        "assumptions": assumptions,
    }
    if len(ias) > 1 and e_red is not None:
        result["reduced_arcing_current_ka"] = round(shown_ias[1], 3)
        result["incident_energy_reduced_cal_cm2"] = e_red
    return result


NO_FAULT_CURRENT = "no bus voltage or fault current"


def has_fault_current(fault) -> bool:
    """Whether a short-circuit row has a current to calculate with. A bus without a supply has none."""
    ik_ka = getattr(fault, "ikss_ka", None)
    return ik_ka is not None and math.isfinite(ik_ka) and ik_ka > 0.0


def arc_flash_at_buses(
    grid: VoltGrid,
    sc_result,
    clearing_times: dict[str, float] | None = None,
    default_time_s: float = 0.2,
    *,
    clearing_times_min: dict[str, float] | None = None,
    derived: dict[str, list[dict]] | None = None,
    max_exposure_s: float | None = None,
    **kw,
) -> list[dict]:
    """IEEE 1584-2002 incident-energy estimate per bus with short-circuit duty.

    ``sc_result`` is a ``StudyResults`` object (uses ``.short_circuit``) or any
    mapping of bus id -> object with ``ikss_ka``. Rows are returned only for
    buses that have a duty entry; buses without duty are skipped entirely, and an
    entry without a usable current or outside the 2002 model range gives a row
    with ``error`` and no energy. ``clearing_times`` maps bus id -> device
    operating time in seconds; ``clearing_times_min`` sets the time for the
    reduced arcing current below 1 kV; ``derived`` holds per-bus TCC relay
    entries from :func:`clearing_times_from_relays`; ``default_time_s`` applies
    elsewhere. Additional keyword arguments are forwarded to
    :func:`arc_flash_estimate`.
    """
    sc_map = getattr(sc_result, "short_circuit", None)
    if sc_map is None:
        sc_map = sc_result
    buses = {bus.id: bus for bus in grid.buses}
    rows: list[dict] = []
    gap_kw = kw.get("gap_mm")
    for bus_id, fault in sc_map.items():
        bus = buses.get(bus_id)
        if bus is None:
            continue
        if not has_fault_current(fault):
            rows.append({"bus_id": bus_id, "bus_name": bus.name, "edition": "2002", "error": NO_FAULT_CURRENT})
            continue
        v_kv = float(bus.vn_kv)
        ik_ka = float(fault.ikss_ka)
        if v_kv <= 0.0:
            rows.append({"bus_id": bus_id, "bus_name": bus.name, "edition": "2002", "error": NO_FAULT_CURRENT})
            continue
        gap = _default_gap_mm(v_kv) if gap_kw is None else float(gap_kw)
        if gap <= 0.0:
            raise ValueError("gap_mm must be positive")
        range_error = _range_error_2002(v_kv, ik_ka, gap, bus_name=bus.name or bus.id)
        if range_error is not None:
            rows.append({"bus_id": bus_id, "bus_name": bus.name, "edition": "2002", "error": range_error})
            continue

        avg_entry = None
        red_entry = None
        avg_limited = False
        min_limited = False
        entries = derived.get(bus_id) if derived else None
        if clearing_times and bus_id in clearing_times:
            time_s = float(clearing_times[bus_id])
            avg_source = "entered"
        elif entries:
            avg_entry = entries[0]
            time_s = float(avg_entry["time_s"])
            avg_source = avg_entry["source"]
            avg_limited = bool(avg_entry.get("exposure_limited", False))
        else:
            time_s = float(default_time_s)
            avg_source = "default"
            if max_exposure_s is not None and time_s > max_exposure_s:
                time_s = float(max_exposure_s)
                avg_limited = True

        if clearing_times_min and bus_id in clearing_times_min:
            time_min_s = float(clearing_times_min[bus_id])
            min_source = "entered"
        elif clearing_times and bus_id in clearing_times:
            time_min_s = float(clearing_times[bus_id])
            min_source = "entered"
        elif entries:
            red_entry = entries[-1]
            time_min_s = float(red_entry["time_s"])
            min_source = red_entry["source"]
            min_limited = bool(red_entry.get("exposure_limited", False))
        else:
            time_min_s = time_s
            min_source = avg_source
            min_limited = avg_limited

        row = arc_flash_estimate(
            v_kv,
            ik_ka,
            time_s,
            clearing_time_min_s=time_min_s,
            **kw,
        )
        if row["governing_case"] == "reduced":
            gov_entry = red_entry
            source = min_source
            exposure_limited = min_limited
        else:
            gov_entry = avg_entry
            source = avg_source
            exposure_limited = avg_limited

        out = {
            "bus_id": bus_id,
            "bus_name": bus.name,
            **row,
            "clearing_time_s": row["arc_duration_s"],
            "clearing_source": source,
            "exposure_limited": exposure_limited,
        }
        if gov_entry is not None:
            out["protecting_relay"] = gov_entry["relay_id"]
            out["relay_operating_time_s"] = gov_entry["relay_time_s"]
            out["relay_current_a"] = gov_entry["relay_current_a"]
        rows.append(out)
    return rows
