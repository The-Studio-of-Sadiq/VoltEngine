"""DXF export (C5): VoltGrid -> DXF (R2010) schematic for CAD tooling.

Export-only scope: this module converts a VoltGrid to a DXF document as
text or file. It deliberately does NOT implement DXF import; import
round-trip is future work.

Optional dependency: ``ezdxf`` (lazy import; missing -> RuntimeError with
install hint). Coordinates are canvas units (pixels-ish); ``scale``
multiplies layout coordinates and symbol sizes, ``units`` must be ``"mm"``
(the only supported unit for the DXF header).
"""

from __future__ import annotations

import io
import math
from typing import Any

from voltengine.reporting.sld_routes import has_place, plan_wires, symbols_on
from voltengine.solvers.bus_fusion import is_closed

_INSTALL_HINT = 'pip install "voltengine[dxf]"'

_LAYER_COLORS = {
    "VE-BUS": 7,
    "VE-LINE": 8,
    "VE-EQUIPMENT": 9,
    "VE-TEXT": 3,
    "VE-ANNOTATION": 5,
}


def _import_ezdxf():
    try:
        import ezdxf
    except ImportError as exc:  # pragma: no cover - exercised only w/o dep
        raise RuntimeError(
            f"ezdxf is required for DXF export: {_INSTALL_HINT} — note the "
            f"packaged desktop sidecar excludes the DXF stack by design "
            f"(installer size), so this export is available in the "
            f"Python/API install only (original error: {exc})"
        ) from exc
    return ezdxf


# --------------------------------------------------------------------------- positions


def _layout_pos(el: Any):
    """Element layout position (x, y) or None when the element has no layout."""
    layout = getattr(el, "layout", None)
    if layout is None:
        return None
    x = getattr(layout, "x", None)
    y = getattr(layout, "y", None)
    if x is None or y is None:
        return None
    return (float(x), float(y))


def _fallback_pos(index: int) -> tuple[float, float]:
    """Deterministic fallback placement, mirroring the SLD docx helper."""
    return ((index % 6) * 300.0, (index // 6) * 220.0)


# --------------------------------------------------------------------------- dxf helpers


def _add_text(msp, text: str, point: tuple[float, float], *, layer: str, height: float):
    ent = msp.add_text(text, dxfattribs={"layer": layer, "height": height})
    ent.dxf.insert = (point[0], point[1])
    return ent


def _add_rect(msp, center: tuple[float, float], half_w: float, half_h: float, layer: str):
    pts = [
        (center[0] - half_w, center[1] - half_h),
        (center[0] + half_w, center[1] - half_h),
        (center[0] + half_w, center[1] + half_h),
        (center[0] - half_w, center[1] + half_h),
    ]
    return msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})


# --------------------------------------------------------------------------- export


