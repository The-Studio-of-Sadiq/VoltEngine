"""Out-of-process ANDES runtime: keeps the GPL engine outside VoltEngine's binaries.

ANDES (GPL-3.0) must not be bundled into the Apache-2.0 desktop sidecar. Instead
it lives in its own Python environment (the "ANDES runtime"), installed
separately, and VoltEngine talks to it as a separate program: the grid and the
study options go in as JSON on stdin, the result comes back as JSON on stdout.
The runtime runs ``python -m voltengine.solvers.dynamics_andes --stdin-json``,
so it needs ``andes`` plus the VoltEngine core package installed in it.

Where the runtime is found, first match wins:

1. ``VOLTENGINE_ANDES_PYTHON``: path to the runtime's python executable.
2. ``~/.voltengine/andes-runtime`` (``Scripts/python.exe`` on Windows,
   ``bin/python`` elsewhere), the default target of :func:`install_runtime`
   and ``tools/andes_runtime/install.ps1``.

In a development install (not frozen) where ``andes`` imports in the same
interpreter, the API may still run ANDES in-process; the frozen sidecar always
uses the external runtime.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import threading
from pathlib import Path

from voltengine.cgm.models import VoltGrid

ENV_VAR = "VOLTENGINE_ANDES_PYTHON"
BASE_PYTHON_ENV_VAR = "VOLTENGINE_ANDES_BASE_PYTHON"
CORE_WHEEL_ENV_VAR = "VOLTENGINE_CORE_WHEEL"
DEFAULT_DIR = Path.home() / ".voltengine" / "andes-runtime"
ANDES_REQUIREMENT = "andes>=2.0,<3.0"
_TIMEOUT_S = 600


_MISSING = (
    "No ANDES runtime installed. Use Install in the app's ANDES runtime panel "
    f"(or tools/andes_runtime/install.ps1), or set {ENV_VAR} to a Python that has "
    "andes and voltengine installed."
)


class AndesRuntimeMissing(RuntimeError):
    """No ANDES runtime was found."""


def _venv_python(root: Path) -> Path:
    return root / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def find_runtime_python() -> Path | None:
    """Path to the ANDES runtime's python, or None when none is installed."""
    env = os.environ.get(ENV_VAR)
    if env:
        p = Path(env)
        return p if p.is_file() else None
    p = _venv_python(DEFAULT_DIR)
    return p if p.is_file() else None


def in_process_available() -> bool:
    """True when ANDES imports here and we are not a frozen (bundled) build."""
    if getattr(sys, "frozen", False):
        return False
    try:
        import importlib.util

        return importlib.util.find_spec("andes") is not None
    except (ImportError, ValueError):
        return False


