"""Tests for F32: arc-flash clearing times from relays at their share of arcing current."""

from __future__ import annotations

import io
import json
import math
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from voltengine.api.app import app
from voltengine.cgm.models import Relay, VoltGrid
from voltengine.checks.arc_flash import arc_flash_estimate, arcing_current_2002
from voltengine.checks.arc_flash_study import arc_flash_study
from voltengine.checks.tcc import (
    NO_TRIP_TIME_S,
    _relay_current_a,
    _with_source_feeds,
    clearing_times_from_relays,
)
from voltengine.mcp_server import handle_arc_flash
from voltengine.reporting.docx_report import build_docx_report
from voltengine.solvers.fault_shares import supply_fault_currents
from voltengine.solvers.studies import run_short_circuit

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"
client = TestClient(app)


def _grid(**kw) -> VoltGrid:
    return VoltGrid.model_validate({"id": "g", "sn_mva": 100.0, **kw})


def _bus(bid: str, kv: float, kind: str = "busbar") -> dict:
    return {"id": bid, "name": bid, "vn_kv": kv, "kind": kind}


def _ext(eid: str, bus: str, mva_max: float, mva_min: float | None = None, rx: float = 0.1) -> dict:
    return {
        "id": eid,
        "bus": bus,
        "s_sc_max_mva": mva_max,
        "s_sc_min_mva": mva_min if mva_min is not None else mva_max,
        "rx_max": rx,
        "rx_min": rx,
        "x0x_max": 1.0,
        "r0x0_max": 0.1,
    }


def _line(lid: str, a: str, b: str, km: float, r: float = 0.1, x: float = 0.3, parallel: int = 1) -> dict:
    return {
        "id": lid,
        "from_bus": a,
        "to_bus": b,
        "length_km": km,
        "r_ohm_per_km": r,
        "x_ohm_per_km": x,
        "c_nf_per_km": 0.0,
        "max_i_ka": 0.5,
        "parallel": parallel,
    }


def _sw(sid: str, a: str, b: str, closed: bool = True) -> dict:
    return {"id": sid, "bus": a, "element": b, "element_type": "bus", "closed": closed}


def _relay(rid: str, bus: str, curve: str, pickup: float, tms: float, element: str | None = None) -> dict:
    d: dict = {"id": rid, "bus": bus, "curve": curve, "pickup_a": pickup, "tms": tms}
    if element is not None:
        d["element"] = element
    return d


# --------------------------------------------------------------------------- 2018 physics & topology


def test_annex_d2_with_relay_both_cases():
    s_sc = math.sqrt(3.0) * 0.48 * 45.0
    grid = _grid(
        buses=[_bus("b", 0.48)],
        external_grids=[_ext("eg", "b", s_sc)],
        relays=[_relay("R1", "b", "iec_extremely_inverse", 4000.0, 0.5, element="eg")],
    )
    res = arc_flash_study(
        grid,
        {
            "edition": "2018",
            "clearing_from_tcc": True,
            "electrode_configuration": "VCB",
            "gap_mm": 32.0,
            "working_distance_mm": 609.6,
            "enclosure_mm": [610.0, 610.0, 254.0],
        },
    )
    row = res["rows"][0]
    assert row["relay_operating_time_s"] == pytest.approx(0.787, abs=0.002)
    assert row["relay_operating_time_min_s"] == pytest.approx(1.030, abs=0.002)
    assert row["clearing_time_s"] == pytest.approx(0.837, abs=0.002)
    assert row["clearing_time_min_s"] == pytest.approx(1.080, abs=0.002)
    assert row["incident_energy_average_cal_cm2"] * 4.184 == pytest.approx(158.2, rel=0.005)
    assert row["incident_energy_reduced_cal_cm2"] * 4.184 == pytest.approx(180.0, rel=0.005)
    assert row["governing_case"] == "reduced"
    assert (row["clearing_source"], row["clearing_source_min"]) == ("tcc", "tcc")


def test_two_unequal_supplies_each_relay_at_its_own_share():
    grid = _grid(
        buses=[_bus("bar", 11.0), _bus("b1", 11.0, "node"), _bus("b2", 11.0, "node")],
        switches=[_sw("s1", "bar", "b1"), _sw("s2", "bar", "b2")],
        external_grids=[_ext("e1", "b1", 150.0), _ext("e2", "b2", 40.0)],
        relays=[
            _relay("R1", "b1", "iec_standard_inverse", 1200.0, 0.1, element="e1"),
            _relay("R2", "b2", "iec_standard_inverse", 400.0, 0.6, element="e2"),
        ],
    )
    shares = supply_fault_currents(grid)
    assert shares.total_a["bar"] == pytest.approx(7872.96 + 2099.46, abs=0.5)
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    rows = {r["bus_id"]: r for r in res["rows"]}
    for bid in ("bar", "b1", "b2"):
        row = rows[bid]
        assert row["protecting_relay"] == "R2"
        assert row["relay_current_a"] == pytest.approx(1922.1, abs=1.0)
        assert row["relay_current_min_a"] == pytest.approx(1897.9, abs=1.0)
        assert row["relay_operating_time_s"] == pytest.approx(2.634, abs=0.005)
        assert row["relay_operating_time_min_s"] == pytest.approx(2.656, abs=0.005)
        assert row["clearing_time_s"] == pytest.approx(2.684, abs=0.005)
        assert row["clearing_time_min_s"] == pytest.approx(2.706, abs=0.005)
        assert row["clearing_source"] == "tcc"
    assert any("above 2 s" in m and "exposure limit" in m for m in res["messages"])


