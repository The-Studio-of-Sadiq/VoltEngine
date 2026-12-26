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
  (grounded=True lowers the energy by about 23 % against ungrounded)
* Cf: 1.5 for <= 1 kV, 1.0 for > 1 kV
* Equipment types (``open_air``, ``switchgear``, ``panel``, ``cable``) set the
  typical electrode gap G (mm), distance exponent x, working distance D (mm),
  and ``electrode_config`` (``open`` for ``open_air``; ``box`` for ``switchgear``,
  ``panel``, and ``cable`` unless ``electrode_config="open"`` is given for ``cable``):
  - up to 1 kV: ``open_air`` 25 / 2.000 / 455; ``switchgear`` 32 / 1.473 / 610;
    ``panel`` (panels and MCCs) 25 / 1.641 / 455; ``cable`` 13 / 2.000 / 455
  - > 1 to 5 kV: ``open_air`` 102 / 2.000 / 910; ``switchgear`` 102 / 0.973 / 910;
    ``cable`` 13 / 2.000 / 455
  - > 5 to 15 kV: ``open_air`` 153 / 2.000 / 910; ``switchgear`` 153 / 0.973 / 910;
    ``cable`` 13 / 2.000 / 455
  - ``panel`` above 1 kV has no entry in the standard, so switchgear values are used.
  - The IEEE 1584-2002 open-air gap range is 10 to 40 mm up to 1 kV and
    13 to 153 mm above 5 kV; 25 mm and the largest gap (102 mm / 153 mm) are used.
* Without an equipment type:
  - ``electrode_config="open"`` uses x = 2.000 and the default gaps/distances.
  - ``electrode_config="box"`` above 1 kV uses switchgear defaults (x = 0.973).
  - ``electrode_config="box"`` up to 1 kV uses gap 25 mm and working distance 455 mm,
    with exponent 1.641 for D <= 610 mm and 1.473 for D > 610 mm (and for the boundary
    beyond 610 mm) so the worse of panel and switchgear applies.
* System grounding: ``arc_flash_estimate(grounded=None)`` treats grounding as unknown
  and calculates as ungrounded (K2 = 0). In ``arc_flash_study`` and
  ``arc_flash_at_buses``, omitting ``grounded`` runs :func:`system_grounding` per bus
  (solidly earthed generators, external grids with X0/X1 <= 3 and R0/X1 <= 1, and
  supplying ``yn`` or ``zn`` transformers). A high-voltage ``yn`` winding fed from
  the lower voltage counts only when the unit also has a delta or zigzag winding.

Below 1 kV, incident energy is evaluated for both the average arcing current
``Ia`` (at ``clearing_time_s``) and the reduced arcing current ``0.85 * Ia``
(at ``clearing_time_min_s``), and the larger incident energy governs.

Between about 0.7 and 1 kV the equation can give an arcing current above the
bolted current. No relay sees more than the bolted current, so
:func:`arcing_current_2002`, which sets the relay times, stops at that value.
The energy keeps the current of the equation, so it is not lowered.

The worked examples of the first two references are reproduced in
core/tests/test_arc_flash.py. Some papers call En a value in J/cm^2 and keep the
factor 4.184 in E; that gives the same energy. Gaps and exponents are in the ABB
paper below. The working distances 455, 610 and 910 mm are 18, 24 and 36 inches rounded;
the Elek article lists 457.2, 609.6 and 914.4 mm for the same equipment (2018 edition).

