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
    row = arc_flash_estimate(0.9, 50.0, 0.2, grounded=True)
    assert row["arcing_current_ka"] == 50.0
    assert row["reduced_arcing_current_ka"] == 42.5
    # The energy is still that of the equation: 1.5 * 10**(-0.668 + 1.081*lg(71.307) + 0.0275) * (610/455)**1.641.
    assert row["incident_energy_cal_cm2"] == pytest.approx(55.9, abs=0.1)
    assert "above the bolted current of 50 kA" in row["assumptions"][-1]
    # 690 V and below is not affected.
    normal = arc_flash_estimate(0.69, 106.0, 0.2)
    assert normal["arcing_current_ka"] < 106.0
    assert not any("above the bolted current" in text for text in normal["assumptions"])


def test_equipment_type_table_normalisation_and_lee():
    from voltengine.checks.arc_flash_study import arc_flash_study

    # Normalisation: strip, lower, spaces and hyphens -> underscores
    norm = arc_flash_estimate(0.48, 20.0, 0.1, equipment_type=" Open-Air ")
    assert norm["equipment_type"] == "open_air"
    assert norm["electrode_config"] == "open"

    expected = {
        (0.48, "open_air"): (25.0, 455.0, "open"),
        (0.48, "switchgear"): (32.0, 610.0, "box"),
        (0.48, "panel"): (25.0, 455.0, "box"),
        (0.48, "cable"): (13.0, 455.0, "box"),
        (4.16, "open_air"): (102.0, 910.0, "open"),
        (4.16, "switchgear"): (102.0, 910.0, "box"),
        (4.16, "panel"): (102.0, 910.0, "box"),
        (4.16, "cable"): (13.0, 455.0, "box"),
        (11.0, "open_air"): (153.0, 910.0, "open"),
        (11.0, "switchgear"): (153.0, 910.0, "box"),
        (11.0, "panel"): (153.0, 910.0, "box"),
        (11.0, "cable"): (13.0, 455.0, "box"),
    }
    for (v_kv, eq_type), (gap, dist, cfg) in expected.items():
        res = arc_flash_estimate(v_kv, 20.0, 0.2, equipment_type=eq_type)
        assert res["equipment_type"] == eq_type
        assert res["gap_mm"] == gap
        assert res["working_distance_mm"] == dist
        assert res["electrode_config"] == cfg
        if eq_type == "panel" and v_kv > 1.0:
            assert any("no panel entry above 1 kV" in a for a in res["assumptions"])

    # Cable respects electrode_config="open" when given; default is "box" (higher energy)
    cable_box = arc_flash_estimate(0.48, 20.0, 0.2, equipment_type="cable")
    cable_open = arc_flash_estimate(0.48, 20.0, 0.2, equipment_type="cable", electrode_config="open")
    assert cable_open["electrode_config"] == "open"
    assert cable_box["incident_energy_cal_cm2"] > cable_open["incident_energy_cal_cm2"]

    # Entered gap/working_distance win over table
    custom = arc_flash_estimate(0.48, 20.0, 0.2, equipment_type="switchgear", gap_mm=20.0, working_distance_mm=500.0)
    assert (custom["gap_mm"], custom["working_distance_mm"]) == (20.0, 500.0)

    # Above 15 kV (Lee): type changes nothing except default distance stays 910 mm
    lee_cable = arc_flash_estimate(33.0, 20.0, 0.2, equipment_type="cable")
    lee_none = arc_flash_estimate(33.0, 20.0, 0.2)
    assert lee_cable["equipment_type"] == "cable"
    assert lee_none["equipment_type"] is None
    assert lee_cable["working_distance_mm"] == 910.0
    assert lee_cable["incident_energy_cal_cm2"] == pytest.approx(lee_none["incident_energy_cal_cm2"])

    # Box without a type includes comparison against other types
    lv_box = arc_flash_estimate(0.48, 20.0, 0.2)
    assert lv_box["equipment_type"] is None
    lv_note = next(a for a in lv_box["assumptions"] if a.startswith("equipment type not entered:"))
    assert "low voltage switchgear" in lv_note and "cable" in lv_note and "1.473" in lv_note

    mv_box = arc_flash_estimate(4.16, 20.0, 0.2)
    mv_note = next(a for a in mv_box["assumptions"] if a.startswith("equipment type not entered:"))
    assert "switchgear" in mv_note and "cable" in mv_note

    # Edition 2018 validates type and adds message at the end without changing results
    grid = VoltGrid.model_validate(
        {
            "id": "g",
            "sn_mva": 100.0,
            "buses": [{"id": "b1", "name": "LV", "vn_kv": 0.48}],
            "external_grids": [{"id": "eg", "bus": "b1", "s_sc_max_mva": 20.0, "rx_max": 0.1}],
        }
    )
    res_2018_plain = arc_flash_study(grid, {"edition": "2018"})
    res_2018_typed = arc_flash_study(grid, {"edition": "2018", "equipment_type": "switchgear"})
    assert res_2018_typed["rows"] == res_2018_plain["rows"]
    assert "2018 edition does not use the equipment type" in res_2018_typed["messages"][-1]


