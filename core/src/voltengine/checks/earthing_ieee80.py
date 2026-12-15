"""IEEE 80-2013 substation earthing (grounding) grid design for uniform soil.

Equations (IEEE Std 80-2013 clause numbers):

* Tolerable touch/step voltage, 50 or 70 kg body (Eq. 29/30, 32/33), with the
  surface-layer derating factor Cs (Eq. 27).
* Grid resistance by Sverak's formula (Eq. 52).
* Mesh voltage Em = rho Km Ki IG / LM (Eq. 85) with Km (Eq. 86), Kii (Eq. 87/88),
  Kh (Eq. 89), geometry factor n = na nb nc nd (Eq. 90-94), Ki = 0.644 + 0.148 n
  (Eq. 95) and LM (Eq. 96/97).
* Step voltage Es = rho Ks Ki IG / LS (Eq. 98/99/100).
* Decrement factor Df (Eq. 79) from the system X/R; IG = Df Sf 3I0 (Eq. 64).
* Minimum conductor size (Eq. 37) with the IEEE 80 Table 1 material constants.

Two-layer soil (EN 50522 Annex L / IEEE 81 soil model): when ``EarthingGrid``
carries ``soil_resistivity2_ohm_m`` (rho2) and ``soil_layer_depth_m`` (upper-layer
thickness d), the grid resistance uses the Sullivan-type equivalent resistivity
rho_eq = rho1 (1+K) / (1 + K exp(-(d+2h)/2h)) with reflection coefficient
K = (rho2-rho1)/(rho2+rho1) and burial depth h, while mesh/step voltages keep
rho1 (the layer the grid conductors sit in). Validated against the EPRI BEM
result of IEEE Std 80 Annex B.5 (see tests/test_earthing_two_layer.py).

Limits: rectangular grid with equal
spacing, rods credited by total length. Results are screening values that the
standard itself presents for preliminary design.
"""

from __future__ import annotations

import math
from typing import Any

from voltengine.cgm.models import EarthingGrid, VoltGrid

# IEEE 80-2013 Table 1: alpha_r (1/C at 20 C), K0 (C), fusing Tm (C), rho_r (micro-ohm cm),
# TCAP (J/(cm3 C)).
MATERIAL: dict[str, tuple[float, float, float, float, float]] = {
    "copper_annealed": (0.00393, 234.0, 1083.0, 1.72, 3.42),
    "copper_hard": (0.00381, 242.0, 1084.0, 1.78, 3.42),
    "copper_clad_steel_40": (0.00378, 245.0, 1084.0, 4.40, 3.85),
    "copper_clad_steel_30": (0.00378, 245.0, 1084.0, 5.86, 3.85),
    "aluminum": (0.00403, 228.0, 657.0, 2.86, 2.56),
    "steel_1020": (0.00160, 605.0, 1510.0, 15.90, 3.28),
    "stainless_clad_steel": (0.00160, 605.0, 1400.0, 17.50, 4.44),
    "zinc_coated_steel": (0.00320, 293.0, 419.0, 20.10, 3.93),
}
# Older names accepted by earlier drafts of the v1.1 schema.
MATERIAL["steel_clad"] = MATERIAL["copper_clad_steel_30"]
MATERIAL["copper_clad_steel"] = MATERIAL["copper_clad_steel_30"]

_H0_M = 1.0  # reference burial depth (m)


def reflection_coefficient(rho1: float, rho2: float) -> float:
    """Two-layer reflection factor K = (rho2 - rho1)/(rho2 + rho1), in (-1, 1)."""
    return (rho2 - rho1) / (rho2 + rho1)


def equivalent_resistivity(rho1: float, rho2: float, depth_m: float, burial_m: float) -> float:
    """Sullivan-type equivalent resistivity for a grid buried at ``burial_m``
    in the upper layer (thickness ``depth_m``) over a lower layer rho2.

    rho_eq = rho1 (1+K) / (1 + K exp(-(d+2h)/2h)). Limits: K -> 0 gives rho1;
    a thick upper layer tends to the harmonic mean rho1 (1+K) = 2 rho1 rho2/(rho1+rho2).
    """
    if rho1 <= 0 or rho2 <= 0 or depth_m <= 0 or burial_m < 0:
        raise ValueError("Equivalent resistivity needs rho1, rho2, layer depth > 0 and burial depth >= 0.")
    k = reflection_coefficient(rho1, rho2)
    if burial_m == 0:
        return rho1 * (1.0 + k)  # exp(-(d+2h)/2h) -> 0 as h -> 0+
    return rho1 * (1.0 + k) / (1.0 + k * math.exp(-(depth_m + 2.0 * burial_m) / (2.0 * burial_m)))


