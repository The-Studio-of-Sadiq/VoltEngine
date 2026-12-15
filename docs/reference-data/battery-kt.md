# Battery Kt tables (IEEE 485 / IEEE 1115 sizing)

Task_now Step 4 / GitHub issue #3. Kt(t) = rated capacity (Ah at the table's
base discharge rate, 25 °C, to the stated end-of-discharge voltage) divided by
the current the cell can deliver for t minutes. VoltEngine stores the built-in
tables in `core/src/voltengine/solvers/kt_tables.py` (listed at
`GET /studies/dc-system/kt-tables`); a battery sizes against, in order:
`battery.kt_curve` (manufacturer table entered by the user), the named
`battery.kt_table`, the recommended table for its chemistry/end voltage, then
the Peukert approximation.

## Sources

### Eskom Standard 240-57649110 Rev. 1 — "Sizing of DC Systems for Substation Applications"

Primary source, transcribed from the published PDF (Eskom tender bulletin
FileID 373945, retrieved 2026-12-15).

- **Appendix D — FCP range lead-acid cells at 25 °C.** Kt at end voltages
  1.60 / 1.65 / 1.70 / 1.75 / 1.80 / 1.85 V/cell, durations 5 min … 24 h.
  Kt(600 min) = 10.00 at every end voltage, so the base rating is the 10 h
  capacity (C10). Cross-checked against the standard's own Table 8 (p.17,
  1.75 V/cell), which matches Appendix D exactly. Table names:
  `eskom-fcp-160` … `eskom-fcp-185`.
- **Appendix B — nickel-cadmium cells.** Two ranges: "Vantage" (medium
  performance, end voltages 1.00/1.05/1.10/1.14 V) and "L-range" (low
  performance, 1.00/1.02/1.05/1.10/1.14 V). Kt(300 min) = 5.00 → C5 base.
  Table names: `eskom-vantage-nicd-100` … `-114`,
  `eskom-lrange-nicd-100` … `-114`.
  Caveats: the 30 min and 240 min rows of the published table could not be
  transcribed unambiguously (extraction ambiguity) and are omitted — sizing
  interpolates log-log between 10/45 min and 180/300 min. Two cells look
  anomalous in the source itself and are transcribed as printed: Vantage
  1.10 V at 300 min Kt = 5.33, and L-range 1.14 V Kt slightly below Vantage
  1.14 V at 90/120 min.

### IEEE Std 485-2020, Annex A — worked example cell

Hypothetical "XYZ" cell used in the standard's sizing example, 1.75 V/cell:
1 min 0.77, 30 min 1.44, 60 min 2.00, 90 min 2.46, 120 min 2.91,
150 min 3.33, 180 min 3.72. Table name `ieee485-annex-a-175`. This is a
worked-example cell, not a product; it is included because it is the curve
most engineers meet first. (Values as tabulated in secondary summaries of
Annex A; the standard itself is paywalled.)

### Tiza Group — "typical" lead-acid curve

Tiza's battery-sizing tool publishes a typical curve derived from the
constant-current discharge tables of C&D Technologies DCU and KCR (vented,
25 °C) and EnerSys PowerSafe DDm (VRLA, 20 °C), based on the 8 h capacity to
1.75 V/cell. Published typical values used here: Kt(1 min) = 0.65,
Kt(60 min) = 1.85, Kt(240 min) = 4.90 (table `typical-lead-acid-175`, C8
base). Tiza reports the across-cell ranges at 1.75 V/cell as 0.53–0.82
(1 min), 1.65–2.13 (1 h) and 4.56–4.88 (4 h), i.e. roughly ±5 % on an 8 h
duty cycle and ±10 % on a 2 h cycle — the uncertainty a user accepts when no
manufacturer table is entered. Source: tizagrp.com/en/tools/battery-sizing
(retrieved 2026-12-15).

## Selection rules in VoltEngine

- `battery.kt_curve` (user-entered manufacturer data) always wins.
- `battery.kt_table` names a built-in table explicitly; the UI labels each
  with its source. Unknown names are rejected at sizing time.
- Otherwise the recommended table is the Eskom FCP table nearest to
  `v_cell_end` (lead-acid, within 0.03 V) or the Eskom Vantage NiCd table
  nearest to `v_cell_end` (within 0.03 V). Outside those windows the Peukert
  approximation applies and is flagged in the assumptions.
- Required Ah is expressed at the table's base rate (FCP C10, NiCd C5,
  typical-lead-acid C8). If `battery.capacity_rate_h` differs, the sizing
  assumptions say so — set it to the table base before comparing installed Ah.
- Li-ion keeps its Ah/energy method (no Kt), per IEEE 485 scope.

## Still open (issue #3)

- Manufacturer-specific curves (relay/breaker/fuse/cable libraries) remain
  blocked on owner-supplied datasheets (`docs/manufacturer-presets.md`).
- NiCd 30/240 min rows and a Parté/OPzS-class tubular lead-acid table were
  not found in a usable published form; the FCP/Vantage defaults cover
  flooded stationary cells.
