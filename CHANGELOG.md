# Changelog

All notable changes to VoltEngine. Versions follow the package version in
`core/pyproject.toml`; releases are tagged `vX.Y.Z-alpha.N` while in pre-alpha.

## 0.2.0-alpha.1 — 2026-12-15

Second pre-alpha. 76 commits since `v0.1.0-alpha.1`, landing the VoltGrid v1.1
model and the full study set in the web/desktop UI.

### Added

- **VoltGrid v1.1 schema**: three-winding transformers, induction and synchronous
  motors as fault sources, generator sequence/earthing/dynamics data, per-phase
  loads, reliability data, DC systems and IEEE 80 earthing grids.
- **Short-circuit depth**: ANSI C37.010 first-cycle / interrupting / 30-cycle duty
  (E/X and complex-Z paths, local/remote/NACD multiplying factors, 3ph/1ph/2ph),
  validated against PSS/E 36.7 references; IEC TR 60909-4 test network cases
  (3ph/1ph/2ph) and an RBTS Bus 2 reliability case — validation suite 42/42 PASS.
- **Earthing**: IEEE 80 design plus a two-layer soil model (Sullivan equivalent
  resistivity for grid resistance, ρ1 for mesh/step), validated against the
  IEEE Std 80 Annex B.5 published example.
- **DC systems**: IEEE 485 battery sizing with built-in published Kt tables
  (Eskom FCP lead-acid, Eskom NiCd, IEEE 485 Annex A), IEEE 946 charger sizing,
  radial DC drop/fault per path; DC + earthing editor in the Data tab.
- **Dynamics**: classical swing-equation engine (now honours `h_s`/`d_pu`),
  ANDES RMS with detailed GENROU machines + EXST1 exciter + TGOV1 governor when
  generator transient data is set, in-app ANDES runtime installer (install /
  detect / remove from the Studies tab), and a dq-flux EMT single-machine
  infinite-bus engine (`POST /studies/emt-smib`) with instantaneous va/ia
  waveforms. Rotor-angle/speed/bus-voltage plots for all three engines.
- **Studies**: contingency N-1, time series, OPF, SCOPF, PV/QV curves, DC load
  flow, PTDF and voltage sensitivities, harmonics (scan + IEEE 519), OpenDSS
  unbalanced load flow, PyPSA DER dispatch (8760 h) and hosting capacity,
  reliability indices, motor starting, arc flash (IEEE 1584-2018 + NFPA 70E
  labels), breaker duty, automatic cable sizing, line-constants calculator.
- **Protection**: relay/coordination-pair schema with IEC/IEEE TCC curves,
  generic protection presets, arc-flash clearing times from TCCs.
- **Interop**: PSS/E RAW v36 export (incl. CIMIND motors and 3W zero-sequence)
  and import with ELK auto-layout, CGMES import, DXF import/export, SLD
  SVG/PNG/PDF export, DOCX engineering report, BOM XLSX/CSV, compliance
  dashboard, editable pack rate cards, `.volt` project directories with pack
  install/rollback, Git branches + parameter diff, project search, and a
  guarded Python script terminal.
- **LLM panel**: BYOK OpenAI-compatible client, prompt-to-grid, narration,
  autofix preview and pack RAG over `/llm/*` endpoints.
- **Desktop**: onedir PyInstaller sidecar (fast startup, bundled core wheel for
  the ANDES installer), optional `VOLTENGINE_API_TOKEN` API auth, unsigned
  release-builds workflow.

### Fixed

- Reliability restoration now opens disconnectors at the faulted element's
  buses (Allan sectionalizing convention), matching RBTS published indices.
- PSS/E RAW dialect details (SBASE header, generator ZXG, 3W zero-sequence
  records) so the `ansi_3` oracle runs cleanly.
- 1ph minimum-case crash on grids without zero-sequence paths.

### Known limitations

- Code signing and macOS/Linux builds are deferred (GitHub issue #2).
- Manufacturer relay / breaker / fuse libraries wait on owner-supplied
  datasheets (GitHub issue #3); no branded values are fabricated.
- RAW re-import does not recreate Motor elements from CIMIND records.
- PyPSA/geopandas are excluded from the frozen sidecar by design.

## 0.1.0-alpha.1 — 2026-12-12

First pre-alpha: SLD editor, load flow and IEC 60909 short-circuit studies,
standards packs, Tauri desktop shell.