def test_two_parallel_lines_different_length_and_motor_does_not_speed_up_relay():
    base = dict(
        buses=[_bus("far", 11.0), _bus("bar", 11.0)],
        external_grids=[_ext("eg", "far", 300.0)],
        lines=[_line("L1", "far", "bar", 1.0), _line("L2", "far", "bar", 2.0)],
        relays=[
            _relay("R1", "bar", "iec_standard_inverse", 800.0, 0.2, element="L1"),
            _relay("R2", "far", "iec_standard_inverse", 800.0, 0.2, element="L2"),
        ],
    )
    grid = _grid(**base)
    shares = supply_fault_currents(grid)
    assert shares.total_a["bar"] == pytest.approx(10731.6, abs=1.0)
    assert shares.branch_a["L1", "bar"]["bar"] == pytest.approx(7154.4, abs=1.0)
    assert shares.branch_a["L2", "far"]["bar"] == pytest.approx(3577.2, abs=1.0)

    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    row = next(r for r in res["rows"] if r["bus_id"] == "bar")
    assert row["protecting_relay"] == "R2"
    assert row["relay_current_a"] == pytest.approx(3272.7, abs=1.5)
    assert row["relay_current_min_a"] == pytest.approx(3231.3, abs=1.5)
    assert row["clearing_time_s"] == pytest.approx(1.030, abs=0.005)
    assert row["clearing_time_min_s"] == pytest.approx(1.039, abs=0.005)
    assert row["clearing_source"] == "tcc"

    # Without R2: L2 has no relay -> "assumed", R1 governs, message names L2.
    no_r2 = _grid(**{**base, "relays": [base["relays"][0]]})
    res_no_r2 = arc_flash_study(no_r2, {"edition": "2018", "clearing_from_tcc": True})
    row_no_r2 = next(r for r in res_no_r2["rows"] if r["bus_id"] == "bar")
    assert row_no_r2["clearing_source"] == "assumed"
    assert row_no_r2["clearing_time_s"] == pytest.approx(0.702, abs=0.003)
    assert row_no_r2["clearing_time_min_s"] == pytest.approx(0.706, abs=0.003)
    assert any("L2" in m and "no relay" in m for m in res_no_r2["messages"])

    # With a 5 MW induction motor on bar: bolted rises to 12.823 kA, shares stay 7154 / 3577 A.
    with_motor = _grid(
        **base,
        motors=[
            {
                "id": "M1",
                "bus": "bar",
                "pn_mech_mw": 5.0,
                "cos_phi": 0.87,
                "efficiency_percent": 95.0,
                "lrc_pu": 6.0,
                "vn_kv": 11.0,
            }
        ],
    )
    shares_m = supply_fault_currents(with_motor)
    assert shares_m.branch_a["L1", "bar"]["bar"] == pytest.approx(7154.4, abs=1.0)
    assert shares_m.branch_a["L2", "far"]["bar"] == pytest.approx(3577.2, abs=1.0)
    res_m = arc_flash_study(with_motor, {"edition": "2018", "clearing_from_tcc": True})
    row_m = next(r for r in res_m["rows"] if r["bus_id"] == "bar")
    assert row_m["bolted_fault_ka"] == pytest.approx(12.823, abs=0.01)
    assert row_m["clearing_source"] == "tcc"
    assert row_m["clearing_time_s"] == pytest.approx(1.031, abs=0.005)
    assert row_m["clearing_time_min_s"] == pytest.approx(1.040, abs=0.005)
    assert row_m["incident_energy_cal_cm2"] == pytest.approx(14.79, abs=0.1)
    assert row["incident_energy_cal_cm2"] == pytest.approx(12.47, abs=0.1)


def test_hv_relay_clears_lv_arc_at_hv_current():
    grid = _grid(
        buses=[_bus("hv", 11.0), _bus("lv", 0.4)],
        external_grids=[_ext("eg", "hv", 250.0)],
        transformers=[
            {
                "id": "TR",
                "hv_bus": "hv",
                "lv_bus": "lv",
                "sn_mva": 1.0,
                "vn_hv_kv": 11.0,
                "vn_lv_kv": 0.415,
                "vk_percent": 5.0,
                "vkr_percent": 1.0,
            }
        ],
        relays=[_relay("R_HV", "hv", "iec_standard_inverse", 100.0, 0.3, element="TR")],
    )
    shares = supply_fault_currents(grid)
    assert shares.total_a["lv"] == pytest.approx(26751.7, abs=2.0)
    assert shares.branch_a["TR", "hv"]["lv"] == pytest.approx(1009.3, abs=0.5)

    res_iec = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    lv = next(r for r in res_iec["rows"] if r["bus_id"] == "lv")
    assert lv["relay_current_a"] == pytest.approx(690.2, abs=1.0)
    assert lv["relay_current_min_a"] == pytest.approx(602.1, abs=1.0)
    assert lv["clearing_time_s"] == pytest.approx(1.116, abs=0.005)
    assert lv["clearing_time_min_s"] == pytest.approx(1.199, abs=0.005)
    assert lv["clearing_source"] == "tcc"

    res_ansi = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "standard": "ANSI_C37"})
    lv_a = next(r for r in res_ansi["rows"] if r["bus_id"] == "lv")
    assert lv_a["bolted_fault_ka"] == pytest.approx(25.315, abs=0.02)
    assert lv_a["clearing_time_s"] == pytest.approx(1.143, abs=0.005)
    assert lv_a["clearing_time_min_s"] == pytest.approx(1.230, abs=0.005)


# --------------------------------------------------------------------------- 3-winding & critic cases


def _t3w_grid(*, mv_grid: bool = False, relays: list[dict]) -> VoltGrid:
    ext = [_ext("eg_hv", "hv", 500.0)]
    if mv_grid:
        ext.append(_ext("eg_mv", "mv", 100.0))
    return _grid(
        buses=[_bus("hv", 33.0), _bus("mv", 11.0), _bus("lv", 6.6)],
        external_grids=ext,
        transformers3w=[
            {
                "id": "T3",
                "hv_bus": "hv",
                "mv_bus": "mv",
                "lv_bus": "lv",
                "sn_hv_mva": 20.0,
                "sn_mv_mva": 20.0,
                "sn_lv_mva": 10.0,
                "vn_hv_kv": 33.0,
                "vn_mv_kv": 11.0,
                "vn_lv_kv": 6.6,
                "vk_hv_percent": 10.0,
                "vk_mv_percent": 8.0,
                "vk_lv_percent": 12.0,
                "vkr_hv_percent": 0.5,
                "vkr_mv_percent": 0.5,
                "vkr_lv_percent": 0.5,
            }
        ],
        relays=relays,
    )


def test_three_winding_transformer_and_critic_winding_rules():
    # Base 3W test: single grid at 33 kV, relay on HV
    grid = _t3w_grid(relays=[_relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.3, element="T3")])
    shares = supply_fault_currents(grid)
    assert shares.total_a["mv"] == pytest.approx(8100.0, abs=5.0)
    assert shares.branch_a["T3", "hv"]["mv"] == pytest.approx(2700.0, abs=2.0)
    assert shares.total_a["lv"] == pytest.approx(6925.0, abs=5.0)
    assert shares.branch_a["T3", "hv"]["lv"] == pytest.approx(1385.0, abs=2.0)

    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    rows = {r["bus_id"]: r for r in res["rows"]}
    assert rows["mv"]["relay_current_a"] == pytest.approx(2476.3, abs=2.0)
    assert rows["mv"]["clearing_time_s"] == pytest.approx(1.181, abs=0.005)
    assert rows["mv"]["clearing_source"] == "tcc"
    assert rows["lv"]["clearing_time_s"] == pytest.approx(1.900, abs=0.005)
    assert rows["lv"]["clearing_source"] == "tcc"

    # CRITIC 1a: Two-sided 3W feed (500 MVA at 33 kV, 100 MVA at 11 kV), only 11 kV relay -> "assumed", names 33 kV.
    two_side = _t3w_grid(
        mv_grid=True,
        relays=[_relay("R_MV", "mv", "iec_standard_inverse", 400.0, 0.1, element="T3")],
    )
    res2 = arc_flash_study(two_side, {"edition": "2018", "clearing_from_tcc": True})
    lv2 = next(r for r in res2["rows"] if r["bus_id"] == "lv")
    assert lv2["clearing_source"] == "assumed"
    assert any("33 kV" in m for m in res2["messages"])

    # CRITIC 1b: Only 33 kV grid, relay on HV AND relay on unsupplied 11 kV MV -> MV ignored, HV gives "tcc".
    unsup = _t3w_grid(
        mv_grid=False,
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.1, element="T3"),
            _relay("R_MV", "mv", "iec_standard_inverse", 400.0, 0.1, element="T3"),
        ],
    )
    res3 = arc_flash_study(unsup, {"edition": "2018", "clearing_from_tcc": True})
    lv3 = next(r for r in res3["rows"] if r["bus_id"] == "lv")
    assert lv3["clearing_source"] == "tcc"
    assert lv3["protecting_relay"] == "R_HV"