def test_lv_box_envelope_exponent_both_sides_of_610mm():
    # D <= 610 uses 1.641; D > 610 uses 1.473
    e_455 = arc_flash_estimate(0.48, 20.0, 0.1, working_distance_mm=455.0)
    e_610 = arc_flash_estimate(0.48, 20.0, 0.1, working_distance_mm=610.0)
    e_900 = arc_flash_estimate(0.48, 20.0, 0.1, working_distance_mm=900.0)
    assert e_455["incident_energy_cal_cm2"] / e_610["incident_energy_cal_cm2"] == pytest.approx(
        (610.0 / 455.0) ** 1.641, rel=1e-9
    )
    assert e_900["incident_energy_cal_cm2"] / e_610["incident_energy_cal_cm2"] == pytest.approx(
        (610.0 / 900.0) ** 1.473, rel=1e-9
    )

    # Boundary > 610 mm is longer than panel alone (uses 1.473) and is self-consistent
    panel = arc_flash_estimate(0.48, 20.0, 0.1, equipment_type="panel")
    assert e_455["boundary_distance_m"] > panel["boundary_distance_m"]
    at_long = arc_flash_estimate(0.48, 20.0, 0.1, working_distance_mm=e_455["boundary_distance_m"] * 1000.0)
    assert at_long["incident_energy_cal_cm2"] == pytest.approx(1.2, rel=1e-9)

    # Boundary <= 610 mm uses 1.641 and is also self-consistent
    short = arc_flash_estimate(0.48, 20.0, 0.01)
    assert short["boundary_distance_m"] * 1000.0 < 610.0
    at_short = arc_flash_estimate(0.48, 20.0, 0.01, working_distance_mm=short["boundary_distance_m"] * 1000.0)
    assert at_short["incident_energy_cal_cm2"] == pytest.approx(1.2, rel=1e-9)


def test_equipment_type_changes_arcing_current_for_relay_times():
    from voltengine.checks.arc_flash_study import arc_flash_study

    s_sc = math.sqrt(3.0) * 0.48 * 25.0
    grid = VoltGrid.model_validate(
        {
            "id": "g",
            "sn_mva": 100.0,
            "buses": [{"id": "b", "name": "LV", "vn_kv": 0.48}],
            "external_grids": [{"id": "eg", "bus": "b", "s_sc_max_mva": s_sc, "rx_max": 0.1}],
            "relays": [
                {
                    "id": "R1",
                    "bus": "b",
                    "element": "eg",
                    "curve": "iec_standard_inverse",
                    "pickup_a": 1000.0,
                    "tms": 0.5,
                }
            ],
        }
    )
    panel = arc_flash_study(grid, {"edition": "2002", "clearing_from_tcc": True, "equipment_type": "panel"})["rows"][0]
    swgr = arc_flash_study(grid, {"edition": "2002", "clearing_from_tcc": True, "equipment_type": "switchgear"})["rows"][0]
    open_air = arc_flash_study(grid, {"edition": "2002", "clearing_from_tcc": True, "equipment_type": "open_air"})["rows"][0]
    assert panel["arcing_current_ka"] != swgr["arcing_current_ka"]
    assert swgr["arcing_current_ka"] != open_air["arcing_current_ka"]
    assert panel["relay_operating_time_s"] != swgr["relay_operating_time_s"]
    assert swgr["relay_operating_time_s"] != open_air["relay_operating_time_s"]


