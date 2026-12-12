"""DXF import tests (C5): schematic DXF -> draft VoltGrid."""

from __future__ import annotations

import io

import pytest

ezdxf = pytest.importorskip("ezdxf")

from voltengine.cgm.models import (  # noqa: E402
    Bus,
    Line,
    NodeLayout,
    VoltGrid,
)
from voltengine.reporting.dxf_export import grid_to_dxf_text  # noqa: E402
from voltengine.reporting.dxf_import import parse_dxf_text  # noqa: E402


def _sample_grid() -> VoltGrid:
    return VoltGrid(
        id="dxf-src",
        buses=[
            Bus(id="bus-a", vn_kv=11.0, layout=NodeLayout(x=0.0, y=0.0)),
            Bus(id="bus-b", vn_kv=11.0, layout=NodeLayout(x=300.0, y=0.0)),
        ],
        lines=[
            Line(
                id="ln-1", from_bus="bus-a", to_bus="bus-b", length_km=0.3,
                r_ohm_per_km=0.1, x_ohm_per_km=0.08, max_i_ka=0.2,
            )
        ],
    )


def test_dxf_import_from_export_round_trip():
    text, _notes = grid_to_dxf_text(_sample_grid())
    grid, report = parse_dxf_text(text)
    assert report["counts"]["buses"] >= 2
    assert report["counts"]["lines"] >= 1
    assert all(b.vn_kv == 11.0 for b in grid.buses)
    assert any(str(ln.length_km) for ln in grid.lines)


def test_dxf_import_line_and_text_entities():
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (500, 0))
    msp.add_line((500, 0), (500, 250))
    t = msp.add_text("Feeder 1", dxfattribs={"height": 10})
    t.dxf.insert = (100, 50)
    buf = io.StringIO()
    doc.write(buf)

    grid, report = parse_dxf_text(buf.getvalue(), default_vn_kv=0.4)
    assert report["counts"]["buses"] == 3
    assert report["counts"]["lines"] == 2
    assert report["counts"]["annotations"] == 1
    assert grid.annotations[0].text == "Feeder 1"
    assert all(b.vn_kv == 0.4 for b in grid.buses)
    assert grid.lines[0].length_km == pytest.approx(0.5)


def test_dxf_import_rejects_empty_drawing():
    doc = ezdxf.new("R2010")
    buf = io.StringIO()
    doc.write(buf)
    with pytest.raises(ValueError, match="no buses"):
        parse_dxf_text(buf.getvalue())


def test_import_dxf_and_cgmes_endpoints():
    from fastapi.testclient import TestClient

    from voltengine.api.app import app

    client = TestClient(app)
    text, _notes = grid_to_dxf_text(_sample_grid())
    resp = client.post("/import/dxf", json={"text": text})
    assert resp.status_code == 200, resp.text
    assert resp.json()["grid"]["lines"]

    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "minimal.cim.xml"
    resp = client.post("/import/cgmes", json={"text": fixture.read_text(encoding="utf-8")})
    assert resp.status_code == 200, resp.text
    assert resp.json()["grid"]["buses"]

    assert client.post("/import/cgmes", json={}).status_code == 400
    assert client.post("/import/dxf", json={"text": "not a dxf"}).status_code == 400