def test_twenty_times_pickup_engineering_limit():
    # VI 180 A tms 0.15 at 6309 A -> capped at M=20: 0.1066 s + 0.05 s, while relay_current_a stays ~6309 A.
    grid = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 120.2)],
        relays=[_relay("R1", "b", "iec_very_inverse", 180.0, 0.15, element="eg")],
    )
    out = clearing_times_from_relays(grid, {"b": 6309.0}, {"b": (6309.0,)})
    row = out["b"][0]
    assert row["relay_current_a"] == pytest.approx(6309.0, abs=5.0)
    assert row["relay_time_s"] == pytest.approx(0.15 * 13.5 / 19.0, rel=1e-9)
    assert row["time_s"] == pytest.approx(0.15 * 13.5 / 19.0 + 0.05, rel=1e-9)


def test_ansi_cable_case_caps_scale_at_one():
    grid = _grid(
        buses=[_bus("hv", 11.0), _bus("lv_sw", 0.4), _bus("end", 0.4)],
        external_grids=[_ext("eg", "hv", 250.0)],
        transformers=[
            {
                "id": "TR",
                "hv_bus": "hv",
                "lv_bus": "lv_sw",
                "sn_mva": 1.0,
                "vn_hv_kv": 11.0,
                "vn_lv_kv": 0.4,
                "vk_percent": 5.0,
                "vkr_percent": 1.0,
            }
        ],
        lines=[_line("L", "lv_sw", "end", 0.1, r=0.387, x=0.080)],
        relays=[_relay("R1", "end", "iec_very_inverse", 400.0, 0.2, element="L")],
    )
    shares_iec = supply_fault_currents(grid, standard=None, case="max")
    shares_ansi = supply_fault_currents(grid, standard="ANSI_C37", case="max")
    assert shares_iec.total_a["end"] == pytest.approx(5814.0, abs=20.0)
    # ANSI E/X is 14017 A, but scale = min(1, I_ANSI/I_IEC) keeps relay current <= IEC impedance current.
    assert shares_ansi.branch_a["L", "end"]["end"] == pytest.approx(shares_iec.branch_a["L", "end"]["end"], rel=1e-6)

    res_ansi = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "standard": "ANSI_C37"})
    end_row = next(r for r in res_ansi["rows"] if r["bus_id"] == "end")
    assert end_row["clearing_time_s"] == pytest.approx(0.353, abs=0.02)
    assert end_row["clearing_time_min_s"] == pytest.approx(0.403, abs=0.02)

    # Definite time 5000 A pickup: does not trip under ANSI either (2.0 s, assumed).
    dt_grid = grid.model_copy(
        update={"relays": [Relay.model_validate(_relay("R1", "end", "definitive_time", 5000.0, 0.3, element="L"))]}
    )
    res_dt = arc_flash_study(dt_grid, {"edition": "2018", "clearing_from_tcc": True, "standard": "ANSI_C37"})
    dt_row = next(r for r in res_dt["rows"] if r["bus_id"] == "end")
    assert dt_row["clearing_time_s"] == pytest.approx(2.0)
    assert dt_row["clearing_source"] == "assumed"


def test_coupler_relay_with_no_element_is_assumed():
    grid = _grid(
        buses=[_bus("A", 11.0), _bus("B", 11.0)],
        external_grids=[_ext("eg", "A", 150.0)],
        switches=[_sw("K", "A", "B", closed=True)],
        loads=[{"id": "ld", "bus": "B", "p_mw": 1.0}],
        relays=[_relay("R_COUP", "A", "iec_standard_inverse", 400.0, 0.05)],
    )
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    for row in res["rows"]:
        assert row["clearing_source"] == "assumed"
    assert any("does not say which circuit" in m for m in res["messages"])


def test_grid_and_generator_on_one_bar():
    grid = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 100.0)],
        generators=[
            {
                "id": "gen",
                "bus": "b",
                "p_mw": 10.0,
                "sn_mva": 20.0,
                "xdss_pu": 0.14,
                "cos_phi": 0.8,
                "vn_kv": 11.0,
            }
        ],
        relays=[_relay("R_EG", "b", "iec_standard_inverse", 400.0, 0.2, element="eg")],
    )
    out = clearing_times_from_relays(grid, {"b": 10000.0}, {"b": (10000.0,)})
    assert out["b"][0]["relay_current_a"] == pytest.approx(5248.64, abs=1.0)
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    row = res["rows"][0]
    assert row["clearing_source"] == "assumed"
    assert any("generator feeds the fault" in m and "may not trip at all" in m for m in res["messages"])


def test_max_vs_min_definite_time_and_messages():
    grid = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 300.0, mva_min=120.0)],
        relays=[_relay("R_51", "b", "definitive_time", 6000.0, 0.3, element="eg")],
    )
    res_max = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "case": "max"})
    res_min = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "case": "min"})
    assert res_max["rows"][0]["clearing_time_s"] == pytest.approx(0.35)
    assert res_max["rows"][0]["clearing_source"] == "tcc"
    assert res_min["rows"][0]["clearing_time_s"] == pytest.approx(2.0)
    assert res_min["rows"][0]["clearing_source"] == "assumed"
    assert any("maximum fault level only" in m for m in res_max["messages"])
    assert any("minimum fault level only" in m for m in res_min["messages"])
    assert any("earth-fault relay does not see a three-phase arc" in m for m in res_max["messages"])
    assert any("0.05 s is assumed" in m for m in res_max["messages"])


def test_definite_time_between_arcing_currents_and_dead_relay():
    s_sc = math.sqrt(3.0) * 0.48 * 45.0
    for pickup, exp_avg, src_avg, exp_min, src_min in (
        (24000.0, 0.35, "tcc", 0.35, "tcc"),
        (26000.0, 0.35, "tcc", 2.0, "assumed"),
        (30000.0, 2.0, "assumed", 2.0, "assumed"),
    ):
        grid = _grid(
            buses=[_bus("b", 0.48)],
            external_grids=[_ext("eg", "b", s_sc)],
            relays=[_relay("R1", "b", "definitive_time", pickup, 0.3, element="eg")],
        )
        res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
        row = res["rows"][0]
        assert (row["clearing_time_s"], row["clearing_source"]) == (pytest.approx(exp_avg), src_avg)
        assert (row["clearing_time_min_s"], row["clearing_source_min"]) == (pytest.approx(exp_min), src_min)
        if pickup == 26000.0:
            assert row["incident_energy_cal_cm2"] == pytest.approx(130.0, abs=0.5)
            assert any("R1" in m and "pickup 26000 A" in m for m in res["messages"])

    # Live relay beside one that never trips (no element set)
    both = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 150.0)],
        relays=[
            _relay("R_LIVE", "b", "iec_standard_inverse", 400.0, 0.1),
            _relay("R_DEAD", "b", "iec_standard_inverse", 50000.0, 0.1),
        ],
    )
    res_both = arc_flash_study(both, {"edition": "2018", "clearing_from_tcc": True})
    row_both = res_both["rows"][0]
    assert (row_both["clearing_time_s"], row_both["clearing_source"]) == (NO_TRIP_TIME_S, "assumed")
    assert (row_both["clearing_time_min_s"], row_both["clearing_source_min"]) == (NO_TRIP_TIME_S, "assumed")
    assert row_both["protecting_relay"] == "R_DEAD"
    assert row_both["relay_operating_time_s"] is None
    assert any("R_DEAD" in m and "not a calculated time" in m for m in res_both["messages"])


