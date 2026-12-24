"""Tests for E3 several-diagrams schema, diff, compare, solvers, and project persistence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from voltengine.cgm.models import Diagram, DiagramItem, VoltGrid
from voltengine.project.diff import diff_grids
from voltengine.project.project import init_project, load_scenario, save_scenario
from voltengine.reporting.compare import compare_grids
from voltengine.solvers.studies import run_load_flow

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def _base_grid(**over) -> dict:
    data = {
        "schema_version": "1.2",
        "id": "g-diagrams",
        "name": "Diagram grid",
        "buses": [
            {"id": "B1", "vn_kv": 11.0, "layout": {"x": 100.0, "y": 100.0, "width": 240.0}},
            {"id": "B2", "vn_kv": 0.4, "layout": {"x": 100.0, "y": 300.0, "width": 240.0}},
        ],
        "external_grids": [{"id": "EG1", "bus": "B1", "vm_pu": 1.0}],
        "transformers": [
            {
                "id": "TR1",
                "hv_bus": "B1",
                "lv_bus": "B2",
                "sn_mva": 1.0,
                "vn_hv_kv": 11.0,
                "vn_lv_kv": 0.4,
                "vk_percent": 5.0,
                "vkr_percent": 1.0,
            }
        ],
        "loads": [{"id": "L1", "bus": "B2", "p_mw": 0.2, "q_mvar": 0.05}],
    }
    data.update(over)
    return data


def test_diagram_model_validation_and_unknown_items():
    grid = VoltGrid.model_validate(
        _base_grid(
            diagrams=[
                {
                    "id": "diagram-1",
                    "name": "LV Area",
                    "items": [
                        {"id": "B2", "x": 20.0, "y": 40.0, "width": 300.0, "rotation": 90},
                        {"id": "deleted-element-99", "x": 50.0, "y": 60.0},
                    ],
                    "annotations": [{"id": "note-1", "text": "Area note", "x": 10.0, "y": 20.0}],
                }
            ]
        )
    )
    assert len(grid.diagrams) == 1
    assert isinstance(grid.diagrams[0], Diagram)
    assert isinstance(grid.diagrams[0].items[0], DiagramItem)
    assert grid.diagrams[0].items[0].rotation == 90
    assert grid.diagrams[0].items[1].id == "deleted-element-99"


def test_diagram_duplicates_rejected():
    with pytest.raises(ValidationError):
        VoltGrid.model_validate(
            _base_grid(
                diagrams=[
                    {"id": "d1", "name": "One", "items": []},
                    {"id": "d1", "name": "Two", "items": []},
                ]
            )
        )

    with pytest.raises(ValidationError):
        VoltGrid.model_validate(
            _base_grid(
                diagrams=[
                    {
                        "id": "d1",
                        "name": "One",
                        "items": [
                            {"id": "B1", "x": 0.0, "y": 0.0},
                            {"id": "B1", "x": 10.0, "y": 10.0},
                        ],
                    }
                ]
            )
        )

    with pytest.raises(ValidationError):
        VoltGrid.model_validate(
            _base_grid(
                diagrams=[
                    {
                        "id": "d1",
                        "name": "One",
                        "annotations": [
                            {"id": "n1", "text": "A", "x": 0.0, "y": 0.0},
                            {"id": "n1", "text": "B", "x": 5.0, "y": 5.0},
                        ],
                    }
                ]
            )
        )


def test_load_flow_identical_with_and_without_diagrams():
    base_data = json.loads((EXAMPLES / "factory_substation.volt.json").read_text(encoding="utf-8"))
    with_diagrams_data = {
        **base_data,
        "schema_version": "1.2",
        "diagrams": [
            {
                "id": "diagram-1",
                "name": "LV only",
                "items": [
                    {"id": "bus-04kv", "x": 12.0, "y": 34.0, "width": 200.0},
                    {"id": "load-main", "x": 12.0, "y": 120.0},
                ],
                "annotations": [{"id": "note-1", "text": "Check", "x": 0.0, "y": 0.0}],
            }
        ],
    }
    lf_without = run_load_flow(VoltGrid.model_validate(base_data))
    lf_with = run_load_flow(VoltGrid.model_validate(with_diagrams_data))
    assert lf_without.converged and lf_with.converged
    for bus_id, res in lf_without.buses.items():
        assert lf_with.buses[bus_id].vm_pu == pytest.approx(res.vm_pu, abs=1e-12)
        assert lf_with.buses[bus_id].va_degree == pytest.approx(res.va_degree, abs=1e-12)


def test_diff_and_compare_with_diagrams():
    d1 = {"id": "diagram-1", "name": "Area 1", "items": [{"id": "B1", "x": 10.0, "y": 20.0}], "annotations": []}
    d1_moved = {"id": "diagram-1", "name": "Area 1", "items": [{"id": "B1", "x": 99.0, "y": 20.0}], "annotations": []}
    d1_renamed = {"id": "diagram-1", "name": "Area One", "items": [{"id": "B1", "x": 99.0, "y": 20.0}], "annotations": []}
    d2 = {"id": "diagram-2", "name": "Area 2", "items": [], "annotations": []}

    old = _base_grid(diagrams=[d1])
    new = _base_grid(diagrams=[d1_renamed, d2])
    diff = diff_grids(old, new)
    assert diff["added"] == [{"list": "diagrams", "id": "diagram-2", "name": "Area 2"}]
    assert diff["removed"] == []
    assert diff["changed"] == [
        {
            "list": "diagrams",
            "id": "diagram-1",
            "name": "Area One",
            "changes": {"name": {"old": "Area 1", "new": "Area One"}},
            "moved": True,
        }
    ]

    move_only = diff_grids(_base_grid(diagrams=[d1]), _base_grid(diagrams=[d1_moved]))
    assert move_only["changed"] == [
        {"list": "diagrams", "id": "diagram-1", "name": "Area 1", "changes": {}, "moved": True}
    ]

    rem = diff_grids(_base_grid(diagrams=[d1]), _base_grid(diagrams=[]))
    assert rem["removed"] == [{"list": "diagrams", "id": "diagram-1", "name": "Area 1"}]

    cmp = compare_grids(
        VoltGrid.model_validate(_base_grid(diagrams=[])),
        VoltGrid.model_validate(_base_grid(diagrams=[d1_renamed, d2])),
        ignore_layout=True,
    )
    assert cmp["summary"] == {"total_added": 0, "total_removed": 0, "total_changed": 0}


def test_project_folder_round_trip_keeps_diagrams(tmp_path):
    folder = tmp_path / "plant.volt"
    init_project(folder, name="Plant")
    grid_data = _base_grid(
        diagrams=[
            {
                "id": "diagram-1",
                "name": "Substation",
                "items": [{"id": "B1", "x": 15.0, "y": 25.0, "width": 320.0, "rotation": 180}],
                "annotations": [{"id": "note-1", "text": "Saved note", "x": 5.0, "y": 5.0}],
            }
        ]
    )
    save_scenario(folder, "main", grid_data, name="Main")
    loaded = VoltGrid.model_validate(load_scenario(folder, "main"))
    assert len(loaded.diagrams) == 1
    assert loaded.diagrams[0].name == "Substation"
    assert loaded.diagrams[0].items[0].rotation == 180
    assert loaded.diagrams[0].annotations[0].text == "Saved note"


def _on_segment(pt: tuple[float, float], a: tuple[float, float], b: tuple[float, float], tol: float = 1.5) -> bool:
    min_x, max_x = min(a[0], b[0]) - tol, max(a[0], b[0]) + tol
    min_y, max_y = min(a[1], b[1]) - tol, max(a[1], b[1]) + tol
    if not (min_x <= pt[0] <= max_x and min_y <= pt[1] <= max_y):
        return False
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = (dx * dx + dy * dy) ** 0.5
    if length < 1e-6:
        return False
    dist = abs((pt[0] - a[0]) * dy - (pt[1] - a[1]) * dx) / length
    return dist <= tol


def test_moved_busbars_place_breakers_between_bus_and_branch():
    import io
    from copy import deepcopy

    import ezdxf

    from voltengine.reporting.dxf_export import grid_to_dxf_text
    from voltengine.reporting.sld_pdf import _collect_nodes, _edge_ports, render_sld_pdf

    raw = json.loads((EXAMPLES / "industrial_plant.volt.json").read_text(encoding="utf-8"))
    moved = deepcopy(raw)
    for bus in moved["buses"]:
        if bus.get("zone") == "SUB1":
            bus["layout"]["x"] += 4000.0
            bus["layout"]["y"] += 3000.0
        elif bus["id"] == "B1_11":
            bus["layout"]["y"] += 500.0
    grid = VoltGrid.model_validate(moved)

    # PDF: every breaker centre lies on the drawn segment between sw.bus and its branch.
    nodes = _collect_nodes(grid)
    lines_by_id = {ln.id: ln for ln in grid.lines}
    trafos_by_id = {tr.id: tr for tr in grid.transformers}
    for sw in grid.switches:
        sn = nodes[sw.id]
        centre = (sn["x"] + sn["w"] / 2.0, sn["y"] + sn["h"] / 2.0)
        if sw.element_type == "line":
            ln = lines_by_id[sw.element]
            p1, p2 = _edge_ports(nodes[ln.from_bus], nodes[ln.to_bus])
            assert _on_segment(centre, p1, p2), f"PDF switch {sw.id} off line segment"
        elif sw.element_type == "transformer":
            tr = trafos_by_id[sw.element]
            if sw.bus == tr.hv_bus:
                p1, p2 = _edge_ports(nodes[tr.hv_bus], nodes[tr.id])
            else:
                p1, p2 = _edge_ports(nodes[tr.id], nodes[tr.lv_bus])
            assert _on_segment(centre, p1, p2), f"PDF switch {sw.id} off trafo segment"
        elif sw.element_type == "bus":
            p1, p2 = _edge_ports(nodes[sw.bus], nodes[sw.element])
            assert centre[0] == pytest.approx((p1[0] + p2[0]) / 2.0)
            assert centre[1] == pytest.approx((p1[1] + p2[1]) / 2.0)
    assert render_sld_pdf(grid).startswith(b"%PDF")

    # DXF: every breaker label sits at (pos.x, pos.y - 12) where pos is on the branch segment.
    dxf_text, _ = grid_to_dxf_text(grid)
    doc = ezdxf.read(io.StringIO(dxf_text))
    sw_pos = {}
    for ent in doc.modelspace().query("TEXT"):
        txt = ent.dxf.text
        if txt.startswith("SW "):
            ins = ent.dxf.insert
            sw_pos[txt[3:]] = (float(ins.x), float(ins.y) + 12.0)
    bus_pos = {b.id: (b.layout.x, b.layout.y) for b in grid.buses}
    for sw in grid.switches:
        pos = sw_pos[sw.id]
        if sw.element_type == "line":
            ln = lines_by_id[sw.element]
            assert _on_segment(pos, bus_pos[ln.from_bus], bus_pos[ln.to_bus]), f"DXF switch {sw.id}"
        elif sw.element_type == "transformer":
            tr = trafos_by_id[sw.element]
            p_hv, p_lv = bus_pos[tr.hv_bus], bus_pos[tr.lv_bus]
            mid = ((p_hv[0] + p_lv[0]) / 2.0, (p_hv[1] + p_lv[1]) / 2.0)
            assert _on_segment(pos, bus_pos[sw.bus], mid), f"DXF switch {sw.id}"
        elif sw.element_type == "bus":
            p1, p2 = bus_pos[sw.bus], bus_pos[sw.element]
            assert pos[0] == pytest.approx((p1[0] + p2[0]) / 2.0)
            assert pos[1] == pytest.approx((p1[1] + p2[1]) / 2.0)

    # Multiple switches on the same end must not overlap; missing branch falls back to sw.layout.
    multi = VoltGrid.model_validate(
        _base_grid(
            switches=[
                {"id": "SW1", "bus": "B1", "element_type": "transformer", "element": "TR1"},
                {"id": "SW2", "bus": "B1", "element_type": "transformer", "element": "TR1"},
            ]
        )
    )
    mnodes = _collect_nodes(multi)
    assert (mnodes["SW1"]["x"], mnodes["SW1"]["y"]) != (mnodes["SW2"]["x"], mnodes["SW2"]["y"])
    from voltengine.cgm.models import NodeLayout
    orphan = multi.model_copy(
        update={
            "switches": [
                multi.switches[0].model_copy(update={"element": "missing-tr", "layout": NodeLayout(x=321.0, y=654.0)})
            ]
        }
    )
    onodes = _collect_nodes(orphan)
    assert (onodes["SW1"]["x"], onodes["SW1"]["y"]) == (321.0, 654.0)


def test_sld_pdf_bounds_far_away_nodes_and_empty():
    import io

    from pypdf import PdfReader

    from voltengine.reporting.sld_pdf import _collect_nodes, _compute_bounds, render_sld_pdf

    far = VoltGrid.model_validate(
        {
            "id": "far-away",
            "buses": [
                {"id": "B1", "vn_kv": 11.0, "layout": {"x": 5000.0, "y": 4000.0, "width": 200.0}},
                {"id": "B2", "vn_kv": 0.4, "layout": {"x": 5050.0, "y": 4200.0, "width": 200.0}},
            ],
            "loads": [{"id": "L1", "bus": "B2", "p_mw": 0.1, "layout": {"x": 5080.0, "y": 4300.0}}],
        }
    )
    min_x, min_y, max_x, max_y = _compute_bounds(_collect_nodes(far))
    assert min_x > 4000.0 and min_y > 3000.0
    assert (max_x - min_x) >= 800.0 and (max_y - min_y) >= 500.0
    assert (max_x - min_x) < 1200.0 and (max_y - min_y) < 800.0

    pdf_bytes = render_sld_pdf(far)
    page = PdfReader(io.BytesIO(pdf_bytes)).pages[0]
    # Small far-away diagram must stay on A4 landscape (842x595), not shrink to A3 (<0.25 scale).
    assert float(page.mediabox.width) < 900.0
    assert _compute_bounds({})
    with pytest.raises(ValueError, match="no elements"):
        render_sld_pdf(VoltGrid(id="empty"))


def test_pdf_and_dxf_include_motors_trafo3w_storages_shunts_generators():
    import io

    import ezdxf
    from pypdf import PdfReader

    from voltengine.reporting.dxf_export import grid_to_dxf_text
    from voltengine.reporting.sld_pdf import render_sld_pdf

    grid = VoltGrid.model_validate(
        {
            "schema_version": "1.2",
            "id": "all-eq",
            "buses": [
                {"id": "BHV", "vn_kv": 33.0, "layout": {"x": 200.0, "y": 100.0, "width": 200.0}},
                {"id": "BMV", "vn_kv": 11.0, "layout": {"x": 100.0, "y": 400.0, "width": 200.0}},
                {"id": "BLV", "vn_kv": 0.4, "layout": {"x": 400.0, "y": 400.0, "width": 200.0}},
            ],
            "external_grids": [{"id": "EG1", "bus": "BHV", "layout": {"x": 200.0, "y": 20.0}}],
            "transformers3w": [
                {
                    "id": "T3W1",
                    "name": "Main 3W",
                    "hv_bus": "BHV",
                    "mv_bus": "BMV",
                    "lv_bus": "BLV",
                    "sn_hv_mva": 10.0,
                    "sn_mv_mva": 5.0,
                    "sn_lv_mva": 5.0,
                    "vn_hv_kv": 33.0,
                    "vn_mv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_hv_percent": 8.0,
                    "vk_mv_percent": 6.0,
                    "vk_lv_percent": 8.0,
                    "vkr_hv_percent": 0.5,
                    "vkr_mv_percent": 0.5,
                    "vkr_lv_percent": 0.5,
                    "layout": {"x": 250.0, "y": 250.0},
                }
            ],
            "motors": [{"id": "MOT1", "name": "Pump Motor", "bus": "BMV", "pn_mech_mw": 0.5, "layout": {"x": 80.0, "y": 540.0}}],
            "generators": [{"id": "GEN1", "bus": "BHV", "p_mw": 1.0, "sn_mva": 2.0, "layout": {"x": 420.0, "y": 40.0}}],
            "storages": [{"id": "BAT1", "bus": "BLV", "p_mw": 0.2, "max_e_mwh": 1.0, "layout": {"x": 420.0, "y": 540.0}}],
            "shunts": [{"id": "SH1", "bus": "BLV", "q_mvar": -0.5, "layout": {"x": 560.0, "y": 540.0}}],
        }
    )

    pdf_bytes = render_sld_pdf(grid)
    pdf_text = PdfReader(io.BytesIO(pdf_bytes)).pages[0].extract_text()
    for expected in ("Pump Motor", "M", "Main 3W", "BESS", "GEN1", "SH1"):
        assert expected in pdf_text

    dxf_text, _ = grid_to_dxf_text(grid)
    doc = ezdxf.read(io.StringIO(dxf_text))
    msp = doc.modelspace()
    texts = " ".join(e.dxf.text for e in msp.query("TEXT"))
    for expected in ("M Pump Motor", "TR3 Main 3W", "BESS BAT1", "G GEN1", "SH SH1"):
        assert expected in texts
    # 3W transformer draws 3 connection lines + motor draws 1 connection line.
    assert len(list(msp.query("LINE"))) >= 4
    assert len(list(msp.query("CIRCLE"))) >= 6


def test_mcp_update_and_remove_sync_diagrams(monkeypatch):
    from voltengine.mcp_server import handle_remove_element, handle_update_element

    monkeypatch.setenv("VOLTENGINE_MCP_ALLOW_WRITE", "1")
    grid = _base_grid(
        diagrams=[
            {
                "id": "d1",
                "name": "Area",
                "items": [{"id": "L1", "x": 10.0, "y": 20.0}, {"id": "B2", "x": 30.0, "y": 40.0}],
            }
        ]
    )
    renamed = handle_update_element({"grid": grid, "id": "L1", "fields": {"id": "L1_RENAMED"}})["grid"]
    assert [it["id"] for it in renamed["diagrams"][0]["items"]] == ["L1_RENAMED", "B2"]

    removed = handle_remove_element({"grid": renamed, "id": "L1_RENAMED"})["grid"]
    assert [it["id"] for it in removed["diagrams"][0]["items"]] == ["B2"]


def test_diagram_annotation_id_collision_with_element_only():
    with pytest.raises(ValidationError, match="collides with an element id"):
        VoltGrid.model_validate(
            _base_grid(
                diagrams=[
                    {
                        "id": "d1",
                        "name": "Area",
                        "annotations": [{"id": "B1", "text": "Bad", "x": 0.0, "y": 0.0}],
                    }
                ]
            )
        )

    # Same note id across root annotations and multiple diagrams is allowed.
    ok = VoltGrid.model_validate(
        _base_grid(
            annotations=[{"id": "note-1", "text": "Main", "x": 0.0, "y": 0.0}],
            diagrams=[
                {"id": "d1", "name": "D1", "annotations": [{"id": "note-1", "text": "One", "x": 0.0, "y": 0.0}]},
                {"id": "d2", "name": "D2", "annotations": [{"id": "note-1", "text": "Two", "x": 0.0, "y": 0.0}]},
            ],
        )
    )
    assert len(ok.diagrams) == 2


def test_api_validation_errors_with_value_error_return_400_not_500():
    from fastapi.testclient import TestClient

    from voltengine.api.app import app

    client = TestClient(app)
    bad = _base_grid(
        diagrams=[
            {"id": "d1", "name": "D1", "annotations": [{"id": "B1", "text": "Collides", "x": 0.0, "y": 0.0}]}
        ]
    )

    r_val = client.post("/validate", json={"grid": bad})
    assert r_val.status_code == 200
    assert r_val.json()["valid"] is False
    assert "collides" in str(r_val.json()["errors"])

    r_chk = client.post("/checks/model", json={"grid": bad})
    assert r_chk.status_code == 400
    assert "collides" in str(r_chk.json()["detail"]["errors"])

    r_bom = client.post("/bom", json={"grid": bad})
    assert r_bom.status_code == 400
    assert "collides" in str(r_bom.json()["detail"]["errors"])

    r_cmp = client.post("/grid/compare", json={"grid": _base_grid(), "other_grid": bad})
    assert r_cmp.status_code == 400
    assert "collides" in str(r_cmp.json()["detail"]["errors"])

    r_lf = client.post("/studies/load-flow", json={"grid": bad})
    assert r_lf.status_code == 200
    assert r_lf.json()["converged"] is False
    assert "collides" in str(r_lf.json()["messages"])


def test_diff_diagrams_items_notes_and_moved():
    d_a = {
        "id": "d1",
        "name": "Area",
        "items": [
            {"id": "B1", "x": 10.0, "y": 20.0},
            {"id": "B2", "x": 30.0, "y": 40.0, "width": None, "rotation": 0},
        ],
        "annotations": [{"id": "n1", "text": "Old note", "x": 1.0, "y": 2.0}],
    }
    d_reordered_defaults = {
        "id": "d1",
        "name": "Area",
        "items": [
            {"id": "B2", "x": 30.0, "y": 40.0},
            {"id": "B1", "x": 10.0, "y": 20.0, "width": None, "rotation": 0},
        ],
        "annotations": [{"id": "n1", "text": "Old note", "x": 1.0, "y": 2.0}],
    }
    assert diff_grids(_base_grid(diagrams=[d_a]), _base_grid(diagrams=[d_reordered_defaults]))["has_changes"] is False

    d_edited = {
        "id": "d1",
        "name": "Area",
        "items": [
            {"id": "B1", "x": 10.0, "y": 20.0},
            {"id": "L1", "x": 50.0, "y": 60.0},
        ],
        "annotations": [
            {"id": "n1", "text": "New note", "x": 1.0, "y": 2.0},
            {"id": "n2", "text": "Added", "x": 5.0, "y": 5.0},
        ],
    }
    res = diff_grids(_base_grid(diagrams=[d_a]), _base_grid(diagrams=[d_edited]))
    assert len(res["changed"]) == 1
    ch = res["changed"][0]
    assert ch["moved"] is False
    assert ch["changes"]["items"] == {"old": ["B2"], "new": ["L1"]}
    assert ch["changes"]["notes"] == {"old": [], "new": ["n2: Added"]}
    assert ch["changes"]["note.n1.text"] == {"old": "Old note", "new": "New note"}

    d_note_moved = {
        "id": "d1",
        "name": "Area",
        "items": d_a["items"],
        "annotations": [{"id": "n1", "text": "Old note", "x": 9.0, "y": 2.0}],
    }
    res_moved = diff_grids(_base_grid(diagrams=[d_a]), _base_grid(diagrams=[d_note_moved]))
    assert res_moved["changed"] == [
        {"list": "diagrams", "id": "d1", "name": "Area", "changes": {}, "moved": True}
    ]


def test_search_project_finds_diagrams_and_diagram_notes(tmp_path):
    from voltengine.project.project import search_project

    folder = tmp_path / "plant.volt"
    init_project(folder)
    grid_data = _base_grid(
        diagrams=[
            {
                "id": "diag-pump",
                "name": "Cooling Pump Room",
                "items": [{"id": "B1", "x": 0.0, "y": 0.0}],
                "annotations": [{"id": "dn1", "text": "Verify relay CT ratio", "x": 0.0, "y": 0.0}],
            }
        ]
    )
    save_scenario(folder, "main", grid_data)

    by_name = search_project(folder, "cooling")
    assert by_name["matches"] == [
        {"scenario_id": "main", "list": "diagrams", "id": "diag-pump", "name": "Cooling Pump Room"}
    ]

    by_note = search_project(folder, "ct ratio")
    assert by_note["matches"] == [
        {"scenario_id": "main", "list": "diagrams", "id": "diag-pump", "name": "Verify relay CT ratio"}
    ]

    by_id = search_project(folder, "diag-pump")
    assert len(by_id["matches"]) == 1
    assert by_id["matches"][0]["list"] == "diagrams"
