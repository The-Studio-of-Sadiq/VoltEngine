from __future__ import annotations

import math

import pytest

from voltengine.solvers.layout import apply_layout, auto_layout
from voltengine.solvers.raw_import import load_raw_file, parse_raw_text

RAW_TEXT = """Minimal test network
Handcrafted PSS/E RAW v36-like case
Case 1
0
101,'HV',11.0,1,0,0,1.02,0,1,1,1,1,1
102,'LV',0.4,2,0,0,0.98,0,1,1,1,1,1
Q
1
102,'LOAD1',1,1,1,25.0,8.0,0,0,0,0,1,1.0,0
Q
3
101,'SWINGGEN',1,0,50.0,10.0,20.0,-20.0,1.02,101,10.0,0,0,0,0.1,1.0,1,0,0,0.95
Q
4
101,102,'L1',0.01,0.02,0.0003,19.0525588,0,0,0,0,1,1,2.0
Q
5
101,102,0,'T1',1,1,1,0,0,1,'TR1',1,1,1.0,2,1.0,3,1.0,4,1.0,'YG',1.0
101,102,0,'T1',1,1,1,0,0,1,'TR1',1,1,1.0,2,1.0,3,1.0,4,1.0,1.05,11.0,0.0
0,0,0,'',0,0,0,0,0,1,'',0,0,0,0,0,0,0,0,0,0,0
0.01,0.05,1.0,0,0,0,0,0,0,0,0,1,'TR1',1
Q
9
999,'FAKE',1
Q
0
"""

SLACK_RAW_TEXT = """Slack generator case
Handcrafted PSS/E RAW
Case 2
0
201,'ONLY',11.0,4,0,0,1.0,0,1,1,1,1,1
Q
3
201,'SLACKGEN',1,0,10.0,2.0,5.0,-5.0,1.01,201,2.0,0,0,0,0.1,1.0,1,0,0,0.9
Q
0
"""

PSSE_STYLE_RAW_TEXT = """@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ
0,  100.00, 36,     0,     1, 60.00
PSS(R)E PROGRAM APPLICATION GUIDE EXAMPLE
BASE CASE INCLUDING SEQUENCE DATA
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
101,'HV',11.0,3,0,0,1.02,0,1,1,1,1,1
102,'LV',0.4,1,0,0,0.98,0,1,1,1,1,1
Q
0 / END OF BUS DATA, BEGIN LOAD DATA
102,'LOAD1',1,1,1,25.0,8.0,0,0,0,0,1,1.0,0
Q
0 / END OF LOAD DATA, BEGIN FIXED SHUNT DATA
102,'1 ',1,0.5,2.0,'SH1'
Q
0 / END OF FIXED SHUNT DATA, BEGIN VOLTAGE DROOP CONTROL DATA
102,1,1.0
Q
0 / END OF VOLTAGE DROOP CONTROL DATA, BEGIN GENERATOR DATA
101,'1 ',258.0,103.0,600.0,-100.0,1.02,101,0,1000.0,0.01,0.3,0,0,1.0,1
Q
0 / END OF GENERATOR DATA, BEGIN BRANCH DATA
101,102,'1 ',0.01,0.02,0.0003,'',19.0525588,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,2.0
Q
0 / END OF BRANCH DATA, BEGIN TRANSFORMER DATA
101,102,0,'1 ',1,1,1,0,0,1,'TR1',1,1,1.0,0,1.0,0,1.0,0,''
0.01,0.05,1.0,0,0,0,0,0,0,0,0
1.0,0,0,1.0
1.0,0,0,1.0
Q
0 / END OF TRANSFORMER DATA, BEGIN AREA DATA
1,'AREA1',0,0,0,0,0,0,0,0
Q
0 / END OF AREA DATA
Q
"""