def wenner_apparent_resistivity(rho1: float, rho2: float, depth_m: float, spacing_m: float) -> float:
    """Exact two-layer Wenner apparent resistivity at electrode spacing a (m).

    rho_a = rho1 {1 + 4 sum_{n>=1} K^n [1/sqrt(1+(2nh/a)^2) - 1/sqrt(4+(2nh/a)^2)]}
    (Sunde image series; EN 50522 Annex L two-layer interpretation). Tends to
    rho1 as a -> 0 and rho2 as a -> infinity.
    """
    if rho1 <= 0 or rho2 <= 0 or depth_m <= 0 or spacing_m <= 0:
        raise ValueError("Wenner apparent resistivity needs rho1, rho2, depth and spacing > 0.")
    k = reflection_coefficient(rho1, rho2)
    total = 1.0
    kn = 1.0
    for n in range(1, 500):
        kn *= k
        t = 2.0 * n * depth_m / spacing_m
        term = 4.0 * kn * (1.0 / math.sqrt(1.0 + t * t) - 1.0 / math.sqrt(4.0 + t * t))
        total += term
        if abs(term) < 1e-12 * max(1.0, abs(total)):
            break
    return rho1 * total


def surface_layer_factor(rho: float, rho_s: float | None, h_s: float | None) -> float:
    """Cs, IEEE 80 Eq. 27 (1.0 without a surface layer)."""
    if not rho_s or not h_s:
        return 1.0
    return 1.0 - 0.09 * (1.0 - rho / rho_s) / (2.0 * h_s + 0.09)


def tolerable_voltages(rho: float, rho_s: float | None, h_s: float | None, t_s: float, body_kg: int) -> tuple[float, float, float]:
    """(E_touch, E_step, Cs) tolerable limits, IEEE 80 Eq. 29/30 and 32/33."""
    cs = surface_layer_factor(rho, rho_s, h_s)
    k = 0.116 if body_kg == 50 else 0.157
    rs = rho_s if rho_s and h_s else rho
    e_touch = (1000.0 + 1.5 * cs * rs) * k / math.sqrt(t_s)
    e_step = (1000.0 + 6.0 * cs * rs) * k / math.sqrt(t_s)
    return e_touch, e_step, cs


def decrement_factor(t_f: float, x_r: float | None, f_hz: float = 50.0) -> float:
    """Df, IEEE 80 Eq. 79; 1.0 without X/R."""
    if not x_r or x_r <= 0.0:
        return 1.0
    ta = x_r / (2.0 * math.pi * f_hz)
    return math.sqrt(1.0 + ta / t_f * (1.0 - math.exp(-2.0 * t_f / ta)))


def min_conductor_mm2(i_ka: float, t_c: float, material: str, ambient_c: float) -> float:
    """Minimum conductor cross-section, IEEE 80 Eq. 37 (I in kA, result in mm2)."""
    alpha, k0, tm, rho_r, tcap = MATERIAL.get(material, MATERIAL["copper_annealed"])
    denom = (tcap * 1e-4 / (t_c * alpha * rho_r)) * math.log((k0 + tm) / (k0 + ambient_c))
    return i_ka / math.sqrt(denom)


def _geometry(g: EarthingGrid) -> dict[str, float]:
    lx, ly = float(g.length_m), float(g.width_m)
    d_sp = float(g.spacing_m)
    # Conductors parallel to each side: one every spacing, both edges included.
    n_along_x = max(2, round(ly / d_sp) + 1)  # conductors running in x (length lx)
    n_along_y = max(2, round(lx / d_sp) + 1)
    lc = n_along_x * lx + n_along_y * ly
    lr = g.rods * float(g.rod_length_m)
    lp = 2.0 * (lx + ly)
    area = lx * ly
    na = 2.0 * lc / lp
    nb = math.sqrt(lp / (4.0 * math.sqrt(area)))
    nc = 1.0  # rectangular grid (Eq. 93 applies only to L-shaped grids)
    dm = math.hypot(lx, ly)
    nd = 1.0  # square/rectangular grids (Eq. 94 is for L-shaped)
    n = na * nb * nc * nd
    return {"lx": lx, "ly": ly, "D": d_sp, "lc": lc, "lr": lr, "lp": lp, "area": area, "n": n, "dm": dm}


