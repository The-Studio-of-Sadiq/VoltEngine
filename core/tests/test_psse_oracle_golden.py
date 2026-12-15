"""V1: PSS(R)E oracle golden — VoltEngine LF on PSS(R)E-exported savnw.raw
and on VoltEngine-exported ieee14 RAW.

The savnw fixture is the RAW v36 export of PSS(E)'s example savnw case
(produced by tools/psse_oracle/psse_run.py under PSS(R)E 36.7.1). Golden bus
voltages and slack-aligned angles are PSS(R)E's own solved values; the live
oracle comparison (tools/psse_oracle/compare.py) measured worst |dV| =
2.7e-6 p.u. and worst |dAngle| = 4.8e-5 deg. Branch-flow goldens
(tools/psse_oracle/evidence/*-psse-flows.json) were captured with
psse_run.py --flows (aflowint FROMNUMBER/TONUMBER + aflowreal O_P/O_Q;
PSS/E lists each branch in both directions, forward entries compare
directly): savnw worst |dP| 0.0003 MW / |dQ| 0.006 Mvar over 34 branches,
ieee14 worst |dP| 0.053 MW / |dQ| 0.012 Mvar over 20 branches. These tests
keep that parity regression-free without needing PSS(R)E installed.
"""

import json
from pathlib import Path

from voltengine.benchmarks import load_benchmark
from voltengine.solvers.raw_import import load_raw_file
from voltengine.solvers.raw_export import _bus_numbers
from voltengine.solvers.studies import run_load_flow
from voltengine.validation.cases import get_case

EVIDENCE = Path(__file__).resolve().parents[2] / "tools" / "psse_oracle" / "evidence"


def test_savnw_matches_psse_golden():
    fixture = Path(__file__).parent / "fixtures" / "savnw.raw"
    ref_path = get_case("savnw_lf").reference_file
    assert ref_path is not None and ref_path.is_file()
    golden = json.loads(ref_path.read_text(encoding="utf-8"))["buses"]

    grid, _info = load_raw_file(fixture)
    assert len(grid.buses) == 23
    results = run_load_flow(grid)
    assert results.converged, results.messages
    slack_angle = results.buses["bus-3011"].va_degree
    for bus_id, ref in golden.items():
        got = results.buses[bus_id]
        assert abs(got.vm_pu - ref["vm_pu"]) < 1e-3, bus_id
        assert abs((got.va_degree - slack_angle) - ref["va_degree"]) < 0.05, bus_id


def _num(bus_id: str) -> int:
    return int(str(bus_id).rsplit("-", 1)[-1])


def test_savnw_branch_flows_match_psse_golden():
    fixture = Path(__file__).parent / "fixtures" / "savnw.raw"
    flows = json.loads((EVIDENCE / "savnw-psse-flows.json").read_text(encoding="utf-8"))["branch_flows"]

    grid, _info = load_raw_file(fixture)
    results = run_load_flow(grid)
    assert results.converged, results.messages

    ve = {}
    for ln in grid.lines:
        r = results.lines[ln.id]
        ve[(_num(ln.from_bus), _num(ln.to_bus), ln.id.rsplit("-", 1)[-1])] = (r.p_from_mw, r.q_from_mvar)
    for tr in grid.transformers:
        r = results.transformers[tr.id]
        ve[(_num(tr.hv_bus), _num(tr.lv_bus), tr.id.rsplit("-", 1)[-1])] = (r.p_from_mw, r.q_from_mvar)

    matched = 0
    for fl in flows:
        key = (fl["from_number"], fl["to_number"], fl["ckt"])
        if key not in ve:
            continue  # PSS/E reverse-direction duplicate; forward entry compares below
        p, q = ve[key]
        assert abs(p - fl["p_from_mw"]) < 0.01, key
        assert abs(q - fl["q_from_mvar"]) < 0.05, key
        matched += 1
    assert matched == 34


def test_ieee14_matches_psse_golden_buses_and_flows():
    ref_path = get_case("ieee14_psse_lf").reference_file
    assert ref_path is not None and ref_path.is_file()
    golden = json.loads(ref_path.read_text(encoding="utf-8"))["buses"]
    flows = json.loads((EVIDENCE / "ieee14-psse-flows.json").read_text(encoding="utf-8"))["branch_flows"]

    grid = load_benchmark("ieee14")
    results = run_load_flow(grid)
    assert results.converged, results.messages
    slack_angle = results.buses["bus-0"].va_degree
    for bus_id, ref in golden.items():
        got = results.buses[bus_id]
        assert abs(got.vm_pu - ref["vm_pu"]) < 1e-3, bus_id
        assert abs((got.va_degree - slack_angle) - ref["va_degree"]) < 0.05, bus_id

    num2id = {v: k for k, v in _bus_numbers(grid).items()}
    by_pair: dict[frozenset, list] = {}
    for ln in grid.lines:
        by_pair.setdefault(frozenset((ln.from_bus, ln.to_bus)), []).append((ln.from_bus, results.lines[ln.id]))
    for tr in grid.transformers:
        by_pair.setdefault(frozenset((tr.hv_bus, tr.lv_bus)), []).append((tr.hv_bus, results.transformers[tr.id]))

    matched = 0
    for fl in flows:
        f, t = num2id[fl["from_number"]], num2id[fl["to_number"]]
        hit = next((r for ef, r in by_pair.get(frozenset((f, t)), []) if ef == f), None)
        if hit is None:
            continue  # PSS/E reverse-direction duplicate
        assert abs(hit.p_from_mw - fl["p_from_mw"]) < 0.15, (f, t, fl["ckt"])
        assert abs(hit.q_from_mvar - fl["q_from_mvar"]) < 0.05, (f, t, fl["ckt"])
        matched += 1
    assert matched == 20