def test_parse_raw_text_minimal_network():
    grid, info = parse_raw_text(RAW_TEXT)

    assert [bus.id for bus in grid.buses] == ["bus-101", "bus-102"]
    assert [bus.name for bus in grid.buses] == ["HV", "LV"]
    assert [bus.vn_kv for bus in grid.buses] == [11.0, 0.4]

    assert len(grid.transformers) == 1
    trafo = grid.transformers[0]
    assert trafo.hv_bus == "bus-101"
    assert trafo.lv_bus == "bus-102"
    assert trafo.sn_mva == pytest.approx(1.0)
    assert trafo.vk_percent == pytest.approx(5.0)
    assert trafo.vkr_percent == pytest.approx(1.0)
    assert trafo.vector_group == "Dyn11"
    assert trafo.tap_pos == 1
    assert trafo.tap_step_percent == pytest.approx(5.0)

    assert len(grid.loads) == 1
    load = grid.loads[0]
    assert load.bus == "bus-102"
    assert load.p_mw == pytest.approx(0.25)
    assert load.q_mvar == pytest.approx(0.08)
    assert load.in_service is True

    assert len(grid.external_grids) == 1
    ext = grid.external_grids[0]
    assert ext.bus == "bus-101"
    assert ext.vm_pu == pytest.approx(1.02)
    assert ext.s_sc_max_mva == pytest.approx(10.0)
    assert grid.generators == []

    assert len(grid.lines) == 1
    line = grid.lines[0]
    assert line.length_km == pytest.approx(2.0)
    assert line.r_ohm_per_km == pytest.approx(0.00605)
    assert line.x_ohm_per_km == pytest.approx(0.0121)
    assert line.max_i_ka == pytest.approx(1.0)
    expected_c = (0.0003 / 1.21) / (2.0 * math.pi * 50.0) * 1e9 / 2.0
    assert line.c_nf_per_km == pytest.approx(expected_c)

    assert info["skipped_sections"][9] == 1
    assert any("vector group" in warning.lower() for warning in info["warnings"])
    assert any("s_sc_max_mva estimated" in warning for warning in info["warnings"])


def test_parse_raw_text_slack_generator_bus_type():
    grid, _info = parse_raw_text(SLACK_RAW_TEXT)

    assert grid.external_grids == []
    assert len(grid.generators) == 1
    generator = grid.generators[0]
    assert generator.bus == "bus-201"
    assert generator.slack is True
    assert generator.p_mw == pytest.approx(0.1)
    assert generator.sn_mva == pytest.approx(2.0)
    assert generator.vm_pu == pytest.approx(1.01)


def test_parse_raw_text_psse_sequential_style():
    grid, info = parse_raw_text(PSSE_STYLE_RAW_TEXT)

    assert [bus.id for bus in grid.buses] == ["bus-101", "bus-102"]
    assert len(grid.loads) == 1
    assert grid.loads[0].bus == "bus-102"
    assert grid.loads[0].p_mw == pytest.approx(25.0)
    assert len(grid.shunts) == 1
    assert grid.shunts[0].bus == "bus-102"
    assert grid.shunts[0].p_mw == pytest.approx(0.5)
    assert grid.shunts[0].q_mvar == pytest.approx(-2.0)
    assert len(grid.external_grids) == 1
    assert grid.external_grids[0].bus == "bus-101"
    assert grid.generators == []
    assert len(grid.lines) == 1
    assert len(grid.transformers) == 1
    # ANG1 is 0 and VECGRP is blank, so a Dyn11 unit (330 degrees) would not fit the file.
    assert grid.transformers[0].vector_group == "Yy0"
    assert grid.transformers[0].tags == {"vector_group_assumed": "Yy0"}
    assert grid.transformers[0].sn_mva == pytest.approx(1.0)
    assert grid.transformers[0].vk_percent == pytest.approx(5.0990195)
    assert grid.transformers[0].vkr_percent == pytest.approx(1.0)
    assert grid.frequency_hz == 60
    skipped = sum(info["skipped_sections"].values())
    assert skipped >= 2