def grid_to_dxf_text(grid: Any, *, scale: float = 1.0, units: str = "mm") -> tuple[str, list[str]]:
    """Build a DXF R2010 document for ``grid`` and return (text, notes).

    ``units`` supports ``"mm"`` only; anything else raises ValueError.
    """
    if units != "mm":
        raise ValueError(f"unsupported units {units!r}: only 'mm' is supported")
    ezdxf = _import_ezdxf()

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    try:
        doc.units = 4
    except Exception:
        pass

    msp = doc.modelspace()
    for name, color in _LAYER_COLORS.items():
        layer = doc.layers.add(name)
        layer.dxf.color = color

    notes: list[str] = []

    # Bus positions & spans (layout or deterministic fallback, Y flipped for CAD Y-up).
    bus_pos: dict[str, tuple[float, float]] = {}
    bus_spans: dict[str, tuple[float, float, float]] = {}
    for index, bus in enumerate(grid.buses):
        kind = getattr(bus, "kind", "busbar")
        layout = getattr(bus, "layout", None)
        width_raw = getattr(layout, "width", None) if layout is not None else None
        width = float(width_raw) if width_raw else (20.0 if kind == "node" else 180.0)
        pos = _layout_pos(bus)
        if pos is None:
            fx, fy = _fallback_pos(index)
            cx, cy = fx, -fy
            x0, x1 = cx - width / 2.0, cx + width / 2.0
            notes.append(
                f"bus {bus.id}: missing layout, used fallback position "
                f"({fx:g}, {fy:g})"
            )
        else:
            x0 = pos[0]
            x1 = x0 + width
            cx = (x0 + x1) / 2.0
            cy = -(pos[1] + 32.0)
        bus_pos[bus.id] = (cx, cy)
        if kind != "node":
            bus_spans[bus.id] = (x0, x1, cy)

    def elem_pos(el: Any, index: int) -> tuple[float, float]:
        pos = _layout_pos(el)
        if pos is not None:
            return (pos[0] + 58.0, -(pos[1] + 43.0))
        bus_id = getattr(el, "bus", None)
        if bus_id is not None and bus_id in bus_pos:
            base = bus_pos[bus_id]
            return (base[0] + 40.0 * (index % 4), base[1] - 40.0 * ((index // 4) % 4))
        fx, fy = _fallback_pos(index)
        notes.append(
            f"element {el.id}: missing layout, used fallback position "
            f"({fx:g}, {fy:g})"
        )
        return (fx, -fy)

    # Buses: horizontal bar (LWPOLYLINE, VE-BUS) spanning [x0, x1], or small dot for connection nodes.
    for bus in grid.buses:
        pos = bus_pos[bus.id]
        if getattr(bus, "kind", "busbar") == "node":
            msp.add_circle(center=pos, radius=5.0 * scale, dxfattribs={"layer": "VE-BUS"})
            _add_text(
                msp,
                bus.name or bus.id,
                (pos[0] + 7.0 * scale, pos[1] + 6.0 * scale),
                layer="VE-TEXT",
                height=7.0 * scale,
            )
        else:
            x0, x1, cy = bus_spans[bus.id]
            _add_rect(msp, ((x0 + x1) / 2.0, cy), max((x1 - x0) / 2.0, 10.0 * scale), 4.0 * scale, "VE-BUS")
            label = f"{bus.name or bus.id} ({bus.vn_kv:g} kV)"
            _add_text(msp, label, (x0, cy + 10.0 * scale), layer="VE-TEXT", height=12.0 * scale)

    # One wire per connection. A three-winding unit without a place of its own is in the middle of its buses.
    equipment = {
        kind: [(el, elem_pos(el, index)) for index, el in enumerate(items)]
        for kind, items in (
            ("load", grid.loads),
            ("motor", getattr(grid, "motors", [])),
            ("generator", grid.generators),
            ("static_generator", grid.static_generators),
            ("storage", grid.storages),
            ("shunt", grid.shunts),
            ("external_grid", grid.external_grids),
        )
    }
    points: dict[Any, tuple[float, float]] = {
        bid: pos for bid, pos in bus_pos.items() if bid not in bus_spans
    }
    links: list[tuple] = [(("line", ln.id), ln.from_bus, ln.to_bus) for ln in grid.lines]
    links += [(("transformer", tr.id), tr.hv_bus, tr.lv_bus) for tr in grid.transformers]
    for tr3 in getattr(grid, "transformers3w", []):
        ends = [b for b in (tr3.hv_bus, tr3.mv_bus, tr3.lv_bus) if b in bus_pos]
        if ends:
            points["transformer3w", tr3.id] = elem_pos(tr3, 0) if has_place(tr3) else (
                sum(bus_pos[b][0] for b in ends) / len(ends),
                sum(bus_pos[b][1] for b in ends) / len(ends),
            )
            links += [(("transformer3w", tr3.id, b), b, ("transformer3w", tr3.id)) for b in ends]
    for kind, items in equipment.items():
        for el, pos in items:
            points[kind, el.id] = pos
            links.append(((kind, el.id), el.bus, (kind, el.id)))
    links += [(("bus", sw.id), sw.bus, sw.element) for sw in grid.switches if sw.element_type == "bus"]
    # Switch symbols by wire: their place, and a gap in the wire where one is open.
    sw_groups: dict[tuple, list[tuple[int, Any]]] = {}
    for index, sw in enumerate(grid.switches):
        if sw.element_type == "bus":
            key = ("bus", sw.id)
        elif sw.element_type == "transformer3w":
            key = ("transformer3w", sw.element, sw.bus)
        else:
            key = (sw.element_type, sw.element)
        sw_groups.setdefault((key, sw.bus), []).append((index, sw))
    links = [link for link in links if all(end in bus_spans or end in points for end in link[1:])]
    step = 40.0
    on_wires = symbols_on(links, {end: len(group) for end, group in sw_groups.items()}, "transformer", step)
    # The routes are planned with y downwards, as in the other drawings, so that all three look the same.
    wires = {
        key: wire.flipped()
        for key, wire in plan_wires(
            links,
            {bid: (x0, x1, -y) for bid, (x0, x1, y) in bus_spans.items()},
            {pid: (x, -y) for pid, (x, y) in points.items()},
            on_wires,
        ).items()
    }
    line_ends = {ln.id: (ln.from_bus, ln.to_bus) for ln in grid.lines}
    trafo_ends = {tr.id: (tr.hv_bus, tr.lv_bus) for tr in grid.transformers}
    placed: list[tuple[Any, tuple[float, float], tuple[float, float]]] = []
    gaps: dict[tuple, list[tuple[tuple[float, float], float]]] = {}
    for (key, bus_id), group in sw_groups.items():
        wire = wires.get(key)
        ends = {"line": line_ends, "transformer": trafo_ends}.get(key[0], {}).get(key[1])
        for idx_in_group, (index, sw) in enumerate(group):
            if wire is None or (ends is not None and bus_id not in ends):
                placed.append((sw, elem_pos(sw, index), (0.0, 1.0)))
                continue
            if key[0] == "bus":
                pos, u = wire.middle()
            else:
                pos, u = wire.near_end(
                    ends is not None and bus_id != ends[0],
                    idx_in_group,
                    len(group),
                    until=wire.middle()[0] if key[0] == "transformer" else None,
                    step=step,
                )
            placed.append((sw, pos, u))
            if not is_closed(sw):
                room = min(math.dist(pos, end) for end in (wire.route[0], wire.route[-1]))
                gaps.setdefault(key, []).append((pos, min(14.0 * scale, room)))

    def draw_wire(key: tuple, layer: str) -> None:
        wire = wires.get(key)
        for piece in wire.without(gaps.get(key, [])) if wire is not None else []:
            if len(piece) == 2:
                msp.add_line(start=piece[0], end=piece[1], dxfattribs={"layer": layer})
            else:
                msp.add_lwpolyline(piece, dxfattribs={"layer": layer})

    # Lines: clamped attachment to bars (VE-LINE) + length label at midpoint.
    for line in grid.lines:
        if line.from_bus not in bus_pos or line.to_bus not in bus_pos:
            continue
        draw_wire(("line", line.id), "VE-LINE")
        mx, my = wires["line", line.id].middle()[0]
        _add_text(msp, f"{line.length_km:g} km", (mx, my - 12.0 * scale), layer="VE-TEXT", height=6.0 * scale)

    # Transformers: connection line (VE-EQUIPMENT) + circle at midpoint + TR label.
    for tr in grid.transformers:
        if tr.hv_bus not in bus_pos or tr.lv_bus not in bus_pos:
            continue
        draw_wire(("transformer", tr.id), "VE-EQUIPMENT")
        mid = wires["transformer", tr.id].middle()[0]
        msp.add_circle(center=mid, radius=28.0 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        _add_text(
            msp,
            f"TR {tr.id} {tr.sn_mva:g} MVA",
            (mid[0], mid[1] - 28.0 * scale - 12.0 * scale),
            layer="VE-TEXT",
            height=6.0 * scale,
        )

    # Three-winding transformers: 3 connections to centroid + 3 overlapping circles + TR3 label.
    for tr3 in getattr(grid, "transformers3w", []):
        center = points.get(("transformer3w", tr3.id))
        if center is None:
            continue
        for bid in (tr3.hv_bus, tr3.mv_bus, tr3.lv_bus):
            draw_wire(("transformer3w", tr3.id, bid), "VE-EQUIPMENT")
        r = 18.0 * scale
        for ox, oy in ((0.0, r * 0.62), (-r * 0.58, -r * 0.34), (r * 0.58, -r * 0.34)):
            msp.add_circle(center=(center[0] + ox, center[1] + oy), radius=r, dxfattribs={"layer": "VE-EQUIPMENT"})
        _add_text(
            msp,
            f"TR3 {tr3.name or tr3.id} {tr3.sn_hv_mva:g} MVA",
            (center[0], center[1] - 28.0 * scale - 12.0 * scale),
            layer="VE-TEXT",
            height=6.0 * scale,
        )

    # Loads: connect to bus + small circle + "L {p_mw} MW" label.
    for load, pos in equipment["load"]:
        draw_wire(("load", load.id), "VE-EQUIPMENT")
        msp.add_circle(center=pos, radius=14.0 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        _add_text(
            msp,
            f"L {load.p_mw:g} MW",
            (pos[0], pos[1] - 14.0 * scale - 12.0 * scale),
            layer="VE-TEXT",
            height=6.0 * scale,
        )

    # Motors: circle with M, connected to its busbar, with its name.
    for el, pos in equipment["motor"]:
        draw_wire(("motor", el.id), "VE-EQUIPMENT")
        msp.add_circle(center=pos, radius=20.0 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        _add_text(msp, "M", (pos[0] - 3.0 * scale, pos[1] - 4.0 * scale), layer="VE-TEXT", height=8.0 * scale)
        _add_text(
            msp,
            f"M {el.name or el.id} ({el.pn_mech_mw:g} MW)",
            (pos[0], pos[1] - 20.0 * scale - 12.0 * scale),
            layer="VE-TEXT",
            height=6.0 * scale,
        )

    # Generators / static generators / storage: connect to bus + circle + G/SG/BESS label.
    for el, pos in equipment["generator"]:
        draw_wire(("generator", el.id), "VE-EQUIPMENT")
        msp.add_circle(center=pos, radius=20.0 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        _add_text(
            msp,
            f"G {el.id} ({el.p_mw:g} MW)",
            (pos[0], pos[1] - 20.0 * scale - 12.0 * scale),
            layer="VE-TEXT",
            height=6.0 * scale,
        )
    for el, pos in equipment["static_generator"]:
        draw_wire(("static_generator", el.id), "VE-EQUIPMENT")
        msp.add_circle(center=pos, radius=20.0 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        _add_text(
            msp,
            f"SG {el.id} ({el.p_mw:g} MW)",
            (pos[0], pos[1] - 20.0 * scale - 12.0 * scale),
            layer="VE-TEXT",
            height=6.0 * scale,
        )
    for el, pos in equipment["storage"]:
        draw_wire(("storage", el.id), "VE-EQUIPMENT")
        msp.add_circle(center=pos, radius=20.0 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        _add_text(
            msp,
            f"BESS {el.id}",
            (pos[0], pos[1] - 20.0 * scale - 12.0 * scale),
            layer="VE-TEXT",
            height=6.0 * scale,
        )

    # Shunts: connect to bus + text marker at element position.
    for sh, pos in equipment["shunt"]:
        draw_wire(("shunt", sh.id), "VE-EQUIPMENT")
        _add_text(msp, f"SH {sh.id}", (pos[0], pos[1] - 12.0 * scale), layer="VE-TEXT", height=6.0 * scale)

    def _draw_switch_dxf(sw, pos: tuple[float, float], u: tuple[float, float]) -> None:
        closed = is_closed(sw)
        sw_kind = str(getattr(sw, "kind", "CB") or "CB").upper()
        ux, uy = u
        px, py = -uy, ux
        half_len = 14.0 * scale
        half_w = 10.0 * scale
        p1 = (pos[0] - half_len * ux, pos[1] - half_len * uy)
        p2 = (pos[0] + half_len * ux, pos[1] + half_len * uy)
        if sw_kind == "DS":
            msp.add_circle(center=p1, radius=2.5 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
            msp.add_circle(center=p2, radius=2.5 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
            tick = 6.0 * scale
            msp.add_line(
                start=(p2[0] - tick * px, p2[1] - tick * py),
                end=(p2[0] + tick * px, p2[1] + tick * py),
                dxfattribs={"layer": "VE-EQUIPMENT"},
            )
            if closed:
                msp.add_line(start=p1, end=p2, dxfattribs={"layer": "VE-EQUIPMENT"})
            else:
                blade_end = (
                    p1[0] + (half_len * 1.4) * ux + (half_len * 0.95) * px,
                    p1[1] + (half_len * 1.4) * uy + (half_len * 0.95) * py,
                )
                msp.add_line(start=p1, end=blade_end, dxfattribs={"layer": "VE-EQUIPMENT"})
        elif sw_kind == "FUSE":
            _add_rect(msp, pos, half_w, half_len * 0.85, "VE-EQUIPMENT")
            if closed:
                msp.add_line(start=p1, end=p2, dxfattribs={"layer": "VE-EQUIPMENT"})
            else:
                msp.add_circle(center=p1, radius=2.5 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
                msp.add_circle(center=p2, radius=2.5 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        else:
            _add_rect(msp, pos, half_w, half_w, "VE-EQUIPMENT")
            if closed:
                msp.add_line(
                    start=(pos[0] - half_w, pos[1] - half_w),
                    end=(pos[0] + half_w, pos[1] + half_w),
                    dxfattribs={"layer": "VE-EQUIPMENT"},
                )
                msp.add_line(
                    start=(pos[0] - half_w, pos[1] + half_w),
                    end=(pos[0] + half_w, pos[1] - half_w),
                    dxfattribs={"layer": "VE-EQUIPMENT"},
                )
            else:
                msp.add_circle(center=p1, radius=2.5 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
                msp.add_circle(center=p2, radius=2.5 * scale, dxfattribs={"layer": "VE-EQUIPMENT"})
        text = f"SW {sw.id}" if closed else f"SW {sw.id} (OPEN)"
        tx, ty = (pos[0] + half_w + 5.0 * scale, pos[1] - 3.0 * scale) if abs(uy) >= abs(ux) else (pos[0], pos[1] - half_w - 10.0 * scale)
        _add_text(msp, text, (tx, ty), layer="VE-TEXT", height=6.0 * scale)

    for sw, pos, u in placed:
        if sw.element_type == "bus":
            draw_wire(("bus", sw.id), "VE-LINE")
        _draw_switch_dxf(sw, pos, u)

    # External grids: connect to bus + square (LWPOLYLINE) + EXT label.
    for eg, pos in equipment["external_grid"]:
        draw_wire(("external_grid", eg.id), "VE-EQUIPMENT")
        side = 30.0 * scale
        _add_rect(msp, pos, side / 2.0, side / 2.0, "VE-EQUIPMENT")
        _add_text(msp, f"EXT {eg.id}", (pos[0], pos[1] - side - 12.0 * scale), layer="VE-TEXT", height=6.0 * scale)

    # Annotations: text at (x, y) on VE-ANNOTATION.
    for ann in grid.annotations:
        _add_text(msp, ann.text, (float(ann.x), -float(ann.y)), layer="VE-ANNOTATION", height=6.0 * scale)

    buffer = io.StringIO()
    doc.write(buffer)
    return buffer.getvalue(), notes


def write_dxf_file(grid: Any, path: Any, *, scale: float = 1.0) -> list[str]:
    """Write the DXF text for ``grid`` to ``path`` (utf-8); return notes."""
    text, notes = grid_to_dxf_text(grid, scale=scale)
    from pathlib import Path

    Path(path).write_text(text, encoding="utf-8")
    return notes


__all__ = ["grid_to_dxf_text", "write_dxf_file"]
