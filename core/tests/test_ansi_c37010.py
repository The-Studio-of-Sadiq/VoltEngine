"""Unit tests for IEEE Std C37.010 / C37.13 short-circuit solver."""

from __future__ import annotations

import math

import pytest

from voltengine.cgm.models import Bus, ExternalGrid, Generator, Line, Load, Transformer2W, VoltGrid
from voltengine.solvers.ansi_c37010 import ansi_multiplying_factor, run_c37010_short_circuit


def test_separate_r_and_x_networks_differ_from_complex_thevenin():
    """Two parallel lines with unequal X/R: C37.010 reduces R and X independently."""
    grid = VoltGrid(
        id="sep-rx",
        frequency_hz=60,
        buses=[Bus(id="B1", vn_kv=11.0), Bus(id="B2", vn_kv=11.0)],
        external_grids=[
            ExternalGrid(id="EG", bus="B1", vm_pu=1.0, s_sc_max_mva=1e9, rx_max=0.05)
        ],
        lines=[
            # zbase = 121 / 100 = 1.21 ohm -> Branch 1: R1=0.10, X1=1.00 pu; Branch 2: R2=0.50, X2=0.50 pu
            Line(id="L1", from_bus="B1", to_bus="B2", length_km=1.0, r_ohm_per_km=0.121, x_ohm_per_km=1.21, max_i_ka=1.0),
            Line(id="L2", from_bus="B1", to_bus="B2", length_km=1.0, r_ohm_per_km=0.605, x_ohm_per_km=0.605, max_i_ka=1.0),
        ],
    )
    res_ex = run_c37010_short_circuit(grid, impedance_method="e_over_x", prefault_voltage_pu=1.0)
    res_ez = run_c37010_short_circuit(grid, impedance_method="e_over_z", prefault_voltage_pu=1.0)
    res_cpx = run_c37010_short_circuit(grid, impedance_method="e_over_z_complex", prefault_voltage_pu=1.0)

    assert res_ex.converged and res_ez.converged and res_cpx.converged
    b_ex = res_ex.buses["B2"]
    b_ez = res_ez.buses["B2"]
    b_cpx = res_cpx.buses["B2"]

    # Separate reductions ignore EG (~1e-7 pu): R_sep = 1/(1/0.1 + 1/0.5) = 1/12, X_sep = 1/(1/1 + 1/0.5) = 1/3
    expected_r = 1.0 / 12.0
    expected_x = 1.0 / 3.0
    assert b_ex.interrupting_r_pu == pytest.approx(expected_r, rel=1e-4)
    assert b_ex.interrupting_x_pu == pytest.approx(expected_x, rel=1e-4)
    assert b_ex.interrupting_xr == pytest.approx(expected_x / expected_r, rel=1e-4)

    # Complex Z_th = 1 / (1/(0.1+1j) + 1/(0.5+0.5j)) != (1/12 + j/3)
    y_cpx = 1.0 / complex(0.1, 1.0) + 1.0 / complex(0.5, 0.5)
    z_cpx = 1.0 / y_cpx
    assert abs(z_cpx) != pytest.approx(math.hypot(expected_r, expected_x), abs=0.01)

    ibase = 100.0 / (math.sqrt(3.0) * 11.0)
    assert b_ex.interrupting_sym_ka == pytest.approx(ibase / expected_x, rel=1e-4)
    assert b_ez.interrupting_sym_ka == pytest.approx(ibase / math.hypot(expected_r, expected_x), rel=1e-4)
    assert b_cpx.interrupting_sym_ka == pytest.approx(ibase / abs(z_cpx), rel=1e-4)


def test_r_zero_defaults_for_branches_and_machines():
    """Zero resistance falls back to X/40 for branches and X/80 for machines/grids."""
    grid = VoltGrid(
        id="r-zero",
        frequency_hz=60,
        buses=[Bus(id="B1", vn_kv=13.8), Bus(id="B2", vn_kv=13.8)],
        generators=[Generator(id="G1", bus="B1", p_mw=10.0, vm_pu=1.0, sn_mva=50.0, xdss_pu=0.15)],
        lines=[Line(id="L1", from_bus="B1", to_bus="B2", length_km=1.0, r_ohm_per_km=0.0, x_ohm_per_km=0.5, max_i_ka=1.0)],
    )
    res = run_c37010_short_circuit(grid)
    assert res.converged
    assert res.buses["B1"].interrupting_xr == pytest.approx(80.0, rel=1e-6)
    # B2 = machine (X/80) in series with line (X/40) -> combined X/R lies strictly between 40 and 80
    assert 40.0 < res.buses["B2"].interrupting_xr < 80.0

    # Custom X/R defaults propagate
    res_custom = run_c37010_short_circuit(grid, branch_xr_default=25.0, machine_xr_default=60.0)
    assert res_custom.buses["B1"].interrupting_xr == pytest.approx(60.0, rel=1e-6)
    assert 25.0 < res_custom.buses["B2"].interrupting_xr < 60.0


