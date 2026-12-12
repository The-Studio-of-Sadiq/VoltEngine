"""Python script terminal tests (B5)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import VoltGrid
from voltengine.project.script_runner import ScriptError, run_script

client = TestClient(app)


@pytest.fixture(scope="module")
def factory() -> VoltGrid:
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "examples" / "factory_substation.volt.json"
    return VoltGrid.model_validate(json.loads(path.read_text(encoding="utf-8")))


def test_run_script_load_flow(factory):
    out = run_script(factory, "lf = run_load_flow(grid)\nprint('converged', lf['converged'])\nprint('buses', len(lf['buses']))")
    assert out["ok"], out["error"]
    assert "converged True" in out["output"]
    assert out["steps"] > 0


def test_run_script_blocks_imports_and_dangerous_builtins(factory):
    out = run_script(factory, "import os\nprint(os.getcwd())")
    assert not out["ok"]
    assert "not allowed" in (out["error"] or "")

    out = run_script(factory, "open('x')")
    assert not out["ok"]


def test_run_script_syntax_error_is_reported(factory):
    out = run_script(factory, "def broken(:")
    assert not out["ok"]
    assert "SyntaxError" in (out["error"] or "")


def test_run_script_step_budget(factory):
    code = "x = 0\nwhile True:\n    x += 1\n"
    out = run_script(factory, code, max_steps=1000, timeout_s=5.0)
    assert not out["ok"]
    assert "step budget" in (out["error"] or "")


def test_run_script_empty_rejected(factory):
    with pytest.raises(ScriptError):
        run_script(factory, "  \n")


def test_run_script_endpoint(factory):
    grid_json = factory.model_dump(mode="json")
    resp = client.post(
        "/project/run-script",
        json={"grid": grid_json, "code": "print('buses', len(grid.buses))"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["ok"]
    assert "buses 3" in body["output"]

    assert client.post("/project/run-script", json={"grid": grid_json}).status_code == 400
