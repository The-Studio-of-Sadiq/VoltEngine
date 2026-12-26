"""Tests for F50/F51: IEC 60909 multi-source buses, R/X floor, and min-case endtemp."""

from __future__ import annotations

import math

import pytest

from voltengine.cgm.models import (
    Bus,
    ExternalGrid,
    Generator,
    Line,
    Motor,
    Switch,
    Transformer2W,
    VoltGrid,
)
from voltengine.solvers.fault_shares import supply_fault_currents
from voltengine.solvers.pandapower_bridge import to_pandapower
from voltengine.solvers.studies import run_short_circuit


# --------------------------------------------------------------------------- hand calculation


def _typical_gen_r_factor(u_rg_kv: float, sn_mva: float) -> float:
    if u_rg_kv <= 1.0:
        return 0.15
    return 0.07 if sn_mva < 100.0 else 0.05


def _iec_motor_rx_default(motor: Motor, vn_kv: float) -> float:
    if motor.rx is not None:
        return max(float(motor.rx), 1e-6)
    if vn_kv <= 1.0:
        return 0.42
    pole_pairs = (motor.poles // 2) if motor.poles else 2
    return 0.10 if (motor.pn_mech_mw / pole_pairs) >= 1.0 else 0.15


def _hand_calc_3ph(
    *,
    u_n_kv: float,
    case: str,
    ext_grids: list[ExternalGrid] = (),
    generators: list[Generator] = (),
    motors: list[Motor] = (),
    lv_tol_percent: int = 10,
) -> tuple[float, float]:
    """IEC 60909-0 complex-impedance hand calculation at one bus (3ph, 50 Hz)."""
    if case == "max":
        c = 1.05 if u_n_kv < 1.0 and lv_tol_percent == 6 else 1.1
    else:
        if u_n_kv < 1.0:
            c = 0.95 if lv_tol_percent == 6 else 0.9
        else:
            c = 1.0
    c_max = 1.05 if u_n_kv < 1.0 and lv_tol_percent == 6 else 1.1

    y_ik = 0.0 + 0.0j
    y_20 = 0.0 + 0.0j
    scale_20 = 20.0 / 50.0

    for eg in ext_grids:
        if not eg.in_service:
            continue
        s_sc = eg.s_sc_max_mva if case == "max" else eg.s_sc_min_mva
        rx_raw = eg.rx_max if case == "max" else eg.rx_min
        rx = max(float(rx_raw), 1e-6)
        z_mag = c * (u_n_kv ** 2) / s_sc
        x_q = z_mag / math.sqrt(1.0 + rx ** 2)
        r_q = rx * x_q
        y_ik += 1.0 / complex(r_q, x_q)
        y_20 += 1.0 / complex(r_q, x_q * scale_20)

    for g in generators:
        if not g.in_service:
            continue
        u_rg = float(g.vn_kv) if g.vn_kv is not None else u_n_kv
        x_dss = float(g.xdss_pu) * (u_rg ** 2) / float(g.sn_mva)
        sin_phi = math.sqrt(max(0.0, 1.0 - float(g.cos_phi) ** 2))
        pg = float(g.tags["pg_percent"]) / 100.0 if "pg_percent" in g.tags else 0.0
        # K_G keeps c_max (1.1 above 1 kV) even in the min case.
        k_g = (u_n_kv / (u_rg * (1.0 + pg))) * c_max / (1.0 + float(g.xdss_pu) * sin_phi)
        r_gf = _typical_gen_r_factor(u_rg, float(g.sn_mva)) * x_dss
        r_g = r_gf if g.rdss_ohm is None else max(float(g.rdss_ohm), 1e-6 * x_dss)
        z_g = k_g * complex(r_g, x_dss)
        z_g_20 = k_g * complex(r_gf, x_dss * scale_20)
        y_ik += 1.0 / z_g
        y_20 += 1.0 / z_g_20

    if case == "max":
        for m in motors:
            if not m.in_service:
                continue
            u_rm = float(m.vn_kv) if m.vn_kv is not None else u_n_kv
            s_m = m.pn_mech_mw / ((m.efficiency_percent / 100.0) * m.cos_phi)
            z_m_mag = (1.0 / m.lrc_pu) * (u_rm ** 2) / s_m
            rx_m = _iec_motor_rx_default(m, u_rm)
            x_m = z_m_mag / math.sqrt(1.0 + rx_m ** 2)
            r_m = rx_m * x_m
            y_ik += 1.0 / complex(r_m, x_m)
            y_20 += 1.0 / complex(r_m, x_m * scale_20)

    z_eq = 1.0 / y_ik
    ikss_ka = c * u_n_kv / (math.sqrt(3.0) * abs(z_eq))
    z_c = 1.0 / y_20
    kappa = 1.02 + 0.98 * math.exp(-3.0 * (z_c.real / z_c.imag) * scale_20)
    ip_ka = kappa * math.sqrt(2.0) * ikss_ka
    return ikss_ka, ip_ka


# --------------------------------------------------------------------------- tests


@pytest.mark.parametrize("case", ["max", "min"])
def test_two_different_generators_order_and_bus_switch(case: str):
    eg = ExternalGrid(
        id="eg", bus="A", s_sc_max_mva=400.0, s_sc_min_mva=300.0, rx_max=0.1, rx_min=0.1
    )
    g1 = Generator(
        id="g1", bus="A", p_mw=15.0, sn_mva=25.0, vn_kv=10.5, xdss_pu=0.14, cos_phi=0.85, rdss_ohm=0.015
    )
    g2 = Generator(
        id="g2", bus="A", p_mw=30.0, sn_mva=45.0, vn_kv=11.0, xdss_pu=0.18, cos_phi=0.80
    )
    expected_ik, expected_ip = _hand_calc_3ph(
        u_n_kv=11.0, case=case, ext_grids=[eg], generators=[g1, g2]
    )

    for order in ([g1, g2], [g2, g1]):
        grid = VoltGrid(
            id="two-gens",
            sn_mva=100.0,
            buses=[Bus(id="A", vn_kv=11.0)],
            external_grids=[eg],
            generators=order,
        )
        res = run_short_circuit(grid, fault="3ph", case=case)
        assert res.converged, res.messages
        assert res.short_circuit["A"].ikss_ka == pytest.approx(expected_ik, rel=1e-5)
        assert res.short_circuit["A"].ip_ka == pytest.approx(expected_ip, rel=1e-4)

    g2_sw = g2.model_copy(update={"bus": "A2"})
    grid_sw = VoltGrid(
        id="two-gens-sw",
        sn_mva=100.0,
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="A2", vn_kv=11.0)],
        external_grids=[eg],
        generators=[g1, g2_sw],
        switches=[Switch(id="sw", bus="A", element="A2", element_type="bus", closed=True)],
    )
    res_sw = run_short_circuit(grid_sw, fault="3ph", case=case)
    assert res_sw.converged, res_sw.messages
    assert res_sw.short_circuit["A"].ikss_ka == pytest.approx(expected_ik, rel=1e-5)
    assert res_sw.short_circuit["A"].ip_ka == pytest.approx(expected_ip, rel=1e-4)
    assert res_sw.short_circuit["A2"].ikss_ka == pytest.approx(expected_ik, rel=1e-5)
    assert res_sw.short_circuit["A2"].ip_ka == pytest.approx(expected_ip, rel=1e-4)


