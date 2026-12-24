"""Generate the industrial-plant VoltEngine project with ready-made study cases (B2).

Writes ``examples/industrial_plant.volt/`` (a project folder) containing several
scenarios (normal, one transformer out, coupler closed) and study cases that
reference them (normal operation, one transformer out, coupler closed, largest
motor starting, maximum fault, minimum fault).

Run from the repo root:
    python scripts/generate_industrial_plant_cases.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "core/src")
from voltengine.project.project import init_project, save_scenario, save_case

BASE = Path("examples/industrial_plant.volt.json")
OUT = Path("examples/industrial_plant.volt")


def load_base() -> dict:
    return json.loads(BASE.read_text(encoding="utf-8-sig"))


def scenario_normal(grid: dict) -> dict:
    # Coupler normally open (per the plan: "normally open coupler").
    g = json.loads(json.dumps(grid))
    for sw in g.get("switches", []):
        if sw.get("id") == "CB_COUP":
            sw["closed"] = False
    g["id"] = "industrial-plant-normal"
    g["name"] = "Industrial plant - normal operation"
    return g


def scenario_one_transformer_out(grid: dict) -> dict:
    g = scenario_normal(grid)
    # Take the first 33/11 kV transformer out of service.
    for t in g.get("transformers", []):
        if t.get("id") == "T1":
            t["in_service"] = False
    g["id"] = "industrial-plant-one-trafo-out"
    g["name"] = "Industrial plant - one transformer out"
    return g


def scenario_coupler_closed(grid: dict) -> dict:
    g = scenario_normal(grid)
    for sw in g.get("switches", []):
        if sw.get("id") == "CB_COUP":
            sw["closed"] = True
    g["id"] = "industrial-plant-coupler-closed"
    g["name"] = "Industrial plant - coupler closed"
    return g


def main() -> None:
    base = load_base()
    OUT.mkdir(parents=True, exist_ok=True)
    summary = init_project(OUT, name="Industrial plant", pack_id="pack-iec-global")

    scenarios = {
        "normal": scenario_normal(base),
        "one-transformer-out": scenario_one_transformer_out(base),
        "coupler-closed": scenario_coupler_closed(base),
    }
    for sid, g in scenarios.items():
        save_scenario(OUT, sid, g, name=g["name"])

    # Set normal as the active scenario.
    from voltengine.project.project import set_active_scenario
    set_active_scenario(OUT, "normal")

    cases = [
        ("normal-operation", "normal", "load_flow", {"fault": "3ph", "faultCase": "max", "algorithm": "nr", "enforceQlims": False}),
        ("one-transformer-out", "one-transformer-out", "load_flow", {"fault": "3ph", "faultCase": "max", "algorithm": "nr", "enforceQlims": False}),
        ("coupler-closed", "coupler-closed", "load_flow", {"fault": "3ph", "faultCase": "max", "algorithm": "nr", "enforceQlims": False}),
        ("largest-motor-starting", "normal", "motor_starting", {"fault": "3ph", "faultCase": "max"}),
        ("maximum-fault", "normal", "short_circuit", {"fault": "3ph", "faultCase": "max", "contactPartingCycles": 3, "thermalTimeS": 1}),
        ("minimum-fault", "normal", "short_circuit", {"fault": "3ph", "faultCase": "min", "contactPartingCycles": 3, "thermalTimeS": 1}),
    ]
    for cid, sid, study_type, options in cases:
        save_case(OUT, cid, {
            "scenario_id": sid,
            "study_type": study_type,
            "options": options,
            "pack_id": "pack-iec-global",
            "pack_version": "1.0.0",
        }, name=cid.replace("-", " ").title())

    print(f"Wrote {len(scenarios)} scenarios and {len(cases)} cases to {OUT}")


if __name__ == "__main__":
    main()
