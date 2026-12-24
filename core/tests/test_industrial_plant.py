"""Validation tests for the rebuilt industrial plant example network and project."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import pytest
import yaml

from voltengine.cgm.models import VoltGrid
from voltengine.checks.model_check import check_model
from voltengine.checks.tcc import coordination_report
from voltengine.project.project import load_case, load_scenario
from voltengine.solvers.opendss_lf import run_opendss_load_flow
from voltengine.solvers.reliability import run_reliability
from voltengine.solvers.studies import run_load_flow, run_short_circuit

REPO = Path(__file__).resolve().parents[2]
EXAMPLE_PATH = REPO / "examples" / "industrial_plant.volt.json"
PROJECT_DIR = REPO / "examples" / "industrial_plant.volt"
CATALOG_DIR = REPO / "standards" / "packs" / "pack-iec-global" / "catalog"
RULES_PATH = REPO / "standards" / "packs" / "pack-iec-global" / "rules.yaml"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_catalog(filename: str) -> dict[str, dict]:
    items = json.loads((CATALOG_DIR / filename).read_text(encoding="utf-8"))
    return {item["id"]: item for item in items if "id" in item}


def _load_rules() -> dict:
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def _load_example_grid() -> VoltGrid:
    raw = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
    return VoltGrid.model_validate(raw)


def test_generated_files_match_generator_scripts_and_formatting(tmp_path):
    gen_plant = _load_module("gen_plant", REPO / "scripts" / "generate_industrial_plant.py")
    expected_json = json.dumps(gen_plant.build_industrial_plant(), indent=2, ensure_ascii=False) + "\n"
    actual_bytes = EXAMPLE_PATH.read_bytes()
    assert b"\r\n" not in actual_bytes
    assert actual_bytes.endswith(b"\n")
    assert actual_bytes.decode("utf-8") == expected_json

    # Project folder has no empty "main" scenario, uses LF newlines, and reproduces identically.
    assert not (PROJECT_DIR / "scenarios" / "main.volt.json").exists()
    manifest = json.loads((PROJECT_DIR / "project.json").read_text(encoding="utf-8"))
    assert manifest["active_scenario"] == "normal"
    assert [s["id"] for s in manifest["scenarios"]] == [
        "normal",
        "one-transformer-out",
        "coupler-closed",
    ]

    gen_cases = _load_module("gen_cases", REPO / "scripts" / "generate_industrial_plant_cases.py")
    tmp_proj = tmp_path / "industrial_plant.volt"
    orig_out = gen_cases.OUT
    try:
        gen_cases.OUT = tmp_proj
        gen_cases.main()
    finally:
        gen_cases.OUT = orig_out

    expected_files = sorted(p.relative_to(tmp_proj) for p in tmp_proj.rglob("*") if p.is_file())
    actual_files = sorted(p.relative_to(PROJECT_DIR) for p in PROJECT_DIR.rglob("*") if p.is_file())
    assert actual_files == expected_files
    for rel in actual_files:
        act = (PROJECT_DIR / rel).read_bytes()
        exp = (tmp_proj / rel).read_bytes()
        assert b"\r\n" not in act, f"{rel} has CRLF"
        assert act.endswith(b"\n"), f"{rel} missing trailing newline"
        assert act == exp, f"{rel} differs from generator output"


def test_grid_elements_catalog_refs_and_layout():
    grid = _load_example_grid()
    assert grid.schema_version == "1.1"
    assert 50 <= len(grid.buses) <= 65
    assert "invented" in grid.description.lower()
    assert "typical" in grid.description.lower()
    assert "not manufacturer" in grid.description.lower()

    cables = _load_catalog("cables.json")
    transformers = _load_catalog("transformers.json")
    breakers = _load_catalog("breakers.json")
    inverters = _load_catalog("inverters.json")

    # Zero-sequence, end temperature, and reliability data present
    for ext in grid.external_grids:
        assert ext.x0x_max is not None and ext.r0x0_max is not None
        assert ext.reliability is not None
    for ln in grid.lines:
        assert ln.r0_ohm_per_km is not None
        assert ln.x0_ohm_per_km is not None
        assert ln.c0_nf_per_km is not None
        assert ln.endtemp_degree is not None
        assert ln.reliability is not None
        assert ln.catalog_ref in cables
        cat = cables[ln.catalog_ref]
        assert ln.r_ohm_per_km == pytest.approx(cat["r_ohm_per_km"])
        assert ln.x_ohm_per_km == pytest.approx(cat["x_ohm_per_km"])
        assert ln.c_nf_per_km == pytest.approx(cat["c_nf_per_km"])
        assert ln.max_i_ka == pytest.approx(cat["max_i_ka"])

    for tx in grid.transformers:
        assert tx.vk0_percent is not None and tx.vkr0_percent is not None
        assert tx.reliability is not None
        assert tx.catalog_ref in transformers
        cat = transformers[tx.catalog_ref]
        assert tx.sn_mva == pytest.approx(cat["sn_mva"])
        assert tx.vn_hv_kv == pytest.approx(cat["vn_hv_kv"])
        assert tx.vn_lv_kv == pytest.approx(cat["vn_lv_kv"])
        assert tx.vk_percent == pytest.approx(cat["vk_percent"])
        assert tx.vkr_percent == pytest.approx(cat["vkr_percent"])
        assert tx.vector_group == cat["vector_group"]

    for sw in grid.switches:
        assert sw.kind == "CB"
        assert sw.reliability is not None
        assert sw.catalog_ref in breakers
        cat = breakers[sw.catalog_ref]
        assert sw.rated_breaking_ka == pytest.approx(cat["rated_breaking_ka"])
        assert sw.rated_making_ka == pytest.approx(cat["rated_making_ka"])
        if "rated_current_a" in cat:
            assert sw.rated_current_a == pytest.approx(cat["rated_current_a"])
        else:
            lo, hi = cat["rated_current_range_a"]
            assert lo <= sw.rated_current_a <= hi
        assert sw.name and sw.name != sw.id

    for sg in grid.static_generators:
        assert sg.catalog_ref in inverters
        assert sg.reliability is not None

    # Motors, standby generator, and capacitor sign
    mv_motors = [m for m in grid.motors if (m.vn_kv or 0.0) >= 10.0]
    lv_motors = [m for m in grid.motors if (m.vn_kv or 0.0) < 1.0]
    assert len(mv_motors) >= 4
    assert all(0.5 <= m.pn_mech_mw <= 2.0 for m in mv_motors)
    assert len(lv_motors) >= 20

    assert len(grid.generators) == 1
    standby = grid.generators[0]
    assert standby.in_service is False
    assert standby.xdss_pu is not None and standby.cos_phi is not None

    assert len(grid.shunts) == 2
    assert {sh.bus for sh in grid.shunts} == {"B1_11", "B2_11"}
    assert all(sh.q_mvar < 0 for sh in grid.shunts)

    coup = next(sw for sw in grid.switches if sw.id == "CB_COUP")
    assert coup.closed is False

    # Layout spacing: unique positions, >= 200 px between columns, >= 120 px between rows
    coords: list[tuple[float, float]] = []
    for bus in grid.buses:
        cx = bus.layout.x + (bus.layout.width or 0.0) / 2.0
        coords.append((cx, bus.layout.y))
    for coll in (
        grid.external_grids,
        grid.transformers,
        grid.loads,
        grid.static_generators,
        grid.generators,
        grid.motors,
        grid.shunts,
        grid.switches,
    ):
        for el in coll:
            coords.append((el.layout.x, el.layout.y))

    assert len(coords) == len(set(coords)), "Duplicate layout coordinates found"
    xs = sorted({x for x, _ in coords})
    ys = sorted({y for _, y in coords})
    for x1, x2 in zip(xs, xs[1:]):
        assert x2 - x1 >= 200.0, f"Column spacing {x2 - x1} < 200 px between {x1} and {x2}"
    for y1, y2 in zip(ys, ys[1:]):
        assert y2 - y1 >= 120.0, f"Row spacing {y2 - y1} < 120 px between {y1} and {y2}"


def test_normal_load_flow_ratings_and_voltages():
    grid = _load_example_grid()
    rules = _load_rules()
    lf = run_load_flow(grid, rules=rules)
    assert lf.converged, lf.messages
    assert lf.messages == []
    assert lf.violations == []

    for bus in grid.buses:
        res = lf.buses[bus.id]
        assert math.isfinite(res.vm_pu)
        assert 0.95 <= res.vm_pu <= 1.05, f"{bus.id}: vm_pu={res.vm_pu}"

    for tx in grid.transformers:
        loading = lf.transformers[tx.id].loading_percent
        assert math.isfinite(loading) and loading < 100.0
        assert 40.0 <= loading <= 80.0, f"{tx.id}: loading={loading}"

    for line in grid.lines:
        loading = lf.lines[line.id].loading_percent
        assert math.isfinite(loading) and loading < 85.0, f"{line.id}: loading={loading}"


@pytest.mark.parametrize("fault", ["3ph", "1ph"])
@pytest.mark.parametrize("case", ["max", "min"])
def test_short_circuits_converge_without_missing_data_and_pass_breakers(fault, case):
    grid = _load_example_grid()
    rules = _load_rules()
    sc = run_short_circuit(grid, rules=rules, fault=fault, case=case)
    assert sc.converged, sc.messages
    assert set(sc.short_circuit) == {b.id for b in grid.buses if b.in_service}
    for bid, duty in sc.short_circuit.items():
        assert math.isfinite(duty.ikss_ka) and duty.ikss_ka > 0.0, f"{bid}: ikss={duty.ikss_ka}"
        if fault == "3ph":
            assert duty.ip_ka is not None and math.isfinite(duty.ip_ka)

    for msg in sc.messages:
        low = msg.lower()
        assert "missing" not in low
        assert "not specified" not in low
        assert "requires" not in low
    if fault == "3ph":
        assert sc.messages == []

    # Every breaker passes duty in normal scenario
    assert sc.violations == [], sc.violations


def test_relays_coordination_reliability_and_model_check():
    grid = _load_example_grid()
    rules = _load_rules()

    sc3 = run_short_circuit(grid, rules=rules, fault="3ph", case="max")
    assert sc3.converged
    fault_a_3ph = {bid: d.ikss_ka * 1000.0 for bid, d in sc3.short_circuit.items()}
    report = coordination_report(grid, fault_a_3ph)
    assert len(report["relays"]) >= 6
    assert len(report["pairs"]) >= 4
    assert report["all_pairs_pass"] is True

    # Also verify the 0.4 kV earth-fault relay pair passes under 1ph fault current.
    sc1 = run_short_circuit(grid, rules=rules, fault="1ph", case="max")
    assert sc1.converged
    fault_a_1ph = {bid: d.ikss_ka * 1000.0 for bid, d in sc1.short_circuit.items()}
    report_1ph = coordination_report(grid, fault_a_1ph)
    ef_pair = next(p for p in report_1ph["pairs"] if p["id"] == "PAIR_SUB1_EF_MCC1")
    assert ef_pair["pass"] is True

    # Reliability has zero defaulted elements and zero messages
    rel = run_reliability(grid)
    assert rel["defaulted_elements"] == []
    assert rel["messages"] == []
    assert rel["saifi"] > 0 and rel["saidi"] > 0

    # Model check has zero critical violations and no missing-data warnings on
    # lines, transformers, switches, static_generators, or external_grids.
    mc = check_model(grid)
    assert [v for v in mc if v.severity == "critical"] == []
    unexpected = [
        v
        for v in mc
        if not (
            v.rule == "model_check.missing_catalog_ref"
            and any(col in v.message for col in ("generators", "motors", "shunts"))
        )
    ]
    assert unexpected == []


def test_one_transformer_out_scenario():
    normal_grid = VoltGrid.model_validate(load_scenario(PROJECT_DIR, "normal"))
    out_grid = VoltGrid.model_validate(load_scenario(PROJECT_DIR, "one-transformer-out"))

    t1 = next(t for t in out_grid.transformers if t.id == "T1")
    coup = next(s for s in out_grid.switches if s.id == "CB_COUP")
    assert t1.in_service is False
    assert coup.closed is True

    lf_normal = run_load_flow(normal_grid)
    lf_out = run_load_flow(out_grid)
    assert lf_normal.converged and lf_out.converged
    for bus in out_grid.buses:
        vm = lf_out.buses[bus.id].vm_pu
        assert math.isfinite(vm) and 0.90 <= vm <= 1.10
    assert lf_out.transformers["T2"].loading_percent > lf_normal.transformers["T2"].loading_percent
    assert lf_out.transformers["T2"].loading_percent < 100.0


def test_largest_motor_starting_case():
    grid = VoltGrid.model_validate(load_scenario(PROJECT_DIR, "normal"))
    case = load_case(PROJECT_DIR, "largest-motor-starting")
    opts = case["options"]
    in_service_motors = [m for m in grid.motors if m.in_service]
    assert in_service_motors

    def kva(m) -> float:
        return m.pn_mech_mw * 1000.0 / (m.efficiency_percent / 100.0) / m.cos_phi

    largest = max(in_service_motors, key=kva)
    assert opts["motorId"] == largest.id
    assert opts["targetBusId"] == largest.bus
    assert opts["motorKva"] == pytest.approx(kva(largest), abs=0.2)


def test_opendss_cross_check_supported_elements():
    """Cross-check pandapower against the repo's OpenDSS load-flow helper.

    ``voltengine.solvers.opendss_lf.run_opendss_load_flow`` currently does not
    model:
    - ``Motor`` objects (``grid.motors`` is ignored),
    - ``Switch`` objects (including bus couplers ``CB_COUP``),
    - a second ``ExternalGrid`` (only the first in-service external grid gets
      a ``Vsource``, leaving Section 2 unenergized when called directly).

    We verify that documented gap directly, and compare bus voltage magnitudes
    on Section 1 (supplied by ``grid1``) with Section 1 ``Motor`` objects
    represented as equivalent constant-PQ ``Load`` elements so both solvers
    solve the same supported network elements (lines, transformers, loads,
    static_generators, shunts).
    """
    grid = _load_example_grid()

    # Direct call leaves Section 2 unenergized because only grid1 gets a Vsource.
    direct_dss = run_opendss_load_flow(grid)
    assert direct_dss["converged"] is True
    assert direct_dss["bus_voltages"]["G2_33"]["vm_pu"]["A"] == 0.0
    assert direct_dss["bus_voltages"]["B2_11"]["vm_pu"]["A"] == 0.0

    # Project Section 1 (grid1-fed) with Motor objects mapped to equivalent PQ Loads.
    sec1_buses = {
        b.id
        for b in grid.buses
        if b.id == "G1_33"
        or b.id.startswith(("B1_", "M1_", "M2_"))
        or any(b.id.startswith(f"SUB{k}_") for k in range(1, 6))
    }
    raw = grid.model_dump(mode="json")
    raw["buses"] = [b for b in raw["buses"] if b["id"] in sec1_buses]
    raw["external_grids"] = [e for e in raw["external_grids"] if e["bus"] in sec1_buses]
    raw["lines"] = [
        ln for ln in raw["lines"] if ln["from_bus"] in sec1_buses and ln["to_bus"] in sec1_buses
    ]
    raw["transformers"] = [
        t for t in raw["transformers"] if t["hv_bus"] in sec1_buses and t["lv_bus"] in sec1_buses
    ]
    raw["loads"] = [ld for ld in raw["loads"] if ld["bus"] in sec1_buses]
    raw["static_generators"] = [sg for sg in raw["static_generators"] if sg["bus"] in sec1_buses]
    raw["generators"] = []
    raw["shunts"] = [sh for sh in raw["shunts"] if sh["bus"] in sec1_buses]
    raw["switches"] = [
        sw for sw in raw["switches"] if sw["bus"] in sec1_buses and sw["element_type"] != "bus"
    ]
    raw["relays"] = []
    raw["coordination_pairs"] = []
    for m in raw["motors"]:
        if m["bus"] in sec1_buses:
            p_el = m["pn_mech_mw"] * (m["loading_percent"] / 100.0) / (m["efficiency_percent"] / 100.0)
            q_el = p_el * math.tan(math.acos(m["cos_phi"]))
            raw["loads"].append(
                {"id": f"LD_{m['id']}", "name": m["name"], "bus": m["bus"], "p_mw": p_el, "q_mvar": q_el}
            )
    raw["motors"] = []

    sec1_grid = VoltGrid.model_validate(raw)
    pp_res = run_load_flow(sec1_grid)
    dss_res = run_opendss_load_flow(sec1_grid)
    assert pp_res.converged and dss_res["converged"]

    for bus in sec1_grid.buses:
        vm_pp = pp_res.buses[bus.id].vm_pu
        vm_dss = dss_res["bus_voltages"][bus.id]["vm_pu"]
        for ph in ("A", "B", "C"):
            # Shunt capacitors in opendss_lf omit kv=, which causes a small (~0.0065 pu)
            # reactive difference at 11 kV; both solvers still agree well within 0.01 pu.
            assert abs(vm_dss[ph] - vm_pp) < 0.01, f"{bus.id} ph {ph}: dss={vm_dss[ph]} pp={vm_pp}"