def test_generator_plus_grid_with_low_rx_uses_both_rx():
    eg = ExternalGrid(
        id="eg", bus="A", s_sc_max_mva=500.0, s_sc_min_mva=400.0, rx_max=0.02, rx_min=0.02
    )
    gen = Generator(
        id="g", bus="A", p_mw=10.0, sn_mva=15.0, vn_kv=10.5, xdss_pu=0.12, cos_phi=0.85
    )
    grid = VoltGrid(
        id="gen-grid",
        sn_mva=100.0,
        buses=[Bus(id="A", vn_kv=11.0)],
        external_grids=[eg],
        generators=[gen],
    )
    expected_ik, expected_ip = _hand_calc_3ph(
        u_n_kv=11.0, case="max", ext_grids=[eg], generators=[gen]
    )
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged, res.messages
    assert res.short_circuit["A"].ikss_ka == pytest.approx(expected_ik, rel=1e-5)
    assert res.short_circuit["A"].ip_ka == pytest.approx(expected_ip, rel=1e-4)
    assert not any("Peak current at" in m for m in res.messages)


@pytest.mark.parametrize("case", ["max", "min"])
def test_generator_grid_and_induction_motor(case: str):
    eg = ExternalGrid(
        id="eg", bus="A", s_sc_max_mva=350.0, s_sc_min_mva=250.0, rx_max=0.05, rx_min=0.05
    )
    gen = Generator(
        id="g", bus="A", p_mw=8.0, sn_mva=12.0, vn_kv=10.5, xdss_pu=0.15, cos_phi=0.85
    )
    mot = Motor(
        id="m",
        bus="A",
        kind="induction",
        pn_mech_mw=2.5,
        cos_phi=0.88,
        efficiency_percent=95.0,
        lrc_pu=6.5,
        vn_kv=11.0,
        poles=4,
    )
    grid = VoltGrid(
        id="gen-grid-mot",
        sn_mva=100.0,
        buses=[Bus(id="A", vn_kv=11.0)],
        external_grids=[eg],
        generators=[gen],
        motors=[mot],
    )
    expected_ik, expected_ip = _hand_calc_3ph(
        u_n_kv=11.0, case=case, ext_grids=[eg], generators=[gen], motors=[mot]
    )
    res = run_short_circuit(grid, fault="3ph", case=case)
    assert res.converged, res.messages
    assert res.short_circuit["A"].ikss_ka == pytest.approx(expected_ik, rel=1e-5)
    assert res.short_circuit["A"].ip_ka == pytest.approx(expected_ip, rel=1e-4)


def test_lv_generators_and_60_plus_150_mva_pair():
    # LV 0.4 kV pair (R_Gf = 0.15 * X''d)
    eg_lv = ExternalGrid(id="eg", bus="LV", s_sc_max_mva=25.0, rx_max=0.2)
    g_lv1 = Generator(
        id="glv1", bus="LV", p_mw=0.3, sn_mva=0.4, vn_kv=0.4, xdss_pu=0.12, cos_phi=0.8
    )
    g_lv2 = Generator(
        id="glv2", bus="LV", p_mw=0.5, sn_mva=0.63, vn_kv=0.4, xdss_pu=0.16, cos_phi=0.85
    )
    lv_grid = VoltGrid(
        id="lv-gens",
        sn_mva=100.0,
        buses=[Bus(id="LV", vn_kv=0.4)],
        external_grids=[eg_lv],
        generators=[g_lv1, g_lv2],
    )
    ik_lv, ip_lv = _hand_calc_3ph(
        u_n_kv=0.4, case="max", ext_grids=[eg_lv], generators=[g_lv1, g_lv2]
    )
    res_lv = run_short_circuit(lv_grid, fault="3ph", case="max")
    assert res_lv.converged, res_lv.messages
    assert res_lv.short_circuit["LV"].ikss_ka == pytest.approx(ik_lv, rel=1e-5)
    assert res_lv.short_circuit["LV"].ip_ka == pytest.approx(ip_lv, rel=1e-4)

    # 60 MVA (<100 MVA -> 0.07) + 150 MVA (>=100 MVA -> 0.05)
    eg_hv = ExternalGrid(id="eg", bus="HV", s_sc_max_mva=2000.0, rx_max=0.08)
    g_60 = Generator(
        id="g60", bus="HV", p_mw=48.0, sn_mva=60.0, vn_kv=20.0, xdss_pu=0.16, cos_phi=0.85
    )
    g_150 = Generator(
        id="g150", bus="HV", p_mw=120.0, sn_mva=150.0, vn_kv=21.0, xdss_pu=0.20, cos_phi=0.88
    )
    hv_grid = VoltGrid(
        id="hv-pair",
        sn_mva=100.0,
        buses=[Bus(id="HV", vn_kv=20.0)],
        external_grids=[eg_hv],
        generators=[g_60, g_150],
    )
    ik_hv, ip_hv = _hand_calc_3ph(
        u_n_kv=20.0, case="max", ext_grids=[eg_hv], generators=[g_60, g_150]
    )
    res_hv = run_short_circuit(hv_grid, fault="3ph", case="max")
    assert res_hv.converged, res_hv.messages
    assert res_hv.short_circuit["HV"].ikss_ka == pytest.approx(ik_hv, rel=1e-5)
    assert res_hv.short_circuit["HV"].ip_ka == pytest.approx(ip_hv, rel=1e-4)


