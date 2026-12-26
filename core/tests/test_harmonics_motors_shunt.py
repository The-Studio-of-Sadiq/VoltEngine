"""Tests for motor shunt modelling in harmonic_scan and harmonic_frequency_scan."""

from __future__ import annotations

import math

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.checks.harmonics import harmonic_frequency_scan, harmonic_scan


def _base_11kv_grid(*, motors: list[dict] | None = None, loads: list[dict] | None = None) -> VoltGrid:
    return VoltGrid.model_validate(
        {
            "id": "harm-motor-11kv",
            "schema_version": "1.1",
            "buses": [{"id": "bus-11kv", "name": "11 kV", "vn_kv": 11.0}],
            "external_grids": [
                {
                    "id": "grid",
                    "name": "Grid",
                    "bus": "bus-11kv",
                    "vm_pu": 1.0,
                    "s_sc_max_mva": 250.0,
                    "s_sc_min_mva": 150.0,
                    "rx_max": 0.1,
                    "rx_min": 0.1,
                }
            ],
            "motors": motors or [],
            "loads": loads or [],
        }
    )


def test_a_induction_motor_11kv_hand_calculation():
    """11 kV bus, 250 MVA grid (rx=0.1), one induction motor at orders 5 and 7.

    Independent hand calculation on 100 MVA base:
    - Grid: |Z_s1| = 100/250 = 0.4 pu, X_s1 = 0.4/sqrt(1+0.1^2), R_s1 = 0.1*X_s1.
      Module keeps external grid R constant with h: Z_s(h) = R_s1 + j*h*X_s1.
    - Motor: pn_mech_mw = 1.9, eff = 95%, cos_phi = 0.8 -> S = 1.9/0.95/0.8 = 2.5 MVA.
      lrc_pu = 6.0, rx = 0.15 -> |Z_m1| = 1/6 pu on 2.5 MVA base.
      Base conversion: (100/2.5) * (11/11)^2 = 40.
      X_m1 = (1/6)/sqrt(1+0.15^2) * 40, R_m1 = 0.15*X_m1.
      Z_m(h) = R_m1*sqrt(h) + j*h*X_m1.
    - Z_dp(h) = 1 / (1/Z_s(h) + 1/Z_m(h)).
    """
    motor = {
        "id": "m1",
        "name": "Compressor",
        "bus": "bus-11kv",
        "kind": "induction",
        "pn_mech_mw": 1.9,
        "efficiency_percent": 95.0,
        "cos_phi": 0.8,
        "lrc_pu": 6.0,
        "rx": 0.15,
    }
    grid = _base_11kv_grid(motors=[motor])
    injections = {"bus-11kv": {5: 100.0, 7: 60.0}}

    hs = harmonic_scan(grid, injections)
    hf = harmonic_frequency_scan(grid, injections, orders=[5, 7])

    # Independent hand values
    v_fund_v = 11.0e3 / math.sqrt(3.0)
    i_base_a = 100.0e6 / (math.sqrt(3.0) * 11.0e3)

    z_s_mag = 100.0 / 250.0
    x_s1 = z_s_mag / math.sqrt(1.0 + 0.1 * 0.1)
    r_s1 = 0.1 * x_s1

    s_mva = 1.9 / 0.95 / 0.8
    x_m1 = (1.0 / 6.0) / math.sqrt(1.0 + 0.15 * 0.15) * (100.0 / s_mva)
    r_m1 = 0.15 * x_m1

    v_sq = 0.0
    for h, i_a in ((5, 100.0), (7, 60.0)):
        z_s_h = complex(r_s1, h * x_s1)
        z_m_h = complex(r_m1 * math.sqrt(h), h * x_m1)
        z_dp_h = 1.0 / (1.0 / z_s_h + 1.0 / z_m_h)

        v_pu_h = z_dp_h * (i_a / i_base_a)
        v_v_h = abs(v_pu_h) * v_fund_v
        ang_deg_h = math.degrees(math.atan2(v_pu_h.imag, v_pu_h.real))
        v_sq += v_v_h * v_v_h

        assert hs["buses"]["bus-11kv"]["v_harmonics"][h] == pytest.approx(v_v_h, rel=1e-9)
        assert hf["impedance_sweeps"]["bus-11kv"][h]["z_dp_pu"] == pytest.approx(z_dp_h, rel=1e-9)
        assert hf["impedance_sweeps"]["bus-11kv"][h]["z_dp_mag_pu"] == pytest.approx(abs(z_dp_h), rel=1e-9)
        assert hf["buses"]["bus-11kv"]["v_harmonics"][h]["magnitude_v"] == pytest.approx(v_v_h, rel=1e-9)
        assert hf["buses"]["bus-11kv"]["v_harmonics"][h]["angle_deg"] == pytest.approx(ang_deg_h, rel=1e-9)

    thd_hand = math.sqrt(v_sq) / v_fund_v * 100.0
    assert hs["buses"]["bus-11kv"]["thd_voltage_percent"] == pytest.approx(thd_hand, rel=1e-9)
    assert hf["buses"]["bus-11kv"]["thd_voltage_percent"] == pytest.approx(thd_hand, rel=1e-9)
    assert hs["buses"]["bus-11kv"]["worst_order"] == 5
    assert hf["buses"]["bus-11kv"]["worst_order"] == 5

    # Motor shunt reduces driving-point impedance compared to no-motor grid
    hf_no_motor = harmonic_frequency_scan(_base_11kv_grid(), injections, orders=[5, 7])
    assert hf["impedance_sweeps"]["bus-11kv"][5]["z_dp_mag_pu"] < hf_no_motor["impedance_sweeps"]["bus-11kv"][5]["z_dp_mag_pu"]

    # Motor message emitted once per study
    expected_msg = (
        "Motors count as their locked-rotor or subtransient reactance times the harmonic order: Compressor. "
        "A motor fed by a frequency converter does not act like this: take it out of service in this study. "
        "With motors switched off the distortion can be higher."
    )
    assert hs["messages"].count(expected_msg) == 1
    assert hf["messages"].count(expected_msg) == 1
    assert not any("No subtransient reactance" in m for m in hs["messages"] + hf["messages"])


