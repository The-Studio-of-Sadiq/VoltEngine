"""Regression tests for problems found when the outsourced branches were merged."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import VoltGrid
from voltengine.solvers.studies import run_short_circuit

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "factory_substation.volt.json"


def _grid() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8-sig"))


def test_thermal_time_reaches_the_iec_solver():
    grid = VoltGrid.model_validate(_grid())
    short = run_short_circuit(grid, thermal_time_s=0.1).short_circuit
    long = run_short_circuit(grid, thermal_time_s=3.0).short_circuit
    for bus_id, row in short.items():
        assert row.ikss_ka == long[bus_id].ikss_ka
        # The d.c. part fades, so a longer time gives a lower equivalent current.
        assert row.ith_ka > long[bus_id].ith_ka


def test_report_names_the_case_only_when_there_is_one():
    client = TestClient(app)
    plain = client.post("/report/compliance", json={"grid": _grid()})
    named = client.post(
        "/report/compliance",
        json={"grid": _grid(), "case_id": "c1", "case_name": "Night load", "study": "load_flow"},
    )
    assert plain.status_code == named.status_code == 200
    assert "Case:" not in plain.text
    assert "Night load" in named.text
