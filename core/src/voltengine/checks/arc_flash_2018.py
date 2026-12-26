"""IEEE Std 1584-2018 arc-flash model (A3): electrode configurations, enclosure
correction, arcing-current variation (average + reduced cases), PPE category.

Implements IEEE 1584-2018 clauses 4.4-4.10 equations with Tables 1-8
coefficients: Eq. (1) intermediate arcing currents at 600 V / 2.7 kV / 14.3 kV,
Eq. (16)-(18) interpolation above 600 V, Eq. (25) at/below 600 V, Eq. (2)
variation factor, Eq. (11)-(15) enclosure correction, Eq. (3)-(10) incident
energy and arc-flash boundary, Eq. (19)-(24) interpolation of E/AFB above
600 V. Above 15 kV the Lee method is used (labelled as such in the output) —
the 2018 empirical model is not valid there. Outside the range of the model
(208 to 600 V: 0.5 to 106 kA, gap 6.35 to 76.2 mm; 601 V to 15 kV: 0.2 to 65 kA,
gap 19.05 to 254 mm; working distance from 304.8 mm) the result holds an
``error`` text and no energy.

Validated against the worked example in IEEE 1584-2018 Annex D.2
(480 V, 45 kA bolted, VCB, 32 mm gap, 610x610x254 mm enclosure,
609.6 mm working distance, 61.3 ms / 319 ms clearing):
Iarc,600 = 32.449 kA, Iarc = 28.793 kA, Iarc,min = 25.244 kA, CF = 1.085,
E = 11.585 / 53.156 J/cm2, AFB = 1029 / 2669 mm. See tests/test_arc_flash_2018.py.

This is an engineering estimate from the empirical 2018 model, not a
substitute for a qualified-person arc-flash study (the standard's own
position). The 2002 screening model remains available in arc_flash.py.
"""

from __future__ import annotations

import math
from typing import Any

CONFIGS = ("VCB", "VCBB", "HCB", "VOA", "HOA")

# Table 1: arcing-current coefficients (k1..k10) at 0.6 / 2.7 / 14.3 kV.
_ARC_COEFFS: dict[str, dict[float, tuple[float, ...]]] = {
    "VCB": {
        0.6: (-0.04287, 1.035, -0.083, 0.0, 0.0, -4.78e-09, 1.96e-06, -0.000229, 0.003141, 1.092),
        2.7: (0.0065, 1.001, -0.024, -1.56e-12, 4.56e-10, -4.19e-08, 8.35e-07, 5.48e-05, -0.003191, 0.9729),
        14.3: (0.005795, 1.015, -0.011, -1.56e-12, 4.56e-10, -4.19e-08, 8.35e-07, 5.48e-05, -0.003191, 0.9729),
    },
    "VCBB": {
        0.6: (-0.017432, 0.98, -0.05, 0.0, 0.0, -5.77e-09, 2.52e-06, -0.00034, 0.01187, 1.013),
        2.7: (0.002823, 0.995, -0.0125, 0.0, -9.20e-11, 2.90e-08, -3.26e-06, 0.0001569, -0.004003, 0.9825),
        14.3: (0.014827, 1.01, -0.01, 0.0, -9.20e-11, 2.90e-08, -3.26e-06, 0.0001569, -0.004003, 0.9825),
    },
    "HCB": {
        0.6: (0.054922, 0.988, -0.11, 0.0, 0.0, -5.38e-09, 2.32e-06, -0.000302, 0.0091, 0.9725),
        2.7: (0.001011, 1.003, -0.0249, 0.0, 0.0, 4.86e-10, -1.81e-07, -9.13e-06, -0.0007, 0.9881),
        14.3: (0.008693, 0.999, -0.02, 0.0, -5.04e-11, 2.23e-08, -3.05e-06, 0.000116, -0.001145, 0.9839),
    },
    "VOA": {
        0.6: (0.043785, 1.04, -0.18, 0.0, 0.0, -4.78e-09, 1.96e-06, -0.000229, 0.003141, 1.092),
        2.7: (-0.02395, 1.006, -0.0188, -1.56e-12, 4.56e-10, -4.19e-08, 8.35e-07, 5.48e-05, -0.003191, 0.9729),
        14.3: (0.005371, 1.0102, -0.029, -1.56e-12, 4.56e-10, -4.19e-08, 8.35e-07, 5.48e-05, -0.003191, 0.9729),
    },
    "HOA": {
        0.6: (0.111147, 1.008, -0.24, 0.0, 0.0, -3.90e-09, 1.64e-06, -0.000197, 0.002615, 1.1),
        2.7: (0.000435, 1.006, -0.038, 0.0, 0.0, 7.86e-10, -1.91e-07, -9.13e-06, -0.0007, 0.9981),
        14.3: (0.000904, 0.999, -0.02, 0.0, 0.0, 7.86e-10, -1.91e-07, -9.13e-06, -0.0007, 0.9981),
    },
}

