"""V1/V4: PSS(R)E oracle golden — VoltEngine LF on PSS(R)E-exported savnw.raw.

The fixture is the RAW v36 export of PSS(E)'s example savnw case (produced by
tools/psse_oracle/psse_run.py under PSS(R)E 36.7.1). Golden bus voltages and
slack-aligned angles are PSS(R)E's own solved values; the live oracle
comparison (tools/psse_oracle/compare.py) measured worst |dV| = 2.7e-6 p.u.
and worst |dAngle| = 4.8e-5 deg. This test keeps that parity regression-free
without needing PSS(R)E installed.
"""

import json
from pathlib import Path

from voltengine.solvers.raw_import import load_raw_file
from voltengine.solvers.studies import run_load_flow
from voltengine.validation.cases import get_case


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
