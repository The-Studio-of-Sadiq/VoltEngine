"""DXF import (C5): DXF schematic -> VoltGrid draft.

Pragmatic schematic import, not a full electrical DXF dialect: LINE
endpoints and polyline vertices become buses, LINEs / polyline segments
become lines with *default* electrical parameters (warned in the report),
TEXT/MTEXT become annotations, and CIRCLE equipment symbols are counted
and skipped (a circle has no terminal topology to recover). DXF drawings
carrying our own VE-* layers (see dxf_export) round-trip best: closed
VE-BUS rectangles import as one bus at their centroid.

Default line parameters are placeholders for a draft diagram — they must
be reviewed against the real cable/line data before running studies.
Optional dependency: ``ezdxf``.
"""

from __future__ import annotations

import io
import math
from typing import Any

from voltengine.cgm.models import Annotation, Bus, Line, NodeLayout, VoltGrid

_INSTALL_HINT = 'pip install "voltengine[dxf]"'

# Draft defaults (documented placeholders, not equipment data).
_DEFAULT_R_OHM_PER_KM = 0.1
_DEFAULT_X_OHM_PER_KM = 0.08
_DEFAULT_MAX_I_KA = 0.2


def _import_ezdxf():
    try:
        import ezdxf
    except ImportError as exc:  # pragma: no cover - exercised only w/o dep
        raise RuntimeError(
            f"ezdxf is required for DXF import: {_INSTALL_HINT} (original error: {exc})"
        ) from exc
    return ezdxf


def parse_dxf_text(
    text: str,
    *,
    default_vn_kv: float = 11.0,
    units_per_km: float = 1000.0,
    grid_id: str = "imported-dxf",
    length_km_floor: float = 0.01,
) -> tuple[VoltGrid, dict]:
    """Parse DXF text into a draft VoltGrid plus an import report.

    ``units_per_km`` converts drawing distance to kilometres (default:
    1 drawing unit = 1 m, so a 300-unit span imports as 0.3 km).
    """
    ezdxf = _import_ezdxf()
    try:
        doc = ezdxf.read(io.StringIO(text))
    except Exception as exc:
        raise ValueError(f"invalid DXF document: {exc}") from exc

    msp = doc.modelspace()
    warnings: list[str] = []
    skipped: dict[str, int] = {}

    buses: list[Bus] = []
    bus_by_point: dict[tuple[int, int], str] = {}
    lines: list[Line] = []
    annotations: list[Annotation] = []

    def bus_at(x: float, y: float) -> str:
        key = (round(x), round(y))
        existing = bus_by_point.get(key)
        if existing is not None:
            return existing
        bus_id = f"bus-{len(buses) + 1:03d}"
        buses.append(
            Bus(id=bus_id, name=bus_id, vn_kv=default_vn_kv,
                layout=NodeLayout(x=float(x), y=float(y)))
        )
        bus_by_point[key] = bus_id
        return bus_id

    def add_line(p1: tuple[float, float], p2: tuple[float, float]) -> None:
        b1, b2 = bus_at(*p1), bus_at(*p2)
        if b1 == b2:
            skipped["degenerate_line"] = skipped.get("degenerate_line", 0) + 1
            return
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        length_km = max(dist / units_per_km, length_km_floor) if units_per_km > 0 else length_km_floor
        lines.append(
            Line(
                id=f"line-{len(lines) + 1:03d}",
                name="",
                from_bus=b1,
                to_bus=b2,
                length_km=length_km,
                r_ohm_per_km=_DEFAULT_R_OHM_PER_KM,
                x_ohm_per_km=_DEFAULT_X_OHM_PER_KM,
                max_i_ka=_DEFAULT_MAX_I_KA,
            )
        )

    for ent in msp:
        kind = ent.dxftype()
        try:
            if kind == "LINE":
                add_line(
                    (ent.dxf.start.x, ent.dxf.start.y),
                    (ent.dxf.end.x, ent.dxf.end.y),
                )
            elif kind == "LWPOLYLINE":
                pts = [(float(p[0]), float(p[1])) for p in ent.get_points()]
                closed = bool(ent.closed) if hasattr(ent, "closed") else False
                if closed and len(pts) >= 3:
                    cx = sum(p[0] for p in pts) / len(pts)
                    cy = sum(p[1] for p in pts) / len(pts)
                    bus_at(cx, cy)
                elif len(pts) >= 2:
                    for a, b in zip(pts, pts[1:]):
                        add_line(a, b)
                else:
                    skipped["LWPOLYLINE"] = skipped.get("LWPOLYLINE", 0) + 1
            elif kind in ("TEXT", "MTEXT"):
                label = ent.dxf.text if kind == "TEXT" else ent.text
                insert = ent.dxf.insert
                annotations.append(
                    Annotation(
                        id=f"ann-{len(annotations) + 1:03d}",
                        text=str(label),
                        x=float(insert.x),
                        y=float(insert.y),
                    )
                )
            else:
                skipped[kind] = skipped.get(kind, 0) + 1
        except Exception as exc:  # one bad entity must not kill the import
            warnings.append(f"skipped malformed {kind} entity: {exc}")

    if not buses:
        raise ValueError("DXF import found no buses (no LINE/polyline geometry)")

    if lines:
        warnings.append(
            "line parameters are draft defaults "
            f"(r={_DEFAULT_R_OHM_PER_KM:g} ohm/km, x={_DEFAULT_X_OHM_PER_KM:g} ohm/km, "
            f"max_i={_DEFAULT_MAX_I_KA:g} kA, vn={default_vn_kv:g} kV on all buses); "
            "review before running studies"
        )

    grid = VoltGrid(
        id=grid_id,
        name="Imported DXF",
        description="Draft diagram imported from DXF (C5); electrical defaults need review.",
        buses=buses,
        lines=lines,
        annotations=annotations,
    )
    report = {
        "warnings": warnings,
        "skipped_sections": skipped,
        "counts": {
            "buses": len(buses),
            "lines": len(lines),
            "annotations": len(annotations),
        },
    }
    return grid, report


def parse_dxf_file(path: Any, **kwargs: Any) -> tuple[VoltGrid, dict]:
    """Read ``path`` as DXF text and parse it (see :func:`parse_dxf_text`)."""
    from pathlib import Path

    return parse_dxf_text(Path(path).read_text(encoding="utf-8", errors="replace"), **kwargs)


__all__ = ["parse_dxf_text", "parse_dxf_file"]