def test_raw_import_generator_zsorce_and_swing_parallel_sc():
    snippet = """@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ
0,  100.00, 36,     0,     1, 50.00
ZSORCE TEST
SC DATA
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
  1,'SWING', 11.0,3,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  2,'GENBUS',11.0,2,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
Q
0 / END OF BUS DATA, BEGIN LOAD DATA
Q
0 / END OF FIXED SHUNT DATA, BEGIN GENERATOR DATA
  1,'1 ', 10.0, 0.0, 50.0,-50.0,1.0,1,0, 100.0, 0.02, 0.20, 0,0,1.0,1
  1,'2 ', 10.0, 0.0, 50.0,-50.0,1.0,1,0, 100.0, 0.02, 0.20, 0,0,1.0,1
  2,'1 ', 15.0, 0.0, 50.0,-50.0,1.0,2,0,  50.0, 0.015,0.25, 0,0,1.0,1
Q
0 / END OF GENERATOR DATA, BEGIN BRANCH DATA
  1, 2,'1 ',0.01,0.05,0.0,'L1',50.0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,1.0
Q
0 / END OF BRANCH DATA, BEGIN TRANSFORMER DATA
Q
"""
    grid, info = parse_raw_text(snippet)
    assert len(grid.external_grids) == 1
    ext = grid.external_grids[0]
    # Two identical parallel 100 MVA machines with Z = 0.02 + j0.20 -> combined Ssc = 2 * 100 / |Z|, rx = 0.02/0.20 = 0.1
    expected_ssc = 2.0 * 100.0 / math.hypot(0.02, 0.20)
    assert ext.s_sc_max_mva == pytest.approx(expected_ssc)
    assert ext.s_sc_min_mva == pytest.approx(expected_ssc)
    assert ext.rx_max == pytest.approx(0.1)
    assert ext.rx_min == pytest.approx(0.1)

    assert len(grid.generators) == 1
    gen = grid.generators[0]
    assert gen.xdss_pu == pytest.approx(0.25)
    assert gen.rdss_ohm == pytest.approx(0.015 * (11.0 ** 2) / 50.0)
    assert gen.cos_phi == pytest.approx(0.85)
    assert any("cos_phi not in RAW" in w for w in info["warnings"])

    from voltengine.solvers.studies import run_short_circuit

    sc = run_short_circuit(grid, fault="3ph", case="max")
    assert sc.converged, sc.messages
    assert sc.short_circuit["bus-1"].ikss_ka > 0
    assert sc.short_circuit["bus-2"].ikss_ka > 0


def test_raw_import_three_winding_consumes_five_lines_no_desync():
    snippet = """@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ
0,  100.00, 36,     0,     1, 50.00
3W SKIP TEST
LINE SYNC CHECK
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
  1,'HV', 110.0,3,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  2,'MV',  30.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  3,'LV',  10.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  4,'LV2', 10.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
Q
0 / END OF BUS DATA, BEGIN GENERATOR DATA
  1,'1 ', 0.0, 0.0, 50.0,-50.0,1.0,1,0, 100.0, 0.01, 0.20, 0,0,1.0,1
Q
0 / END OF GENERATOR DATA, BEGIN TRANSFORMER DATA
  1, 2, 3,'T3', 1, 2, 1, 0, 0, 2,'THREEW',1,1,1.0,0,1.0,0,1.0,0,''
  0.002, 0.10, 100.0, 0.002, 0.05, 50.0, 0.002, 0.08, 50.0, 1.0, 0.0
  1.0, 0.0, 0.0, 100.0
  1.0, 0.0, 0.0,  50.0
  1.0, 0.0,-150.0, 50.0
  2, 4, 0,'T2', 1, 2, 1, 0, 0, 2,'TWOW',1,1,1.0,0,1.0,0,1.0,0,''
  0.005, 0.08, 50.0
  1.0, 0.0, 0.0, 50.0
  1.0, 0.0
Q
"""
    grid, info = parse_raw_text(snippet)
    assert len(grid.transformers) == 1
    trafo = grid.transformers[0]
    assert trafo.hv_bus == "bus-2"
    assert trafo.lv_bus == "bus-4"
    assert trafo.sn_mva == pytest.approx(50.0)
    # The five-line three-winding record is read (CZ=2: pu on each pair's SBASE;
    # Sn from RATE1 100/50/50 MVA) and the next record still parses.
    assert len(grid.transformers3w) == 1
    t3 = grid.transformers3w[0]
    assert (t3.hv_bus, t3.mv_bus, t3.lv_bus) == ("bus-1", "bus-2", "bus-3")
    assert (t3.sn_hv_mva, t3.sn_mv_mva, t3.sn_lv_mva) == pytest.approx((100.0, 50.0, 50.0))
    # pair 1-2: |0.002+j0.10| on SBASE 100, restated on min(100, 50) = 50 MVA
    assert t3.vk_hv_percent == pytest.approx(math.hypot(0.002, 0.10) * 50 / 100 * 100)
    assert t3.vkr_hv_percent == pytest.approx(0.002 * 50 / 100 * 100)
    assert t3.vk_mv_percent == pytest.approx(math.hypot(0.002, 0.05) * 100)   # SBASE 50 = min(50, 50)
    assert t3.vk_lv_percent == pytest.approx(math.hypot(0.002, 0.08) * 100)   # pair 3-1, SBASE 50
    assert t3.shift_lv_degree == pytest.approx(150.0)  # ANG3 = -150
    assert not any("unknown bus" in w for w in info["warnings"])


