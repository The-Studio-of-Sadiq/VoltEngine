"""B2: ready-made study cases for the industrial-plant example.

The example project (``examples/industrial_plant.volt``) ships six study cases:
normal operation, one transformer out, coupler closed, largest motor starting,
maximum fault and minimum fault. Each references a scenario and carries the
study options; the load-flow and short-circuit cases must actually run.
"""

import pytest
from pathlib import Path

from voltengine.cgm.models import VoltGrid
from voltengine.project.project import list_cases, load_case, load_scenario, project_summary
from voltengine.solvers.studies import run_load_flow, run_short_circuit

REPO = Path(__file__).resolve().parents[2]
PROJECT = REPO / "examples" / "industrial_plant.volt"

# case id -> (scenario it references, study type)
B2_CASES = {
    "normal-operation": ("normal", "load_flow"),
    "one-transformer-out": ("one-transformer-out", "load_flow"),
    "coupler-closed": ("coupler-closed", "load_flow"),
    "largest-motor-starting": ("normal", "motor_starting"),
    "maximum-fault": ("normal", "short_circuit"),
    "minimum-fault": ("normal", "short_circuit"),
}


def test_b2_project_has_all_six_cases_with_scenarios():
    summary = project_summary(PROJECT)
    assert summary["is_project"]
    scenario_ids = {s["id"] for s in summary["scenarios"]}
    cases = {c["id"]: c for c in list_cases(PROJECT)}
    assert set(cases) == set(B2_CASES)
    for cid, (sid, study) in B2_CASES.items():
        entry = cases[cid]
        assert entry["scenario_id"] == sid
        assert entry["study_type"] == study
        assert entry["scenario_missing"] is False
        assert sid in scenario_ids
        case = load_case(PROJECT, cid)
        assert case["options"], f"{cid} should carry study options"
        # The referenced scenario loads and is a valid grid.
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
    assert result.buses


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
    assert any(duty.ikss_ka > 0 for duty in result.short_circuit.values())


def test_b2_maximum_and_minimum_fault_differ():
    grid = VoltGrid.model_validate(load_scenario(PROJECT, "normal"))
    max_result = run_short_circuit(grid, fault="3ph", case="max")
    min_result = run_short_circuit(grid, fault="3ph", case="min")
    assert max_result.converged and min_result.converged
    max_ik = max(duty.ikss_ka for duty in max_result.short_circuit.values())
    min_ik = max(duty.ikss_ka for duty in min_result.short_circuit.values())
    assert max_ik > min_ik


def test_b2_motor_starting_case_is_well_formed():
    # The motor-starting case needs a target bus/motor chosen in the app, so it
    # is validated structurally here: it references a real scenario and options.
    case = load_case(PROJECT, "largest-motor-starting")
    assert case["study_type"] == "motor_starting"
    assert case["scenario_id"] == "normal"
    assert case["options"]
    assert load_scenario(PROJECT, "normal")