# Table 2: variation-factor coefficients (k1..k7), VarCf = sum k_i * Voc^(7-i) (Voc in kV).
_VAR_COEFFS: dict[str, tuple[float, ...]] = {
    "VCB": (0.0, -1.4269e-06, 8.3137e-05, -0.0019382, 0.022366, -0.12645, 0.30226),
    "VCBB": (1.138e-06, -6.0287e-05, 0.0012758, -0.013778, 0.080217, -0.24066, 0.33524),
    "HCB": (0.0, -3.097e-06, 0.00016405, -0.0033609, 0.033308, -0.16182, 0.34627),
    "VOA": (9.5606e-07, -5.1543e-05, 0.0011161, -0.01242, 0.075125, -0.23584, 0.33696),
    "HOA": (0.0, -3.1555e-06, 0.0001682, -0.0034607, 0.034124, -0.1599, 0.34629),
}

# Tables 3-5: incident-energy coefficients (k1..k13) at 0.6 / 2.7 / 14.3 kV.
_ENERGY_COEFFS: dict[str, dict[float, tuple[float, ...]]] = {
    "VCB": {
        0.6: (0.753364, 0.566, 1.752636, 0.0, 0.0, -4.783e-09, 1.962e-06, -0.000229, 0.003141, 1.092, 0.0, -1.598, 0.957),
        2.7: (2.40021, 0.165, 0.354202, -1.557e-12, 4.556e-10, -4.186e-08, 8.346e-07, 5.482e-05, -0.003191, 0.9729, 0.0, -1.569, 0.9778),
        14.3: (3.825917, 0.11, -0.999749, -1.557e-12, 4.556e-10, -4.186e-08, 8.346e-07, 5.482e-05, -0.003191, 0.9729, 0.0, -1.568, 0.99),
    },
    "VCBB": {
        0.6: (3.068459, 0.26, -0.098107, 0.0, 0.0, -5.767e-09, 2.524e-06, -0.00034, 0.01187, 1.013, -0.06, -1.809, 1.19),
        2.7: (3.870592, 0.185, -0.736618, 0.0, -9.204e-11, 2.901e-08, -3.262e-06, 0.0001569, -0.004003, 0.9825, 0.0, -1.742, 1.09),
        14.3: (3.644309, 0.215, -0.585522, 0.0, -9.204e-11, 2.901e-08, -3.262e-06, 0.0001569, -0.004003, 0.9825, 0.0, -1.677, 1.06),
    },
    "HCB": {
        0.6: (4.073745, 0.344, -0.370259, 0.0, 0.0, -5.382e-09, 2.316e-06, -0.000302, 0.0091, 0.9725, 0.0, -2.03, 1.036),
        2.7: (3.486391, 0.177, -0.193101, 0.0, 0.0, 4.859e-10, -1.814e-07, -9.128e-06, -0.0007, 0.9881, 0.027, -1.723, 1.055),
        14.3: (3.044516, 0.125, 0.245106, 0.0, -5.043e-11, 2.233e-08, -3.046e-06, 0.000116, -0.001145, 0.9839, 0.0, -1.655, 1.084),
    },
    "VOA": {
        0.6: (0.679294, 0.746, 1.222636, 0.0, 0.0, -4.783e-09, 1.962e-06, -0.000229, 0.003141, 1.092, 0.0, -1.598, 0.997),
        2.7: (3.880724, 0.105, -1.906033, -1.557e-12, 4.556e-10, -4.186e-08, 8.346e-07, 5.482e-05, -0.003191, 0.9729, 0.0, -1.515, 1.115),
        14.3: (3.405454, 0.12, -0.93245, -1.557e-12, 4.556e-10, -4.186e-08, 8.346e-07, 5.482e-05, -0.003191, 0.9729, 0.0, -1.534, 0.979),
    },
    "HOA": {
        0.6: (3.470417, 0.465, -0.261863, 0.0, 0.0, -3.895e-09, 1.641e-06, -0.000197, 0.002615, 1.1, 0.0, -1.99, 1.04),
        2.7: (3.616266, 0.149, -0.761561, 0.0, 0.0, 7.859e-10, -1.914e-07, -9.128e-06, -0.0007, 0.9981, 0.0, -1.639, 1.078),
        14.3: (2.04049, 0.177, 1.005092, 0.0, 0.0, 7.859e-10, -1.914e-07, -9.128e-06, -0.0007, 0.9981, -0.05, -1.633, 1.151),
    },
}