def test_b_rated_voltage_conversion_and_rx_defaults():
    """Motor vn_kv != bus vn_kv (0.38 on 0.4 kV bus) and IEC 60909 R/X defaults."""
    # LV case: 0.38 kV motor on 0.4 kV bus, rx unset -> IEC 60909 default rx = 0.42
    lv_grid = VoltGrid.model_validate(
        {
            "id": "lv-motor",
            "schema_version": "1.1",
            "buses": [{"id": "b400", "vn_kv": 0.4}],
            "external_grids": [{"id": "eg", "bus": "b400", "s_sc_max_mva": 25.0, "rx_max": 0.2}],
            "motors": [
                {
                    "id": "m_lv",
                    "bus": "b400",
                    "kind": "induction",
                    "pn_mech_mw": 0.095,
                    "vn_kv": 0.38,
                    "efficiency_percent": 95.0,
                    "cos_phi": 0.8,
                    "lrc_pu": 6.0,
                }
            ],
        }
    )
    h = 5
    i_a = 50.0
    hs = harmonic_scan(lv_grid, {"b400": {h: i_a}})
    hf = harmonic_frequency_scan(lv_grid, {"b400": {h: i_a}}, orders=[h])

    # Independent hand check: S = 0.095/0.95/0.8 = 0.125 MVA, scale = (100/0.125)*(0.38/0.40)^2 = 722.0
    x_s1 = (100.0 / 25.0) / math.sqrt(1.0 + 0.2 * 0.2)
    z_s_5 = complex(0.2 * x_s1, 5 * x_s1)

    rx_lv = 0.42
    scale_lv = (100.0 / 0.125) * (0.38 / 0.40) ** 2
    x_m1 = (1.0 / 6.0) / math.sqrt(1.0 + rx_lv * rx_lv) * scale_lv
    r_m1 = rx_lv * x_m1
    z_m_5 = complex(r_m1 * math.sqrt(5), 5 * x_m1)
    z_dp_5 = 1.0 / (1.0 / z_s_5 + 1.0 / z_m_5)

    i_base_lv = 100.0e6 / (math.sqrt(3.0) * 0.4e3)
    v_hand_lv = abs(z_dp_5) * (i_a / i_base_lv) * (0.4e3 / math.sqrt(3.0))

    assert hf["impedance_sweeps"]["b400"][h]["z_dp_pu"] == pytest.approx(z_dp_5, rel=1e-9)
    assert hs["buses"]["b400"]["v_harmonics"][h] == pytest.approx(v_hand_lv, rel=1e-9)

    # MV case (> 1 kV): 6.0 kV motor on 6.6 kV bus, 2 poles, 3.0 MW/pole-pair >= 1.0 -> rx = 0.10
    mv_grid = VoltGrid.model_validate(
        {
            "id": "mv-motor",
            "schema_version": "1.1",
            "buses": [{"id": "b66", "vn_kv": 6.6}],
            "external_grids": [{"id": "eg", "bus": "b66", "s_sc_max_mva": 150.0, "rx_max": 0.1}],
            "motors": [
                {
                    "id": "m_mv",
                    "bus": "b66",
                    "kind": "induction",
                    "pn_mech_mw": 3.0,
                    "vn_kv": 6.0,
                    "efficiency_percent": 96.0,
                    "cos_phi": 0.85,
                    "lrc_pu": 5.5,
                    "poles": 2,
                }
            ],
        }
    )
    hf_mv = harmonic_frequency_scan(mv_grid, {"b66": {7: 40.0}}, orders=[7])
    s_mv = 3.0 / 0.96 / 0.85
    scale_mv = (100.0 / s_mv) * (6.0 / 6.6) ** 2
    x_s_mv = (100.0 / 150.0) / math.sqrt(1.0 + 0.1 * 0.1)
    z_s_7 = complex(0.1 * x_s_mv, 7 * x_s_mv)
    x_m1_mv = (1.0 / 5.5) / math.sqrt(1.0 + 0.10 * 0.10) * scale_mv
    z_m_7 = complex(0.10 * x_m1_mv * math.sqrt(7), 7 * x_m1_mv)
    z_dp_7 = 1.0 / (1.0 / z_s_7 + 1.0 / z_m_7)
    assert hf_mv["impedance_sweeps"]["b66"][7]["z_dp_pu"] == pytest.approx(z_dp_7, rel=1e-9)