def test_feeder_relay_not_taken_for_incomer_relay():
    base = dict(
        buses=[_bus("b", 11.0), _bus("c", 11.0)],
        external_grids=[_ext("eg", "b", 150.0)],
        lines=[_line("L", "b", "c", 1.0)],
    )
    g_empty = _grid(**base, relays=[_relay("R_FDR", "b", "iec_standard_inverse", 100.0, 0.05)])
    res1 = arc_flash_study(g_empty, {"edition": "2018", "clearing_from_tcc": True})
    r1 = {r["bus_id"]: r for r in res1["rows"]}
    assert (r1["b"]["clearing_time_s"], r1["b"]["clearing_source"]) == (0.2, "assumed")
    assert (r1["c"]["clearing_time_s"], r1["c"]["clearing_source"]) == (0.2, "default")
    assert any("does not say which circuit" in m for m in res1["messages"])

    g_set = _grid(**base, relays=[_relay("R_FDR", "b", "iec_standard_inverse", 100.0, 0.05, element="L")])
    res2 = arc_flash_study(g_set, {"edition": "2018", "clearing_from_tcc": True})
    r2 = {r["bus_id"]: r for r in res2["rows"]}
    assert (r2["b"]["clearing_time_s"], r2["b"]["clearing_source"]) == (0.2, "default")
    assert r2["c"]["bolted_fault_ka"] == pytest.approx(5.832, abs=0.01)
    assert r2["c"]["relay_current_a"] == pytest.approx(5359.0, abs=5.0)
    assert r2["c"]["relay_current_min_a"] == pytest.approx(5292.0, abs=5.0)
    # 20x pickup engineering limit caps 5359 / 100 at M=20: 0.05*0.14/(20^0.02-1) + 0.05 = 0.1634 s.
    assert r2["c"]["clearing_time_s"] == pytest.approx(0.1634, abs=0.001)
    assert r2["c"]["clearing_time_min_s"] == pytest.approx(0.1634, abs=0.001)
    assert r2["c"]["clearing_source"] == "tcc"


def test_exposure_limit_option_and_validation():
    grid = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 150.0)],
        relays=[_relay("R1", "b", "iec_standard_inverse", 6000.0, 0.5, element="eg")],
    )
    res_off = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    row_off = res_off["rows"][0]
    assert row_off["clearing_time_s"] == pytest.approx(18.88, abs=0.05)
    assert row_off["clearing_time_min_s"] == pytest.approx(20.28, abs=0.05)
    assert row_off["incident_energy_cal_cm2"] == pytest.approx(181.1, abs=1.0)
    assert row_off["exposure_limited"] is False
    assert any("above 2 s" in m and "exposure limit" in m for m in res_off["messages"])

    res_on = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "max_exposure_s": 2.0})
    row_on = res_on["rows"][0]
    assert row_on["clearing_time_s"] == pytest.approx(2.0)
    assert row_on["clearing_time_min_s"] == pytest.approx(2.0)
    assert row_on["exposure_limited"] is True
    assert row_on["relay_operating_time_s"] == pytest.approx(18.83, abs=0.05)
    assert any("limited to the exposure limit of 2 s" in m for m in res_on["messages"])

    # Entered 5 s is never changed by max_exposure_s = 2
    res_ent = arc_flash_study(
        grid,
        {"edition": "2018", "clearing_from_tcc": True, "max_exposure_s": 2.0, "clearing_times": {"b": 5.0}},
    )
    assert res_ent["rows"][0]["clearing_time_s"] == pytest.approx(5.0)
    assert res_ent["rows"][0]["exposure_limited"] is False

    for bad in (0.0, -1.0):
        r = client.post(
            "/checks/arc-flash",
            json={"grid": grid.model_dump(mode="json"), "edition": "2018", "max_exposure_s": bad},
        )
        assert r.status_code == 400


# --------------------------------------------------------------------------- 2002 edition & Lee > 15 kV


def test_2002_edition_arcing_current_and_lee_above_15kv():
    s_sc = math.sqrt(3.0) * 0.48 * 45.0
    grid = _grid(
        buses=[_bus("b", 0.48)],
        external_grids=[_ext("eg", "b", s_sc)],
        relays=[_relay("R1", "b", "iec_extremely_inverse", 4000.0, 0.5, element="eg")],
    )
    res = arc_flash_study(grid, {"edition": "2002", "clearing_from_tcc": True})
    row = res["rows"][0]
    assert row["arcing_current_ka"] == pytest.approx(23.699, abs=0.002)
    assert row["reduced_arcing_current_ka"] == pytest.approx(20.144, abs=0.002)
    assert row["clearing_time_s"] == pytest.approx(1.692, abs=0.005)
    # Was 68.77: that value used the bolted current and divided by 4.184 (F54).
    # Now 1.5 * 10**(-0.668 + 1.081*lg(20.144) + 0.0011*25) * 1.692/0.2 * (610/455)**1.641.
    assert row["governing_case"] == "reduced"
    assert row["incident_energy_cal_cm2"] == pytest.approx(120.7, abs=0.2)
    assert row["clearing_source"] == "tcc"

    # 1-15 kV arcing current check
    assert arcing_current_2002(11.0, 13.1216) == pytest.approx((12.677,), abs=0.002)

    # Above 15 kV (33 kV, 20 kA, 0.2 s, 910 mm) uses Lee (~81.6 cal/cm2), not the empirical model
    lee = arc_flash_estimate(33.0, 20.0, 0.2, working_distance_mm=910.0)
    assert lee["model"].startswith("Lee")
    assert lee["incident_energy_cal_cm2"] == pytest.approx(81.6, abs=0.2)


# --------------------------------------------------------------------------- validation, parity, reports, example


