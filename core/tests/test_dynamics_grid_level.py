"""External-grid fault-level impedance in classical and ANDES transient stability."""

from __future__ import annotations

import cmath
import math

import numpy as np
import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.dynamics import (
    FAULT_AT_GRID,
    grid_impedances,
    simulate_transient_stability,
)
from voltengine.solvers.dynamics_andes import run_andes


def _smib_grid(
    *,
    s_sc_min_mva: float | None = 500.0,
    s_sc_max_mva: float | None = None,
    rx_min: float | None = 0.0,
    rx_max: float | None = None,
    h_s: float = 4.0,
    xdp_pu: float = 0.3,
    d_pu: float = 0.0,
    shift_degree: float = 0.0,
) -> VoltGrid:
    """External grid - 60 km 110 kV line - 110/11 kV transformer - 90 MW generator."""
    return VoltGrid.model_validate(
        {
            "id": "grid-level-smib",
            "frequency_hz": 50,
            "sn_mva": 100.0,
            "buses": [
                {"id": "g", "vn_kv": 110.0},
                {"id": "hv", "vn_kv": 110.0},
                {"id": "mv", "vn_kv": 11.0},
            ],
            "external_grids": [
                {
                    "id": "eg",
                    "name": "Grid A",
                    "bus": "g",
                    "vm_pu": 1.0,
                    "va_degree": 0.0,
                    "s_sc_min_mva": s_sc_min_mva,
                    "s_sc_max_mva": s_sc_max_mva,
                    "rx_min": rx_min,
                    "rx_max": rx_max,
                }
            ],
            "lines": [
                {
                    "id": "l",
                    "from_bus": "g",
                    "to_bus": "hv",
                    "length_km": 60.0,
                    "r_ohm_per_km": 0.0,
                    "x_ohm_per_km": 0.4,
                    "max_i_ka": 1.0,
                }
            ],
            "transformers": [
                {
                    "id": "t",
                    "hv_bus": "hv",
                    "lv_bus": "mv",
                    "sn_mva": 120.0,
                    "vn_hv_kv": 110.0,
                    "vn_lv_kv": 11.0,
                    "vk_percent": 12.0,
                    "vkr_percent": 0.0,
                    "shift_degree": shift_degree,
                }
            ],
            "generators": [
                {
                    "id": "G0",
                    "bus": "mv",
                    "p_mw": 90.0,
                    "sn_mva": 100.0,
                    "vm_pu": 1.0,
                    "h_s": h_s,
                    "xdp_pu": xdp_pu,
                    "d_pu": d_pu,
                }
            ],
        }
    )


