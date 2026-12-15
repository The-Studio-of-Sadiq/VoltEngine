"""IEEE 80 earthing design and DC system study routes (Unit T1).

Solvers are imported inside the handlers so the API starts without loading
pandapower/numpy (see test_api.py lazy-import check).
"""

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

router = APIRouter()


@router.post("/studies/earthing-ieee80")
def earthing_ieee80(payload: dict) -> dict:
    from voltengine.cgm.models import VoltGrid
    from voltengine.checks.earthing_ieee80 import design_earthing

    try:
        grid = VoltGrid.model_validate(payload.get("grid", payload))
        result = design_earthing(grid, payload.get("fault_currents_a"))
        return {"study": "earthing_ieee80", **result}
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/studies/dc-system")
def dc_system(payload: dict) -> dict:
    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.dc_system import solve_dc_system

    try:
        grid = VoltGrid.model_validate(payload.get("grid", payload))
        return {"study": "dc_system", **solve_dc_system(grid, float(payload.get("recharge_hours", 8.0)))}
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/studies/dc-system/kt-tables")
def dc_kt_tables() -> dict:
    """Built-in published Kt tables for IEEE 485/1115 battery sizing."""
    from voltengine.solvers.kt_tables import list_kt_tables

    return {"tables": list_kt_tables()}