def test_c_synchronous_motor_with_and_without_xdss_pu():
    """Synchronous motor uses xdss_pu when given, else 1/lrc_pu with a message."""
    base_sync = {
        "id": "sm1",
        "name": "SyncMill",
        "bus": "bus-11kv",
        "kind": "synchronous",
        "pn_mech_mw": 4.75,
        "efficiency_percent": 95.0,
        "cos_phi": 0.9,
        "lrc_pu": 5.0,  # 1/lrc_pu = 0.20
    }
    # 1) With xdss_pu = 0.18 and default rx (11 kV, S < 100 MVA -> iec_sync_motor_rx = 0.07)
    g_with = _base_11kv_grid(motors=[{**base_sync, "xdss_pu": 0.18}])
    inj = {"bus-11kv": {5: 80.0, 11: 40.0}}
    hs_with = harmonic_scan(g_with, inj)
    hf_with = harmonic_frequency_scan(g_with, inj, orders=[5, 11])

    s_mva = 4.75 / 0.95 / 0.9
    x_s1 = (100.0 / 250.0) / math.sqrt(1.0 + 0.1 * 0.1)
    r_s1 = 0.1 * x_s1
    x_m1 = 0.18 * (100.0 / s_mva)
    r_m1 = 0.07 * x_m1

    for h in (5, 11):
        z_dp = 1.0 / (1.0 / complex(r_s1, h * x_s1) + 1.0 / complex(r_m1 * math.sqrt(h), h * x_m1))
        assert hf_with["impedance_sweeps"]["bus-11kv"][h]["z_dp_pu"] == pytest.approx(z_dp, rel=1e-9)

    assert not any("No subtransient reactance" in m for m in hs_with["messages"] + hf_with["messages"])

    # 2) Without xdss_pu: falls back to X1 = 1/lrc_pu = 0.20, explicit rx=0.05 also respected
    g_without = _base_11kv_grid(motors=[{**base_sync, "xdss_pu": None, "rx": 0.05}])
    hs_no = harmonic_scan(g_without, inj)
    hf_no = harmonic_frequency_scan(g_without, inj, orders=[5, 11])

    x_m1_fb = (1.0 / 5.0) * (100.0 / s_mva)
    r_m1_fb = 0.05 * x_m1_fb
    for h in (5, 11):
        z_dp_fb = 1.0 / (1.0 / complex(r_s1, h * x_s1) + 1.0 / complex(r_m1_fb * math.sqrt(h), h * x_m1_fb))
        assert hf_no["impedance_sweeps"]["bus-11kv"][h]["z_dp_pu"] == pytest.approx(z_dp_fb, rel=1e-9)

    # Fallback voltage check in harmonic_scan too
    i_base = 100.0e6 / (math.sqrt(3.0) * 11.0e3)
    v_fund = 11.0e3 / math.sqrt(3.0)
    z_dp_5 = 1.0 / (1.0 / complex(r_s1, 5 * x_s1) + 1.0 / complex(r_m1_fb * math.sqrt(5), 5 * x_m1_fb))
    assert hs_no["buses"]["bus-11kv"]["v_harmonics"][5] == pytest.approx(
        abs(z_dp_5) * (80.0 / i_base) * v_fund, rel=1e-9
    )

    expected_fb_msg = "No subtransient reactance was entered, so the locked-rotor current was used: SyncMill."
    assert hs_no["messages"].count(expected_fb_msg) == 1
    assert hf_no["messages"].count(expected_fb_msg) == 1

    # 3) Mixed motors: only synchronous motor without xdss_pu is named in fallback message
    g_mixed = _base_11kv_grid(
        motors=[
            {
                "id": "im1",
                "name": "IndPump",
                "bus": "bus-11kv",
                "kind": "induction",
                "pn_mech_mw": 1.0,
            },
            {**base_sync, "id": "sm_ok", "name": "SyncOk", "xdss_pu": 0.2},
            {**base_sync, "id": "sm_fb", "name": "SyncNoXd"},
        ]
    )
    hf_mix = harmonic_frequency_scan(g_mixed, {"bus-11kv": {5: 10.0, 7: 10.0}}, orders=[5, 7])
    assert hf_mix["messages"].count(
        "Motors count as their locked-rotor or subtransient reactance times the harmonic order: "
        "IndPump, SyncOk, SyncNoXd. "
        "A motor fed by a frequency converter does not act like this: take it out of service in this study. "
        "With motors switched off the distortion can be higher."
    ) == 1
    assert hf_mix["messages"].count(
        "No subtransient reactance was entered, so the locked-rotor current was used: SyncNoXd."
    ) == 1