def test_flat_no_event_with_load_rx_shift_and_generator_on_grid_busbar():
    """a) Both studies stay flat (<0.01 deg) with load, R/X 0.1, shift 330, and gen on grid bus."""
    pytest.importorskip("andes")
    raw = _smib_grid(
        s_sc_min_mva=500.0, rx_min=0.1, d_pu=1.0, shift_degree=330.0
    ).model_dump(mode="json")
    raw["lines"][0].update(r_ohm_per_km=0.05, c_nf_per_km=10.0)
    raw["transformers"][0]["vkr_percent"] = 0.4
    raw["loads"] = [
        {"id": "ld-g", "bus": "g", "p_mw": 10.0, "q_mvar": 3.0},
        {"id": "ld-hv", "bus": "hv", "p_mw": 20.0, "q_mvar": 5.0},
    ]
    raw["generators"].append(
        {
            "id": "G_grid",
            "bus": "g",
            "p_mw": 15.0,
            "sn_mva": 50.0,
            "vm_pu": 1.0,
            "cos_phi": 0.9,
            "h_s": 4.0,
            "xdp_pu": 0.25,
            "d_pu": 1.0,
        }
    )
    grid = VoltGrid.model_validate(raw)

    cl = simulate_transient_stability(grid, events=[], t_end_s=1.5, dt_s=0.005)
    assert cl["stable"], cl["messages"]
    for gid in ("G0", "G_grid"):
        delta = np.asarray(cl["machines"][gid]["delta_deg"])
        assert float(np.max(np.abs(delta - delta[0]))) < 0.01

    an = run_andes(grid, events=[], tf=1.5, dt=0.01)
    assert an["converged"] and an["stable"], an["messages"]
    assert set(an["gen_angle_deg"]) == {"G0", "G_grid"}
    assert set(an["gen_speed_pu"]) == {"G0", "G_grid"}
    assert set(an["machine_models"]) == {"G0", "G_grid"}
    assert an["detailed_machines"] == []
    for gid in ("G0", "G_grid"):
        delta = np.asarray(an["gen_angle_deg"][gid])
        assert float(np.max(np.abs(delta - delta[0]))) < 0.01

    # Unmodelled element (static generator) on the grid busbar still starts in balance in dynamics.py.
    raw_sgen = dict(raw)
    raw_sgen["static_generators"] = [{"id": "sg-g", "bus": "g", "p_mw": 12.0, "q_mvar": 4.0}]
    cl_sgen = simulate_transient_stability(VoltGrid.model_validate(raw_sgen), events=[], t_end_s=1.0, dt_s=0.005)
    assert cl_sgen["stable"], cl_sgen["messages"]
    for gid in ("G0", "G_grid"):
        delta = np.asarray(cl_sgen["machines"][gid]["delta_deg"])
        assert float(np.max(np.abs(delta - delta[0]))) < 0.01


def test_equal_area_hand_case_fault_on_grid_busbar():
    """b) Equal-area hand calculation for a bolted fault on the grid busbar."""
    pytest.importorskip("andes")
    h_s, xdp, pm = 4.0, 0.3, 0.9
    x_grid = 100.0 / 500.0
    x_line = 0.4 * 60.0 * 100.0 / 110.0**2
    x_tr = 0.12 * 100.0 / 120.0
    x_net = x_line + x_tr
    x_total = x_grid + x_net + xdp

    v_mv = cmath.exp(1j * math.asin(pm * x_net))
    i_m = (v_mv - 1.0) / (1j * x_net)
    e_machine = v_mv + 1j * xdp * i_m
    e_grid = 1.0 - 1j * x_grid * i_m

    d0 = cmath.phase(e_machine) - cmath.phase(e_grid)
    p_max = abs(e_machine) * abs(e_grid) / x_total
    d_max = math.pi - d0
    d_clear = math.acos((pm / p_max) * (d_max - d0) + math.cos(d_max))
    tc = math.sqrt(4.0 * h_s * (d_clear - d0) / (2.0 * math.pi * 50.0 * pm))

    grid = _smib_grid(s_sc_min_mva=500.0, rx_min=0.0, h_s=h_s, xdp_pu=xdp, d_pu=0.0)

    held_cl = simulate_transient_stability(
        grid,
        events=[{"bus": "g", "time_s": 0.0, "clear_time_s": 0.98 * tc, "impedance_pu": 0.0}],
        t_end_s=2.0,
        dt_s=0.002,
    )
    lost_cl = simulate_transient_stability(
        grid,
        events=[{"bus": "g", "time_s": 0.0, "clear_time_s": 1.02 * tc, "impedance_pu": 0.0}],
        t_end_s=2.0,
        dt_s=0.002,
    )
    assert held_cl["stable"] is True
    assert held_cl["machines"]["G0"]["delta_deg"][0] == pytest.approx(
        math.degrees(cmath.phase(e_machine)), abs=1e-3
    )
    assert held_cl["max_delta_separation_deg"] == pytest.approx(
        max(abs(d - math.degrees(cmath.phase(e_grid))) for d in held_cl["machines"]["G0"]["delta_deg"]),
        abs=1e-6,
    )
    assert lost_cl["stable"] is False
    assert lost_cl["loss_of_synchronism"] == ["G0"]
    assert FAULT_AT_GRID not in held_cl["messages"]
    assert any("minimum fault level: Grid A (500 MVA)" in m for m in held_cl["messages"])

    held_an = run_andes(
        grid,
        events=[{"type": "fault", "bus": "g", "t_on": 0.1, "t_off": 0.1 + 0.95 * tc, "z": 1e-3}],
        tf=1.5,
        dt=0.002,
    )
    lost_an = run_andes(
        grid,
        events=[{"type": "fault", "bus": "g", "t_on": 0.1, "t_off": 0.1 + 1.05 * tc, "z": 1e-3}],
        tf=1.5,
        dt=0.002,
    )
    assert held_an["tds_converged"] and held_an["stable"] is True
    assert held_an["gen_angle_deg"]["G0"][0] == pytest.approx(
        math.degrees(cmath.phase(e_machine)), abs=1e-3
    )
    assert held_an["max_angle_separation_deg"] == pytest.approx(
        max(abs(d - math.degrees(cmath.phase(e_grid))) for d in held_an["gen_angle_deg"]["G0"]),
        abs=1e-3,
    )
    assert lost_an["tds_converged"] and lost_an["stable"] is False
    assert lost_an["loss_of_synchronism"] == ["G0"]
    assert FAULT_AT_GRID not in held_an["messages"]


