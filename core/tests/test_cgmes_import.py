import pytest
from pathlib import Path
from voltengine.solvers.cgmes_import import parse_cgmes_file, parse_cgmes_text
from voltengine.cgm.models import VoltGrid
from voltengine.solvers.studies import run_load_flow

FIXTURE = Path(__file__).parent / "fixtures" / "minimal.cim.xml"

def test_import_fixture():
    grid, report = parse_cgmes_file(FIXTURE)
    assert isinstance(grid, VoltGrid)
    assert len(grid.buses) == 3
    vns = sorted(b.vn_kv for b in grid.buses)
    assert 11.0 in vns and 0.4 in vns
    assert len(grid.transformers) == 1
    t = grid.transformers[0]
    assert abs(t.vk_percent - 5.0) < 0.5
    assert abs(t.vkr_percent - 1.0) < 0.5
    assert t.sn_mva == 1.0
    assert len(grid.lines) == 1
    ln = grid.lines[0]
    assert abs(ln.r_ohm_per_km - 0.2) < 1e-6
    assert abs(ln.x_ohm_per_km - 0.3) < 1e-6
    assert ln.length_km == 2.0
    assert len(grid.loads) == 1
    assert abs(grid.loads[0].p_mw - 0.1) < 1e-6
    assert abs(grid.loads[0].q_mvar - 0.03) < 1e-6
    assert len(grid.external_grids) == 1
    assert len(grid.generators) == 1
    assert abs(grid.generators[0].p_mw - 0.5) < 1e-6
    # load flow
    res = run_load_flow(grid)
    assert res.converged is True

def test_malformed():
    with pytest.raises(ValueError):
        parse_cgmes_text("<not xml")

def test_duplicate_ids():
    text = FIXTURE.read_text()
    # inject duplicate bus by duplicating topological node id? Instead test unique handling via two same node refs not present; basic sanity
    grid, report = parse_cgmes_text(text)
    ids = [b.id for b in grid.buses]
    assert len(ids) == len(set(ids))

