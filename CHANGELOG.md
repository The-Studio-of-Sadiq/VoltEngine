# Changelog

All notable changes to VoltEngine. Versions follow the package version in
`core/pyproject.toml`; releases are tagged `vX.Y.Z-alpha.N` while in pre-alpha.

## Unreleased

### Important

- **Arc flash, IEEE 1584-2002**: earlier results were far too low, often by 2
  to 7 times. Run them again. The API and the MCP tool use this edition unless
  told otherwise; the app uses the 2018 edition. Causes: bolted instead of
  arcing current, a unit factor of 4.184, and wrong distance factors and gaps.

- **Stability**: earlier results were too favourable for networks with an
  external grid that has a fault level. Run them again.
- **Relay coordination**: check pairs again when a transformer lies between the
  relays or supplies run in parallel.

### Fixed

- **Relay coordination**: each relay is read at the current it really measures.
  The plot shows all curves at one voltage, named on the axis.
- **Stability**: the external grid uses its entered fault level. ANDES no longer
  stops or calls a stable machine unstable after a nearly bolted fault.
- **Harmonics**: motors are included.
- **Optimal power flow, security study, N-1 and PyPSA** use the MW limit of a
  generator. The condensers of IEEE 14 give no active power any more.
- **Security study**: a branch at exactly 100 % is not overloaded, and prices
  entered for solar count.
- **Arc flash 2002** takes the equipment type. A system counts as grounded only
  when the network shows it; otherwise the energy is about 30 % higher.
- **Arc flash**: busbars joined by a closed bus switch share an entered clearing
  time.
- **Study cases** keep the longest exposure time of an arc-flash study.
- **Imports**: three-winding transformers keep their vector group; an assumed
  one is marked until you confirm it.
- **Arc flash**: a busbar outside the range of the method gets a message and no
  energy, instead of stopping the study or showing a wrong number. Typical
  values from 601 V to 1 kV are those of low-voltage equipment. The entered
  time for the reduced arcing current also works for the 2002 edition.
- **IEC short circuit**: several generators, grids and motors on one busbar each
  count with their own R/X. The order no longer matters and the peak current is
  no longer too low.
- **Relays on a generator** see the current of that generator.
- **OpenDSS**: IEEE 14 and IEEE 39 agree with the balanced load flow. Entered
  zero-sequence impedances of transformers are used.
- **Stability**: benchmark generators have realistic ratings, and two machines
  without a grid count as out of step when they end up more than 180 degrees
  apart.
- **Imports**: a transformer without a vector group gets one that fits its phase
  shift. It is marked as assumed until you confirm it in the transformer editor.
- **Arc flash**: clearing times come from each relay at its own share of the
  arcing current. Relays can name the circuit they protect. A time that is not
  certain is marked "assumed".
- **Motors** are included in the DC load flow, OpenDSS, PyPSA, ANDES, security,
  reliability and time-series studies. Synchronous motors draw their entered
  power instead of holding the voltage at 1.0 p.u.
- **IEC maximum fault**: synchronous motors feed the fault.
- **Security study and N-1**: three-winding transformers, slack generator
  ratings and generator outages are checked.
- **Stability**: machines that lose synchronism together are reported, and the
  entered inertia, damping and reactances are used. The app now applies a fault.
- **OpenDSS and three-phase load flow**: vector groups, no-load losses and
  several supplies are modelled; what cannot be modelled is refused.
- **Harmonics (IEEE 519)** no longer assumes a fault current of 25 kA.
- **PSS/E RAW**: load scaling, synchronous motors and transformer phase shifts
  survive export and import.

### Changed

- Files that name the circuit of a relay, or give a generator a MW limit, cannot
  be opened by older versions.
- **Languages**: texts are kept in one file per language, so a new language needs
  no code change and missing texts fall back to English. "Explain issues" follows
  the language of the app. The Bengali texts were corrected by a native speaker.
- An earth fault behind an imported transformer without a vector group can now be
  0 kA, because no earthing is invented. A message names the transformer.
- Study results change for networks with motors. See
  `docs/design/engineering-depth-plan.md`.

## 0.3.0-alpha.1 — 2026-12-15

