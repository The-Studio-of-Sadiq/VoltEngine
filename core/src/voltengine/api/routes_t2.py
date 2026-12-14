"""Reliability and unbalanced load-flow study routes (Unit T2).

Solvers are imported inside the handlers so the API starts without loading
pandapower/numpy (see test_api.py lazy-import check).
"""

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

router = APIRouter()


@router.post("/studies/reliability")
def reliability(payload: dict) -> dict:
    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.reliability import run_reliability

    try:
        grid = VoltGrid.model_validate(payload.get("grid", payload))
        return run_reliability(grid)
    except (ValidationError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/studies/unbalanced-lf")
def unbalanced_lf(payload: dict) -> dict:
    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.unbalanced_lf import run_unbalanced_load_flow

    try:
        grid = VoltGrid.model_validate(payload.get("grid", payload))
        return run_unbalanced_load_flow(grid, float(payload.get("vuf_limit_percent", 2.0)))
    except (ValidationError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