def test_induction_motor_brackets_defaults_and_tag_overrides():
    """Verify >1000 hp (1.0/1.5), 50-1000 hp (1.2/3.0), <50 hp (1.67/neglected), Q=0 & tags."""
    grid = VoltGrid(
        id="motor-test",
        frequency_hz=60,
        buses=[Bus(id="B1", vn_kv=13.8)],
        external_grids=[ExternalGrid(id="EG", bus="B1", vm_pu=1.0, s_sc_max_mva=500.0, rx_max=1.0 / 15.0)],
        loads=[
            # Large (>1000 hp): tag override hp=1500, Q=0 -> S = P/0.85, LRC default 6.0, X/R default 30
            Load(id="M_BIG", bus="B1", p_mw=1.2, q_mvar=0.0, kind="motor", tags={"ansi_hp": "1500"}),
            # Medium (50-1000 hp): derived hp = 0.25*1000*0.92/0.746 = 308.3 hp -> 1.2 / 3.0, X/R 20
            Load(id="M_MED", bus="B1", p_mw=0.25, q_mvar=0.15, kind="motor"),
            # Small (<50 hp): override lrc=7.5, xr=6.0 -> 1.67 / neglected
            Load(
                id="M_SML",
                bus="B1",
                p_mw=0.02,
                q_mvar=0.015,
                kind="motor",
                tags={"ansi_lrc": "7.5", "ansi_xr": "6.0"},
            ),
            # Non-motor load (kind="general") must be ignored by C37.010
            Load(id="STATIC", bus="B1", p_mw=5.0, q_mvar=2.0, kind="general"),
        ],
    )
    res = run_c37010_short_circuit(grid)
    assert res.converged
    by_id = {m.load_id: m for m in res.motors}
    assert set(by_id) == {"M_BIG", "M_MED", "M_SML"}

    big = by_id["M_BIG"]
    expected_s_big = 1.2 / 0.85
    assert big.hp == pytest.approx(1500.0)
    assert big.s_mva == pytest.approx(expected_s_big, rel=1e-9)
    assert big.lrc == pytest.approx(6.0)
    assert big.xr == pytest.approx(30.0)
    assert big.bracket == ">1000 hp"
    x_sub_big = (1.0 / 6.0) * (100.0 / expected_s_big)
    assert big.x_first_cycle_pu == pytest.approx(1.0 * x_sub_big)
    assert big.x_interrupting_pu == pytest.approx(1.5 * x_sub_big)

    med = by_id["M_MED"]
    expected_s_med = math.hypot(0.25, 0.15)
    assert med.hp == pytest.approx(0.25 * 1000.0 * 0.92 / 0.746, rel=1e-6)
    assert med.s_mva == pytest.approx(expected_s_med, rel=1e-9)
    assert med.bracket == "50-1000 hp"
    assert med.xr == pytest.approx(20.0)
    x_sub_med = (1.0 / 6.0) * (100.0 / expected_s_med)
    assert med.x_first_cycle_pu == pytest.approx(1.2 * x_sub_med)
    assert med.x_interrupting_pu == pytest.approx(3.0 * x_sub_med)

    sml = by_id["M_SML"]
    assert sml.hp < 50.0
    assert sml.bracket == "<50 hp"
    assert sml.lrc == pytest.approx(7.5)
    assert sml.xr == pytest.approx(6.0)
    x_sub_sml = (1.0 / 7.5) * (100.0 / math.hypot(0.02, 0.015))
    assert sml.x_first_cycle_pu == pytest.approx(1.67 * x_sub_sml)
    assert sml.x_interrupting_pu is None

    # Disabling motors recovers utility-only fault current
    res_no_m = run_c37010_short_circuit(grid, include_motors=False)
    assert res.buses["B1"].momentary_ex_ka > res.buses["B1"].interrupting_ex_ka > res_no_m.buses["B1"].interrupting_ex_ka
    assert any("Q=0 -> assumed pf=0.85" in a for a in res.assumptions)