def _three_winding_cim() -> str:
    """Fixture plus a 3rd bus (33 kV) and a 110/33/11 kV three-winding transformer."""
    text = FIXTURE.read_text()
    extra = """
  <cim:BaseVoltage rdf:ID="_bv110"><cim:BaseVoltage.nominalVoltage>110</cim:BaseVoltage.nominalVoltage></cim:BaseVoltage>
  <cim:BaseVoltage rdf:ID="_bv33"><cim:BaseVoltage.nominalVoltage>33</cim:BaseVoltage.nominalVoltage></cim:BaseVoltage>
  <cim:TopologicalNode rdf:ID="_bus110"><cim:IdentifiedObject.name>HV110</cim:IdentifiedObject.name><cim:TopologicalNode.BaseVoltage rdf:resource="#_bv110"/></cim:TopologicalNode>
  <cim:TopologicalNode rdf:ID="_bus33"><cim:IdentifiedObject.name>MV33</cim:IdentifiedObject.name><cim:TopologicalNode.BaseVoltage rdf:resource="#_bv33"/></cim:TopologicalNode>
  <cim:PowerTransformer rdf:ID="_t3"><cim:IdentifiedObject.name>T3W</cim:IdentifiedObject.name></cim:PowerTransformer>
  <cim:Terminal rdf:ID="_t3a"><cim:Terminal.ConductingEquipment rdf:resource="#_t3"/><cim:Terminal.TopologicalNode rdf:resource="#_bus110"/></cim:Terminal>
  <cim:Terminal rdf:ID="_t3b"><cim:Terminal.ConductingEquipment rdf:resource="#_t3"/><cim:Terminal.TopologicalNode rdf:resource="#_bus33"/></cim:Terminal>
  <cim:Terminal rdf:ID="_t3c"><cim:Terminal.ConductingEquipment rdf:resource="#_t3"/><cim:Terminal.TopologicalNode rdf:resource="#_bus1"/></cim:Terminal>
  <cim:PowerTransformerEnd rdf:ID="_t3e1"><cim:PowerTransformerEnd.endNumber>1</cim:PowerTransformerEnd.endNumber><cim:PowerTransformerEnd.PowerTransformer rdf:resource="#_t3"/><cim:PowerTransformerEnd.Terminal rdf:resource="#_t3a"/><cim:PowerTransformerEnd.ratedU>110</cim:PowerTransformerEnd.ratedU><cim:PowerTransformerEnd.ratedS>40</cim:PowerTransformerEnd.ratedS><cim:PowerTransformerEnd.r>0.5</cim:PowerTransformerEnd.r><cim:PowerTransformerEnd.x>20</cim:PowerTransformerEnd.x></cim:PowerTransformerEnd>
  <cim:PowerTransformerEnd rdf:ID="_t3e2"><cim:PowerTransformerEnd.endNumber>2</cim:PowerTransformerEnd.endNumber><cim:PowerTransformerEnd.PowerTransformer rdf:resource="#_t3"/><cim:PowerTransformerEnd.Terminal rdf:resource="#_t3b"/><cim:PowerTransformerEnd.ratedU>33</cim:PowerTransformerEnd.ratedU><cim:PowerTransformerEnd.ratedS>25</cim:PowerTransformerEnd.ratedS><cim:PowerTransformerEnd.r>0.05</cim:PowerTransformerEnd.r><cim:PowerTransformerEnd.x>1</cim:PowerTransformerEnd.x></cim:PowerTransformerEnd>
  <cim:PowerTransformerEnd rdf:ID="_t3e3"><cim:PowerTransformerEnd.endNumber>3</cim:PowerTransformerEnd.endNumber><cim:PowerTransformerEnd.PowerTransformer rdf:resource="#_t3"/><cim:PowerTransformerEnd.Terminal rdf:resource="#_t3c"/><cim:PowerTransformerEnd.ratedU>11</cim:PowerTransformerEnd.ratedU><cim:PowerTransformerEnd.ratedS>15</cim:PowerTransformerEnd.ratedS><cim:PowerTransformerEnd.r>0.01</cim:PowerTransformerEnd.r><cim:PowerTransformerEnd.x>0.4</cim:PowerTransformerEnd.x></cim:PowerTransformerEnd>
"""
    return text.replace("</rdf:RDF>", extra + "</rdf:RDF>")


def test_three_winding_transformer_end_impedances_referred_per_end():
    import math

    grid, _report = parse_cgmes_text(_three_winding_cim())
    assert len(grid.transformers3w) == 1
    t3 = grid.transformers3w[0]
    assert (t3.hv_bus, t3.mv_bus, t3.lv_bus) == ("bus-_bus110", "bus-_bus33", "bus-_bus1")
    assert (t3.vn_hv_kv, t3.vn_mv_kv, t3.vn_lv_kv) == pytest.approx((110, 33, 11))
    assert (t3.sn_hv_mva, t3.sn_mv_mva, t3.sn_lv_mva) == pytest.approx((40, 25, 15))
    z = lambda r, x, u: complex(r, x) / (u * u)  # noqa: E731  per unit per MVA
    zh, zm, zl = z(0.5, 20, 110), z(0.05, 1, 33), z(0.01, 0.4, 11)
    assert t3.vk_hv_percent == pytest.approx(abs(zh + zm) * 25 * 100)
    assert t3.vkr_hv_percent == pytest.approx((zh + zm).real * 25 * 100)
    assert t3.vk_mv_percent == pytest.approx(abs(zm + zl) * 15 * 100)
    assert t3.vk_lv_percent == pytest.approx(abs(zh + zl) * 15 * 100)
    assert math.isfinite(t3.vk_lv_percent)


def _with_windings(end1: str, end2: str) -> str:
    text = FIXTURE.read_text()
    for number, extra in ((1, end1), (2, end2)):
        mark = f"<cim:PowerTransformerEnd.endNumber>{number}</cim:PowerTransformerEnd.endNumber>"
        assert text.count(mark) == 1
        text = text.replace(mark, mark + extra)
    return text


def _kind(name: str) -> str:
    return (
        '<cim:PowerTransformerEnd.connectionKind '
        f'rdf:resource="http://iec.ch/TC57/2013/CIM-schema-cim16#WindingConnection.{name}"/>'
    )