def test_single_generator_net_has_no_extra_bus():
    grid_one_bus = VoltGrid(
        id="single-gen",
        sn_mva=100.0,
        buses=[Bus(id="A", vn_kv=11.0)],
        generators=[
            Generator(id="g", bus="A", p_mw=5.0, sn_mva=10.0, xdss_pu=0.15, cos_phi=0.85)
        ],
    )
    net_one, _ = to_pandapower(grid_one_bus, mode="short_circuit")
    assert len(net_one.bus) == 1
    assert net_one.impedance.empty

    grid_two_bus = VoltGrid(
        id="two-bus-one-gen",
        sn_mva=100.0,
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
        external_grids=[ExternalGrid(id="eg", bus="A", s_sc_max_mva=250.0, rx_max=0.1)],
        lines=[
            Line(
                id="L",
                from_bus="A",
                to_bus="B",
                length_km=1.0,
                r_ohm_per_km=0.1,
                x_ohm_per_km=0.3,
                max_i_ka=1.0,
            )
        ],
        generators=[
            Generator(id="g", bus="B", p_mw=5.0, sn_mva=10.0, xdss_pu=0.15, cos_phi=0.85)
        ],
    )
    net_two, _ = to_pandapower(grid_two_bus, mode="short_circuit")
    assert len(net_two.bus) == 2
    assert net_two.impedance.empty


def test_power_station_and_plain_generator_order_and_fault_types():
    trafo = Transformer2W(
        id="T1",
        hv_bus="HV",
        lv_bus="LV",
        sn_mva=63.0,
        vn_hv_kv=110.0,
        vn_lv_kv=10.5,
        vk_percent=12.0,
        vkr_percent=0.4,
        vk0_percent=12.0,
        vkr0_percent=0.4,
        vector_group="Dyn11",
        tags={"power_station_unit": "true"},
    )
    eg = ExternalGrid(
        id="eg",
        bus="HV",
        s_sc_max_mva=2500.0,
        rx_max=0.1,
        x0x_max=1.0,
        r0x0_max=0.1,
    )
    g_ps = Generator(
        id="g_ps",
        bus="LV",
        p_mw=40.0,
        sn_mva=50.0,
        vn_kv=10.5,
        xdss_pu=0.16,
        cos_phi=0.85,
        tags={"power_station_trafo": "T1"},
    )
    g_plain = Generator(
        id="g_plain",
        bus="LV",
        p_mw=15.0,
        sn_mva=20.0,
        vn_kv=10.5,
        xdss_pu=0.14,
        cos_phi=0.80,
    )

    for fault in ("3ph", "2ph", "1ph"):
        results = []
        for order in ([g_ps, g_plain], [g_plain, g_ps]):
            grid = VoltGrid(
                id="ps-plus-plain",
                sn_mva=100.0,
                buses=[Bus(id="HV", vn_kv=110.0), Bus(id="LV", vn_kv=10.5)],
                external_grids=[eg],
                transformers=[trafo],
                generators=order,
            )
            res = run_short_circuit(grid, fault=fault, case="max")
            assert res.converged, (fault, res.messages)
            results.append(res)

        r1, r2 = results
        for bus_id in ("HV", "LV"):
            assert r1.short_circuit[bus_id].ikss_ka == pytest.approx(
                r2.short_circuit[bus_id].ikss_ka, rel=1e-9
            )
            if r1.short_circuit[bus_id].ip_ka is not None:
                assert r1.short_circuit[bus_id].ip_ka == pytest.approx(
                    r2.short_circuit[bus_id].ip_ka, rel=1e-9
                )


def test_different_power_station_generators_on_one_bus_refused():
    trafo = Transformer2W(
        id="T1",
        hv_bus="HV",
        lv_bus="G",
        sn_mva=100.0,
        vn_hv_kv=110.0,
        vn_lv_kv=10.5,
        vk_percent=12.0,
        vkr_percent=0.4,
    )
    eg = ExternalGrid(id="eg", bus="HV", s_sc_max_mva=2500.0, rx_max=0.1)
    p = Generator(
        id="p",
        bus="G",
        p_mw=30.0,
        sn_mva=40.0,
        vn_kv=10.5,
        xdss_pu=0.16,
        cos_phi=0.85,
        tags={"power_station_trafo": "T1"},
    )
    q_diff = Generator(
        id="q",
        bus="G",
        p_mw=30.0,
        sn_mva=40.0,
        vn_kv=10.5,
        xdss_pu=0.20,
        cos_phi=0.85,
        tags={"power_station_trafo": "T1"},
    )
    grid = VoltGrid(
        id="ps-conflict",
        sn_mva=100.0,
        buses=[Bus(id="HV", vn_kv=110.0), Bus(id="G", vn_kv=10.5)],
        external_grids=[eg],
        transformers=[trafo],
        generators=[p, q_diff],
    )
    res = run_short_circuit(grid, fault="3ph", case="max")
    assert res.converged is False
    assert res.short_circuit == {}
    assert any(
        "Generators p, q at G are tagged as power station units but share one busbar "
        "with different data or unit transformers." in m
        and "remove the power_station_trafo tag" in m
        for m in res.messages
    )

    # Identical electrical data (one relying on bus vn_kv default) is accepted.
    q_same = Generator(
        id="q",
        bus="G",
        p_mw=30.0,
        sn_mva=40.0,
        vn_kv=None,
        xdss_pu=0.16,
        cos_phi=0.85,
        tags={"power_station_trafo": "T1"},
    )
    grid_ok = grid.model_copy(update={"generators": [p, q_same]})
    res_ok = run_short_circuit(grid_ok, fault="3ph", case="max")
    assert res_ok.converged, res_ok.messages