def test_minimum_preferred_maximum_fallback_messages_and_rx_fallback():
    """c) Minimum preferred to maximum, maximum fallback, exact messages, and R/X fallback."""
    # Minimum preferred over maximum, using rx_min.
    g_both = _smib_grid(s_sc_min_mva=500.0, s_sc_max_mva=1000.0, rx_min=0.1, rx_max=0.3)
    z_both, msgs_both = grid_impedances(g_both)
    x_exp = (100.0 / 500.0) / math.sqrt(1.0 + 0.1**2)
    assert z_both["g"] == pytest.approx(complex(0.1 * x_exp, x_exp), rel=1e-12)
    assert msgs_both == [
        "The external grid is a constant voltage behind the impedance of its minimum fault level: Grid A (500 MVA)."
    ]

    # Maximum fallback when minimum is None, using rx_max.
    g_max = _smib_grid(s_sc_min_mva=None, s_sc_max_mva=1000.0, rx_min=0.1, rx_max=0.2)
    z_max, msgs_max = grid_impedances(g_max)
    x_max = (100.0 / 1000.0) / math.sqrt(1.0 + 0.2**2)
    assert z_max["g"] == pytest.approx(complex(0.2 * x_max, x_max), rel=1e-12)
    assert msgs_max == [
        "The external grid is a constant voltage behind the impedance of its maximum fault level, "
        "because no minimum is entered: Grid A (1000 MVA). A weaker grid would give a less favourable result."
    ]

    # R/X fallbacks: missing matching R/X uses the other one; 0.0 is kept; both None gives 0.
    z_rx_fb_min, _ = grid_impedances(
        _smib_grid(s_sc_min_mva=500.0, s_sc_max_mva=1000.0, rx_min=None, rx_max=0.25)
    )
    x_fb_min = (100.0 / 500.0) / math.sqrt(1.0 + 0.25**2)
    assert z_rx_fb_min["g"] == pytest.approx(complex(0.25 * x_fb_min, x_fb_min), rel=1e-12)

    z_rx_fb_max, _ = grid_impedances(
        _smib_grid(s_sc_min_mva=None, s_sc_max_mva=1000.0, rx_min=0.15, rx_max=None)
    )
    x_fb_max = (100.0 / 1000.0) / math.sqrt(1.0 + 0.15**2)
    assert z_rx_fb_max["g"] == pytest.approx(complex(0.15 * x_fb_max, x_fb_max), rel=1e-12)

    z_rx_zero, _ = grid_impedances(
        _smib_grid(s_sc_min_mva=500.0, rx_min=0.0, rx_max=0.3)
    )
    assert z_rx_zero["g"] == pytest.approx(complex(0.0, 0.2), rel=1e-12)

    z_rx_none, _ = grid_impedances(
        _smib_grid(s_sc_min_mva=500.0, rx_min=None, rx_max=None)
    )
    assert z_rx_none["g"] == pytest.approx(complex(0.0, 0.2), rel=1e-12)

    # End-to-end: minimum level wins over maximum in simulation too.
    g_min_only = _smib_grid(s_sc_min_mva=500.0, s_sc_max_mva=None, rx_min=0.1)
    ev = [{"bus": "hv", "time_s": 0.1, "clear_time_s": 0.25, "impedance_pu": 0.05}]
    assert simulate_transient_stability(g_both, events=ev, t_end_s=1.0)["machines"]["G0"]["delta_deg"] == pytest.approx(
        simulate_transient_stability(g_min_only, events=ev, t_end_s=1.0)["machines"]["G0"]["delta_deg"],
        abs=1e-9,
    )