def _clock(hour: int) -> str:
    return f"<cim:PowerTransformerEnd.phaseAngleClock>{hour}</cim:PowerTransformerEnd.phaseAngleClock>"


_NOT_EARTHED = "<cim:TransformerEnd.grounded>false</cim:TransformerEnd.grounded>"


@pytest.mark.parametrize(
    ("end1", "end2", "group", "shift", "assumed"),
    [
        ("", "", "Yy0", 0.0, True),
        ("", _clock(5), "Dyn5", 150.0, True),
        (_kind("D"), _clock(11), "Dyn11", 330.0, True),  # one winding known is not enough
        (_kind("D"), _kind("Yn") + _clock(5), "Dyn5", 150.0, False),
        (_kind("Yn"), _kind("Yn") + _clock(0), "YNyn0", 0.0, False),
        (_kind("Yn") + _NOT_EARTHED, _kind("D") + _clock(1), "Yd1", 30.0, False),
        (_kind("Yn"), _kind("A") + _clock(0), "YNyn0", 0.0, False),
        (_kind("D"), _kind("Yn"), "Dyn11", 330.0, False),
    ],
)
def test_vector_group_comes_from_the_windings_or_is_marked_as_assumed(end1, end2, group, shift, assumed):
    grid, report = parse_cgmes_text(_with_windings(end1, end2))
    unit = grid.transformers[0]
    assert (unit.vector_group, unit.shift_degree) == (group, shift)
    assert unit.tags == ({"vector_group_assumed": group} if assumed else {})
    named = [w for w in report["warnings"] if "gives no vector group" in w]
    assert len(named) == assumed and all(unit.name in w for w in named)


def test_vector_group_when_the_first_end_is_the_low_voltage_one():
    text = _with_windings(_kind("Yn"), _kind("D") + _clock(1))
    text = text.replace("ratedU>11<", "ratedU>X<").replace("ratedU>0.4<", "ratedU>11<").replace("ratedU>X<", "ratedU>0.4<")
    text = text.replace('Terminal rdf:resource="#_tte1"', 'Terminal rdf:resource="#X"')
    text = text.replace('Terminal rdf:resource="#_tte2"', 'Terminal rdf:resource="#_tte1"').replace('"#X"', '"#_tte2"')
    unit = parse_cgmes_text(text)[0].transformers[0]
    assert unit.vn_hv_kv == 11.0
    # The delta side lags by one hour, so seen from it the star side is at eleven o'clock.
    assert (unit.vector_group, unit.shift_degree) == ("Dyn11", 330.0)


def test_windings_that_do_not_fit_the_clock_are_kept_and_named():
    grid, report = parse_cgmes_text(_with_windings(_kind("D"), _kind("Yn") + _clock(0)))
    assert (grid.transformers[0].vector_group, grid.transformers[0].shift_degree) == ("Dyn0", 0.0)
    assert any("does not fit" in w for w in report["warnings"])


