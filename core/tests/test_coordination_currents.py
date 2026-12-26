"""Tests for per-relay and per-pair fault currents in TCC coordination."""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import Switch, VoltGrid
from voltengine.checks.tcc import (
    _relay_current_a,
    _with_source_feeds,
    coordination_report,
    pair_fault_currents,
)
from voltengine.solvers.fault_shares import supply_fault_currents
from voltengine.solvers.studies import run_short_circuit

client = TestClient(app)


def _grid(**kw) -> VoltGrid:
    return VoltGrid.model_validate({"id": "g", "sn_mva": 100.0, **kw})


def _bus(bid: str, kv: float, kind: str = "busbar") -> dict:
    return {"id": bid, "name": bid, "vn_kv": kv, "kind": kind}


def _ext(eid: str, bus: str, mva_max: float = 500.0, rx: float = 0.1) -> dict:
    return {
        "id": eid,
        "bus": bus,
        "s_sc_max_mva": mva_max,
        "s_sc_min_mva": mva_max,
        "rx_max": rx,
        "rx_min": rx,
        "x0x_max": 1.0,
        "r0x0_max": 0.1,
    }


def _trafo(
    tid: str,
    hv: str,
    lv: str,
    *,
    sn: float = 10.0,
    vn_hv: float = 33.0,
    vn_lv: float = 11.0,
    vk: float = 10.0,
    vkr: float = 0.5,
    parallel: int = 1,
    in_service: bool = True,
) -> dict:
    return {
        "id": tid,
        "hv_bus": hv,
        "lv_bus": lv,
        "sn_mva": sn,
        "vn_hv_kv": vn_hv,
        "vn_lv_kv": vn_lv,
        "vk_percent": vk,
        "vkr_percent": vkr,
        "parallel": parallel,
        "in_service": in_service,
    }


def _line(lid: str, a: str, b: str, km: float = 1.0, r: float = 0.1, x: float = 0.3) -> dict:
    return {
        "id": lid,
        "from_bus": a,
        "to_bus": b,
        "length_km": km,
        "r_ohm_per_km": r,
        "x_ohm_per_km": x,
        "c_nf_per_km": 0.0,
        "max_i_ka": 0.5,
    }


def _sw(sid: str, bus: str, element: str, element_type: str = "bus", closed: bool = True) -> dict:
    return {
        "id": sid,
        "bus": bus,
        "element": element,
        "element_type": element_type,
        "closed": closed,
    }


def _relay(rid: str, bus: str, curve: str, pickup: float, tms: float, element: str | None = None) -> dict:
    d: dict = {"id": rid, "bus": bus, "curve": curve, "pickup_a": pickup, "tms": tms}
    if element is not None:
        d["element"] = element
    return d


def _sc_currents(grid: VoltGrid) -> dict[str, float]:
    sc = run_short_circuit(grid, fault="3ph", case="max")
    assert sc.converged, sc.messages
    return {bid: row.ikss_ka * 1000.0 for bid, row in (sc.short_circuit or {}).items()}


def test_hv_and_lv_relay_of_one_transformer() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv")],
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.4, element="T1"),
            _relay("R_LV", "lv", "iec_very_inverse", 800.0, 0.15, element="T1"),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_HV", "downstream_relay": "R_LV", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)
    shares = supply_fault_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    up_a, down_a, pair_msgs = rfc.pairs["P1"]

    assert down_a == pytest.approx(currents["lv"], rel=1e-4)
    assert down_a == pytest.approx(shares.branch_a["T1", "lv"]["lv"], rel=1e-6)
    assert up_a == pytest.approx(down_a / 3.0, rel=1e-6)
    assert up_a == pytest.approx(shares.branch_a["T1", "hv"]["lv"], rel=1e-6)
    assert pair_msgs == []
    assert rfc.own["R_HV"] == pytest.approx(currents["hv"], rel=1e-4)
    assert rfc.own["R_LV"] == pytest.approx(currents["lv"], rel=1e-4)
    assert any("two-phase fault behind a delta-star" in m for m in rfc.messages)

    report = coordination_report(grid, currents, rfc)
    pair = report["pairs"][0]
    assert pair["fault_current_a"] == pytest.approx(currents["lv"])
    assert pair["upstream_current_a"] == pytest.approx(up_a)
    assert pair["downstream_current_a"] == pytest.approx(down_a)
    assert pair["pass"] is True


