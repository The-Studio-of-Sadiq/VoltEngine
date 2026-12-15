"""Published IEEE 485 / IEEE 1115 capacity-rating (Kt) tables for battery sizing.

Kt(t) is the ratio of the cell's rated capacity (Ah at the table's base
discharge rate, 25 °C, to the stated end-of-discharge voltage) to the current
the cell can deliver for t minutes. Every table here is transcribed from a
published source recorded in ``docs/reference-data/battery-kt.md``:

* Eskom Standard 240-57649110 Rev. 1, Appendix D — FCP-range lead-acid cells
  at 25 °C, end voltages 1.60–1.85 V/cell (base rate C10: Kt(600 min) = 10.00).
* Eskom Appendix B — nickel-cadmium "Vantage" (medium performance) and
  "L-range" (low performance) cells, end voltages 1.00–1.14 V/cell (base C5).
  The 30 min and 240 min rows are omitted: the published table's extraction
  is ambiguous there; log-log interpolation between 10/45 min and 180/300 min
  covers them.
* IEEE Std 485-2020 Annex A worked example — a hypothetical XYZ cell at
  1.75 V/cell (illustration, not a product).
* Tiza Group "typical" lead-acid curve — median behaviour of C&D DCU/KCR
  (vented) and EnerSys PowerSafe DDm (VRLA) cells at 1.75 V/cell, C8 base,
  as published by Tiza (typical Kt 0.65 at 1 min, 1.85 at 1 h, 4.9 at 4 h;
  cell-to-cell ranges noted in the reference doc).

These tables are defaults for feasibility/design sizing. For procurement and
final design, replace them with the selected manufacturer's discharge table
(``battery.kt_curve`` takes precedence).
"""

from __future__ import annotations

# Eskom Appendix D (FCP lead-acid, 25 °C). Durations in minutes.
_FCP_MIN = [5, 10, 15, 20, 30, 45, 60, 120, 180, 300, 360, 480, 600, 720, 840, 1080, 1440]
_FCP_KT: dict[float, list[float]] = {
    1.60: [0.60, 0.73, 0.80, 0.96, 1.29, 1.57, 2.00, 3.17, 4.18, 5.98, 6.81, 8.53, 10.0, 12.0, 14.0, 18.0, 24.0],
    1.65: [0.65, 0.79, 0.91, 1.02, 1.29, 1.57, 2.00, 3.17, 4.18, 5.98, 6.81, 8.53, 10.0, 12.0, 14.0, 18.0, 24.0],
    1.70: [0.71, 0.93, 1.01, 1.12, 1.29, 1.57, 2.00, 3.17, 4.18, 5.98, 6.81, 8.53, 10.0, 12.0, 14.0, 18.0, 24.0],
    1.75: [0.91, 1.01, 1.16, 1.29, 1.47, 1.69, 2.00, 3.17, 4.18, 5.98, 6.81, 8.53, 10.0, 12.0, 14.0, 18.0, 24.0],
    1.80: [1.01, 1.16, 1.29, 1.42, 1.72, 2.00, 2.34, 3.40, 4.18, 5.98, 6.81, 8.53, 10.0, 12.0, 14.0, 18.0, 24.0],
    1.85: [1.32, 1.37, 1.42, 1.60, 1.90, 2.59, 2.87, 3.68, 4.51, 6.15, 7.03, 8.53, 10.0, 12.0, 14.0, 18.0, 24.0],
}

# Eskom Appendix B (NiCd). Durations in minutes; seconds rows converted.
_NICD_MIN = [1 / 60, 10 / 60, 0.5, 1, 5, 10, 45, 60, 90, 120, 180, 300, 480, 600]
_NICD_VANTAGE: dict[float, list[float]] = {
    1.00: [0.31, 0.38, 0.45, 0.49, 0.66, 0.73, 1.16, 1.31, 1.70, 2.11, 3.08, 5.0, 8.0, 10.0],
    1.05: [0.36, 0.46, 0.53, 0.60, 0.81, 0.94, 1.36, 1.48, 1.86, 2.29, 3.20, 5.0, 8.0, 10.0],
    1.10: [0.45, 0.57, 0.67, 0.76, 1.05, 1.23, 1.67, 1.82, 2.29, 2.67, 3.48, 5.33, 8.0, 10.0],
    1.14: [0.53, 0.69, 0.83, 0.96, 1.29, 1.51, 2.16, 2.35, 2.96, 3.33, 4.00, 5.0, 8.0, 10.0],
}
_NICD_LRANGE: dict[float, list[float]] = {
    1.00: [0.54, 0.65, 0.73, 0.79, 0.95, 1.07, 1.49, 1.64, 1.97, 2.32, 3.14, 5.0, 7.86, 10.0],
    1.02: [0.57, 0.69, 0.75, 0.84, 1.02, 1.14, 1.53, 1.69, 2.04, 2.36, 3.14, 5.0, 7.86, 10.0],
    1.05: [0.63, 0.76, 0.83, 0.93, 1.13, 1.25, 1.59, 1.73, 2.11, 2.41, 3.24, 5.0, 7.86, 10.0],
    1.10: [0.76, 0.92, 1.00, 1.13, 1.36, 1.43, 1.71, 1.83, 2.18, 2.52, 3.24, 5.24, 8.46, 10.0],
    1.14: [0.92, 1.09, 1.20, 1.37, 1.68, 1.91, 2.31, 2.48, 2.84, 3.13, 3.79, 5.50, 8.46, 10.0],
}

