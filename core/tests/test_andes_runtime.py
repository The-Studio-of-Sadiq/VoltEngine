"""External ANDES runtime (solvers/andes_runtime.py): ANDES runs as a separate program.

The real-runtime test runs only where the runtime is installed
(tools/andes_runtime/install.ps1); the rest use a stand-in python script.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import VoltGrid
from voltengine.solvers import andes_runtime

from test_dynamics_andes import _grid_dict

_FAULT = [{"type": "fault", "bus": "bus-gen1", "t_on": 1.0, "t_off": 1.1, "z": 0.05}]


def _fake_python(tmp_path: Path, body: str) -> Path:
    """A .cmd/.sh wrapper that runs ``body`` as python, standing in for the runtime."""
    script = tmp_path / "fake_runtime.py"
    script.write_text(body, encoding="utf-8")
    if sys.platform == "win32":
        wrapper = tmp_path / "python.cmd"
        wrapper.write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
    else:
        wrapper = tmp_path / "python"
        wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)
    return wrapper


def test_missing_runtime_raises(monkeypatch, tmp_path):
    monkeypatch.setenv(andes_runtime.ENV_VAR, str(tmp_path / "nope.exe"))
    assert andes_runtime.find_runtime_python() is None
    with pytest.raises(andes_runtime.AndesRuntimeMissing):
        andes_runtime.run_andes_external(VoltGrid.model_validate(_grid_dict()), _FAULT)


def test_external_protocol_last_line_and_errors(tmp_path):
    ok = _fake_python(
        tmp_path,
        "import json,sys\np=json.loads(sys.stdin.read())\nprint('andes banner')\n"
        "print(json.dumps({'converged': True, 'stable': True, 'n_events': len(p['events']), "
        "'tf': p['options']['tf'], 'messages': []}))\n",
    )
    res = andes_runtime.run_andes_external(VoltGrid.model_validate(_grid_dict()), _FAULT, python=ok, tf=3.0)
    assert res["converged"] and res["n_events"] == 1 and res["tf"] == 3.0
    assert "external ANDES runtime" in res["messages"][-1]

    bad = _fake_python(tmp_path, "import json\nprint(json.dumps({'error': 'unknown bus', 'error_type': 'ValueError'}))\n")
    with pytest.raises(ValueError, match="unknown bus"):
        andes_runtime.run_andes_external(VoltGrid.model_validate(_grid_dict()), _FAULT, python=bad)

    crash = _fake_python(tmp_path, "import sys\nsys.stderr.write('boom\\n')\nsys.exit(3)\n")
    with pytest.raises(RuntimeError, match="exit 3"):
        andes_runtime.run_andes_external(VoltGrid.model_validate(_grid_dict()), _FAULT, python=crash)


@pytest.mark.skipif(andes_runtime.find_runtime_python() is None, reason="ANDES runtime not installed")
def test_real_runtime_matches_in_process():
    """Same study through the API, external runtime vs in-process: identical separation."""
    client = TestClient(app)
    body = {"grid": _grid_dict(), "events": _FAULT, "tf": 3.0, "dt": 0.01}
    status = client.get("/studies/dynamics-andes/status").json()
    assert status["andes_version"], status
    ext = client.post("/studies/dynamics-andes", json={**body, "runtime": "external"})
    assert ext.status_code == 200, ext.text
    ext = ext.json()
    assert ext["converged"] and ext["stable"]
    assert "external ANDES runtime" in ext["messages"][-1]
    if andes_runtime.in_process_available():
        inp = client.post("/studies/dynamics-andes", json=body).json()
        assert abs(inp["max_angle_separation_deg"] - ext["max_angle_separation_deg"]) < 1e-6
