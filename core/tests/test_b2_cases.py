"""B2: ready-made study cases for the industrial-plant example.

The example project (``examples/industrial_plant.volt``) ships six study cases:
normal operation, one transformer out, coupler closed, largest motor starting,
maximum fault and minimum fault. Each references a scenario and carries the
study options; the load-flow, short-circuit, and motor-starting cases must
actually run and satisfy engineering invariants.
"""

import math
from pathlib import Path

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.checks.motor_start import motor_starting_at_bus
from voltengine.project.project import list_cases, load_case, load_scenario, project_summary
from voltengine.solvers.studies import run_load_flow, run_short_circuit

REPO = Path(__file__).resolve().parents[2]
PROJECT = REPO / "examples" / "industrial_plant.volt"

# case id -> (expected name, scenario it references, study type)
B2_CASES = {
    "normal-operation": ("Normal operation", "normal", "load_flow"),
    "one-transformer-out": ("One transformer out", "one-transformer-out", "load_flow"),
    "coupler-closed": ("Coupler closed", "coupler-closed", "load_flow"),
    "largest-motor-starting": ("Largest motor starting", "normal", "motor_starting"),
    "maximum-fault": ("Maximum fault", "normal", "short_circuit"),
    "minimum-fault": ("Minimum fault", "normal", "short_circuit"),
}


def test_b2_project_has_all_six_cases_with_scenarios():
    summary = project_summary(PROJECT)
    assert summary["is_project"]
    assert summary["active_scenario"] == "normal"
    scenario_ids = {s["id"] for s in summary["scenarios"]}
    assert scenario_ids == {"normal", "one-transformer-out", "coupler-closed"}
    assert "main" not in scenario_ids

    cases = {c["id"]: c for c in list_cases(PROJECT)}
    assert set(cases) == set(B2_CASES)
    for cid, (expected_name, sid, study) in B2_CASES.items():
        entry = cases[cid]
        assert entry["name"] == expected_name
        assert entry["scenario_id"] == sid
        assert entry["study_type"] == study
        assert entry["scenario_missing"] is False
        assert sid in scenario_ids
        case = load_case(PROJECT, cid)
        assert case["options"], f"{cid} should carry study options"
        grid = load_scenario(PROJECT, sid)
        assert VoltGrid.model_validate(grid).id


@pytest.mark.parametrize(
    "cid",
    ["normal-operation", "one-transformer-out", "coupler-closed"],
)
def test_b2_load_flow_cases_converge(cid):
    case = load_case(PROJECT, cid)
    grid = VoltGrid.model_validate(load_scenario(PROJECT, case["scenario_id"]))
    opts = case["options"]
    result = run_load_flow(
        grid,
        algorithm=opts.get("algorithm", "nr"),
        enforce_q_lims=bool(opts.get("enforceQlims")),
    )
    assert result.converged, result.messages
    in_service_buses = [b for b in grid.buses if b.in_service]
    assert set(result.buses) >= {b.id for b in in_service_buses}
    for b in in_service_buses:
        vm = result.buses[b.id].vm_pu
        assert math.isfinite(vm)
        if cid in ("normal-operation", "coupler-closed"):
            assert 0.95 <= vm <= 1.05, f"{cid}: {b.id} vm_pu={vm}"
        else:
            assert 0.90 <= vm <= 1.10, f"{cid}: {b.id} vm_pu={vm}"
    for line in grid.lines:
        if line.in_service:
            loading = result.lines[line.id].loading_percent
            assert math.isfinite(loading) and loading < 100.0
    for trafo in grid.transformers:
        if trafo.in_service:
            loading = result.transformers[trafo.id].loading_percent
            assert math.isfinite(loading) and loading < 100.0


def test_b2_one_transformer_out_supplies_all_buses_and_increases_t2_loading():
    normal_grid = VoltGrid.model_validate(load_scenario(PROJECT, "normal"))
    out_grid = VoltGrid.model_validate(load_scenario(PROJECT, "one-transformer-out"))

    t1 = next(t for t in out_grid.transformers if t.id == "T1")
    coup = next(s for s in out_grid.switches if s.id == "CB_COUP")
    assert t1.in_service is False
    assert coup.closed is True

    lf_normal = run_load_flow(normal_grid)
    lf_out = run_load_flow(out_grid)
    assert lf_normal.converged and lf_out.converged
    assert all(math.isfinite(lf_out.buses[b.id].vm_pu) for b in out_grid.buses if b.in_service)
    assert lf_out.transformers["T2"].loading_percent > lf_normal.transformers["T2"].loading_percent


@pytest.mark.parametrize("cid", ["maximum-fault", "minimum-fault"])
def test_b2_short_circuit_cases_run(cid):
    case = load_case(PROJECT, cid)
    grid = VoltGrid.model_validate(load_scenario(PROJECT, case["scenario_id"]))
    opts = case["options"]
    result = run_short_circuit(
        grid,
        fault=opts.get("fault", "3ph"),
        case=opts.get("faultCase", "max"),
        contact_parting_cycles=opts.get("contactPartingCycles", 3),
        thermal_time_s=opts.get("thermalTimeS", 1),
    )
    assert result.converged, result.messages
    assert set(result.short_circuit) == {b.id for b in grid.buses if b.in_service}
    for bid, duty in result.short_circuit.items():
        assert math.isfinite(duty.ikss_ka) and duty.ikss_ka > 0.0, f"{cid}: {bid} ikss={duty.ikss_ka}"


def test_b2_maximum_and_minimum_fault_differ():
    grid = VoltGrid.model_validate(load_scenario(PROJECT, "normal"))
    max_result = run_short_circuit(grid, fault="3ph", case="max")
    min_result = run_short_circuit(grid, fault="3ph", case="min")
    assert max_result.converged and min_result.converged
    max_ik = max(duty.ikss_ka for duty in max_result.short_circuit.values())
    min_ik = max(duty.ikss_ka for duty in min_result.short_circuit.values())
    assert max_ik > min_ik


def test_b2_motor_starting_case_is_well_formed():
    case = load_case(PROJECT, "largest-motor-starting")
    assert case["study_type"] == "motor_starting"
    assert case["scenario_id"] == "normal"
    opts = case["options"]
    assert opts["motorId"]
    assert opts["targetBusId"]
    assert opts["motorKva"] > 0

    grid = VoltGrid.model_validate(load_scenario(PROJECT, "normal"))
    motors_by_id = {m.id: m for m in grid.motors if m.in_service}
    assert opts["motorId"] in motors_by_id
    motor = motors_by_id[opts["motorId"]]
    assert motor.bus == opts["targetBusId"]

    def rated_kva(m) -> float:
        return m.pn_mech_mw * 1000.0 / (m.efficiency_percent / 100.0) / m.cos_phi

    largest = max(motors_by_id.values(), key=rated_kva)
    assert motor.id == largest.id
    assert opts["motorKva"] == pytest.approx(rated_kva(motor), abs=0.2)

    sc_max = run_short_circuit(grid, fault="3ph", case="max")
    assert sc_max.converged
    ms_res = motor_starting_at_bus(grid, sc_max, opts["targetBusId"], opts["motorKva"])
    assert 0.0 < ms_res["dip_percent"] < 50.0
    assert 0.5 < ms_res["voltage_during_start_pu"] < 1.0