Public references:
* https://selinc.com/api/download/114443/
* https://brainfiller.com/arcflashforum/download/Arc%20Flash%20Calculation%20Guide%20Jim%20Phillips.pdf
* https://library.e.abb.com/public/6e99b3f01a25b4f185256fdb0069507a/Arc%20Flash%20Hazard%20Analysis%20and%20Mitigation%20Paper.pdf
* https://www.cedengineering.com/userfiles/Arc%20Flash%20Calculation%20Methods.pdf
* https://elek.com/articles/typical-working-distances-for-arc-flash-calculations/
"""

from __future__ import annotations

import math
import re
from collections import deque
from typing import Any

from voltengine.cgm.models import VoltGrid
from voltengine.checks.arc_flash_2018 import check_range_bounds, lee_energy_and_boundary
from voltengine.solvers.bus_fusion import bus_links, open_branches, open_ends

EQUIPMENT_TYPES = ("open_air", "switchgear", "panel", "cable")

# (gap_mm, distance_exponent, working_distance_mm) for <= 1 kV, > 1 to 5 kV, > 5 to 15 kV.
_EQUIPMENT_TABLE_2002: dict[
    str, tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]
] = {
    "open_air": ((25.0, 2.0, 455.0), (102.0, 2.0, 910.0), (153.0, 2.0, 910.0)),
    "switchgear": ((32.0, 1.473, 610.0), (102.0, 0.973, 910.0), (153.0, 0.973, 910.0)),
    "panel": ((25.0, 1.641, 455.0), (102.0, 0.973, 910.0), (153.0, 0.973, 910.0)),
    "cable": ((13.0, 2.0, 455.0), (13.0, 2.0, 455.0), (13.0, 2.0, 455.0)),
}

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


def normalise_equipment_type(value: str) -> str:
    """Normalise an IEEE 1584-2002 equipment type or raise ValueError."""
    norm = str(value).strip().lower().replace(" ", "_").replace("-", "_")
    if norm not in EQUIPMENT_TYPES:
        raise ValueError(
            f"Unknown equipment_type: {value!r} (expected one of {', '.join(EQUIPMENT_TYPES)})"
        )
    return norm


def resolve_2002_bus_options(
    v_kv: float,
    equipment_type: str | None = None,
    electrode_config: str | None = None,
    gap_mm: float | None = None,
    working_distance_mm: float | None = None,
    *,
    bus_equipment_type: str | None = None,
) -> tuple[str | None, str, float, float]:
    """Resolve (equipment_type, electrode_config, gap_mm, working_distance_mm) for a bus."""
    v_kv = float(v_kv)
    study_type = normalise_equipment_type(equipment_type) if equipment_type is not None else None
    cfg_given: str | None = None
    if electrode_config is not None:
        if not isinstance(electrode_config, str):
            raise ValueError("electrode_config must be 'box' or 'open'")
        cfg_given = electrode_config.strip().lower()
        if cfg_given not in ("box", "open"):
            raise ValueError("electrode_config must be 'box' or 'open'")

    if study_type is not None and cfg_given is not None:
        if study_type == "open_air" and cfg_given == "box":
            raise ValueError(
                "equipment_type 'open_air' cannot be used with electrode_config 'box'"
            )
        if study_type in ("switchgear", "panel") and cfg_given == "open":
            raise ValueError(
                f"equipment_type {study_type!r} cannot be used with electrode_config 'open'"
            )

    eff_type = (
        normalise_equipment_type(bus_equipment_type)
        if bus_equipment_type is not None
        else study_type
    )
    if eff_type == "open_air":
        cfg = "open"
    elif eff_type in ("switchgear", "panel"):
        cfg = "box"
    else:
        # The published table has no K1 for cables: "box" gives the higher energy.
        cfg = cfg_given if cfg_given is not None else "box"

    if v_kv > 15.0:
        default_gap = _default_gap_mm(v_kv)
        default_dist = 910.0
    elif eff_type is not None:
        band = 0 if v_kv <= 1.0 else (1 if v_kv <= 5.0 else 2)
        default_gap, _, default_dist = _EQUIPMENT_TABLE_2002[eff_type][band]
    else:
        default_gap = _default_gap_mm(v_kv)
        default_dist = _default_working_distance_mm(v_kv)

    gap = default_gap if gap_mm is None else float(gap_mm)
    dist = default_dist if working_distance_mm is None else float(working_distance_mm)
    if gap <= 0.0:
        raise ValueError("gap_mm must be positive")
    if dist <= 0.0:
        raise ValueError("working_distance_mm must be positive")
    return eff_type, cfg, gap, dist


def _distance_exponent(
    v_kv: float,
    electrode_config: str,
    equipment_type: str | None = None,
    working_distance_mm: float | None = None,
) -> float:
    """IEEE 1584-2002 distance exponent x."""
    if equipment_type is not None:
        band = 0 if v_kv <= 1.0 else (1 if v_kv <= 5.0 else 2)
        return _EQUIPMENT_TABLE_2002[equipment_type][band][1]
    if electrode_config == "open":
        return 2.0
    if v_kv <= 1.0:
        if working_distance_mm is not None and working_distance_mm > _NORMALIZED_DISTANCE_MM:
            return 1.473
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
    lv_box_envelope: bool = False,
) -> tuple[float, float]:
    """Incident energy (cal/cm^2) and boundary (mm) for one arcing current."""
    en_cal_cm2 = 10.0 ** (k1 + k2 + 1.081 * math.log10(ia_ka) + 0.0011 * gap_mm)
    factor_610 = cf * en_cal_cm2 * (t_s / _NORMALIZED_TIME_S)
    e_cal_cm2 = factor_610 * (_NORMALIZED_DISTANCE_MM / d_mm) ** nf
    b_nf = (1.473 if factor_610 > BOUNDARY_TARGET_CAL_CM2 else 1.641) if lv_box_envelope else nf
    boundary_mm = max(
        _NORMALIZED_DISTANCE_MM * (factor_610 / BOUNDARY_TARGET_CAL_CM2) ** (1.0 / b_nf),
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


def _no_type_box_assumption(
    v_kv: float,
    ik_ka: float,
    clearing_time_s: float,
    t_min_s: float,
    grounded: bool | None,
    gap_mm: float | None,
    working_distance_mm: float | None,
) -> str:
    """Build the assumption note when box config is used without an equipment type."""
    if v_kv <= 1.0:
        intro = (
            "equipment type not entered: taken as a panel or motor control centre, "
            "with the switchgear exponent 1.473 beyond 610 mm"
        )
        alts = (("switchgear", "low voltage switchgear"), ("cable", "cable"))
    else:
        intro = "equipment type not entered: taken as switchgear"
        alts = (("cable", "cable"),)
    parts: list[str] = []
    for alt_type, label in alts:
        _, _, alt_gap, _ = resolve_2002_bus_options(
            v_kv,
            equipment_type=alt_type,
            gap_mm=gap_mm,
            working_distance_mm=working_distance_mm,
        )
        if _range_error_2002(v_kv, ik_ka, alt_gap) is not None:
            continue
        alt = arc_flash_estimate(
            v_kv,
            ik_ka,
            clearing_time_s,
            working_distance_mm=working_distance_mm,
            grounded=grounded,
            gap_mm=gap_mm,
            clearing_time_min_s=t_min_s,
            equipment_type=alt_type,
        )
        parts.append(
            f"{label} gives {alt['incident_energy_cal_cm2']:.3g} cal/cm^2 at "
            f"{alt['working_distance_mm']:g} mm and a boundary of {alt['boundary_distance_m']:.2f} m"
        )
    if parts:
        return f"{intro}. With the same clearing time, {', '.join(parts)}."
    return f"{intro}."


def arc_flash_estimate(
    v_kv: float,
    ik_ka: float,
    clearing_time_s: float,
    working_distance_mm: float | None = None,
    electrode_config: str | None = None,
    grounded: bool | None = None,
    gap_mm: float | None = None,
    clearing_time_min_s: float | None = None,
    equipment_type: str | None = None,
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
        Distance from arc to worker in mm. Defaults by equipment type and
        voltage class (<= 1 kV: 455 mm or 610 mm for switchgear; > 1 kV: 910 mm
        or 455 mm for cable up to 15 kV).
    electrode_config:
        ``"box"`` (cubicle) or ``"open"`` (open air). Defaults from
        ``equipment_type``, or ``"box"`` when omitted.
    grounded:
        System grounding. ``None`` (default) means not known and calculates as
        ungrounded (k2 = 0.0).
    gap_mm:
        Electrode gap in mm. Defaults by equipment type and voltage class.
    clearing_time_min_s:
        Device operating / clearing time in seconds for the reduced (85 %)
        arcing current below 1 kV. Defaults to ``clearing_time_s``.
    equipment_type:
        Optional IEEE 1584-2002 equipment type: ``"open_air"``, ``"switchgear"``,
        ``"panel"``, or ``"cable"``.

    Returns
    -------
    dict with ``incident_energy_cal_cm2``, ``arc_duration_s``,
    ``boundary_distance_m`` (distance where E = 1.2 cal/cm^2), ``ik_ka``,
    ``v_kv``, ``arcing_current_ka``, ``incident_energy_average_cal_cm2``,
    ``governing_case`` (and ``reduced_arcing_current_ka``,
    ``incident_energy_reduced_cal_cm2`` below 1 kV), ``equipment_type``,
    ``model``, ``standard``, and ``assumptions`` (list of strings).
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
    if grounded is not None and not isinstance(grounded, bool):
        raise ValueError("grounded must be a boolean")

    eff_type, cfg, gap, d_mm = resolve_2002_bus_options(
        v_kv,
        equipment_type=equipment_type,
        electrode_config=electrode_config,
        gap_mm=gap_mm,
        working_distance_mm=working_distance_mm,
    )

    grounded_bool = bool(grounded) if grounded is not None else False
    k1 = _K1_BOX if cfg == "box" else _K1_OPEN_AIR
    k2 = _K2_GROUNDED if grounded_bool else _K2_UNGROUNDED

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
            "equipment_type": eff_type,
            "electrode_config": cfg,
            "grounded": grounded_bool,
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

    nf = _distance_exponent(v_kv, cfg, equipment_type=eff_type, working_distance_mm=d_mm)
    lv_box_envelope = eff_type is None and cfg == "box" and v_kv <= 1.0
    cf = _calculation_factor(v_kv)
    ias = _arcing_equation_2002(v_kv, ik_ka, gap, cfg)
    shown_ias = arcing_current_2002(v_kv, ik_ka, gap_mm=gap, electrode_config=cfg)

    e_avg, boundary_avg_mm = _energy_and_boundary_2002(
        ias[0], k1, k2, gap, cf, nf, d_mm, clearing_time_s, lv_box_envelope=lv_box_envelope
    )
    governing = "average"
    e_cal_cm2 = e_avg
    boundary_mm = boundary_avg_mm
    arc_duration_s = clearing_time_s
    e_red: float | None = None

    if len(ias) > 1:
        e_red, boundary_red_mm = _energy_and_boundary_2002(
            ias[1], k1, k2, gap, cf, nf, d_mm, t_min_s, lv_box_envelope=lv_box_envelope
        )
        if e_red > e_avg:
            governing = "reduced"
            e_cal_cm2 = e_red
            boundary_mm = boundary_red_mm
            arc_duration_s = t_min_s

    if grounded is None:
        k2_desc = "system grounding is not known, calculated as ungrounded"
    elif grounded:
        k2_desc = "grounded"
    else:
        k2_desc = "ungrounded"

    assumptions = [
        "IEEE 1584-2002 empirical closed-form model (not the IEEE 1584-2018 revision)",
        (
            f"k1={k1} ({'box/cubicle' if cfg == 'box' else 'open air'}), "
            f"k2={k2} ({k2_desc}; grounded=True lowers the energy by about 23 % against an ungrounded or high-resistance grounded system)"
        ),
        f"Cf={cf} (1.5 for <= 1 kV, 1.0 above 1 kV)",
        f"distance exponent x={nf}",
        f"electrode gap G={gap:g} mm ({gap_source})",
        f"working distance D={d_mm:g} mm ({d_source})",
        "1 cal/cm^2 = 4.184 J/cm^2",
        "arc_duration_s equals the governing clearing time; no automatic cut-off unless max_exposure_s is set",
    ]
    if eff_type == "panel" and v_kv > 1.0:
        assumptions.append("IEEE 1584-2002 has no panel entry above 1 kV: switchgear values used")
    if eff_type is None and cfg == "box":
        assumptions.append(
            _no_type_box_assumption(
                v_kv, ik_ka, clearing_time_s, t_min_s, grounded, gap_mm, working_distance_mm
            )
        )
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
        "equipment_type": eff_type,
        "electrode_config": cfg,
        "grounded": grounded_bool,
        "gap_mm": gap,
        "working_distance_mm": d_mm,
        "assumptions": assumptions,
    }
    if len(ias) > 1 and e_red is not None:
        result["reduced_arcing_current_ka"] = round(shown_ias[1], 3)
        result["incident_energy_reduced_cal_cm2"] = e_red
    return result


def _winding_kinds(vector_group: str | None) -> list[str]:
    cleaned = re.sub(r"\d+", "", (vector_group or "").lower())
    return re.findall(r"yn|zn|an?|y|z|d", cleaned)


def _winding_is_earthed(kinds: list[str], index: int) -> bool:
    kind = kinds[index]
    if kind in ("yn", "zn"):
        return True
    if kind in ("a", "an"):
        return kinds[0] == "yn"
    return False


def system_grounding(grid: VoltGrid) -> dict[str, tuple[bool, str]]:
    """Determine per-bus system grounding from network topology and equipment."""
    in_service = {b.id for b in grid.buses if b.in_service}
    parent = {bid: bid for bid in in_service}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    no_trafo = grid.model_copy(update={"transformers": [], "transformers3w": []})
    for a, b in bus_links(no_trafo):
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

    zone_of = {bid: find(bid) for bid in in_service}
    ends = open_ends(grid)
    opened = open_branches(grid)

    source_zones: set[str] = set()
    grids_by_zone: dict[str, list] = {}
    gens_by_zone: dict[str, list] = {}
    for eg in grid.external_grids:
        if eg.in_service and eg.bus in zone_of:
            z = zone_of[eg.bus]
            source_zones.add(z)
            grids_by_zone.setdefault(z, []).append(eg)
    for gen in grid.generators:
        if gen.in_service and gen.bus in zone_of:
            z = zone_of[gen.bus]
            source_zones.add(z)
            gens_by_zone.setdefault(z, []).append(gen)

    zone_adj: dict[str, set[str]] = {}
    trafos_by_zone: dict[str, list[tuple[Any, tuple[int, ...], int, tuple[str, ...]]]] = {}

    for tr in grid.transformers:
        if not tr.in_service or ("transformer", tr.id) in opened:
            continue
        if tr.hv_bus not in zone_of or tr.lv_bus not in zone_of:
            continue
        zh, zl = zone_of[tr.hv_bus], zone_of[tr.lv_bus]
        if zh != zl:
            zone_adj.setdefault(zh, set()).add(zl)
            zone_adj.setdefault(zl, set()).add(zh)
            trafos_by_zone.setdefault(zh, []).append((tr, (0,), 2, (zl,)))
            trafos_by_zone.setdefault(zl, []).append((tr, (1,), 2, (zh,)))

    for t3 in grid.transformers3w:
        if not t3.in_service:
            continue
        windings = (t3.hv_bus, t3.mv_bus, t3.lv_bus)
        active = [
            (idx, zone_of[b])
            for idx, b in enumerate(windings)
            if ("transformer3w", t3.id, b) not in ends and b in zone_of
        ]
        active_zones = {z for _, z in active}
        if len(active_zones) < 2:
            continue
        for z in active_zones:
            zone_adj.setdefault(z, set()).update(active_zones - {z})
        by_z: dict[str, list[int]] = {}
        for idx, z in active:
            by_z.setdefault(z, []).append(idx)
        for z, indices in by_z.items():
            others = tuple(oz for oz in active_zones if oz != z)
            trafos_by_zone.setdefault(z, []).append((t3, tuple(indices), 3, others))

    dist_to_source: dict[str, int] = {z: 0 for z in source_zones}
    queue = deque(source_zones)
    while queue:
        cur = queue.popleft()
        d = dist_to_source[cur] + 1
        for nxt in zone_adj.get(cur, ()):
            if nxt not in dist_to_source:
                dist_to_source[nxt] = d
                queue.append(nxt)

    def _supplies_from(other_zones: tuple[str, ...], blocked: str) -> bool:
        blocked_dist = dist_to_source.get(blocked)
        for start in other_zones:
            start_dist = dist_to_source.get(start)
            if start_dist is None:
                continue
            if blocked_dist is None or start_dist < blocked_dist or start in source_zones:
                return True
        seen = {blocked}
        todo: deque[str] = deque()
        for start in other_zones:
            if start not in seen and start in dist_to_source:
                seen.add(start)
                todo.append(start)
        while todo:
            cur = todo.popleft()
            for nxt in zone_adj.get(cur, ()):
                if nxt in seen:
                    continue
                nxt_dist = dist_to_source.get(nxt)
                if nxt_dist is None:
                    continue
                if nxt in source_zones or (blocked_dist is not None and nxt_dist < blocked_dist):
                    return True
                seen.add(nxt)
                todo.append(nxt)
        return False

    zone_results: dict[str, tuple[bool, str]] = {}
    for z in set(zone_of.values()):
        causes: list[str] = []
        grounded_reason: str | None = None

        for gen in gens_by_zone.get(z, ()):
            gname = gen.name or gen.id
            if gen.neutral_earthing == "solid":
                grounded_reason = f"Generator {gname} has a solidly earthed neutral"
                break
            if gen.neutral_earthing == "isolated":
                causes.append(f"the neutral of generator {gname} is isolated")
            else:
                causes.append(f"the neutral of generator {gname} is earthed through an impedance")

        if grounded_reason is None:
            for eg in grids_by_zone.get(z, ()):
                ename = eg.name or eg.id
                if not eg.x0x_max or eg.r0x0_max is None:  # X0 = 0 is no real grid
                    causes.append(f"the earthing of grid {ename} is not entered")
                elif eg.x0x_max <= 3.0 and eg.x0x_max * eg.r0x0_max <= 1.0:
                    grounded_reason = f"Grid {ename} is effectively earthed"
                    break
                else:
                    causes.append(f"grid {ename} is not effectively earthed")

        if grounded_reason is None:
            for tr, indices, n_windings, others in trafos_by_zone.get(z, ()):
                if not _supplies_from(others, z):
                    continue
                tname = tr.name or tr.id
                vg = tr.vector_group or ""
                if tr.tags.get("vector_group_assumed") == vg:
                    causes.append(f"the vector group of transformer {tname} ({vg}) was assumed")
                    continue
                kinds = _winding_kinds(vg)
                if len(kinds) != n_windings:
                    causes.append(f"the vector group of transformer {tname} ({vg}) is not known")
                    continue
                if 0 in indices and kinds[0] == "yn" and not {"d", "z", "zn"} & set(kinds):
                    # Fed from the lower voltage: without a delta or zigzag winding the
                    # zero-sequence current has no sure path, so the star point is no proof.
                    causes.append(f"transformer {tname} ({vg}) has no delta winding to make its neutral effective")
                    continue
                if any(_winding_is_earthed(kinds, idx) for idx in indices):
                    grounded_reason = (
                        f"Transformer {tname} ({vg}) earths the neutral; taken as solidly earthed. "
                        "State grounded = false when the neutral is earthed through a high resistance"
                    )
                    break
                causes.append(f"Transformer {tname} has no earthed neutral on this side ({vg})")

        if grounded_reason is not None:
            zone_results[z] = (True, grounded_reason)
        elif causes:
            zone_results[z] = (False, "; ".join(causes[:3]))
        else:
            zone_results[z] = (False, "no supply with a known earthing was found")

    return {
        bus.id: zone_results[zone_of[bus.id]] if bus.id in zone_of else (False, "bus is out of service")
        for bus in grid.buses
    }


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
    equipment_types: dict[str, str] | None = None,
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
    elsewhere. ``equipment_types`` maps bus id -> equipment type, winning over
    ``equipment_type`` in ``kw``. When ``grounded`` is omitted, system grounding
    is determined per bus via :func:`system_grounding`. Additional keyword
    arguments are forwarded to :func:`arc_flash_estimate`.
    """
    sc_map = getattr(sc_result, "short_circuit", None)
    if sc_map is None:
        sc_map = sc_result
    buses = {bus.id: bus for bus in grid.buses}
    rows: list[dict] = []
    gap_kw = kw.get("gap_mm")
    dist_kw = kw.get("working_distance_mm")
    study_eq_type = kw.get("equipment_type")
    study_cfg = kw.get("electrode_config")
    grounded_kw = kw.get("grounded")
    if grounded_kw is not None and not isinstance(grounded_kw, bool):
        raise ValueError("grounded must be a boolean")
    eq_types = {k: normalise_equipment_type(v) for k, v in equipment_types.items()} if equipment_types else {}
    # Validate study-wide equipment_type vs electrode_config up front.
    resolve_2002_bus_options(1.0, equipment_type=study_eq_type, electrode_config=study_cfg)
    grounding_map = system_grounding(grid) if grounded_kw is None else None
    est_kw = {k: v for k, v in kw.items() if k not in ("equipment_type", "electrode_config", "grounded")}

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
        eff_type, eff_cfg, gap, _ = resolve_2002_bus_options(
            v_kv,
            equipment_type=study_eq_type,
            electrode_config=study_cfg,
            gap_mm=gap_kw,
            working_distance_mm=dist_kw,
            bus_equipment_type=eq_types.get(bus_id),
        )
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

        if grounding_map is not None:
            bus_grounded, grounding_reason = grounding_map.get(
                bus_id, (False, "no supply with a known earthing was found")
            )
            grounding_note = (
                f"grounded. {grounding_reason}"
                if bus_grounded
                else f"calculated as ungrounded, because {grounding_reason}"
            )
        else:
            bus_grounded, grounding_note = grounded_kw, "as entered"

        row = arc_flash_estimate(
            v_kv,
            ik_ka,
            time_s,
            clearing_time_min_s=time_min_s,
            equipment_type=eff_type,
            electrode_config=eff_cfg,
            grounded=bus_grounded,
            **est_kw,
        )
        if v_kv <= 15.0:  # the Lee method does not use the grounding
            row["assumptions"].append(f"system grounding: {grounding_note}")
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