def test_old_files_wrong_references_and_unused_relays():
    for fname in ("factory_substation.volt.json", "overloaded_feeder.volt.json"):
        g = VoltGrid.model_validate(json.loads((EXAMPLES / fname).read_text(encoding="utf-8")))
        assert all(r.element is None for r in g.relays)

    base = _grid(
        buses=[_bus("b", 11.0), _bus("c", 11.0)],
        external_grids=[_ext("eg", "b", 150.0)],
        lines=[_line("L", "b", "c", 1.0)],
    )
    with pytest.raises(ValueError, match="unknown element"):
        _grid(**base.model_dump(exclude={"relays"}), relays=[_relay("R", "b", "iec_standard_inverse", 100.0, 0.1, element="NOPE")])

    # Bus or load given as circuit: loads fine, reported in message; coupler relay on bar is unused.
    bad_el = _grid(
        buses=[_bus("b", 11.0), _bus("bay", 11.0, "node"), _bus("c", 11.0)],
        switches=[_sw("coup", "b", "bay")],
        external_grids=[_ext("eg", "bay", 150.0)],
        lines=[_line("L", "b", "c", 1.0)],
        loads=[{"id": "ld", "bus": "c", "p_mw": 1.0}],
        relays=[
            _relay("R_BUS", "b", "iec_standard_inverse", 100.0, 0.1, element="b"),
            _relay("R_MIS", "c", "iec_standard_inverse", 100.0, 0.1, element="eg"),
            _relay("R_UNUSED", "b", "iec_standard_inverse", 100.0, 0.1),
        ],
    )
    res = arc_flash_study(bad_el, {"edition": "2018", "clearing_from_tcc": True})
    msgs = "\n".join(res["messages"])
    assert "R_BUS is left out" in msgs and "not a supply line, transformer or source" in msgs
    assert "R_MIS is left out" in msgs and "does not end at its busbar" in msgs
    assert "Relays not used for arc flash: R_UNUSED." in msgs

    # Fault shares error fallback (generator without cos_phi under ANSI): "default" + reason message
    no_cosphi = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 100.0)],
        generators=[{"id": "gen", "bus": "b", "p_mw": 5.0, "sn_mva": 10.0, "xdss_pu": 0.15}],
        relays=[_relay("R1", "b", "iec_standard_inverse", 400.0, 0.2, element="eg")],
    )
    res_err = arc_flash_study(no_cosphi, {"edition": "2018", "clearing_from_tcc": True, "standard": "ANSI_C37"})
    assert res_err["rows"][0]["clearing_source"] == "default"
    assert any("rated power factor" in m and "cos_phi" not in m and "The real time and the arc energy can be higher." in m for m in res_err["messages"])


def test_api_labels_mcp_and_docx_agree():
    grid = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 150.0)],
        relays=[_relay("R1", "b", "iec_standard_inverse", 6000.0, 0.5, element="eg")],
    )
    for edition in ("2002", "2018"):
        payload = {"grid": grid.model_dump(mode="json"), "edition": edition, "clearing_from_tcc": True, "max_exposure_s": 2.0}
        api_res = client.post("/checks/arc-flash", json=payload).json()
        mcp_res = handle_arc_flash(payload)
        assert api_res == mcp_res
        assert all("bolted fault current" not in m for m in api_res["messages"])

    pdf_res = client.post(
        "/checks/arc-flash/labels",
        json={"grid": grid.model_dump(mode="json"), "edition": "2018", "clearing_from_tcc": True, "max_exposure_s": 2.0},
    )
    assert pdf_res.status_code == 200
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf_res.content)).pages)
    assert "2 s (from relay curve), limited to the exposure time" in " ".join(text.split())

    study = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "max_exposure_s": 2.0})
    doc = docx.Document(io.BytesIO(build_docx_report(grid, arc_flash=study)))
    doc_text = "\n".join(
        [*(p.text for p in doc.paragraphs), *(c.text for t in doc.tables for r in t.rows for c in r.cells)]
    )
    assert "2 s (from relay curve), limited to the exposure time" in doc_text
    assert "limited to the exposure limit of 2 s" in doc_text


def test_industrial_plant_iec_max_table():
    grid = VoltGrid.model_validate(json.loads((EXAMPLES / "industrial_plant.volt.json").read_text(encoding="utf-8")))
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "case": "max"})
    rows = {r["bus_id"]: r for r in res["rows"]}
    expected = {
        "B1_11": (18.22, "tcc", 1.717, 1.728),
        "B2_11": (17.76, "tcc", 1.717, 1.728),
        "SUB1_04": (83.17, "tcc", 1.218, 1.303),
        "SUB1_MCC1": (10.98, "assumed", 0.202, 0.226),
        "M1_11": (1.63, "tcc", 0.157, 0.157),
        "SUB1_11": (1.99, "tcc", 0.192, 0.192),
        "SUB6_11": (1.93, "tcc", 0.192, 0.192),
    }
    for bid, (energy, src, t_avg, t_min) in expected.items():
        assert rows[bid]["incident_energy_cal_cm2"] == pytest.approx(energy, abs=0.05)
        assert rows[bid]["clearing_source"] == src
        assert rows[bid]["clearing_time_s"] == pytest.approx(t_avg, abs=0.002)
        assert rows[bid]["clearing_time_min_s"] == pytest.approx(t_min, abs=0.002)
    assert any("42 more" in m for m in res["messages"])


# --------------------------------------------------------------------------- review regressions (arcflash-1..4)


def test_inverter_and_storage_behind_branch_or_upstream_of_relay():
    def _pv_grid(mode: str, sn_mva: float = 20.0) -> VoltGrid:
        buses = [_bus("bar", 11.0)]
        lines, trafos, sgs, stors = [], [], [], []
        relays = [_relay("R1", "bar", "definitive_time", 500.0, 0.1, element="eg")]
        if mode == "cable":
            buses.append(_bus("pvb", 11.0))
            lines.append(_line("cbl", "bar", "pvb", 0.1, r=0.1, x=0.1))
            sgs.append({"id": "pv", "bus": "pvb", "p_mw": 10.0, "sn_mva": sn_mva, "k_sc": 1.2})
        elif mode == "trafo":
            buses.append(_bus("pvb", 0.8))
            trafos.append(
                {
                    "id": "tr",
                    "hv_bus": "bar",
                    "lv_bus": "pvb",
                    "sn_mva": sn_mva,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.8,
                    "vk_percent": 6.0,
                    "vkr_percent": 0.5,
                }
            )
            sgs.append({"id": "pv", "bus": "pvb", "p_mw": 10.0, "sn_mva": sn_mva, "k_sc": 1.2})
        elif mode == "stor":
            buses.append(_bus("stb", 11.0))
            lines.append(_line("cbl", "bar", "stb", 0.1, r=0.1, x=0.1))
            stors.append({"id": "st", "bus": "stb", "p_mw": 0.0, "max_e_mwh": 20.0, "sn_mva": sn_mva})
        elif mode == "upstream":
            buses.append(_bus("dn", 11.0))
            lines.append(_line("L_ab", "bar", "dn", 0.1, r=0.1, x=0.1))
            sgs.append({"id": "pv", "bus": "bar", "p_mw": 10.0, "sn_mva": sn_mva, "k_sc": 1.2})
            relays = [_relay("R_FDR", "bar", "definitive_time", 500.0, 0.1, element="L_ab")]
        return _grid(
            buses=buses,
            external_grids=[_ext("eg", "bar", 100.0)],
            lines=lines,
            transformers=trafos,
            static_generators=sgs,
            storages=stors,
            relays=relays,
        )

    for mode in ("cable", "trafo", "stor"):
        res = arc_flash_study(_pv_grid(mode), {"edition": "2018", "clearing_from_tcc": True})
        row = next(r for r in res["rows"] if r["bus_id"] == "bar")
        assert (row["clearing_time_s"], row["clearing_source"]) == (pytest.approx(0.2), "assumed")
        assert any("inverters can feed the fault with more than 5 %" in m for m in res["messages"])
        assert any("Storages are not counted" in m for m in res["messages"]) == (mode == "stor")
        assert not any("Motors and inverters are counted" in m for m in res["messages"])

    # By hand the grid gives 100/(sqrt3*11) = 5.249 kA: IEC adds nothing for a battery, ANSI does.
    for standard, counted in ((None, False), ("ANSI_C37", True)):
        res = arc_flash_study(_pv_grid("stor"), {"edition": "2018", "clearing_from_tcc": True, "standard": standard})
        row = next(r for r in res["rows"] if r["bus_id"] == "bar")
        assert (row["bolted_fault_ka"] > 5.4) is counted
        assert any("Storages are not counted" in m for m in res["messages"]) is not counted

    # PV upstream of the relayed feeder is cleared by R_FDR -> "tcc" at dn.
    res_up = arc_flash_study(_pv_grid("upstream"), {"edition": "2018", "clearing_from_tcc": True})
    row_dn = next(r for r in res_up["rows"] if r["bus_id"] == "dn")
    assert (row_dn["clearing_time_s"], row_dn["clearing_source"]) == (pytest.approx(0.15), "tcc")

    # 3 MVA PV (< 5 % of Ib) behind a cable stays "tcc".
    res_small = arc_flash_study(_pv_grid("cable", sn_mva=3.0), {"edition": "2018", "clearing_from_tcc": True})
    row_sm = next(r for r in res_small["rows"] if r["bus_id"] == "bar")
    assert (row_sm["clearing_time_s"], row_sm["clearing_source"]) == (pytest.approx(0.15), "tcc")


