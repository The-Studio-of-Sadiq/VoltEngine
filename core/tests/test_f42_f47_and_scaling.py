"""Tests for F47 (synchronous motors in IEC 60909 / LF), F42 (three-winding units in N-1 / SCOPF / callers), and scaling=0."""

from __future__ import annotations

import math

import pytest

from voltengine.cgm.models import (
    Bus,
    ExternalGrid,
    Generator,
    Line,
    Load,
    Motor,
    StaticGenerator,
    Transformer3W,
    VoltGrid,
)
from voltengine.reporting.compliance import _build_load_flow_rows
from voltengine.reporting.dashboard import build_dashboard
from voltengine.reporting.results_export import STUDY_SHEETS, results_to_rows
from voltengine.solvers.ansi_c37010 import run_c37010_short_circuit
from voltengine.solvers.areas import area_summary
from voltengine.solvers.contingency import run_contingencies
from voltengine.solvers.curves import pv_curve
from voltengine.solvers.raw_export import grid_to_raw_text
from voltengine.solvers.scopf import _run_scopf_heuristic, run_scopf_lp
from voltengine.solvers.studies import run_load_flow, run_short_circuit
from voltengine.solvers.timeseries import run_time_series


# --------------------------------------------------------------------------- F47 helpers


def _sync_motor(
    mid: str = "m",
    bus: str = "A",
    pn_mw: float = 4.0,
    cos_phi: float = 0.9,
    eff: float = 96.0,
    xdss_pu: float | None = 0.2,
    vn_kv: float | None = 11.0,
    rx: float | None = None,
    **kw,
) -> Motor:
    return Motor(
        id=mid,
        bus=bus,
        kind="synchronous",
        pn_mech_mw=pn_mw,
        cos_phi=cos_phi,
        efficiency_percent=eff,
        xdss_pu=xdss_pu,
        vn_kv=vn_kv,
        rx=rx,
        **kw,
    )


def _base_motor_grid(
    *,
    motors: list[Motor] | None = None,
    generators: list[Generator] | None = None,
    lines: list[Line] | None = None,
    buses: list[Bus] | None = None,
    switches: list | None = None,
    rx_max: float = 0.1,
    s_sc_max_mva: float = 250.0,
    s_sc_min_mva: float = 200.0,
    vn_kv: float = 11.0,
    x0x_max: float | None = None,
    r0x0_max: float | None = None,
) -> VoltGrid:
    return VoltGrid(
        id="f47",
        sn_mva=100.0,
        buses=buses or [Bus(id="A", vn_kv=vn_kv)],
        external_grids=[
            ExternalGrid(
                id="eg",
                bus="A",
                vm_pu=1.0,
                s_sc_max_mva=s_sc_max_mva,
                s_sc_min_mva=s_sc_min_mva,
                rx_max=rx_max,
                rx_min=rx_max,
                x0x_max=x0x_max,
                r0x0_max=r0x0_max,
            )
        ],
        lines=lines or [],
        generators=generators or [],
        motors=motors if motors is not None else [_sync_motor(vn_kv=vn_kv)],
        switches=switches or [],
    )


# --------------------------------------------------------------------------- F47 tests


def test_f47_iec_max_3ph_single_sync_motor_at_grid_bus():
    grid = _base_motor_grid()
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged, res.messages
    assert res.short_circuit["A"].ikss_ka == pytest.approx(14.4387, abs=1e-4)
    assert res.short_circuit["A"].ip_ka == pytest.approx(35.775, rel=1e-3)
    assert any("voltage regulation assumed" in m for m in res.messages)


def test_f47_motor_behind_line_fault_at_both_ends():
    grid = _base_motor_grid(
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
        lines=[
            Line(
                id="L",
                from_bus="A",
                to_bus="B",
                length_km=1.0,
                r_ohm_per_km=0.2,
                x_ohm_per_km=0.6,
                max_i_ka=1.0,
            )
        ],
        motors=[_sync_motor(bus="B")],
    )
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged, res.messages
    assert res.short_circuit["A"].ikss_ka == pytest.approx(14.3024, abs=1e-4)
    assert res.short_circuit["B"].ikss_ka == pytest.approx(7.3396, abs=1e-4)