def _three_winding_with_vg(end1: str, end2: str, end3: str, reverse_order: bool = False) -> str:
    text = _three_winding_cim()
    if reverse_order:
        # Swap endNumber 1 (110 kV) and 3 (11 kV) so ratedU sorting is exercised.
        text = text.replace(
            "<cim:PowerTransformerEnd.endNumber>1</cim:PowerTransformerEnd.endNumber>",
            "<cim:PowerTransformerEnd.endNumber>9</cim:PowerTransformerEnd.endNumber>",
        )
        text = text.replace(
            "<cim:PowerTransformerEnd.endNumber>3</cim:PowerTransformerEnd.endNumber>",
            "<cim:PowerTransformerEnd.endNumber>1</cim:PowerTransformerEnd.endNumber>",
        )
        text = text.replace(
            "<cim:PowerTransformerEnd.endNumber>9</cim:PowerTransformerEnd.endNumber>",
            "<cim:PowerTransformerEnd.endNumber>3</cim:PowerTransformerEnd.endNumber>",
        )
        e1_mark = '<cim:PowerTransformerEnd rdf:ID="_t3e1"><cim:PowerTransformerEnd.endNumber>3</cim:PowerTransformerEnd.endNumber>'
        e3_mark = '<cim:PowerTransformerEnd rdf:ID="_t3e3"><cim:PowerTransformerEnd.endNumber>1</cim:PowerTransformerEnd.endNumber>'
        assert text.count(e1_mark) == 1 and text.count(e3_mark) == 1
        text = text.replace(e1_mark, e1_mark + end1).replace(e3_mark, e3_mark + end3)
        e2_mark = '<cim:PowerTransformerEnd rdf:ID="_t3e2"><cim:PowerTransformerEnd.endNumber>2</cim:PowerTransformerEnd.endNumber>'
        text = text.replace(e2_mark, e2_mark + end2)
        return text
    for eid, num, extra in (("_t3e1", 1, end1), ("_t3e2", 2, end2), ("_t3e3", 3, end3)):
        mark = f'<cim:PowerTransformerEnd rdf:ID="{eid}"><cim:PowerTransformerEnd.endNumber>{num}</cim:PowerTransformerEnd.endNumber>'
        assert text.count(mark) == 1
        text = text.replace(mark, mark + extra)
    return text


@pytest.mark.parametrize(
    ("end1", "end2", "end3", "reverse_order", "group", "shift_mv", "shift_lv", "assumed", "warn_substr"),
    [
        (_kind("Yn") + _clock(1), _kind("Yn") + _clock(1), _kind("D") + _clock(6), False, "YNyn0d5", 0.0, 150.0, False, None),
        (_kind("Yn") + _clock(1), _kind("A") + _clock(1), _kind("D") + _clock(6), True, "YNyn0d5", 0.0, 150.0, False, None),
        (_kind("Yn") + _NOT_EARTHED, _kind("Yn") + _clock(0), _kind("D") + _clock(5), False, "Yyn0d5", 0.0, 150.0, False, None),
        (_kind("Yn"), _kind("Yn"), _kind("D"), False, "YNyn0d11", 0.0, 330.0, False, "phaseAngleClock missing"),
        (_kind("Yn") + _clock(0), _kind("Yn") + _clock(1), _kind("D") + _clock(0), False, "YNyn1d0", 30.0, 0.0, False, "does not fit"),
        (_kind("A") + _clock(0), _kind("D") + _clock(5), _kind("Y") + _clock(0), False, "Yd5y0", 150.0, 0.0, True, "gives no vector group"),
        ("", "", "", False, "Yy0y0", 0.0, 0.0, True, "gives no vector group"),
    ],
)
def test_three_winding_vector_group_from_cgmes(end1, end2, end3, reverse_order, group, shift_mv, shift_lv, assumed, warn_substr):
    grid, report = parse_cgmes_text(_three_winding_with_vg(end1, end2, end3, reverse_order=reverse_order))
    t3 = grid.transformers3w[0]
    assert (t3.vector_group, t3.shift_mv_degree, t3.shift_lv_degree) == (group, shift_mv, shift_lv)
    assert t3.tags == ({"vector_group_assumed": group} if assumed else {})
    if warn_substr:
        matching = [w for w in report["warnings"] if warn_substr in w]
        assert len(matching) == 1
        if assumed:
            assert "T3W" in matching[0] and grid.transformers[0].name in matching[0]
    else:
        assert not any(
            "T3W" in w and sub in w
            for w in report["warnings"]
            for sub in ("phaseAngleClock", "does not fit", "gives no vector group")
        )


def test_a_three_winding_unit_can_stand_first_in_the_file():
    # The end readers were defined only while reading a two-winding unit, so this order failed.
    text = _three_winding_cim()
    block = text[text.index('  <cim:PowerTransformer rdf:ID="_t3">'):].split("</cim:PowerTransformer>")[0] + "</cim:PowerTransformer>"
    first = text.index("<cim:PowerTransformer ")
    text = text.replace(block, "")
    text = text[:first] + block + text[first:]
    grid, _report = parse_cgmes_text(text)
    assert (len(grid.transformers), len(grid.transformers3w)) == (1, 1)
