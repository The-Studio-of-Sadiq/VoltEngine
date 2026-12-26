"""IEEE 1584-2018 arc-flash engine: Annex D.2 worked example + branch behaviour."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import VoltGrid
from voltengine.checks.arc_flash import arc_flash_estimate
from voltengine.checks.arc_flash_2018 import (
    arc_flash_2018,
    arcing_currents_2018,
    enclosure_correction_factor,
    intermediate_arcing_current,
    ppe_category,
    typical_geometry,
    variation_factor,
)
from voltengine.checks.arc_flash_study import arc_flash_study


def _annex_d2(**overrides):
    kwargs = dict(
        voc_kv=0.48,
        bolted_fault_ka=45.0,
        gap_mm=32.0,
        working_distance_mm=609.6,
        electrode_configuration="VCB",
        enclosure_mm=(610.0, 610.0, 254.0),
        clearing_time_s=0.0613,
        clearing_time_min_s=0.319,
    )
    kwargs.update(overrides)
    return arc_flash_2018(**kwargs)


def test_annex_d2_intermediate_arcing_current():
    # IEEE 1584-2018 Annex D.2 Eq. (D.82): 32.449 kA at 600 V.
    assert intermediate_arcing_current("VCB", 0.6, 45.0, 32.0) == pytest.approx(32.449, rel=0.002)


def test_annex_d2_full_case():
    result = _annex_d2()
    assert result["arcing_current_ka"] == pytest.approx(28.793, rel=0.002)
    assert result["reduced_arcing_current_ka"] == pytest.approx(25.244, rel=0.002)
    assert result["enclosure_correction_factor"] == pytest.approx(1.085, rel=0.002)
    assert result["incident_energy_average_cal_cm2"] == pytest.approx(11.585 / 4.184, rel=0.01)
    assert result["incident_energy_reduced_cal_cm2"] == pytest.approx(53.156 / 4.184, rel=0.01)
    assert result["arc_flash_boundary_average_mm"] == pytest.approx(1029.0, rel=0.01)
    assert result["arc_flash_boundary_reduced_mm"] == pytest.approx(2669.0, rel=0.01)
    # The reduced-current case governs because clearing takes 319 ms there.
    assert result["governing_case"] == "reduced"
    assert result["ppe_category"] == "3"


def test_dreiym_480v_30ka_case():
    # Independent published walkthrough (480 V, 30 kA, VCB, 25 mm gap,
    # 18 in working distance, 50 ms): Iarc,600 24.123 kA, Iarc 22.032 kA,
    # VarCf 0.247, CF 1.000, E 11.145 J/cm2, AFB 753.1 mm.
    result = arc_flash_2018(
        voc_kv=0.48, bolted_fault_ka=30.0, gap_mm=25.0, working_distance_mm=457.2,
        electrode_configuration="VCB", enclosure_mm=(355.6, 304.8, 254.0), clearing_time_s=0.05,
    )
    assert result["intermediate_arcing_currents_ka"]["0.6"] == pytest.approx(24.123, rel=0.002)
    assert result["arcing_current_ka"] == pytest.approx(22.032, rel=0.002)
    assert result["variation_factor"] == pytest.approx(0.247, rel=0.01)
    assert result["enclosure_correction_factor"] == pytest.approx(1.0, rel=0.002)
    assert result["incident_energy_j_cm2"] == pytest.approx(11.145, rel=0.01)
    assert result["arc_flash_boundary_mm"] == pytest.approx(753.1, rel=0.01)


def test_variation_factor_matches_published_percent_table():
    # 0.5*VarCf at 480 V / VCB is 12.33 % (IEEE 1584-2018 Table 2 plot values).
    assert 0.5 * variation_factor("VCB", 0.48) == pytest.approx(0.1233, rel=0.02)
    assert 0.5 * variation_factor("VCB", 4.16) == pytest.approx(0.0234, rel=0.05)


def test_open_air_has_no_enclosure_correction():
    cf, box_type, _ = enclosure_correction_factor("VOA", 0.48, (300.0, 300.0, 200.0))
    assert cf == 1.0
    assert box_type == "open_air"


def test_hcb_energy_exceeds_vcb_for_same_inputs():
    base = dict(voc_kv=0.48, bolted_fault_ka=45.0, gap_mm=32.0, working_distance_mm=609.6,
                enclosure_mm=(610.0, 610.0, 254.0), clearing_time_s=0.319)
    vcb = arc_flash_2018(electrode_configuration="VCB", **base)
    hcb = arc_flash_2018(electrode_configuration="HCB", **base)
    assert hcb["incident_energy_cal_cm2"] > vcb["incident_energy_cal_cm2"]


def test_mv_case_runs_and_interpolates():
    result = arc_flash_2018(
        voc_kv=4.16, bolted_fault_ka=15.0, gap_mm=104.0, working_distance_mm=914.4,
        electrode_configuration="VCB", clearing_time_s=0.1,
    )
    assert result["arcing_current_ka"] > 0
    assert result["reduced_arcing_current_ka"] < result["arcing_current_ka"]
    assert set(result["intermediate_arcing_currents_ka"]) == {"0.6", "2.7", "14.3"}
    assert result["incident_energy_cal_cm2"] > 0


def test_lee_method_above_15kv():
    result = arc_flash_2018(
        voc_kv=33.0, bolted_fault_ka=20.0, gap_mm=152.0, working_distance_mm=914.4,
        clearing_time_s=0.2,
    )
    assert result["method"].startswith("Lee")
    assert result["arcing_current_ka"] == 20.0


def test_unknown_configuration_rejected():
    with pytest.raises(ValueError):
        _annex_d2(electrode_configuration="XYZ")


def test_ppe_category_bands():
    assert ppe_category(0.5).startswith("below")
    assert ppe_category(3.0) == "1"
    assert ppe_category(6.0) == "2"
    assert ppe_category(12.7) == "3"
    assert ppe_category(30.0) == "4"
    assert ppe_category(50.0).startswith(">4")


def test_endpoint_2018_edition_factory_grid():
    grid = json.loads((Path(__file__).resolve().parents[2] / "examples" / "factory_substation.volt.json").read_text(encoding="utf-8"))
    client = TestClient(app)
    response = client.post("/checks/arc-flash", json={"grid": grid, "edition": "2018"})
    assert response.status_code == 200
    body = response.json()
    assert body["edition"] == "2018"
    row = next(r for r in body["rows"] if r["bus_id"] == "bus-04kv")
    assert row["edition"] == "2018"
    assert row["electrode_configuration"] == "VCB"
    assert row["incident_energy_cal_cm2"] > 0
    assert row["arc_flash_boundary_mm"] > 0
    assert "ppe_category" in row
    # Default edition stays the 2002 screening model (backward compatible).
    legacy = client.post("/checks/arc-flash", json={"grid": grid}).json()
    assert legacy["edition"] == "2002"


def test_arc_flash_labels_pdf_endpoint():
    from voltengine.reporting.labels import render_arc_flash_labels_pdf

    result = _annex_d2()
    pdf = render_arc_flash_labels_pdf([{"bus_id": "bus-04kv", **result}], grid_name="Factory LV")
    assert pdf[:4] == b"%PDF"

    grid = json.loads((Path(__file__).resolve().parents[2] / "examples" / "factory_substation.volt.json").read_text(encoding="utf-8"))
    response = TestClient(app).post("/checks/arc-flash/labels", json={"grid": grid, "edition": "2018"})
    assert response.status_code == 200
    assert response.content[:4] == b"%PDF"
    assert "voltengine-arc-flash-labels.pdf" in response.headers.get("content-disposition", "")


def test_out_of_range_returns_error_dict_and_no_numbers():
    expected_keys = {
        "error",
        "method",
        "edition",
        "electrode_configuration",
        "voc_kv",
        "bolted_fault_ka",
        "gap_mm",
        "working_distance_mm",
        "warnings",
    }
    forbidden_keys = {
        "incident_energy_cal_cm2",
        "incident_energy_j_cm2",
        "incident_energy_average_cal_cm2",
        "incident_energy_reduced_cal_cm2",
        "arc_flash_boundary_mm",
        "arc_flash_boundary_average_mm",
        "arc_flash_boundary_reduced_mm",
        "arcing_current_ka",
        "reduced_arcing_current_ka",
        "ppe_category",
        "governing_case",
    }

    named = arc_flash_2018(
        voc_kv=11.0,
        bolted_fault_ka=524.86,
        gap_mm=152.0,
        working_distance_mm=914.4,
        bus_name="Main 11 kV",
    )
    assert set(named) == expected_keys
    assert forbidden_keys.isdisjoint(named)
    assert named["warnings"] == []
    assert named["error"] == (
        "Main 11 kV: the bolted fault current of 524.9 kA is above the 65 kA "
        "limit of the IEEE 1584-2018 model, so no arc energy is given."
    )

    unnamed = arc_flash_2018(
        voc_kv=11.0,
        bolted_fault_ka=524.86,
        gap_mm=152.0,
        working_distance_mm=914.4,
    )
    assert set(unnamed) == expected_keys
    assert unnamed["error"].startswith("The bolted fault current of 524.9 kA is above the 65 kA limit")

    for bad_kwargs, fragment in (
        (dict(voc_kv=0.12, bolted_fault_ka=10.0, gap_mm=25.0, working_distance_mm=457.2), "208 V"),
        (dict(voc_kv=0.48, bolted_fault_ka=0.3, gap_mm=25.0, working_distance_mm=457.2), "0.5 kA"),
        (dict(voc_kv=0.48, bolted_fault_ka=120.0, gap_mm=25.0, working_distance_mm=457.2), "106 kA"),
        (dict(voc_kv=0.48, bolted_fault_ka=10.0, gap_mm=5.0, working_distance_mm=457.2), "6.35 mm"),
        (dict(voc_kv=0.48, bolted_fault_ka=10.0, gap_mm=80.0, working_distance_mm=457.2), "76.2 mm"),
        (dict(voc_kv=4.16, bolted_fault_ka=0.1, gap_mm=104.0, working_distance_mm=914.4), "0.2 kA"),
        (dict(voc_kv=4.16, bolted_fault_ka=10.0, gap_mm=15.0, working_distance_mm=914.4), "19.05 mm"),
        (dict(voc_kv=4.16, bolted_fault_ka=10.0, gap_mm=260.0, working_distance_mm=914.4), "254 mm"),
        (dict(voc_kv=0.48, bolted_fault_ka=10.0, gap_mm=25.0, working_distance_mm=250.0), "304.8 mm"),
    ):
        res = arc_flash_2018(**bad_kwargs)
        assert set(res) == expected_keys
        assert forbidden_keys.isdisjoint(res)
        assert fragment in res["error"]

    # Unknown configuration still raises even for out-of-range inputs.
    with pytest.raises(ValueError):
        arc_flash_2018(
            voc_kv=11.0,
            bolted_fault_ka=525.0,
            gap_mm=152.0,
            working_distance_mm=914.4,
            electrode_configuration="XYZ",
        )

    # arcing_currents_2018 falls back to (Ib, Ib) for relay timing instead of failing.
    assert arcing_currents_2018(11.0, 525.0, 152.0, "VCB") == (525.0, 525.0)
    assert arcing_currents_2018(0.12, 10.0, 25.0, "VCB") == (10.0, 10.0)


def test_arc_flash_study_strong_and_normal_bus_2002_and_2018():
    grid = VoltGrid.model_validate(
        {
            "id": "g",
            "sn_mva": 100.0,
            "buses": [
                {"id": "b_strong", "name": "Main 11 kV", "vn_kv": 11.0},
                {"id": "b_ok", "name": "Sub 11 kV", "vn_kv": 11.0},
            ],
            "external_grids": [
                {
                    "id": "eg_strong",
                    "bus": "b_strong",
                    "s_sc_max_mva": 10000.0,
                    "s_sc_min_mva": 10000.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                },
                {
                    "id": "eg_ok",
                    "bus": "b_ok",
                    "s_sc_max_mva": 300.0,
                    "s_sc_min_mva": 300.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                },
            ],
        }
    )

    for edition in ("2002", "2018"):
        res = arc_flash_study(grid, {"edition": edition})
        rows = {r["bus_id"]: r for r in res["rows"]}
        strong = rows["b_strong"]
        ok = rows["b_ok"]
        assert "error" in strong and strong["error"]
        assert "incident_energy_cal_cm2" not in strong
        assert "error" not in ok
        assert ok["incident_energy_cal_cm2"] > 0.0


def test_arc_flash_study_out_of_range_and_relay_timing_2002_and_2018():
    grid = VoltGrid.model_validate(
        {
            "id": "g",
            "sn_mva": 100.0,
            "buses": [
                {"id": "b_strong", "name": "Main 11 kV", "vn_kv": 11.0},
                {"id": "b_ok", "name": "Sub 11 kV", "vn_kv": 11.0},
            ],
            "external_grids": [
                {
                    "id": "eg_strong",
                    "bus": "b_strong",
                    "s_sc_max_mva": 10000.0,
                    "s_sc_min_mva": 10000.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                },
                {
                    "id": "eg_ok",
                    "bus": "b_ok",
                    "s_sc_max_mva": 300.0,
                    "s_sc_min_mva": 300.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                },
            ],
            "relays": [
                {
                    "id": "R_OK",
                    "bus": "b_ok",
                    "curve": "iec_standard_inverse",
                    "pickup_a": 400.0,
                    "tms": 0.1,
                    "element": "eg_ok",
                }
            ],
        }
    )

    for edition in ("2002", "2018"):
        res = arc_flash_study(grid, {"edition": edition, "clearing_from_tcc": True})
        rows = {r["bus_id"]: r for r in res["rows"]}
        strong = rows["b_strong"]
        ok = rows["b_ok"]
        assert set(strong) == {"bus_id", "bus_name", "edition", "error"}
        assert strong["bus_name"] == "Main 11 kV"
        assert strong["edition"] == edition
        assert "Main 11 kV" in strong["error"]
        assert res["messages"][0] == strong["error"]
        assert not any("Main 11 kV" in m or "b_strong" in m for m in res["messages"][1:])
        assert ok["incident_energy_cal_cm2"] > 0.0
        assert ok["clearing_source"] == "tcc"


def test_arc_flash_study_more_than_five_out_of_range_busbars():
    buses = [{"id": f"b{i}", "name": f"Bus {i}", "vn_kv": 11.0} for i in range(1, 8)]
    buses.append({"id": "b_ok", "name": "Normal Bus", "vn_kv": 11.0})
    ext_grids = [
        {
            "id": f"eg{i}",
            "bus": f"b{i}",
            "s_sc_max_mva": 10000.0,
            "s_sc_min_mva": 10000.0,
            "rx_max": 0.1,
            "rx_min": 0.1,
        }
        for i in range(1, 8)
    ]
    ext_grids.append(
        {
            "id": "eg_ok",
            "bus": "b_ok",
            "s_sc_max_mva": 300.0,
            "s_sc_min_mva": 300.0,
            "rx_max": 0.1,
            "rx_min": 0.1,
        }
    )
    grid = VoltGrid.model_validate(
        {"id": "g", "sn_mva": 100.0, "buses": buses, "external_grids": ext_grids}
    )

    for edition in ("2002", "2018"):
        res = arc_flash_study(grid, {"edition": edition})
        rows = {r["bus_id"]: r for r in res["rows"]}
        assert len(res["messages"]) == 6
        for i in range(1, 6):
            assert res["messages"][i - 1] == rows[f"b{i}"]["error"]
        assert res["messages"][5] == (
            f"Bus 6, Bus 7: also outside the range of the IEEE 1584-{edition} model, "
            "so no arc energy is given."
        )
        assert rows["b_ok"]["incident_energy_cal_cm2"] > 0.0


def test_arc_flash_study_clearing_times_min_2002_and_not_used_messages():
    grid_lv = VoltGrid.model_validate(
        {
            "id": "g_lv",
            "sn_mva": 100.0,
            "buses": [{"id": "b_lv", "name": "LV 400 V", "vn_kv": 0.4}],
            "external_grids": [
                {
                    "id": "eg",
                    "bus": "b_lv",
                    "s_sc_max_mva": 20.0,
                    "s_sc_min_mva": 20.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                }
            ],
            "relays": [
                {
                    "id": "R1",
                    "bus": "b_lv",
                    "curve": "iec_standard_inverse",
                    "pickup_a": 400.0,
                    "tms": 0.1,
                    "element": "eg",
                }
            ],
        }
    )
    res_2002 = arc_flash_study(
        grid_lv,
        {
            "edition": "2002",
            "clearing_times": {"b_lv": 0.2},
            "clearing_times_min": {"b_lv": 1.0},
        },
    )
    row_2002 = res_2002["rows"][0]
    est = arc_flash_estimate(0.4, row_2002["ik_ka"], 0.2, clearing_time_min_s=1.0)
    assert row_2002["governing_case"] == "reduced"
    assert row_2002["clearing_time_s"] == pytest.approx(1.0)
    assert row_2002["clearing_source"] == "entered"
    assert row_2002["exposure_limited"] is False
    assert row_2002["incident_energy_cal_cm2"] == pytest.approx(est["incident_energy_cal_cm2"])
    assert "messages" not in res_2002

    # When clearing_times_min governs alongside clearing_from_tcc, no reduced relay metadata is written.
    for edition in ("2002", "2018"):
        res_tcc = arc_flash_study(
            grid_lv,
            {
                "edition": edition,
                "clearing_from_tcc": True,
                "clearing_times_min": {"b_lv": 1.0},
            },
        )
        row_tcc = res_tcc["rows"][0]
        assert row_tcc["governing_case"] == "reduced"
        assert "protecting_relay" not in row_tcc
        if edition == "2002":
            assert row_tcc["clearing_source"] == "entered"
            assert "relay_operating_time_s" not in row_tcc
            assert "relay_current_a" not in row_tcc
        else:
            assert row_tcc["clearing_source_min"] == "entered"
            assert "relay_operating_time_min_s" not in row_tcc
            assert "relay_current_min_a" not in row_tcc

    for kv, name, edition in ((11.0, "Sub 11 kV", "2002"), (33.0, "HV 33 kV", "2018")):
        grid_hv = VoltGrid.model_validate(
            {
                "id": "g_hv",
                "sn_mva": 100.0,
                "buses": [{"id": "b", "name": name, "vn_kv": kv}],
                "external_grids": [
                    {
                        "id": "eg",
                        "bus": "b",
                        "s_sc_max_mva": 300.0,
                        "s_sc_min_mva": 300.0,
                        "rx_max": 0.1,
                        "rx_min": 0.1,
                    }
                ],
            }
        )
        res_unused = arc_flash_study(
            grid_hv,
            {"edition": edition, "clearing_times_min": {"b": 1.0}},
        )
        assert res_unused["messages"] == [
            f"{name}: the clearing time entered for the reduced arcing current is not used, "
            "because the calculation at this voltage has one arcing current only. "
            "Enter the longer time as the clearing time."
        ]


def test_arc_flash_study_690v_defaults_assumptions_and_worst_case_lv_pair():
    assert typical_geometry(0.69) == {
        "gap_mm": 32.0,
        "working_distance_mm": 457.2,
        "enclosure_mm": (355.6, 304.8, 254.0),
    }

    grid = VoltGrid.model_validate(
        {
            "id": "g_690",
            "sn_mva": 100.0,
            "buses": [{"id": "b_690", "name": "LV 690 V", "vn_kv": 0.69}],
            "external_grids": [
                {
                    "id": "eg",
                    "bus": "b_690",
                    "s_sc_max_mva": 25.0,
                    "s_sc_min_mva": 25.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                }
            ],
        }
    )
    res = arc_flash_study(grid, {"edition": "2018"})
    row = res["rows"][0]
    assert row["gap_mm"] == 32.0
    assert row["working_distance_mm"] == 457.2
    assert row["assumptions"] == [
        "electrode gap 32 mm (typical value)",
        "working distance 457.2 mm (typical value)",
        "enclosure 355.6 x 304.8 x 254 mm (typical value)",
        "601 V to 1 kV is taken as low voltage equipment: the shorter typical distance "
        "(panel, 457.2 mm) and the wider typical gap (low voltage switchgear, 32 mm). "
        "Enter the real values for other equipment, such as 5 kV class switchgear.",
    ]
    assert res["messages"] == [
        "LV 690 V: above 600 V and up to 1 kV the typical values of low voltage equipment "
        "are used where none are entered (gap 32 mm, working distance 457.2 mm). "
        "Enter the real values for other equipment."
    ]

    panel = arc_flash_study(grid, {"edition": "2018", "gap_mm": 25.0, "working_distance_mm": 457.2})
    swgr = arc_flash_study(grid, {"edition": "2018", "gap_mm": 32.0, "working_distance_mm": 609.6})
    assert row["incident_energy_cal_cm2"] >= panel["rows"][0]["incident_energy_cal_cm2"]
    assert row["incident_energy_cal_cm2"] >= swgr["rows"][0]["incident_energy_cal_cm2"]
    assert "messages" not in panel
    assert "messages" not in swgr


def test_arc_flash_study_690v_message_order_and_partly_entered_geometry():
    grid = VoltGrid.model_validate(
        {
            "id": "g_690",
            "sn_mva": 100.0,
            "buses": [{"id": "b_690", "name": "LV 690 V", "vn_kv": 0.69}],
            "external_grids": [
                {
                    "id": "eg",
                    "bus": "b_690",
                    "s_sc_max_mva": 25.0,
                    "s_sc_min_mva": 25.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                }
            ],
        }
    )
    # The status line of the web app shows the first message only, so a warning that the
    # energy can be higher must come before the note about typical values.
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    assert "no relay on an incoming supply" in res["messages"][0]
    assert "typical values of low voltage equipment" in res["messages"][-1]

    # Only a value that was not entered is called typical.
    gap = arc_flash_study(grid, {"edition": "2018", "gap_mm": 104.0})["rows"][0]
    assert "electrode gap 104 mm (entered)" in gap["assumptions"]
    assert "457.2 mm" in gap["assumptions"][-1]
    assert "32 mm" not in gap["assumptions"][-1]
    dist = arc_flash_study(grid, {"edition": "2018", "working_distance_mm": 609.6})["rows"][0]
    assert "working distance 609.6 mm (entered)" in dist["assumptions"]
    assert "32 mm" in dist["assumptions"][-1]
    assert "457.2 mm" not in dist["assumptions"][-1]
