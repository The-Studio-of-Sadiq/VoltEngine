"""NFPA 70E-style arc-flash equipment labels as a PDF sheet (A4).

Renders one label per bus from IEEE 1584-2018 result rows (see
checks/arc_flash_2018.py): nominal voltage, arc-flash boundary, incident
energy at the working distance, NFPA 70E PPE category with its minimum
arc rating, the clearing time with its source, and the governing calculation
case. Labels are engineering
estimates for review by a qualified person, not compliance certification.
"""

from __future__ import annotations

import html
import io
import math
from typing import Any

from xhtml2pdf import pisa

_CATEGORY_ARC_RATING = {"1": "4", "2": "8", "3": "25", "4": "40", ">4": ">40"}


_CLEARING_SOURCE = {
    "tcc": "from relay curve",
    "entered": "entered",
    "assumed": "assumed, can be longer",
    "default": "default, can be longer",
}


def _clearing_text(row: dict[str, Any]) -> str:
    """The time that belongs to the printed energy: that of the governing case."""
    time_s, source = row.get("clearing_time_s"), row.get("clearing_source")
    reduced_s = row.get("clearing_time_min_s")
    if row.get("governing_case") == "reduced" and reduced_s is not None:
        source = row.get("clearing_source_min") or (source if reduced_s == time_s else None)
        time_s = reduced_s
    if time_s is None:
        return "not stated"
    text = f"{float(time_s):.3g} s ({_CLEARING_SOURCE.get(str(source), 'source not stated')})"
    if row.get("exposure_limited"):
        text += ", limited to the exposure time"
    return text


def _category_key(category: str) -> str:
    text = str(category).strip()
    if text.startswith(">"):
        return ">4"
    return text[:1] if text[:1] in _CATEGORY_ARC_RATING else ">4"


def _label_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    labels = []
    for row in rows:
        energy = row.get("incident_energy_cal_cm2")
        if row.get("error") or energy is None or not math.isfinite(float(energy)):
            continue
        category = str(row.get("ppe_category", ""))
        labels.append(
            {
                "bus_id": row.get("bus_id", "?"),
                "bus_name": row.get("bus_name") or row.get("bus_id", "?"),
                "voltage_kv": row.get("voc_kv"),
                "boundary_mm": row.get("arc_flash_boundary_mm"),
                "boundary_ft": round(float(row["arc_flash_boundary_mm"]) / 304.8, 1) if row.get("arc_flash_boundary_mm") else None,
                "energy_cal": energy,
                "working_distance_mm": row.get("working_distance_mm"),
                "clearing": _clearing_text(row),
                "ppe_category": category,
                "arc_rating": _CATEGORY_ARC_RATING[_category_key(category)],
                "configuration": row.get("electrode_configuration", "VCB"),
                "governing": row.get("governing_case", "average"),
                "method": row.get("method", "IEEE 1584-2018 empirical model"),
            }
        )
    return labels


def _labels_html(labels: list[dict[str, Any]], grid_name: str, messages: list[str]) -> str:
    cells = []
    for label in labels:
        boundary = ""
        if label["boundary_mm"] is not None:
            boundary = f'{label["boundary_mm"]:.0f} mm ({label["boundary_ft"]} ft)'
        cells.append(
            "<td class=\"label-cell\">"
            "<div class=\"label-head\">ARC FLASH HAZARD</div>"
            f"<div class=\"label-name\">{html.escape(str(label['bus_name']))}</div>"
            f"<div class=\"label-sub\">{html.escape(str(label['bus_id']))} &middot; {label['voltage_kv']} kV &middot; {html.escape(str(label['configuration']))} electrodes</div>"
            "<table class=\"label-table\">"
            f"<tr><td>Arc-flash boundary</td><td class=\"v\">{boundary}</td></tr>"
            f"<tr><td>Incident energy at working distance</td><td class=\"v\">{label['energy_cal']} cal/cm&sup2;</td></tr>"
            f"<tr><td>Clearing time</td><td class=\"v\">{html.escape(label['clearing'])}</td></tr>"
            f"<tr><td>NFPA 70E PPE category</td><td class=\"v\">Category {html.escape(str(label['ppe_category']))}</td></tr>"
            f"<tr><td>Minimum arc rating</td><td class=\"v\">{label['arc_rating']} cal/cm&sup2;</td></tr>"
            "</table>"
            f"<div class=\"label-foot\">Governing case: {html.escape(str(label['governing']))}. {html.escape(str(label['method']))} "
            "estimate &mdash; verify by a qualified person before energized work.</div>"
            "</td>"
        )
    rows_html = ""
    for index in range(0, len(cells), 2):
        pair = cells[index:index + 2]
        if len(pair) == 1:
            pair.append("<td class=\"label-cell empty\"></td>")
        rows_html += f"<table class=\"sheet\"><tr>{''.join(pair)}</tr></table>"
    notes = "".join(f"<div class=\"note\">{html.escape(message)}</div>" for message in messages)
    title = html.escape(grid_name) if grid_name else "VoltEngine arc-flash labels"
    return (
        "<html><head><style>"
        "@page { size: A4; margin: 12mm; }"
        "body { font-family: Helvetica, sans-serif; font-size: 10pt; color: #20262D; }"
        "h1 { font-size: 14pt; margin: 0 0 4pt 0; }"
        ".sub { font-size: 9pt; color: #68737D; margin-bottom: 10pt; }"
        ".note { font-size: 9pt; font-weight: bold; margin-bottom: 4pt; }"
        "table.sheet { width: 100%; border-collapse: separate; border-spacing: 6pt; page-break-inside: avoid; }"
        ".label-cell { width: 50%; border: 1.5pt solid #20262D; border-radius: 4pt; padding: 0; vertical-align: top; }"
        ".label-cell.empty { border: none; }"
        ".label-head { background: #E8890C; color: #FFFFFF; font-weight: bold; font-size: 11pt; padding: 4pt 8pt; text-align: center; letter-spacing: 1pt; }"
        ".label-name { font-size: 12pt; font-weight: bold; padding: 6pt 8pt 0 8pt; }"
        ".label-sub { font-size: 8.5pt; color: #68737D; padding: 0 8pt 6pt 8pt; }"
        "table.label-table { width: 100%; border-collapse: collapse; font-size: 9pt; }"
        "table.label-table td { padding: 2.5pt 8pt; border-top: 0.5pt solid #E1E6EA; }"
        "table.label-table td.v { text-align: right; font-family: Courier, monospace; font-weight: bold; }"
        ".label-foot { font-size: 7.5pt; color: #68737D; padding: 5pt 8pt 7pt 8pt; }"
        "</style></head><body>"
        f"<h1>{title}</h1>"
        "<div class=\"sub\">NFPA 70E equipment labels from IEEE 1584-2018 incident-energy results. "
        "Boundaries are thermal arc-flash boundaries only (1.2 cal/cm&sup2;); shock boundaries are not shown.</div>"
        f"{notes}"
        f"{rows_html}"
        "</body></html>"
    )


def render_arc_flash_labels_pdf(
    rows: list[dict[str, Any]], *, grid_name: str = "", messages: list[str] | None = None
) -> bytes:
    """Render the label sheet PDF for 2018 result rows (error rows are skipped)."""
    labels = _label_rows(rows)
    if not labels:
        raise ValueError("No usable arc-flash rows to label (run the IEEE 1584-2018 study first).")
    html_text = _labels_html(labels, grid_name, messages or [])
    buffer = io.BytesIO()
    pisa.CreatePDF(html_text, dest=buffer)
    return buffer.getvalue()