def test_ansi_min_without_endtemp_matches_20c():
    def _line_grid(endtemp: float | None) -> VoltGrid:
        ln = _line("L", "a", "b", 1.0, r=0.1, x=0.3)
        if endtemp is not None:
            ln["endtemp_degree"] = endtemp
        return _grid(
            buses=[_bus("a", 11.0), _bus("b", 11.0)],
            external_grids=[_ext("eg", "a", 300.0, mva_min=200.0)],
            lines=[ln],
            relays=[_relay("R1", "a", "definitive_time", 1000.0, 1.0, element="L")],
        )

    res_none = arc_flash_study(_line_grid(None), {"edition": "2018", "clearing_from_tcc": True, "standard": "ANSI_C37", "case": "min"})
    res_20 = arc_flash_study(_line_grid(20.0), {"edition": "2018", "clearing_from_tcc": True, "standard": "ANSI_C37", "case": "min"})
    row_none = next(r for r in res_none["rows"] if r["bus_id"] == "b")
    row_20 = next(r for r in res_20["rows"] if r["bus_id"] == "b")
    assert (row_none["clearing_time_s"], row_none["clearing_source"]) == (pytest.approx(1.05), "tcc")
    assert row_none["incident_energy_cal_cm2"] == pytest.approx(row_20["incident_energy_cal_cm2"], rel=1e-9)