def test_f47_different_machines_on_one_bus_order_and_bus_switch():
    m1 = _sync_motor("m1", "A", pn_mw=4.0, cos_phi=0.9, eff=96.0, xdss_pu=0.2, vn_kv=11.0)
    m2 = _sync_motor("m2", "A", pn_mw=6.0, cos_phi=0.8, eff=95.0, xdss_pu=0.3, vn_kv=10.0)
    gen = Generator(id="g", bus="A", p_mw=8.0, sn_mva=12.0, xdss_pu=0.12, cos_phi=0.85, vn_kv=10.5)

    for order in ([m1, m2], [m2, m1]):
        g = _base_motor_grid(motors=order, generators=[gen])
        res = run_short_circuit(g, fault="3ph", case="max")
        assert res.converged, res.messages
        assert res.short_circuit["A"].ikss_ka == pytest.approx(22.0572, abs=1e-4)

    # Second motor on bus A2 joined by a closed bus switch.
    m2_sw = _sync_motor("m2", "A2", pn_mw=6.0, cos_phi=0.8, eff=95.0, xdss_pu=0.3, vn_kv=10.0)
    g_sw = VoltGrid.model_validate(
        {
            **_base_motor_grid(
                buses=[Bus(id="A", vn_kv=11.0), Bus(id="A2", vn_kv=11.0)],
                motors=[m1, m2_sw],
                generators=[gen],
            ).model_dump(mode="json"),
            "switches": [{"id": "sw", "bus": "A", "element": "A2", "element_type": "bus", "closed": True}],
        }
    )
    res_sw = run_short_circuit(g_sw, fault="3ph", case="max")
    assert res_sw.converged
    assert res_sw.short_circuit["A"].ikss_ka == pytest.approx(22.0572, abs=1e-4)
    assert res_sw.short_circuit["A2"].ikss_ka == pytest.approx(22.0572, abs=1e-4)


def test_f47_peak_current_keeps_grid_own_rx():
    grid = _base_motor_grid(rx_max=0.02)
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged
    assert res.short_circuit["A"].ikss_ka == pytest.approx(14.4378, abs=1e-4)
    assert res.short_circuit["A"].ip_ka == pytest.approx(39.415, rel=1e-3)


def test_f47_entered_rx_above_iec_value_is_not_used():
    g_high = _base_motor_grid(motors=[_sync_motor(rx=0.2)])
    res_high = run_short_circuit(g_high, fault="3ph", case="max")
    assert res_high.converged
    assert res_high.short_circuit["A"].ikss_ka == pytest.approx(14.4387, abs=1e-4)
    assert res_high.short_circuit["A"].ip_ka == pytest.approx(35.775, rel=1e-3)
    assert any("R/X for the peak current" in msg and "m" in msg for msg in res_high.messages)

    g_low = _base_motor_grid(motors=[_sync_motor(rx=0.02)])
    res_low = run_short_circuit(g_low, fault="3ph", case="max")
    assert res_low.converged
    assert res_low.short_circuit["A"].ip_ka == pytest.approx(35.982, rel=1e-3)


def test_f47_rx_zero_behind_line():
    grid = _base_motor_grid(
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
        lines=[
            Line(
                id="L",
                from_bus="A",
                to_bus="B",
                length_km=1.0,
                r_ohm_per_km=0.2,
                x_ohm_per_km=0.6,
                max_i_ka=1.0,
            )
        ],
        motors=[_sync_motor(bus="B", rx=0.0)],
    )
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged, res.messages
    assert res.short_circuit["B"].ip_ka == pytest.approx(16.583, rel=1e-3)