def runtime_status() -> dict:
    """What the API reports at GET /studies/dynamics-andes/status."""
    py = find_runtime_python()
    base = find_base_python()
    status = {
        "runtime_python": str(py) if py else None,
        "in_process": in_process_available(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "andes_version": None,
        "default_dir": str(DEFAULT_DIR),
        "base_python": base[1] if base else None,
        "install": install_state(),
        "messages": [],
    }
    if py:
        try:
            out = subprocess.run(
                [str(py), "-c", "import andes, voltengine; print(andes.__version__)"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if out.returncode == 0:
                status["andes_version"] = out.stdout.strip().splitlines()[-1]
            else:
                status["messages"].append(
                    "ANDES runtime found but it cannot import andes and voltengine: "
                    + (out.stderr.strip().splitlines() or ["no output"])[-1]
                )
        except (OSError, subprocess.TimeoutExpired) as exc:
            status["messages"].append(f"ANDES runtime did not start: {exc}")
    elif not status["in_process"]:
        status["messages"].append(_MISSING)
    return status


def run_andes_external(
    grid: VoltGrid,
    events: list[dict] | None = None,
    *,
    python: Path | None = None,
    timeout_s: float = _TIMEOUT_S,
    **options,
) -> dict:
    """Run :func:`voltengine.solvers.dynamics_andes.run_andes` in the ANDES runtime.

    ``options`` are passed through (``tf``, ``dt``, ``base_mva``, ``machine_params``).
    Raises :class:`AndesRuntimeMissing` when no runtime is installed and
    ``RuntimeError`` when the runtime fails.
    """
    py = python or find_runtime_python()
    if py is None:
        raise AndesRuntimeMissing(_MISSING)
    payload = {"grid": grid.model_dump(mode="json"), "events": events or [], "options": options}
    try:
        proc = subprocess.run(
            [str(py), "-m", "voltengine.solvers.dynamics_andes", "--stdin-json"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"ANDES runtime timed out after {timeout_s:g} s") from exc
    except OSError as exc:
        raise RuntimeError(f"ANDES runtime did not start: {exc}") from exc
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if proc.returncode != 0 or not lines:
        tail = (proc.stderr.strip().splitlines() or ["no output"])[-1]
        raise RuntimeError(f"ANDES runtime failed (exit {proc.returncode}): {tail}")
    # ANDES may print to stdout; the result is the last line.
    result = json.loads(lines[-1])
    if isinstance(result, dict) and result.get("error"):
        kind = result.get("error_type")
        raise (ValueError if kind == "ValueError" else RuntimeError)(result["error"])
    result.setdefault("messages", []).append(f"Ran in the external ANDES runtime ({py}).")
    return result


def find_base_python() -> tuple[list[str], str] | None:
    """Python to create the runtime venv with: (argv prefix, description).

    Order: ``VOLTENGINE_ANDES_BASE_PYTHON``, the running interpreter when not
    frozen, then ``python3`` / ``python`` / the Windows ``py -3`` launcher on
    PATH. The frozen desktop app has no interpreter of its own, so it relies
    on a user-installed Python being on PATH.
    """
    env = os.environ.get(BASE_PYTHON_ENV_VAR)
    if env:
        return [env], env
    if not getattr(sys, "frozen", False):
        base = getattr(sys, "_base_executable", sys.executable)
        return [base], base
    for name in ("python3", "python"):
        found = shutil.which(name)
        if found:
            return [found], found
    launcher = shutil.which("py")
    if launcher:
        return [launcher, "-3"], f"{launcher} -3"
    return None


def find_core_wheel() -> Path | None:
    """Bundled VoltEngine core wheel for the frozen app's ANDES install."""
    env = os.environ.get(CORE_WHEEL_ENV_VAR)
    if env:
        p = Path(env)
        return p if p.is_file() else None
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "voltengine-core.whl")
    exe_dir = Path(sys.executable).resolve().parent
    candidates.append(exe_dir / "voltengine-core.whl")
    candidates.append(exe_dir / "_internal" / "voltengine-core.whl")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _run_checked(argv: list[str]) -> None:
    proc = subprocess.run(argv, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or proc.stdout).strip().splitlines()[-5:])
        raise RuntimeError(f"{' '.join(argv[:3])} failed (exit {proc.returncode}): {tail}")


def install_runtime(target: Path = DEFAULT_DIR, *, core_path: Path | None = None, python: str | None = None) -> Path:
    """Create the runtime: a venv at ``target`` with ANDES and VoltEngine core.

    ``core_path`` is the ``core`` folder of a VoltEngine checkout (installed
    editable) or a wheel; default: the bundled core wheel when frozen, else
    this package's source checkout. ``python`` overrides the base interpreter
    used to create the venv (see :func:`find_base_python`). Downloads ANDES
    and its dependencies from PyPI.
    """
    target = Path(target)
    if python is not None:
        base_argv = [python]
    else:
        found = find_base_python()
        if found is None:
            raise RuntimeError(
                "No Python found to create the ANDES runtime. Install Python 3.12+ "
                f"and put it on PATH, or set {BASE_PYTHON_ENV_VAR} to its executable."
            )
        base_argv = found[0]
    if core_path is None:
        wheel = find_core_wheel()
        if wheel is not None:
            core_path = wheel
        elif getattr(sys, "frozen", False):
            raise RuntimeError(
                "The bundled VoltEngine core wheel is missing, so the ANDES runtime "
                f"cannot be installed from the app. Set {CORE_WHEEL_ENV_VAR} to a "
                "voltengine core wheel (.whl) built from this checkout."
            )
        else:
            core_path = Path(__file__).resolve().parents[3]
    _run_checked([*base_argv, "-m", "venv", str(target)])
    py = _venv_python(target)
    _run_checked([str(py), "-m", "pip", "install", "--upgrade", "pip"])
    core_arg = ["-e", str(core_path)] if Path(core_path).is_dir() else [str(core_path)]
    _run_checked([str(py), "-m", "pip", "install", ANDES_REQUIREMENT, *core_arg])
    return py


def remove_runtime(target: Path = DEFAULT_DIR) -> dict:
    """Delete the runtime venv at ``target`` (the app-managed default location).

    A runtime configured through ``VOLTENGINE_ANDES_PYTHON`` outside ``target``
    is left alone — uninstall that environment yourself.
    """
    target = Path(target)
    env = os.environ.get(ENV_VAR)
    if env and not Path(env).is_relative_to(target):
        return {
            "removed": False,
            "target": str(target),
            "message": (
                f"ANDES runtime is configured via {ENV_VAR}={env}, outside {target}; "
                "the in-app remove only deletes the app-managed runtime."
            ),
        }
    if not target.exists():
        return {"removed": False, "target": str(target), "message": f"No ANDES runtime at {target}."}

    def _on_rm_error(func, path, _exc_info):
        os.chmod(path, stat.S_IRWXU)
        func(path)

    shutil.rmtree(target, onerror=_on_rm_error)
    return {"removed": True, "target": str(target), "message": f"ANDES runtime removed ({target})."}


# ---------------------------------------------------------------------------
# Background install state (the API starts installs in a thread and the UI
# polls runtime_status()["install"] until the state leaves "running").
# ---------------------------------------------------------------------------

_INSTALL_LOCK = threading.Lock()
_INSTALL_STATE: dict = {"state": "idle", "message": "", "target": str(DEFAULT_DIR)}
_INSTALL_THREAD: threading.Thread | None = None


def install_state() -> dict:
    with _INSTALL_LOCK:
        return dict(_INSTALL_STATE)


def _set_install_state(state: str, message: str) -> None:
    with _INSTALL_LOCK:
        _INSTALL_STATE.update(state=state, message=message)


def _install_worker(target: Path) -> None:
    try:
        py = install_runtime(target)
        _set_install_state("done", f"ANDES runtime installed ({py}).")
    except Exception as exc:  # noqa: BLE001 - surfaced to the UI as the install message
        _set_install_state("error", str(exc)[-2000:])


def start_install(target: Path = DEFAULT_DIR) -> dict:
    """Start installing the runtime in a background thread; returns the state."""
    global _INSTALL_THREAD
    target = Path(target)
    with _INSTALL_LOCK:
        if _INSTALL_STATE["state"] == "running":
            return dict(_INSTALL_STATE)
        _INSTALL_STATE.update(state="running", message="Installing the ANDES runtime (downloads from PyPI)…", target=str(target))
    _INSTALL_THREAD = threading.Thread(target=_install_worker, args=(target,), daemon=True, name="andes-install")
    _INSTALL_THREAD.start()
    return install_state()