def test_parallel_grids_on_one_busbar_and_closed_switch_and_ideal_mix():
    """d) Two 250 MVA grids = one 500 MVA grid; one missing level = ideal source with FAULT_AT_GRID."""
    pytest.importorskip("andes")
    single_500 = _smib_grid(s_sc_min_mva=500.0, rx_min=0.1, d_pu=1.0)

    raw_two = _smib_grid(s_sc_min_mva=250.0, rx_min=0.1, d_pu=1.0).model_dump(mode="json")
    raw_two["external_grids"].append(
        {"id": "eg2", "name": "Grid B", "bus": "g", "vm_pu": 1.0, "va_degree": 0.0, "s_sc_min_mva": 250.0, "rx_min": 0.1}
    )
    two_250 = VoltGrid.model_validate(raw_two)

    raw_sw = _smib_grid(s_sc_min_mva=250.0, rx_min=0.1, d_pu=1.0).model_dump(mode="json")
    raw_sw["buses"].append({"id": "g2", "vn_kv": 110.0})
    raw_sw["external_grids"].append(
        {"id": "eg2", "name": "Grid B", "bus": "g2", "vm_pu": 1.0, "va_degree": 0.0, "s_sc_min_mva": 250.0, "rx_min": 0.1}
    )
    raw_sw["switches"] = [{"id": "sw-bus", "element_type": "bus", "element": "g2", "bus": "g", "closed": True}]
    two_switched = VoltGrid.model_validate(raw_sw)

    fault_cl = [{"bus": "g", "time_s": 0.1, "clear_time_s": 0.25, "impedance_pu": 0.05}]
    ref_cl = simulate_transient_stability(single_500, events=fault_cl, t_end_s=1.0, dt_s=0.005)
    for variant in (two_250, two_switched):
        got = simulate_transient_stability(variant, events=fault_cl, t_end_s=1.0, dt_s=0.005)
        assert got["machines"]["G0"]["delta_deg"] == pytest.approx(
            ref_cl["machines"]["G0"]["delta_deg"], abs=1e-6
        )

    fault_an = [{"type": "fault", "bus": "g", "t_on": 0.1, "t_off": 0.25, "z": 0.05}]
    ref_an = run_andes(single_500, events=fault_an, tf=1.0, dt=0.01)
    for variant in (two_250, two_switched):
        got = run_andes(variant, events=fault_an, tf=1.0, dt=0.01)
        assert got["tds_converged"]
        assert got["gen_angle_deg"]["G0"] == pytest.approx(ref_an["gen_angle_deg"]["G0"], abs=1e-4)

    # One of the two has no fault level -> busbar stays an ideal source and gets FAULT_AT_GRID.
    raw_mix = _smib_grid(s_sc_min_mva=250.0, rx_min=0.1, d_pu=1.0).model_dump(mode="json")
    raw_mix["external_grids"].append({"id": "eg2", "name": "Grid B", "bus": "g", "vm_pu": 1.0, "va_degree": 0.0})
    mixed = VoltGrid.model_validate(raw_mix)
    ideal = _smib_grid(s_sc_min_mva=None, s_sc_max_mva=None, rx_min=None, d_pu=1.0)

    mix_cl = simulate_transient_stability(mixed, events=fault_cl, t_end_s=1.0, dt_s=0.005)
    ideal_cl = simulate_transient_stability(ideal, events=fault_cl, t_end_s=1.0, dt_s=0.005)
    assert mix_cl["machines"]["G0"]["delta_deg"] == pytest.approx(
        ideal_cl["machines"]["G0"]["delta_deg"], abs=1e-6
    )
    assert FAULT_AT_GRID in mix_cl["messages"]
    assert not any("minimum fault level" in m for m in mix_cl["messages"])

    mix_an = run_andes(mixed, events=fault_an, tf=1.0, dt=0.01)
    ideal_an = run_andes(ideal, events=fault_an, tf=1.0, dt=0.01)
    assert mix_an["gen_angle_deg"]["G0"] == pytest.approx(ideal_an["gen_angle_deg"]["G0"], abs=1e-4)
    assert FAULT_AT_GRID in mix_an["messages"]
    assert not any("minimum fault level" in m for m in mix_an["messages"])