_ESKOM = "Eskom Std 240-57649110 Rev. 1"


def _family(prefix: str, minutes: list[float], by_vend: dict[float, list[float]], chemistry: str,
            base_rate_h: float, cells: str) -> dict[str, dict]:
    return {
        f"{prefix}-{int(round(v * 100)):03d}": {
            "chemistry": chemistry,
            "v_cell_end": v,
            "capacity_rate_h": base_rate_h,
            "points": [[m, k] for m, k in zip(minutes, by_vend[v])],
            "source": f"{_ESKOM} ({cells}, 25 °C)",
        }
        for v in sorted(by_vend)
    }


KT_TABLES: dict[str, dict] = {
    **_family("eskom-fcp", _FCP_MIN, _FCP_KT, "lead_acid_vla", 10.0, "Appendix D, FCP lead-acid"),
    **_family("eskom-vantage-nicd", _NICD_MIN, _NICD_VANTAGE, "nicd", 5.0, "Appendix B, Vantage NiCd (medium)"),
    **_family("eskom-lrange-nicd", _NICD_MIN, _NICD_LRANGE, "nicd", 5.0, "Appendix B, L-range NiCd (low)"),
    "ieee485-annex-a-175": {
        "chemistry": "lead_acid_vla",
        "v_cell_end": 1.75,
        "capacity_rate_h": None,
        "points": [[1, 0.77], [30, 1.44], [60, 2.00], [90, 2.46], [120, 2.91], [150, 3.33], [180, 3.72]],
        "source": "IEEE Std 485-2020 Annex A worked example (hypothetical XYZ cell, 1.75 V/cell)",
    },
    "typical-lead-acid-175": {
        "chemistry": "lead_acid_vla",
        "v_cell_end": 1.75,
        "capacity_rate_h": 8.0,
        "points": [[1, 0.65], [60, 1.85], [240, 4.90]],
        "source": "Tiza Group typical curve (median of C&D DCU/KCR vented and EnerSys PowerSafe DDm VRLA, C8 base, 1.75 V/cell)",
    },
}

# Chemistries each table family may serve (a vented-cell table is also a
# reasonable feasibility default for VRLA when no manufacturer data exists).
_SERVES = {
    "lead_acid_vla": {"lead_acid_vla", "lead_acid_vrla"},
    "lead_acid_vrla": {"lead_acid_vrla"},
    "nicd": {"nicd"},
}


def get_kt_table(name: str) -> dict:
    try:
        return KT_TABLES[name]
    except KeyError:
        raise ValueError(
            f"Unknown kt_table {name!r}; available built-in tables: {', '.join(sorted(KT_TABLES))}"
        ) from None


def list_kt_tables() -> list[dict]:
    return [{"name": name, **table} for name, table in sorted(KT_TABLES.items())]


def recommended_kt_table(chemistry: str, v_cell_end: float) -> str | None:
    """Closest published table for this chemistry/end voltage, or None.

    Lead-acid: Eskom FCP table nearest to ``v_cell_end`` when within 0.03 V.
    NiCd: Eskom Vantage (medium performance) nearest within 0.03 V.
    """
    families = []
    if chemistry in ("lead_acid_vla", "lead_acid_vrla"):
        families = [name for name in KT_TABLES if name.startswith("eskom-fcp-")]
    elif chemistry == "nicd":
        families = [name for name in KT_TABLES if name.startswith("eskom-vantage-nicd-")]
    best: tuple[float, str] | None = None
    for name in families:
        diff = abs(KT_TABLES[name]["v_cell_end"] - v_cell_end)
        if diff <= 0.03 and (best is None or diff < best[0]):
            best = (diff, name)
    return best[1] if best else None


def kt_points_for(battery) -> tuple[list[tuple[float, float]] | None, str | None]:
    """(points, table name) for a battery: explicit curve handled by caller.

    Returns the named built-in table's points, else the recommended table's.
    """
    name = getattr(battery, "kt_table", None)
    if name:
        table = get_kt_table(name)
        return [(float(m), float(k)) for m, k in table["points"]], name
    rec = recommended_kt_table(battery.chemistry, battery.v_cell_end)
    if rec:
        table = KT_TABLES[rec]
        return [(float(m), float(k)) for m, k in table["points"]], rec
    return None, None


def table_serves_chemistry(table: dict, chemistry: str) -> bool:
    return chemistry in _SERVES.get(table["chemistry"], {table["chemistry"]})