def test_two_parallel_three_winding_units_clear_from_hv_or_all_relays():
    def _t3(tid: str) -> dict:
        return {
            "id": tid,
            "hv_bus": "hv",
            "mv_bus": "mv",
            "lv_bus": "lv",
            "sn_hv_mva": 20.0,
            "sn_mv_mva": 20.0,
            "sn_lv_mva": 10.0,
            "vn_hv_kv": 33.0,
            "vn_mv_kv": 11.0,
            "vn_lv_kv": 6.6,
            "vk_hv_percent": 10.0,
            "vk_mv_percent": 8.0,
            "vk_lv_percent": 12.0,
            "vkr_hv_percent": 0.5,
            "vkr_mv_percent": 0.5,
            "vkr_lv_percent": 0.5,
        }

    hv_relays = [
        _relay("RhA", "hv", "definitive_time", 200.0, 0.3, element="TA"),
        _relay("RhB", "hv", "definitive_time", 200.0, 0.3, element="TB"),
    ]
    all_relays = [
        *hv_relays,
        _relay("RmA", "mv", "definitive_time", 200.0, 0.3, element="TA"),
        _relay("RmB", "mv", "definitive_time", 200.0, 0.3, element="TB"),
        _relay("RlA", "lv", "definitive_time", 200.0, 0.3, element="TA"),
        _relay("RlB", "lv", "definitive_time", 200.0, 0.3, element="TB"),
    ]
    for relays in (hv_relays, all_relays):
        g = _grid(
            buses=[_bus("hv", 33.0), _bus("mv", 11.0), _bus("lv", 6.6)],
            external_grids=[_ext("eg", "hv", 500.0)],
            transformers3w=[_t3("TA"), _t3("TB")],
            relays=relays,
        )
        res = arc_flash_study(g, {"edition": "2018", "clearing_from_tcc": True})
        rows = {r["bus_id"]: r for r in res["rows"]}
        assert (rows["lv"]["clearing_time_s"], rows["lv"]["clearing_source"]) == (pytest.approx(0.35), "tcc")
        assert (rows["mv"]["clearing_time_s"], rows["mv"]["clearing_source"]) == (pytest.approx(0.35), "tcc")
        assert not any("does not trip" in m or "no relay on the supply" in m for m in res["messages"])

    # A PV plant at 11 kV still feeds a 6.6 kV fault once the 33 kV sides are open, because the
    # 11 kV relays see no grid current. 0.1 s relays: 0.15 s would be too short, so 0.2 s is assumed.
    g_pv = _grid(
        buses=[_bus("hv", 33.0), _bus("mv", 11.0), _bus("lv", 6.6)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers3w=[_t3("TA"), _t3("TB")],
        static_generators=[{"id": "pv", "bus": "mv", "p_mw": 10.0, "sn_mva": 20.0, "k_sc": 1.2}],
        relays=[r | {"tms": 0.1} for r in all_relays[:4]],
    )
    res_pv = arc_flash_study(g_pv, {"edition": "2018", "clearing_from_tcc": True})
    lv_pv = next(r for r in res_pv["rows"] if r["bus_id"] == "lv")
    assert (lv_pv["clearing_time_s"], lv_pv["clearing_source"]) == (pytest.approx(0.2), "assumed")

    # With a second real source at 11 kV and no relay there, lv must stay "assumed".
    g_two = _grid(
        buses=[_bus("hv", 33.0), _bus("mv", 11.0), _bus("lv", 6.6)],
        external_grids=[_ext("eg_hv", "hv", 500.0), _ext("eg_mv", "mv", 100.0)],
        transformers3w=[_t3("TA"), _t3("TB")],
        relays=hv_relays,
    )
    res_two = arc_flash_study(g_two, {"edition": "2018", "clearing_from_tcc": True})
    lv_two = next(r for r in res_two["rows"] if r["bus_id"] == "lv")
    assert lv_two["clearing_source"] == "assumed"
    assert any("11 kV side" in m for m in res_two["messages"])


def test_multiple_non_tripping_relays_all_named():
    grid = _grid(
        buses=[_bus("b", 11.0)],
        external_grids=[_ext("eg", "b", 100.0)],
        relays=[
            _relay("R1", "b", "definitive_time", 9000.0, 0.2, element="eg"),
            _relay("R2", "b", "definitive_time", 9900.0, 0.2, element="eg"),
        ],
    )
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    no_trip_msgs = [m for m in res["messages"] if "does not trip" in m]
    assert len(no_trip_msgs) == 2
    assert any("R1" in m for m in no_trip_msgs)
    assert any("R2" in m for m in no_trip_msgs)


def _two_source_unit(relays: list[dict], *, hv_on: bool = True) -> VoltGrid:
    """40 MVA unit with a strong grid at 33 kV and a weak one at 11 kV."""
    return _grid(
        buses=[_bus("hv", 33.0), _bus("mv", 11.0), _bus("lv", 6.6)],
        external_grids=[_ext("eh", "hv", 800.0) | {"in_service": hv_on}, _ext("em", "mv", 40.0)],
        transformers3w=[
            {
                "id": "T", "hv_bus": "hv", "mv_bus": "mv", "lv_bus": "lv",
                "sn_hv_mva": 40.0, "sn_mv_mva": 40.0, "sn_lv_mva": 40.0,
                "vn_hv_kv": 33.0, "vn_mv_kv": 11.0, "vn_lv_kv": 6.6,
                "vk_hv_percent": 10.0, "vk_mv_percent": 8.0, "vk_lv_percent": 12.0,
                "vkr_hv_percent": 0.5, "vkr_mv_percent": 0.5, "vkr_lv_percent": 0.5,
            }
        ],
        relays=relays,
    )


def _lv_row(grid: VoltGrid) -> tuple[dict, list[str]]:
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    return next(r for r in res["rows"] if r["bus_id"] == "lv"), res["messages"]


def test_lv_relay_that_loses_current_when_the_hv_relay_opens_first():
    r_hv = _relay("Rh", "hv", "definitive_time", 200.0, 0.1, element="T")
    r_mv = _relay("Rm", "mv", "definitive_time", 500.0, 1.5, element="T")

    def r_lv(pickup: float, curve: str = "iec_very_inverse", tms: float = 0.1) -> dict:
        return _relay("Rl", "lv", curve, pickup, tms, element="T")

    # By hand on 40 MVA with c = 1.1 and the 33 kV side open: grid 1.1 pu, 11 to 6.6 kV 0.08 pu,
    # so 1.1 / 1.18 x 3499 A = 3.262 kA, below the pickup of 3500 A even without the arc.
    weak, _ = _lv_row(_two_source_unit([r_lv(3500.0)], hv_on=False))
    assert weak["bolted_fault_ka"] == pytest.approx(3.262, abs=0.01)
    assert weak["clearing_source"] == "assumed"

    # Rh opens at 0.15 s, before Rl has tripped at 0.27 s; Rl then sees less than its pickup.
    row, msgs = _lv_row(_two_source_unit([r_hv, r_lv(3500.0)]))
    assert (row["clearing_time_s"], row["clearing_source"]) == (NO_TRIP_TIME_S, "assumed")
    assert any("lv: relay Rl sees less current once a faster relay has opened" in m for m in msgs)

    # With a pickup of 1500 A it still trips, but later: at most 0.15 s + its time in the reduced
    # network + 0.05 s for the breaker.
    alone, _ = _lv_row(_two_source_unit([r_lv(1500.0, tms=0.3)], hv_on=False))
    slow, _ = _lv_row(_two_source_unit([r_hv, r_lv(1500.0, tms=0.3)]))
    assert slow["clearing_source"] == "assumed"
    assert slow["clearing_time_s"] == pytest.approx(0.15 + alone["clearing_time_s"], rel=0.06)
    assert slow["clearing_time_s"] >= 0.15 + alone["clearing_time_s"]

    # Certain: nothing opens first; a definite time does not depend on the current; Rl trips before
    # the breaker of Rh is open; Rm clears the 11 kV side after 1.5 s whatever Rl does.
    for relays, time_s in (
        ([r_lv(3500.0)], None),
        ([r_hv, r_lv(1500.0, "definitive_time", 0.5)], 0.55),
        ([r_hv, r_lv(3500.0, "definitive_time", 0.12)], 0.17),
        ([r_hv, r_mv, r_lv(3500.0)], 1.55),
    ):
        row, msgs = _lv_row(_two_source_unit(relays))
        assert row["clearing_source"] == "tcc"
        assert time_s is None or row["clearing_time_s"] == pytest.approx(time_s)
        assert not any("sees less current" in m for m in msgs)


def _with_upstream(where: str, relays: list[dict], **change) -> VoltGrid:
    """``_two_source_unit`` with a 33 kV line in front of T, or with a 6.6 kV cable behind it."""
    d = _two_source_unit([]).model_dump(mode="json")
    if where == "line":
        d["buses"].append(_bus("s", 33.0))
        d["external_grids"][0]["bus"] = "s"
        d["lines"] = [_line("LH", "s", "hv", 0.1)]
    if where == "cable":
        d["buses"].append(_bus("d", 6.6))
        d["lines"] = [_line("LD", "lv", "d", 0.05)]
    return VoltGrid.model_validate(d | {"relays": relays} | change)


@pytest.mark.parametrize("where", ["grid", "line", "cable"])
def test_relay_that_loses_current_when_a_relay_further_upstream_opens_first(where):
    # Same physics as above: at 0.15 s the 33 kV source is gone and what is left, at most
    # 3.262 kA by hand, is below the pickup of 3500 A.
    bus, element = {"grid": ("hv", "eh"), "line": ("s", "LH"), "cable": ("hv", "T")}[where]
    fault, last = ("d", "LD") if where == "cable" else ("lv", "T")

    def run(rl: dict, tms_up: float = 0.1, **change):
        rh = _relay("Rh", bus, "definitive_time", 200.0, tms_up, element=element)
        g = _with_upstream(where, [rh, rl], **change)
        res = arc_flash_study(g, {"edition": "2018", "clearing_from_tcc": True})
        row = next(r for r in res["rows"] if r["bus_id"] == fault)
        return row["clearing_time_s"], row["clearing_source"], res["messages"]

    inverse = _relay("Rl", "lv", "iec_very_inverse", 3500.0, 0.1, element=last)
    time_s, source, msgs = run(inverse)
    assert (time_s, source) == (NO_TRIP_TIME_S, "assumed")
    assert any(f"{fault}: relay Rl sees less current once a faster relay has opened" in m for m in msgs)

    # Certain: the upstream relay is slower, or Rl does not depend on the current.
    time_s, source, _ = run(inverse, tms_up=1.0)
    assert source == "tcc" and 0.25 < time_s < 0.40
    assert run(_relay("Rl", "lv", "definitive_time", 1500.0, 0.5, element=last))[:2] == (pytest.approx(0.55), "tcc")

    # Certain: without the 11 kV grid the 33 kV one is the only source, so its relay ends the arc.
    grids = _with_upstream(where, []).model_dump(mode="json")["external_grids"][:1]
    time_s, source, msgs = run(inverse, external_grids=grids)
    assert source == "tcc" and time_s < 0.45
    assert not any("sees less current" in m for m in msgs)


def test_two_parallel_upstream_relays_that_cut_the_only_source_are_certain():
    # LA opens at 0.15 s and leaves 1.1 x 11 / (sqrt3 x 1.13) = 6.2 kA; LB opens at 0.35 s and nothing is left,
    # so Rd (above its pickup only with both lines) is not needed and the arc ends after 0.35 s.
    def line(lid: str, km: float) -> dict:
        return _line(lid, "s", "b", km, r=0.0001, x=1.0)

    grid = _grid(
        buses=[_bus("s", 11.0), _bus("b", 11.0), _bus("d", 11.0)],
        external_grids=[_ext("eg", "s", 1000.0)],
        lines=[line("LA", 1.0), line("LB", 1.0), _line("LD", "b", "d", 0.01)],
        relays=[
            _relay("RA", "s", "definitive_time", 500.0, 0.1, element="LA"),
            _relay("RB", "s", "definitive_time", 500.0, 0.3, element="LB"),
            _relay("Rd", "b", "iec_very_inverse", 7500.0, 0.05, element="LD"),
        ],
    )
    res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True})
    row = next(r for r in res["rows"] if r["bus_id"] == "d")
    assert (row["clearing_time_s"], row["clearing_source"]) == (pytest.approx(0.35), "tcc")
    assert row["protecting_relay"] == "RB"