def test_load_raw_file(tmp_path):
    path = tmp_path / "mini.raw"
    path.write_text(RAW_TEXT, encoding="utf-8")

    grid, info = load_raw_file(path)

    assert grid.id == "mini"
    assert len(grid.buses) == 2
    assert info["skipped_sections"][9] == 1


def test_auto_layout_is_complete_deterministic_and_ranked():
    grid, _info = parse_raw_text(RAW_TEXT)

    first = auto_layout(grid)
    second = auto_layout(grid)

    assert first == second
    assert set(first) == {element.id for element in grid.all_elements()}
    assert first["bus-101"]["x"] == pytest.approx(100.0)
    assert first["bus-102"]["x"] == pytest.approx(360.0)
    assert first["bus-101"]["x"] < first["bus-102"]["x"]
    assert first["bus-101"]["y"] == pytest.approx(100.0)
    assert first["bus-102"]["y"] == pytest.approx(100.0)

    load = grid.loads[0]
    assert first[load.id]["x"] == pytest.approx(450.0)
    assert first[load.id]["y"] == pytest.approx(100.0)


def test_apply_layout_sets_node_and_edge_coordinates():
    grid, _info = parse_raw_text(RAW_TEXT)
    layout = auto_layout(grid)

    result = apply_layout(grid, layout)

    assert result is grid
    bus_hv = grid.buses[0]
    assert bus_hv.layout.x == pytest.approx(100.0)
    assert bus_hv.layout.y == pytest.approx(100.0)
    trafo = grid.transformers[0]
    assert trafo.layout.x == pytest.approx(layout[trafo.id]["x"])
    assert trafo.layout.y == pytest.approx(layout[trafo.id]["y"])
    line = grid.lines[0]
    assert len(line.layout.waypoints) == 1
    assert line.layout.waypoints[0].x == pytest.approx(layout[line.id]["x"])
    assert line.layout.waypoints[0].y == pytest.approx(layout[line.id]["y"])
    assert grid.loads[0].layout.x == pytest.approx(450.0)


def test_raw_import_two_winding_negative_shift_normalised_converges_in_3w_loop():
    """Fault 8: 2W ANG1=-30 normalises to 330 deg (% 360) like 3W so loops converge."""
    from voltengine.checks.model_check import check_model
    from voltengine.solvers.studies import run_load_flow

    snippet = """@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ
0,  100.00, 36,     0,     1, 50.00
2W+3W LOOP SHIFT TEST
SHIFT NORM
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
  1,'HV', 110.0,3,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  2,'MV',  33.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  3,'LV',  11.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
Q
0 / END OF BUS DATA, BEGIN LOAD DATA
  3,'1 ',1,1,1, 10.0, 2.0,0,0,0,0,1,1.0,0
Q
0 / END OF LOAD DATA, BEGIN GENERATOR DATA
  1,'1 ', 0.0, 0.0, 50.0,-50.0,1.0,1,0, 100.0, 0.01, 0.20, 0,0,1.0,1
Q
0 / END OF GENERATOR DATA, BEGIN TRANSFORMER DATA
  1, 3, 0,'T2', 1, 2, 1, 0, 0, 2,'TWOW',1,1,1.0,0,1.0,0,1.0,0,''
  0.005, 0.08, 20.0
  1.0, 0.0, -30.0, 20.0
  1.0, 0.0,   0.0
  1, 2, 3,'T3', 1, 2, 1, 0, 0, 2,'THREEW',1,1,1.0,0,1.0,0,1.0,0,''
  0.004, 0.10, 25.0, 0.003, 0.08, 20.0, 0.004, 0.10, 20.0, 1.0, 0.0
  1.0, 0.0,   0.0, 40.0
  1.0, 0.0,   0.0, 25.0
  1.0, 0.0,  30.0, 20.0
Q
"""
    # Wait: in 3W, shift_lv_degree = (ANG1 - ANG3) % 360 = (0 - (-330)) or (0 - 30) = 330.0
    grid, _info = parse_raw_text(snippet)
    assert grid.transformers[0].shift_degree == pytest.approx(330.0)
    assert grid.transformers3w[0].shift_lv_degree == pytest.approx(330.0)

    lf = run_load_flow(grid)
    assert lf.converged, lf.messages
    # Equivalent grid where 2W explicitly starts at 330.0 gives identical bus voltages
    equiv = grid.model_copy(deep=True)
    equiv.transformers[0].shift_degree = 330.0
    lf_equiv = run_load_flow(equiv)
    assert lf_equiv.converged
    for bid in ("bus-1", "bus-2", "bus-3"):
        assert lf.buses[bid].vm_pu == pytest.approx(lf_equiv.buses[bid].vm_pu, abs=1e-6)

    # Vector-group recognition / check_model works for negative angles too
    neg_grid = grid.model_copy(deep=True)
    neg_grid.transformers[0].shift_degree = -30.0
    vg_violations = [v for v in check_model(neg_grid) if v.rule == "model_check.transformer_vector_group"]
    assert vg_violations == []