def test_induction_motor_rx_zero_behind_line_equals_floor():
    def run_for_rx(rx_val: float):
        grid = VoltGrid(
            id="ind-rx",
            sn_mva=100.0,
            buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
            external_grids=[ExternalGrid(id="eg", bus="A", s_sc_max_mva=250.0, rx_max=0.1)],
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
            motors=[
                Motor(
                    id="m",
                    bus="B",
                    kind="induction",
                    pn_mech_mw=2.0,
                    cos_phi=0.88,
                    efficiency_percent=95.0,
                    lrc_pu=6.0,
                    vn_kv=11.0,
                    rx=rx_val,
                )
            ],
        )
        return run_short_circuit(grid, fault="3ph", case="max")

    r_zero = run_for_rx(0.0)
    r_floor = run_for_rx(1e-6)
    assert r_zero.converged and r_floor.converged
    assert r_zero.short_circuit["B"].ikss_ka == pytest.approx(
        r_floor.short_circuit["B"].ikss_ka, rel=1e-9
    )
    assert r_zero.short_circuit["B"].ip_ka == pytest.approx(
        r_floor.short_circuit["B"].ip_ka, rel=1e-9
    )


def test_min_case_endtemp_message_names_only_lines_that_need_it():
    base_kwargs = dict(
        id="min-endtemp",
        sn_mva=100.0,
        buses=[
            Bus(id="A", vn_kv=11.0),
            Bus(id="B", vn_kv=11.0),
            Bus(id="C", vn_kv=11.0),
            Bus(id="iso1", vn_kv=11.0),
            Bus(id="iso2", vn_kv=11.0),
            Bus(id="off1", vn_kv=11.0, in_service=False),
            Bus(id="off2", vn_kv=11.0, in_service=False),
        ],
        external_grids=[
            ExternalGrid(id="eg", bus="A", s_sc_max_mva=250.0, s_sc_min_mva=200.0, rx_min=0.1)
        ],
    )
    lines = [
        Line(
            id="L1", from_bus="A", to_bus="B", length_km=1.0,
            r_ohm_per_km=0.2, x_ohm_per_km=0.4, max_i_ka=1.0, endtemp_degree=None,
        ),
        Line(
            id="L_ok", from_bus="B", to_bus="C", length_km=1.0,
            r_ohm_per_km=0.2, x_ohm_per_km=0.4, max_i_ka=1.0, endtemp_degree=120.0,
        ),
        Line(
            id="L2", from_bus="A", to_bus="C", length_km=1.0,
            r_ohm_per_km=0.2, x_ohm_per_km=0.4, max_i_ka=1.0, endtemp_degree=None,
        ),
        Line(
            id="L_oos", from_bus="A", to_bus="B", length_km=1.0,
            r_ohm_per_km=0.2, x_ohm_per_km=0.4, max_i_ka=1.0, in_service=False, endtemp_degree=None,
        ),
        Line(
            id="L_iso", from_bus="iso1", to_bus="iso2", length_km=1.0,
            r_ohm_per_km=0.2, x_ohm_per_km=0.4, max_i_ka=1.0, endtemp_degree=None,
        ),
        Line(
            id="L_off", from_bus="off1", to_bus="off2", length_km=1.0,
            r_ohm_per_km=0.2, x_ohm_per_km=0.4, max_i_ka=1.0, endtemp_degree=None,
        ),
    ]
    grid = VoltGrid(**base_kwargs, lines=lines)
    res = run_short_circuit(grid, fault="3ph", case="min")
    assert res.converged is False
    assert res.short_circuit == {}
    expected_msg = (
        "The minimum short-circuit current needs the conductor temperature at the end of the fault. "
        "Enter the conductor end temperature (degrees C) for: L1, L2."
    )
    assert expected_msg in res.messages

    # Fill endtemp on L1 and L2; inactive/isolated lines still have None and must not fail.
    fixed_lines = [
        line.model_copy(update={"endtemp_degree": 120.0}) if line.id in ("L1", "L2") else line
        for line in lines
    ]
    res_fixed = run_short_circuit(VoltGrid(**base_kwargs, lines=fixed_lines), fault="3ph", case="min")
    assert res_fixed.converged, res_fixed.messages

    # Even if NO line has endtemp_degree (column absent in net.line), isolated/oos lines pass.
    only_inactive = [line for line in lines if line.id in ("L_oos", "L_iso", "L_off")]
    res_inactive = run_short_circuit(
        VoltGrid(**base_kwargs, lines=only_inactive), fault="3ph", case="min"
    )
    assert res_inactive.converged, res_inactive.messages


def _behind_line(generators=(), motors=(), rx: float = 0.1, endtemp: float | None = 80.0) -> VoltGrid:
    """Grid at A, one line to B, the machines at B."""
    return VoltGrid(
        id="behind-line",
        sn_mva=100.0,
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
        external_grids=[
            ExternalGrid(id="eg", bus="A", s_sc_max_mva=250.0, s_sc_min_mva=200.0, rx_max=rx, rx_min=rx)
        ],
        lines=[
            Line(
                id="L", from_bus="A", to_bus="B", length_km=1.0,
                r_ohm_per_km=0.1, x_ohm_per_km=0.3, max_i_ka=1.0, endtemp_degree=endtemp,
            )
        ],
        generators=list(generators),
        motors=list(motors),
    )


# Numbers from a separate nodal calculation with complex impedances (method c for the peak).
@pytest.mark.parametrize(
    "case, bus, ikss, ip, ith",
    [
        ("max", "A", 21.3792, 51.2834, 21.6723),
        ("max", "B", 21.3050, 51.9332, 21.6319),
        ("min", "A", 17.9577, 42.4611, 18.1822),
        ("min", "B", 18.7311, 45.4735, 19.0101),
    ],
)
def test_two_generators_behind_a_line_initial_peak_and_thermal(case, bus, ikss, ip, ith):
    g1 = Generator(id="g1", bus="B", p_mw=5.0, sn_mva=12.0, xdss_pu=0.12, cos_phi=0.85, vn_kv=10.5)
    g2 = Generator(id="g2", bus="B", p_mw=5.0, sn_mva=30.0, xdss_pu=0.25, cos_phi=0.80, vn_kv=11.0)
    for order in ([g1, g2], [g2, g1]):
        res = run_short_circuit(_behind_line(order), case=case)
        assert res.converged, res.messages
        got = res.short_circuit[bus]
        assert (got.ikss_ka, got.ip_ka, got.ith_ka) == pytest.approx((ikss, ip, ith), rel=1e-5)