def test_two_parallel_transformers_incomer_upstream_and_downstream() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0), _bus("fdr", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv"), _trafo("T2", "hv", "lv")],
        lines=[_line("L_OUT", "lv", "fdr")],
        relays=[
            _relay("R_HV1", "hv", "iec_standard_inverse", 400.0, 0.3, element="T1"),
            _relay("R_LV1", "lv", "iec_standard_inverse", 800.0, 0.2, element="T1"),
            _relay("R_FDR", "lv", "iec_very_inverse", 600.0, 0.1, element="L_OUT"),
        ],
        coordination_pairs=[
            {"id": "P_OUT", "upstream_relay": "R_HV1", "downstream_relay": "R_FDR", "required_cti_s": 0.30},
            {"id": "P_INC", "upstream_relay": "R_HV1", "downstream_relay": "R_LV1", "required_cti_s": 0.30},
        ],
    )
    currents = _sc_currents(grid)
    shares = supply_fault_currents(grid)
    rfc = pair_fault_currents(grid, currents)

    # Downstream outgoing feeder carries the full bolted LV fault; HV incomer on T1 carries half / 3.
    up_out, down_out, _ = rfc.pairs["P_OUT"]
    assert down_out == pytest.approx(currents["lv"], rel=1e-4)
    assert up_out == pytest.approx(down_out / 6.0, rel=1e-4)
    assert up_out == pytest.approx(shares.branch_a["T1", "hv"]["lv"], rel=1e-6)

    # Downstream LV incomer on T1 carries half the bolted LV fault; HV incomer carries LV1 / 3.
    up_inc, down_inc, _ = rfc.pairs["P_INC"]
    assert down_inc == pytest.approx(currents["lv"] / 2.0, rel=1e-4)
    assert up_inc == pytest.approx(down_inc / 3.0, rel=1e-6)
    assert rfc.own["R_LV1"] == pytest.approx(down_inc)
    assert rfc.own["R_FDR"] == pytest.approx(currents["lv"])