def test_f47_generator_grid_and_motor_on_one_bus_keep_their_own_rx():
    gen = Generator(id="g", bus="A", p_mw=8.0, sn_mva=12.0, xdss_pu=0.12, cos_phi=0.85, vn_kv=10.5)
    grid = _base_motor_grid(rx_max=0.02, generators=[gen])
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged
    assert res.short_circuit["A"].ikss_ka == pytest.approx(20.2654, abs=1e-4)
    # Hand calculation, method c, with the R/X of every source (52.00 kA before F50, too low).
    assert res.short_circuit["A"].ip_ka == pytest.approx(54.3423, rel=1e-4)
    assert not any("Peak current at" in m for m in res.messages)


def test_f47_low_voltage_motor():
    grid = _base_motor_grid(
        vn_kv=0.4,
        s_sc_max_mva=20.0,
        motors=[_sync_motor(pn_mw=0.4, cos_phi=0.9, eff=95.0, xdss_pu=0.2, vn_kv=0.4)],
    )
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged
    assert res.short_circuit["A"].ikss_ka == pytest.approx(32.4937, abs=1e-4)
    assert res.short_circuit["A"].ip_ka == pytest.approx(79.68, rel=1e-3)


def test_f47_2ph_and_1ph_faults():
    grid = _base_motor_grid(x0x_max=1.0, r0x0_max=0.1)
    r2 = run_short_circuit(grid, fault="2ph", case="max")
    r1 = run_short_circuit(grid, fault="1ph", case="max")
    assert r2.converged and r1.converged
    assert r2.short_circuit["A"].ikss_ka == pytest.approx(12.5043, abs=1e-4)
    assert r1.short_circuit["A"].ikss_ka == pytest.approx(13.9713, abs=1e-4)


def test_f47_min_case_leaves_motor_out():
    grid = _base_motor_grid(motors=[_sync_motor(xdss_pu=None)], s_sc_min_mva=200.0)
    res = run_short_circuit(grid, fault="3ph", case="min")
    assert res.converged, res.messages
    assert res.short_circuit["A"].ikss_ka == pytest.approx(10.4973, abs=1e-4)
    assert not any("motor" in m.lower() for m in res.messages)


def test_f47_missing_xdss_pu_refuses_max_study():
    for xdp in (None, 0.3):
        grid = _base_motor_grid(motors=[_sync_motor(xdss_pu=None, xdp_pu=xdp)])
        res = run_short_circuit(grid, fault="3ph", case="max")
        assert res.converged is False
        assert res.short_circuit == {}
        assert any("synchronous motor m: subtransient reactance X''d" in m for m in res.messages)


def test_f47_isolated_motor_not_named_as_counted():
    grid = _base_motor_grid(
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="dead", vn_kv=11.0)],
        motors=[_sync_motor(bus="dead")],
    )
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged
    assert math.isnan(res.short_circuit["dead"].ikss_ka)
    assert not any("Synchronous motors count like" in m for m in res.messages)
    assert any("No fault current at dead: no supply reaches them" in m for m in res.messages)


def test_f47_load_flow_does_not_hold_voltage():
    grid = _base_motor_grid(
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
        lines=[
            Line(
                id="L",
                from_bus="A",
                to_bus="B",
                length_km=1.0,
                r_ohm_per_km=0.2,
                x_ohm_per_km=0.6,
                max_i_ka=1.0,
            )
        ],
        motors=[_sync_motor(bus="B")],
    )
    lf = run_load_flow(grid)
    assert lf.converged
    assert lf.buses["B"].vm_pu == pytest.approx(0.98265, abs=1e-4)
    assert lf.buses["B"].va_degree == pytest.approx(-1.010, abs=1e-3)
    assert lf.buses["B"].q_mvar == pytest.approx(2.0180, abs=1e-4)


# --------------------------------------------------------------------------- F42 helpers & tests


