"""DOCX engineering report (E5): SLD image, load flow, short circuit,
cable schedule, arc-flash results and compliance violations in one
Word document. Optional dependency: ``python-docx`` (lazy import).
"""

from __future__ import annotations

import io
import math
from typing import Any

from voltengine.cgm.models import VoltGrid
from voltengine.reporting.sld_routes import has_place, plan_wires, symbols_on
from voltengine.solvers.bus_fusion import is_closed


def _sld_png_bytes(grid: VoltGrid) -> bytes | None:
    """Schematic PNG reflecting busbars, connection nodes, switches, and equipment."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import patches
    except Exception:
        return None

    bus_geom: dict[str, dict[str, Any]] = {}
    for index, bus in enumerate(grid.buses):
        kind = getattr(bus, "kind", "busbar")
        layout = getattr(bus, "layout", None)
        x = getattr(layout, "x", None)
        y = getattr(layout, "y", None)
        width_raw = getattr(layout, "width", None)
        width = float(width_raw) if width_raw else (20.0 if kind == "node" else 140.0)
        if x is not None and y is not None:
            x0 = float(x)
            x1 = x0 + width
            cx = (x0 + x1) / 2.0
            cy = float(y) + 32.0
        else:
            cx, cy = (index % 4) * 220.0, (index // 4) * 160.0
            x0, x1 = cx - width / 2.0, cx + width / 2.0
        bus_geom[bus.id] = {
            "kind": kind,
            "cx": cx,
            "cy": cy,
            "x0": x0,
            "x1": x1,
            "el": bus,
        }
    if not bus_geom:
        return None

    # One wire per connection; two-winding transformers sit on the wire between their buses.
    bars = {bid: (g["x0"], g["x1"], g["cy"]) for bid, g in bus_geom.items() if g["kind"] != "node"}
    points: dict[Any, tuple[float, float]] = {
        bid: (g["cx"], g["cy"]) for bid, g in bus_geom.items() if bid not in bars
    }
    links: list[tuple] = [(("line", ln.id), ln.from_bus, ln.to_bus) for ln in grid.lines]
    links += [(("transformer", tr.id), tr.hv_bus, tr.lv_bus) for tr in grid.transformers]
    for t3 in grid.transformers3w:
        ends = [bus_geom[b] for b in (t3.hv_bus, t3.mv_bus, t3.lv_bus) if b in bus_geom]
        if ends:
            own = (float(t3.layout.x) + 58.0, float(t3.layout.y) + 43.0)
            points["transformer3w", t3.id] = own if has_place(t3) else (
                sum(g["cx"] for g in ends) / len(ends),
                sum(g["cy"] for g in ends) / len(ends),
            )
            links += [
                (("transformer3w", t3.id, g["el"].id), g["el"].id, ("transformer3w", t3.id)) for g in ends
            ]
    for el in (
        *grid.external_grids, *grid.generators, *grid.static_generators, *grid.loads,
        *grid.motors, *grid.storages, *grid.shunts,
    ):
        layout = getattr(el, "layout", None)
        if layout is not None and layout.x is not None and layout.y is not None:
            points["equipment", el.id] = (float(layout.x) + 58.0, float(layout.y) + 43.0)
            links.append((("equipment", el.id), el.bus, ("equipment", el.id)))
    links += [(("bus", sw.id), sw.bus, sw.element) for sw in grid.switches if sw.element_type == "bus"]
    sw_groups: dict[tuple, list] = {}
    for sw in grid.switches:
        if sw.element_type == "bus":
            key: tuple = ("bus", sw.id)
        elif sw.element_type == "transformer3w":
            key = ("transformer3w", sw.element, sw.bus)
        else:
            key = (sw.element_type, sw.element)
        sw_groups.setdefault((key, sw.bus), []).append(sw)
    links = [link for link in links if all(end in bars or end in points for end in link[1:])]
    on_wires = symbols_on(links, {end: len(group) for end, group in sw_groups.items()}, "transformer")
    wires = plan_wires(links, bars, points, on_wires)

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.set_aspect("equal")
    ax.invert_yaxis()
    ax.axis("off")

    # Size of the switch symbols.
    all_xs = [g["x0"] for g in bus_geom.values()] + [g["x1"] for g in bus_geom.values()]
    all_ys = [g["cy"] for g in bus_geom.values()]
    span_hint = max((max(all_xs) - min(all_xs)) if all_xs else 200.0, (max(all_ys) - min(all_ys)) if all_ys else 200.0, 200.0)
    sym_r = max(10.0, min(22.0, span_hint * 0.018))

    line_ends = {ln.id: (ln.from_bus, ln.to_bus) for ln in grid.lines}
    trafo_ends = {tr.id: (tr.hv_bus, tr.lv_bus) for tr in grid.transformers}
    placed = []
    gaps: dict[tuple, list[tuple[tuple[float, float], float]]] = {}
    for (key, bus_id), group in sw_groups.items():
        wire = wires.get(key)
        ends = {"line": line_ends, "transformer": trafo_ends}.get(key[0], {}).get(key[1])
        if wire is None or (ends is not None and bus_id not in ends):
            continue
        for index, sw in enumerate(group):
            if key[0] == "bus":
                pos, direction = wire.middle()
            else:
                pos, direction = wire.near_end(
                    ends is not None and bus_id != ends[0],
                    index,
                    len(group),
                    until=wire.middle()[0] if key[0] == "transformer" else None,
                )
            placed.append((sw, pos, direction))
            if not is_closed(sw):
                room = min(math.dist(pos, end) for end in (wire.route[0], wire.route[-1]))
                gaps.setdefault(key, []).append((pos, min(sym_r, room)))

    wire_styles = {
        "line": ("#5b6b7a", 1.2),
        "transformer": ("#2bb889", 1.6),
        "transformer3w": ("#2bb889", 1.6),
        "equipment": ("#64748b", 1.1),
        "bus": ("#475569", 1.6),
    }
    for key, wire in wires.items():
        wire_color, width = wire_styles[key[0]]
        for piece in wire.without(gaps.get(key, [])):
            ax.plot([p[0] for p in piece], [p[1] for p in piece], color=wire_color, lw=width, zorder=1)
        if key[0] == "transformer":
            ax.plot(*wire.middle()[0], marker="o", ms=12, mfc="#ffffff", mec="#2bb889", mew=1.6, zorder=2)
    for key, at in points.items():
        if key[0] == "transformer3w" and isinstance(key, tuple):
            ax.plot(*at, marker="o", ms=14, mfc="#ffffff", mec="#2bb889", mew=1.6, zorder=2)

    for sw, (mx, my), (ux, uy) in placed:
        closed = is_closed(sw)
        sw_kind = str(getattr(sw, "kind", "CB") or "CB").upper()
        px, py = -uy, ux

        color = "#20262d" if closed else "#c62828"
        if sw_kind == "DS":
            c1 = (mx - sym_r * ux, my - sym_r * uy)
            c2 = (mx + sym_r * ux, my + sym_r * uy)
            ax.plot([c1[0], c2[0]], [c1[1], c2[1]], "o", ms=3, color=color, zorder=4)
            if closed:
                ax.plot([c1[0], c2[0]], [c1[1], c2[1]], color=color, lw=1.8, zorder=4)
            else:
                bx = c1[0] + sym_r * 1.35 * ux + sym_r * 0.9 * px
                by = c1[1] + sym_r * 1.35 * uy + sym_r * 0.9 * py
                ax.plot([c1[0], bx], [c1[1], by], color=color, lw=1.8, zorder=4)
        else:
            rect = patches.Rectangle(
                (mx - sym_r * 0.75, my - sym_r * 0.75),
                sym_r * 1.5,
                sym_r * 1.5,
                facecolor=color if (closed and sw_kind == "CB") else "#ffffff",
                edgecolor=color,
                linewidth=1.5,
                zorder=4,
            )
            ax.add_patch(rect)
            if closed and sw_kind != "CB":
                ax.plot([mx - sym_r * ux, mx + sym_r * ux], [my - sym_r * uy, my + sym_r * uy], color=color, lw=1.3, zorder=5)
        if not closed:
            is_vert = abs(uy) >= abs(ux)
            lbl_xy = (mx + sym_r * 1.15, my) if is_vert else (mx, my + sym_r * 1.15)
            ax.annotate(
                f"{sw.name or sw.id} [OPEN]",
                lbl_xy,
                textcoords="offset points",
                xytext=(4, 0) if is_vert else (0, -4),
                ha="left" if is_vert else "center",
                va="center" if is_vert else "top",
                fontsize=6.5,
                color="#c62828",
                zorder=6,
            )

    # Equipment attachments (external grids, loads, generators, storages, motors, shunts)
    eq_groups = (
        ("EXT", "#0f6b54", "o", grid.external_grids),
        ("G", "#20262d", "o", grid.generators),
        ("~", "#20262d", "o", grid.static_generators),
        ("L", "#20262d", "v", grid.loads),
        ("M", "#20262d", "o", grid.motors),
        ("BESS", "#20262d", "s", grid.storages),
        ("SH", "#64748b", "s", grid.shunts),
    )
    for tag, eq_color, marker, items in eq_groups:
        for el in items:
            if el.bus not in bus_geom:
                continue
            if ("equipment", el.id) in points:
                ex, ey = points["equipment", el.id]
                ax.plot(ex, ey, marker=marker, ms=10, mfc="#ffffff", mec=eq_color, mew=1.4, zorder=3)
                lbl = (getattr(el, "name", "") or "").strip() or el.id
                ax.annotate(
                    lbl,
                    (ex, ey),
                    textcoords="offset points",
                    xytext=(0, -14),
                    ha="center",
                    fontsize=6.5,
                    color="#475569",
                    zorder=4,
                )

    for bus in grid.buses:
        g = bus_geom[bus.id]
        if g["kind"] == "node":
            ax.plot(g["cx"], g["cy"], marker="o", ms=5, color="#20262d", zorder=5)
        else:
            ax.plot([g["x0"], g["x1"]], [g["cy"], g["cy"]], color="#20262d", lw=4, solid_capstyle="butt", zorder=5)
            ax.annotate(
                bus.name or bus.id,
                (g["x0"], g["cy"]),
                textcoords="offset points",
                xytext=(0, 8),
                ha="left",
                fontsize=8,
            )

    fig.tight_layout()
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150)
    plt.close(fig)
    return buffer.getvalue()


def build_docx_report(
    grid: VoltGrid,
    *,
    pack: Any = None,
    lf: Any = None,
    sc: Any = None,
    arc_flash: Any = None,
    bom: dict[str, Any] | None = None,
    title: str | None = None,
) -> bytes:
    """Build the DOCX report as bytes.

    ``lf``/``sc``: StudyResults; when omitted, ``grid.results`` entries are
    used, else the studies are run. ``arc_flash``: dict with ``rows`` (or a
    bare list) of per-bus results, or ``grid.results["arc_flash"]``.
    ``bom``: output of ``reporting.bom.generate_bom`` (enables totals +
    cable schedule; without it, catalogued lines are grouped directly).
    """
    try:
        import docx
    except ImportError as exc:  # pragma: no cover - exercised only w/o dep
        raise RuntimeError(
            "python-docx is required for DOCX reports; install with: pip install python-docx"
        ) from exc

    from voltengine.reporting.compliance import (
        _build_load_flow_rows,
        _build_short_circuit_rows,
        _collect_violations,
    )
    from voltengine.solvers.studies import run_load_flow, run_short_circuit

    results = grid.results or {}
    if lf is None:
        lf = results.get("load_flow") or run_load_flow(grid)
    if sc is None:
        sc = results.get("short_circuit") or run_short_circuit(grid)
    if arc_flash is None:
        arc_flash = results.get("arc_flash")

    document = docx.Document()
    document.add_heading(title or grid.name or grid.id, level=0)
    document.add_paragraph("VoltEngine engineering report")

    meta = document.add_table(rows=0, cols=2)
    meta_rows = [
        ("Grid", f"{grid.id} ({grid.name or ''})".strip()),
        ("Base power", f"{grid.sn_mva:g} MVA"),
        ("Buses", str(len(grid.buses))),
        ("Lines", str(len(grid.lines))),
        ("Transformers", str(len(grid.transformers))),
        ("Loads", str(len(grid.loads))),
        ("Generators", str(len(grid.generators) + len(grid.static_generators))),
    ]
    if pack is not None:
        meta_rows.append(("Standards pack", f"{pack.id} {pack.version}"))
    for label, value in meta_rows:
        meta.add_row().cells[0].text = label
        meta.rows[-1].cells[1].text = value

    document.add_heading("Executive summary", level=1)
    violations = _collect_violations(lf, sc)
    document.add_paragraph(
        f"Load flow converged: {lf.converged}. Short circuit converged: {sc.converged}. "
        f"Compliance violations: {len(violations)}."
    )
    if bom:
        document.add_paragraph(
            f"BOM grand total ({bom.get('currency')}): "
            f"{bom.get('totals', {}).get('grand_total')}"
        )

    document.add_heading("Single-line diagram (schematic)", level=1)
    png = _sld_png_bytes(grid)
    if png:
        document.add_picture(io.BytesIO(png))
    else:
        document.add_paragraph("SLD image unavailable (matplotlib not installed).")

    document.add_heading("Load flow results", level=1)
    table = document.add_table(rows=1, cols=3)
    table.rows[0].cells[0].text = "Bus"
    table.rows[0].cells[1].text = "Voltage (pu)"
    table.rows[0].cells[2].text = "Max loading (%)"
    for row in _build_load_flow_rows(grid, lf):
        cells = table.add_row().cells
        cells[0].text = str(row["bus"])
        cells[1].text = "" if row["vm_pu"] is None else f"{row['vm_pu']:.4f}"
        cells[2].text = "" if row["loading_percent"] is None else f"{row['loading_percent']:.2f}"

    document.add_heading("Short-circuit results", level=1)
    table = document.add_table(rows=1, cols=3)
    table.rows[0].cells[0].text = "Bus"
    table.rows[0].cells[1].text = "Ik'' (kA)"
    table.rows[0].cells[2].text = "ip (kA)"
    for row in _build_short_circuit_rows(grid, sc):
        cells = table.add_row().cells
        cells[0].text = str(row["bus"])
        cells[1].text = "" if row["ikss_ka"] is None else f"{row['ikss_ka']:.3f}"
        cells[2].text = "" if row["ip_ka"] is None else f"{row['ip_ka']:.3f}"

    document.add_heading("Cable schedule", level=1)
    if bom:
        from voltengine.reporting.bom_export import bom_cable_schedule

        cable_rows = bom_cable_schedule(bom)
    else:
        cable_rows = [
            {
                "catalog_ref": line.catalog_ref,
                "description": line.name,
                "circuits_or_units": line.parallel,
                "total_quantity": round(line.length_km * 1000 * line.parallel, 1),
                "unit": "meter",
                "material_total": None,
            }
            for line in grid.lines
            if line.catalog_ref
        ]
    if cable_rows:
        table = document.add_table(rows=1, cols=5)
        for idx, header in enumerate(["Catalog ref", "Description", "Circuits", "Quantity", "Unit"]):
            table.rows[0].cells[idx].text = header
        for row in cable_rows:
            cells = table.add_row().cells
            cells[0].text = str(row["catalog_ref"])
            cells[1].text = str(row["description"])
            cells[2].text = str(row["circuits_or_units"])
            cells[3].text = str(row["total_quantity"])
            cells[4].text = str(row["unit"])
    else:
        document.add_paragraph("No catalogued cables in this grid.")

    document.add_heading("Arc-flash results", level=1)
    arc_rows = arc_flash.get("rows") if isinstance(arc_flash, dict) else arc_flash
    if arc_rows:
        from voltengine.reporting.labels import _clearing_text

        table = document.add_table(rows=1, cols=5)
        for idx, header in enumerate(
            ["Bus", "Incident energy (cal/cm2)", "Clearing time", "PPE category", "Working distance (mm)"]
        ):
            table.rows[0].cells[idx].text = header
        for row in arc_rows:
            cells = table.add_row().cells
            cells[0].text = str(row.get("bus") or row.get("bus_id") or "")
            cells[1].text = str(row.get("incident_energy_cal_cm2", row.get("error", "")))
            if row.get("error"):
                cells[2].text = ""
            else:
                clearing_row = (
                    row
                    if row.get("clearing_time_s") is not None or row.get("arc_duration_s") is None
                    else {**row, "clearing_time_s": row["arc_duration_s"]}
                )
                cells[2].text = _clearing_text(clearing_row)
            cells[3].text = str(row.get("ppe_category", ""))
            cells[4].text = str(row.get("working_distance_mm", ""))
        arc_messages = arc_flash.get("messages") if isinstance(arc_flash, dict) else None
        for msg in arc_messages or ():
            document.add_paragraph(str(msg))
    else:
        document.add_paragraph("Arc-flash study not run for this report.")

    document.add_heading("Compliance violations", level=1)
    if violations:
        table = document.add_table(rows=1, cols=3)
        table.rows[0].cells[0].text = "Scope"
        table.rows[0].cells[1].text = "Element"
        table.rows[0].cells[2].text = "Message"
        for violation in violations:
            cells = table.add_row().cells
            cells[0].text = str(violation.get("scope") or violation.get("rule_id") or "")
            cells[1].text = str(violation.get("element_id") or "")
            cells[2].text = str(violation.get("message") or "")
    else:
        document.add_paragraph("No violations recorded.")

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


__all__ = ["build_docx_report"]