def test_sources_entered_with_zero_resistance_behind_a_line():
    motor = Motor(id="m", bus="B", pn_mech_mw=5.0, vn_kv=11.0, cos_phi=0.88, rx=0.0)
    gen = Generator(
        id="g", bus="B", p_mw=5.0, sn_mva=12.0, xdss_pu=0.12, cos_phi=0.85, vn_kv=10.5, rdss_ohm=0.0
    )
    # Before F51: 23.622, 32.911 and 21.628 kA.
    for grid, ip in (
        (_behind_line(motors=[motor]), 24.2376),
        (_behind_line([gen]), 33.3800),
        (_behind_line(rx=0.0), 20.0736),
    ):
        res = run_short_circuit(grid)
        assert res.converged, res.messages
        assert res.short_circuit["B"].ip_ka == pytest.approx(ip, rel=1e-5)


@pytest.mark.parametrize(
    "case, hv, lv",
    [("max", (17.0956, 42.4190), (52.6204, 137.3549)), ("min", (11.7243, 29.1375), (46.5996, 121.3465))],
)
def test_power_station_unit_with_plain_generator_against_hand_calculation(case, hv, lv):
    # K_SO on unit and transformer for the fault at H; K_G,SO and the plain Z_T for the fault at G.
    unit = Generator(
        id="p", bus="G", p_mw=5.0, sn_mva=60.0, xdss_pu=0.15, cos_phi=0.85, vn_kv=10.5,
        tags={"power_station_trafo": "t1"},
    )
    plain = Generator(id="n", bus="G", p_mw=5.0, sn_mva=10.0, xdss_pu=0.2, cos_phi=0.8, vn_kv=10.0)
    for order in ([unit, plain], [plain, unit]):
        grid = VoltGrid(
            id="unit",
            sn_mva=100.0,
            buses=[Bus(id="H", vn_kv=110.0), Bus(id="G", vn_kv=10.0)],
            external_grids=[
                ExternalGrid(id="eg", bus="H", s_sc_max_mva=3000.0, s_sc_min_mva=2000.0, rx_max=0.1, rx_min=0.1)
            ],
            transformers=[
                Transformer2W(
                    id="t1", hv_bus="H", lv_bus="G", sn_mva=60.0, vn_hv_kv=110.0, vn_lv_kv=10.5,
                    vk_percent=12.0, vkr_percent=0.4, vector_group="YNd5", tags={"power_station_unit": "true"},
                )
            ],
            generators=order,
        )
        res = run_short_circuit(grid, case=case)
        assert res.converged, res.messages
        for bus, expected in (("H", hv), ("G", lv)):
            got = res.short_circuit[bus]
            assert (got.ikss_ka, got.ip_ka) == pytest.approx(expected, rel=1e-5)


def test_min_case_asks_for_the_line_of_a_part_fed_only_by_a_generator():
    # pandapower calculates such an island, so a filled-in 20 degrees would give a wrong result.
    grid = _behind_line(endtemp=None)
    island = grid.model_copy(
        update={
            "external_grids": [grid.external_grids[0].model_copy(update={"bus": "C"})],
            "buses": [*grid.buses, Bus(id="C", vn_kv=11.0)],
            "generators": [
                Generator(id="g", bus="A", p_mw=5.0, sn_mva=12.0, xdss_pu=0.12, cos_phi=0.85)
            ],
        }
    )
    res = run_short_circuit(island, case="min")
    assert not res.converged
    assert any(m.endswith("(degrees C) for: L.") for m in res.messages)


def test_load_flow_net_has_no_extra_nodes_and_keeps_entered_values():
    gens = [
        Generator(id=i, bus="B", p_mw=5.0, sn_mva=12.0, xdss_pu=0.12, cos_phi=0.85, rdss_ohm=0.0)
        for i in ("g1", "g2")
    ]
    net, _ = to_pandapower(_behind_line(gens, rx=0.0))
    assert len(net.bus) == 2 and net.impedance.empty
    assert net.gen.rdss_ohm.tolist() == [0.0, 0.0]
    assert net.ext_grid.rx_max.tolist() == [0.0]


# --------------------------------------------------------------------------- found by the second check


@pytest.mark.parametrize("case", ["max", "min"])
def test_two_grid_infeeds_with_different_rx_beside_a_generator(case: str):
    # Both grids stayed on one node, where pandapower adds them up before it scales to 20 Hz.
    grids = [
        ExternalGrid(id="e1", bus="A", s_sc_max_mva=300.0, s_sc_min_mva=250.0, rx_max=0.02, rx_min=0.02),
        ExternalGrid(id="e2", bus="A", s_sc_max_mva=400.0, s_sc_min_mva=300.0, rx_max=0.5, rx_min=0.5),
    ]
    gen = Generator(id="g", bus="A", p_mw=5.0, sn_mva=12.0, vn_kv=10.5, xdss_pu=0.12, cos_phi=0.85)
    ikss, ip = _hand_calc_3ph(u_n_kv=11.0, case=case, ext_grids=grids, generators=[gen])
    for order in (grids, grids[::-1]):
        grid = VoltGrid(
            id="two-grids", sn_mva=100.0, buses=[Bus(id="A", vn_kv=11.0)], external_grids=order, generators=[gen]
        )
        res = run_short_circuit(grid, case=case)
        assert res.converged, res.messages
        got = res.short_circuit["A"]
        assert (got.ikss_ka, got.ip_ka) == pytest.approx((ikss, ip), rel=1e-5)


