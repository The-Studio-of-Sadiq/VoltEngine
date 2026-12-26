"""Tests for the IEEE 1584-2002 arc-flash estimate (checks/arc_flash.py).

These are screening estimates of the 2002 closed-form model, not the
IEEE 1584-2018 revision declared by the pack (see module docstring).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from voltengine.cgm.models import Bus, ShortCircuitBusResult, StudyResults, VoltGrid
from voltengine.checks.arc_flash import (
    _distance_exponent,
    _energy_and_boundary_2002,
    arc_flash_at_buses,
    arc_flash_estimate,
    arcing_current_2002,
)
from voltengine.solvers.studies import run_short_circuit

EXAMPLES = Path(__file__).parents[2] / "examples"


def test_energy_increases_with_fault_current():
    low = arc_flash_estimate(0.48, 10.0, 0.1)
    high = arc_flash_estimate(0.48, 30.0, 0.1)
    assert high["incident_energy_cal_cm2"] > low["incident_energy_cal_cm2"]


def test_energy_increases_with_clearing_time():
    short = arc_flash_estimate(0.48, 20.0, 0.05)
    long = arc_flash_estimate(0.48, 20.0, 0.2)
    assert long["incident_energy_cal_cm2"] == 4.0 * short["incident_energy_cal_cm2"]
    assert long["arc_duration_s"] == 0.2


def test_energy_decreases_with_distance():
    near = arc_flash_estimate(0.48, 20.0, 0.1, working_distance_mm=300.0)
    far = arc_flash_estimate(0.48, 20.0, 0.1, working_distance_mm=910.0)
    assert far["incident_energy_cal_cm2"] < near["incident_energy_cal_cm2"]


def test_boundary_self_consistency():
    row = arc_flash_estimate(0.48, 20.0, 0.1)
    boundary_mm = row["boundary_distance_m"] * 1000.0
    at_boundary = arc_flash_estimate(
        0.48, 20.0, 0.1, working_distance_mm=boundary_mm
    )
    energy = at_boundary["incident_energy_cal_cm2"]
    assert 1.2 * 0.95 <= energy <= 1.2 * 1.05, energy


def test_sanity_ballpark_480v_20ka_0_1s():
    # 480 V, Ik = 20 kA, t = 0.1 s, d = 455 mm, box, grounded: roughly the
    # 2-15 cal/cm^2 ballpark (actual printed; see module docstring for constants).
    row = arc_flash_estimate(0.48, 20.0, 0.1, electrode_config="box", grounded=True)
    print(f"\nsanity 480 V / 20 kA / 0.1 s / box / grounded: {row['incident_energy_cal_cm2']:.3f} cal/cm^2")
    assert 1.0 <= row["incident_energy_cal_cm2"] <= 15.0, row


def test_arc_flash_at_buses_factory():
    path = EXAMPLES / "factory_substation.volt.json"
    grid = VoltGrid.model_validate(json.loads(path.read_text(encoding="utf-8")))
    result = run_short_circuit(grid)
    assert result.converged, result.messages
    rows = arc_flash_at_buses(grid, result)
    ids = {row["bus_id"] for row in rows}
    assert "bus-04kv" in ids
    row04 = next(row for row in rows if row["bus_id"] == "bus-04kv")
    assert row04["incident_energy_cal_cm2"] > 0.0
    assert row04["boundary_distance_m"] > 0.0


def test_arc_flash_at_buses_missing_duty_excluded():
    grid = VoltGrid(
        id="g",
        buses=[Bus(id="b1", vn_kv=0.4), Bus(id="b2", vn_kv=0.4)],
    )
    sc = StudyResults(
        study="short_circuit",
        converged=True,
        solver="test",
        solver_version="0.0.1",
        short_circuit={"b1": ShortCircuitBusResult(ikss_ka=10.0)},
    )
    rows = arc_flash_at_buses(grid, sc)
    assert [row["bus_id"] for row in rows] == ["b1"]


def test_arc_flash_at_buses_clearing_times():
    grid = VoltGrid(id="g", buses=[Bus(id="b1", vn_kv=0.4)])
    sc = StudyResults(
        study="short_circuit",
        converged=True,
        solver="test",
        solver_version="0.0.1",
        short_circuit={"b1": ShortCircuitBusResult(ikss_ka=10.0)},
    )
    rows = arc_flash_at_buses(grid, sc, clearing_times={"b1": 0.5}, default_time_s=0.2)
    assert rows[0]["arc_duration_s"] == 0.5
    rows = arc_flash_at_buses(grid, sc, clearing_times={}, default_time_s=0.2)
    assert rows[0]["arc_duration_s"] == 0.2


def test_jim_phillips_480v_30ka_example():
    row = arc_flash_estimate(
        0.48,
        30.0,
        0.0167,
        working_distance_mm=457.2,
        electrode_config="box",
        grounded=True,
        gap_mm=25.0,
    )
    assert row["arcing_current_ka"] == pytest.approx(16.761, abs=0.002)
    assert row["incident_energy_cal_cm2"] == pytest.approx(0.969, rel=0.01)
    assert row["boundary_distance_m"] * 1000.0 == pytest.approx(401.0, rel=0.01)


def test_sel_4160v_ungrounded_example():
    row = arc_flash_estimate(
        4.16,
        24.7,
        0.77,
        working_distance_mm=910.0,
        electrode_config="box",
        grounded=False,
        gap_mm=102.0,
    )
    assert row["arcing_current_ka"] == pytest.approx(23.6, rel=0.005)
    assert row["incident_energy_cal_cm2"] * 4.184 == pytest.approx(120.0, rel=0.02)
    assert row["incident_energy_cal_cm2"] == pytest.approx(28.7, rel=0.02)
    assert row["boundary_distance_m"] == pytest.approx(23.867, rel=0.02)
    # Second case of the same paper: 20 kA cleared in 0.96 s gives more energy, 125 J/cm2.
    energy, _ = _energy_and_boundary_2002(20.0, -0.555, 0.0, 102.0, 1.0, 0.973, 910.0, 0.96)
    assert energy * 4.184 == pytest.approx(125.0, rel=0.02)


def test_distance_exponents():
    for v_kv in (0.48, 4.16, 11.0):
        assert _distance_exponent(v_kv, "open") == 2.0
    assert _distance_exponent(0.48, "box") == 1.641
    assert _distance_exponent(1.0, "box") == 1.641
    assert _distance_exponent(4.16, "box") == 0.973
    assert _distance_exponent(11.0, "box") == 0.973

    # Verify energy scaling matches (D1 / D2)^x for MV box (x=0.973) and open air (x=2.0).
    d1, d2 = 910.0, 455.0
    mv_box_d1 = arc_flash_estimate(4.16, 20.0, 0.2, working_distance_mm=d1, electrode_config="box")
    mv_box_d2 = arc_flash_estimate(4.16, 20.0, 0.2, working_distance_mm=d2, electrode_config="box")
    assert mv_box_d2["incident_energy_cal_cm2"] / mv_box_d1["incident_energy_cal_cm2"] == pytest.approx(
        (d1 / d2) ** 0.973, rel=1e-9
    )
    lv_open_d1 = arc_flash_estimate(0.48, 20.0, 0.2, working_distance_mm=d1, electrode_config="open")
    lv_open_d2 = arc_flash_estimate(0.48, 20.0, 0.2, working_distance_mm=d2, electrode_config="open")
    assert lv_open_d2["incident_energy_cal_cm2"] / lv_open_d1["incident_energy_cal_cm2"] == pytest.approx(
        (d1 / d2) ** 2.0, rel=1e-9
    )


def test_default_gap_distance_and_assumptions_per_class():
    lv = arc_flash_estimate(0.48, 20.0, 0.2)
    mv_low = arc_flash_estimate(4.16, 20.0, 0.2)
    mv_high = arc_flash_estimate(11.0, 20.0, 0.2)

    assert (lv["gap_mm"], lv["working_distance_mm"]) == (25.0, 455.0)
    assert (mv_low["gap_mm"], mv_low["working_distance_mm"]) == (102.0, 910.0)
    assert (mv_high["gap_mm"], mv_high["working_distance_mm"]) == (153.0, 910.0)

    lv_text = "\n".join(lv["assumptions"])
    assert "typical value" in lv_text
    assert "1.473" in lv_text
    assert "23 %" in lv_text

    entered = arc_flash_estimate(0.48, 20.0, 0.2, working_distance_mm=500.0, gap_mm=32.0)
    ent_text = "\n".join(entered["assumptions"])
    assert "G=32 mm (entered)" in ent_text
    assert "D=500 mm (entered)" in ent_text


def test_reduced_vs_average_governing_case():
    eq = arc_flash_estimate(0.48, 30.0, 0.1)
    assert eq["governing_case"] == "average"
    assert eq["arc_duration_s"] == 0.1
    assert eq["incident_energy_cal_cm2"] == eq["incident_energy_average_cal_cm2"]
    assert eq["incident_energy_average_cal_cm2"] > eq["incident_energy_reduced_cal_cm2"]
    assert eq["reduced_arcing_current_ka"] == pytest.approx(0.85 * eq["arcing_current_ka"], abs=0.002)

    red = arc_flash_estimate(0.48, 30.0, 0.05, clearing_time_min_s=0.2)
    assert red["governing_case"] == "reduced"
    assert red["arc_duration_s"] == 0.2
    assert red["incident_energy_cal_cm2"] == red["incident_energy_reduced_cal_cm2"]
    assert red["incident_energy_reduced_cal_cm2"] > red["incident_energy_average_cal_cm2"]

    with pytest.raises(ValueError, match="clearing_time_min_s"):
        arc_flash_estimate(0.48, 30.0, 0.1, clearing_time_min_s=0.0)

    # arc_flash_at_buses uses derived[0] for average and derived[-1] for reduced,
    # and takes relay metadata from the governing case's entry.
    grid = VoltGrid(id="g", buses=[Bus(id="b1", name="LV MCC", vn_kv=0.48)])
    sc = StudyResults(
        study="short_circuit",
        converged=True,
        solver="test",
        solver_version="0.0.1",
        short_circuit={"b1": ShortCircuitBusResult(ikss_ka=30.0)},
    )
    derived = {
        "b1": [
            {
                "time_s": 0.05,
                "source": "tcc",
                "exposure_limited": False,
                "relay_id": "R_AVG",
                "relay_time_s": 0.0,
                "relay_current_a": 16761.0,
            },
            {
                "time_s": 0.25,
                "source": "assumed",
                "exposure_limited": True,
                "relay_id": "R_RED",
                "relay_time_s": 0.20,
                "relay_current_a": 14247.0,
            },
        ]
    }
    rows = arc_flash_at_buses(grid, sc, derived=derived)
    row = rows[0]
    assert row["governing_case"] == "reduced"
    assert row["arc_duration_s"] == 0.25
    assert row["clearing_time_s"] == 0.25
    assert row["clearing_source"] == "assumed"
    assert row["exposure_limited"] is True
    assert row["protecting_relay"] == "R_RED"
    assert row["relay_operating_time_s"] == 0.20
    assert row["relay_current_a"] == 14247.0


def test_out_of_range_raises_and_skips_only_bad_busbar():
    with pytest.raises(ValueError, match="above the 106 kA limit"):
        arc_flash_estimate(11.0, 524.9, 0.2)
    with pytest.raises(ValueError, match="below the 0.7 kA limit"):
        arc_flash_estimate(11.0, 0.5, 0.2)
    with pytest.raises(ValueError, match="current of 0.04 kA is below"):
        arc_flash_estimate(11.0, 0.04, 0.2)
    with pytest.raises(ValueError, match="below the 208 V limit"):
        arc_flash_estimate(0.12, 10.0, 0.2)
    with pytest.raises(ValueError, match="below the 13 mm limit"):
        arc_flash_estimate(0.48, 10.0, 0.2, gap_mm=10.0)
    with pytest.raises(ValueError, match="above the 153 mm limit"):
        arc_flash_estimate(11.0, 10.0, 0.2, gap_mm=200.0)

    # Above 15 kV stays Lee, unchanged.
    lee = arc_flash_estimate(33.0, 200.0, 0.2)
    assert lee["model"].startswith("Lee")

    grid = VoltGrid(
        id="g",
        buses=[
            Bus(id="b1", name="Main 11 kV", vn_kv=11.0),
            Bus(id="b2", name="", vn_kv=0.12),
            Bus(id="b3", name="Sub 11 kV", vn_kv=11.0),
        ],
    )
    sc = StudyResults(
        study="short_circuit",
        converged=True,
        solver="test",
        solver_version="0.0.1",
        short_circuit={
            "b1": ShortCircuitBusResult(ikss_ka=524.86),
            "b2": ShortCircuitBusResult(ikss_ka=10.0),
            "b3": ShortCircuitBusResult(ikss_ka=15.7),
        },
    )
    rows = arc_flash_at_buses(grid, sc)
    by_id = {r["bus_id"]: r for r in rows}

    assert set(by_id["b1"]) == {"bus_id", "bus_name", "edition", "error"}
    assert by_id["b1"]["edition"] == "2002"
    assert by_id["b1"]["error"] == (
        "Main 11 kV: the bolted fault current of 524.9 kA is above the 106 kA "
        "limit of the IEEE 1584-2002 model, so no arc energy is given."
    )
    assert set(by_id["b2"]) == {"bus_id", "bus_name", "edition", "error"}
    assert by_id["b2"]["edition"] == "2002"
    assert by_id["b2"]["error"].startswith("b2: the voltage of 120 V is below the 208 V limit")
    assert by_id["b3"]["incident_energy_cal_cm2"] > 0.0
    assert by_id["b3"]["boundary_distance_m"] > 0.0


def test_relay_current_never_above_the_bolted_current_below_1_kv():
    """At 0.9 kV and 50 kA the equation gives 71.3 kA; a relay timed with that trips too early."""
    assert arcing_current_2002(0.9, 50.0) == pytest.approx((50.0, 42.5))
    row = arc_flash_estimate(0.9, 50.0, 0.2)
    assert row["arcing_current_ka"] == 50.0
    assert row["reduced_arcing_current_ka"] == 42.5
    # The energy is still that of the equation: 1.5 * 10**(-0.668 + 1.081*lg(71.307) + 0.0275) * (610/455)**1.641.
    assert row["incident_energy_cal_cm2"] == pytest.approx(55.9, abs=0.1)
    assert "above the bolted current of 50 kA" in row["assumptions"][-1]
    # 690 V and below is not affected.
    normal = arc_flash_estimate(0.69, 106.0, 0.2)
    assert normal["arcing_current_ka"] < 106.0
    assert not any("above the bolted current" in text for text in normal["assumptions"])