def test_per_bus_equipment_type_and_conflicts_and_bad_values():
    from voltengine.checks.arc_flash_study import arc_flash_study

    grid = VoltGrid.model_validate(
        {
            "id": "g",
            "sn_mva": 100.0,
            "buses": [
                {"id": "b1", "name": "Swgr", "vn_kv": 0.48},
                {"id": "b2", "name": "Open", "vn_kv": 0.48},
            ],
            "external_grids": [
                {"id": "eg1", "bus": "b1", "s_sc_max_mva": 20.0, "rx_max": 0.1},
                {"id": "eg2", "bus": "b2", "s_sc_max_mva": 20.0, "rx_max": 0.1},
            ],
        }
    )
    # Per-bus type wins over study type and electrode_config, and unknown bus id gives a message
    res = arc_flash_study(
        grid,
        {
            "equipment_type": "switchgear",
            "equipment_types": {"b2": "open_air", "missing_bus": "cable"},
        },
    )
    rows = {r["bus_id"]: r for r in res["rows"]}
    assert rows["b1"]["equipment_type"] == "switchgear"
    assert rows["b1"]["electrode_config"] == "box"
    assert rows["b2"]["equipment_type"] == "open_air"
    assert rows["b2"]["electrode_config"] == "open"
    assert any("not in the project: missing_bus" in m for m in res["messages"])

    # Per-bus open_air overrides study-wide electrode_config="box" without raising
    res2 = arc_flash_study(grid, {"electrode_config": "box", "equipment_types": {"b2": "open_air"}})
    rows2 = {r["bus_id"]: r for r in res2["rows"]}
    assert rows2["b2"]["electrode_config"] == "open"

    # Study-wide conflicts and bad values raise ValueError
    with pytest.raises(ValueError, match="open_air"):
        arc_flash_estimate(0.48, 20.0, 0.1, equipment_type="open_air", electrode_config="box")
    with pytest.raises(ValueError, match="switchgear"):
        arc_flash_estimate(0.48, 20.0, 0.1, equipment_type="switchgear", electrode_config="open")
    with pytest.raises(ValueError, match="panel"):
        arc_flash_study(grid, {"equipment_type": "panel", "electrode_config": "open"})
    with pytest.raises(ValueError, match="open_air, switchgear, panel, cable"):
        arc_flash_study(grid, {"equipment_type": "transformer"})
    with pytest.raises(ValueError, match="grounded must be a boolean"):
        arc_flash_study(grid, {"grounded": "false"})
    with pytest.raises(ValueError, match="grounded must be a boolean"):
        arc_flash_estimate(0.48, 20.0, 0.1, grounded=1)  # type: ignore[arg-type]