def test_d_motor_shifts_parallel_resonance_upwards():
    """Transformer + high-capacitance cable resonance shifts up with motor, matching sqrt(Xc/X_parallel)."""
    orders = list(range(2, 51))
    injections = {"load": {h: 10.0 for h in orders}}

    def _resonance_grid(motors: list[dict]) -> VoltGrid:
        return VoltGrid.model_validate(
            {
                "id": "res-shift",
                "schema_version": "1.1",
                "frequency_hz": 50.0,
                "buses": [
                    {"id": "hv", "vn_kv": 33.0},
                    {"id": "lv", "vn_kv": 11.0},
                    {"id": "load", "vn_kv": 11.0},
                ],
                "external_grids": [
                    {"id": "eg", "bus": "hv", "s_sc_max_mva": 500.0, "rx_max": 0.05}
                ],
                "transformers": [
                    {
                        "id": "tx",
                        "hv_bus": "hv",
                        "lv_bus": "lv",
                        "sn_mva": 10.0,
                        "vn_hv_kv": 33.0,
                        "vn_lv_kv": 11.0,
                        "vk_percent": 6.0,
                        "vkr_percent": 0.5,
                    }
                ],
                "lines": [
                    {
                        "id": "cbl",
                        "from_bus": "lv",
                        "to_bus": "load",
                        "length_km": 1.0,
                        "r_ohm_per_km": 0.001,
                        "x_ohm_per_km": 0.001,
                        "c_nf_per_km": 33000.0,
                        "max_i_ka": 2.0,
                    }
                ],
                "motors": motors,
            }
        )

    motor = {
        "id": "m_big",
        "bus": "load",
        "kind": "induction",
        "pn_mech_mw": 7.6,
        "efficiency_percent": 95.0,
        "cos_phi": 0.8,
        "lrc_pu": 6.0,
        "rx": 0.10,
    }

    res_no_motor = harmonic_frequency_scan(_resonance_grid([]), injections, orders=orders)
    res_with_motor = harmonic_frequency_scan(_resonance_grid([motor]), injections, orders=orders)

    peaks_no = [p["order"] for p in res_no_motor["resonance_peaks"] if p["bus_id"] == "load"]
    peaks_with = [p["order"] for p in res_with_motor["resonance_peaks"] if p["bus_id"] == "load"]
    assert len(peaks_no) == 1
    assert len(peaks_with) == 1

    # Hand calculation of resonance orders: h_res = sqrt(Xc / X_parallel)
    z_base_lv = 11.0**2 / 100.0
    b_c1 = 33000.0e-9 * 2.0 * math.pi * 50.0 * 1.0 * z_base_lv
    x_c1 = 1.0 / b_c1  # ~ 79.717 pu

    x_grid1 = (100.0 / 500.0) / math.sqrt(1.0 + 0.05**2)
    x_tx1 = math.sqrt(6.0**2 - 0.5**2) / 100.0 * (100.0 / 10.0)
    x_up1 = x_grid1 + x_tx1  # ~ 0.79766 pu

    s_mva = 7.6 / 0.95 / 0.8  # 10.0 MVA
    x_mot1 = (1.0 / 6.0) / math.sqrt(1.0 + 0.10**2) * (100.0 / s_mva)  # ~ 1.6584 pu
    x_parallel = (x_up1 * x_mot1) / (x_up1 + x_mot1)  # ~ 0.53859 pu

    h_hand_no = math.sqrt(x_c1 / x_up1)      # ~ 10.00
    h_hand_with = math.sqrt(x_c1 / x_parallel)  # ~ 12.17

    assert peaks_no[0] == round(h_hand_no)
    assert peaks_with[0] == round(h_hand_with)
    assert peaks_with[0] > peaks_no[0]