def test_parallel_transformers_false_pass_before_now_fails() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv", parallel=2)],
        relays=[
            _relay("R_UP", "hv", "definitive_time", 500.0, 0.65, element="T1"),
            _relay("R_DN", "lv", "iec_standard_inverse", 1000.0, 0.1, element="T1"),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_UP", "downstream_relay": "R_DN", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)

    # Old/fallback busbar-current assumption falsely passes (~8.1 kA at R_DN -> ~0.33 s, margin ~0.32 s).
    fallback_report = coordination_report(grid, currents)
    assert fallback_report["pairs"][0]["pass"] is True

    # Each parallel unit carries half (~4.05 kA -> ~0.49 s), so margin (~0.16 s) < 0.30 s fails.
    # The upstream relay is taken at both units together: the faster case, safe for the verdict.
    rfc = pair_fault_currents(grid, currents)
    report = coordination_report(grid, currents, rfc)
    pair = report["pairs"][0]
    assert pair["downstream_current_a"] == pytest.approx(currents["lv"] / 2.0, rel=1e-4)
    assert pair["upstream_current_a"] == pytest.approx(pair["downstream_current_a"] * 2.0 / 3.0, rel=1e-6)
    assert pair["margin_s"] < 0.30
    assert pair["pass"] is False
    assert report["all_pairs_pass"] is False
    assert any("2 parallel circuits" in m for m in pair["messages"])


def test_relay_on_external_grid() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv")],
        relays=[
            _relay("R_EG", "hv", "iec_standard_inverse", 400.0, 0.4, element="eg"),
            _relay("R_LV", "lv", "iec_very_inverse", 800.0, 0.15, element="T1"),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_EG", "downstream_relay": "R_LV", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)
    shares = supply_fault_currents(_with_source_feeds(grid, {"eg"}))
    rfc = pair_fault_currents(grid, currents)
    up_a, down_a, _ = rfc.pairs["P1"]

    assert up_a == pytest.approx(_relay_current_a(shares, "eg", "hv", "lv"), rel=1e-6)
    assert up_a == pytest.approx(down_a / 3.0, rel=1e-4)
    assert rfc.own["R_EG"] == pytest.approx(currents["hv"], rel=1e-3)


def test_upstream_relay_on_another_branch_sees_no_current() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("sub1", 11.0), _bus("sub2", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "sub1"), _trafo("T2", "hv", "sub2")],
        relays=[
            _relay("R_T1", "hv", "iec_standard_inverse", 400.0, 0.4, element="T1"),
            _relay("R_T2", "sub2", "iec_very_inverse", 600.0, 0.2, element="T2"),
        ],
        coordination_pairs=[
            {"id": "P_BAD", "upstream_relay": "R_T1", "downstream_relay": "R_T2", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    report = coordination_report(grid, currents, rfc)
    pair = report["pairs"][0]

    assert pair["upstream_current_a"] == 0.0
    assert pair["upstream_time_s"] is None
    assert pair["pass"] is False
    assert any("sees no current" in m and "cannot back up" in m for m in pair["messages"])


def test_island_bus_without_and_with_synthetic_fault_current() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0), _bus("isl", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv")],
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.4, element="T1"),
            _relay("R_HV_NOEL", "hv", "iec_standard_inverse", 400.0, 0.4),
            _relay("R_ISL", "isl", "iec_very_inverse", 200.0, 0.2),
        ],
        coordination_pairs=[
            {"id": "P_ISL", "upstream_relay": "R_HV", "downstream_relay": "R_ISL", "required_cti_s": 0.30},
            {"id": "P_ISL_NOEL", "upstream_relay": "R_HV_NOEL", "downstream_relay": "R_ISL", "required_cti_s": 0.30},
        ],
    )
    # Without fault current on the island
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    report = coordination_report(grid, currents, rfc)
    for pair in report["pairs"]:
        assert pair["upstream_current_a"] is None
        assert pair["downstream_current_a"] is None
        assert pair["pass"] is False
        assert pair["messages"] == ["No fault current at isl."]

    # With synthetic fault current on the island, main-grid upstream relays see 0 A
    rfc_syn = pair_fault_currents(grid, {**currents, "isl": 3000.0})
    for pid in ("P_ISL", "P_ISL_NOEL"):
        up_a, down_a, msgs = rfc_syn.pairs[pid]
        assert up_a == 0.0
        assert down_a == 3000.0
        assert any("sees no current" in m for m in msgs)


def test_relays_without_element_at_two_voltages() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv")],
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.4),
            _relay("R_LV", "lv", "iec_very_inverse", 800.0, 0.15),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_HV", "downstream_relay": "R_LV", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    up_a, down_a, msgs = rfc.pairs["P1"]

    assert down_a == pytest.approx(currents["lv"])
    assert up_a == pytest.approx(currents["lv"] * 11.0 / 33.0)
    assert any("R_HV does not say which circuit" in m for m in msgs)
    assert any("R_LV does not say which circuit" in m for m in msgs)
    assert any("two-phase fault behind a delta-star" in m for m in rfc.messages)


def test_element_that_does_not_end_at_busbar() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0), _bus("sub", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv")],
        lines=[_line("L_SUB", "lv", "sub")],
        relays=[
            _relay("R_BAD_UP", "hv", "iec_standard_inverse", 400.0, 0.4, element="L_SUB"),
            _relay("R_BAD_DN", "sub", "iec_very_inverse", 400.0, 0.2, element="T1"),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_BAD_UP", "downstream_relay": "R_BAD_DN", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    up_a, down_a, msgs = rfc.pairs["P1"]

    assert up_a is None
    assert down_a is None
    assert any("R_BAD_UP is not checked: circuit L_SUB does not end at its busbar." in m for m in msgs)
    assert any("R_BAD_DN is not checked: circuit T1 does not end at its busbar." in m for m in msgs)


def test_closed_bus_switch_between_relay_bus_and_terminal() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("hv_t", 33.0, "node"), _bus("lv", 11.0), _bus("lv_t", 11.0, "node")],
        external_grids=[_ext("eg", "hv", 500.0)],
        switches=[_sw("sw_hv", "hv", "hv_t"), _sw("sw_lv", "lv", "lv_t")],
        transformers=[_trafo("T1", "hv_t", "lv_t")],
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.4, element="T1"),
            _relay("R_LV", "lv", "iec_very_inverse", 800.0, 0.15, element="T1"),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_HV", "downstream_relay": "R_LV", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    up_a, down_a, msgs = rfc.pairs["P1"]

    assert down_a == pytest.approx(currents["lv"], rel=1e-4)
    assert up_a == pytest.approx(down_a / 3.0, rel=1e-6)
    assert msgs == []


