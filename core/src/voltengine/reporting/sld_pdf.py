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


def _edge_ports(na: dict, nb: dict) -> tuple[tuple[float, float], tuple[float, float]]:
    ax = na["x"] + na["w"] / 2
    ay = na["y"] + na["h"] if na["kind"] == "bus" else na["y"] + na["h"] / 2
    bx = nb["x"] + nb["w"] / 2
    by = nb["y"] if nb["kind"] != "bus" else nb["y"] + nb["h"] / 2
    return (ax, ay), (bx, by)


def _switch_segment(
    sw,
    nodes: dict[str, dict],
    lines_by_id: dict,
    trafos_by_id: dict,
    trafos3w_by_id: dict,
) -> tuple[tuple[float, float], tuple[float, float]] | None:
    bus_node = nodes.get(sw.bus)
    if bus_node is None:
        return None
    if sw.element_type == "line":
        ln = lines_by_id.get(sw.element)
        if ln is None or sw.bus not in (ln.from_bus, ln.to_bus):
            return None
        na, nb = nodes.get(ln.from_bus), nodes.get(ln.to_bus)
        if na is None or nb is None:
            return None
        p_from, p_to = _edge_ports(na, nb)
        return (p_from, p_to) if sw.bus == ln.from_bus else (p_to, p_from)
    if sw.element_type == "transformer":
        tr = trafos_by_id.get(sw.element)
        if tr is None or sw.bus not in (tr.hv_bus, tr.lv_bus):
            return None
        tr_node = nodes.get(tr.id)
        if tr_node is None:
            return None
        if sw.bus == tr.hv_bus:
            return _edge_ports(bus_node, tr_node)
        p_tr, p_lv = _edge_ports(tr_node, bus_node)
        return (p_lv, p_tr)
    if sw.element_type == "transformer3w":
        t3 = trafos3w_by_id.get(sw.element)
        if t3 is None or sw.bus not in (t3.hv_bus, t3.mv_bus, t3.lv_bus):
            return None
        t3_node = nodes.get(t3.id)
        if t3_node is None:
            return None
        if sw.bus in (t3.hv_bus, t3.mv_bus):
            return _edge_ports(bus_node, t3_node)
        p_t3, p_lv = _edge_ports(t3_node, bus_node)
        return (p_lv, p_t3)
    if sw.element_type == "bus":
        other = nodes.get(sw.element)
        if other is None:
            return None
        return _edge_ports(bus_node, other)
    return None