# Table 7: enclosure correction coefficients per box type (b1, b2, b3).
_CF_COEFFS: dict[str, dict[str, tuple[float, float, float]]] = {
    "typical": {
        "VCB": (-0.000302, 0.03441, 0.4325),
        "VCBB": (-0.0002976, 0.032, 0.479),
        "HCB": (-0.0001923, 0.01935, 0.6899),
    },
    "shallow": {
        "VCB": (0.002222, -0.02556, 0.6222),
        "VCBB": (-0.002778, 0.1194, -0.2778),
        "HCB": (-0.0005556, 0.03722, 0.4778),
    },
}
# Eq. (11)/(12) constants (A, B) per configuration.
_EQ_AB = {"VCB": (4.0, 20.0), "VCBB": (10.0, 24.0), "HCB": (10.0, 22.0)}

ANCHORS_KV = (0.6, 2.7, 14.3)


def _poly(coeffs: tuple[float, ...], ibf_ka: float) -> float:
    """k4*Ibf^6 + ... + k10 (last seven coefficients, highest power first)."""
    value = 0.0
    for coeff in coeffs[-7:]:
        value = value * ibf_ka + coeff
    return value


def intermediate_arcing_current(config: str, anchor_kv: float, ibf_ka: float, gap_mm: float) -> float:
    """Eq. (1): intermediate average arcing current (kA) at an anchor voltage."""
    k = _ARC_COEFFS[config][anchor_kv]
    return 10 ** (k[0] + k[1] * math.log10(ibf_ka) + k[2] * math.log10(gap_mm)) * _poly(k, ibf_ka)


def variation_factor(config: str, voc_kv: float) -> float:
    """Eq. (2) / Table 2: arcing-current variation correction factor."""
    coeffs = _VAR_COEFFS[config]
    return sum(c * voc_kv ** (6 - i) for i, c in enumerate(coeffs))


def interpolate_anchors(v600: float, v2700: float, v14300: float, voc_kv: float) -> float:
    """Eqs. (16)-(18): interpolate/extrapolate an anchored quantity to Voc."""
    i1 = (v2700 - v600) / 2.1 * (voc_kv - 2.7) + v2700
    i2 = (v14300 - v2700) / 11.6 * (voc_kv - 14.3) + v14300
    i3 = i1 * (2.7 - voc_kv) / 2.1 + i2 * (voc_kv - 0.6) / 2.1
    return i3 if voc_kv <= 2.7 else i2


def _equivalent_dimension(dim_mm: float, *, voc_kv: float, config: str, shallow: bool, is_height: bool) -> float:
    """Table 6 / Eq. (11)-(12): equivalent enclosure dimension in inches."""
    a, b = _EQ_AB[config]
    d = min(dim_mm, 1244.6)
    if d < 508.0:
        return 0.03937 * d if shallow else 20.0
    if d <= 660.4:
        return 0.03937 * d
    if config == "VCB" and is_height:
        return min(49.0, 0.03937 * d)
    return (660.4 + (d - 660.4) * (voc_kv + a) / b) / 25.4


