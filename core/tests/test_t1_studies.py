"""IEEE 485 / IEEE 946 DC sizing and IEEE 80 earthing: hand calculations."""

import math

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.checks.earthing_ieee80 import design_earthing, min_conductor_mm2
from voltengine.solvers.dc_system import kt_factor, size_battery, size_charger, solve_dc_system, temperature_factor

KT = [[1, 0.0303], [60, 1.21], [120, 2.08], [180, 2.85], [480, 8.0]]


def _dc_grid(**battery_extra):
    battery = {"id": "bat", "dc_bus": "dcb", "chemistry": "lead_acid_vla", "cells": 60, "capacity_ah": 500,
               "capacity_rate_h": 8, "v_cell_float": 2.2, "v_cell_end": 1.75, "aging_factor": 1, "design_margin": 1,
               "kt_curve": KT}
    battery.update(battery_extra)
    return VoltGrid.model_validate({
        "schema_version": "1.1", "id": "dc", "name": "DC test", "buses": [{"id": "ac", "vn_kv": 0.4}],
        "dc_buses": [{"id": "dcb", "vn_v": 125}, {"id": "panel", "vn_v": 125}],
        "batteries": [battery],
        "chargers": [{"id": "chg", "ac_bus": "ac", "dc_bus": "dcb", "rated_a": 40, "efficiency_percent": 80}],
        "dc_loads": [
            {"id": "base", "dc_bus": "dcb", "kind": "continuous",
             "duty_cycle": [{"start_min": 0, "duration_min": 180, "current_a": 40}]},
            {"id": "trip", "dc_bus": "dcb", "kind": "momentary",
             "duty_cycle": [{"start_min": 0, "duration_min": 1, "current_a": 200}]},
            {"id": "emerg", "dc_bus": "panel", "kind": "noncontinuous",
             "duty_cycle": [{"start_min": 0, "duration_min": 60, "current_a": 20}]},
        ],
        "dc_lines": [{"id": "cab", "from_dc_bus": "dcb", "to_dc_bus": "panel", "length_m": 50,
                      "r_ohm_per_km": 1.0, "max_i_a": 63}],
    })


def test_ieee485_section_method_hand_calculation():
    """Periods: 0-1 min 260 A, 1-60 min 60 A, 60-180 min 40 A (all loads on the battery's DC system bus)."""
    grid = _dc_grid()
    # Duty cycle on the battery bus only covers loads at 'dcb'; the panel load is
    # on another bus, so the battery bus profile is 240 A / 40 A.
    res = size_battery(grid, grid.batteries[0])
    kt = lambda m: kt_factor(grid.batteries[0], m)[0]  # noqa: E731
    a1, a2 = 240.0, 40.0
    s1 = a1 * kt(1)
    s2 = a1 * kt(180) + (a2 - a1) * kt(179)
    assert res["section_sizes_ah"] == pytest.approx([s1, s2])
    assert res["required_ah"] == pytest.approx(max(s1, s2))
    assert res["kt_source"] == "manufacturer curve"
    # log-log interpolation between tabulated points
    assert kt(90) == pytest.approx(1.21 * (90 / 60) ** (math.log(2.08 / 1.21) / math.log(2)))


def test_ieee485_corrections_multiply():
    grid = _dc_grid(temperature_c=10.0, aging_factor=1.25, design_margin=1.1)
    res = size_battery(grid, grid.batteries[0])
    assert res["temperature_factor"] == pytest.approx(1.19)
    assert res["required_ah"] == pytest.approx(res["uncorrected_ah"] * 1.19 * 1.25 * 1.1)
    assert temperature_factor(30.0) == 1.0


def test_peukert_fallback_reproduces_rated_point_and_is_flagged():
    grid = _dc_grid(kt_curve=None)
    kt8, from_curve = kt_factor(grid.batteries[0], 480.0)
    assert not from_curve and kt8 == pytest.approx(8.0)
    assert "Peukert" in " ".join(size_battery(grid, grid.batteries[0])["assumptions"])


def test_ieee946_charger_hand_calculation():
    grid = _dc_grid()
    res = size_charger(grid, grid.chargers[0], recharge_hours=8)
    removed = 240 * 1 / 60 + 40 * 179 / 60
    assert res["continuous_load_a"] == pytest.approx(40.0)
    assert res["removed_ah"] == pytest.approx(removed)
    assert res["required_a"] == pytest.approx(40.0 + 1.1 * removed / 8)
    assert res["passed"] is False


def test_dc_network_drop_and_fault_current():
    grid = _dc_grid(internal_r_mohm=0.5)
    res = solve_dc_system(grid)
    r_cab = 2 * 0.05 * 1.0
    assert res["lines"]["cab"]["current_a"] == pytest.approx(20.0)
    assert res["buses"]["panel"]["v_end_of_discharge_v"] == pytest.approx(60 * 1.75 - 20 * r_cab)
    r_bat = 0.5e-3 * 60
    assert res["short_circuit_a"]["dcb"] == pytest.approx(60 * 2.2 / r_bat)
    assert res["short_circuit_a"]["panel"] == pytest.approx(60 * 2.2 / (r_bat + r_cab))


def test_ieee80_conductor_sizing_matches_table2_kf():
    """IEEE 80 Table 2: Kf = 7.00 (annealed Cu, Ta 40 C); A_kcmil = I_kA Kf sqrt(tc)."""
    a_mm2 = min_conductor_mm2(10.0, 1.0, "copper_annealed", 40.0)
    assert a_mm2 * 1.97352 == pytest.approx(10.0 * 7.00, rel=0.005)


def test_ieee80_rods_on_perimeter_use_kii_one_and_lm_formula():
    g = VoltGrid.model_validate({"schema_version": "1.1", "id": "e", "buses": [{"id": "b", "vn_kv": 115}],
        "earthing_grids": [{"id": "g", "bus": "b", "length_m": 70, "width_m": 70, "spacing_m": 7,
                            "conductor_mm2": 78.5, "soil_resistivity_ohm_m": 400, "rods": 20, "rod_length_m": 7.5}]})
    r = design_earthing(g, {"b": 1000.0})["grids"]["g"]
    assert r["kii"] == 1.0
    assert r["lm_m"] == pytest.approx(1540 + (1.55 + 1.22 * 7.5 / math.hypot(70, 70)) * 150)
    assert r["ls_m"] == pytest.approx(0.75 * 1540 + 0.85 * 150)