def test_open_ring_line_as_outgoing_feeder_vs_open_at_own_terminal() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("b1", 11.0), _bus("b2", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "b1"), _trafo("T2", "hv", "b2")],
        lines=[_line("L_RING", "b1", "b2")],
        switches=[_sw("sw_far", "b2", "L_RING", element_type="line", closed=False)],
        relays=[
            _relay("R_T1", "hv", "iec_standard_inverse", 400.0, 0.4, element="T1"),
            _relay("R_RING", "b1", "iec_very_inverse", 600.0, 0.15, element="L_RING"),
        ],
        coordination_pairs=[
            {"id": "P_RING", "upstream_relay": "R_T1", "downstream_relay": "R_RING", "required_cti_s": 0.30}
        ],
    )
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    up_a, down_a, msgs = rfc.pairs["P_RING"]

    # Open switch is at far end (b2), so R_RING at b1 sees the full bolted fault at b1.
    assert down_a == pytest.approx(currents["b1"], rel=1e-4)
    assert up_a == pytest.approx(down_a / 3.0, rel=1e-6)
    assert msgs == []

    # Open switch at R_RING's own terminal (b1) -> not checked.
    open_own = grid.model_copy(
        update={
            "switches": [
                Switch.model_validate(
                    _sw("sw_own", "b1", "L_RING", element_type="line", closed=False)
                )
            ]
        }
    )
    rfc_own = pair_fault_currents(open_own, _sc_currents(open_own))
    up_o, down_o, msgs_o = rfc_own.pairs["P_RING"]
    assert down_o is None
    assert up_o is not None
    assert any("is out of service or open at its busbar" in m for m in msgs_o)


def test_coordination_report_with_only_bus_currents() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "lv")],
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.4, element="T1"),
            _relay("R_LV", "lv", "iec_very_inverse", 800.0, 0.15, element="T1"),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_HV", "downstream_relay": "R_LV", "required_cti_s": 0.30}
        ],
    )
    bus_currents = {"hv": 6000.0, "lv": 9000.0}
    report = coordination_report(grid, bus_currents)
    pair = report["pairs"][0]

    assert pair["fault_current_a"] == 9000.0
    assert pair["downstream_current_a"] == 9000.0
    assert pair["upstream_current_a"] == pytest.approx(9000.0 * 11.0 / 33.0)
    assert pair["messages"] == []
    assert len(report["messages"]) == 1
    assert "converted by the voltage ratio" in report["messages"][0]
    # A pair whose relays are not connected cannot pass here either.
    split = grid.model_copy(update={"transformers": []})
    apart = coordination_report(split, bus_currents)["pairs"][0]
    assert (apart["upstream_current_a"], apart["pass"]) == (0.0, False)
    assert "sees no current" in apart["messages"][0]
    relays = {r["id"]: r for r in report["relays"]}
    assert relays["R_HV"]["relay_current_a"] == 6000.0
    assert relays["R_LV"]["relay_current_a"] == 9000.0


def test_shares_error_fallback_and_motor_message() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("lv", 11.0)],
        external_grids=[{**_ext("eg", "hv", 500.0), "s_sc_max_mva": None}],
        transformers=[_trafo("T1", "hv", "lv")],
        motors=[{"id": "M1", "bus": "lv", "pn_mech_mw": 1.0, "vn_kv": 11.0}],
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 400.0, 0.4, element="T1"),
            _relay("R_LV", "lv", "iec_very_inverse", 800.0, 0.15, element="T1"),
        ],
        coordination_pairs=[
            {"id": "P1", "upstream_relay": "R_HV", "downstream_relay": "R_LV", "required_cti_s": 0.30}
        ],
    )
    rfc = pair_fault_currents(grid, {"hv": 6000.0, "lv": 9000.0})
    up_a, down_a, _ = rfc.pairs["P1"]
    assert down_a == 9000.0
    assert up_a == pytest.approx(3000.0)
    assert any("could not be calculated" in m and "voltage ratio" in m for m in rfc.messages)
    assert any("Motor current is counted for the relay of an outgoing circuit" in m for m in rfc.messages)