Third pre-alpha. Implements the feasible `remaining_task.md` gaps from the
0.2.0 audit (code signing and manufacturer/ETAP/LLM-live items remain blocked
on owner-supplied material — see Known limitations).

### Added

- **Validation depth (V1)**: second PSS/E load-flow network — IEEE 14-bus RAW
  round-trip case `ieee14_psse_lf` (worst |dV| ~2e-6 p.u. vs PSS/E 36.7.1) —
  plus PSS/E branch-flow goldens for savnw (34 branches, worst |dP| 0.0003 MW)
  and ieee14 (20 branches, worst |dP| 0.053 MW), locked in by golden tests.
  Validation suite is now **43 cases, all PASS**.
- **Performance budgets (H5)**: 1000-bus IEC short-circuit (<120 s), IEEE
  39-bus classical dynamics (<30 s) and IEEE 80 earthing design (<10 s) budgets
  codified in `core/tests/test_perf_scale.py`.
- **Studies**: harmonics phasor frequency-scan mode (`method="phasor"`,
  per-order angles, validated injection orders; screening stays default);
  LP-based SCOPF (`scipy.optimize.linprog` preventive + corrective redispatch,
  re-screened on the AC model) alongside the heuristic engine; diagnostics
  routes (`api/routes_diagnostics.py`).
- **Catalog & packs (F6/E6/E2)**: 20 ordinary records in `pack-iec-global`
  (Cu/Al XLPE small cables, 100–6300 kVA transformers, MCCB/ACB/VCB to 6300 A),
  all labelled `typical` with interpolated rates marked for supplier quotation;
  six regional child packs — `pack-bd-rajuk`, `pack-bd-dpdc`, `pack-bd-desco`,
  `pack-eu-en50160`, `pack-in-cea`, `pack-gcc-dewa` — each with its own
  compliance template (registry relocked; CEA/GCC numeric limits carry
  verify-edition notes rather than asserted values). `GET /packs` now exposes
  each pack's `dir` for the rates editor.
- **Web**: FUSE switch kind and CT/PT `instrument` markers (schema + glyphs);
  SLD PDF now honours the IEC/IEEE `symbol_style` toggle (was always IEC);
  saved dynamics fault scenarios in the Studies tab; EN/BN chrome i18n
  (major strings, toolbar toggle); one-click autofix apply (validated patch,
  undoable); `docs/getting-started.md`, `docs/user-guide.md` and three sample
  projects (industrial MV, residential LV, solar plant — each validated to
  load and converge).
- **MCP**: mutating tools `add_element` / `update_element` / `remove_element`,
  gated behind `VOLTENGINE_MCP_WRITE=1`.
- **Desktop security (H10)**: the Tauri shell now generates a per-launch API
  token, injects it into the sidecar environment and hands it to the web UI
  (`api_token` command), so a token-protected sidecar is the default in the
  packaged app; a Rust panic hook appends to `voltengine-panic.log` in the app
  log dir (local file only, no telemetry).
- **Docs/audit**: `docs/formula-review.md` (internal V3 review of arc flash,
  TCC and ANSI C37 against published worked examples — external review and
  ETAP examples still pending) and `docs/accessibility.md` (H6 audit with
  honest gaps: canvas not yet keyboard/screen-reader operable).

### Changed

- Validation suite 42 → 43 cases; web 119 → 120 unit tests; core test count at
  release: 558 passed, 7 skipped.
- Pack count 3 → 9 (see above); `test_api` pack-set expectation updated.

### Known limitations (unchanged, blocked)

- Installer remains **unsigned** (no certificate; GitHub issue #2) — expect a
  SmartScreen warning ("More info → Run anyway").
- Manufacturer-branded relay/breaker/cable data still not included (issue #3);
  shipped values are generic/`typical` or interpolated and labelled as such.
- LLM features are BYOK and verified only against fake transports (no live
  provider key tested); ETAP worked examples (V2) and a PSS/E short-circuit
  duty oracle corpus remain outstanding.
- macOS/Linux builds: `release-builds.yml` workflow exists; first runner run
  is triggered with this release.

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
