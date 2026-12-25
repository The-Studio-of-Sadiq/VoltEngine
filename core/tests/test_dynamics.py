"""Classical-model transient stability (solvers/dynamics.py): RMS swing model."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.dynamics import out_of_step, simulate_transient_stability

REPO = Path(__file__).resolve().parents[2]
NO_FAULT = (
    "No fault acts during the simulated time, so nothing disturbs the network and the result "
    "says nothing about stability after a fault."
)
FACTORY = REPO / "examples" / "factory_substation.volt.json"


def _smib_grid(gen_p_mw: float = 50.0) -> VoltGrid:
    """Single machine infinite bus: gen -- line -- infinite bus, small load."""
    return VoltGrid.model_validate(
        {
            "id": "smib",
            "frequency_hz": 50,
            "buses": [
                {"id": "bus-gen", "vn_kv": 11.0},
                {"id": "bus-grid", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-grid", "vm_pu": 1.0, "va_degree": 0.0}
            ],
            "lines": [
                {
                    "id": "line-1",
                    "from_bus": "bus-gen",
                    "to_bus": "bus-grid",
                    "length_km": 10.0,
                    "r_ohm_per_km": 0.01,
                    "x_ohm_per_km": 0.1,
                    "max_i_ka": 1.0,
                }
            ],
            "loads": [{"id": "load-1", "bus": "bus-gen", "p_mw": 5.0, "q_mvar": 2.0}],
            "generators": [
                {"id": "gen-1", "bus": "bus-gen", "p_mw": gen_p_mw, "sn_mva": 100.0, "vm_pu": 1.0}
            ],
        }
    )


def test_smib_no_fault_delta_stays_bounded():
    grid = _smib_grid()
    res = simulate_transient_stability(
        grid,
        machine_params={"gen-1": {"H": 5.0, "D": 0.01}},
        events=[],
        t_end_s=2.0,
        dt_s=0.01,
    )
    assert res["stable"], res["messages"]
    delta = np.array(res["machines"]["gen-1"]["delta_deg"])
    assert float(np.max(np.abs(delta - delta[0]))) < 10.0


def test_smib_fault_excursions_grow():
    grid = _smib_grid()
    events = [
        {"time_s": 0.1, "clear_time_s": 0.25, "bus": "bus-gen", "impedance_pu": 0.05}
    ]
    res = simulate_transient_stability(grid, events=events, t_end_s=2.0, dt_s=0.01)
    delta = np.array(res["machines"]["gen-1"]["delta_deg"])
    assert float(np.max(np.abs(delta - delta[0]))) > 5.0


def test_smib_severe_fault_loss_of_synchronism():
    grid = _smib_grid()
    events = [
        {"time_s": 0.1, "clear_time_s": 0.6, "bus": "bus-gen", "impedance_pu": 0.01}
    ]
    res = simulate_transient_stability(grid, events=events, t_end_s=3.0, dt_s=0.01)
    assert (not res["stable"]) or res["loss_of_synchronism"]


def test_no_generators_graceful_message():
    grid = VoltGrid.model_validate(
        {
            "id": "nosync",
            "buses": [{"id": "b", "vn_kv": 11.0}],
            "external_grids": [
                {"id": "grid", "bus": "b", "vm_pu": 1.0, "s_sc_max_mva": 250.0}
            ],
            "loads": [{"id": "l", "bus": "b", "p_mw": 1.0}],
        }
    )
    res = simulate_transient_stability(grid)
    assert not res["stable"]
    assert res["machines"] == {}
    assert res["t"] == []
    assert res["messages"]


def test_factory_no_synchronous_generators():
    grid = VoltGrid.model_validate(json.loads(FACTORY.read_text(encoding="utf-8")))
    res = simulate_transient_stability(grid)
    assert not res["stable"]
    assert res["machines"] == {}
    assert res["messages"]


def test_matching_reactive_power_equilibrium_and_initial_angle():
    """Fault 1: I = conj(S/V); machine with matching LF Q stays flat within 0.01 deg."""
    import cmath
    import math

    # 0.2 pu lossless line on 100 MVA, 11 kV base: Zbase = 1.21 ohm -> X = 0.242 ohm
    v_term = 1.05
    p_mw = 50.0
    p_pu = p_mw / 100.0
    x_line_pu = 0.2
    xd_pu = 0.25

    # Hand formula: P = (V * Vinf / X) * sin(theta), Q = (V^2 - V*Vinf*cos(theta)) / X
    theta_rad = math.asin(p_pu / (v_term * 1.0 / x_line_pu))
    q_pu = (v_term**2 - v_term * 1.0 * math.cos(theta_rad)) / x_line_pu
    q_mvar = q_pu * 100.0
    cos_phi = p_mw / math.hypot(p_mw, q_mvar)

    v_complex = v_term * cmath.exp(1j * theta_rad)
    i_expected = (complex(p_pu, q_pu) / v_complex).conjugate()
    e_expected = v_complex + 1j * xd_pu * i_expected
    delta0_expected_deg = math.degrees(cmath.phase(e_expected))

    grid = VoltGrid.model_validate(
        {
            "id": "eq1",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [
                {"id": "bus-gen", "vn_kv": 11.0},
                {"id": "bus-grid", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-grid", "vm_pu": 1.0, "va_degree": 0.0}
            ],
            "lines": [
                {
                    "id": "line-1",
                    "from_bus": "bus-gen",
                    "to_bus": "bus-grid",
                    "length_km": 1.0,
                    "r_ohm_per_km": 0.0,
                    "x_ohm_per_km": 0.242,
                    "max_i_ka": 10.0,
                }
            ],
            "generators": [
                {
                    "id": "gen-1",
                    "bus": "bus-gen",
                    "p_mw": p_mw,
                    "sn_mva": 100.0,
                    "vm_pu": v_term,
                    "cos_phi": cos_phi,
                    "xdss_pu": xd_pu,
                }
            ],
        }
    )
    res = simulate_transient_stability(grid, events=[], t_end_s=2.0, dt_s=0.005)
    assert res["stable"], res["messages"]
    delta = np.array(res["machines"]["gen-1"]["delta_deg"])
    assert delta[0] == pytest.approx(delta0_expected_deg, abs=1e-3)
    assert float(np.max(np.abs(delta - delta[0]))) < 0.01


def test_reactive_power_from_lf_bus_balance_keeps_equilibrium_and_ext_grid_warns():
    """On a generator bus without external grid, Q comes from LF balance so delta stays flat even without cos_phi.
    When an external grid shares the generator bus, PF Q is kept and a plain message is added."""
    grid = VoltGrid.model_validate(
        {
            "id": "q-balance",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [
                {"id": "bus-gen", "vn_kv": 11.0},
                {"id": "bus-grid", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-grid", "vm_pu": 1.0, "va_degree": 0.0}
            ],
            "lines": [
                {
                    "id": "line-1",
                    "from_bus": "bus-gen",
                    "to_bus": "bus-grid",
                    "length_km": 1.0,
                    "r_ohm_per_km": 0.0,
                    "x_ohm_per_km": 0.242,
                    "max_i_ka": 10.0,
                }
            ],
            "generators": [
                {
                    "id": "gen-1",
                    "bus": "bus-gen",
                    "p_mw": 50.0,
                    "sn_mva": 100.0,
                    "vm_pu": 1.05,
                    "xdss_pu": 0.25,
                }
            ],
        }
    )
    res = simulate_transient_stability(grid, events=[], t_end_s=0.5, dt_s=0.005)
    assert res["stable"], res["messages"]
    delta = np.array(res["machines"]["gen-1"]["delta_deg"])
    assert float(np.max(np.abs(delta - delta[0]))) < 0.01

    shared_grid = VoltGrid.model_validate(
        {
            "id": "q-shared-ext",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [{"id": "bus-1", "vn_kv": 11.0}],
            "external_grids": [{"id": "grid", "bus": "bus-1", "vm_pu": 1.0, "va_degree": 0.0}],
            "generators": [
                {"id": "gen-1", "bus": "bus-1", "p_mw": 10.0, "sn_mva": 50.0, "vm_pu": 1.0, "cos_phi": 0.9}
            ],
        }
    )
    shared_res = simulate_transient_stability(shared_grid, events=[], t_end_s=0.5, dt_s=0.005)
    assert any("reactive power" in m.lower() for m in shared_res["messages"])


def test_bus_balance_signs_with_load_and_static_gen_and_omitted_elements():
    """Verify LF bus-balance Q signs against pandapower res_gen for gen+load, gen+sgen, shared buses, and omitted messages."""
    import pandapower as pp
    from voltengine.solvers.pandapower_bridge import to_pandapower

    for extra_key, extra_list, expected_msg_substr in (
        ("loads", [{"id": "ld-1", "bus": "bus-gen", "p_mw": 10.0, "q_mvar": 6.0, "scaling": 0.5}], None),
        ("static_generators", [{"id": "sg-1", "bus": "bus-gen", "p_mw": 4.0, "q_mvar": 3.0, "scaling": 0.5}], "sg-1"),
    ):
        grid = VoltGrid.model_validate(
            {
                "id": f"bal-{extra_key}",
                "frequency_hz": 50,
                "sn_mva": 100.0,
                "buses": [{"id": "bus-gen", "vn_kv": 11.0}, {"id": "bus-grid", "vn_kv": 11.0}],
                "external_grids": [{"id": "grid", "bus": "bus-grid", "vm_pu": 1.0, "va_degree": 0.0}],
                "lines": [
                    {
                        "id": "line-1",
                        "from_bus": "bus-gen",
                        "to_bus": "bus-grid",
                        "length_km": 1.0,
                        "r_ohm_per_km": 0.0,
                        "x_ohm_per_km": 0.242,
                        "max_i_ka": 10.0,
                    }
                ],
                "generators": [
                    {"id": "gen-1", "bus": "bus-gen", "p_mw": 40.0, "sn_mva": 100.0, "vm_pu": 1.05, "cos_phi": 0.8}
                ],
                extra_key: extra_list,
            }
        )
        net, ids = to_pandapower(grid)
        pp.runpp(net)
        res_gen_q = float(net.res_gen.loc[ids.pp_ref("gen-1"), "q_mvar"])
        res_bus_q = float(net.res_bus.loc[ids.pp_ref("bus-gen"), "q_mvar"])
        if extra_key == "loads":
            assert (3.0 - res_bus_q) == pytest.approx(res_gen_q, abs=1e-6)
        else:
            assert (0.0 - 1.5 - res_bus_q) == pytest.approx(res_gen_q, abs=1e-6)

        res = simulate_transient_stability(grid, events=[], t_end_s=1.0, dt_s=0.005)
        assert res["stable"], res["messages"]
        if extra_key == "loads":
            delta = np.array(res["machines"]["gen-1"]["delta_deg"])
            assert float(np.max(np.abs(delta - delta[0]))) < 0.01
        if expected_msg_substr:
            assert any(expected_msg_substr in m for m in res["messages"])

    # Multiple generators on one bus share LF Q by rating and remain flat.
    two_gen = VoltGrid.model_validate(
        {
            "id": "two-gen-bus",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [{"id": "bus-gen", "vn_kv": 11.0}, {"id": "bus-grid", "vn_kv": 11.0}],
            "external_grids": [{"id": "grid", "bus": "bus-grid", "vm_pu": 1.0, "va_degree": 0.0}],
            "lines": [
                {
                    "id": "line-1",
                    "from_bus": "bus-gen",
                    "to_bus": "bus-grid",
                    "length_km": 1.0,
                    "r_ohm_per_km": 0.0,
                    "x_ohm_per_km": 0.242,
                    "max_i_ka": 10.0,
                }
            ],
            "generators": [
                {"id": "g1", "bus": "bus-gen", "p_mw": 20.0, "sn_mva": 60.0, "vm_pu": 1.05, "cos_phi": 0.8},
                {"id": "g2", "bus": "bus-gen", "p_mw": 10.0, "sn_mva": 30.0, "vm_pu": 1.05, "cos_phi": 0.95},
            ],
        }
    )
    res_two = simulate_transient_stability(two_gen, events=[], t_end_s=1.0, dt_s=0.005)
    assert res_two["stable"]
    for gid in ("g1", "g2"):
        d = np.array(res_two["machines"][gid]["delta_deg"])
        assert float(np.max(np.abs(d - d[0]))) < 0.01

    # Storages, shunts, static generators, and 3W units are named/reported without duplicating 3W.
    omitted_grid = VoltGrid.model_validate(
        {
            "id": "omitted",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [
                {"id": "bus-gen", "vn_kv": 11.0},
                {"id": "bus-grid", "vn_kv": 11.0},
                {"id": "bus-lv", "vn_kv": 0.4},
            ],
            "external_grids": [{"id": "grid", "bus": "bus-grid", "vm_pu": 1.0}],
            "lines": [
                {
                    "id": "line-1",
                    "from_bus": "bus-gen",
                    "to_bus": "bus-grid",
                    "length_km": 1.0,
                    "r_ohm_per_km": 0.01,
                    "x_ohm_per_km": 0.2,
                    "max_i_ka": 1.0,
                }
            ],
            "generators": [{"id": "gen-1", "bus": "bus-gen", "p_mw": 10.0, "sn_mva": 50.0, "vm_pu": 1.0}],
            "static_generators": [{"id": "sg-omit", "bus": "bus-gen", "p_mw": 1.0}],
            "storages": [{"id": "st-omit", "bus": "bus-gen", "p_mw": 0.5, "max_e_mwh": 2.0}],
            "shunts": [{"id": "sh-omit", "bus": "bus-gen", "q_mvar": -1.0}],
            "transformers3w": [
                {
                    "id": "t3-omit",
                    "hv_bus": "bus-grid",
                    "mv_bus": "bus-gen",
                    "lv_bus": "bus-lv",
                    "sn_hv_mva": 10.0,
                    "sn_mv_mva": 10.0,
                    "sn_lv_mva": 5.0,
                    "vn_hv_kv": 11.0,
                    "vn_mv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_hv_percent": 10.0,
                    "vk_mv_percent": 10.0,
                    "vk_lv_percent": 10.0,
                    "vkr_hv_percent": 0.5,
                    "vkr_mv_percent": 0.5,
                    "vkr_lv_percent": 0.5,
                }
            ],
        }
    )
    res_omit = simulate_transient_stability(omitted_grid, events=[], t_end_s=0.2, dt_s=0.01)
    joined = "\n".join(res_omit["messages"])
    assert "sg-omit" in joined
    assert "st-omit" in joined
    assert "sh-omit" in joined
    assert sum("three-winding" in m.lower() for m in res_omit["messages"]) == 1


def test_load_scaling_matches_equivalent_unscaled_load():
    """Fault 2: load with scaling=3 matches a 3x load at scaling=1."""
    base_dict = _smib_grid().model_dump(mode="json")
    events = [{"type": "fault", "time_s": 0.1, "clear_time_s": 0.35, "bus": "bus-gen", "impedance_pu": 0.05}]

    scaled_dict = json.loads(json.dumps(base_dict))
    scaled_dict["loads"][0]["scaling"] = 3.0
    equiv_dict = json.loads(json.dumps(base_dict))
    equiv_dict["loads"][0]["p_mw"] *= 3.0
    equiv_dict["loads"][0]["q_mvar"] *= 3.0

    res_scaled = simulate_transient_stability(
        VoltGrid.model_validate(scaled_dict), events=events, t_end_s=2.0, dt_s=0.005
    )
    res_equiv = simulate_transient_stability(
        VoltGrid.model_validate(equiv_dict), events=events, t_end_s=2.0, dt_s=0.005
    )
    assert res_scaled["machines"]["gen-1"]["delta_deg"] == pytest.approx(
        res_equiv["machines"]["gen-1"]["delta_deg"], abs=1e-6
    )

    # scaling=0.0 must mean zero load, not default to 1.0
    zero_dict = json.loads(json.dumps(base_dict))
    zero_dict["loads"][0]["scaling"] = 0.0
    noload_dict = json.loads(json.dumps(base_dict))
    noload_dict["loads"] = []
    res_zero = simulate_transient_stability(
        VoltGrid.model_validate(zero_dict), events=events, t_end_s=1.0, dt_s=0.005
    )
    res_noload = simulate_transient_stability(
        VoltGrid.model_validate(noload_dict), events=events, t_end_s=1.0, dt_s=0.005
    )
    assert res_zero["machines"]["gen-1"]["delta_deg"] == pytest.approx(
        res_noload["machines"]["gen-1"]["delta_deg"], abs=1e-6
    )


def test_zero_impedance_bolted_fault_and_unsupported_events():
    """Fault 3: z=0 bolted fault uses tiny impedance (insensitive 1e-6 vs 1e-8); unsupported events fail plainly."""
    grid = _smib_grid()

    res_zero_ev = simulate_transient_stability(
        grid,
        events=[{"type": "fault", "time_s": 0.1, "clear_time_s": 0.25, "bus": "bus-gen", "impedance_pu": 0.0}],
        t_end_s=1.5,
        dt_s=0.005,
    )
    res_zero_arg = simulate_transient_stability(
        grid,
        events=[{"type": "fault", "time_s": 0.1, "clear_time_s": 0.25, "bus": "bus-gen"}],
        t_end_s=1.5,
        dt_s=0.005,
        fault_impedance_pu=0.0,
    )
    res_1e6 = simulate_transient_stability(
        grid,
        events=[{"type": "fault", "time_s": 0.1, "clear_time_s": 0.25, "bus": "bus-gen", "impedance_pu": 1e-6}],
        t_end_s=1.5,
        dt_s=0.005,
    )
    res_1e8 = simulate_transient_stability(
        grid,
        events=[{"type": "fault", "time_s": 0.1, "clear_time_s": 0.25, "bus": "bus-gen", "impedance_pu": 1e-8}],
        t_end_s=1.5,
        dt_s=0.005,
    )
    res_nofault = simulate_transient_stability(grid, events=[], t_end_s=1.5, dt_s=0.005)

    peak_zero = max(res_zero_ev["machines"]["gen-1"]["delta_deg"])
    peak_arg = max(res_zero_arg["machines"]["gen-1"]["delta_deg"])
    peak_1e6 = max(res_1e6["machines"]["gen-1"]["delta_deg"])
    peak_1e8 = max(res_1e8["machines"]["gen-1"]["delta_deg"])
    peak_none = max(res_nofault["machines"]["gen-1"]["delta_deg"])

    assert peak_1e6 == pytest.approx(peak_1e8, abs=0.01)
    assert peak_zero == pytest.approx(peak_1e6, abs=0.01)
    assert peak_arg == pytest.approx(peak_1e6, abs=0.01)
    assert peak_zero > peak_none + 10.0

    # ANDES-style fault fields (t_on, t_off, z) also work cleanly
    res_andes_shape = simulate_transient_stability(
        grid,
        events=[{"type": "fault", "bus": "bus-gen", "t_on": 0.1, "t_off": 0.25, "z": 1e-6}],
        t_end_s=1.5,
        dt_s=0.005,
    )
    assert res_andes_shape["machines"]["gen-1"]["delta_deg"] == pytest.approx(
        res_1e6["machines"]["gen-1"]["delta_deg"], abs=1e-6
    )

    # Unsupported event types/fields return the failure shape with a plain message
    for bad_event in (
        {"type": "trip", "element": "line", "id": "line-1", "t": 0.2},
        {"type": "load_shed", "bus": "bus-gen", "time_s": 0.2},
        {"type": "fault", "bus": "missing-bus", "time_s": 0.1, "clear_time_s": 0.2},
        {"type": "fault", "bus": "bus-gen", "time_s": 0.1, "clear_time_s": 0.2, "fault_type": "1ph"},
    ):
        bad = simulate_transient_stability(grid, events=[bad_event], t_end_s=1.0, dt_s=0.005)
        assert bad["stable"] is False
        assert bad["t"] == []
        assert bad["machines"] == {}
        assert bad["messages"]


# --------------------------------------------------------------- starting point of the study


def _step_up_grid(shift: float = 0.0, c_nf: float = 0.0, **trafo) -> VoltGrid:
    """External grid 110 kV - 80 km line - step-up transformer - 90 MW generator."""
    return VoltGrid.model_validate(
        {
            "id": "step-up",
            "buses": [{"id": "g", "vn_kv": 110.0}, {"id": "hv", "vn_kv": 110.0}, {"id": "mv", "vn_kv": 11.0}],
            "external_grids": [{"id": "eg", "bus": "g"}],
            "lines": [
                {
                    "id": "l", "from_bus": "g", "to_bus": "hv", "length_km": 80.0, "r_ohm_per_km": 0.06,
                    "x_ohm_per_km": 0.4, "c_nf_per_km": c_nf, "max_i_ka": 1.0,
                }
            ],
            "transformers": [
                {
                    "id": "t", "hv_bus": "hv", "lv_bus": "mv", "sn_mva": 120.0, "vn_hv_kv": 110.0,
                    "vn_lv_kv": 11.0, "vk_percent": 12.0, "vkr_percent": 0.4, "shift_degree": shift, **trafo,
                }
            ],
            "generators": [
                {"id": "G", "bus": "mv", "p_mw": 90.0, "sn_mva": 110.0, "vm_pu": 1.02, "h_s": 5.0, "xdp_pu": 0.25,
                 "d_pu": 1.0}
            ],
        }
    )


def _critical_clearing_s(grid: VoltGrid) -> float:
    low, high = 0.05, 0.8
    while high - low > 0.005:
        mid = (low + high) / 2.0
        fault = {"bus": "hv", "time_s": 0.0, "clear_time_s": mid, "impedance_pu": 0.0}
        ok = simulate_transient_stability(grid, {"G": {"H": 4.0}}, [fault], t_end_s=2.0, dt_s=0.01)["stable"]
        low, high = (mid, high) if ok else (low, mid)
    return low


def _assert_flat(res: dict) -> None:
    assert res["machines"], res["messages"]
    for row in res["machines"].values():
        delta = np.array(row["delta_deg"])
        assert float(np.max(np.abs(delta - delta[0]))) < 0.01


def test_transformer_phase_shift_does_not_change_the_swing():
    """The vector group turns the voltages, not the rotor against its own network."""
    fault = [{"bus": "hv", "time_s": 0.1, "clear_time_s": 0.3, "impedance_pu": 0.0}]
    reference = simulate_transient_stability(_step_up_grid(0.0), {"G": {"H": 4.0}}, fault)
    reference_clearing = _critical_clearing_s(_step_up_grid(0.0))
    assert 0.1 < reference_clearing < 0.7
    for shift in (30.0, 180.0, 330.0):
        grid = _step_up_grid(shift)
        still = simulate_transient_stability(grid)
        _assert_flat(still)
        assert still["stable"] and still["messages"] == [NO_FAULT]
        res = simulate_transient_stability(grid, {"G": {"H": 4.0}}, fault)
        assert res["machines"]["G"]["delta_deg"] == pytest.approx(
            reference["machines"]["G"]["delta_deg"], abs=1e-3
        )
        assert res["stable"] == reference["stable"]
        assert _critical_clearing_s(grid) == reference_clearing


def test_separation_of_two_machines_has_no_winding_shift():
    def two(shift: float) -> VoltGrid:
        raw = _step_up_grid(shift).model_dump(mode="json")
        raw["generators"].append({"id": "G2", "bus": "hv", "p_mw": 20.0, "sn_mva": 50.0, "xdss_pu": 0.25})
        return VoltGrid.model_validate(raw)

    res = simulate_transient_stability(two(330.0))
    _assert_flat(res)
    assert res["max_delta_separation_deg"] == pytest.approx(
        simulate_transient_stability(two(0.0))["max_delta_separation_deg"], abs=1e-4
    )


def test_no_event_stays_flat_with_charging_tap_ratio_and_unequal_shifts():
    for grid in (
        _step_up_grid(330.0, c_nf=300.0),
        _step_up_grid(330.0, tap_pos=4, tap_min=-9, tap_max=9, tap_step_percent=1.5),
        _step_up_grid(330.0, tap_side="lv", tap_pos=-4, tap_min=-9, tap_max=9, tap_step_percent=1.5),
        _step_up_grid(330.0, vn_hv_kv=118.0, vn_lv_kv=10.5),
    ):
        res = simulate_transient_stability(grid)
        _assert_flat(res)
        assert res["messages"] == [NO_FAULT]

    # Shifts of 330 and 335 deg in parallel drive a circulating power that must stay in the network.
    raw = _step_up_grid(330.0).model_dump(mode="json")
    raw["transformers"].append({**raw["transformers"][0], "id": "t2", "shift_degree": 335.0})
    res = simulate_transient_stability(VoltGrid.model_validate(raw))
    _assert_flat(res)
    assert res["messages"] == [NO_FAULT]


def test_slack_generator_uses_the_power_of_the_load_flow():
    def island(p_mw: float) -> VoltGrid:
        return VoltGrid.model_validate(
            {
                "id": "island",
                "buses": [{"id": "a", "vn_kv": 20.0}, {"id": "b", "vn_kv": 20.0}],
                "lines": [
                    {"id": "l", "from_bus": "a", "to_bus": "b", "length_km": 10.0, "r_ohm_per_km": 0.0,
                     "x_ohm_per_km": 0.35, "max_i_ka": 1.0}
                ],
                "loads": [{"id": "ld", "bus": "b", "p_mw": 25.0, "q_mvar": 8.0}],
                "generators": [
                    {"id": "S", "name": "Main set", "bus": "a", "p_mw": p_mw, "sn_mva": 40.0, "slack": True,
                     "h_s": 5.0, "xdp_pu": 0.25, "d_pu": 1.0},
                    {"id": "G", "bus": "b", "p_mw": 10.0, "sn_mva": 20.0, "h_s": 5.0, "xdp_pu": 0.25,
                     "d_pu": 1.0},
                ],
            }
        )

    # The line has no resistance, so the slack generator gives 25 - 10 = 15 MW.
    exact = simulate_transient_stability(island(15.0))
    _assert_flat(exact)
    assert exact["messages"] == [NO_FAULT]
    for entered in (0.0, 80.0):
        res = simulate_transient_stability(island(entered))
        _assert_flat(res)
        assert res["machines"]["S"]["delta_deg"][0] == pytest.approx(
            exact["machines"]["S"]["delta_deg"][0], abs=1e-4
        )
        assert any("Main set" in m and "15.00 MW" in m for m in res["messages"])

    # A slack generator can also absorb: 25 MW load against 35 MW from the other machine.
    raw = island(0.0).model_dump(mode="json")
    raw["generators"][1].update(p_mw=35.0, sn_mva=50.0)
    absorbing = simulate_transient_stability(VoltGrid.model_validate(raw))
    _assert_flat(absorbing)
    assert any("-10.00 MW" in m for m in absorbing["messages"])


def test_unbalanced_start_is_reported():
    raw = _step_up_grid(330.0).model_dump(mode="json")
    raw["static_generators"] = [{"id": "pv", "bus": "hv", "p_mw": 30.0}]
    res = simulate_transient_stability(VoltGrid.model_validate(raw))
    assert any("differs from the mechanical power" in m and "90.00 MW" in m for m in res["messages"])


# --------------------------------------------------------------- entered data and loss of synchronism


def _plant(count: int, grid_angle: float = 0.0, **machine) -> VoltGrid:
    """External grid - lossless 60 km line - 90 MW plant of ``count`` equal units, 100 MVA together."""
    return VoltGrid.model_validate(
        {
            "id": "plant",
            "buses": [{"id": "g", "vn_kv": 110.0}, {"id": "hv", "vn_kv": 110.0}]
            + [{"id": f"mv{k}", "vn_kv": 11.0} for k in range(count)],
            "external_grids": [{"id": "eg", "bus": "g", "va_degree": grid_angle}],
            "lines": [
                {"id": "l", "from_bus": "g", "to_bus": "hv", "length_km": 60.0, "r_ohm_per_km": 0.0,
                 "x_ohm_per_km": 0.4, "max_i_ka": 1.0}
            ],
            "transformers": [
                {"id": f"t{k}", "hv_bus": "hv", "lv_bus": f"mv{k}", "sn_mva": 120.0 / count, "vn_hv_kv": 110.0,
                 "vn_lv_kv": 11.0, "vk_percent": 12.0, "vkr_percent": 0.0}
                for k in range(count)
            ],
            "generators": [
                {"id": f"G{k}", "bus": f"mv{k}", "p_mw": 90.0 / count, "sn_mva": 100.0 / count, "vm_pu": 1.0,
                 **machine}
                for k in range(count)
            ],
        }
    )


def _plant_fault(grid: VoltGrid, clearing_s: float, **options) -> dict:
    fault = {"bus": "hv", "time_s": 0.0, "clear_time_s": clearing_s, "impedance_pu": 0.0}
    return simulate_transient_stability(grid, events=[fault], t_end_s=2.0, **options)


def _equal_area_clearing_s(h_s: float, xdp: float) -> float:
    """Critical clearing time of ``_plant`` by the equal-area criterion; no power during the fault."""
    pm, x_net = 0.9, 0.4 * 60.0 * 100.0 / 110.0**2 + 0.12 * 100.0 / 120.0
    v = np.exp(1j * np.arcsin(pm * x_net))
    e = v + 1j * xdp * (v - 1.0) / (1j * x_net)
    d0, p_max = np.angle(e), abs(e) / (x_net + xdp)
    d_max = np.pi - d0
    d_clear = np.arccos(pm / p_max * (d_max - d0) + np.cos(d_max))
    return float(np.sqrt(4.0 * h_s * (d_clear - d0) / (2.0 * np.pi * 50.0 * pm)))


@pytest.mark.parametrize("count", [1, 2, 3])
@pytest.mark.parametrize(("h_s", "xdp"), [(2.0, 0.35), (6.0, 0.2)])
def test_critical_clearing_time_follows_the_equal_area_criterion(count, h_s, xdp):
    limit = _equal_area_clearing_s(h_s, xdp)
    grid = _plant(count, h_s=h_s, xdp_pu=xdp, xdss_pu=0.15, d_pu=0.0)
    held = _plant_fault(grid, 0.98 * limit)
    assert held["stable"] and held["messages"] == []
    lost = _plant_fault(grid, 1.02 * limit)
    assert not lost["stable"]
    assert lost["loss_of_synchronism"] == [f"G{k}" for k in range(count)]
    assert lost["max_delta_separation_deg"] > 180.0


def test_splitting_a_plant_into_equal_units_changes_nothing():
    for clearing in (0.2, 0.6):
        one, two = (_plant_fault(_plant(count), clearing) for count in (1, 2))
        assert two["stable"] == one["stable"] == (clearing == 0.2)
        assert two["machines"]["G0"]["delta_deg"] == pytest.approx(one["machines"]["G0"]["delta_deg"], abs=1e-3)
        assert two["max_delta_separation_deg"] == pytest.approx(one["max_delta_separation_deg"], rel=1e-6)


@pytest.mark.parametrize("count", [1, 2])
def test_angle_of_the_external_grid_does_not_matter(count):
    data = {"h_s": 4.0, "xdp_pu": 0.3}
    reference = _plant_fault(_plant(count, **data), 0.15)
    turned = _plant_fault(_plant(count, grid_angle=170.0, **data), 0.15)
    assert reference["stable"] and turned["stable"]
    assert turned["max_delta_separation_deg"] == pytest.approx(reference["max_delta_separation_deg"], abs=1e-3)


@pytest.mark.parametrize("count", [1, 2])
def test_entered_damping_is_on_the_machine_base(count):
    """2 H d(speed)/dt = Pm - Pe - D speed, so a small swing decays with exp(-D t / (4 H))."""
    h_s, d_pu = 2.0, 10.0
    res = _plant_fault(_plant(count, h_s=h_s, xdp_pu=0.3, d_pu=d_pu), 0.005, dt_s=0.001)
    t, speed = np.array(res["t"]), np.array(res["machines"]["G0"]["speed_deviation_pu"])
    peaks = [k for k in range(1, len(t) - 1) if speed[k - 1] < speed[k] >= speed[k + 1] and t[k] > 0.1]
    first, last = peaks[0], peaks[-1]
    decay = np.log(speed[first] / speed[last]) / (t[last] - t[first])
    assert decay == pytest.approx(d_pu / (4.0 * h_s), rel=0.02)


def test_each_separate_network_is_judged_on_its_own():
    data = {"h_s": 4.0, "xdp_pu": 0.3}
    raw = _plant(2, **data).model_dump(mode="json")
    raw["buses"] += [{"id": "a", "vn_kv": 20.0}, {"id": "b", "vn_kv": 20.0}]
    raw["lines"].append({"id": "l2", "from_bus": "a", "to_bus": "b", "length_km": 10.0, "r_ohm_per_km": 0.0,
                         "x_ohm_per_km": 0.35, "max_i_ka": 1.0})
    raw["loads"] = [{"id": "ld", "bus": "b", "p_mw": 60.0, "q_mvar": 0.0}]
    raw["generators"] += [
        {"id": "S", "bus": "a", "p_mw": 20.0, "sn_mva": 30.0, "slack": True, **data},
        {"id": "T", "bus": "b", "p_mw": 40.0, "sn_mva": 50.0, **data},
    ]
    both = VoltGrid.model_validate(raw)
    alone = _plant_fault(_plant(2, **data), 0.5)
    res = _plant_fault(both, 0.5)
    assert res["loss_of_synchronism"] == alone["loss_of_synchronism"] == ["G0", "G1"]
    assert res["max_delta_separation_deg"] == pytest.approx(alone["max_delta_separation_deg"], rel=1e-6)

    fault = {"bus": "a", "time_s": 0.0, "clear_time_s": 1.5, "impedance_pu": 0.0}
    res = simulate_transient_stability(both, events=[fault], t_end_s=3.0)
    assert not res["stable"]
    assert res["loss_of_synchronism"] == ["S", "T"]


def test_assumed_machine_data_is_named():
    raw = _plant(3).model_dump(mode="json")
    raw["generators"][0].update(name="Unit A", xdss_pu=0.2)
    raw["generators"][1].update(name="Unit B", h_s=4.0, d_pu=2.0)
    raw["generators"][2].update(name="Unit C", h_s=4.0, xdp_pu=0.3, d_pu=2.0)
    messages = simulate_transient_stability(VoltGrid.model_validate(raw), t_end_s=0.1)["messages"]
    assert len(messages) == 5
    assert "inertia" in messages[0] and messages[0].endswith(": Unit A.")
    assert "No damping" in messages[1] and messages[1].endswith(": Unit A.")
    assert "subtransient" in messages[2] and messages[2].endswith(": Unit A.")
    assert "0.25 per unit" in messages[3] and messages[3].endswith(": Unit B.")
    assert messages[4] == NO_FAULT

    given = {g["id"]: {"H": 4.0, "xd_pu": 0.3, "D": 0.01} for g in raw["generators"]}
    assert simulate_transient_stability(VoltGrid.model_validate(raw), given, t_end_s=0.1)["messages"] == [
        NO_FAULT
    ]


def test_study_data_wins_over_entered_data_and_zero_inertia_is_refused():
    override = {"G0": {"H": 4.0, "xd_pu": 0.3, "D": 0.0}}
    want = _plant_fault(_plant(1, h_s=4.0, xdp_pu=0.3, d_pu=0.0), 0.1)
    got = _plant_fault(_plant(1, h_s=2.0, xdp_pu=0.4, d_pu=5.0), 0.1, machine_params=override)
    assert got["machines"]["G0"]["delta_deg"] == pytest.approx(want["machines"]["G0"]["delta_deg"], abs=1e-9)

    refused = _plant_fault(_plant(1, h_s=0.0), 0.1)
    assert not refused["stable"] and "inertia" in refused["messages"][-1]


@pytest.mark.parametrize("data", [{"h_s": 2.0, "xdp_pu": 0.35, "d_pu": 3.0}, {}])
def test_an_empty_study_value_counts_as_not_given(data):
    grid = _plant(1, **data)
    want = _plant_fault(grid, 0.2)
    for blank in ({"H": None}, {"xd_pu": None}, {"D": None}, {"H": None, "xd_pu": None, "D": None}, None):
        assert _plant_fault(grid, 0.2, machine_params={"G0": blank}) == want


def test_default_damping_is_one_per_unit_on_the_machine_rating():
    """500 MVA unit at 300 MW against a separate solution of its swing equation with a damping of 1."""
    from scipy.integrate import solve_ivp

    raw = _plant(1, h_s=2.5, xdp_pu=0.3).model_dump(mode="json")
    raw["lines"][0]["length_km"] = 12.0  # 4.8 ohm
    raw["transformers"][0]["sn_mva"] = 500.0
    raw["generators"][0].update(sn_mva=500.0, p_mw=300.0, name="Big set")
    grid = VoltGrid.model_validate(raw)

    # Per unit of 500 MVA.
    pm, x_net, w0 = 0.6, 4.8 * 500.0 / 110.0**2 + 0.12, 2.0 * np.pi * 50.0
    v = np.exp(1j * np.arcsin(pm * x_net))
    e = v + 0.3j * (v - 1.0) / (1j * x_net)
    p_max = abs(e) / (x_net + 0.3)

    def peak_deg(clearing: float) -> float:
        def swing(faulted):
            return lambda _t, y: [
                w0 * y[1], (pm - (0.0 if faulted else p_max * np.sin(y[0])) - 1.0 * y[1]) / (2.0 * 2.5)
            ]

        tight = {"rtol": 1e-9, "atol": 1e-10}
        first = solve_ivp(swing(True), (0.0, clearing), [np.angle(e), 0.0], **tight)
        then = solve_ivp(swing(False), (clearing, 2.0), first.y[:, -1], max_step=0.005, **tight)
        return float(np.rad2deg(max(first.y[0].max(), then.y[0].max())))

    held, lost = _plant_fault(grid, 0.25), _plant_fault(grid, 0.269)
    assert held["stable"] and peak_deg(0.25) < 180.0
    assert max(held["machines"]["G0"]["delta_deg"]) == pytest.approx(peak_deg(0.25), abs=0.1)
    assert not lost["stable"] and peak_deg(0.269) > 180.0
    assert len(held["messages"]) == 1
    assert "No damping was entered, so 1 per unit" in held["messages"][0]
    assert held["messages"][0].endswith(": Big set.")


# --------------------------------------------------------------- three-winding step-up transformer


def _behind_three_winding(**generator) -> VoltGrid:
    """External grid - 24 ohm line - 110/20/11 kV transformer - 90 MW generator on the 11 kV winding."""
    raw = _plant(1, h_s=5.0, xdp_pu=0.3, d_pu=1.0, name="Unit A", **generator).model_dump(mode="json")
    raw["transformers"] = []
    raw["buses"].append({"id": "tertiary", "vn_kv": 20.0})
    raw["transformers3w"] = [
        {
            "id": "t3", "hv_bus": "hv", "mv_bus": "tertiary", "lv_bus": "mv0", "sn_hv_mva": 120.0,
            "sn_mv_mva": 120.0, "sn_lv_mva": 120.0, "vn_hv_kv": 110.0, "vn_mv_kv": 20.0, "vn_lv_kv": 11.0,
            "vk_hv_percent": 12.0, "vk_mv_percent": 12.0, "vk_lv_percent": 12.0,
            "vkr_hv_percent": 0.0, "vkr_mv_percent": 0.0, "vkr_lv_percent": 0.0,
        }
    ]
    return VoltGrid.model_validate(raw)


@pytest.mark.parametrize("slack", [False, True])
def test_no_verdict_for_a_machine_behind_a_three_winding_transformer(slack):
    # The same unit behind an equal two-winding transformer loses synchronism in the long fault.
    equal = _plant(1, h_s=5.0, xdp_pu=0.3, d_pu=1.0)
    assert not _plant_fault(equal, 1.0)["stable"]

    grid = _behind_three_winding(slack=slack)
    for res in (simulate_transient_stability(grid), _plant_fault(grid, 0.2), _plant_fault(grid, 1.0)):
        assert res["stable"] is False
        assert res["t"] == [] and res["machines"] == {}
        assert "cannot be judged" in res["messages"][-1] and res["messages"][-1].endswith(": Unit A.")


def test_three_winding_transformer_elsewhere_does_not_stop_the_study():
    """An unloaded unit on the grid busbar takes no power, so the swing is the same without it."""
    data = {"h_s": 5.0, "xdp_pu": 0.3, "d_pu": 1.0}
    raw = _plant(2, **data).model_dump(mode="json")
    raw["buses"] += [{"id": "x", "vn_kv": 20.0}, {"id": "y", "vn_kv": 11.0}]
    t3 = _behind_three_winding().model_dump(mode="json")["transformers3w"][0]
    raw["transformers3w"] = [{**t3, "hv_bus": "g", "mv_bus": "x", "lv_bus": "y"}]
    res, want = _plant_fault(VoltGrid.model_validate(raw), 0.2), _plant_fault(_plant(2, **data), 0.2)
    assert res["stable"] and want["stable"]
    for gid in ("G0", "G1"):
        assert res["machines"][gid]["delta_deg"] == pytest.approx(want["machines"][gid]["delta_deg"], abs=1e-3)


# --------------------------------------------------------------- study without a disturbance


def test_a_study_that_nothing_disturbs_says_so():
    grid = _plant(1, h_s=5.0, xdp_pu=0.3, d_pu=1.0)
    late = {"bus": "hv", "time_s": 5.0, "clear_time_s": 5.2, "impedance_pu": 0.0}
    for events in (None, [], [late]):
        assert simulate_transient_stability(grid, events=events, t_end_s=1.0)["messages"] == [NO_FAULT]
    assert _plant_fault(grid, 0.1)["messages"] == []


# --------------------------------------------------------------- loss of synchronism


def test_out_of_step_rules():
    # Equal pair ending 190 deg apart: neither exceeds 180 deg from centre, both lost by rule 2.
    angles_pair = np.deg2rad([[0.0, 0.0], [-95.0, 95.0]])
    assert out_of_step(angles_pair, [100.0, 100.0]) == [0, 1]

    # Peak 200 deg apart then coming back together: not lost.
    angles_return = np.deg2rad([[0.0, 0.0], [-100.0, 100.0], [-10.0, 10.0]])
    assert out_of_step(angles_return, [100.0, 100.0]) == []

    # Small machine against a large one: small machine exceeds 90 deg from centre, big one stays close.
    angles_unequal = np.deg2rad([[0.0, 0.0], [190.0, 0.0]])
    assert out_of_step(angles_unequal, [1.0, 9.0]) == [0]

    # Single machine without external grid has nothing to lose step with.
    angles_single = np.deg2rad([[0.0], [400.0]])
    assert out_of_step(angles_single, [100.0]) == []

    # With an external grid reference: single machine > 180 deg from ref is lost.
    assert out_of_step(np.deg2rad([[10.0], [195.0]]), [100.0], ref=0.0) == [0]
    assert out_of_step(np.deg2rad([[10.0], [170.0]]), [100.0], ref=0.0) == []
    # Two machines against a grid ending 200 deg apart (each 100 deg from ref) are both lost.
    assert out_of_step(np.deg2rad([[0.0, 0.0], [100.0, -100.0]]), [100.0, 100.0], ref=0.0) == [0, 1]


def test_two_equal_machines_without_grid_follow_equal_area_criterion():
    import cmath
    import math

    pm, x_half, xdp, h_s = 0.6, 0.1, 0.25, 4.0
    x_line = 2.0 * x_half
    theta = math.asin(pm * x_line)
    va, vb = cmath.exp(1j * theta), 1.0 + 0j
    ia = (va - vb) / (1j * x_line)
    ea, eb = va + 1j * xdp * ia, vb - 1j * xdp * ia
    p_max = abs(ea) * abs(eb) / (x_line + 2.0 * xdp)
    d0 = cmath.phase(ea) - cmath.phase(eb)
    d_max = math.pi - d0
    d_clear = math.acos((pm / p_max) * (d_max - d0) + math.cos(d_max))
    w0 = 2.0 * math.pi * 50.0
    tc = math.sqrt(2.0 * h_s * (d_clear - d0) / (w0 * pm))

    grid = VoltGrid.model_validate(
        {
            "id": "two-equal-island",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 11.0}, {"id": "mid", "vn_kv": 11.0}, {"id": "b", "vn_kv": 11.0}],
            "lines": [
                {
                    "id": "l1", "from_bus": "a", "to_bus": "mid", "length_km": 1.0,
                    "r_ohm_per_km": 0.0, "x_ohm_per_km": 0.121, "max_i_ka": 10.0,
                },
                {
                    "id": "l2", "from_bus": "mid", "to_bus": "b", "length_km": 1.0,
                    "r_ohm_per_km": 0.0, "x_ohm_per_km": 0.121, "max_i_ka": 10.0,
                },
            ],
            "generators": [
                {
                    "id": "G0", "bus": "a", "p_mw": 60.0, "sn_mva": 100.0, "vm_pu": 1.0,
                    "h_s": h_s, "xdp_pu": xdp, "d_pu": 0.0,
                },
                {
                    "id": "G1", "bus": "b", "p_mw": 0.0, "sn_mva": 100.0, "vm_pu": 1.0,
                    "h_s": h_s, "xdp_pu": xdp, "d_pu": 0.0, "slack": True,
                },
            ],
        }
    )

    held = simulate_transient_stability(
        grid,
        events=[{"bus": "mid", "time_s": 0.0, "clear_time_s": 0.98 * tc, "impedance_pu": 0.0}],
        t_end_s=2.0,
        dt_s=0.002,
    )
    assert held["stable"] is True
    assert held["loss_of_synchronism"] == []

    lost = simulate_transient_stability(
        grid,
        events=[{"bus": "mid", "time_s": 0.0, "clear_time_s": 1.02 * tc, "impedance_pu": 0.0}],
        t_end_s=2.0,
        dt_s=0.002,
    )
    assert lost["stable"] is False
    assert lost["loss_of_synchronism"] == ["G0", "G1"]

    # Past the point of no return, but less than a full turn apart: this used to be called stable.
    apart = [a - b for a, b in zip(*(lost["machines"][g]["delta_deg"] for g in ("G0", "G1")))]
    early = simulate_transient_stability(
        grid,
        events=[{"bus": "mid", "time_s": 0.0, "clear_time_s": 1.02 * tc, "impedance_pu": 0.0}],
        t_end_s=next(t for t, d in zip(lost["t"], apart) if d > 200.0),
        dt_s=0.002,
    )
    assert 180.0 < early["max_delta_separation_deg"] < 360.0
    assert early["stable"] is False
    assert early["loss_of_synchronism"] == ["G0", "G1"]


def test_a_swing_past_180_degrees_that_comes_back_is_stable():
    # A long chain: the ends stand far apart, but no neighbour is near its own limit.
    machine = {"sn_mva": 100.0, "vm_pu": 1.0, "h_s": 4.0, "xdp_pu": 0.1, "d_pu": 20.0}
    powers = {"a": 100.0, "b": 0.0, "c": 0.0, "d": 0.0}
    chain = VoltGrid.model_validate(
        {
            "id": "chain",
            "buses": [{"id": b, "vn_kv": 110.0} for b in powers],
            "lines": [
                {"id": f"l{x}{y}", "from_bus": x, "to_bus": y, "length_km": 1.0, "r_ohm_per_km": 0.0,
                 "x_ohm_per_km": 0.65 * 121.0, "max_i_ka": 5.0}
                for x, y in ("ab", "bc", "cd")
            ],
            "loads": [{"id": "ld", "bus": "d", "p_mw": 100.0, "q_mvar": 0.0}],
            "generators": [
                {"id": f"G{b}", "bus": b, "p_mw": p, "slack": b == "d", **machine} for b, p in powers.items()
            ],
        }
    )
    fault = {"bus": "a", "time_s": 0.1, "clear_time_s": 0.23, "impedance_pu": 0.0}
    res = simulate_transient_stability(chain, events=[fault], t_end_s=10.0)
    apart = [x - y for x, y in zip(res["machines"]["Ga"]["delta_deg"], res["machines"]["Gd"]["delta_deg"])]
    assert max(apart) > 180.0
    assert apart[-1] == pytest.approx(apart[0], abs=1.0)
    assert res["stable"] is True and res["loss_of_synchronism"] == []
    assert any("came back together" in m for m in res["messages"])


def test_single_island_machine_and_estimated_rating_messages():
    grid = VoltGrid.model_validate(
        {
            "id": "single-island",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 11.0}, {"id": "b", "vn_kv": 11.0}],
            "lines": [
                {
                    "id": "l1", "from_bus": "a", "to_bus": "b", "length_km": 1.0,
                    "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.1, "max_i_ka": 10.0,
                }
            ],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 50.0, "q_mvar": 10.0}],
            "generators": [
                {
                    "id": "G0", "name": "Island set", "bus": "a", "p_mw": 50.0,
                    "sn_mva": 100.0, "vm_pu": 1.0, "h_s": 4.0, "xdp_pu": 0.25, "d_pu": 1.0,
                    "slack": True, "tags": {"estimated_sn_mva": "100"},
                }
            ],
        }
    )
    res = simulate_transient_stability(
        grid,
        events=[{"bus": "b", "time_s": 0.1, "clear_time_s": 0.3, "impedance_pu": 0.05}],
        t_end_s=1.0,
    )
    assert res["stable"] is True
    assert res["loss_of_synchronism"] == []
    assert any("Nothing else is in the network of Island set" in m for m in res["messages"])
    assert any("estimate, not a published value: Island set" in m for m in res["messages"])
