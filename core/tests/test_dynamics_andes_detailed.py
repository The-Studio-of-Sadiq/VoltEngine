"""Detailed RMS mode (GENROU + EXST1 + TGOV1) in the ANDES solver (task_now 5b)."""

import pytest

pytest.importorskip("andes")

from test_dynamics_andes import _grid_dict  # noqa: E402

from voltengine.cgm.models import VoltGrid  # noqa: E402
from voltengine.solvers.dynamics_andes import run_andes  # noqa: E402

FAULT = [{"type": "fault", "bus": "bus-gen1", "t_on": 0.5, "t_off": 0.6, "z": 0.05}]


def _detailed_grid(xd: bool = True) -> VoltGrid:
    d = _grid_dict()
    if xd:
        d["generators"][0].update(
            {
                "xd_pu": 1.8,
                "xdp_pu": 0.3,
                "xdss_pu": 0.25,
                "t_dp0_s": 8.0,
                "h_s": 5.0,
                "d_pu": 1.0,
            }
        )
    return VoltGrid.model_validate(d)


def test_xd_data_enables_genrou_for_that_machine_only():
    res = run_andes(_detailed_grid(), FAULT, tf=4.0, dt=0.01)
    assert res["converged"] and res["tds_converged"]
    assert res["machine_models"] == {"gen-1": "GENROU", "gen-2": "GENCLS"}
    assert res["detailed_machines"] == ["gen-1"]
    assert res["stable"] is True
    n = len(res["t"])
    assert n > 100
    assert len(res["gen_angle_deg"]["gen-1"]) == n
    assert len(res["gen_speed_pu"]["gen-1"]) == n


def test_detailed_mode_recovers_speed_and_voltage():
    res = run_andes(_detailed_grid(), FAULT, tf=6.0, dt=0.01)
    omega = res["gen_speed_pu"]["gen-1"]
    assert abs(omega[-1] - 1.0) < 0.002  # governor + synchronism settle at rated speed
    vm = res["bus_vm_pu"]["bus-gen1"]
    assert min(vm) < 0.6  # fault dip present
    assert abs(vm[-1] - 1.05) < 0.05  # EXST1 restores the PV voltage setpoint
    delta = res["gen_angle_deg"]["gen-1"]
    assert max(delta) - min(delta) < 120.0


def test_forced_detailed_and_classical_modes():
    res = run_andes(_detailed_grid(xd=False), FAULT, tf=3.0, dt=0.01, detailed=True)
    assert res["converged"]
    assert res["machine_models"] == {"gen-1": "GENROU", "gen-2": "GENROU"}
    assert res["detailed_machines"] == ["gen-1", "gen-2"]

    res = run_andes(_detailed_grid(), FAULT, tf=3.0, dt=0.01, detailed=False)
    assert res["converged"]
    assert res["machine_models"] == {"gen-1": "GENCLS", "gen-2": "GENCLS"}
    assert res["detailed_machines"] == []


def test_slack_linked_generator_can_be_detailed():
    d = _grid_dict()
    del d["external_grids"]
    d["generators"][0].update({"xd_pu": 1.8, "xdp_pu": 0.3, "xdss_pu": 0.25, "t_dp0_s": 8.0})
    res = run_andes(VoltGrid.model_validate(d), FAULT, tf=3.0, dt=0.01)
    assert res["converged"]
    assert res["machine_models"]["gen-1"] == "GENROU"


def test_detailed_mode_names_the_data_it_assumed():
    res = run_andes(_detailed_grid(xd=False), tf=0.1, detailed=True)
    text = "\n".join(m for m in res["messages"] if "gen-1" in m)
    for expected in ("synchronous reactance", "subtransient reactance", "8 s", "0.03 s", "quadrature axis"):
        assert expected in text
    entered = [m for m in run_andes(_detailed_grid(), tf=0.1)["messages"] if "gen-1" in m]
    assert len(entered) == 2 and "0.03 s" in entered[0] and "exciter, governor" in entered[1]


def test_machine_params_override_exciter_governor():
    res = run_andes(
        _detailed_grid(),
        FAULT,
        tf=3.0,
        dt=0.01,
        machine_params={
            "gen-1": {
                "H": 6.0,
                "D": 2.0,
                "exciter": {"KA": 100.0, "VRMAX": 10.0},
                "governor": {"R": 0.02},
            }
        },
    )
    assert res["converged"]
    assert res["machine_models"]["gen-1"] == "GENROU"


def test_detailed_via_api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from voltengine.api.app import app

    d = _grid_dict()
    d["generators"][0].update({"xd_pu": 1.8, "xdp_pu": 0.3, "xdss_pu": 0.25, "t_dp0_s": 8.0})
    body = TestClient(app).post(
        "/studies/dynamics-andes",
        json={"grid": d, "events": FAULT, "tf": 3.0, "dt": 0.01},
    ).json()
    assert body["converged"]
    assert body["machine_models"]["gen-1"] == "GENROU"