@pytest.mark.parametrize(
    ("angle", "name", "group", "assumed"),
    [
        (0, "", "Yy0", True),
        (30, "", "Dyn1", True),
        (-30, "", "Dyn11", True),
        (0, "YNyn0", "YNyn0", False),
        (0, "YNa0", "YNyn0", False),
        (30, "Ynd1", "YNd1", False),
        (30, "YNd", "YNd1", False),
        (0, "YNd", "YNd", False),  # no clock in the file, and the shift does not fit one
        (0, "DYN11", "Dyn11", False),
        (0, "Dyn12", "Yy0", True),
        (0, "UNIT 3", "Yy0", True),
    ],
)
def test_vector_group_of_a_sequential_file_is_read_or_marked_as_assumed(angle, name, group, assumed):
    text = PSSE_STYLE_RAW_TEXT.replace("1.0,0,1.0,0,1.0,0,''", f"1.0,0,1.0,0,1.0,0,1.0,'{name}'", 1)
    text = text.replace("\n1.0,0,0,1.0\n", f"\n1.0,0,{angle},1.0\n", 1)
    grid, info = parse_raw_text(text)
    unit = grid.transformers[0]
    assert (unit.vector_group, unit.shift_degree) == (group, angle % 360)
    assert unit.tags == ({"vector_group_assumed": group} if assumed else {})
    assert sum("vector group" in w for w in info["warnings"]) == assumed


def test_capital_group_name_is_not_trusted_when_the_record_starts_at_the_lv_bus():
    from voltengine.solvers.raw_import import _named_vector_group

    assert _named_vector_group("YND1", 30.0, True) == "YNd1"
    assert _named_vector_group("YND1", 30.0, False) is None
    assert _named_vector_group("YNd1", 30.0, False) == "YNd1"


def test_legacy_layout_marks_the_group_it_could_not_read():
    assert parse_raw_text(RAW_TEXT)[0].transformers[0].tags == {"vector_group_assumed": "Dyn11"}


@pytest.mark.parametrize(
    ("name", "at_hv", "at_lv"),
    [
        ("DYn11", "Dyn11", None),
        ("YnD1", "YNd1", None),
        ("YNYn0", "YNyn0", "YNyn0"),
        ("YNYN0", "YNyn0", "YNyn0"),  # both windings alike, so the order does not matter
        ("DD2", "Dd2", None),  # seen from the other side the clock is ten
        ("ynD1", None, None),
    ],
)
def test_other_spellings_of_a_group_name(name, at_hv, at_lv):
    from voltengine.solvers.raw_import import _named_vector_group

    assert _named_vector_group(name, 0.0, True) == at_hv
    assert _named_vector_group(name, 0.0, False) == at_lv


@pytest.mark.parametrize(("name", "group", "shift"), [("YND1", "YNd1", 30.0), ("YNd11", "YNd11", 330.0), ("YY6", "Yy6", 180.0)])
def test_legacy_layout_uses_a_group_name_it_can_read(name, group, shift):
    grid, info = parse_raw_text(RAW_TEXT.replace("'YG'", f"'{name}'"))
    unit = grid.transformers[0]
    assert (unit.vector_group, unit.shift_degree, unit.tags) == (group, shift, {})
    assert not any("vector group" in w for w in info["warnings"])