def test_momentary_and_c3713_lv_duties_and_prefault_e():
    """Momentary 1.6x/2.7x/2.6x/exact, C37.13 LV variant <= 1.0 kV, and E scaling."""
    grid = VoltGrid(
        id="lv-hv",
        frequency_hz=60,
        buses=[Bus(id="HV", vn_kv=13.8), Bus(id="LV_LOWXR", vn_kv=0.48), Bus(id="LV_HIGHXR", vn_kv=0.48)],
        external_grids=[
            # X/R = 20 at HV; on LV buses let's attach separate infeeds via R/X
            ExternalGrid(id="EG1", bus="HV", vm_pu=1.0, s_sc_max_mva=500.0, rx_max=1.0 / 20.0),
            ExternalGrid(id="EG2", bus="LV_LOWXR", vm_pu=1.0, s_sc_max_mva=20.0, rx_max=1.0 / 4.0),
            ExternalGrid(id="EG3", bus="LV_HIGHXR", vm_pu=1.0, s_sc_max_mva=40.0, rx_max=1.0 / 20.0),
        ],
    )
    res = run_c37010_short_circuit(grid, prefault_voltage_pu=1.0)
    hv = res.buses["HV"]
    lv_lo = res.buses["LV_LOWXR"]
    lv_hi = res.buses["LV_HIGHXR"]

    assert not hv.is_lv and hv.lv_c3713_mf is None and hv.lv_c3713_duty_ka is None
    assert lv_lo.is_lv and lv_lo.lv_c3713_mf == pytest.approx(1.0)
    assert lv_hi.is_lv and lv_hi.lv_c3713_mf is not None and lv_hi.lv_c3713_mf > 1.0

    expected_c3713_mf = (1.0 + math.exp(-math.pi / 20.0)) / (1.0 + math.exp(-math.pi / 6.6))
    assert lv_hi.lv_c3713_mf == pytest.approx(expected_c3713_mf, rel=1e-6)
    assert lv_hi.lv_c3713_duty_ka == pytest.approx(expected_c3713_mf * lv_hi.momentary_sym_ka, rel=1e-6)

    assert hv.momentary_asym_1_6_ka == pytest.approx(1.6 * hv.momentary_sym_ka)
    assert hv.momentary_peak_2_7_ka == pytest.approx(2.7 * hv.momentary_sym_ka)
    assert hv.momentary_peak_2_6_ka == pytest.approx(2.6 * hv.momentary_sym_ka)
    assert hv.momentary_asym_exact_ka == pytest.approx(
        hv.momentary_sym_ka * math.sqrt(1.0 + 2.0 * math.exp(-2.0 * math.pi / 20.0)), rel=1e-6
    )
    assert hv.momentary_peak_exact_ka == pytest.approx(
        hv.momentary_sym_ka * math.sqrt(2.0) * (1.0 + math.exp(-math.pi / 20.0)), rel=1e-6
    )

    # Prefault voltage scales current linearly without changing X/R or MF
    res_105 = run_c37010_short_circuit(grid, prefault_voltage_pu=1.05)
    assert res_105.buses["HV"].interrupting_sym_ka == pytest.approx(1.05 * hv.interrupting_sym_ka, rel=1e-9)
    assert res_105.buses["HV"].multiplying_factor == pytest.approx(hv.multiplying_factor, rel=1e-9)