def test_parallel_count_is_read_on_the_safe_side_for_each_relay() -> None:
    """One relay for both cables or one per cable is not in the file, so neither may give a false pass."""
    grid = _grid(
        buses=[_bus("a", 11.0), _bus("b", 11.0), _bus("c", 11.0)],
        external_grids=[_ext("eg", "a", 200.0)],
        lines=[{**_line("L2", "a", "b"), "parallel": 2}, _line("L1", "b", "c")],
        relays=[
            _relay("R_UP", "a", "iec_standard_inverse", 600.0, 0.22, element="L2"),
            _relay("R_MID", "b", "iec_standard_inverse", 600.0, 0.1, element="L2"),
            _relay("R_DN", "b", "iec_standard_inverse", 300.0, 0.1, element="L1"),
        ],
        coordination_pairs=[
            {"id": "UP", "upstream_relay": "R_UP", "downstream_relay": "R_DN"},
            {"id": "DN", "upstream_relay": "R_UP", "downstream_relay": "R_MID"},
        ],
    )
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    up, down, notes = rfc.pairs["UP"]
    assert (up, down) == (pytest.approx(currents["b"], rel=1e-4), pytest.approx(currents["b"], rel=1e-4))
    assert len(notes) == 1 and "all of them together" in notes[0]
    assert rfc.pairs["DN"][1] == pytest.approx(currents["b"] / 2.0, rel=1e-4)


def test_tcc_endpoint_fields_with_and_without_fault_currents() -> None:
    payload_grid = {
        "id": "g",
        "sn_mva": 100.0,
        "buses": [_bus("hv", 33.0), _bus("lv", 11.0)],
        "external_grids": [_ext("eg", "hv", 500.0)],
        "transformers": [_trafo("T1", "hv", "lv", parallel=2)],
        "relays": [
            _relay("R_UP", "hv", "definitive_time", 500.0, 0.65, element="T1"),
            _relay("R_DN", "lv", "iec_standard_inverse", 1000.0, 0.1, element="T1"),
        ],
        "coordination_pairs": [
            {"id": "P1", "upstream_relay": "R_UP", "downstream_relay": "R_DN", "required_cti_s": 0.30}
        ],
    }

    # Without fault_currents_a: runs SC + pair_fault_currents, so parallel units fail.
    res_auto = client.post("/checks/tcc", json={"grid": payload_grid})
    assert res_auto.status_code == 200
    body_auto = res_auto.json()
    pair_auto = body_auto["pairs"][0]
    assert pair_auto["downstream_current_a"] == pytest.approx(pair_auto["fault_current_a"] / 2.0, rel=1e-4)
    assert pair_auto["upstream_current_a"] == pytest.approx(pair_auto["downstream_current_a"] * 2.0 / 3.0, rel=1e-6)
    assert pair_auto["pass"] is False
    assert body_auto["all_pairs_pass"] is False
    assert any("2 parallel circuits" in m for m in pair_auto["messages"])
    assert any("two-phase fault behind a delta-star" in m for m in body_auto["messages"])
    relays_auto = {r["id"]: r for r in body_auto["relays"]}
    assert relays_auto["R_DN"]["relay_current_a"] == pytest.approx(pair_auto["downstream_current_a"])

    # With fault_currents_a: uses voltage-ratio fallback.
    res_manual = client.post(
        "/checks/tcc",
        json={"grid": payload_grid, "fault_currents_a": {"hv": 6000.0, "lv": 9000.0}},
    )
    assert res_manual.status_code == 200
    body_manual = res_manual.json()
    pair_manual = body_manual["pairs"][0]
    assert pair_manual["fault_current_a"] == 9000.0
    assert pair_manual["downstream_current_a"] == 9000.0
    assert pair_manual["upstream_current_a"] == pytest.approx(3000.0)
    assert pair_manual["pass"] is True
    assert len(body_manual["messages"]) == 1