def enclosure_correction_factor(
    config: str,
    voc_kv: float,
    enclosure_mm: tuple[float, float, float],
) -> tuple[float, str, float]:
    """Eqs. (13)-(15): (CF, box type, equivalent enclosure size in inches)."""
    if config in ("VOA", "HOA"):
        return 1.0, "open_air", 0.0
    height_mm, width_mm, depth_mm = enclosure_mm
    shallow = voc_kv < 0.6 and height_mm < 508.0 and width_mm < 508.0 and depth_mm <= 203.2
    box_type = "shallow" if shallow else "typical"
    h1 = _equivalent_dimension(height_mm, voc_kv=voc_kv, config=config, shallow=shallow, is_height=True)
    w1 = _equivalent_dimension(width_mm, voc_kv=voc_kv, config=config, shallow=shallow, is_height=False)
    ees = (h1 + w1) / 2.0
    if box_type == "typical":
        ees = max(ees, 20.0)
    b1, b2, b3 = _CF_COEFFS[box_type][config]
    denom = b1 * ees * ees + b2 * ees + b3
    cf = denom if box_type == "typical" else 1.0 / denom
    return cf, box_type, ees


def _energy_x(
    config: str,
    anchor_kv: float,
    *,
    ibf_ka: float,
    gap_mm: float,
    iarc_anchor_ka: float,
    iarc_final_ka: float,
    cf: float,
) -> tuple[float, float]:
    """Eq. (3)-(6) exponent term X and distance exponent k12 at one anchor.

    Below 600 V the k3 term uses the 600 V intermediate current while k13 uses
    the final (Eq. 25) current; above 600 V both use the anchor current.
    """
    k = _ENERGY_COEFFS[config][anchor_kv]
    # Denominator: k4*Ibf^7 + k5*Ibf^6 + ... + k10*Ibf  (= Ibf * Horner(k4..k10)).
    value = 0.0
    for coeff in k[3:10]:
        value = value * ibf_ka + coeff
    value *= ibf_ka
    x = (
        k[0]
        + k[1] * math.log10(gap_mm)
        + k[2] * iarc_anchor_ka / value
        + k[10] * math.log10(ibf_ka)
        + k[12] * math.log10(iarc_final_ka)
        + math.log10(1.0 / cf)
    )
    return x, k[11]


def _energy_and_boundary(x: float, k12: float, duration_ms: float, distance_mm: float) -> tuple[float, float]:
    """Eq. (6) incident energy (cal/cm2) and Eq. (10) boundary (mm) at one anchor."""
    energy_cal = 0.06 * duration_ms * 10 ** (x + k12 * math.log10(distance_mm))
    afb_mm = 10 ** ((x - math.log10(20.0 / duration_ms)) / (-k12))
    return energy_cal, afb_mm


def typical_geometry(voc_kv: float) -> dict[str, Any]:
    """IEEE 1584-2018 Table 8 typical gap / working distance / enclosure."""
    if voc_kv <= 0.6:
        return {"gap_mm": 25.0, "working_distance_mm": 457.2, "enclosure_mm": (355.6, 304.8, 254.0)}
    # Published low voltage values are 25 mm / 457.2 mm for panels and motor control centres
    # and 32 mm / 609.6 mm for low voltage switchgear (OSHA 1910.269 Appendix E tables 4 and 5);
    # the shorter distance and the wider gap give the higher energy.
    if voc_kv <= 1.0:
        return {"gap_mm": 32.0, "working_distance_mm": 457.2, "enclosure_mm": (355.6, 304.8, 254.0)}
    if voc_kv <= 5.0:
        return {"gap_mm": 104.0, "working_distance_mm": 914.4, "enclosure_mm": (914.4, 914.4, 914.4)}
    return {"gap_mm": 152.0, "working_distance_mm": 914.4, "enclosure_mm": (1143.0, 762.0, 762.0)}


def ppe_category(energy_cal: float) -> str:
    """NFPA 70E PPE category for an incident energy (indicative)."""
    if energy_cal <= 1.2:
        return "below 1.2 (no arc-rated clothing required by energy alone)"
    if energy_cal <= 4:
        return "1"
    if energy_cal <= 8:
        return "2"
    if energy_cal <= 25:
        return "3"
    if energy_cal <= 40:
        return "4"
    return ">4 (dangerous, above 40)"


