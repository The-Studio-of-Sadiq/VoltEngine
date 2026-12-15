"""External ANDES runtime (solvers/andes_runtime.py): ANDES runs as a separate program.

The real-runtime test runs only where the runtime is installed
(tools/andes_runtime/install.ps1); the rest use a stand-in python script.
"""

from __future__ import annotations

import sys
import threading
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


def test_find_base_python_env_wins_and_dev_interpreter(monkeypatch, tmp_path):
    monkeypatch.setenv(andes_runtime.BASE_PYTHON_ENV_VAR, str(tmp_path / "custom.exe"))
    argv, desc = andes_runtime.find_base_python()
    assert argv == [str(tmp_path / "custom.exe")] and desc == argv[0]

    monkeypatch.delenv(andes_runtime.BASE_PYTHON_ENV_VAR, raising=False)
    if not getattr(sys, "frozen", False):
        argv, desc = andes_runtime.find_base_python()
        assert desc == getattr(sys, "_base_executable", sys.executable)


def test_find_base_python_frozen_uses_path_then_none(monkeypatch):
    monkeypatch.delenv(andes_runtime.BASE_PYTHON_ENV_VAR, raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(andes_runtime.shutil, "which", lambda name: "C:/tools/python.exe" if name == "python" else None)
    argv, _ = andes_runtime.find_base_python()
    assert argv == ["C:/tools/python.exe"]
    monkeypatch.setattr(andes_runtime.shutil, "which", lambda name: None)
    assert andes_runtime.find_base_python() is None


def test_find_core_wheel_env_and_meipass(monkeypatch, tmp_path):
    wheel = tmp_path / "voltengine-core.whl"
    wheel.write_bytes(b"wheel")
    monkeypatch.setenv(andes_runtime.CORE_WHEEL_ENV_VAR, str(wheel))
    assert andes_runtime.find_core_wheel() == wheel
    monkeypatch.setenv(andes_runtime.CORE_WHEEL_ENV_VAR, str(tmp_path / "absent.whl"))
    assert andes_runtime.find_core_wheel() is None

    monkeypatch.delenv(andes_runtime.CORE_WHEEL_ENV_VAR, raising=False)
    meipass = tmp_path / "meipass"
    meipass.mkdir()
    (meipass / "voltengine-core.whl").write_bytes(b"wheel")
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    assert andes_runtime.find_core_wheel() == meipass / "voltengine-core.whl"


def test_remove_runtime_deletes_default_but_not_env_configured(monkeypatch, tmp_path):
    monkeypatch.delenv(andes_runtime.ENV_VAR, raising=False)
    target = tmp_path / "andes-runtime"
    (target / "Scripts").mkdir(parents=True)
    (target / "Scripts" / "python.exe").write_text("", encoding="utf-8")
    result = andes_runtime.remove_runtime(target)
    assert result["removed"] is True and not target.exists()

    assert andes_runtime.remove_runtime(target)["removed"] is False

    target.mkdir()
    (target / "keep.txt").write_text("x", encoding="utf-8")
    monkeypatch.setenv(andes_runtime.ENV_VAR, str(tmp_path / "elsewhere" / "python.exe"))
    result = andes_runtime.remove_runtime(target)
    assert result["removed"] is False and "VOLTENGINE_ANDES_PYTHON" in result["message"]
    assert (target / "keep.txt").exists()


def test_install_runtime_frozen_without_python_or_wheel(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.delenv(andes_runtime.BASE_PYTHON_ENV_VAR, raising=False)
    monkeypatch.delenv(andes_runtime.CORE_WHEEL_ENV_VAR, raising=False)
    monkeypatch.setattr(andes_runtime.shutil, "which", lambda name: None)
    monkeypatch.setattr(andes_runtime, "find_core_wheel", lambda: None)
    with pytest.raises(RuntimeError, match="No Python found"):
        andes_runtime.install_runtime(tmp_path / "rt")

    monkeypatch.setattr(andes_runtime.shutil, "which", lambda name: "C:/tools/python.exe" if name == "python3" else None)
    with pytest.raises(RuntimeError, match="core wheel is missing"):
        andes_runtime.install_runtime(tmp_path / "rt")


def test_start_install_state_machine(monkeypatch, tmp_path):
    monkeypatch.setattr(
        andes_runtime, "_INSTALL_STATE", {"state": "idle", "message": "", "target": str(andes_runtime.DEFAULT_DIR)}
    )
    gate = threading.Event()

    def fake_install(target, **kwargs):
        gate.wait(10)
        return Path(target) / "python"

    monkeypatch.setattr(andes_runtime, "install_runtime", fake_install)
    state = andes_runtime.start_install(tmp_path / "rt")
    assert state["state"] == "running" and state["target"] == str(tmp_path / "rt")
    assert andes_runtime.start_install(tmp_path / "other")["state"] == "running"
    gate.set()
    andes_runtime._INSTALL_THREAD.join(timeout=10)
    done = andes_runtime.install_state()
    assert done["state"] == "done" and "installed" in done["message"]


def test_install_worker_surfaces_errors(monkeypatch):
    monkeypatch.setattr(andes_runtime, "_INSTALL_STATE", {"state": "running", "message": "", "target": "x"})

    def boom(target, **kwargs):
        raise RuntimeError("pip failed badly")

    monkeypatch.setattr(andes_runtime, "install_runtime", boom)
    andes_runtime._install_worker(Path("x"))
    state = andes_runtime.install_state()
    assert state["state"] == "error" and "pip failed badly" in state["message"]


def test_api_install_remove_and_status_keys(monkeypatch, tmp_path):
    monkeypatch.setenv(andes_runtime.ENV_VAR, str(tmp_path / "absent.exe"))
    monkeypatch.delenv(andes_runtime.BASE_PYTHON_ENV_VAR, raising=False)
    monkeypatch.setattr(
        andes_runtime, "_INSTALL_STATE", {"state": "idle", "message": "", "target": str(andes_runtime.DEFAULT_DIR)}
    )
    client = TestClient(app)

    status = client.get("/studies/dynamics-andes/status")
    assert status.status_code == 200, status.text
    body = status.json()
    assert body["runtime_python"] is None
    assert body["base_python"] == getattr(sys, "_base_executable", sys.executable)
    assert body["default_dir"] and body["install"]["state"] == "idle"

    monkeypatch.setattr(
        andes_runtime,
        "start_install",
        lambda target=andes_runtime.DEFAULT_DIR: {"state": "running", "message": "go", "target": str(target)},
    )
    started = client.post("/studies/dynamics-andes/install")
    assert started.status_code == 200 and started.json()["install"]["state"] == "running"

    monkeypatch.setattr(andes_runtime, "install_state", lambda: {"state": "running", "message": "", "target": "x"})
    blocked = client.post("/studies/dynamics-andes/remove")
    assert blocked.status_code == 409

    monkeypatch.setattr(andes_runtime, "install_state", lambda: {"state": "idle", "message": "", "target": "x"})
    monkeypatch.setattr(
        andes_runtime,
        "remove_runtime",
        lambda target=andes_runtime.DEFAULT_DIR: {"removed": True, "target": str(target), "message": "gone"},
    )
    removed = client.post("/studies/dynamics-andes/remove")
    assert removed.status_code == 200 and removed.json()["removed"] is True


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
