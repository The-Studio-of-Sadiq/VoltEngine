"""ANDES RMS transient stability (solvers/dynamics_andes.py): GENCLS + Fault/Toggle.

Empirical basis (ANDES 2.0.0, repo venv): a 0.1 s fault (z=0.05 pu) on
``bus-gen1`` of the 3-bus grid below gives max rotor-angle separation
~14.6 deg (stable); a 1.5 s fault at the same bus drives the separation
to ~454 deg. ANDES does not error on the unstable case when its own
stability criteria are disabled (config.criteria=0): TDS completes to
``tf`` and the separation is reported numerically, so the unstable test
asserts ``stable is False`` and ``max_angle_separation_deg > 180`` with
``converged is True``.
"""

from __future__ import annotations

import cmath
import math
import sys

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.dynamics_andes import run_andes


def _grid_dict() -> dict:
    return {
        "id": "andes-3bus",
        "frequency_hz": 50,
        "buses": [
            {"id": "bus-grid", "vn_kv": 11.0},
            {"id": "bus-gen1", "vn_kv": 11.0},
            {"id": "bus-gen2", "vn_kv": 11.0},
        ],
        "external_grids": [
            {"id": "grid", "bus": "bus-grid", "vm_pu": 1.0, "va_degree": 0.0}
        ],
        "lines": [
            {
                "id": "line-1",
                "from_bus": "bus-gen1",
                "to_bus": "bus-grid",
                "length_km": 5.0,
                "r_ohm_per_km": 0.03,
                "x_ohm_per_km": 0.15,
                "c_nf_per_km": 10.0,
                "max_i_ka": 2.0,
            },
            {
                "id": "line-2",
                "from_bus": "bus-gen2",
                "to_bus": "bus-grid",
                "length_km": 5.0,
                "r_ohm_per_km": 0.03,
                "x_ohm_per_km": 0.15,
                "c_nf_per_km": 10.0,
                "max_i_ka": 2.0,
            },
            {
                "id": "line-3",
                "from_bus": "bus-gen1",
                "to_bus": "bus-gen2",
                "length_km": 5.0,
                "r_ohm_per_km": 0.04,
                "x_ohm_per_km": 0.18,
                "c_nf_per_km": 10.0,
                "max_i_ka": 2.0,
            },
        ],
        "loads": [
            {"id": "load-1", "bus": "bus-gen2", "p_mw": 20.0, "q_mvar": 5.0},
            {"id": "load-2", "bus": "bus-grid", "p_mw": 10.0, "q_mvar": 2.0},
        ],
        "generators": [
            {"id": "gen-1", "bus": "bus-gen1", "p_mw": 40.0, "sn_mva": 100.0, "vm_pu": 1.05},
            {"id": "gen-2", "bus": "bus-gen2", "p_mw": 30.0, "sn_mva": 100.0, "vm_pu": 1.05},
        ],
    }


def _grid() -> VoltGrid:
    return VoltGrid.model_validate(_grid_dict())


def _assert_series_consistent(res: dict) -> None:
    n = len(res["t"])
    assert n > 10
    for series in (
        list(res["gen_angle_deg"].values())
        + list(res["gen_speed_pu"].values())
        + list(res["bus_vm_pu"].values())
    ):
        assert len(series) == n


def test_brief_fault_is_stable():
    pytest.importorskip("andes")
    res = run_andes(
        _grid(),
        [{"type": "fault", "bus": "bus-gen1", "t_on": 0.5, "t_off": 0.6, "z": 0.05}],
        tf=3.0,
        dt=0.01,
    )
    assert res["converged"] and res["pflow_converged"] and res["tds_converged"]
    assert res["stable"] is True
    assert res["max_angle_separation_deg"] < 180.0
    assert set(res["gen_angle_deg"]) == {"gen-1", "gen-2"}
    assert set(res["gen_speed_pu"]) == {"gen-1", "gen-2"}
    assert set(res["bus_vm_pu"]) == {"bus-grid", "bus-gen1", "bus-gen2"}
    _assert_series_consistent(res)
    angle1 = res["gen_angle_deg"]["gen-1"]
    assert max(angle1) - min(angle1) > 5.0
    assert min(res["bus_vm_pu"]["bus-gen1"]) < 0.8


def test_long_fault_is_unstable():
    pytest.importorskip("andes")
    res = run_andes(
        _grid(),
        [{"type": "fault", "bus": "bus-gen1", "t_on": 0.5, "t_off": 2.0, "z": 0.05}],
        tf=4.0,
        dt=0.01,
    )
    assert res["converged"] is True
    assert res["stable"] is False
    assert res["max_angle_separation_deg"] > 180.0
    _assert_series_consistent(res)