def lee_energy_and_boundary(
    voc_kv: float,
    bolted_fault_ka: float,
    clearing_time_s: float,
    working_distance_mm: float,
) -> tuple[float, float]:
    """Lee method incident energy (J/cm^2) and arc-flash boundary (mm) above 15 kV."""
    energy_j = 2.142e6 * voc_kv * bolted_fault_ka * clearing_time_s / working_distance_mm**2
    afb_mm = math.sqrt(2.142e6 * voc_kv * bolted_fault_ka * clearing_time_s / (1.2 * 4.184))
    return energy_j, afb_mm


def _fmt_limit_value(value: float, limit: float) -> str:
    """Format an out-of-range value cleanly without rounding onto the limit."""
    text = f"{value:.4g}"
    return text if text != f"{limit:g}" else repr(value)


def format_busbar_message(body: str, bus_name: str | None = None) -> str:
    """Prefix a range message with the busbar name when given."""
    if bus_name:
        return f"{bus_name}: {body}"
    return body[0].upper() + body[1:]


def check_range_bounds(
    checks: tuple[tuple[float, float | None, float | None, str, str], ...],
    edition: str,
    bus_name: str | None = None,
) -> str | None:
    """Return a plain-language range error if any value lies outside the model limits."""
    for val, low, high, label, unit in checks:
        if low is not None and val < low:
            body = (
                f"the {label} of {_fmt_limit_value(val, low)} {unit} is below the "
                f"{low:g} {unit} limit of the IEEE 1584-{edition} model, so no arc energy is given."
            )
            return format_busbar_message(body, bus_name)
        if high is not None and val > high:
            body = (
                f"the {label} of {_fmt_limit_value(val, high)} {unit} is above the "
                f"{high:g} {unit} limit of the IEEE 1584-{edition} model, so no arc energy is given."
            )
            return format_busbar_message(body, bus_name)
    return None


def _range_error_2018(
    voc_kv: float,
    bolted_fault_ka: float,
    gap_mm: float,
    working_distance_mm: float | None = None,
    bus_name: str | None = None,
) -> str | None:
    """Validate IEEE 1584-2018 empirical model bounds (0.208 to 15 kV)."""
    if voc_kv > 15.0:
        return None
    if voc_kv <= 0.6:
        i_low, i_high = 0.5, 106.0
        g_low, g_high = 6.35, 76.2
    else:
        i_low, i_high = 0.2, 65.0
        g_low, g_high = 19.05, 254.0
    checks: list[tuple[float, float | None, float | None, str, str]] = [
        (voc_kv * 1000.0, 208.0, None, "voltage", "V"),
        (bolted_fault_ka, i_low, i_high, "bolted fault current", "kA"),
        (gap_mm, g_low, g_high, "conductor gap", "mm"),
    ]
    if working_distance_mm is not None:
        checks.append((working_distance_mm, 304.8, None, "working distance", "mm"))
    return check_range_bounds(tuple(checks), "2018", bus_name)


def _arcing_details_2018(
    voc_kv: float,
    bolted_fault_ka: float,
    gap_mm: float,
    electrode_configuration: str = "VCB",
) -> tuple[float, float, dict[float, float], float | None, float]:
    config = electrode_configuration.upper()
    if config not in CONFIGS:
        raise ValueError(
            f"Unknown electrode configuration: {electrode_configuration!r} (expected one of {CONFIGS})"
        )
    if voc_kv > 15.0 or _range_error_2018(voc_kv, bolted_fault_ka, gap_mm) is not None:
        return float(bolted_fault_ka), float(bolted_fault_ka), {}, None, 1.0
    ibf = float(bolted_fault_ka)
    var_cf = variation_factor(config, voc_kv)
    reduction = 1.0 - 0.5 * var_cf
    if voc_kv <= 0.6:
        i600 = intermediate_arcing_current(config, 0.6, ibf, gap_mm)
        inner = (1.0 / i600**2) - (0.6**2 - voc_kv**2) / (0.6**2 * ibf**2)
        iarc = 1.0 / math.sqrt((0.6 / voc_kv) ** 2 * inner)
        iarc_min = iarc * reduction
        return iarc, iarc_min, {0.6: i600}, var_cf, reduction
    anchors = {a: intermediate_arcing_current(config, a, ibf, gap_mm) for a in ANCHORS_KV}
    iarc = interpolate_anchors(anchors[0.6], anchors[2.7], anchors[14.3], voc_kv)
    iarc_min = interpolate_anchors(
        anchors[0.6] * reduction, anchors[2.7] * reduction, anchors[14.3] * reduction, voc_kv
    )
    return iarc, iarc_min, anchors, var_cf, reduction


