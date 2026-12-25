"""Tests for E4 substations schema, validation, diff, search, MCP, solvers, and examples."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from voltengine.api.app import app
from voltengine.cgm.models import Substation, SubstationLayout, VoltGrid
from voltengine.mcp_server import handle_remove_element, handle_update_element
from voltengine.project.diff import diff_grids
from voltengine.project.project import init_project, load_scenario, save_scenario, search_project
from voltengine.reporting.compare import compare_grids
from voltengine.solvers.studies import run_load_flow

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"
SCHEMA_PATH = REPO_ROOT / "standards" / "schemas" / "voltgrid.v1.schema.json"


def _base_grid(**over) -> dict:
    data = {
        "schema_version": "1.2",
        "id": "g-substations",
        "name": "Substation grid",
        "buses": [
            {"id": "B1", "vn_kv": 11.0, "layout": {"x": 100.0, "y": 100.0, "width": 240.0}},
            {"id": "B2", "vn_kv": 0.4, "layout": {"x": 100.0, "y": 300.0, "width": 240.0}},
            {"id": "B3", "vn_kv": 0.4, "layout": {"x": 400.0, "y": 300.0, "width": 240.0}},
        ],
        "external_grids": [{"id": "EG1", "bus": "B1", "vm_pu": 1.0}],
        "transformers": [
            {
                "id": "TR1",
                "hv_bus": "B1",
                "lv_bus": "B2",
                "sn_mva": 1.0,
                "vn_hv_kv": 11.0,
                "vn_lv_kv": 0.4,
                "vk_percent": 5.0,
                "vkr_percent": 1.0,
            }
        ],
        "loads": [{"id": "L1", "bus": "B2", "p_mw": 0.2, "q_mvar": 0.05}],
        "diagrams": [{"id": "diag-1", "name": "Main Sub Detail", "items": []}],
    }
    data.update(over)
    return data


def test_substation_round_trip_and_schema():
    raw = _base_grid(
        substations=[
            {
                "id": "sub-1",
                "name": "North Intake",
                "buses": ["B1", "B2"],
                "diagram_id": "diag-1",
                "layout": {"x": 150.0, "y": 250.0},
            },
            {
                "id": "sub-2",
                "name": "Spare Bay",
            },
        ]
    )
    grid = VoltGrid.model_validate(raw)
    assert len(grid.substations) == 2
    assert isinstance(grid.substations[0], Substation)
    assert isinstance(grid.substations[0].layout, SubstationLayout)
    assert grid.substations[0].layout.x == 150.0
    assert grid.substations[0].layout.y == 250.0
    assert grid.substations[0].diagram_id == "diag-1"
    assert grid.substations[1].buses == []
    assert grid.substations[1].diagram_id is None
    assert grid.substations[1].layout is None

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(grid.model_dump(mode="json"))

    reloaded = VoltGrid.model_validate_json(grid.model_dump_json())
    assert reloaded == grid


def test_substation_unknown_bus_and_diagram_ids_accepted(tmp_path):
    raw = _base_grid(
        substations=[
            {
                "id": "sub-ghost",
                "name": "Ghost Refs",
                "buses": ["B1", "missing-bus-99"],
                "diagram_id": "missing-diagram-99",
            }
        ]
    )
    grid = VoltGrid.model_validate(raw)
    assert grid.substations[0].buses == ["B1", "missing-bus-99"]
    assert grid.substations[0].diagram_id == "missing-diagram-99"

    folder = tmp_path / "plant.volt"
    init_project(folder, name="Plant")
    save_scenario(folder, "main", raw, name="Main")
    loaded = VoltGrid.model_validate(load_scenario(folder, "main"))
    assert loaded.substations == grid.substations


@pytest.mark.parametrize(
    ("substations", "expected_fragments"),
    [
        (
            [
                {"id": "sub-dup", "name": "First"},
                {"id": "sub-dup", "name": "Second"},
            ],
            ["duplicate substation id", "sub-dup"],
        ),
        (
            [{"id": "sub-1", "name": "One", "buses": ["B1", "B1"]}],
            ["sub-1", "B1"],
        ),
        (
            [
                {"id": "sub-a", "name": "Alpha", "buses": ["B1"]},
                {"id": "sub-b", "name": "Beta", "buses": ["B1"]},
            ],
            ["B1", "sub-a", "sub-b"],
        ),
        (
            [{"id": "B1", "name": "Collides With Bus"}],
            ["B1", "element"],
        ),
        (
            [{"id": "L1", "name": "Collides With Load"}],
            ["L1", "element"],
        ),
        (
            [{"id": "diag-1", "name": "Collides With Diagram"}],
            ["diag-1", "diagram"],
        ),
    ],
)
def test_substation_validation_errors_and_api_400(substations, expected_fragments):
    bad = _base_grid(substations=substations)
    with pytest.raises(ValidationError) as exc_info:
        VoltGrid.model_validate(bad)
    msg = str(exc_info.value).lower()
    for frag in expected_fragments:
        assert frag.lower() in msg

    client = TestClient(app)

    r_val = client.post("/validate", json={"grid": bad})
    assert r_val.status_code == 200
    assert r_val.json()["valid"] is False
    val_errors = str(r_val.json()["errors"]).lower()
    for frag in expected_fragments:
        assert frag.lower() in val_errors

    r_chk = client.post("/checks/model", json={"grid": bad})
    assert r_chk.status_code == 400
    chk_errors = str(r_chk.json()["detail"]["errors"]).lower()
    for frag in expected_fragments:
        assert frag.lower() in chk_errors


def test_substation_field_constraints():
    with pytest.raises(ValidationError):
        Substation(id="sub-1", name="")
    with pytest.raises(ValidationError):
        Substation(id="sub-1", name="x" * 129)
    with pytest.raises(ValidationError):
        Substation(id="bad id with spaces", name="Bad")
    with pytest.raises(ValidationError):
        Substation(id="sub-1", name="Bad Bus", buses=["bad id with spaces"])
    with pytest.raises(ValidationError):
        SubstationLayout(x=1.0, y=2.0, z=3.0)


def test_substation_accepts_and_roundtrips_e1_extra_fields():
    e1_sub = {
        "id": "sub-e1",
        "name": "E1 Substation",
        "voltage_levels": [{"id": "vl-1", "name": "11 kV", "nominal_kv": 11.0}],
        "bays": [{"id": "bay-1", "name": "Incomer 1"}],
    }
    raw = _base_grid(substations=[e1_sub])
    grid = VoltGrid.model_validate(raw)
    assert grid.substations[0].model_extra == {
        "voltage_levels": [{"id": "vl-1", "name": "11 kV", "nominal_kv": 11.0}],
        "bays": [{"id": "bay-1", "name": "Incomer 1"}],
    }

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    dumped = grid.model_dump(mode="json")
    jsonschema.Draft202012Validator(schema).validate(dumped)

    reloaded = VoltGrid.model_validate_json(grid.model_dump_json())
    assert reloaded == grid
    assert reloaded.substations[0].model_extra == grid.substations[0].model_extra


def test_diff_and_compare_with_substations():
    s1 = {
        "id": "sub-1",
        "name": "Intake",
        "buses": ["B1", "B2"],
        "diagram_id": "diag-1",
        "layout": {"x": 10.0, "y": 20.0},
    }
    s1_reordered = {
        "id": "sub-1",
        "name": "Intake",
        "buses": ["B2", "B1"],
        "diagram_id": "diag-1",
        "layout": {"x": 10, "y": 20},
    }
    assert diff_grids(_base_grid(substations=[s1]), _base_grid(substations=[s1_reordered]))["has_changes"] is False

    s1_moved = {**s1, "layout": {"x": 80.0, "y": 20.0}}
    move_only = diff_grids(_base_grid(substations=[s1]), _base_grid(substations=[s1_moved]))
    assert move_only["changed"] == [
        {"list": "substations", "id": "sub-1", "name": "Intake", "changes": {}, "moved": True}
    ]

    s1_edited = {
        "id": "sub-1",
        "name": "Main Intake",
        "buses": ["B1", "B3"],
        "diagram_id": "diag-2",
        "layout": {"x": 80.0, "y": 20.0},
    }
    s2 = {"id": "sub-2", "name": "LV Switchroom", "buses": []}
    diff = diff_grids(_base_grid(substations=[s1]), _base_grid(substations=[s1_edited, s2]))
    assert diff["added"] == [{"list": "substations", "id": "sub-2", "name": "LV Switchroom"}]
    assert diff["removed"] == []
    assert diff["changed"] == [
        {
            "list": "substations",
            "id": "sub-1",
            "name": "Main Intake",
            "changes": {
                "name": {"old": "Intake", "new": "Main Intake"},
                "buses": {"old": ["B2"], "new": ["B3"]},
                "diagram_id": {"old": "diag-1", "new": "diag-2"},
            },
            "moved": True,
        }
    ]

    rem = diff_grids(_base_grid(substations=[s1]), _base_grid(substations=[]))
    assert rem["removed"] == [{"list": "substations", "id": "sub-1", "name": "Intake"}]

    # Substations are never reported as electrical changes in compare_grids.
    for ignore_layout in (True, False):
        cmp = compare_grids(
            VoltGrid.model_validate(_base_grid(substations=[])),
            VoltGrid.model_validate(_base_grid(substations=[s1_edited, s2])),
            ignore_layout=ignore_layout,
        )
        assert cmp["summary"] == {"total_added": 0, "total_removed": 0, "total_changed": 0}


def test_search_project_finds_substations_by_id_and_name(tmp_path):
    folder = tmp_path / "plant.volt"
    init_project(folder)
    grid_data = _base_grid(
        substations=[
            {
                "id": "sub-east-01",
                "name": "Turbine Hall Switchgear",
                "buses": ["B1", "B2"],
            }
        ]
    )
    save_scenario(folder, "main", grid_data)

    by_name = search_project(folder, "turbine hall")
    assert by_name["matches"] == [
        {
            "scenario_id": "main",
            "list": "substations",
            "id": "sub-east-01",
            "name": "Turbine Hall Switchgear",
        }
    ]

    by_id = search_project(folder, "sub-east-01")
    assert by_id["matches"] == [
        {
            "scenario_id": "main",
            "list": "substations",
            "id": "sub-east-01",
            "name": "Turbine Hall Switchgear",
        }
    ]


def test_mcp_update_and_remove_sync_substations(monkeypatch):
    monkeypatch.setenv("VOLTENGINE_MCP_ALLOW_WRITE", "1")
    grid = _base_grid(
        substations=[
            {
                "id": "sub-1",
                "name": "Main",
                "buses": ["B2", "B3"],
                "diagram_id": "diag-1",
            }
        ]
    )
    renamed = handle_update_element({"grid": grid, "id": "B3", "fields": {"id": "B3_RENAMED"}})["grid"]
    assert renamed["substations"][0]["buses"] == ["B2", "B3_RENAMED"]

    removed = handle_remove_element({"grid": renamed, "id": "B3_RENAMED"})["grid"]
    assert removed["substations"][0]["buses"] == ["B2"]


def test_load_flow_identical_with_and_without_substations():
    base_data = json.loads((EXAMPLES / "factory_substation.volt.json").read_text(encoding="utf-8"))
    with_subs_data = {
        **base_data,
        "schema_version": "1.2",
        "substations": [
            {
                "id": "sub-main",
                "name": "Factory Substation",
                "buses": ["bus-11kv", "bus-04kv"],
                "layout": {"x": 50.0, "y": 50.0},
            }
        ],
    }
    lf_without = run_load_flow(VoltGrid.model_validate(base_data))
    lf_with = run_load_flow(VoltGrid.model_validate(with_subs_data))
    assert lf_without.converged and lf_with.converged
    for bus_id, res in lf_without.buses.items():
        assert lf_with.buses[bus_id].vm_pu == pytest.approx(res.vm_pu, abs=1e-12)
        assert lf_with.buses[bus_id].va_degree == pytest.approx(res.va_degree, abs=1e-12)


def test_all_example_files_still_validate():
    example_files = sorted(EXAMPLES.rglob("*.volt.json"))
    assert example_files
    for path in example_files:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        grid = VoltGrid.model_validate(raw)
        assert isinstance(grid.substations, list)