def test_transformer_branch_fault_is_stable():
    pytest.importorskip("andes")
    grid = VoltGrid.model_validate(
        {
            "id": "andes-transformer",
            "frequency_hz": 50,
            "buses": [
                {"id": "bus-hv", "vn_kv": 132.0},
                {"id": "bus-gen1", "vn_kv": 11.0},
                {"id": "bus-gen2", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-hv", "vm_pu": 1.0, "va_degree": 0.0}
            ],
            "transformers": [
                {
                    "id": "tr-1",
                    "hv_bus": "bus-hv",
                    "lv_bus": "bus-gen1",
                    "sn_mva": 100.0,
                    "vn_hv_kv": 132.0,
                    "vn_lv_kv": 11.0,
                    "vk_percent": 10.0,
                    "vkr_percent": 0.5,
                }
            ],
            "lines": [
                {
                    "id": "line-1",
                    "from_bus": "bus-gen1",
                    "to_bus": "bus-gen2",
                    "length_km": 5.0,
                    "r_ohm_per_km": 0.03,
                    "x_ohm_per_km": 0.15,
                    "max_i_ka": 2.0,
                },
                {
                    "id": "line-2",
                    "from_bus": "bus-gen2",
                    "to_bus": "bus-hv",
                    "length_km": 30.0,
                    "r_ohm_per_km": 0.1,
                    "x_ohm_per_km": 0.35,
                    "max_i_ka": 2.0,
                },
            ],
            "loads": [{"id": "load-1", "bus": "bus-gen2", "p_mw": 20.0, "q_mvar": 5.0}],
            "generators": [
                {"id": "gen-1", "bus": "bus-gen1", "p_mw": 40.0, "sn_mva": 100.0, "vm_pu": 1.05},
                {"id": "gen-2", "bus": "bus-gen2", "p_mw": 30.0, "sn_mva": 100.0, "vm_pu": 1.05},
            ],
        }
    )
    res = run_andes(
        grid,
        [{"type": "fault", "bus": "bus-gen1", "t_on": 0.5, "t_off": 0.6, "z": 0.05}],
        tf=2.0,
        dt=0.01,
    )
    assert res["converged"] and res["stable"]
    assert res["max_angle_separation_deg"] < 180.0
    _assert_series_consistent(res)


def test_endpoint_line_trip():
    pytest.importorskip("andes")
    from fastapi.testclient import TestClient

    from voltengine.api.app import app

    client = TestClient(app)
    resp = client.post(
        "/studies/dynamics-andes",
        json={
            "grid": _grid_dict(),
            "events": [{"type": "trip", "element": "line", "id": "line-3", "t": 1.0}],
            "tf": 2.0,
            "dt": 0.01,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["converged"] and body["stable"]
    assert set(body["gen_angle_deg"]) == {"gen-1", "gen-2"}
    assert len(body["gen_angle_deg"]["gen-1"]) == len(body["t"])


def _one_machine(**machine) -> VoltGrid:
    d = _grid_dict()
    d["buses"], d["lines"] = d["buses"][:2], d["lines"][:1]
    d["lines"][0].update(r_ohm_per_km=0.0, c_nf_per_km=0.0)
    d["loads"] = []
    d["generators"] = [{**d["generators"][0], "name": "Unit A", **machine}]
    return VoltGrid.model_validate(d)


def test_classical_machine_uses_the_entered_transient_reactance():
    """Rotor angle at rest by hand: E = V + j x'd I, with x'd = 0.4 and not the subtransient 0.15."""
    pytest.importorskip("andes")
    x_line, p = 5.0 * 0.15 * 100.0 / 11.0**2, 0.4
    v = 1.05 * cmath.exp(1j * math.asin(p * x_line / 1.05))
    current = (v - 1.0) / (1j * x_line)
    data = {"h_s": 4.0, "d_pu": 2.0, "xdss_pu": 0.15}
    for grid, params, x in (
        (_one_machine(**data, xdp_pu=0.4), None, 0.4),
        (_one_machine(**data, xdp_pu=0.4), {"gen-1": {"H": None, "D": None, "xd1": None, "xd_pu": None}}, 0.4),
        (_one_machine(**data, xdp_pu=0.4), {"gen-1": {"xd_pu": 0.3}}, 0.3),
        (_one_machine(**data), None, 0.15),
    ):
        res = run_andes(grid, tf=0.1, machine_params=params)
        want = math.degrees(cmath.phase(v + 1j * x * current))
        assert res["gen_angle_deg"]["gen-1"][0] == pytest.approx(want, abs=1e-3)
        named = [m for m in res["messages"] if "subtransient" in m]
        assert named == res["messages"] and len(named) == (1 if x == 0.15 else 0)


def test_default_machine_data_is_named():
    pytest.importorskip("andes")
    messages = run_andes(_one_machine(), tf=0.1)["messages"]
    assert len(messages) == 3 and all(m.endswith(": Unit A.") for m in messages)
    assert "inertia" in messages[0] and "5 s" in messages[0]
    assert "damping" in messages[1] and "1 per unit" in messages[1]
    assert "transient reactance" in messages[2] and "0.25 per unit" in messages[2]


def test_no_verdict_for_a_machine_behind_a_three_winding_transformer():
    pytest.importorskip("andes")
    d = _grid_dict()
    d["lines"] = [d["lines"][1]]
    d["loads"] = []
    d["generators"][0]["name"] = "Unit A"
    d["buses"].append({"id": "tertiary", "vn_kv": 20.0})
    d["transformers3w"] = [
        {
            "id": "t3", "hv_bus": "bus-grid", "mv_bus": "tertiary", "lv_bus": "bus-gen1",
            "sn_hv_mva": 100.0, "sn_mv_mva": 100.0, "sn_lv_mva": 100.0,
            "vn_hv_kv": 11.0, "vn_mv_kv": 20.0, "vn_lv_kv": 11.0,
            "vk_hv_percent": 10.0, "vk_mv_percent": 10.0, "vk_lv_percent": 10.0,
            "vkr_hv_percent": 0.5, "vkr_mv_percent": 0.5, "vkr_lv_percent": 0.5,
        }
    ]
    res = run_andes(VoltGrid.model_validate(d), tf=0.5)
    assert res["stable"] is False and res["converged"] is False and res["t"] == []
    assert "cannot be judged" in res["messages"][-1] and res["messages"][-1].endswith(": Unit A.")


def test_missing_andes_raises_runtime_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "andes", None)
    with pytest.raises(RuntimeError, match="pip install"):
        run_andes(_grid(), [], tf=0.1)


def _two_equal_units(**change) -> VoltGrid:
    """Two equal 50 MVA units behind their own transformers, a 110 kV bus and a line to the grid."""
    unit = {"p_mw": 40.0, "sn_mva": 50.0, "h_s": 4.0, "xdp_pu": 0.3, "d_pu": 1.0}
    return VoltGrid.model_validate(
        {
            "id": "pair",
            "sn_mva": 100.0,
            "buses": [{"id": "g", "vn_kv": 110.0}, {"id": "b", "vn_kv": 110.0},
                      {"id": "t1", "vn_kv": 11.0}, {"id": "t2", "vn_kv": 11.0}],
            "external_grids": [{"id": "eg", "bus": "g"}],
            "lines": [{"id": "l", "from_bus": "g", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.0,
                       "x_ohm_per_km": 12.1, "c_nf_per_km": 0.0, "max_i_ka": 1.0}],
            "transformers": [
                {"id": f"tr{n}", "hv_bus": "b", "lv_bus": f"t{n}", "sn_mva": 50.0, "vn_hv_kv": 110.0,
                 "vn_lv_kv": 11.0, "vk_percent": 12.0, "vkr_percent": 0.0}
                for n in (1, 2)
            ],
            "generators": [{"id": f"g{n}", "bus": f"t{n}", **unit} for n in (1, 2)],
        }
        | change
    )


@pytest.mark.parametrize(("cleared", "stable"), [(0.1, True), (1.0, False)])
def test_units_that_slip_together_against_the_grid_are_unstable(cleared, stable):
    fault = {"type": "fault", "bus": "b", "t_on": 0.1, "t_off": 0.1 + cleared, "z": 1e-3}
    res = run_andes(_two_equal_units(), [fault], tf=3.0)
    assert res["tds_converged"]
    assert res["stable"] is stable
    assert res["loss_of_synchronism"] == ([] if stable else ["g1", "g2"])
    assert res["max_angle_separation_deg"] > 20.0


def test_machine_on_the_grid_bus_does_not_replace_the_grid():
    from voltengine.solvers.dynamics import simulate_transient_stability

    d = _two_equal_units().model_dump(mode="json")
    d["generators"].append(
        {"id": "g3", "bus": "g", "p_mw": 10.0, "sn_mva": 20.0, "h_s": 3.0, "xdp_pu": 0.25, "d_pu": 1.0}
    )
    grid = VoltGrid.model_validate(d)
    fault = {"type": "fault", "bus": "b", "t_on": 0.1, "t_off": 0.2, "z": 1e-3}
    res = run_andes(grid, [fault], tf=2.0)
    alone = run_andes(_two_equal_units(), [fault], tf=2.0)
    assert res["stable"] is True and res["loss_of_synchronism"] == []
    assert res["gen_angle_deg"]["g1"][-1] == pytest.approx(alone["gen_angle_deg"]["g1"][-1], abs=0.05)
    # The grid holds the voltage of its bus, so g3 stays at the angle of the classical study.
    classical = simulate_transient_stability(grid, events=[], t_end_s=0.1)
    start = classical["machines"]["g3"]["delta_deg"][0]
    assert res["gen_angle_deg"]["g3"][0] == pytest.approx(start, abs=0.05)
    assert max(res["gen_angle_deg"]["g3"]) - min(res["gen_angle_deg"]["g3"]) < 0.5
    assert set(res["bus_vm_pu"]) == {"g", "b", "t1", "t2"}


def test_very_small_fault_impedance_is_raised_and_said():
    fault = {"type": "fault", "bus": "b", "t_on": 0.1, "t_off": 0.2, "z": 1e-4}
    res = run_andes(_two_equal_units(), [fault], tf=1.0)
    assert res["stable"] is True
    assert any("fault impedance was raised to 0.001" in m for m in res["messages"])


def test_detailed_machine_with_a_small_subtransient_reactance_only():
    d = _two_equal_units().model_dump(mode="json")
    for g in d["generators"]:
        g.update(xd_pu=1.8, xdss_pu=0.15, xdp_pu=None)
    fault = {"type": "fault", "bus": "b", "t_on": 0.1, "t_off": 0.2, "z": 0.05}
    res = run_andes(VoltGrid.model_validate(d), [fault], tf=1.0)
    assert res["tds_converged"], res["messages"]


@pytest.mark.parametrize(("bus", "named"), [("g", True), ("b", False)])
def test_fault_on_the_grid_busbar_is_named_as_too_favourable(bus, named):
    from voltengine.solvers.dynamics import FAULT_AT_GRID, simulate_transient_stability

    res = run_andes(_two_equal_units(), [{"type": "fault", "bus": bus, "t_on": 0.1, "t_off": 0.2}], tf=0.3)
    assert (FAULT_AT_GRID in res["messages"]) is named
    event = {"type": "fault", "bus": bus, "time_s": 0.1, "clear_time_s": 0.2, "impedance_pu": 0.05}
    res = simulate_transient_stability(_two_equal_units(), events=[event], t_end_s=0.3)
    assert (FAULT_AT_GRID in res["messages"]) is named


@pytest.mark.parametrize("rating", [50.0, 1.0])
def test_generators_above_their_rating_are_named(rating):
    from voltengine.solvers.dynamics import simulate_transient_stability

    d = _two_equal_units().model_dump(mode="json")
    for g in d["generators"]:
        g["sn_mva"] = rating
    grid = VoltGrid.model_validate(d)
    for res in (run_andes(grid, tf=0.1), simulate_transient_stability(grid, events=[], t_end_s=0.1)):
        assert any("more power than their rating: g1, g2" in m for m in res["messages"]) is (rating == 1.0)


@pytest.mark.parametrize(("duration", "stable"), [(0.15, True), (0.5, False)])
def test_two_equal_machines_without_grid_stable_and_unstable(duration, stable):
    pytest.importorskip("andes")
    grid = VoltGrid.model_validate(
        {
            "id": "andes-two-island",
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
                    "h_s": 4.0, "xdp_pu": 0.25, "d_pu": 0.0,
                },
                {
                    "id": "G1", "bus": "b", "p_mw": 0.0, "sn_mva": 100.0, "vm_pu": 1.0,
                    "h_s": 4.0, "xdp_pu": 0.25, "d_pu": 0.0, "slack": True,
                },
            ],
        }
    )
    res = run_andes(
        grid,
        [{"type": "fault", "bus": "mid", "t_on": 0.1, "t_off": 0.1 + duration, "z": 0.01}],
        tf=2.0,
        dt=0.005,
    )
    assert res["tds_converged"] is True
    assert res["stable"] is stable
    assert res["loss_of_synchronism"] == ([] if stable else ["G0", "G1"])