def test_system_grounding_and_caller_override():
    from voltengine.checks.arc_flash import system_grounding
    from voltengine.checks.arc_flash_study import arc_flash_study

    # Unknown grounded=None in arc_flash_estimate calculates as ungrounded
    unk = arc_flash_estimate(0.48, 20.0, 0.1)
    ungr = arc_flash_estimate(0.48, 20.0, 0.1, grounded=False)
    assert unk["grounded"] is False
    assert unk["incident_energy_cal_cm2"] == pytest.approx(ungr["incident_energy_cal_cm2"])
    assert any("not known" in a for a in unk["assumptions"])

    # Dyn11 vs YNd11 vs step-down transformer that does not supply the zone
    g_trafo = VoltGrid.model_validate(
        {
            "id": "gt",
            "sn_mva": 100.0,
            "buses": [
                {"id": "hv", "name": "HV", "vn_kv": 11.0},
                {"id": "lv_dyn", "name": "LV Dyn", "vn_kv": 0.4},
                {"id": "lv_ynd", "name": "LV YNd", "vn_kv": 0.4},
                {"id": "hv_src", "name": "HV Src", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "eg", "bus": "hv", "name": "Utility", "s_sc_max_mva": 250.0, "rx_max": 0.1},
                {"id": "eg_src", "bus": "hv_src", "name": "Src", "s_sc_max_mva": 250.0, "rx_max": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1},
            ],
            "transformers": [
                {
                    "id": "T1",
                    "name": "T1",
                    "hv_bus": "hv",
                    "lv_bus": "lv_dyn",
                    "sn_mva": 1.0,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_percent": 6.0,
                    "vkr_percent": 1.0,
                    "vector_group": "Dyn11",
                },
                {
                    "id": "T2",
                    "name": "T2",
                    "hv_bus": "hv",
                    "lv_bus": "lv_ynd",
                    "sn_mva": 1.0,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_percent": 6.0,
                    "vkr_percent": 1.0,
                    "vector_group": "YNd11",
                },
                {
                    "id": "T_ASSUMED",
                    "hv_bus": "hv_src",
                    "lv_bus": "lv_ynd",
                    "in_service": False,
                    "sn_mva": 1.0,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_percent": 6.0,
                    "vkr_percent": 1.0,
                    "vector_group": "Dyn11",
                },
            ],
        }
    )
    sg = system_grounding(g_trafo)
    # hv has Utility with unentered earthing, and T2 (YNd11) does NOT supply hv -> hv is ungrounded!
    assert sg["hv"][0] is False
    assert "earthing of grid Utility is not entered" in sg["hv"][1]
    assert sg["lv_dyn"][0] is True
    assert "Transformer T1 (Dyn11) earths the neutral" in sg["lv_dyn"][1]
    assert sg["lv_ynd"][0] is False
    assert "Transformer T2 has no earthed neutral on this side (YNd11)" in sg["lv_ynd"][1]
    assert sg["hv_src"][0] is True

    # Step-down YNd11 transformer where LV is passive: HV must NOT be grounded by YNd11
    g_stepdown = VoltGrid.model_validate(
        {
            "id": "gsd",
            "sn_mva": 100.0,
            "buses": [{"id": "hv", "vn_kv": 11.0}, {"id": "lv", "vn_kv": 0.4}],
            "external_grids": [{"id": "eg", "bus": "hv", "s_sc_max_mva": 250.0, "rx_max": 0.1}],
            "transformers": [
                {
                    "id": "T_SD",
                    "hv_bus": "hv",
                    "lv_bus": "lv",
                    "sn_mva": 1.0,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_percent": 6.0,
                    "vkr_percent": 1.0,
                    "vector_group": "YNd11",
                }
            ],
        }
    )
    assert system_grounding(g_stepdown)["hv"][0] is False

    # Assumed vector group -> unknown / ungrounded
    g_assumed = g_trafo.model_copy(
        update={
            "transformers": [
                g_trafo.transformers[0].model_copy(update={"tags": {"vector_group_assumed": "Dyn11"}}),
            ]
        }
    )
    assert system_grounding(g_assumed)["lv_dyn"][0] is False
    assert "assumed" in system_grounding(g_assumed)["lv_dyn"][1]

    # Generators: isolated, solid, impedance
    for earthing, exp_g, frag in (
        ("solid", True, "solidly earthed"),
        ("isolated", False, "isolated"),
        ("impedance", False, "impedance"),
    ):
        g_gen = VoltGrid.model_validate(
            {
                "id": "gg",
                "sn_mva": 100.0,
                "buses": [{"id": "b", "vn_kv": 11.0}],
                "generators": [
                    {
                        "id": "G1",
                        "bus": "b",
                        "p_mw": 5.0,
                        "sn_mva": 10.0,
                        "vn_kv": 11.0,
                        "xdss_pu": 0.15,
                        "neutral_earthing": earthing,
                    }
                ],
            }
        )
        res_g, reason = system_grounding(g_gen)["b"]
        assert res_g is exp_g
        assert frag in reason

    # External grid entered vs outside limits
    g_grid = VoltGrid.model_validate(
        {
            "id": "ge",
            "sn_mva": 100.0,
            "buses": [{"id": "b1", "vn_kv": 11.0}, {"id": "b2", "vn_kv": 11.0}],
            "external_grids": [
                {"id": "eg1", "bus": "b1", "s_sc_max_mva": 250.0, "rx_max": 0.1, "x0x_max": 2.0, "r0x0_max": 0.4},
                {"id": "eg2", "bus": "b2", "s_sc_max_mva": 250.0, "rx_max": 0.1, "x0x_max": 4.0, "r0x0_max": 0.2},
            ],
        }
    )
    sg_grid = system_grounding(g_grid)
    assert sg_grid["b1"][0] is True
    assert sg_grid["b2"][0] is False

    # Caller override in arc_flash_study
    res_auto = arc_flash_study(g_grid, {"edition": "2002"})
    auto_rows = {r["bus_id"]: r for r in res_auto["rows"]}
    assert auto_rows["b1"]["grounded"] is True
    assert auto_rows["b2"]["grounded"] is False
    assert any(a.startswith("system grounding:") for a in auto_rows["b1"]["assumptions"])

    res_override = arc_flash_study(g_grid, {"edition": "2002", "grounded": True})
    ov_rows = {r["bus_id"]: r for r in res_override["rows"]}
    assert ov_rows["b2"]["grounded"] is True
    assert "system grounding: as entered" in ov_rows["b2"]["assumptions"]


