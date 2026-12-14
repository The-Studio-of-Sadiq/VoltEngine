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
import subprocess
import sys
from pathlib import Path

from voltengine.cgm.models import VoltGrid

ENV_VAR = "VOLTENGINE_ANDES_PYTHON"
DEFAULT_DIR = Path.home() / ".voltengine" / "andes-runtime"
ANDES_REQUIREMENT = "andes>=2.0,<3.0"
_TIMEOUT_S = 600


_MISSING = (
    "No ANDES runtime installed. Install it with tools/andes_runtime/install.ps1 "
    f"or set {ENV_VAR} to a Python that has andes and voltengine installed."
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
    status = {
        "runtime_python": str(py) if py else None,
        "in_process": in_process_available(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "andes_version": None,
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


def install_runtime(target: Path = DEFAULT_DIR, *, core_path: Path | None = None, python: str | None = None) -> Path:
    """Create the runtime: a venv at ``target`` with ANDES and VoltEngine core.

    ``core_path`` is the ``core`` folder of a VoltEngine checkout (installed
    editable) or a wheel; default: this package's source checkout. Downloads
    ANDES and its dependencies from PyPI.
    """
    base = python or getattr(sys, "_base_executable", sys.executable)
    if getattr(sys, "frozen", False) and python is None:
        raise RuntimeError("The bundled app has no Python to create the runtime with; pass python=.")
    target = Path(target)
    subprocess.run([base, "-m", "venv", str(target)], check=True)
    py = _venv_python(target)
    subprocess.run([str(py), "-m", "pip", "install", "--upgrade", "pip"], check=True)
    if core_path is None:
        core_path = Path(__file__).resolve().parents[3]
    core_arg = ["-e", str(core_path)] if Path(core_path).is_dir() else [str(core_path)]
    subprocess.run([str(py), "-m", "pip", "install", ANDES_REQUIREMENT, *core_arg], check=True)
    return py