def test_both_studies_agree_on_angle_curve_for_fault_elsewhere():
    """e) Classical and ANDES agree within ~1 deg on the angle curve for a fault elsewhere."""
    pytest.importorskip("andes")
    grid = _smib_grid(s_sc_min_mva=500.0, rx_min=0.1, h_s=4.0, xdp_pu=0.3, d_pu=1.0)
    cl = simulate_transient_stability(
        grid,
        events=[{"bus": "hv", "time_s": 0.1, "clear_time_s": 0.25, "impedance_pu": 0.05}],
        t_end_s=1.5,
        dt_s=0.005,
    )
    an = run_andes(
        grid,
        events=[{"type": "fault", "bus": "hv", "t_on": 0.1, "t_off": 0.25, "z": 0.05}],
        tf=1.5,
        dt=0.005,
    )
    assert cl["stable"] and an["tds_converged"] and an["stable"]
    t_cl = np.asarray(cl["t"])
    d_cl = np.asarray(cl["machines"]["G0"]["delta_deg"])
    t_an = np.asarray(an["t"])
    d_an = np.asarray(an["gen_angle_deg"]["G0"])
    d_cl_at_an = np.interp(t_an, t_cl, d_cl)
    assert float(np.max(np.abs(d_an - d_cl_at_an))) < 1.0


def test_weaker_grid_gives_larger_swing_for_fault_elsewhere():
    """f) A weaker external grid produces a larger rotor swing for a fault elsewhere."""
    pytest.importorskip("andes")
    strong = _smib_grid(s_sc_min_mva=2000.0, rx_min=0.1, d_pu=1.0)
    weak = _smib_grid(s_sc_min_mva=250.0, rx_min=0.1, d_pu=1.0)

    ev_cl = [{"bus": "hv", "time_s": 0.1, "clear_time_s": 0.25, "impedance_pu": 0.05}]
    ex_strong_cl = np.ptp(simulate_transient_stability(strong, events=ev_cl, t_end_s=1.5)["machines"]["G0"]["delta_deg"])
    ex_weak_cl = np.ptp(simulate_transient_stability(weak, events=ev_cl, t_end_s=1.5)["machines"]["G0"]["delta_deg"])
    assert ex_weak_cl > ex_strong_cl + 2.0

    ev_an = [{"type": "fault", "bus": "hv", "t_on": 0.1, "t_off": 0.25, "z": 0.05}]
    ex_strong_an = np.ptp(run_andes(strong, events=ev_an, tf=1.5, dt=0.01)["gen_angle_deg"]["G0"])
    ex_weak_an = np.ptp(run_andes(weak, events=ev_an, tf=1.5, dt=0.01)["gen_angle_deg"]["G0"])
    assert ex_weak_an > ex_strong_an + 2.0