def test_joined_busbars_share_clearing_times_in_both_editions():
    from voltengine.checks.arc_flash_study import arc_flash_study

    def _make_grid(closed: bool = True, *, both_fed: bool = False) -> VoltGrid:
        ext = [{"id": "eg", "bus": "A", "s_sc_max_mva": 20.0, "rx_max": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1}]
        if both_fed:
            ext.append({"id": "eg_b", "bus": "B", "s_sc_max_mva": 20.0, "rx_max": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1})
        return VoltGrid.model_validate(
            {
                "id": "g",
                "sn_mva": 100.0,
                "buses": [
                    {"id": "A", "name": "Bus A", "vn_kv": 0.48},
                    {"id": "B", "name": "Bus B", "vn_kv": 0.48},
                ],
                "external_grids": ext,
                "switches": [{"id": "S1", "bus": "A", "element": "B", "element_type": "bus", "closed": closed}],
            }
        )

    for edition in ("2002", "2018"):
        # Single clearing time spreads to joined bus B
        res = arc_flash_study(
            _make_grid(closed=True),
            {"edition": edition, "clearing_times": {"A": 0.6}},
        )
        rows = {r["bus_id"]: r for r in res["rows"]}
        assert rows["A"]["clearing_time_s"] == pytest.approx(0.6)
        assert rows["B"]["clearing_time_s"] == pytest.approx(0.6)
        assert rows["B"]["clearing_source"] == "entered"
        assert "clearing time entered for Bus A, joined by a closed bus switch" in rows["B"]["assumptions"]
        assert not any("joined by a closed bus switch" in a for a in rows["A"]["assumptions"])

        # Different times in one group use the longest and add message
        res_diff = arc_flash_study(
            _make_grid(closed=True),
            {
                "edition": edition,
                "clearing_times": {"A": 0.4, "B": 1.0},
                "clearing_times_min": {"A": 0.5, "B": 1.5},
            },
        )
        rows_diff = {r["bus_id"]: r for r in res_diff["rows"]}
        if edition == "2002":
            assert rows_diff["A"]["governing_case"] == "reduced"
            assert rows_diff["A"]["clearing_time_s"] == pytest.approx(1.5)
            assert rows_diff["B"]["clearing_time_s"] == pytest.approx(1.5)
        else:
            assert rows_diff["A"]["clearing_time_s"] == pytest.approx(1.0)
            assert rows_diff["B"]["clearing_time_s"] == pytest.approx(1.0)
            assert rows_diff["A"]["clearing_time_min_s"] == pytest.approx(1.5)
            assert rows_diff["B"]["clearing_time_min_s"] == pytest.approx(1.5)
        assert any("different clearing times are entered" in m and "1 s" in m for m in res_diff["messages"])
        assert any("different clearing times for the reduced arcing current" in m and "1.5 s" in m for m in res_diff["messages"])

    # Open bus switch: B does NOT inherit A's clearing time
    res_open = arc_flash_study(
        _make_grid(closed=False, both_fed=True),
        {"edition": "2002", "clearing_times": {"A": 0.6}},
    )
    rows_open = {r["bus_id"]: r for r in res_open["rows"]}
    assert rows_open["A"]["clearing_time_s"] == pytest.approx(0.6)
    assert rows_open["B"]["clearing_time_s"] == pytest.approx(0.2)
    assert rows_open["B"]["clearing_source"] == "default"

    # Per-bus equipment_types stays per busbar even across joined busbars
    res_types = arc_flash_study(
        _make_grid(closed=True),
        {"edition": "2002", "clearing_times": {"A": 0.5}, "equipment_types": {"A": "panel", "B": "switchgear"}},
    )
    rows_types = {r["bus_id"]: r for r in res_types["rows"]}
    assert (rows_types["A"]["gap_mm"], rows_types["A"]["working_distance_mm"]) == (25.0, 455.0)
    assert (rows_types["B"]["gap_mm"], rows_types["B"]["working_distance_mm"]) == (32.0, 610.0)