def _unit_grid(tag: str | None = "t1", *, in_service=True, switched_off=False, lv_bus="G") -> VoltGrid:
    """Generator at G, unit transformer t1 and a second transformer t2 to the grid at H."""

    def trafo(ident, **kw):
        return Transformer2W(
            id=ident, hv_bus="H", sn_mva=60.0, vn_hv_kv=110.0, vn_lv_kv=10.5, vk_percent=12.0, vkr_percent=0.4, **kw
        )

    return VoltGrid(
        id="unit",
        sn_mva=100.0,
        buses=[Bus(id="H", vn_kv=110.0), Bus(id="G", vn_kv=10.0), Bus(id="G2", vn_kv=10.0)],
        external_grids=[ExternalGrid(id="eg", bus="H", s_sc_max_mva=3000.0, rx_max=0.1)],
        transformers=[
            trafo("t1", lv_bus=lv_bus, in_service=in_service, tags={"power_station_unit": "true"}),
            trafo("t2", lv_bus="G"),
        ],
        lines=[
            Line(
                id="L", from_bus="G", to_bus="G2", length_km=0.1, r_ohm_per_km=0.01, x_ohm_per_km=0.08, max_i_ka=1.0
            )
        ],
        generators=[
            Generator(
                id="p", bus="G", p_mw=5.0, sn_mva=60.0, xdss_pu=0.15, cos_phi=0.85, vn_kv=10.5,
                tags={"power_station_trafo": tag} if tag else {},
            )
        ],
        switches=[Switch(id="s", bus="H", element="t1", element_type="transformer", closed=not switched_off)],
    )


@pytest.mark.parametrize("off", [{"in_service": False}, {"switched_off": True}])
def test_generator_with_its_unit_transformer_out_counts_as_a_plain_generator(off):
    # Before: "index -9223372036854775808 is out of bounds".
    res = run_short_circuit(_unit_grid(**off))
    plain = run_short_circuit(_unit_grid(None, **off))
    assert res.converged and plain.converged, res.messages
    for bus in ("H", "G"):
        assert res.short_circuit[bus].ikss_ka == pytest.approx(plain.short_circuit[bus].ikss_ka, rel=1e-9)
        assert res.short_circuit[bus].ip_ka == pytest.approx(plain.short_circuit[bus].ip_ka, rel=1e-9)


def test_generator_away_from_its_unit_transformer_gets_a_clear_message():
    res = run_short_circuit(_unit_grid(lv_bus="G2"))
    assert not res.converged
    assert res.messages == [
        "Generator p is tagged as a power station unit with transformer t1, but it is not on the low-voltage "
        "busbar of that transformer. Connect it there directly or remove the power_station_trafo tag."
    ]


def test_min_case_does_not_ask_for_a_line_that_ends_on_a_bus_out_of_service():
    grid = _behind_line(endtemp=None)
    grid.buses[1].in_service = False
    res = run_short_circuit(grid, case="min")
    assert res.converged, res.messages
    assert res.short_circuit["A"].ikss_ka == pytest.approx(200.0 / (math.sqrt(3) * 11.0), rel=1e-9)


@pytest.mark.parametrize("case", ["max", "min"])
def test_lv_grid_with_motor_matches_hand_calculation(case: str):
    eg = ExternalGrid(
        id="eg", bus="LV", s_sc_max_mva=20.0, s_sc_min_mva=15.0, rx_max=0.1, rx_min=0.1
    )
    mot = Motor(id="m", bus="LV", kind="induction", pn_mech_mw=0.5, vn_kv=0.4)
    grid = VoltGrid(
        id="lv-grid-motor",
        sn_mva=100.0,
        buses=[Bus(id="LV", vn_kv=0.4)],
        external_grids=[eg],
        motors=[mot],
    )
    ikss, ip = _hand_calc_3ph(u_n_kv=0.4, case=case, ext_grids=[eg], motors=[mot])
    res = run_short_circuit(grid, fault="3ph", case=case)
    assert res.converged, res.messages
    got = res.short_circuit["LV"]
    assert got.ikss_ka == pytest.approx(ikss, rel=1e-5)
    assert got.ip_ka == pytest.approx(ip, rel=1e-5)


@pytest.mark.parametrize("case", ["max", "min"])
def test_two_grids_with_rx_zero_and_half_both_orders(case: str):
    e1 = ExternalGrid(
        id="e1", bus="A", s_sc_max_mva=300.0, s_sc_min_mva=200.0, rx_max=0.0, rx_min=0.0
    )
    e2 = ExternalGrid(
        id="e2", bus="A", s_sc_max_mva=400.0, s_sc_min_mva=300.0, rx_max=0.5, rx_min=0.5
    )
    ikss, ip = _hand_calc_3ph(u_n_kv=11.0, case=case, ext_grids=[e1, e2])
    for order in ([e1, e2], [e2, e1]):
        grid = VoltGrid(
            id="two-grids-no-gen",
            sn_mva=100.0,
            buses=[Bus(id="A", vn_kv=11.0)],
            external_grids=order,
        )
        res = run_short_circuit(grid, fault="3ph", case=case)
        assert res.converged, res.messages
        got = res.short_circuit["A"]
        assert got.ikss_ka == pytest.approx(ikss, rel=1e-5)
        assert got.ip_ka == pytest.approx(ip, rel=1e-5)


def test_equal_rx_no_extra_bus_and_ten_equal_motors_share_one_extra_bus():
    # Grid missing rx_min inherits rx_max; motor within _RX_TOLERANCE stays on the busbar.
    grid_same = VoltGrid(
        id="same-rx",
        sn_mva=100.0,
        buses=[Bus(id="LV", vn_kv=0.4)],
        external_grids=[ExternalGrid(id="eg", bus="LV", s_sc_max_mva=20.0, rx_max=0.42)],
        motors=[Motor(id="m1", bus="LV", pn_mech_mw=0.5, vn_kv=0.4, rx=0.425)],
    )
    net_same, _ = to_pandapower(grid_same, mode="short_circuit")
    assert len(net_same.bus) == 1
    assert net_same.impedance.empty

    eg = ExternalGrid(id="eg", bus="LV", s_sc_max_mva=20.0, rx_max=0.1, rx_min=0.1)
    motors = [Motor(id=f"m{i}", bus="LV", pn_mech_mw=0.05, vn_kv=0.4) for i in range(10)]
    grid_ten = VoltGrid(
        id="ten-motors",
        sn_mva=100.0,
        buses=[Bus(id="LV", vn_kv=0.4)],
        external_grids=[eg],
        motors=motors,
    )
    net_ten, _ = to_pandapower(grid_ten, mode="short_circuit")
    assert len(net_ten.bus) == 2
    assert len(net_ten.impedance) == 1
    ikss, ip = _hand_calc_3ph(u_n_kv=0.4, case="max", ext_grids=[eg], motors=motors)
    res = run_short_circuit(grid_ten, fault="3ph", case="max")
    assert res.converged, res.messages
    assert res.short_circuit["LV"].ikss_ka == pytest.approx(ikss, rel=1e-5)
    assert res.short_circuit["LV"].ip_ka == pytest.approx(ip, rel=1e-5)


