"""Vector SLD PDF export (C4 remainder).

Draws the single-line diagram from VoltGrid layout coordinates with
reportlab (pure-Python, already bundled via xhtml2pdf): bus bars,
transformer/generator/PV/BESS/load/shunt/switch glyphs, connection
lines with optional line labels, annotations, an optional title block,
theme-aware colours (``light``/``dark``) and optional load-flow result
overlays (bus voltage p.u., branch loading %) taken from
``grid.results["load_flow"]`` when present.
"""

from __future__ import annotations

import io
import math
import textwrap

from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.pdfgen import canvas

from voltengine.cgm.models import VoltGrid
from voltengine.reporting.sld_routes import Bar, Point, Wire, plan_wires, ports, symbols_on
from voltengine.solvers.bus_fusion import is_closed

_THEMES = {
    "light": {
        "bg": "#FCFDFE", "ink": "#20262D", "wire": "#53616D",
        "accent": "#0F6B54", "muted": "#68737D", "fill": "#FFFFFF",
    },
    "dark": {
        "bg": "#11171C", "ink": "#E9EFF4", "wire": "#8FA3B0",
        "accent": "#63D6AB", "muted": "#9FB3C0", "fill": "#182026",
    },
}

_NODE_W = 116.0
_NODE_H = 86.0
_BUS_H = 64.0


def _label(el) -> str:
    return (getattr(el, "name", "") or "").strip() or el.id


def _is_node_bus(node: dict) -> bool:
    return node.get("kind") == "bus" and getattr(node.get("el"), "kind", "busbar") == "node"


def _center(node: dict) -> tuple[float, float]:
    return (node["x"] + node["w"] / 2.0, node["y"] + node["h"] / 2.0)


def _bars_and_points(nodes: dict[str, dict]) -> tuple[dict[str, Bar], dict[str, Point]]:
    bars = {
        nid: (n["x"], n["x"] + n["w"], n["y"] + n["h"] / 2.0)
        for nid, n in nodes.items()
        if n["kind"] == "bus" and not _is_node_bus(n)
    }
    return bars, {nid: _center(n) for nid, n in nodes.items() if nid not in bars}


def _edge_ports(na: dict, nb: dict) -> tuple[Point, Point]:
    return ports("a", "b", *_bars_and_points({"a": na, "b": nb}))


def _switch_half_length(scale: float) -> float:
    return max(7.0, 15 * scale)


def _wire_key(sw) -> tuple:
    """Key of the wire that a switch sits on."""
    if sw.element_type == "bus":
        return ("bus", sw.id)
    return ("line", sw.element) if sw.element_type == "line" else (sw.element_type, sw.element, sw.bus)


def _collect_nodes(grid: VoltGrid) -> dict[str, dict]:
    return _place(grid)[0]