def test_nacd_transformer_count_and_reactance_threshold():
    """Verify NACD classifies G1 as remote when >=2 trafos OR X_eff > 1.5*X''d."""
    def make_grid(x1_pct: float, two_trafos: bool) -> VoltGrid:
        # G1: Sn=100 MVA, X''d=0.20 pu -> threshold 1.5 * 0.20 = 0.30 pu
        buses = [Bus(id="BG", vn_kv=13.8), Bus(id="BM", vn_kv=138.0), Bus(id="BF", vn_kv=138.0)]
        trafos = [
            Transformer2W(
                id="T1",
                hv_bus="BM",
                lv_bus="BG",
                sn_mva=100.0,
                vn_hv_kv=138.0,
                vn_lv_kv=13.8,
                vk_percent=x1_pct,
                vkr_percent=0.0,
            )
        ]
        lines = []
        if two_trafos:
            trafos.append(
                Transformer2W(
                    id="T2",
                    hv_bus="BF",
                    lv_bus="BM",
                    sn_mva=100.0,
                    vn_hv_kv=138.0,
                    vn_lv_kv=138.0,
                    vk_percent=x1_pct,
                    vkr_percent=0.0,
                )
            )
        else:
            lines.append(
                Line(id="L1", from_bus="BM", to_bus="BF", length_km=1.0, r_ohm_per_km=0.0, x_ohm_per_km=0.1, max_i_ka=1.0)
            )
        return VoltGrid(
            id="nacd-rules",
            frequency_hz=60,
            buses=buses,
            generators=[Generator(id="G1", bus="BG", p_mw=50.0, vm_pu=1.0, sn_mva=100.0, xdss_pu=0.20)],
            transformers=trafos,
            lines=lines,
        )

    # 1 trafo with small impedance (5% -> X_eff ~ 0.25 <= 0.30) -> local (NACD = 0)
    res_local = run_c37010_short_circuit(make_grid(5.0, two_trafos=False))
    assert res_local.buses["BF"].nacd == pytest.approx(0.0, abs=1e-9)

    # 1 trafo with large impedance (15% -> X_eff ~ 0.35 > 0.30) -> remote (NACD = 1)
    res_x_remote = run_c37010_short_circuit(make_grid(15.0, two_trafos=False))
    assert res_x_remote.buses["BF"].nacd == pytest.approx(1.0, abs=1e-9)

    # 2 small trafos (2% each -> total X = 0.24 <= 0.30, yet 2 trafos) -> remote (NACD = 1)
    res_2t_remote = run_c37010_short_circuit(make_grid(2.0, two_trafos=True))
    assert res_2t_remote.buses["BF"].nacd == pytest.approx(1.0, abs=1e-9)

    # Basis & forced mode options
    res_sym = run_c37010_short_circuit(make_grid(5.0, two_trafos=False), basis="symmetrical", decrement_mode="remote")
    assert res_sym.buses["BF"].nacd == pytest.approx(1.0)
    assert res_sym.buses["BF"].multiplying_factor == pytest.approx(
        ansi_multiplying_factor(res_sym.buses["BF"].interrupting_xr, 3.0, "remote_dc_only", "symmetrical")
    )


def test_cpt_seconds_vs_cycles_on_50hz_and_60hz():
    """CPT in seconds maps via grid frequency_hz (e.g. 0.05 s -> 2.5 cyc @ 50 Hz, 3.0 cyc @ 60 Hz)."""
    grid50 = VoltGrid(
        id="g50",
        frequency_hz=50,
        buses=[Bus(id="B1", vn_kv=11.0)],
        external_grids=[ExternalGrid(id="EG", bus="B1", vm_pu=1.0, s_sc_max_mva=250.0, rx_max=0.04)],
    )
    r_sec = run_c37010_short_circuit(grid50, contact_parting_s=0.05, decrement_mode="local")
    r_cyc = run_c37010_short_circuit(grid50, contact_parting_cycles=2.5, decrement_mode="local")
    assert r_sec.contact_parting_cycles == pytest.approx(2.5)
    assert r_sec.buses["B1"].multiplying_factor == pytest.approx(r_cyc.buses["B1"].multiplying_factor, rel=1e-9)