def test_supply_fault_currents_orders_refusal_and_min_endtemp():
    eg = ExternalGrid(
        id="eg", bus="A", s_sc_max_mva=400.0, s_sc_min_mva=300.0, rx_max=0.1, rx_min=0.1
    )
    g1 = Generator(
        id="g1", bus="A", p_mw=15.0, sn_mva=25.0, vn_kv=10.5, xdss_pu=0.14, cos_phi=0.85, rdss_ohm=0.015
    )
    g2 = Generator(
        id="g2", bus="A", p_mw=30.0, sn_mva=45.0, vn_kv=11.0, xdss_pu=0.18, cos_phi=0.80
    )
    line = Line(
        id="L", from_bus="A", to_bus="B", length_km=1.0, r_ohm_per_km=0.1, x_ohm_per_km=0.3, max_i_ka=1.0
    )
    ik_a, _ = _hand_calc_3ph(u_n_kv=11.0, case="max", ext_grids=[eg], generators=[g1, g2])

    shares_list = []
    for order in ([g1, g2], [g2, g1]):
        grid = VoltGrid(
            id="shares-order",
            sn_mva=100.0,
            buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
            external_grids=[eg],
            lines=[line],
            generators=order,
        )
        s = supply_fault_currents(grid, case="max")
        assert s.error is None
        shares_list.append(s)

    s1, s2 = shares_list
    assert s1.total_a["A"] == pytest.approx(ik_a * 1e3, rel=1e-5)
    assert s1.total_a["A"] == pytest.approx(s2.total_a["A"], rel=1e-9)
    assert s1.total_a["B"] == pytest.approx(s2.total_a["B"], rel=1e-9)
    assert s1.branch_a["L", "A"]["B"] == pytest.approx(s2.branch_a["L", "A"]["B"], rel=1e-9)
    assert s1.branch_a["L", "B"]["B"] == pytest.approx(s2.branch_a["L", "B"]["B"], rel=1e-9)

    # Single infeed: line current equals total fault current at the downstream bus.
    radial = VoltGrid(
        id="single-infeed",
        sn_mva=100.0,
        buses=[Bus(id="A", vn_kv=11.0), Bus(id="B", vn_kv=11.0)],
        external_grids=[eg],
        lines=[line],
    )
    s_rad = supply_fault_currents(radial, case="max")
    assert s_rad.error is None
    assert s_rad.branch_a["L", "A"]["B"] == pytest.approx(s_rad.total_a["B"], rel=1e-9)
    assert s_rad.branch_a["L", "B"]["B"] == pytest.approx(s_rad.total_a["B"], rel=1e-9)

    # Refusal text for two unlike power station units on one busbar.
    trafo = Transformer2W(
        id="T1", hv_bus="HV", lv_bus="G", sn_mva=100.0, vn_hv_kv=110.0, vn_lv_kv=10.5,
        vk_percent=12.0, vkr_percent=0.4,
    )
    unlike = VoltGrid(
        id="ps-conflict-shares",
        sn_mva=100.0,
        buses=[Bus(id="HV", vn_kv=110.0), Bus(id="G", vn_kv=10.5)],
        external_grids=[ExternalGrid(id="eg", bus="HV", s_sc_max_mva=2500.0, rx_max=0.1)],
        transformers=[trafo],
        generators=[
            Generator(id="p", bus="G", p_mw=30.0, sn_mva=40.0, vn_kv=10.5, xdss_pu=0.16, cos_phi=0.85,
                      tags={"power_station_trafo": "T1"}),
            Generator(id="q", bus="G", p_mw=30.0, sn_mva=40.0, vn_kv=10.5, xdss_pu=0.20, cos_phi=0.85,
                      tags={"power_station_trafo": "T1"}),
        ],
    )
    s_unlike = supply_fault_currents(unlike)
    assert s_unlike.error is not None
    assert "Generators p, q at G are tagged as power station units" in s_unlike.error

    # End-temperature message in the min case.
    s_min = supply_fault_currents(radial, case="min")
    assert s_min.error == (
        "The minimum short-circuit current needs the conductor temperature at the end of the fault. "
        "Enter the conductor end temperature (degrees C) for: L."
    )


def test_unit_transformer_without_tag_and_out_of_service_generator():
    def make_grid(*, trafo_tags: dict[str, str], gen_in_service: bool = True, gen_tag: str | None = "t1") -> VoltGrid:
        return VoltGrid(
            id="unit-tag",
            sn_mva=100.0,
            buses=[Bus(id="H", vn_kv=110.0), Bus(id="G", vn_kv=10.0)],
            external_grids=[ExternalGrid(id="eg", bus="H", s_sc_max_mva=3000.0, rx_max=0.1)],
            transformers=[
                Transformer2W(
                    id="t1", hv_bus="H", lv_bus="G", sn_mva=60.0, vn_hv_kv=110.0, vn_lv_kv=10.5,
                    vk_percent=12.0, vkr_percent=0.4, tags=trafo_tags,
                )
            ],
            generators=[
                Generator(
                    id="p", bus="G", p_mw=5.0, sn_mva=60.0, xdss_pu=0.15, cos_phi=0.85, vn_kv=10.5,
                    in_service=gen_in_service,
                    tags={"power_station_trafo": gen_tag} if gen_tag else {},
                )
            ],
        )

    tagged = run_short_circuit(make_grid(trafo_tags={"power_station_unit": "true"}))
    untagged_grid = make_grid(trafo_tags={})
    untagged = run_short_circuit(untagged_grid)
    false_tag = run_short_circuit(make_grid(trafo_tags={"power_station_unit": "false"}))
    assert tagged.converged and untagged.converged and false_tag.converged
    for bus in ("H", "G"):
        assert untagged.short_circuit[bus].ikss_ka == pytest.approx(tagged.short_circuit[bus].ikss_ka, rel=1e-9)
        assert false_tag.short_circuit[bus].ikss_ka == pytest.approx(tagged.short_circuit[bus].ikss_ka, rel=1e-9)

    net_lf, _ = to_pandapower(untagged_grid, mode="load_flow")
    assert "power_station_unit" not in net_lf.trafo.columns or not bool(net_lf.trafo.at[0, "power_station_unit"])

    # Out-of-service generator does not suppress K_T on an untagged transformer.
    oos_with_ref = make_grid(trafo_tags={}, gen_in_service=False, gen_tag="t1")
    oos_plain = make_grid(trafo_tags={}, gen_in_service=False, gen_tag=None)
    net_oos, _ = to_pandapower(oos_with_ref, mode="short_circuit")
    assert "power_station_unit" not in net_oos.trafo.columns or not bool(net_oos.trafo.at[0, "power_station_unit"])
    res_oos = run_short_circuit(oos_with_ref)
    res_plain = run_short_circuit(oos_plain)
    res_unit_trafo = run_short_circuit(make_grid(trafo_tags={"power_station_unit": "true"}, gen_in_service=False, gen_tag=None))
    assert res_oos.short_circuit["G"].ikss_ka == pytest.approx(res_plain.short_circuit["G"].ikss_ka, rel=1e-9)
    assert res_oos.short_circuit["G"].ikss_ka != pytest.approx(res_unit_trafo.short_circuit["G"].ikss_ka, rel=1e-3)