def _design(g: EarthingGrid, i3i0_a: float, frequency_hz: float) -> dict[str, Any]:
    rho = float(g.soil_resistivity_ohm_m)  # rho1: layer containing the grid conductors
    two_layer = g.soil_resistivity2_ohm_m is not None and g.soil_layer_depth_m is not None
    rho_eq = (
        equivalent_resistivity(rho, float(g.soil_resistivity2_ohm_m or rho), float(g.soil_layer_depth_m or 0.0), float(g.burial_depth_m))
        if two_layer
        else rho
    )
    refl_k = reflection_coefficient(rho, float(g.soil_resistivity2_ohm_m)) if two_layer else None
    h = float(g.burial_depth_m)
    t = float(g.fault_duration_s)
    geo = _geometry(g)
    lc, lr, area, n, D = geo["lc"], geo["lr"], geo["area"], geo["n"], geo["D"]
    lt = lc + lr
    d = float(g.conductor_diameter_m) if g.conductor_diameter_m else math.sqrt(4.0 * g.conductor_mm2 * 1e-6 / math.pi)

    df = decrement_factor(t, g.x_r_ratio, frequency_hz)
    ig = df * float(g.split_factor) * i3i0_a

    rg = rho_eq * (1.0 / lt + 1.0 / math.sqrt(20.0 * area) * (1.0 + 1.0 / (1.0 + h * math.sqrt(20.0 / area))))
    e_touch, e_step, cs = tolerable_voltages(rho, g.surface_layer_ohm_m, g.surface_layer_m, t, g.body_weight_kg)

    rods_credited = g.rods > 0 and g.rod_length_m > 0 and g.rods_on_perimeter
    kii = 1.0 if rods_credited else 1.0 / (2.0 * n) ** (2.0 / n)
    kh = math.sqrt(1.0 + h / _H0_M)
    km = (1.0 / (2.0 * math.pi)) * (
        math.log(D**2 / (16.0 * h * d) + (D + 2.0 * h) ** 2 / (8.0 * D * d) - h / (4.0 * d))
        + kii / kh * math.log(8.0 / (math.pi * (2.0 * n - 1.0)))
    )
    ki = 0.644 + 0.148 * n
    if lr > 0 and rods_credited:
        lm = lc + (1.55 + 1.22 * (g.rod_length_m / math.sqrt(geo["lx"] ** 2 + geo["ly"] ** 2))) * lr
    else:
        lm = lc + lr
    em = rho * km * ki * ig / lm
    ks = (1.0 / math.pi) * (1.0 / (2.0 * h) + 1.0 / (D + h) + (1.0 / D) * (1.0 - 0.5 ** (n - 2.0)))
    ls = 0.75 * lc + 0.85 * lr
    es = rho * ks * ki * ig / ls

    a_min = min_conductor_mm2(df * i3i0_a / 1000.0, t, g.conductor_material, g.ambient_temp_c)
    gpr = ig * rg
    passed = em <= e_touch and es <= e_step and g.conductor_mm2 >= a_min
    return {
        "rg_ohm": rg,
        "gpr_v": gpr,
        "em_v": em,
        "es_v": es,
        "e_touch_tolerable_v": e_touch,
        "e_step_tolerable_v": e_step,
        "min_conductor_mm2": a_min,
        "conductor_mm2": float(g.conductor_mm2),
        "passed": passed,
        "gpr_below_touch_limit": gpr <= e_touch,
        "mesh_margin_v": e_touch - em,
        "step_margin_v": e_step - es,
        "conductor_margin_mm2": g.conductor_mm2 - a_min,
        "ig_a": ig,
        "df": df,
        "cs": cs,
        "n": n,
        "km": km,
        "kii": kii,
        "kh": kh,
        "ki": ki,
        "ks": ks,
        "lc_m": lc,
        "lm_m": lm,
        "ls_m": ls,
        "soil_model": "two-layer" if two_layer else "uniform",
        "rho_eq_ohm_m": rho_eq if two_layer else None,
        "reflection_k": refl_k,
        "assumptions": [
            "IEEE 80-2013 uniform-soil equations (Eq. 27-100); rectangular equally spaced grid",
            f"conductor diameter d = {d * 1000:.2f} mm"
            + ("" if g.conductor_diameter_m else " (solid round from conductor_mm2)"),
            "Df = 1 (no X/R given)" if not g.x_r_ratio else f"Df = {df:.3f} from X/R {g.x_r_ratio:g}",
            f"conductor sized for Df*3I0 with Ta = {g.ambient_temp_c:g} C ({g.conductor_material})",
            (
                f"two-layer soil: rho1 = {rho:g} ohm·m to d = {float(g.soil_layer_depth_m or 0):g} m over "
                f"rho2 = {float(g.soil_resistivity2_ohm_m or 0):g} ohm·m; K = {refl_k:.3f}, "
                f"rho_eq = {rho_eq:.1f} ohm·m for grid resistance (Sullivan-type form), rho1 for mesh/step voltages"
                if two_layer
                else "uniform soil (single-layer resistivity)"
            ),
        ],
    }


def design_earthing(grid: VoltGrid, fault_currents_a: dict[str, float] | None = None) -> dict:
    """Design check for each EarthingGrid.

    ``fault_currents_a`` maps AC bus id to 3I0 in A. A bus without one gets the
    IEC 60909 single-line-to-earth Ik'' (= 3I0) from VoltEngine's own study.
    """
    currents = fault_currents_a or {}
    results: dict[str, Any] = {}
    sc = None
    for eg in grid.earthing_grids:
        if eg.bus in currents:
            i3i0 = float(currents[eg.bus])
            source = "supplied"
        else:
            if sc is None:
                from voltengine.solvers.studies import run_short_circuit

                sc = run_short_circuit(grid, fault="1ph")
            row = sc.short_circuit.get(eg.bus)
            if row is None:
                raise ValueError(f"No 1ph short-circuit current for bus {eg.bus}; supply fault_currents_a[bus].")
            i3i0 = float(row.ikss_ka) * 1000.0
            source = "IEC 60909 1ph Ik'' (max)"
        res = _design(eg, i3i0, float(grid.frequency_hz or 50.0))
        res["i3i0_a"] = i3i0
        res["i3i0_source"] = source
        results[eg.id] = res
    return {"grids": results}
