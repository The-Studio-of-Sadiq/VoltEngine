"""Python script terminal (B5): run a user script against the active grid.

The frozen desktop sidecar cannot spawn a fresh Python subprocess for
scripts (``sys.executable`` is the sidecar binary), so scripts run
in-process under a screening-level sandbox:

- a curated builtins subset (no ``open``/``eval``/``exec``/``compile``/
  ``input``/``__import__`` of arbitrary modules),
- an import allowlist (``voltengine.*``, ``math``, ``json``, ``statistics``,
  ``collections``, ``itertools``),
- a ``sys.settrace`` step budget and wall-clock timeout,
- stdout capture capped to ``max_output_chars``.

This is a *local trust boundary* control, in the same posture as the
pack rates editor and library import: it stops accidents and runaway
scripts, it is not a security boundary against malicious code. The
optional API token (H10) is the deployment control. Scripts receive a
deep copy of the grid; the (possibly mutated) copy is returned so a
script can e.g. build a new topology for the canvas.
"""

from __future__ import annotations

import builtins as _builtins
import copy
import io
import sys
import time
from contextlib import redirect_stdout
from typing import Any

ALLOWED_IMPORTS = ("voltengine", "math", "json", "statistics", "collections", "itertools")

_SAFE_BUILTIN_NAMES = (
    "abs", "all", "any", "bool", "dict", "enumerate", "float", "int",
    "len", "list", "max", "min", "range", "repr", "reversed", "round",
    "set", "sorted", "str", "sum", "tuple", "zip",
    "True", "False", "None", "print",
)

DEFAULT_MAX_STEPS = 200_000
DEFAULT_MAX_OUTPUT_CHARS = 20_000
DEFAULT_TIMEOUT_S = 30.0


class ScriptError(Exception):
    """Script failed (syntax, runtime, budget) — message is user-facing."""


def _guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
    top = name.split(".")[0]
    if top not in ALLOWED_IMPORTS:
        raise ImportError(
            f"import of {name!r} is not allowed in the script terminal "
            f"(allowed: {', '.join(ALLOWED_IMPORTS)})"
        )
    return _builtins.__import__(name, globals, locals, fromlist, level)


def _lf_summary(grid) -> dict:
    from voltengine.solvers.studies import run_load_flow

    res = run_load_flow(grid)
    return {
        "converged": res.converged,
        "buses": {
            bid: {"vm_pu": b.vm_pu, "va_degree": b.va_degree}
            for bid, b in res.buses.items()
        },
        "messages": list(res.messages),
    }


def _sc_summary(grid) -> dict:
    from voltengine.solvers.studies import run_short_circuit

    res = run_short_circuit(grid, fault="3ph", case="max")
    return {
        "converged": res.converged,
        "buses": {
            bid: {"ikss_ka": s.ikss_ka} for bid, s in res.short_circuit.items()
        },
        "messages": list(res.messages),
    }


def _explain_summary(grid) -> dict:
    from voltengine.checks.explainer import explain_grid

    out = explain_grid(grid)
    return {
        "headline": out["headline"],
        "counts": out["counts"],
        "converged": out["converged"],
    }


def run_script(
    grid,
    code: str,
    *,
    max_steps: int = DEFAULT_MAX_STEPS,
    max_output_chars: int = DEFAULT_MAX_OUTPUT_CHARS,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    """Execute ``code`` against a deep copy of ``grid``.

    Returns ``{ok, output, error, steps, grid}`` where ``grid`` is the
    (possibly mutated) copy as a JSON-ready dict. Script-visible globals:
    ``grid``, ``run_load_flow``, ``run_short_circuit``, ``explain_grid``.
    """
    if not code or not code.strip():
        raise ScriptError("empty script")

    working = copy.deepcopy(grid)
    safe_builtins = {name: getattr(_builtins, name) for name in _SAFE_BUILTIN_NAMES}
    safe_builtins["__import__"] = _guarded_import
    namespace: dict[str, Any] = {
        "__builtins__": safe_builtins,
        "__name__": "__voltengine_script__",
        "grid": working,
        "run_load_flow": _lf_summary,
        "run_short_circuit": _sc_summary,
        "explain_grid": _explain_summary,
    }

    steps = 0
    started = time.monotonic()

    def _tracer(frame, event, arg):
        # Only script frames count toward the budget; library/solver frames
        # reached from helpers (run_load_flow etc.) are not traced.
        if frame.f_code.co_filename != "<voltengine-script>":
            return None
        nonlocal steps
        if event == "line":
            steps += 1
            if steps > max_steps:
                raise ScriptError(f"step budget exceeded ({max_steps} lines); aborting script")
            if steps % 1000 == 0 and time.monotonic() - started > timeout_s:
                raise ScriptError(f"script timed out after {timeout_s:g}s; aborting")
        return _tracer

    buffer = io.StringIO()
    error: str | None = None
    previous_trace = sys.gettrace()
    try:
        compiled = compile(code, "<voltengine-script>", "exec")
    except SyntaxError as exc:
        return {"ok": False, "output": "", "error": f"SyntaxError: {exc}", "steps": 0,
                "grid": working.model_dump(mode="json")}
    try:
        sys.settrace(_tracer)
        with redirect_stdout(buffer):
            exec(compiled, namespace)  # noqa: S102 - guarded, see module docstring
    except ScriptError as exc:
        error = str(exc)
    except RecursionError:
        error = "RecursionError: script recursed too deeply"
    except Exception as exc:  # surfaced to the terminal UI verbatim
        error = f"{type(exc).__name__}: {exc}"
    finally:
        sys.settrace(previous_trace)

    output = buffer.getvalue()
    if len(output) > max_output_chars:
        output = output[:max_output_chars] + f"\n…[output truncated at {max_output_chars} chars]"

    mutated = namespace.get("grid", working)
    try:
        grid_dump = mutated.model_dump(mode="json") if hasattr(mutated, "model_dump") else _to_jsonable(mutated)
    except Exception:
        grid_dump = working.model_dump(mode="json")

    return {
        "ok": error is None,
        "output": output,
        "error": error,
        "steps": steps,
        "grid": grid_dump,
    }


def _to_jsonable(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {str(k): _to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


__all__ = ["run_script", "ScriptError", "ALLOWED_IMPORTS"]