def _t3_unit(tid: str = "t1", hv: str = "hv", mv: str = "m", lv: str = "l") -> Transformer3W:
    return Transformer3W(
        id=tid,
        hv_bus=hv,
        mv_bus=mv,
        lv_bus=lv,
        sn_hv_mva=63.0,
        sn_mv_mva=40.0,
        sn_lv_mva=40.0,
        vn_hv_kv=110.0,
        vn_mv_kv=33.0,
        vn_lv_kv=33.0,
        vk_hv_percent=10.0,
        vk_mv_percent=6.0,
        vk_lv_percent=11.0,
        vkr_hv_percent=0.3,
        vkr_mv_percent=0.3,
        vkr_lv_percent=0.3,
        shift_lv_degree=0.0,
        vector_group="YNyn0yn0",
    )


def _parallel_t3_grid(load_mw: float = 50.0, units: int = 2) -> VoltGrid:
    return VoltGrid(
        id="par-t3",
        sn_mva=100.0,
        buses=[Bus(id="hv", vn_kv=110.0), Bus(id="m", vn_kv=33.0), Bus(id="l", vn_kv=33.0)],
        external_grids=[ExternalGrid(id="eg", bus="hv", vm_pu=1.0, s_sc_max_mva=5000.0)],
        generators=[Generator(id="g", bus="hv", p_mw=load_mw, sn_mva=100.0, vn_kv=110.0, xdss_pu=0.2, cos_phi=0.9)],
        loads=[Load(id="d", bus="m", p_mw=load_mw, q_mvar=0.0)],
        transformers3w=[_t3_unit(f"t{i}") for i in range(1, units + 1)],
    )


def test_f42_two_parallel_three_winding_units_n_minus_1_and_row_order():
    grid = _parallel_t3_grid(load_mw=50.0, units=2)
    rules = {"load_flow": {"thermal_loading_percent": {"transformer_warning": 80, "transformer_critical": 100}}}
    res = run_contingencies(grid, rules=rules)
    assert res["base"]["max_loading_percent"] == pytest.approx(62.742, abs=1e-2)
    assert res["base"]["max_loading_kind"] == "transformer3w"

    by_id = {c["element_id"]: c for c in res["contingencies"]}
    assert set(by_id) == {"t1", "t2", "g"}
    for out_id, other_id in (("t1", "t2"), ("t2", "t1")):
        row = by_id[out_id]
        assert list(row)[:8] == [
            "element_id",
            "kind",
            "converged",
            "isolated_buses",
            "max_loading_percent",
            "max_loading_element",
            "min_vm_pu",
            "max_vm_pu",
        ]
        assert row["kind"] == "transformer3w"
        assert row["max_loading_kind"] == "transformer3w"
        assert row["max_loading_element"] == other_id
        assert row["max_loading_percent"] == pytest.approx(126.495, abs=1e-2)
        assert row["violation_count"] == 1
        assert row["violations"][0]["severity"] == "critical"


def test_f42_scopf_verdict_both_methods():
    for method in ("heuristic", "lp"):
        g50 = _parallel_t3_grid(load_mw=50.0, units=2)
        r50 = _run_scopf_heuristic(g50, None, None, 10, False, 50, 100) if method == "heuristic" else run_scopf_lp(g50)
        assert r50["secure"] is False
        assert any("t2 is loaded to 126.5 %" in m and "t1" in m for m in r50["messages"])

        g30 = _parallel_t3_grid(load_mw=30.0, units=2)
        r30 = _run_scopf_heuristic(g30, None, None, 10, False, 50, 100) if method == "heuristic" else run_scopf_lp(g30)
        assert r30["secure"] is True
        assert max(c["max_loading_percent"] for c in r30["screening_after"]["contingencies"]) == pytest.approx(75.38, abs=0.05)