def test_raw_import_generator_pt_limits_and_revisions():
    def _gen_raw(rev: str, gen_lines: list[str]) -> str:
        header = f"0, 100.00, {rev}, 0, 1, 50.00" if rev else "0, 100.00"
        return (
            "@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ\n"
            + header
            + "\nPT TEST\nCASE\n"
            "0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA\n"
            "  1,'SW', 11.0,3,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9\n"
            "  2,'G',  11.0,2,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9\n"
            "Q\n0 / END OF BUS DATA, BEGIN GENERATOR DATA\n"
            + "\n".join(gen_lines)
            + "\nQ\n0 / END OF GENERATOR DATA\nQ\n"
        )

    # REV=36: PT kept, PT==MBASE -> None, placeholder 9999 -> None, PG>PT>0 -> kept+warn, PG>PT<=0 -> None+warn.
    lines = [
        "  2,'1 ', 10.0, 0.0, 5.0,-5.0,1.0,2,0, 20.0, 0.01,0.2,0,0,1.0,1, 100.0, 15.0",
        "  2,'2 ', 10.0, 0.0, 5.0,-5.0,1.0,2,0, 20.0, 0.01,0.2,0,0,1.0,1, 100.0, 20.0",
        "  2,'3 ', 10.0, 0.0, 5.0,-5.0,1.0,2,0, 20.0, 0.01,0.2,0,0,1.0,1, 100.0, 9999.0",
        "  2,'4 ', 12.0, 0.0, 5.0,-5.0,1.0,2,0, 20.0, 0.01,0.2,0,0,1.0,1, 100.0, 8.0",
        "  2,'5 ',  5.0, 0.0, 5.0,-5.0,1.0,2,0, 20.0, 0.01,0.2,0,0,1.0,1, 100.0, 0.0",
        "  2,'6 ',  0.0, 0.0, 5.0,-5.0,1.0,2,0, 20.0, 0.01,0.2,0,0,1.0,1, 100.0, 0.0",
    ]
    grid36, info36 = parse_raw_text(_gen_raw("36", lines))
    assert [g.max_p_mw for g in grid36.generators] == [15.0, None, None, 8.0, None, 0.0]
    assert any("above its limit PT of 8 MW; both kept as in the file" in w for w in info36["warnings"])
    assert any("above its limit PT of 0 MW; PT is not used" in w for w in info36["warnings"])

    # REV=34 (< 35): PT must not be read.
    grid34, _ = parse_raw_text(_gen_raw("34", [lines[0]]))
    assert grid34.generators[0].max_p_mw is None

    # REV omitted: PT is read.
    grid_no_rev, _ = parse_raw_text(_gen_raw("", [lines[0]]))
    assert grid_no_rev.generators[0].max_p_mw == 15.0


@pytest.mark.parametrize(
    ("vecgrp", "ang2", "ang3", "expected_group", "assumed", "warn_substr"),
    [
        ("YNyn0d5", 0.0, -150.0, "YNyn0d5", False, None),
        ("YNd1d1", -30.0, -30.0, "YNd1d1", False, None),
        ("Yyd0", 0.0, 0.0, "Yyd0", False, None),
        ("YNynyn0", 0.0, 0.0, "YNynyn0", False, None),
        ("YNynd", 0.0, -150.0, "YNyn0d5", False, None),
        ("YNynd", -30.0, 0.0, "YNynd", False, None),  # parity does not fit, so clocks left out
        ("YNyn0d12", 0.0, -150.0, "Yy0d5", True, "vector group unknown ('YNyn0d12')"),
        ("BAD3W", 0.0, -150.0, "Yy0d5", True, "vector group unknown ('BAD3W')"),
        ("", 0.0, -150.0, "Yy0d5", True, "gives no vector group for these transformers"),
    ],
)
def test_raw_import_three_winding_vector_group(vecgrp, ang2, ang3, expected_group, assumed, warn_substr):
    snippet = f"""@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ
0,  100.00, 36,     0,     1, 50.00
3W VG TEST
CASE
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
  1,'HV', 110.0,3,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  2,'MV',  30.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  3,'LV',  10.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
Q
0 / END OF BUS DATA, BEGIN TRANSFORMER DATA
  1, 2, 3,'T3', 1, 2, 1, 0, 0, 2,'THREEW',1,1,1.0,0,1.0,0,1.0,0,1.0,'{vecgrp}'
  0.002, 0.10, 100.0, 0.002, 0.05, 50.0, 0.002, 0.08, 50.0, 1.0, 0.0
  1.0, 0.0,   0.0, 100.0
  1.0, 0.0,{ang2:6.1f},  50.0
  1.0, 0.0,{ang3:6.1f},  50.0
Q
"""
    grid, info = parse_raw_text(snippet)
    t3 = grid.transformers3w[0]
    assert t3.vector_group == expected_group
    assert t3.tags == ({"vector_group_assumed": expected_group} if assumed else {})
    if warn_substr:
        assert any(warn_substr in w for w in info["warnings"])
    else:
        assert not any("vector group" in w for w in info["warnings"])