@pytest.mark.parametrize(
    ("kind", "standard"), [("pv", "ANSI_C37"), ("battery", "ANSI_C37"), ("battery", None)]
)
def test_inverter_without_rated_power_is_not_certain(kind, standard):
    # A unit giving 20 MW is rated at least 20 MVA: 1.2 x 20 / (sqrt3 x 11) = 1.26 kA, 24 % of the grid's 5.25 kA.
    def run(in_service: bool):
        unit = {"id": kind, "bus": "c", "in_service": in_service}
        extra = (
            {"static_generators": [unit | {"p_mw": 20.0}]}
            if kind == "pv"
            else {"storages": [unit | {"p_mw": -20.0, "max_e_mwh": 20.0}]}
        )
        grid = _grid(
            buses=[_bus("bar", 11.0), _bus("c", 11.0)],
            external_grids=[_ext("eg", "bar", 100.0)],
            lines=[_line("L", "bar", "c", 0.1)],
            relays=[_relay("R", "bar", "definitive_time", 500.0, 0.1, element="eg")],
            **extra,
        )
        res = arc_flash_study(grid, {"edition": "2018", "clearing_from_tcc": True, "standard": standard})
        row = next(r for r in res["rows"] if r["bus_id"] == "bar")
        return row, any(f"bar: the rated power of {kind} is missing" in m for m in res["messages"])

    row, named = run(True)
    assert (row["clearing_time_s"], row["clearing_source"], named) == (pytest.approx(0.2), "assumed", True)
    row, named = run(False)
    assert (row["clearing_time_s"], row["clearing_source"], named) == (pytest.approx(0.15), "tcc", False)


@pytest.mark.parametrize("fault", ["mv", "lv"])
def test_parallel_three_winding_units_when_the_winding_at_the_fault_opens_first(fault):
    """TA then still feeds the arc through its other winding and TB, with far less current in its 33 kV relay."""
    kv = {"mv": 11.0, "lv": 6.6}[fault]
    unit = _t3w_grid(relays=[]).model_dump(mode="json")["transformers3w"][0]

    def run(units, relays):
        g = _grid(
            buses=[_bus("hv", 33.0), _bus("mv", 11.0), _bus("lv", 6.6)],
            external_grids=[_ext("eg", "hv", 1000.0)],
            transformers3w=[unit | {"id": u} for u in units],
            relays=relays,
        )
        res = arc_flash_study(g, {"edition": "2018", "clearing_from_tcc": True})
        row = next(r for r in res["rows"] if r["bus_id"] == fault)
        return row["clearing_time_s"], row["clearing_source"]

    hv = [_relay(f"Rh{u}", "hv", "iec_very_inverse", 400.0, 0.15, element=u) for u in ("TA", "TB")]
    fast = _relay("Rf", fault, "definitive_time", 1000.0 * 11.0 / kv, 0.1, element="TA")
    before, source = run(["TA", "TB"], hv)
    assert source == "tcc"
    after, source = run(["TA", "TB"], [*hv, fast])
    assert source == "assumed" and after > before
    # One unit alone: its winding breaker ends the arc and nothing is delayed.
    assert run(["TA"], [hv[0], fast])[1] == "tcc"


def _relay_currents(grid: VoltGrid, fault_bus: str, sources: set[str]) -> dict[str, float]:
    shares = supply_fault_currents(_with_source_feeds(grid, sources), case="max")
    assert not shares.error
    at = {s.id: s.bus for s in (*grid.external_grids, *grid.generators)}
    return {sid: _relay_current_a(shares, sid, at[sid], fault_bus) for sid in sources}


def test_relays_on_generators_see_their_own_current_in_any_order():
    # Generator by hand: c Un / (sqrt(3) |K_G (R + jX''d)|), K_G = 1.1 / (1 + x''d sin phi), R = 0.07 X''d.
    gens = [
        {"id": gid, "bus": "A", "p_mw": 1.0, "sn_mva": s, "vn_kv": 11.0, "xdss_pu": 0.15, "cos_phi": 0.8}
        for gid, s in (("g1", 25.0), ("g2", 45.0))
    ]
    grid = _grid(buses=[_bus("A", 11.0)], external_grids=[_ext("net", "A", 400.0)], generators=gens)
    expected = {"net": 400e3 / (math.sqrt(3) * 11.0)}
    for g in gens:
        k_g = 1.1 / (1.0 + 0.15 * 0.6)
        z = k_g * 0.15 * 11.0**2 / g["sn_mva"] * math.hypot(1.0, 0.07)
        expected[g["id"]] = 1.1 * 11e3 / (math.sqrt(3) * z)
    for order in (gens, gens[::-1]):
        g = grid.model_copy(update={"generators": [x for o in order for x in grid.generators if x.id == o["id"]]})
        assert _relay_currents(g, "A", set(expected)) == pytest.approx(expected, rel=1e-3)
        assert _relay_currents(g, "A", {"g1"}) == pytest.approx({"g1": expected["g1"]}, rel=1e-3)


def test_relay_on_a_generator_with_its_own_unit_transformer_still_sees_a_current():
    unit = {
        "id": "T", "hv_bus": "H", "lv_bus": "A", "sn_mva": 63.0, "vn_hv_kv": 110.0, "vn_lv_kv": 11.0,
        "vk_percent": 12.0, "vkr_percent": 0.4, "vector_group": "YNd5", "shift_degree": 150.0,
        "tags": {"power_station_unit": "true"},
    }
    gen = {
        "id": "g", "bus": "A", "p_mw": 1.0, "sn_mva": 60.0, "vn_kv": 11.0, "xdss_pu": 0.15, "cos_phi": 0.8,
        "tags": {"power_station_trafo": "T"},
    }
    grid = _grid(
        buses=[_bus("H", 110.0), _bus("A", 11.0)], external_grids=[_ext("net", "H", 3000.0)],
        transformers=[unit], generators=[gen],
    )
    total_ka = {b: run_short_circuit(grid, case="max").short_circuit[b].ikss_ka for b in ("H", "A")}
    through_t = supply_fault_currents(grid, case="max").branch_a[("T", "A")]["A"]
    own = _relay_currents(grid, "A", {"g"})["g"]
    print(own, total_ka["A"] * 1e3, through_t)
    assert own + through_t == pytest.approx(total_ka["A"] * 1e3, rel=0.03)