def _place(grid: VoltGrid) -> tuple[dict[str, dict], dict[tuple, Wire]]:
    """Every symbol with its box, and the wires between them."""
    nodes: dict[str, dict] = {}
    for bus in grid.buses:
        default_w = 20.0 if getattr(bus, "kind", "busbar") == "node" else 180.0
        nodes[bus.id] = {
            "kind": "bus", "el": bus, "x": bus.layout.x, "y": bus.layout.y,
            "w": float(bus.layout.width or default_w), "h": _BUS_H,
        }
    groups = [
        ("external_grid", grid.external_grids),
        ("transformer", grid.transformers),
        ("transformer3w", grid.transformers3w),
        ("load", grid.loads),
        ("motor", grid.motors),
        ("generator", grid.generators),
        ("storage", grid.storages),
        ("shunt", grid.shunts),
    ]
    for kind, elements in groups:
        for el in elements:
            layout = getattr(el, "layout", None)
            x = getattr(layout, "x", 0.0) or 0.0
            y = getattr(layout, "y", 0.0) or 0.0
            nodes[el.id] = {"kind": kind, "el": el, "x": float(x), "y": float(y), "w": _NODE_W, "h": _NODE_H}
    for sg in grid.static_generators:
        nodes[sg.id] = {
            "kind": "pv", "el": sg, "x": float(sg.layout.x or 0.0), "y": float(sg.layout.y or 0.0),
            "w": _NODE_W, "h": _NODE_H,
        }
    for ann in grid.annotations:
        nodes[ann.id] = {
            "kind": "annotation", "el": ann, "x": float(ann.x), "y": float(ann.y),
            "w": 190.0, "h": 64.0,
        }

    line_ends = {ln.id: (ln.from_bus, ln.to_bus) for ln in grid.lines}
    sw_groups: dict[tuple, list] = {}
    for sw in grid.switches:
        sw_groups.setdefault((_wire_key(sw), sw.bus), []).append(sw)
    links = [(key, a, b) for key, a, b, _ in _edges(grid) if a in nodes and b in nodes]
    bars, points = _bars_and_points({nid: n for nid, n in nodes.items() if n["kind"] != "annotation"})
    wires = plan_wires(
        links, bars, points, symbols_on(links, {end: len(group) for end, group in sw_groups.items()})
    )

    for (key, bus_id), group in sw_groups.items():
        wire = wires.get(key)
        for idx, sw in enumerate(group):
            dir_vec = (0.0, 1.0)
            if wire is None or (key[0] == "line" and bus_id not in line_ends[key[1]]):
                layout = getattr(sw, "layout", None)
                x = float(getattr(layout, "x", 0.0) or 0.0)
                y = float(getattr(layout, "y", 0.0) or 0.0)
            else:
                if key[0] == "bus":
                    (cx, cy), dir_vec = wire.middle()
                else:
                    at_end = key[0] == "line" and bus_id != line_ends[key[1]][0]
                    (cx, cy), dir_vec = wire.near_end(at_end, idx, len(group))
                # Node boxes use top-left (x, y); switch centre lands at (cx, cy).
                x, y = cx - _NODE_W / 2.0, cy - _NODE_H / 2.0
            nodes[sw.id] = {
                "kind": "switch",
                "el": sw,
                "x": x,
                "y": y,
                "w": _NODE_W,
                "h": _NODE_H,
                "dir": dir_vec,
            }
    return nodes, wires


def _compute_bounds(nodes: dict[str, dict]) -> tuple[float, float, float, float]:
    if not nodes:
        return (-472.0, -314.0, 472.0, 314.0)
    raw_min_x = min(n["x"] for n in nodes.values())
    raw_min_y = min(n["y"] for n in nodes.values())
    raw_max_x = max(n["x"] + n["w"] for n in nodes.values())
    raw_max_y = max(n["y"] + n["h"] for n in nodes.values())
    cx = (raw_min_x + raw_max_x) / 2.0
    cy = (raw_min_y + raw_max_y) / 2.0
    half_w = max(800.0, raw_max_x - raw_min_x) / 2.0
    half_h = max(500.0, raw_max_y - raw_min_y) / 2.0
    pad_x, pad_y = 72.0, 64.0
    return (cx - half_w - pad_x, cy - half_h - pad_y, cx + half_w + pad_x, cy + half_h + pad_y)


def _edges(grid: VoltGrid) -> list[tuple[tuple, str, str, str]]:
    """Key, both ends and label of every wire. Wires to equipment start at the bus."""
    edges: list[tuple[tuple, str, str, str]] = []
    for line in grid.lines:
        edges.append((("line", line.id), line.from_bus, line.to_bus, line.name or line.id))
    for trafo in grid.transformers:
        for bus_id in (trafo.hv_bus, trafo.lv_bus):
            edges.append((("transformer", trafo.id, bus_id), bus_id, trafo.id, ""))
    for trafo3 in grid.transformers3w:
        for bus_id in (trafo3.hv_bus, trafo3.mv_bus, trafo3.lv_bus):
            edges.append((("transformer3w", trafo3.id, bus_id), bus_id, trafo3.id, ""))
    attach = [
        *grid.loads, *grid.motors, *grid.external_grids, *grid.generators,
        *grid.static_generators, *grid.storages, *grid.shunts,
    ]
    for el in attach:
        edges.append((("equipment", el.id), el.bus, el.id, ""))
    for sw in grid.switches:
        if sw.element_type == "bus":
            edges.append((("bus", sw.id), sw.bus, sw.element, ""))
    return edges