def test_additional_external_grid_and_voltage_mismatch_messages():
    """Additional grid on another busbar keeps p0=0 with message; different vm_pu on same bus warns."""
    pytest.importorskip("andes")
    raw = _smib_grid(s_sc_min_mva=500.0, rx_min=0.1, d_pu=1.0).model_dump(mode="json")
    raw["external_grids"].extend(
        [
            {"id": "eg-same", "name": "Grid Same", "bus": "g", "vm_pu": 1.02, "s_sc_min_mva": 500.0, "rx_min": 0.1},
            {"id": "eg-other", "name": "Grid Other", "bus": "hv", "vm_pu": 1.0, "s_sc_min_mva": None},
        ]
    )
    grid = VoltGrid.model_validate(raw)
    res_an = run_andes(
        grid,
        events=[{"type": "fault", "bus": "hv", "t_on": 0.1, "t_off": 0.2, "z": 0.05}],
        tf=0.5,
        dt=0.01,
    )
    assert res_an["tds_converged"]
    assert any("External grids on one busbar have different voltages; Grid Same follows the first one." in m for m in res_an["messages"])
    assert any("Only the first external grid balances the active power in this study: Grid Other gives none." in m for m in res_an["messages"])
    assert FAULT_AT_GRID in res_an["messages"]


@pytest.mark.parametrize("rx", [0.0, 0.1, 0.3])
@pytest.mark.parametrize("bus", ["g", "hv"])
def test_both_studies_agree_for_a_nearly_bolted_fault(bus, rx):
    """ANDES used to stop, or to settle on zero voltage at another bus, and call the machine unstable."""
    pytest.importorskip("andes")
    grid = _smib_grid(s_sc_min_mva=500.0, rx_min=rx)
    fault = {"type": "fault", "bus": bus, "t_on": 0.1, "t_off": 0.2, "z": 1e-3}
    an = run_andes(grid, [fault], tf=1.0)
    event = {"bus": bus, "time_s": 0.1, "clear_time_s": 0.2, "impedance_pu": 1e-3}
    cl = simulate_transient_stability(grid, events=[event], t_end_s=1.0)
    assert an["tds_converged"], an["messages"]
    assert an["stable"] and cl["stable"]
    assert an["max_angle_separation_deg"] == pytest.approx(cl["max_delta_separation_deg"], abs=0.3)


@pytest.mark.parametrize(
    ("fault_z", "rx", "t_on"),
    # The first one stopped with NaN and called the machine unstable, because the d and q axis values
    # did not fit the new bus voltages. The last one stopped because ANDES skips a part of an event at 0 s.
    [(0.05, 2.0, 0.1), (0.01, 2.0, 0.1), (0.001, 2.0, 0.1), (0.05, 0.1, 0.0)],
)
def test_both_studies_agree_for_a_resistive_grid_and_a_fault_at_the_start(fault_z, rx, t_on):
    pytest.importorskip("andes")
    raw = _smib_grid(s_sc_min_mva=500.0, rx_min=rx).model_dump(mode="json")
    raw["generators"][0]["p_mw"] = 60.0
    raw["loads"] = [{"id": "ld-hv", "bus": "hv", "p_mw": 50.0, "q_mvar": 12.5}]
    grid = VoltGrid.model_validate(raw)
    an = run_andes(grid, [{"type": "fault", "bus": "g", "t_on": t_on, "t_off": t_on + 0.08, "z": fault_z}], tf=1.0)
    event = {"bus": "g", "time_s": t_on, "clear_time_s": t_on + 0.08, "impedance_pu": fault_z}
    cl = simulate_transient_stability(grid, events=[event], t_end_s=1.0)
    assert an["tds_converged"], an["messages"]
    assert an["stable"] and cl["stable"]
    assert an["max_angle_separation_deg"] == pytest.approx(cl["max_delta_separation_deg"], abs=0.3)
