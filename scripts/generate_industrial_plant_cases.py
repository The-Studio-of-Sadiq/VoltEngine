"""Generate the industrial-plant VoltEngine project with ready-made study cases (B2).

Writes ``examples/industrial_plant.volt/`` containing three scenarios
(``normal``, ``one-transformer-out``, ``coupler-closed``) and six study cases
(``normal-operation``, ``one-transformer-out``, ``coupler-closed``,
``largest-motor-starting``, ``maximum-fault``, ``minimum-fault``).

Run from the repo root:
    python scripts/generate_industrial_plant_cases.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE_SRC = REPO_ROOT / "core" / "src"
if str(CORE_SRC) not in sys.path:
    sys.path.insert(0, str(CORE_SRC))

import voltengine.project.project as project_mod  # noqa: E402
from voltengine.project.project import (  # noqa: E402
    delete_scenario,
    init_project,
    pin_pack,
    save_case,
    save_scenario,
    set_active_scenario,
)

BASE = REPO_ROOT / "examples" / "industrial_plant.volt.json"
OUT = REPO_ROOT / "examples" / "industrial_plant.volt"
FIXED_TIMESTAMP = "2026-12-25T00:00:00+00:00"


def load_base() -> dict:
    return json.loads(BASE.read_text(encoding="utf-8-sig"))


def scenario_normal(grid: dict) -> dict:
    g = json.loads(json.dumps(grid))
    for sw in g.get("switches", []):
        if sw.get("id") == "CB_COUP":
            sw["closed"] = False
    g["id"] = "industrial-plant-normal"
    g["name"] = "Industrial plant - normal operation"
    return g


def scenario_one_transformer_out(grid: dict) -> dict:
    g = scenario_normal(grid)
    for t in g.get("transformers", []):
        if t.get("id") == "T1":
            t["in_service"] = False
    for sw in g.get("switches", []):
        if sw.get("id") == "CB_COUP":
            sw["closed"] = True
        elif sw.get("id") in ("CB_T1_HV", "CB_T1_LV"):
            sw["closed"] = False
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


def _largest_in_service_motor(grid: dict) -> tuple[str, str, float]:
    """Return (motor_id, bus_id, rated_apparent_power_kva) for the largest in-service motor."""
    in_service = [m for m in grid.get("motors", []) if m.get("in_service", True)]
    if not in_service:
        raise ValueError("Grid has no in-service motors for motor-starting case")

    def motor_kva(m: dict) -> float:
        eff = float(m.get("efficiency_percent", 95.0)) / 100.0
        pf = float(m.get("cos_phi", 0.85))
        return float(m["pn_mech_mw"]) * 1000.0 / eff / pf

    largest = max(in_service, key=lambda m: (motor_kva(m), m["id"]))
    return largest["id"], largest["bus"], round(motor_kva(largest), 1)


def _normalize_lf(root: Path) -> None:
    """Ensure UTF-8 with LF newlines and single trailing newline on all JSON files."""
    for path in sorted(root.rglob("*.json")):
        text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").rstrip("\n") + "\n"
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def main() -> None:
    base = load_base()
    OUT.mkdir(parents=True, exist_ok=True)

    # Fix timestamps so repeated runs produce identical files.
    orig_now = project_mod._now
    project_mod._now = lambda: FIXED_TIMESTAMP
    try:
        manifest_path = OUT / "project.json"
        if manifest_path.is_file():
            manifest_path.unlink()
        init_project(OUT, name="Industrial plant", pack_id="pack-iec-global")
        pin_pack(OUT, "pack-iec-global", version="1.0.0")

        scenarios = {
            "normal": scenario_normal(base),
            "one-transformer-out": scenario_one_transformer_out(base),
            "coupler-closed": scenario_coupler_closed(base),
        }
        for sid, g in scenarios.items():
            save_scenario(OUT, sid, g, name=g["name"])

        delete_scenario(OUT, "main")
        set_active_scenario(OUT, "normal")

        motor_id, motor_bus_id, motor_kva = _largest_in_service_motor(scenarios["normal"])
        cases = [
            (
                "normal-operation",
                "Normal operation",
                "normal",
                "load_flow",
                {"fault": "3ph", "faultCase": "max", "algorithm": "nr", "enforceQlims": False},
            ),
            (
                "one-transformer-out",
                "One transformer out",
                "one-transformer-out",
                "load_flow",
                {"fault": "3ph", "faultCase": "max", "algorithm": "nr", "enforceQlims": False},
            ),
            (
                "coupler-closed",
                "Coupler closed",
                "coupler-closed",
                "load_flow",
                {"fault": "3ph", "faultCase": "max", "algorithm": "nr", "enforceQlims": False},
            ),
            (
                "largest-motor-starting",
                "Largest motor starting",
                "normal",
                "motor_starting",
                {
                    "motorId": motor_id,
                    "targetBusId": motor_bus_id,
                    "motorKva": motor_kva,
                    "fault": "3ph",
                    "faultCase": "max",
                },
            ),
            (
                "maximum-fault",
                "Maximum fault",
                "normal",
                "short_circuit",
                {"fault": "3ph", "faultCase": "max", "contactPartingCycles": 3, "thermalTimeS": 1},
            ),
            (
                "minimum-fault",
                "Minimum fault",
                "normal",
                "short_circuit",
                {"fault": "3ph", "faultCase": "min", "contactPartingCycles": 3, "thermalTimeS": 1},
            ),
        ]
        for cid, cname, sid, study_type, options in cases:
            save_case(
                OUT,
                cid,
                {
                    "scenario_id": sid,
                    "study_type": study_type,
                    "options": options,
                    "pack_id": "pack-iec-global",
                    "pack_version": "1.0.0",
                },
                name=cname,
            )
    finally:
        project_mod._now = orig_now

    _normalize_lf(OUT)
    print(f"Wrote {len(scenarios)} scenarios and {len(cases)} cases to {OUT}")


if __name__ == "__main__":
    main()