def test_f42_base_overload_heuristic_and_lp():
    grid = VoltGrid(
        id="base-over",
        sn_mva=100.0,
        buses=[
            Bus(id="hv", vn_kv=110.0),
            Bus(id="m", vn_kv=33.0),
            Bus(id="l", vn_kv=33.0),
            Bus(id="far", vn_kv=33.0),
        ],
        external_grids=[ExternalGrid(id="eg", bus="hv", vm_pu=1.0, s_sc_max_mva=5000.0)],
        generators=[Generator(id="g", bus="hv", p_mw=70.0, sn_mva=100.0, vn_kv=110.0)],
        lines=[
            Line(id="L1", from_bus="m", to_bus="far", length_km=5.0, r_ohm_per_km=0.1, x_ohm_per_km=0.3, max_i_ka=0.4),
            Line(id="L2", from_bus="m", to_bus="far", length_km=5.0, r_ohm_per_km=0.1, x_ohm_per_km=0.3, max_i_ka=0.4),
        ],
        loads=[Load(id="d1", bus="far", p_mw=10.0), Load(id="d2", bus="l", p_mw=60.0)],
        transformers3w=[_t3_unit("t")],
    )
    h = _run_scopf_heuristic(grid, None, None, 10, False, 50, 100)
    assert h["secure"] is False
    assert any("Three-winding transformer t is loaded to 153.4 % in the base case" in m for m in h["messages"])


def test_f42_unsolvable_outage_and_case_limit_and_only_unit():
    # Unsolvable outage: two j30 ohm lines, 25 MW load -> one line max 18.15 MW.
    r_km = 0.0
    x_km = 30.0
    g_unsolv = VoltGrid(
        id="unsolv",
        sn_mva=100.0,
        buses=[Bus(id="a", vn_kv=33.0), Bus(id="b", vn_kv=33.0)],
        external_grids=[ExternalGrid(id="eg", bus="a", vm_pu=1.0, s_sc_max_mva=50000.0)],
        generators=[Generator(id="g", bus="a", p_mw=5.0, sn_mva=50.0, vn_kv=33.0)],
        lines=[
            Line(id="L1", from_bus="a", to_bus="b", length_km=1.0, r_ohm_per_km=r_km, x_ohm_per_km=x_km, max_i_ka=10.0),
            Line(id="L2", from_bus="a", to_bus="b", length_km=1.0, r_ohm_per_km=r_km, x_ohm_per_km=x_km, max_i_ka=10.0),
        ],
        loads=[Load(id="d", bus="b", p_mw=25.0)],
    )
    for fn in (lambda g: _run_scopf_heuristic(g, None, None, 10, False, 50, 100), run_scopf_lp):
        res = fn(g_unsolv)
        assert res["secure"] is False
        assert any("No load flow result for 2 outage(s), not checked: L1, L2." in m for m in res["messages"])

    # Case limit: two units + gen = 3 outages, max_cases=1 -> cases_left_out == 2.
    g_cap = _parallel_t3_grid(load_mw=30.0, units=2)
    for res in (_run_scopf_heuristic(g_cap, None, None, 10, False, 50, 1), run_scopf_lp(g_cap, max_cases=1)):
        assert res["secure"] is False
        assert res["screening_after"]["cases_left_out"] == 2
        assert any("Only the first 1 outages were studied; 2 were left out." in m for m in res["messages"])

    # Only unit goes out -> topology_infeasible_contingencies for both heuristic and LP, secure True.
    g_one = _parallel_t3_grid(load_mw=30.0, units=1)
    for res in (_run_scopf_heuristic(g_one, None, None, 10, False, 50, 100), run_scopf_lp(g_one)):
        assert res["secure"] is True
        assert any(c["element_id"] == "t1" for c in res["topology_infeasible_contingencies"])
        assert any("cut buses off" in m and "t1" in m for m in res["messages"])