def test_single_island_machine_is_stable_with_message():
    pytest.importorskip("andes")
    grid = VoltGrid.model_validate(
        {
            "id": "andes-single-island",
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
    res = run_andes(
        grid,
        [{"type": "fault", "bus": "b", "t_on": 0.1, "t_off": 0.3, "z": 0.05}],
        tf=2.0,
        dt=0.01,
    )
    assert res["tds_converged"] is True
    assert res["stable"] is True
    assert res["loss_of_synchronism"] == []
    assert res["max_angle_separation_deg"] > 180.0
    assert any("Nothing else is in the network of Island set" in m for m in res["messages"])
    assert not any("Two machines were more than 180 degrees apart" in m for m in res["messages"])
    assert any("estimate, not a published value: Island set" in m for m in res["messages"])


def _two_machines_behind_a_transformer():
    machine = {"sn_mva": 100.0, "vm_pu": 1.0, "h_s": 4.0, "xdp_pu": 0.25, "d_pu": 0.0}
    line = {"length_km": 1.0, "r_ohm_per_km": 0.0, "max_i_ka": 10.0}
    return VoltGrid.model_validate(
        {
            "id": "false-zero",
            "buses": [{"id": "a", "vn_kv": 11.0}, *({"id": b, "vn_kv": 110.0} for b in ("h", "mid", "b"))],
            "lines": [
                {"id": "l1", "from_bus": "h", "to_bus": "mid", "x_ohm_per_km": 6.05, **line},
                {"id": "l2", "from_bus": "mid", "to_bus": "b", "x_ohm_per_km": 12.1, **line},
            ],
            "transformers": [
                {"id": "t", "hv_bus": "h", "lv_bus": "a", "sn_mva": 100.0, "vn_hv_kv": 110.0,
                 "vn_lv_kv": 11.0, "vk_percent": 5.0, "vkr_percent": 0.0, "vector_group": "Yy0"}
            ],
            "generators": [
                {"id": "G0", "bus": "a", "p_mw": 60.0, **machine},
                {"id": "G1", "bus": "b", "p_mw": 0.0, "slack": True, **machine},
            ],
        }
    )


@pytest.mark.parametrize(("impedance", "helped"), [(0.001, True), (0.05, True), (0.001, False)])
def test_a_voltage_that_andes_does_not_find_again_is_reported(monkeypatch, impedance, helped):
    # Cleared below 0.9 of the critical time, so stable. With its own first guess ANDES keeps 0 V at the
    # bus after a bolted fault. With the solved network voltages it finds the right ones.
    pytest.importorskip("andes")
    if not helped:
        monkeypatch.setattr("voltengine.solvers.dynamics_andes._solve_voltages_at_faults", lambda ss: None)
    grid, warned = _two_machines_behind_a_transformer(), not helped
    fault = {"type": "fault", "bus": "mid", "t_on": 0.1, "t_off": 0.29, "z": impedance}
    res = run_andes(grid, [fault], tf=2.0, dt=0.005)
    assert any("mid stayed at zero" in m for m in res["messages"]) is warned
    assert res["stable"] is not warned


@pytest.mark.parametrize(("tf", "stable"), [(2.0, False), (4.0, True)])
def test_a_run_that_ends_in_a_wide_swing_says_so(tf, stable):
    # Two machines swing to more than 180 degrees apart on either side of the grid and come back.
    from voltengine.benchmarks import load_benchmark
    from voltengine.solvers.dynamics import simulate_transient_stability

    grid = load_benchmark("ieee14")
    fault = {"bus": "bus-1", "time_s": 0.1, "clear_time_s": 0.7, "impedance_pu": 0.001}
    res = simulate_transient_stability(grid, events=[fault], t_end_s=tf)
    assert res["stable"] is stable
    assert res["max_delta_separation_deg"] > 180.0
    assert any("The run ended while" in m for m in res["messages"]) is not stable
    assert any("came back together" in m for m in res["messages"]) is stable


def test_andes_says_when_the_run_ends_with_machines_apart():
    # The fault is never cleared and the run stops below a full turn, so a verdict is not final.
    pytest.importorskip("andes")
    res = run_andes(_two_machines_behind_a_transformer(), [{"type": "fault", "bus": "mid", "t_on": 0.1, "z": 0.01}],
                    tf=0.55, dt=0.005)
    assert 180.0 < res["max_angle_separation_deg"] < 360.0
    assert res["stable"] is False and res["loss_of_synchronism"] == ["G0", "G1"]
    assert any("The run ended while" in m for m in res["messages"])


def test_a_bus_other_than_the_faulted_one_that_stays_at_zero_is_found():
    from voltengine.solvers.dynamics_andes import _not_recovered

    t = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    volts = {"faulted": [1.0, 0.0, 0.6, 0.6, 0.6, 0.6], "other": [1.0, 0.1, 0.0, 0.0, 0.0, 0.0]}
    assert _not_recovered(t, volts, [0.15]) == ["other"]
    assert _not_recovered(t, volts, [None]) == []