def render_sld_pdf(
    grid: VoltGrid, theme: str = "light", overlay: bool = False, symbol_style: str = "iec"
) -> bytes:
    """Render the SLD as a vector PDF (bytes).

    ``symbol_style`` is ``"iec"`` (default, IEC 60617: filled CB square,
    vertical overlapping transformer circles) or ``"ieee"`` (IEEE 315:
    open CB square with X, side-by-side transformer circles).
    """
    palette = _THEMES.get(theme, _THEMES["light"])
    nodes, wires = _place(grid)
    if not nodes:
        raise ValueError("Grid has no elements to draw.")
    edges = _edges(grid)

    min_x, min_y, max_x, max_y = _compute_bounds(nodes)
    content_w, content_h = max_x - min_x, max_y - min_y

    margin = 40.0
    page_w, page_h = landscape(A4)
    scale = min((page_w - 2 * margin) / content_w, (page_h - 2 * margin) / content_h)
    if scale < 0.25:  # very large diagrams get A3
        page_w, page_h = landscape(A3)
        scale = min((page_w - 2 * margin) / content_w, (page_h - 2 * margin) / content_h)

    def X(x: float) -> float:
        return margin + (x - min_x) * scale

    def Y(y: float) -> float:
        return page_h - margin - (y - min_y) * scale

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(page_w, page_h))
    c.setTitle(f"{grid.name or grid.id} — Single-line diagram")
    c.setFillColor(palette["bg"])
    c.rect(0, 0, page_w, page_h, stroke=0, fill=1)

    ink, wire, accent, muted = palette["ink"], palette["wire"], palette["accent"], palette["muted"]

    # Title block (top-left, document colours).
    c.setFillColor(ink)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(margin, page_h - 22, f"{grid.name or grid.id} — Single-line diagram")
    c.setFillColor(muted)
    c.setFont("Helvetica", 9)
    c.drawString(
        margin,
        page_h - 36,
        f"VoltEngine export · {len(nodes)} nodes · {len(edges)} connections"
        + (" · with load-flow overlays" if overlay else ""),
    )

    # Edges first (under symbols).
    c.setStrokeColor(wire)
    c.setLineWidth(1.2)
    results = (grid.results or {}).get("load_flow") if overlay else None
    branch_results = {}
    if results is not None:
        branch_results = {**getattr(results, "lines", {}), **getattr(results, "transformers", {})}
    for key, _, _, label in edges:
        wire_route = wires.get(key)
        if wire_route is None:
            continue
        for (x1, y1), (x2, y2) in zip(wire_route.route, wire_route.route[1:]):
            c.line(X(x1), Y(y1), X(x2), Y(y2))
        (mx, my), _ = wire_route.middle()
        if label:
            c.setFillColor(muted)
            c.setFont("Helvetica", 8)
            c.drawString(X(mx) + 4, Y(my) - 3, label)
            c.setStrokeColor(wire)
        row = branch_results.get(key[1])
        if row is not None and getattr(row, "loading_percent", None) is not None:
            c.setFillColor(accent)
            c.setFont("Helvetica", 8)
            c.drawString(X(mx) + 4, Y(my) + 8, f"{row.loading_percent:.0f}%")
            c.setStrokeColor(wire)

    # Open the wires at open switches before the bars are drawn: a symbol close to a bar must not cut it.
    c.saveState()
    c.setStrokeColor(palette["bg"])
    c.setLineWidth(max(4.0, 6.0 * scale))
    for node in nodes.values():
        if node["kind"] == "switch" and not is_closed(node["el"]):
            (sx, sy), (gx, gy) = _center(node), node["dir"]
            reach = _switch_half_length(scale) / scale
            c.line(X(sx - reach * gx), Y(sy - reach * gy), X(sx + reach * gx), Y(sy + reach * gy))
    c.restoreState()

    bus_results = getattr(results, "buses", {}) if results is not None else {}
    for node in nodes.values():
        kind, el = node["kind"], node["el"]
        x0, y0 = X(node["x"]), Y(node["y"] + node["h"])
        w, h = node["w"] * scale, node["h"] * scale
        cx, cy = x0 + w / 2, y0 + h / 2
        label = _label(el)
        fs = max(6.5, min(11.0, 12 * scale))
        c.setStrokeColor(ink)
        c.setFillColor(ink)
        if kind == "bus":
            if getattr(el, "kind", "busbar") == "node":
                r = max(2.5, 5.0 * scale)
                c.circle(cx, cy, r, stroke=0, fill=1)
                c.setFont("Helvetica-Bold", fs)
                c.drawString(cx + r + 2, cy + r + 1, label)
                row = bus_results.get(el.id)
                if row is not None:
                    c.setFillColor(accent)
                    c.setFont("Helvetica", fs)
                    c.drawString(cx + r + 2, cy - fs, f"{row.vm_pu:.2f} pu")
                continue
            bar_h = max(3.0, 8 * scale)
            c.rect(x0, cy - bar_h / 2, w, bar_h, stroke=0, fill=1)
            c.setFont("Helvetica-Bold", fs)
            c.drawString(x0, Y(node["y"]) + 2, label)
            c.setFillColor(muted)
            c.setFont("Helvetica", fs)
            c.drawString(x0, Y(node["y"]) - fs - 1, f"{el.vn_kv:g} kV")
            row = bus_results.get(el.id)
            if row is not None:
                c.setFillColor(accent)
                c.drawString(x0, Y(node["y"]) - 2 * fs - 2, f"{row.vm_pu:.2f} pu")
            continue
        if kind == "annotation":
            c.setStrokeColor(muted)
            c.setFillColor(palette["fill"])
            c.setDash(4, 3)
            c.rect(x0, y0, w, h, stroke=1, fill=1)
            c.setDash()
            c.setFillColor(ink)
            c.setFont("Helvetica", fs)
            ty = y0 + h - fs - 4
            for line in textwrap.wrap(el.text or "", width=28)[:3]:
                c.drawString(x0 + 6, ty, line)
                ty -= fs + 2
            continue

        c.setLineWidth(1.4)
        ieee = symbol_style == "ieee"
        if kind == "transformer3w":
            r = max(9.0, 20 * scale)
            c.setFillColor(palette["fill"])
            c.circle(cx, cy + r * 0.62, r, stroke=1, fill=1)
            c.circle(cx - r * 0.58, cy - r * 0.34, r, stroke=1, fill=1)
            c.circle(cx + r * 0.58, cy - r * 0.34, r, stroke=1, fill=1)
            c.circle(cx, cy + r * 0.62, r, stroke=1, fill=0)
            c.circle(cx - r * 0.58, cy - r * 0.34, r, stroke=1, fill=0)
            c.circle(cx + r * 0.58, cy - r * 0.34, r, stroke=1, fill=0)
        elif kind == "transformer":
            r = max(10.0, 24 * scale)
            c.setFillColor(palette["fill"])
            if ieee:
                c.circle(cx - r * 0.55, cy, r, stroke=1, fill=1)
                c.circle(cx + r * 0.55, cy, r, stroke=1, fill=1)
                c.circle(cx - r * 0.55, cy, r, stroke=1, fill=0)
                c.circle(cx + r * 0.55, cy, r, stroke=1, fill=0)
            else:
                c.circle(cx, cy + r * 0.55, r, stroke=1, fill=1)
                c.circle(cx, cy - r * 0.55, r, stroke=1, fill=1)
                c.circle(cx, cy + r * 0.55, r, stroke=1, fill=0)
                c.circle(cx, cy - r * 0.55, r, stroke=1, fill=0)
        elif kind == "external_grid":
            c.setStrokeColor(accent)
            c.setFillColor(palette["fill"])
            c.circle(cx, cy, max(10.0, 26 * scale), stroke=1, fill=1)
            c.setFillColor(accent)
            c.setFont("Helvetica-Bold", fs)
            c.drawCentredString(cx, cy - fs / 3, "EXT")
        elif kind in ("generator", "pv", "motor"):
            c.setFillColor(palette["fill"])
            c.circle(cx, cy, max(10.0, 26 * scale), stroke=1, fill=1)
            c.setFillColor(ink)
            c.setFont("Helvetica-Bold", fs + 1)
            glyph = "G" if kind == "generator" else ("M" if kind == "motor" else "~")
            c.drawCentredString(cx, cy - fs / 3, glyph)
        elif kind == "storage":
            c.setFillColor(palette["fill"])
            c.rect(cx - 30 * scale, cy - 20 * scale, 60 * scale, 40 * scale, stroke=1, fill=1)
            c.setFillColor(ink)
            c.setFont("Helvetica-Bold", fs)
            c.drawCentredString(cx, cy - fs / 3, "BESS")
        elif kind == "load":
            c.setFillColor(palette["fill"])
            p = c.beginPath()
            p.moveTo(cx - 24 * scale, cy + 18 * scale)
            p.lineTo(cx + 24 * scale, cy + 18 * scale)
            p.lineTo(cx, cy - 20 * scale)
            p.close()
            c.drawPath(p, stroke=1, fill=1)
            c.setFillColor(ink)
        elif kind == "shunt":
            c.setFillColor(palette["fill"])
            c.rect(cx - 18 * scale, cy - 17 * scale, 36 * scale, 34 * scale, stroke=1, fill=1)
            c.setFillColor(ink)
        elif kind == "switch":
            sw_kind = str(getattr(el, "kind", "CB") or "CB").upper()
            instrument = str(getattr(el, "instrument", "") or "").upper()
            closed = is_closed(el)
            gx, gy = node.get("dir", (0.0, 1.0))
            vx, vy = gx, -gy  # grid y-down -> PDF y-up
            vnorm = math.hypot(vx, vy) or 1.0
            vx, vy = vx / vnorm, vy / vnorm
            px, py = -vy, vx
            half_len = _switch_half_length(scale)
            half_w = max(5.0, 10 * scale)
            p1x, p1y = cx - half_len * vx, cy - half_len * vy
            p2x, p2y = cx + half_len * vx, cy + half_len * vy

            c.setStrokeColor(ink if closed else accent)
            if sw_kind == "FUSE":
                if closed:
                    c.setFillColor(palette["fill"])
                    p = c.beginPath()
                    p.moveTo(p1x - half_w * px, p1y - half_w * py)
                    p.lineTo(p2x - half_w * px, p2y - half_w * py)
                    p.lineTo(p2x + half_w * px, p2y + half_w * py)
                    p.lineTo(p1x + half_w * px, p1y + half_w * py)
                    p.close()
                    c.drawPath(p, stroke=1, fill=1)
                    c.line(p1x, p1y, p2x, p2y)
                else:
                    c.circle(p1x, p1y, max(1.8, 2.5 * scale), stroke=1, fill=1)
                    c.circle(p2x, p2y, max(1.8, 2.5 * scale), stroke=1, fill=1)
                    blade_x = p1x + half_len * 1.45 * vx + half_len * 0.9 * px
                    blade_y = p1y + half_len * 1.45 * vy + half_len * 0.9 * py
                    c.line(p1x, p1y, blade_x, blade_y)
            elif sw_kind == "DS":
                c.setFillColor(ink if closed else palette["bg"])
                c.circle(p1x, p1y, max(1.8, 2.4 * scale), stroke=1, fill=1)
                c.circle(p2x, p2y, max(1.8, 2.4 * scale), stroke=1, fill=1)
                tick = max(4.0, 7.0 * scale)
                c.line(p2x - tick * px, p2y - tick * py, p2x + tick * px, p2y + tick * py)
                if closed:
                    c.line(p1x, p1y, p2x, p2y)
                else:
                    blade_x = p1x + half_len * 1.4 * vx + half_len * 0.95 * px
                    blade_y = p1y + half_len * 1.4 * vy + half_len * 0.95 * py
                    c.line(p1x, p1y, blade_x, blade_y)
            elif sw_kind == "LBS":
                if closed:
                    c.setFillColor(palette["fill"])
                    c.rect(cx - half_w, cy - half_w, 2 * half_w, 2 * half_w, stroke=1, fill=1)
                    c.line(p1x, p1y, p2x, p2y)
                else:
                    c.setFillColor(palette["bg"])
                    c.rect(cx - half_w, cy - half_w, 2 * half_w, 2 * half_w, stroke=1, fill=1)
                    c.circle(p1x, p1y, max(1.5, 2.0 * scale), stroke=1, fill=0)
                    c.circle(p2x, p2y, max(1.5, 2.0 * scale), stroke=1, fill=0)
            else:  # CB
                if closed:
                    if ieee:
                        c.setFillColor(palette["fill"])
                        c.rect(cx - half_w, cy - half_w, 2 * half_w, 2 * half_w, stroke=1, fill=1)
                        c.line(cx - half_w, cy - half_w, cx + half_w, cy + half_w)
                        c.line(cx - half_w, cy + half_w, cx + half_w, cy - half_w)
                    else:
                        c.setFillColor(ink)
                        c.rect(cx - half_w, cy - half_w, 2 * half_w, 2 * half_w, stroke=1, fill=1)
                        c.setStrokeColor(palette["fill"])
                        c.line(cx - half_w * 0.55, cy - half_w * 0.55, cx + half_w * 0.55, cy + half_w * 0.55)
                        c.setStrokeColor(ink)
                else:
                    c.setFillColor(palette["bg"])
                    c.rect(cx - half_w, cy - half_w, 2 * half_w, 2 * half_w, stroke=1, fill=1)
                    c.circle(cx - half_w * 0.45 * vx, cy - half_w * 0.45 * vy, max(1.4, 1.8 * scale), stroke=1, fill=0)
                    c.circle(cx + half_w * 0.45 * vx, cy + half_w * 0.45 * vy, max(1.4, 1.8 * scale), stroke=1, fill=0)
            if instrument == "CT":
                r = max(7.0, 11 * scale)
                c.circle(cx - r * 0.6, cy - half_w - r - 2 * scale, r, stroke=1, fill=0)
                c.circle(cx + r * 0.6, cy - half_w - r - 2 * scale, r, stroke=1, fill=0)
            elif instrument == "PT":
                r = max(7.0, 11 * scale)
                iy = cy - half_w - r - 2 * scale
                c.circle(cx, iy, r, stroke=1, fill=0)
                c.setFont("Helvetica-Bold", max(6.0, fs - 1))
                c.drawCentredString(cx, iy - (fs - 1) / 3, "V")
                c.setFont("Helvetica-Bold", fs)
            c.setFillColor(ink if closed else accent)
            c.setFont("Helvetica-Bold" if not closed else "Helvetica", max(5.5, fs - 0.5))
            sw_label = label if closed else f"{label} [OPEN]"
            if abs(vy) >= abs(vx):
                c.drawString(cx + half_w + 4, cy - fs / 3, sw_label)
            else:
                c.drawCentredString(cx, cy - half_w - fs - 3, sw_label)
            continue
        else:
            c.rect(cx - 30 * scale, cy - 20 * scale, 60 * scale, 40 * scale, stroke=1, fill=0)
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", fs)
        c.drawCentredString(cx, y0 - fs - 2, label)

    c.setFillColor(muted)
    c.setFont("Helvetica", 8)
    c.drawString(margin, 20, "VoltEngine · vector SLD export (PDF) · schematic — not to scale")
    c.showPage()
    c.save()
    return buf.getvalue()