def test_f42_lp_load_shedding_is_not_secure_and_voltage_note_is_present():
    # Two 33 kV lines (0.3 kA each ~ 17.15 MW each), 51 MW load, 40 MW gen.
    grid = VoltGrid(
        id="shed",
        sn_mva=100.0,
        buses=[Bus(id="a", vn_kv=33.0), Bus(id="b", vn_kv=33.0)],
        external_grids=[ExternalGrid(id="eg", bus="a", vm_pu=1.0, s_sc_max_mva=5000.0)],
        generators=[Generator(id="g", bus="b", p_mw=40.0, sn_mva=60.0, vn_kv=33.0)],
        lines=[
            Line(id="L1", from_bus="a", to_bus="b", length_km=1.0, r_ohm_per_km=0.1, x_ohm_per_km=0.5, max_i_ka=0.3),
            Line(id="L2", from_bus="a", to_bus="b", length_km=1.0, r_ohm_per_km=0.1, x_ohm_per_km=0.5, max_i_ka=0.3),
        ],
        loads=[Load(id="d", bus="b", p_mw=51.0)],
    )
    lp = run_scopf_lp(grid)
    heur = _run_scopf_heuristic(grid, None, None, 10, False, 50, 100)
    assert lp["secure"] is False
    assert heur["secure"] is False
    assert any("load shedding" in m.lower() and "g" in m for m in lp["messages"])

    # Two 30 ohm lines with 17 MW load: secure True, voltage note reports ~0.822 pu.
    g_volt = VoltGrid(
        id="vnote",
        sn_mva=100.0,
        buses=[Bus(id="a", vn_kv=33.0), Bus(id="b", vn_kv=33.0)],
        external_grids=[ExternalGrid(id="eg", bus="a", vm_pu=1.0, s_sc_max_mva=50000.0)],
        generators=[Generator(id="g", bus="a", p_mw=17.0, sn_mva=50.0, vn_kv=33.0)],
        lines=[
            Line(id="L1", from_bus="a", to_bus="b", length_km=1.0, r_ohm_per_km=0.0, x_ohm_per_km=30.0, max_i_ka=10.0),
            Line(id="L2", from_bus="a", to_bus="b", length_km=1.0, r_ohm_per_km=0.0, x_ohm_per_km=30.0, max_i_ka=10.0),
        ],
        loads=[Load(id="d", bus="b", p_mw=17.0)],
    )
    for res in (_run_scopf_heuristic(g_volt, None, None, 10, False, 50, 100), run_scopf_lp(g_volt)):
        assert res["secure"] is True
        assert any("Secure refers to loading only; the lowest voltage after an outage is 0.822 pu (outage of L1)." in m for m in res["messages"])


def test_f42_n_minus_1_1_pairs_and_max_pairs():
    grid = _parallel_t3_grid(load_mw=70.0, units=3)
    full = _run_scopf_heuristic(grid, None, None, 10, True, 50, 100)
    assert full["secure"] is True
    assert max(c["max_loading_percent"] for c in full["screening_after"]["contingencies"]) == pytest.approx(88.07, abs=0.05)
    n11 = full["n_minus_1_1"]
    assert n11["pairs_checked"] == 12
    assert n11["pairs_left_out"] == 0
    assert len(n11["violating_pairs"]) == 6
    assert n11["worst_pair"]["max_loading_kind"] == "transformer3w"
    assert n11["worst_pair"]["max_loading_percent"] == pytest.approx(178.84, abs=0.05)
    assert "isolated_buses" in n11["worst_pair"]
    assert any("N-1-1 pair" in m for m in full["messages"])

    capped = _run_scopf_heuristic(grid, None, None, 10, True, 2, 100)
    assert capped["n_minus_1_1"]["pairs_checked"] == 2
    assert capped["n_minus_1_1"]["pairs_left_out"] == 10
    assert any("Only 2 pairs were studied; 10 were left out." in n for n in capped["n_minus_1_1"]["notes"])