def test_e_service_status_loading_bus_switch_island_and_motor_load():
    """Out-of-service, loading=0 vs 100, bus switch fusion, motor-only island, and motor-kind load."""
    motor = {
        "id": "m1",
        "name": "M1",
        "bus": "bus-11kv",
        "kind": "induction",
        "pn_mech_mw": 1.9,
        "efficiency_percent": 95.0,
        "cos_phi": 0.8,
        "lrc_pu": 6.0,
        "rx": 0.15,
    }
    inj = {"bus-11kv": {5: 80.0, 7: 40.0}}

    # 1) Out-of-service motor == no motor
    g_none = _base_11kv_grid()
    g_off = _base_11kv_grid(motors=[{**motor, "in_service": False}])
    assert harmonic_scan(g_off, inj) == harmonic_scan(g_none, inj)
    assert harmonic_frequency_scan(g_off, inj) == harmonic_frequency_scan(g_none, inj)

    # 2) loading_percent 0 == loading_percent 100
    g_l0 = _base_11kv_grid(motors=[{**motor, "loading_percent": 0.0}])
    g_l100 = _base_11kv_grid(motors=[{**motor, "loading_percent": 100.0}])
    assert harmonic_scan(g_l0, inj) == harmonic_scan(g_l100, inj)
    assert harmonic_frequency_scan(g_l0, inj) == harmonic_frequency_scan(g_l100, inj)

    # 3) Motor behind a closed bus switch == motor on the same busbar
    g_single = _base_11kv_grid(motors=[motor])
    g_switch = VoltGrid.model_validate(
        {
            "id": "sw-motor",
            "schema_version": "1.1",
            "buses": [
                {"id": "bus-11kv", "kind": "busbar", "vn_kv": 11.0},
                {"id": "bay", "kind": "node", "vn_kv": 11.0},
            ],
            "switches": [
                {
                    "id": "cb1",
                    "kind": "CB",
                    "bus": "bus-11kv",
                    "element_type": "bus",
                    "element": "bay",
                    "closed": True,
                }
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-11kv", "s_sc_max_mva": 250.0, "rx_max": 0.1}
            ],
            "motors": [{**motor, "bus": "bay"}],
        }
    )
    hs_one = harmonic_scan(g_single, inj)
    hs_sw = harmonic_scan(g_switch, {"bay": {5: 80.0, 7: 40.0}})
    for bus_key in ("bay", "bus-11kv"):
        assert hs_sw["buses"][bus_key]["thd_voltage_percent"] == pytest.approx(
            hs_one["buses"]["bus-11kv"]["thd_voltage_percent"], rel=1e-9
        )
        assert hs_sw["buses"][bus_key]["v_harmonics"] == pytest.approx(
            hs_one["buses"]["bus-11kv"]["v_harmonics"], rel=1e-9
        )
        assert hs_sw["buses"][bus_key]["worst_order"] == hs_one["buses"]["bus-11kv"]["worst_order"]

    hf_one = harmonic_frequency_scan(g_single, inj, orders=[5, 7])
    hf_sw = harmonic_frequency_scan(g_switch, {"bay": {5: 80.0, 7: 40.0}}, orders=[5, 7])
    assert hf_sw["buses"]["bay"]["thd_voltage_percent"] == pytest.approx(
        hf_one["buses"]["bus-11kv"]["thd_voltage_percent"], rel=1e-9
    )
    assert hf_sw["impedance_sweeps"]["bay"][5]["z_dp_pu"] == pytest.approx(
        hf_one["impedance_sweeps"]["bus-11kv"][5]["z_dp_pu"], rel=1e-9
    )

    # 4) Part with only motors and no supply is skipped
    g_island = VoltGrid.model_validate(
        {
            "id": "motor-island",
            "schema_version": "1.1",
            "buses": [
                {"id": "bus-11kv", "vn_kv": 11.0},
                {"id": "dead-bus", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-11kv", "s_sc_max_mva": 250.0, "rx_max": 0.1}
            ],
            "motors": [{**motor, "bus": "dead-bus"}],
        }
    )
    hs_isl = harmonic_scan(g_island, {"bus-11kv": {5: 80.0}, "dead-bus": {5: 80.0}})
    hf_isl = harmonic_frequency_scan(g_island, {"bus-11kv": {5: 80.0}, "dead-bus": {5: 80.0}}, orders=[5])
    assert hs_isl["buses"]["dead-bus"]["thd_voltage_percent"] == 0.0
    assert hf_isl["buses"]["dead-bus"]["thd_voltage_percent"] == 0.0
    assert any("buses without source path (skipped)" in m and "dead-bus" in m for m in hs_isl["messages"])
    assert any("buses without source path (skipped)" in m and "dead-bus" in m for m in hf_isl["messages"])
    # Live bus result unaffected by dead-bus motor
    hs_plain = harmonic_scan(g_none, {"bus-11kv": {5: 80.0}})
    assert hs_isl["buses"]["bus-11kv"]["thd_voltage_percent"] == pytest.approx(
        hs_plain["buses"]["bus-11kv"]["thd_voltage_percent"], rel=1e-12
    )
    assert hs_isl["buses"]["bus-11kv"]["v_harmonics"] == pytest.approx(
        hs_plain["buses"]["bus-11kv"]["v_harmonics"], rel=1e-12
    )

    # Motor on an out-of-service bus is ignored and not named in messages
    g_dead_bus = VoltGrid.model_validate(
        {
            "id": "dead-bus-motor",
            "schema_version": "1.1",
            "buses": [
                {"id": "bus-11kv", "vn_kv": 11.0},
                {"id": "off-bus", "vn_kv": 11.0, "in_service": False},
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-11kv", "s_sc_max_mva": 250.0, "rx_max": 0.1}
            ],
            "motors": [{**motor, "id": "m_off", "name": "OffBusMotor", "bus": "off-bus"}],
        }
    )
    hs_db = harmonic_scan(g_dead_bus, {"bus-11kv": {5: 80.0}})
    hf_db = harmonic_frequency_scan(g_dead_bus, {"bus-11kv": {5: 80.0}}, orders=[5])
    assert not any("OffBusMotor" in m or "Motors count as" in m for m in hs_db["messages"] + hf_db["messages"])

    # Grid with only a motor and no supply at all is skipped
    g_no_supply = VoltGrid.model_validate(
        {
            "id": "no-supply",
            "schema_version": "1.1",
            "buses": [{"id": "bus-11kv", "vn_kv": 11.0}],
            "motors": [motor],
        }
    )
    hs_ns = harmonic_scan(g_no_supply, {"bus-11kv": {5: 80.0}})
    assert hs_ns["buses"]["bus-11kv"]["thd_voltage_percent"] == 0.0
    assert any("no source impedance found" in m for m in hs_ns["messages"])

    # 5) Loads with kind="motor" stay open at harmonic frequencies
    g_motor_load = _base_11kv_grid(
        loads=[{"id": "ld_m", "bus": "bus-11kv", "kind": "motor", "p_mw": 2.0, "q_mvar": 1.0}]
    )
    assert harmonic_scan(g_motor_load, inj) == harmonic_scan(g_none, inj)
    assert harmonic_frequency_scan(g_motor_load, inj) == harmonic_frequency_scan(g_none, inj)


def test_f_no_motors_no_motor_message():
    """Grid with no motors emits no motor message."""
    grid = _base_11kv_grid()
    hs = harmonic_scan(grid, {"bus-11kv": {5: 50.0}})
    hf = harmonic_frequency_scan(grid, {"bus-11kv": {5: 50.0}}, orders=[5])
    for msg in hs["messages"] + hf["messages"]:
        assert "motor" not in msg.lower()
        assert "subtransient" not in msg.lower()
        assert "locked-rotor" not in msg.lower()