def test_raw_import_assumed_group_warning_combines_2w_and_3w():
    snippet = """@!IC,SBASE,REV,XFRRAT,NXFRAT,BASFRQ
0,  100.00, 36,     0,     1, 50.00
2W+3W ASSUMED
CASE
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
  1,'HV', 110.0,3,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  2,'MV',  30.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  3,'LV',  10.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  4,'LV2', 10.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
Q
0 / END OF BUS DATA, BEGIN TRANSFORMER DATA
  1, 2, 3,'T3', 1, 2, 1, 0, 0, 2,'T3_UNIT',1,1,1.0,0,1.0,0,1.0,0,''
  0.002, 0.10, 100.0, 0.002, 0.05, 50.0, 0.002, 0.08, 50.0, 1.0, 0.0
  1.0, 0.0,   0.0, 100.0
  1.0, 0.0,   0.0,  50.0
  1.0, 0.0,-150.0,  50.0
  2, 4, 0,'T2', 1, 2, 1, 0, 0, 2,'T2_UNIT',1,1,1.0,0,1.0,0,1.0,0,''
  0.005, 0.08, 50.0
  1.0, 0.0, 0.0, 50.0
  1.0, 0.0
Q
"""
    _grid, info = parse_raw_text(snippet)
    assumed_warnings = [w for w in info["warnings"] if "gives no vector group" in w]
    assert len(assumed_warnings) == 1
    assert "T2_UNIT" in assumed_warnings[0] and "T3_UNIT" in assumed_warnings[0]


@pytest.mark.parametrize(
    ("vecgrp", "expected_group", "assumed"),
    [
        # The windings are 10 kV, 110 kV, 30 kV. The name starts with the 110 kV winding.
        ("YNyn0d11", "Dyn1yn1", False),
        ("YNynd11", "Dyn1yn1", False),
        ("YNyn0yn0", "YNyn0yn0", False),
        ("YNYN0D11", "Yd1d1", True),  # capitals do not say which side is which
    ],
)
def test_raw_import_reads_a_three_winding_group_by_voltage(vecgrp, expected_group, assumed):
    raw = f"""0,  100.00, 36,     0,     1, 50.00
T
C
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
  1,'LV',  10.0,3,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  2,'HV', 110.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
  3,'MV',  30.0,1,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
Q
0 / END OF BUS DATA, BEGIN TRANSFORMER DATA
  1, 2, 3,'T3', 1, 2, 1, 0, 0, 2,'THREEW',1,1,1.0,0,1.0,0,1.0,0,1.0,'{vecgrp}'
  0.002, 0.10, 50.0, 0.002, 0.05, 100.0, 0.002, 0.08, 50.0, 1.0, 0.0
  1.0, 0.0, 30.0,  50.0
  1.0, 0.0,  0.0, 100.0
  1.0, 0.0,  0.0,  50.0
Q
"""
    grid, _ = parse_raw_text(raw)
    t3 = grid.transformers3w[0]
    assert (t3.hv_bus, t3.vn_hv_kv) == ("bus-1", 10.0)
    assert (t3.shift_mv_degree, t3.shift_lv_degree) == (30.0, 30.0)
    assert t3.vector_group == expected_group
    assert t3.tags == ({"vector_group_assumed": expected_group} if assumed else {})


def test_raw_header_with_a_base_power_ending_in_a_point_is_read():
    raw = """0, 100., 34, 0, 1, 60.
T
C
0 / END OF SYSTEM-WIDE DATA, BEGIN BUS DATA
  2,'G',  11.0,2,1,1,1,1.0,0.0,1.1,0.9,1.1,0.9
Q
0 / END OF BUS DATA, BEGIN GENERATOR DATA
  2,'1 ', 10.0, 0.0, 5.0,-5.0,1.0,2,0, 20.0, 0.01,0.2,0,0,1.0,1, 100.0, 15.0
Q
"""
    grid, _ = parse_raw_text(raw)
    assert grid.frequency_hz == 60
    assert grid.generators[0].max_p_mw is None  # revision 34: field 17 is not PT