def test_f42_missed_callers_api_curves_timeseries_dashboard_compliance_export():
    from fastapi.testclient import TestClient
    from voltengine.api.app import app

    grid = _parallel_t3_grid(load_mw=50.0, units=2)

    # API /studies/contingency default kinds includes transformer3w
    reply = TestClient(app).post("/studies/contingency", json={"grid": grid.model_dump(mode="json")})
    assert reply.status_code == 200
    assert any(c["kind"] == "transformer3w" for c in reply.json()["contingencies"])

    # pv_curve includes transformers3w
    pv = pv_curve(grid, start=1.0, step=0.2, max_factor=1.2)
    assert pv["points"][0]["max_loading_percent"] == pytest.approx(62.742, abs=0.1)

    # timeseries includes transformers3w
    ts = run_time_series(grid, [{"load_scale": 1.0}])
    assert ts["max_loading_percent"] == pytest.approx(62.742, abs=0.1)
    assert ts["element_max_loading"]["t1"] == pytest.approx(62.742, abs=0.1)

    # dashboard thermal check & conditional trigger include transformers3w
    from types import SimpleNamespace

    lf = run_load_flow(grid)
    pack = SimpleNamespace(
        id="test-pack",
        version="1.0",
        sha256="abc",
        rules={
            "load_flow": {"thermal_loading_percent": {"transformer_warning": 50, "transformer_critical": 100}},
            "conditional_triggers": [
                {"id": "ct", "condition": "total_load_kw >= 1", "check": "transformer_loading_percent <= 50"}
            ],
        },
    )
    dash = build_dashboard(grid, pack=pack, lf=lf, run_sc=False)
    checks = {c["id"]: c for c in dash["checks"]}
    assert "62.7%" in checks["load_flow.thermal"]["detail"]
    assert checks["trigger.ct"]["status"] == "warning"

    # compliance bus loading table includes transformers3w
    rows = {r["bus"]: r for r in _build_load_flow_rows(grid, lf)}
    assert rows["hv"]["loading_percent"] == pytest.approx(62.74, abs=0.1)

    # results_export includes transformers3w_LF with loading and three winding currents
    assert "transformers3w_LF" in STUDY_SHEETS
    exported = results_to_rows({"lf": lf})
    assert len(exported["transformers3w_LF"]) == 2
    t3_row = exported["transformers3w_LF"][0]
    assert t3_row["loading_percent"] == pytest.approx(62.742, abs=0.1)
    assert {"i_hv_ka", "i_mv_ka", "i_lv_ka"} <= set(t3_row)


# --------------------------------------------------------------------------- scaling=0 & areas


def test_scaling_zero_across_solvers():
    grid = VoltGrid(
        id="scale-zero",
        sn_mva=100.0,
        buses=[Bus(id="b1", vn_kv=11.0), Bus(id="b2", vn_kv=11.0)],
        external_grids=[ExternalGrid(id="eg", bus="b1", vm_pu=1.0, s_sc_max_mva=250.0, rx_max=0.1)],
        lines=[Line(id="L1", from_bus="b1", to_bus="b2", length_km=1.0, r_ohm_per_km=0.1, x_ohm_per_km=0.2, max_i_ka=1.0)],
        loads=[Load(id="ld", bus="b2", p_mw=2.0, q_mvar=1.0, kind="motor", scaling=0.0)],
        static_generators=[StaticGenerator(id="sg", bus="b2", p_mw=1.5, q_mvar=0.5, scaling=0.0)],
    )
    lf = run_load_flow(grid)

    # areas.py respects scaling=0.0 (and scaling != 1.0)
    summary = area_summary(grid, lf, {"all": ["b1", "b2"]})["all"]
    assert summary["load_mw"] == pytest.approx(0.0)
    assert summary["load_mvar"] == pytest.approx(0.0)
    assert summary["generation_mw"] == pytest.approx(0.0)

    # raw_export.py writes the scaled power: SCALE is a yes/no flag, not a factor
    raw, _ = grid_to_raw_text(grid)
    load_section = raw.split("BEGIN LOAD DATA", 1)[1].split("0 / END OF LOAD DATA", 1)[0]
    assert ",   1,0,  0," not in load_section and "2.000" not in load_section
    assert "     0.000,     0.000," in load_section

    # ansi_c37010.py ignores a motor load with scaling=0.0
    sc_zero = run_c37010_short_circuit(grid)
    grid_no_load = grid.model_copy(update={"loads": [], "static_generators": []})
    sc_none = run_c37010_short_circuit(grid_no_load)
    assert sc_zero.motors == []
    assert sc_zero.buses["b2"].momentary_sym_ka == pytest.approx(sc_none.buses["b2"].momentary_sym_ka, rel=1e-9)
