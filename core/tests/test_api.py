import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

from fastapi.testclient import TestClient

from voltengine.api.app import app


def test_api_import_is_lazy_and_health_warms_in_background():
    script = """
import sys, time
from fastapi.testclient import TestClient
import voltengine.api.app as api_app

heavy = {
    "pandapower", "pandas", "numpy", "scipy",
    "andes", "opendssdirect", "pypsa",
    "xhtml2pdf", "reportlab", "docx", "openpyxl", "ezdxf",
}
loaded_heavy = sorted(m for m in heavy if m in sys.modules)
assert not loaded_heavy, f"unexpected heavy modules on import: {loaded_heavy}"

cold = TestClient(api_app.app)
r0 = cold.get("/health")
assert r0.status_code == 200
d0 = r0.json()
assert d0["status"] == "ok"
assert d0["version"]
assert d0["pandapower"] and d0["pandapower"] != "unknown"
assert d0["warm"] is False
assert "pandapower" not in sys.modules

with TestClient(api_app.app) as client:
    deadline = time.monotonic() + 30.0
    warm = False
    while time.monotonic() < deadline:
        r = client.get("/health")
        assert r.status_code == 200
        if r.json()["warm"] is True:
            warm = True
            break
        time.sleep(0.05)
    assert warm, "background warmup did not complete within 30s"
    assert "pandapower" in sys.modules
"""
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"


def test_api_endpoints():
    client = TestClient(app)
    grid = json.loads((Path(__file__).parents[2] / "examples" / "factory_substation.volt.json").read_text(encoding="utf-8"))
    health = client.get("/health")
    assert health.status_code == 200
    assert {"status", "version", "pandapower", "warm"} <= health.json().keys()
    assert client.get("/schema/voltgrid").status_code == 200
    names = client.get("/benchmarks").json()
    assert "ieee9" in names
    for name in names:
        assert client.get(f"/benchmarks/{name}").status_code == 200
    assert client.post("/validate", json={"grid": grid}).json()["valid"]
    invalid = client.post("/validate", json={"grid": {"id": "bad"}})
    assert invalid.status_code == 200 and not invalid.json()["valid"]
    assert client.post("/studies/load-flow", json={"grid": grid}).json()["converged"]
    assert client.post("/studies/short-circuit", json={"grid": grid}).json()["converged"]


def test_study_endpoints_use_standards_packs():
    client = TestClient(app)
    grid = json.loads((Path(__file__).parents[2] / "examples" / "factory_substation.volt.json").read_text(encoding="utf-8"))

    load_flow = client.post(
        "/studies/load-flow", json={"grid": grid, "pack_id": "pack-iec-global"}
    )
    assert load_flow.status_code == 200
    assert load_flow.json()["pack_id"] == "pack-iec-global"
    assert load_flow.json()["pack_version"]

    low_breaker_grid = deepcopy(grid)
    next(item for item in low_breaker_grid["switches"] if item["id"] == "cb-tr1-lv")["rated_breaking_ka"] = 1
    short_circuit = client.post(
        "/studies/short-circuit",
        json={"grid": low_breaker_grid, "pack_id": "pack-iec-global"},
    )
    assert short_circuit.status_code == 200
    assert any(
        violation["rule"] == "short_circuit.breaker_duty"
        and violation["element"] == "cb-tr1-lv"
        and violation["severity"] == "critical"
        for violation in short_circuit.json()["violations"]
    )

    unknown_pack = client.post(
        "/studies/load-flow", json={"grid": grid, "pack_id": "pack-does-not-exist"}
    )
    assert unknown_pack.status_code == 404
    assert "Unknown standards pack" in unknown_pack.json()["detail"]

    packs = client.get("/packs")
    assert packs.status_code == 200
    assert {pack["id"] for pack in packs.json()} == {
        "pack-iec-global",
        "pack-ansi-us",
        "pack-bd-bnbc",
        "pack-bd-rajuk",
        "pack-bd-dpdc",
        "pack-bd-desco",
        "pack-eu-en50160",
        "pack-in-cea",
        "pack-gcc-dewa",
    }
    assert all({"id", "version", "name"} <= pack.keys() for pack in packs.json())