def arcing_currents_2018(
    voc_kv: float,
    bolted_fault_ka: float,
    gap_mm: float,
    electrode_configuration: str = "VCB",
) -> tuple[float, float]:
    """Unrounded (Iarc, Iarc_min) in kA for IEEE 1584-2018.

    Above 15 kV or outside the 2018 model range, returns ``(Ib, Ib)``.
    ``arc_flash_study`` uses it above 15 kV for relay timing and leaves busbars
    outside the model range out; ``arc_flash_2018`` returns the range error for
    them without any energy.
    """
    iarc, iarc_min, *_ = _arcing_details_2018(
        voc_kv, bolted_fault_ka, gap_mm, electrode_configuration
    )
    return iarc, iarc_min


def arc_flash_2018(
    *,
    voc_kv: float,
    bolted_fault_ka: float,
    gap_mm: float,
    working_distance_mm: float,
    electrode_configuration: str = "VCB",
    enclosure_mm: tuple[float, float, float] = (508.0, 508.0, 508.0),
    clearing_time_s: float = 0.2,
    clearing_time_min_s: float | None = None,
    bus_name: str | None = None,
) -> dict[str, Any]:
    """Full IEEE 1584-2018 calculation for one three-phase fault location.

    Both the average arcing current and the reduced (variation) arcing
    current are evaluated at their own clearing times; the reported incident
    energy and boundary are the higher of the two cases (clause 4.5).
    Above 15 kV the Lee method is returned, flagged in ``method``. Inputs
    outside the 2018 model range return a dict with ``error`` and no energy,
    boundary, arcing current, PPE category, or ``governing_case`` key.
    """
    config = electrode_configuration.upper()
    if config not in CONFIGS:
        raise ValueError(
            f"Unknown electrode configuration: {electrode_configuration!r} (expected one of {CONFIGS})"
        )
    if voc_kv > 15.0:
        t_s = clearing_time_s
        energy_j, afb_mm = lee_energy_and_boundary(voc_kv, bolted_fault_ka, t_s, working_distance_mm)
        return {
            "method": "Lee (above 15 kV; IEEE 1584-2018 model not valid)",
            "edition": "2018",
            "electrode_configuration": config,
            "voc_kv": voc_kv,
            "bolted_fault_ka": bolted_fault_ka,
            "arcing_current_ka": bolted_fault_ka,
            "reduced_arcing_current_ka": bolted_fault_ka,
            "variation_factor": None,
            "enclosure_correction_factor": 1.0,
            "enclosure_type": "open_air",
            "incident_energy_cal_cm2": round(energy_j / 4.184, 3),
            "incident_energy_j_cm2": round(energy_j, 3),
            "arc_flash_boundary_mm": round(afb_mm, 1),
            "ppe_category": ppe_category(energy_j / 4.184),
            "governing_case": "average",
            "warnings": ["Voc above 15 kV: Lee method used; results are conservative screening values."],
        }

    range_error = _range_error_2018(
        voc_kv, bolted_fault_ka, gap_mm, working_distance_mm, bus_name=bus_name
    )
    if range_error is not None:
        return {
            "error": range_error,
            "method": "IEEE 1584-2018 empirical model",
            "edition": "2018",
            "electrode_configuration": config,
            "voc_kv": voc_kv,
            "bolted_fault_ka": bolted_fault_ka,
            "gap_mm": gap_mm,
            "working_distance_mm": working_distance_mm,
            "warnings": [],
        }

    iarc, iarc_min, intermediates, var_cf, reduction = _arcing_details_2018(
        voc_kv, bolted_fault_ka, gap_mm, config
    )
    warnings: list[str] = []

    ibf = bolted_fault_ka
    cf, box_type, ees = enclosure_correction_factor(config, voc_kv, enclosure_mm)
    t_ms = clearing_time_s * 1000.0
    t_min_ms = (clearing_time_min_s if clearing_time_min_s is not None else clearing_time_s) * 1000.0

    if voc_kv <= 0.6:
        i600 = intermediates[0.6]
        x, k12 = _energy_x(config, 0.6, ibf_ka=ibf, gap_mm=gap_mm, iarc_anchor_ka=i600, iarc_final_ka=iarc, cf=cf)
        energy, afb = _energy_and_boundary(x, k12, t_ms, working_distance_mm)
        x_min, _ = _energy_x(config, 0.6, ibf_ka=ibf, gap_mm=gap_mm, iarc_anchor_ka=i600, iarc_final_ka=iarc_min, cf=cf)
        energy_min, afb_min = _energy_and_boundary(x_min, k12, t_min_ms, working_distance_mm)
    else:
        anchors = intermediates
        reduced = {a: v * reduction for a, v in anchors.items()}
        energies, boundaries, energies_min, boundaries_min = [], [], [], []
        for anchor in ANCHORS_KV:
            x_a, k12_a = _energy_x(config, anchor, ibf_ka=ibf, gap_mm=gap_mm, iarc_anchor_ka=anchors[anchor], iarc_final_ka=anchors[anchor], cf=cf)
            e_a, afb_a = _energy_and_boundary(x_a, k12_a, t_ms, working_distance_mm)
            energies.append(e_a)
            boundaries.append(afb_a)
            x_m, _ = _energy_x(config, anchor, ibf_ka=ibf, gap_mm=gap_mm, iarc_anchor_ka=reduced[anchor], iarc_final_ka=reduced[anchor], cf=cf)
            e_m, afb_m = _energy_and_boundary(x_m, k12_a, t_min_ms, working_distance_mm)
            energies_min.append(e_m)
            boundaries_min.append(afb_m)
        energy = interpolate_anchors(*energies, voc_kv)
        afb = interpolate_anchors(*boundaries, voc_kv)
        energy_min = interpolate_anchors(*energies_min, voc_kv)
        afb_min = interpolate_anchors(*boundaries_min, voc_kv)

    governing = "average" if energy >= energy_min else "reduced"
    final_energy = max(energy, energy_min)
    final_afb = max(afb, afb_min)
    return {
        "method": "IEEE 1584-2018 empirical model",
        "edition": "2018",
        "electrode_configuration": config,
        "voc_kv": voc_kv,
        "bolted_fault_ka": bolted_fault_ka,
        "gap_mm": gap_mm,
        "working_distance_mm": working_distance_mm,
        "arcing_current_ka": round(iarc, 3),
        "reduced_arcing_current_ka": round(iarc_min, 3),
        "intermediate_arcing_currents_ka": {str(k): round(v, 3) for k, v in intermediates.items()},
        "variation_factor": round(var_cf, 4),
        "enclosure_correction_factor": round(cf, 4),
        "enclosure_type": box_type,
        "equivalent_enclosure_size_in": round(ees, 3),
        "clearing_time_s": clearing_time_s,
        "clearing_time_min_s": clearing_time_min_s if clearing_time_min_s is not None else clearing_time_s,
        "incident_energy_cal_cm2": round(final_energy, 3),
        "incident_energy_j_cm2": round(final_energy * 4.184, 3),
        "incident_energy_average_cal_cm2": round(energy, 3),
        "incident_energy_reduced_cal_cm2": round(energy_min, 3),
        "arc_flash_boundary_mm": round(final_afb, 1),
        "arc_flash_boundary_average_mm": round(afb, 1),
        "arc_flash_boundary_reduced_mm": round(afb_min, 1),
        "ppe_category": ppe_category(final_energy),
        "governing_case": governing,
        "warnings": warnings,
    }