@pytest.mark.parametrize(
    "group, assumed, expected",
    [("YNyn0d5", False, (False, True, False)), ("Yzn1d5", False, (False, True, False)),
     ("YNa0d5", False, (False, True, False)), ("YNyn0d5", True, (False, False, False)),
     ("unknown", False, (False, False, False))],
)
def test_system_grounding_of_a_three_winding_transformer(group, assumed, expected):
    from voltengine.checks.arc_flash import system_grounding

    grid = VoltGrid.model_validate({
        "id": "g",
        "buses": [{"id": b, "vn_kv": kv} for b, kv in (("h", 110.0), ("m", 11.0), ("l", 6.0), ("m2", 11.0))],
        "external_grids": [{"id": "e", "bus": "h", "s_sc_max_mva": 1000.0}],
        "lines": [{"id": "L", "from_bus": "m", "to_bus": "m2", "length_km": 1.0, "r_ohm_per_km": 0.1,
                   "x_ohm_per_km": 0.1, "max_i_ka": 0.4}],
        "transformers3w": [{
            "id": "T3", "hv_bus": "h", "mv_bus": "m", "lv_bus": "l", "sn_hv_mva": 40.0, "sn_mv_mva": 40.0,
            "sn_lv_mva": 10.0, "vn_hv_kv": 110.0, "vn_mv_kv": 11.0, "vn_lv_kv": 6.0, "vk_hv_percent": 10.0,
            "vk_mv_percent": 10.0, "vk_lv_percent": 10.0, "vkr_hv_percent": 0.3, "vkr_mv_percent": 0.3,
            "vkr_lv_percent": 0.3, "vector_group": group,
            "tags": {"vector_group_assumed": group} if assumed else {}}],
    })
    found = system_grounding(grid)
    assert tuple(found[b][0] for b in ("h", "m", "l")) == expected
    # A line carries the earthing to the next busbar.
    assert found["m2"] == found["m"]


def test_2002_options_do_not_reach_the_2018_edition():
    from voltengine.checks.arc_flash_study import arc_flash_study

    grid = VoltGrid.model_validate({
        "id": "g", "buses": [{"id": "b", "vn_kv": 0.48}],
        "external_grids": [{"id": "e", "bus": "b", "s_sc_max_mva": 20.0, "rx_max": 0.1}],
    })
    plain = arc_flash_study(grid, {"edition": "2018"})
    assert arc_flash_study(grid, {"edition": "2018", "electrode_config": "VCB", "grounded": "no"}) == plain


@pytest.mark.parametrize("group, expected", [("YNyn0", False), ("YNy0", False), ("YNd11", True), ("YNzn11", True)])
def test_a_small_generator_below_does_not_make_a_star_star_unit_earth_the_high_voltage(group, expected):
    """A 0.2 MVA low-voltage set must not lower the 11 kV energy by 23 % through a YNyn0 unit."""
    from voltengine.checks.arc_flash import system_grounding

    grid = VoltGrid.model_validate({
        "id": "g", "buses": [{"id": "h", "vn_kv": 11.0}, {"id": "l", "vn_kv": 0.4}],
        "external_grids": [{"id": "e", "bus": "h", "s_sc_max_mva": 250.0, "rx_max": 0.1}],
        "generators": [{"id": "G", "bus": "l", "p_mw": 0.1, "sn_mva": 0.2, "vn_kv": 0.4, "xdss_pu": 0.15}],
        "transformers": [{"id": "T", "hv_bus": "h", "lv_bus": "l", "sn_mva": 2.0, "vn_hv_kv": 11.0, "vn_lv_kv": 0.4,
                          "vk_percent": 6.0, "vkr_percent": 1.0, "vector_group": group}],
    })
    grounded, reason = system_grounding(grid)["h"]
    assert grounded is expected
    assert "T (" + group in reason
    # The low-voltage side keeps its earthed star point.
    assert system_grounding(grid)["l"][0] is group.endswith(("yn0", "zn11"))


def test_a_grid_with_zero_x0_counts_as_not_entered():
    from voltengine.checks.arc_flash import system_grounding

    grid = VoltGrid.model_validate({
        "id": "g", "buses": [{"id": "b", "vn_kv": 11.0}],
        "external_grids": [{"id": "e", "bus": "b", "s_sc_max_mva": 250.0, "x0x_max": 0.0, "r0x0_max": 0.0}],
    })
    grounded, reason = system_grounding(grid)["b"]
    assert not grounded and "not entered" in reason