def test_assumed_vector_group_message_for_1ph_only():
    def make_grid(*, vector_group: str = "Dyn11", in_service: bool = True) -> VoltGrid:
        return VoltGrid(
            id="vg-msg",
            sn_mva=100.0,
            buses=[Bus(id="HV", vn_kv=20.0), Bus(id="LV", vn_kv=0.4)],
            external_grids=[
                ExternalGrid(id="eg", bus="HV", s_sc_max_mva=500.0, rx_max=0.1, x0x_max=1.0, r0x0_max=0.1)
            ],
            transformers=[
                Transformer2W(
                    id="T1", hv_bus="HV", lv_bus="LV", sn_mva=1.0, vn_hv_kv=20.0, vn_lv_kv=0.4,
                    vk_percent=6.0, vkr_percent=0.5, vk0_percent=6.0, vkr0_percent=0.5,
                    vector_group=vector_group, in_service=in_service,
                    tags={"vector_group_assumed": "Dyn11"},
                )
            ],
        )

    expected = (
        "The imported file gives no vector group for these transformers, so one that fits their phase "
        "shift was assumed. The earth-fault current depends on it and the real one can change this "
        "result. Enter it in the transformer editor: T1."
    )
    res_1ph = run_short_circuit(make_grid(), fault="1ph")
    assert res_1ph.converged, res_1ph.messages
    assert expected in res_1ph.messages

    res_ansi = run_short_circuit(make_grid(), fault="1ph", standard="ANSI_C37")
    assert res_ansi.converged, res_ansi.messages
    # The ANSI study has a message of its own; there must be one, not two.
    assert sum("vector group" in m and "T1" in m for m in res_ansi.messages) == 1

    res_3ph = run_short_circuit(make_grid(), fault="3ph")
    assert res_3ph.converged
    assert expected not in res_3ph.messages

    res_changed = run_short_circuit(make_grid(vector_group="YNyn0"), fault="1ph")
    assert res_changed.converged
    assert expected not in res_changed.messages

    res_oos = run_short_circuit(make_grid(in_service=False), fault="1ph")
    assert res_oos.converged
    assert expected not in res_oos.messages


def test_unlike_motors_behind_a_transformer_peak_current():
    # No grid infeed on the LV busbar: two motor groups with different R/X, one behind a bus switch.
    def lv_result(motors):
        grid = VoltGrid(
            id="lv-motors",
            sn_mva=100.0,
            buses=[Bus(id="HV", vn_kv=11.0), Bus(id="LV", vn_kv=0.4), Bus(id="LV2", vn_kv=0.4)],
            external_grids=[ExternalGrid(id="eg", bus="HV", s_sc_max_mva=300.0, rx_max=0.1)],
            transformers=[
                Transformer2W(
                    id="t", hv_bus="HV", lv_bus="LV", sn_mva=1.0, vn_hv_kv=11.0, vn_lv_kv=0.4,
                    vk_percent=6.0, vkr_percent=1.0,
                )
            ],
            switches=[Switch(id="sw", bus="LV", element="LV2", element_type="bus", closed=True)],
            motors=motors,
        )
        res = run_short_circuit(grid)
        assert res.converged, res.messages
        assert res.short_circuit["LV2"].ip_ka == pytest.approx(res.short_circuit["LV"].ip_ka, rel=1e-9)
        return res.short_circuit["LV"]

    low = Motor(id="low", bus="LV", pn_mech_mw=0.4, vn_kv=0.4, rx=0.05)
    high = Motor(id="high", bus="LV2", pn_mech_mw=0.4, vn_kv=0.4, rx=0.6)
    got = lv_result([low, high])

    def network(factor):
        """Positive-sequence impedance at LV in ohm with the reactances scaled by ``factor``."""
        z_q = 1.1 * 0.4**2 / 300.0
        x_q = z_q / math.hypot(1.0, 0.1)
        x_t = math.sqrt(0.06**2 - 0.01**2)
        k_t = 0.95 * 1.1 / (1.0 + 0.6 * x_t)
        y = 1.0 / complex(0.1 * x_q + k_t * 0.01 * 0.16, (x_q + k_t * x_t * 0.16) * factor)
        for m in (low, high):
            z_m = 0.16 / (m.lrc_pu * m.pn_mech_mw / (m.efficiency_percent / 100.0 * m.cos_phi))
            x_m = z_m / math.hypot(1.0, m.rx)
            y += 1.0 / complex(m.rx * x_m, x_m * factor)
        return 1.0 / y

    ikss = 1.1 * 0.4 / math.sqrt(3.0) / abs(network(1.0))
    z_c = network(0.4)
    ip = (1.02 + 0.98 * math.exp(-3.0 * z_c.real / z_c.imag * 0.4)) * math.sqrt(2.0) * ikss
    assert (got.ikss_ka, got.ip_ka) == pytest.approx((ikss, ip), rel=1e-5)