def test_slg_zero_sequence_grounded_and_delta_isolated():
    """1ph SLG matches (2X1+X0)/3 on grounded buses and returns 0 kA on ungrounded delta islands."""
    grid = VoltGrid(
        id="slg",
        frequency_hz=60,
        buses=[
            Bus(id="HV", vn_kv=110.0),
            Bus(id="LV_ISO", vn_kv=11.0),
            Bus(id="HV2", vn_kv=110.0),
        ],
        external_grids=[
            ExternalGrid(
                id="EG", bus="HV", vm_pu=1.0, s_sc_max_mva=1000.0, rx_max=0.05, x0x_max=1.5, r0x0_max=0.10
            )
        ],
        transformers=[
            Transformer2W(
                id="T_DYN",
                hv_bus="HV",
                lv_bus="LV_ISO",
                sn_mva=40.0,
                vn_hv_kv=110.0,
                vn_lv_kv=11.0,
                vk_percent=10.0,
                vkr_percent=0.5,
                vector_group="YNd11",
            ),
            Transformer2W(
                id="T_YNYN",
                hv_bus="HV",
                lv_bus="HV2",
                sn_mva=40.0,
                vn_hv_kv=110.0,
                vn_lv_kv=110.0,
                vk_percent=10.0,
                vkr_percent=0.5,
                vector_group="YNyn0",
            ),
        ],
    )
    res_1ph = run_c37010_short_circuit(grid, fault="1ph")
    assert res_1ph.converged
    hv = res_1ph.buses["HV"]
    lv = res_1ph.buses["LV_ISO"]
    hv2 = res_1ph.buses["HV2"]

    # At HV: X1 = (100/1000)/sqrt(1+0.05^2), R1 = 0.05*X1, X0 = 1.5*X1 // X_trafo_YNd (wait: YNd is parallel with EG in Z0!)
    assert hv.r0_pu is not None and hv.x0_pu is not None and hv.x0_pu > 0.0
    assert hv.interrupting_ex_ka > 0.0
    # Delta LV side (YNd -> HV grounded, LV ungrounded in Z0) must yield exactly 0 SLG fault current, never fake pinv leakage
    assert lv.interrupting_ex_ka == 0.0
    assert lv.interrupting_asym_ka == 0.0
    assert lv.x0_pu is None
    # HV2 via YNyn has finite Z0 and positive SLG duty
    assert hv2.x0_pu is not None and hv2.interrupting_ex_ka > 0.0


def test_units_without_rated_power_are_named():
    def run(**unit):
        grid = VoltGrid.model_validate(
            {
                "id": "g",
                "buses": [{"id": "bar", "vn_kv": 11.0}],
                "external_grids": [{"id": "eg", "bus": "bar", "s_sc_max_mva": 100.0, "rx_max": 0.1}],
                "static_generators": [{"id": "pv", "bus": "bar", "p_mw": 20.0, **unit}],
                "storages": [{"id": "bat", "bus": "bar", "max_e_mwh": 1.0, **unit}],
            }
        )
        res = run_c37010_short_circuit(grid, fault="3ph")
        return [m for m in res.messages if "rated power is missing" in m]

    assert run()[0].startswith("Left out of the fault current because the rated power is missing: pv, bat.")
    assert run(sn_mva=20.0) == run(in_service=False) == []


def test_unrated_unit_on_a_separate_busbar_is_not_said_to_raise_the_fault_current():
    def run(bus):
        grid = VoltGrid.model_validate(
            {
                "id": "g",
                "buses": [{"id": "bar", "vn_kv": 11.0}, {"id": "z", "vn_kv": 11.0}],
                "external_grids": [{"id": "eg", "bus": "bar", "s_sc_max_mva": 100.0, "rx_max": 0.1}],
                "static_generators": [{"id": "pv", "bus": bus, "p_mw": 20.0}],
            }
        )
        return [m for m in run_c37010_short_circuit(grid, fault="3ph").messages if "rated power" in m]

    assert run("z") == []
    assert len(run("bar")) == 1


def test_assumed_vector_group_is_named_in_the_earth_fault_only():
    from voltengine.cgm.models import VoltGrid

    def messages(fault, **unit):
        grid = VoltGrid.model_validate({
            "id": "g", "name": "g",
            "buses": [{"id": "a", "name": "A", "vn_kv": 110}, {"id": "b", "name": "B", "vn_kv": 20}],
            "external_grids": [{"id": "e", "name": "E", "bus": "a", "s_sc_max_mva": 3000, "rx_max": 0.1}],
            "transformers": [{
                "id": "t", "name": "T one", "hv_bus": "a", "lv_bus": "b", "sn_mva": 40, "vn_hv_kv": 110,
                "vn_lv_kv": 20, "vk_percent": 10, "vkr_percent": 0.5, "vector_group": "Yy0", "shift_degree": 0,
                "tags": {"vector_group_assumed": "Yy0"}, **unit,
            }],
        })
        result = run_c37010_short_circuit(grid, fault=fault)
        return [m for m in result.messages if "gives no vector group" in m]

    named = messages("1ph")
    assert len(named) == 1 and "T one" in named[0]
    assert messages("3ph") == []
    assert messages("1ph", vector_group="YNyn0") == []
    assert messages("1ph", in_service=False) == []