def _collect_nodes(grid: VoltGrid) -> dict[str, dict]:
    nodes: dict[str, dict] = {}
    for bus in grid.buses:
        nodes[bus.id] = {
            "kind": "bus", "el": bus, "x": bus.layout.x, "y": bus.layout.y,
            "w": float(bus.layout.width or 180.0), "h": _BUS_H,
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

    lines_by_id = {ln.id: ln for ln in grid.lines}
    trafos_by_id = {tr.id: tr for tr in grid.transformers}
    trafos3w_by_id = {t3.id: t3 for t3 in grid.transformers3w}
    sw_groups: dict[tuple, list] = {}
    for sw in grid.switches:
        key = (
            ("bus", tuple(sorted((sw.bus, sw.element))))
            if sw.element_type == "bus"
            else (sw.element_type, sw.element, sw.bus)
        )
        sw_groups.setdefault(key, []).append(sw)

    for group in sw_groups.values():
        count = len(group)
        for idx, sw in enumerate(group):
            seg = _switch_segment(sw, nodes, lines_by_id, trafos_by_id, trafos3w_by_id)
            if seg is None:
                layout = getattr(sw, "layout", None)
                x = float(getattr(layout, "x", 0.0) or 0.0)
                y = float(getattr(layout, "y", 0.0) or 0.0)
            else:
                start, end = seg
                dx, dy = end[0] - start[0], end[1] - start[1]
                dist = math.hypot(dx, dy)
                if sw.element_type == "bus":
                    if count == 1:
                        cx, cy = (start[0] + end[0]) / 2.0, (start[1] + end[1]) / 2.0
                    elif dist > 1e-6:
                        span = min(0.6, (44.0 * (count - 1)) / dist)
                        t = 0.5 + (idx / (count - 1) - 0.5) * span
                        cx, cy = start[0] + dx * t, start[1] + dy * t
                    else:
                        cx, cy = start[0] + (idx - (count - 1) / 2.0) * 48.0, start[1]
                elif dist > 1e-6:
                    offset0 = min(48.0, 0.25 * dist)
                    step = min(44.0, (0.65 * dist) / max(count, 1))
                    t = (offset0 + idx * step) / dist
                    cx, cy = start[0] + dx * t, start[1] + dy * t
                else:
                    cx, cy = start[0] + idx * 48.0, start[1]
                # Node boxes use top-left (x, y); switch centre lands at (cx, cy).
                x, y = cx - _NODE_W / 2.0, cy - _NODE_H / 2.0
            nodes[sw.id] = {"kind": "switch", "el": sw, "x": x, "y": y, "w": _NODE_W, "h": _NODE_H}
    return nodes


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


def _edges(grid: VoltGrid) -> list[tuple[str, str, str, str]]:
    edges: list[tuple[str, str, str, str]] = []
    for line in grid.lines:
        edges.append((line.id, line.from_bus, line.to_bus, line.name or line.id))
    for trafo in grid.transformers:
        edges.append((trafo.id, trafo.hv_bus, trafo.id, ""))
        edges.append((trafo.id, trafo.id, trafo.lv_bus, ""))
    for trafo3 in grid.transformers3w:
        edges.append((trafo3.id, trafo3.hv_bus, trafo3.id, ""))
        edges.append((trafo3.id, trafo3.mv_bus, trafo3.id, ""))
        edges.append((trafo3.id, trafo3.id, trafo3.lv_bus, ""))
    attach = [
        *grid.loads, *grid.motors, *grid.external_grids, *grid.generators,
        *grid.static_generators, *grid.storages, *grid.shunts,
    ]
    for el in attach:
        edges.append((el.id, el.bus, el.id, ""))
    for sw in grid.switches:
        if sw.element_type == "bus":
            edges.append((sw.id, sw.bus, sw.element, ""))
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
    nodes = _collect_nodes(grid)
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
    for edge_id, a_id, b_id, label in edges:
        na, nb = nodes.get(a_id), nodes.get(b_id)
        if na is None or nb is None:
            continue
        # Ports: bus bottom-centre <-> element nearest edge centre.
        (ax, ay), (bx, by) = _edge_ports(na, nb)
        c.line(X(ax), Y(ay), X(bx), Y(by))
        if label:
            c.setFillColor(muted)
            c.setFont("Helvetica", 8)
            c.drawString(X((ax + bx) / 2) + 4, Y((ay + by) / 2) - 3, label)
            c.setStrokeColor(wire)
        row = branch_results.get(edge_id)
        if row is not None and getattr(row, "loading_percent", None) is not None:
            c.setFillColor(accent)
            c.setFont("Helvetica", 8)
            c.drawString(X((ax + bx) / 2) + 4, Y((ay + by) / 2) + 8, f"{row.loading_percent:.0f}%")
            c.setStrokeColor(wire)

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
            c.circle(cx, cy + r * 0.62, r, stroke=1, fill=0)
            c.circle(cx - r * 0.58, cy - r * 0.34, r, stroke=1, fill=0)
            c.circle(cx + r * 0.58, cy - r * 0.34, r, stroke=1, fill=0)
        elif kind == "transformer":
            r = max(10.0, 24 * scale)
            if ieee:
                c.circle(cx - r * 0.55, cy, r, stroke=1, fill=0)
                c.circle(cx + r * 0.55, cy, r, stroke=1, fill=0)
            else:
                c.circle(cx, cy + r * 0.55, r, stroke=1, fill=0)
                c.circle(cx, cy - r * 0.55, r, stroke=1, fill=0)
        elif kind == "external_grid":
            c.setStrokeColor(accent)
            c.circle(cx, cy, max(10.0, 26 * scale), stroke=1, fill=0)
            c.setFillColor(accent)
            c.setFont("Helvetica-Bold", fs)
            c.drawCentredString(cx, cy - fs / 3, "EXT")
        elif kind in ("generator", "pv", "motor"):
            c.circle(cx, cy, max(10.0, 26 * scale), stroke=1, fill=0)
            c.setFont("Helvetica-Bold", fs + 1)
            glyph = "G" if kind == "generator" else ("M" if kind == "motor" else "~")
            c.drawCentredString(cx, cy - fs / 3, glyph)
        elif kind == "storage":
            c.rect(cx - 30 * scale, cy - 20 * scale, 60 * scale, 40 * scale, stroke=1, fill=0)
            c.setFont("Helvetica-Bold", fs)
            c.drawCentredString(cx, cy - fs / 3, "BESS")
        elif kind == "load":
            p = c.beginPath()
            p.moveTo(cx - 24 * scale, cy + 18 * scale)
            p.lineTo(cx + 24 * scale, cy + 18 * scale)
            p.lineTo(cx, cy - 20 * scale)
            p.close()
            c.drawPath(p, stroke=1, fill=0)
        elif kind == "shunt":
            c.rect(cx - 18 * scale, cy - 17 * scale, 36 * scale, 34 * scale, stroke=1, fill=0)
        elif kind == "switch":
            sw_kind = str(getattr(el, "kind", "CB") or "CB").upper()
            instrument = str(getattr(el, "instrument", "") or "").upper()
            half_w, half_h = 22 * scale, 12 * scale
            if sw_kind == "FUSE":
                c.rect(cx - half_w, cy - half_h, 2 * half_w, 2 * half_h, stroke=1, fill=0)
                c.line(cx - half_w, cy - half_h, cx + half_w, cy + half_h)
                c.line(cx - half_w, cy + half_h, cx + half_w, cy - half_h)
            elif sw_kind == "DS":
                c.line(cx, cy - half_h - 8 * scale, cx, cy)
                c.line(cx, cy, cx + half_w, cy + half_h + 4 * scale)
                if ieee:
                    c.line(cx + half_w - 8 * scale, cy + half_h + 4 * scale, cx + half_w + 8 * scale, cy + half_h + 4 * scale)
            elif sw_kind == "LBS":
                c.rect(cx - half_w, cy - half_h, 2 * half_w, 2 * half_h, stroke=1, fill=0)
                if ieee:
                    c.line(cx, cy - half_h, cx, cy + half_h)
                else:
                    c.line(cx - half_w * 0.6, cy - half_h, cx + half_w * 0.6, cy + half_h)
            else:  # CB
                if ieee:
                    c.rect(cx - half_w, cy - half_h, 2 * half_w, 2 * half_h, stroke=1, fill=0)
                    c.line(cx - half_w, cy - half_h, cx + half_w, cy + half_h)
                    c.line(cx - half_w, cy + half_h, cx + half_w, cy - half_h)
                else:
                    c.setFillColor(ink)
                    c.rect(cx - half_w, cy - half_h, 2 * half_w, 2 * half_h, stroke=1, fill=1)
                    c.setFillColor(palette["fill"])
                    c.line(cx - half_w * 0.6, cy - half_h * 0.6, cx + half_w * 0.6, cy + half_h * 0.6)
                    c.setFillColor(ink)
            if instrument == "CT":
                r = max(7.0, 11 * scale)
                c.circle(cx - r * 0.6, cy - half_h - r - 2 * scale, r, stroke=1, fill=0)
                c.circle(cx + r * 0.6, cy - half_h - r - 2 * scale, r, stroke=1, fill=0)
            elif instrument == "PT":
                r = max(7.0, 11 * scale)
                iy = cy - half_h - r - 2 * scale
                c.circle(cx, iy, r, stroke=1, fill=0)
                c.setFont("Helvetica-Bold", max(6.0, fs - 1))
                c.drawCentredString(cx, iy - (fs - 1) / 3, "V")
                c.setFont("Helvetica-Bold", fs)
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