def test_relay_on_a_switch_is_not_given_a_guessed_current() -> None:
    """A closed coupler carries half of this fault: neither 0 A nor the whole current is right."""
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("a", 11.0), _bus("b", 11.0), _bus("c", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "a"), _trafo("T2", "hv", "b")],
        lines=[_line("L", "b", "c")],
        switches=[_sw("cp", "a", "b"), _sw("cb", "b", "L", "line")],
        relays=[
            _relay("R_HV", "hv", "iec_standard_inverse", 200.0, 0.4, element="T1"),
            _relay("R_CP", "b", "iec_standard_inverse", 300.0, 0.3, element="cp"),
            _relay("R_CB", "b", "iec_standard_inverse", 300.0, 0.1, element="cb"),
            _relay("R_L", "b", "iec_standard_inverse", 300.0, 0.1, element="L"),
        ],
        coordination_pairs=[
            {"id": "CP_UP", "upstream_relay": "R_CP", "downstream_relay": "R_L"},
            {"id": "CP_DOWN", "upstream_relay": "R_HV", "downstream_relay": "R_CP"},
            {"id": "CB_DOWN", "upstream_relay": "R_HV", "downstream_relay": "R_CB"},
        ],
    )
    currents = _sc_currents(grid)
    rfc = pair_fault_currents(grid, currents)
    assert rfc.pairs["CP_UP"][0] is None
    assert rfc.pairs["CP_DOWN"][1] is None
    assert rfc.pairs["CB_DOWN"][1] is None
    for _up, _down, notes in rfc.pairs.values():
        assert any("is a switch" in m for m in notes)
        assert not any("sees no current" in m for m in notes)
    assert not any(p["pass"] for p in coordination_report(grid, currents, rfc)["pairs"])


def test_feeder_with_a_generator_behind_it_says_which_current_is_used() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("a", 11.0), _bus("b", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "a")],
        lines=[_line("L", "a", "b")],
        generators=[
            {"id": "G", "bus": "b", "p_mw": 1.0, "sn_mva": 3.0, "xdss_pu": 0.2, "cos_phi": 0.8, "vn_kv": 11.0}
        ],
        relays=[
            _relay("R_UP", "hv", "iec_standard_inverse", 200.0, 0.4, element="T1"),
            _relay("R_L", "a", "iec_standard_inverse", 300.0, 0.2, element="L"),
        ],
        coordination_pairs=[{"id": "P", "upstream_relay": "R_UP", "downstream_relay": "R_L"}],
    )
    currents = _sc_currents(grid)
    _up, down, notes = pair_fault_currents(grid, currents).pairs["P"]
    assert down < 0.25 * currents["a"]
    assert len(notes) == 1
    assert f"{down:.0f} A that L feeds into the busbar" in notes[0]
    assert f"{currents['a'] - down:.0f} A, which is not checked" in notes[0]


def test_inverter_current_is_named_and_not_called_zero() -> None:
    grid = _grid(
        buses=[_bus("hv", 33.0), _bus("a", 11.0), _bus("b", 11.0)],
        external_grids=[_ext("eg", "hv", 500.0)],
        transformers=[_trafo("T1", "hv", "a")],
        lines=[_line("L", "a", "b")],
        static_generators=[{"id": "PV", "bus": "a", "p_mw": 5.0, "sn_mva": 5.0, "k_sc": 1.2}],
        relays=[
            _relay("R_PV", "a", "iec_standard_inverse", 100.0, 0.4, element="PV"),
            _relay("R_L", "a", "iec_standard_inverse", 300.0, 0.2, element="L"),
        ],
        coordination_pairs=[{"id": "P", "upstream_relay": "R_PV", "downstream_relay": "R_L"}],
    )
    rfc = pair_fault_currents(grid, _sc_currents(grid))
    up, _down, notes = rfc.pairs["P"]
    assert up is None
    assert notes == ["Relay R_PV is not checked: the current of inverter PV is not calculated."]
    assert any("Inverter current is counted" in m for m in rfc.messages)
