# VoltEngine — Remaining Tasks

> Working gap list derived from the PRD, roadmap, PSS/E benchmark and a live audit of the packaged desktop app.
> **Last updated:** 2026-12-15 (0.3.0 implementation pass on top of the `0.2.0-alpha.1` audit, HEAD `0028482` + WS1–WS5 workstreams) · **Baseline:** `main`, pre-alpha `v0.2.0-alpha.1` released; this pass targets `0.3.0-alpha.1`.
> **Sources:** `docs/VoltEngine_Execution_Plan_Features_UI-UX_Specification.md` §4, `docs/03_Tech_Stack_and_Components/01_Layer_by_Layer_Feature_Spec.md`, `docs/05_Business_and_Roadmap/02_6Month_Roadmap.md`, `docs/research/psse-feature-benchmark.md`, GitHub issue #1 (closed).
>
> **How to use:** mark items `[x]` only with test/release evidence. Keep the status board in `HANDOFF.md` in sync. Do not claim a feature in marketing until its validation item (§7) is also done.

---

## 1. Current state (do not redo)

**Closed in the first pre-alpha release (`v0.1.0-alpha.1`):**

- [x] **P0 — add/select crash.** Two WebView2 feedback loops fixed: position write-back now only from `onNodeDragStop`/`onSelectionDragStop`; selection now from `onNodeClick`/`onEdgeClick` (no `onSelectionChange` feedback). Added `ErrorBoundary` recovery panel. `1fc34e5`. Verified: add bus/load/transformer/note, select, drag, load benchmark — zero exceptions.
- [x] **P1 — benchmark 500 in packaged sidecar.** `benchmarks.py` now sets `_cases.pp_dir = pandapower.pp_dir` (PyInstaller `pandapower.__init__` path bug). `build-sidecar.ps1` smoke-tests all four benchmarks. `1fc34e5`. Bundled `/benchmarks/ieee9` → 200.
- [x] **P2/P3 — mini-map, frequency duplication, elapsed rounding, truthful Saved state.** `d278044`, with tests.
- [x] Sidecar rebuilt (132.91 MiB) and NSIS installer rebuilt (135.5 MiB); installer attached to the GitHub prerelease.
- [x] Core **147 passed**, web **32 passed**, web lint/build pass.
- [x] Repo transferred to `The-Studio-of-Sadiq/VoltEngine`; release history now lives there. Issue #1 closed.

**Audit context:** this repo has a credible deterministic core and a modern UI, but it is **not yet an ETAP/PSS®E peer**. The work below is about closing depth, workflow, validation and release maturity — not about adding more screening-level engines.

---

## 2. PRD MVP scorecard (18 bullets in the spec table)

Legend: `[x]` done · `[~]` partial · `[ ]` missing.

| # | Layer / MVP requirement | Status | Evidence / remaining gap |
|---|---|---|---|
| 1 | `.volt` project directory format (scenarios, packs) | [x] | `project/project.py`: `<name>.volt/` (project.json, scenarios/, reports/, packs/), atomic writes, single-file compat via `load_grid_any`. |
| 2 | Multi-tab workspace: SLD, Data Grid, TCC, Terminal | [x] | SLD + Data + TCC + workspace tabs + guarded Python/script terminal done (B5/B6, session 10). |
| 3 | Git branch, commit, visual JSON parameter diff | [x] | Branches + parameter diff core and web viewer (session 7). |
| 4 | Standards Pack Manager install/switch from repo | [x] | Install/update/validate/rollback from a local repo-checkout folder or .zip (`packs/installer.py`, `/packs/install|rollback|backups`), version/hash aware, backups kept; switch via existing pack dropdown. No network fetch — source is a local clone/folder. |
| 5 | Global `Ctrl+K` command palette | [x] | Implemented. |
| 6 | 100% offline desktop runtime | [x] | Tauri + local sidecar; no network dependency. |
| 7 | Switchable IEC 60617 / IEEE 315 symbol libraries (2W/3W, motors, breakers, BESS…) | [~] | IEC/IEEE switcher done (session 8): `SymbolStyle` in store (persisted `voltengine-symbols`, default IEC), toolbar toggle + palette entry; differing glyphs for CB/LBS/DS, motor-load (circle+M), IEEE side-by-side 2W transformer, bus node dot. 0.3.0 pass: switcher now also honoured by server SLD PDF (`symbol_style` plumbed to `render_sld_pdf`); FUSE switch kind + CT/PT `instrument` field added to schema with canvas glyphs. Still missing: dedicated 3W transformer glyph parity in IEEE style; transformer handles unchanged in IEEE (accepted simplification). |
| 8 | Orthogonal snap-to-port routing + live connectivity validation | [~] | Topology validation done (session 8): `model_check.dangling_bus/open_switch/islanded_generation` (core tests). Routing = React Flow smooth-step edges + grid snap (no dedicated SS7-style router). |
| 9 | Live result badges (p.u., %, kA) | [x] | Verified on canvas. |
| 10 | SVG / PDF vector SLD exports | [x] | SVG+PNG from canvas (`model/sldExport.ts`, session 7). PDF done (session 8): `reporting/sld_pdf.py` (reportlab, light/dark theme, optional load-flow overlay, A4/A3 auto-fit), `POST /sld/export-pdf`, web "SLD PDF" button + palette entry; `test_sld_pdf.py` 4 passed. |
| 11 | Balanced AC/DC Newton-Raphson load flow | [x] | AC (pandapower NR) + DC load flow core (`solvers/dc_load_flow.py`, session 7) with web Study action (session 8, `dc_load_flow` in `model/studies.ts`). |
| 12 | IEC 60909 + ANSI short circuit + breaker interrupting duty | [x] | IEC validated (TR 60909-4 cases); full ANSI C37.010 network reduction (`solvers/ansi_c37010.py` + PSS/E-derived MF grid) validated vs PSS/E 36.7 incl. 2ph faults, motors and 3W transformers (task_now 1b/1d); ANSI duty view in UI with breaker check. Legacy pandapower-path decrement fit (A6) remains only as the older adapter's screening path. |
| 13 | Automated cable sizing + voltage-drop checks | [x] | Done (session 7, A5): auto cable selection with ampacity/drop/SC checks + apply. |
| 14 | Zero-reentry BOM, multi-currency (USD/EUR/GBP/INR/BDT/AED), Excel/CSV | [x] | E1 currencies (session 7), E3 XLSX/CSV with grouped cable schedule + switchgear (session 7), E7 coverage/warnings (session 8); editable rates E2 (session 8/9). |
| 15 | Compliance reports from active pack templates | [x] | HTML + PDF for IEC/ANSI/BNBC (xhtml2pdf, not WeasyPrint). |
| 16 | Global IEC/ANSI baseline catalog, extensible via pack JSON, runtime validation | [x] | JSON catalogs (IEC/ANSI/BNBC packs); F1 decision: JSON retained over SQLite (`docs/catalog-decision.md`, revisit triggers documented); SHA-256 registry-locked, Pydantic-validated at load; web browse/search UI done. Catalog breadth/audit continues under F6. |
| 17 | Multi-language fault/overload/non-convergence explainer | [x] | Rule-based explainer EN + Bengali (`checks/explainer.py`, session 9) + LLM polish via BYOK panel (G1/G5, session 10); works with no provider key (rule-based mode). |
| 18 | Prompt-to-substation SLD generation with verification loop | [~] | `POST /llm/prompt-to-grid` with VoltGrid validation + load-flow convergence check and explicit Apply/Discard (G3, session 10). Live-provider verification pending a configured key (fake-transport tests only). |

**Score:** 15 done · 3 partial · 0 missing. (Partial: #7 symbols, #8 routing, #18 live-LLM verification.)

---

## 3. Remaining MVP work

### A. Protection & safety (highest commercial value)

- [~] **A1. TCC engine + coordination.** IEC 60255 + IEEE C37.112 curves, relay/fuse/MCCB, log-log plot, pickup/TMS sliders, CTI ≥ 0.30 s check. Acceptance: worked coordination example matches hand calc; UI renders and flags failures. — Relay curves + coordination done (session 7): `checks/tcc.py`, `POST /checks/tcc`, web TCC tab; IEC SI M=10 TMS=0.5 ≈ 1.485 s hand calc in `core/tests/test_tcc.py`; E2E PASS verdict renders. Fuse/MCCB curve data still missing (see F3). Simplification documented in code: downstream-bus fault current assumed through both relays.
- [x] **A2. Protection model in VoltGrid.** Additive schema for relays, CT ratios, curves, settings, coordination pairs; regenerate JSON schema/TS types; migration tests for old files. — Done (session 7): `Relay`/`CoordinationPair` on VoltGrid, schema+TS regenerated, unknown-bus refs rejected, backward-compat tests pass.
- [x] **A3. IEEE 1584-2018 arc flash.** Electrode configuration, gap, working distance, arcing current, incident energy, boundary, PPE category, labels. Replace or edition-switch the current **2002 screening** implementation (`checks/arc_flash.py`). Do not claim 2018 until validated. — Model done (session 7): `checks/arc_flash_2018.py` (all 5 electrode configurations, enclosure correction, average + reduced arcing-current cases, Lee above 15 kV, PPE category), edition-switch on `POST /checks/arc-flash` (default stays 2002), MCP pass-through, web study requests 2018. Validated against IEEE 1584-2018 Annex D.2 within 0.1% (Iarc,600 32.443 vs 32.449 kA; E 53.114 vs 53.156 J/cm²; AFB 2668 vs 2669 mm) plus an independent published 480 V walkthrough; `core/tests/test_arc_flash_2018.py` 11 passed. Clearing times from TCC curves added (session 7): `clearing_from_tcc: true` derives per-bus clearing (relay curve + breaker time) via `checks/tcc.py::clearing_times_from_relays`; labels are A4.
- [x] **A4. Arc-flash warning sticker generator** (PDF/SVG) for switchgear. — Done (session 7): `reporting/labels.py` + `POST /checks/arc-flash/labels` renders a 2-column PDF label sheet (boundary, incident energy, PPE category + minimum arc rating, governing case, qualified-person disclaimer) via xhtml2pdf; web Studies tab button downloads it after a 2018 run. Tests: labels endpoint (%PDF + attachment name), E2E label download.
- [x] **A5. Automatic cable sizing.** Ampacity + voltage drop + SC withstand, propose next size, apply with diff/undo. — Done (session 7): `checks/cable_sizing.py` + `POST /checks/cable-sizing` (LF+SC run server-side, candidates from pack cable catalogue family), web Studies action with current-vs-proposal table and Apply (store undo). Hand calcs + endpoint tests in `core/tests/test_cable_sizing.py` (163 core passed); E2E factory feeder ok. Limitation documented in report notes: no extra installation derating beyond pack rating.
- [x] **A6. ANSI C37.010 decrement/interrupting duty** and remove the "approximation only" limitation; validate against a worked example. — Done (session 7 + 2026-12-15): full C37.010 E/X solver in `solvers/ansi_c37010.py` (separate R/X reductions, momentary + interrupting networks, C37.010 NACD/MF curves on a PSS/E-derived grid, SLG `(2X1+X0)/3`, 2ph √3/2, induction/synchronous motors, 3W, 30-cycle `delayed_sym_ka`); the old screening fit is gone — `solvers/ansi_sc.py` delegates to the full solver and no legacy decrement fit remains. Validated vs PSS/E 36.7.1 on 13 ANSI cases (3ph/SLG/2ph, motors, 3W, 30-cycle): `ansi_mf_sweep` max dMF 0.000876, `ansi_motor_hand` exact (0.000000%), `factory_ansi_2ph` max |ΔI| 0.032%; web ANSI duty view (first-cycle, interrupting sym/asym, 30-cycle per bus + breaker check) done (task_now Step 2a). Core **576 passed + 7 skipped** (2026-12-24 full run); ANSI subset 15/15 validation + 18/18 unit, suite **42/42 PASS**.
- [x] **A7. Earthing/ground-grid check** (BNBC 1 Ω context) if in scope for target customers. — Done (session 7): `checks/earthing.py` screening (Sverak grid R, Dwight rod R, parallel combination, rods-needed count, 1 Ω default target), `POST /checks/earthing`, hand-calc tests in `test_earthing_tcc_clearing.py`. Screening only — no touch/step ratings.

### B. IDE / project workflow

- [x] **B1. `.volt` project directory format** (`project.json`, scenarios, pack pin, reports) with single-file compatibility. — Done (session 7): `project/project.py` + `/project/init|summary|scenario/*|pack/pin`; `core/tests/test_project_format.py`.
- [x] **B2. Project explorer** in the left sidebar (files/scenarios/packs), not just one implicit file. — Done (session 7): Project section in sidebar (scenarios open/set-active/delete/save/new, reports+packs in summary, create-project state), `model/project.ts` + 21 web tests.
- [x] **B3. Git branch + visual diff viewer** (parameter-level diff, canvas highlight of changed elements, commit from UI). — Done (session 7): core branches + `diff_grids`/`diff_against_ref` (`test_git_diff.py`); web Git section branch select/switch/create + diff-vs-HEAD panel whose changed/added rows select the element on canvas; commit-from-UI pre-existing.
- [x] **B4. Pack manager install/update** from `voltengine-standards` repo with validation, version pinning and rollback. — Done (session 7): `packs/installer.py` (`install_pack` folder/zip/folder-of-packs, manifest + entry-point validation, trial load, force-gated replace, `.backups/` rollback), project pack pin in `project.json`, web install/rollback controls. Source is a local checkout folder/zip (no network). Tests in `test_project_format.py`.
- [x] **B5. TCC tab + Python/script terminal** in the workspace drawer. — COMPLETE (session 10): TCC tab (session 7) + Python terminal: `project/script_runner.py` guarded in-process exec (builtins subset, import allowlist voltengine.*/math/json/statistics/collections/itertools, settrace step budget 200k + 30s timeout, stdout cap 20k; helpers grid/run_load_flow/run_short_circuit/explain_grid on a deep copy, mutated copy returned), `POST /project/run-script`, web Python-script section with output. `test_script_runner.py` 6 passed. Local trust boundary documented in module (same posture as rates editor; H10 token is the deployment control).
- [x] **B6. Multi-tab workspace** — open multiple grids/scenarios side by side. — Done (session 7): store workspace tabs (`openTab`/`switchTab`/`closeTab`, snapshot-on-switch, dirty dots, `store.test.ts` tab tests), tab bar above canvas, project-scenario/search matches can open in a new tab. One canvas shows the active tab (no split panes).
- [x] **B7. Project-level search** and command-palette actions for the new workflow. — Done (session 7): core `search_project` (ids/names/annotation text across scenarios, `/project/search`) + web search box in Project section (click match → open scenario tab + select element), palette entries for search/Git-diff/project actions.

### C. SLD / canvas

- [~] **C1. IEEE Std 315 symbol set + IEC/IEEE switcher.** — Switcher + differing glyphs done (session 8, delegated web unit, lead-verified): `SymbolStyle` in `store.ts` persisted to localStorage (`voltengine-symbols`, default `"iec"`), toolbar toggle + palette command; `diagram.tsx` `SymbolIcon` renders IEC vs IEEE CB/LBS/DS, IEEE side-by-side transformer (handles unchanged — accepted simplification), motor-load circle+M; `FlowNodeData.subtype`/`FlowEdgeData.subtype` threaded from `gridToFlow`. **0.3.0 pass:** PDF parity fixed — `POST /sld/export-pdf` now passes `symbol_style` to `render_sld_pdf` (was always IEC); FUSE switch kind + CT/PT `instrument` added (schema regen + TS types).
- [~] **C2. Missing equipment graphics:** 3-winding transformer, motor, CT/PT, fuse, disconnect, busbar variants. — Motor-load glyph + bus node dot done (session 8, same batch as C1). **0.3.0 pass:** FUSE added as a `Switch.kind` glyph and CT/PT as a `Switch.instrument` marker (schema fields, not separate node types). Still missing: dedicated 3W transformer IEEE glyph and busbar variants.
- [~] **C3. Orthogonal snap-to-port routing + connectivity/topology validation** (dangling bus, island warning, open breaker). — Topology validation done (session 8): `checks/model_check.py` gains `model_check.dangling_bus`, `model_check.open_switch`, `model_check.islanded_generation` (blocked sets from open switches); `core/tests/test_model_check.py` 15 passed. Orthogonal routing remains React Flow smooth-step + grid snap (no dedicated router).
- [x] **C4. SVG / PDF SLD vector export** (theme-aware, optional result overlays, print layout). — SVG+PNG done (session 7): `model/sldExport.ts` builds a schematic SVG from the canvas layout (bus bars, transformer/generator/load/storage symbols, line labels, annotations), toolbar/palette downloads, PNG at 2x via canvas; unit tests + E2E pass. PDF done (session 8): `reporting/sld_pdf.py` (reportlab; buses/transformers/external grids/generators/static gens/BESS/loads/shunts/switches/annotations/edges/labels; `theme="light"|"dark"`; optional load-flow overlay from `grid.results["load_flow"]`; A4 landscape, A3 if scale < 0.25) + `POST /sld/export-pdf` (`application/pdf`, `voltengine-sld.pdf`) + web "SLD PDF" button/palette entry; `core/tests/test_sld_pdf.py` 4 passed.
- [x] **C5. DXF import/export** via `ezdxf` (Phase 2, but needed for MEP handoff). — COMPLETE (session 10): export (session 9, `reporting/dxf_export.py`, `POST /export/dxf`) + import `reporting/dxf_import.py` (LINE/polyline endpoints -> buses/lines with labelled draft-default params, TEXT/MTEXT -> annotations, VE-BUS rectangles -> centroid bus, circles counted-skipped), `POST /import/dxf`, web Import DXF button. `test_dxf_import.py` 4 passed incl. export->import round-trip and endpoint test.
- [x] **C6. ELK.js auto-layout** for imported PSS/E RAW; current custom layout is only a placeholder comparison. — Done (session 8): `elkjs` 0.12.2 layered layout (`apps/web/src/model/elkLayout.ts`, pure graph builder + positions, unit-tested), applied automatically after RAW import and via toolbar/palette "Auto-layout (ELK)"; lead-verified lint + 89 tests + build + 15 E2E. Server placeholder layout remains as pre-ELK positions only.
- [~] **C7. Large-network canvas performance** — viewport culling/virtualization, 1k+ node target. — Partial: `onlyRenderVisibleElements` enabled on the canvas (session 8). Measured (session 9, Playwright C7 test): 1000-bus radial grid (1028 elements) first node 32 ms, canvas stable 1.5 s, 60.5 fps average frame time 16.5 ms over 3 s idle; E2E gate asserts load <60 s and >5 fps. Pan/zoom/drag interaction latency at 1k nodes not separately measured.

### D. Analysis depth

- [x] **D1. DC load flow.** — Core done (session 7): `solvers/dc_load_flow.py` (P=Bθ, slack balance, branch flows) + `POST /studies/dc-load-flow`, hand-checked 2-bus in `test_dc_sensitivities_line_constants.py`. Web Study action added (session 8): `dc_load_flow` in `model/studies.ts` with branch-flow summarizer.
- [~] **D2. OpenDSS 3-phase unbalanced power flow** + IEEE 519 harmonic compliance (current harmonics is a screening scan). — Core+endpoint+web done (session 8/9): `solvers/opendss_lf.py` (3-phase unbalanced LF, per-phase pu from own bus bases, Dyn connections from vector group, Vsource slack) + `solvers/ieee519.py` (519 Table-2 limits/TDD) + `POST /studies/opendss` + `POST /studies/ieee519` + web study actions with summaries (96 web tests); LV vm matches pandapower within 0.5% on a Dyn11 case, factory grid converges. Delegate's first module failed on factory (unknown `%Xs`, no Vsource) — lead rewrote it after empirical property probing. Delta-wye angle sign differs from pandapower convention (documented in module). **0.3.0 pass:** harmonics phasor mode added (`checks/harmonics.py` `method="phasor"`: frequency-swept impedance scan with per-order injection angles, default angle = −fundamental bus angle; invalid order raises `ValueError`); screening remains the default method.
- [~] **D3. PyPSA 8760-hour DER/BESS techno-economic optimization + hosting capacity.** — Core+endpoint+web done (session 9): `solvers/pypsa_opt.py` (lazy PyPSA 1.2 import, extra `pypsa` incl. `pandas>=2.2,<3` pin — pandas 3 breaks pandapower; verified), hourly LP dispatch (grid/gens/PV/wind profiles, StorageUnit BESS, lines/trafos as branches), deterministic synthesised profiles when none supplied, curtailment post-computed; `hosting_capacity()` bisection (must-take PV, no 100%+ branch, no curtailment) — factory `bus-04kv` = 1.545 MW additional PV at 168 h. `POST /studies/pypsa-der` + `/studies/hosting-capacity` + web actions (8760 h / 168 h). Caveats documented in module (active-power LP only, representative week for hosting, expandable-storage capital cost is annualised).
- [~] **D4. ANDES RMS transient stability** with saved event scenarios (fault/clear/trip), plots, GPL isolation. Current dynamics = classical swing only. — Core+endpoint+web done (session 8/9, delegated `ses_d96227f12`, lead-verified): `solvers/dynamics_andes.py` (GPL-isolated lazy import, optional extra `dynamics`), GENCLS machines + Fault/Toggle events (fault z/clear, line/transformer trip), `POST /studies/dynamics-andes` + web study action (fault at target bus, tf=10 s); tests: stable fault separation 14.6°, long fault unstable at 454° (`test_dynamics_andes.py` 5 passed). Saved event scenarios / time-series plots in UI pending. **Update (task_now 5b/5c):** detailed GENROU+EXST1+TGOV1 RMS and dq-flux EMT SMIB added; transient-stability plots in UI done (2c). **0.3.0 pass:** saved dynamics scenarios in UI done (`dynamicsEvents` in `studies.ts`: save/list/apply fault events from the Studies tab).
- [x] **D5. Sensitivity analysis** (dV/dQ, flow sensitivities) from the Jacobian. — Core done (session 7): PTDF flow sensitivities from DC B′ inverse + finite-difference dV/dP/dQ around AC LF (`solvers/sensitivities.py`, `/studies/sensitivities/{flow,voltage}`), signs/cap hand-checked. Web actions added (session 8): `flow_sensitivities` + `voltage_sensitivities` in `model/studies.ts` with PTDF / dV-dQ table extraction.
- [~] **D6. N-1-1 / corrective actions / security-constrained OPF.** Current N-1 and OPF are basic. — SCOPF core+web done (session 8/9): `solvers/scopf.py::run_scopf` (base OPF dispatch → N-1 screening → PTDF corrective redispatch with balanced preventive rebalance, damped steps + undamped polish near limit → optional N-1-1 screen), `POST /studies/scop-f`, web "SCOPF (N-1 secure OPF)" study action; `core/tests/test_scopf.py` 2 passed. Method is a heuristic corrective-redispatch loop, not a full LP SCOPF. **0.3.0 pass:** LP SCOPF added (`solvers/scopf.py::run_scopf_lp` via `scipy.optimize.linprog`; preventive + corrective redispatch/shed re-screened on the AC model, `corrective_dispatch_mw` reported) selectable via `POST /studies/scop-f` method passthrough; heuristic remains default. Still PTDF-linearized (not full AC SCOPF) — item stays [~] narrowed.
- [x] **D7. Line-constants calculator** (tower/cable geometry → R/X/B). — Core done (session 7): `solvers/line_constants.py` (overhead GMD + Carson zero-seq + potential-coefficient capacitance; concentric cable), `POST /studies/line-constants`, hand-value tests. Web form done (session 9): `LineConstantsForm` + presets + build payload in `model/studies.ts`, form in Studies tab (`main.tsx`).
- [x] **D8. RAW export + CGMES import** (RAW import exists). — COMPLETE (session 10): RAW export as before + CGMES/CIM import `solvers/cgmes_import.py` (stdlib XML, namespace-agnostic; ConnectivityNode/TopologicalNode buses via VoltageLevel BaseVoltage, Terminal mapping, ACLineSegment+PhaseC ohm->/km, PowerTransformerEnd vk/vkr% from ohm on rated base, EnergyConsumer W->MW, EnergySource slack, SynchronousMachine PV, ShuntCompensator; unsupported classes reported skipped), `POST /import/cgmes`, web Import CGMES button. Fixture `core/tests/fixtures/minimal.cim.xml`; `test_cgmes_import.py` 3 passed incl. load-flow convergence.

### E. BOM / reporting

- [x] **E1. Currency completeness:** GBP, INR, AED with per-pack rate tables and a currency selector. — Done (session 7): GBP/INR/AED cards generated from each pack's USD card at a documented indicative FX snapshot (GBP 1.27 USD/GBP, INR 86/USD, AED 3.6725 peg; every item's source_note says "replace with local supplier quotation"), packs validated + registry relocked; web BOM currency selector (Outputs section). `core/tests/test_bom_export.py` asserts all packs offer GBP/INR/AED with the USD key set and GBP totals follow the FX snapshot.
- [~] **E2. Editable rate cards** persisted per project/pack (no more constants). — Core+endpoint+web done (session 8/9): `packs/rates_editor.py::update_rate` (validated against resolved catalog, atomic write) + `POST /packs/rates/update` + web editor in Outputs (pack dir / item id / material + installation cost); `test_rates_editor.py` 3 passed. **0.3.0 pass:** `GET /packs` now exposes each pack's `dir`, so the editor can offer a pack picker instead of a free-text path.
- [x] **E3. BOM XLSX/CSV export** with grouped cable schedule and switchgear quantities. — Done (session 7): `reporting/bom_export.py` + `POST /bom/export` (XLSX sheets BOM / Cable schedule (grouped by catalog_ref, meters incl. parallel) / Switchgear & equipment / Totals; CSV flat items + totals), web Outputs buttons + command palette. Tests: `core/tests/test_bom_export.py` 5 passed (factory cable schedule 160 m), E2E GBP XLSX download passes.
- [x] **E4. Compliance dashboard** loading pass/fail checks from `rules.yaml` with one-click report. — Done (session 9): `reporting/dashboard.py::build_dashboard` (topology, bus-voltage band, thermal, LV voltage-drop, breaker duty from IEC SC, conditional triggers — incl. BNBC `total_load_kw > 50` substation-review warning and IEC transformer-loading check — plus documented-limit pointers for earthing/TCC/harmonics/arc-flash studies), `POST /report/dashboard`, web Dashboard button → Studies tab with checks table and one-click HTML/PDF report beside it. Evidence: factory+IEC 6 pass/3 not-evaluated; factory+BNBC WARNING (600 kW load); overloaded feeder FAIL (3 fail). `test_dashboard.py` 6 passed.
- [~] **E5. Report contents:** SLD image, LF, SC, cable schedule, arc-flash labels; DOCX export. — Partial: DOCX report core done (session 8, `reporting/docx_report.py` — matplotlib SLD schematic, LF/SC tables reusing compliance row builders, cable schedule from BOM or catalogued lines, arc-flash table, violations; `test_docx_report.py` 2 passed) + `POST /report/docx` endpoint + web DOCX button/palette (session 9). Arc-flash labels (A4 PDF) separate.
- [x] **E6. Regional filing templates** (BNBC/RAJUK/DPDC/DESCO first; EU/CEA/GCC later). — BNBC filing template done (session 9): `pack-bd-bnbc` overrides the inherited IEC compliance template with a BNBC 2020 filing format (criteria block: voltage drop ≤2.5% Sec 1.3.9.2(a), 230/400 V Sec 1.1.4, >50 kW substation Sec 1.3.18.1, earthing ~1 Ω Sec 1.3.32.7; load schedule, SC duties, non-compliances), used by HTML+PDF report endpoints; regression test `test_bnbc_filing_template`. **0.3.0 pass:** six regional child packs added and registry-relocked — `pack-bd-rajuk`, `pack-bd-dpdc`, `pack-bd-desco` (extend BNBC, BDT, DISCO header variants), `pack-eu-en50160` (EN 50160 LV limits with verify-edition note), `pack-in-cea` (INR; no numeric limits asserted — confirm current CEA/ERC), `pack-gcc-dewa` (AED; IEC 60364/BS 7671 basis, typical 5% drop guidance with verify note). Each ships its own compliance template; all render (pack audit 29 passed).
- [x] **E7. BOM coverage** for every element; explicit unknown/uncosted warnings. — Done (session 8): `reporting/bom.py::generate_bom` now covers generators, storages and shunts alongside lines/transformers/switches/static gens, returns per-collection `coverage` (considered/priced/skipped) and a `warnings` list (uncosted elements by name, catalog-type mismatches, zero-priced refs, out-of-scope buses/loads/external grids); XLSX Totals sheet shows coverage + warning detail. `test_bom_export.py` 6 passed.

### F. Equipment arsenal

- [~] **F1. Catalog storage decision:** implement the PRD's SQLite catalog or formally amend the PRD to JSON packs; add browse/search UI and runtime Pydantic validation. — Partial (session 8/9): decision recorded in `docs/catalog-decision.md` — JSON packs retained (git-versioned, SHA-256 registry-locked, schema-validated at load; SQLite deferred with explicit revisit triggers). `volt-pack search <query> [--pack] [--kind]` added (`packs/cli.search_catalog`, 5 tests). Web browse/search UI done (session 9): catalog search box + kind filter + hit list in the Standards Pack section backed by `POST /packs/catalog-search` (server-side pack resolution, 404 unknown pack). Runtime Pydantic validation already at pack load.
- [~] **F2. Manufacturer presets:** Energypac, Adex, Walton, ABB, Schneider, Siemens, Havells, Sungrow, Huawei. — BLOCKED on owner-supplied datasheets (session 10): intake template + workflow in `docs/manufacturer-presets.md`; NO manufacturer values fabricated. Add records only from supplied datasheets per that checklist.
- [~] **F3. Relay/fuse/MCCB tripping-curve data + engine** (data-only today). — PARTIAL-COMPLETE (session 10): engine exists (TCC curves IEC SI/VI/EI + IEEE MI/VI/EI + definitive-time in checks/tcc.py); NEW generic presets `catalog/protection_presets.json` in pack-iec-global (IEC SI/VI/EI, definitive, MCCB B/C/D per IEC 60898-1 bands) + pack-ansi-us (IEEE MI/VI/EI), all data_quality generic_typical, zero-priced in rate cards; catalog.schema.json preset branch. Remaining: manufacturer curve data (blocked with F2). `test_protection_presets.py` 3 passed.
- [x] **F4. Custom/private library import-export** (JSON/CSV), team catalogs. — Done (session 9): `packs/library.py` — export pack catalog records to JSON (envelope with provenance) or CSV; import validates via `CatalogRecord`, merges by id atomically (skip existing unless overwrite); `POST /packs/library/export|import` + web controls in Outputs; `core/tests/test_pack_library.py` 3 passed.
- [x] **F5. Datasheet attachments** per component. — COMPLETE (session 10): convention `datasheet_url` (http(s) enforced) + `datasheet_ref` (file under pack, conventionally `datasheets/`), enforced by `volt-pack validate`; documented in `docs/manufacturer-presets.md`. No datasheet files committed yet (none supplied; files join via F2 intake). Tests in test_protection_presets.py.
- [~] **F6. Catalog breadth and verification** (audit values, add missing ranges). — **0.3.0 pass:** 20 records added to `pack-iec-global`, all `data_quality: "typical"` — Cu XLPE 4C cables 2.5/4/6/10 mm², Al XLPE 4C 10 mm² (resistance anchored `R = r_anchor·16/size` to keep family monotonicity), 11/0.415 kV transformers 100/160/200 kVA, 33/11 kV 1000–6300 kVA, MCCBs 32/63/125 A, ACBs 5000/6300 A, 11 kV VCBs 2000/2500 A (breaking ≥ making enforced by audit). Rates in USD/EUR/GBP/INR/AED + BNBC BDT are interpolated between adjacent ratings and labelled `Interpolated from adjacent ratings (0.2.0 catalog expansion); replace with supplier quotation.` Registry relocked; stays [~] because interpolated prices and typical (non-manufacturer) data need supplier/datasheet confirmation (F2).

### G. AI copilot (MCP exists; the agent does not)

- [~] **G1. LLM backend + chat panel** (LiteLLM / Ollama / vLLM / BYOK; offline option). — DONE-BYOK (session 10): `llm/client.py` OpenAI-compatible urllib client (LLMConfig.from_env VOLTENGINE_LLM_*, injectable transport), `POST /llm/chat` + `/llm/status` (501 when unconfigured, key never echoed), web AI-assistant panel (base URL/model/key per request, not stored). Offline/local providers supported by base_url (Ollama/vLLM). NOT verified against a live provider (no keys in repo) — fake-transport tests only (test_llm.py 13 passed).
- [~] **G2. Neuro-symbolic explainer** for non-convergence, overloads and voltage drop (English + Bangla) using solver logs + graph. — Rule-based core done (session 9, no LLM): `checks/explainer.py::explain_grid` (LF + model-check violations → templated causes/actions for low/high voltage, thermal overload, LV drop, breaker duty, non-convergence, topology; EN + Bengali script), `POST /checks/explain`, web "Explain issues" study action. BNBC pack `bn.json` mojibake fixed + registry relocked. Not LLM narration (G1) — deterministic templates only.
- [~] **G3. Prompt-to-topology generator** with RAG + pandapower convergence check before canvas insertion. — DONE (session 10): `POST /llm/prompt-to-grid` -> LLM JSON -> VoltGrid validate (+1 repair round) -> auto-layout -> run_load_flow convergence reported; web shows preview with explicit Apply/Discard (never auto-inserts). Pack context via pack_id. Live-provider verification pending keys (fake-transport tests pass).
- [~] **G4. Auto-fix/sizing agent** with diff preview and explicit apply. — DONE-PREVIEW (session 10): `POST /llm/autofix` returns suggestions (element_id/issue/proposed_change/rationale) from explainer rules, or LLM JSON validated against grid ids when configured; NEVER mutates grid. Web lists preview. **0.3.0 pass:** one-click apply in web (`applyAutofixPatch` applies the validated patch to the canvas model with undo); live-provider behaviour still unverified (fake-transport only, see G1).
- [x] **G5. Natural-language report narrator.** — COMPLETE (session 10): `POST /llm/narrate` — rule-based narration from explain_grid (EN/BN) always available; LLM polish when provider configured (mode field reports llm vs rule-based). Web Narrate button. Works with no keys by design.
- [x] **G6. Per-pack RAG corpus + citations.** — COMPLETE (session 10): `llm/rag.py` searches pack catalog (search_catalog) + rules.yaml lines, returns citations {source, record_id, kind, snippet}; `POST /llm/rag` (404 unknown pack); web Ask pack button. Deterministic, no provider key needed.
- [~] **G7. Expand MCP tools** to add/edit components, search the library, manage scenarios. — Read-side tools (session 9): `search_catalog`, `explain_issues` (EN/BN), `compliance_dashboard`, tested via JSON-RPC `handle_message`. **0.3.0 pass:** mutating tools added — `add_element`, `update_element`, `remove_element` — env-gated behind `VOLTENGINE_MCP_WRITE=1` (refused otherwise; `core/tests/test_mcp_mutations.py`). Scenario-management MCP tools still missing, so item stays [~].

### H. Platform, release & QA

- [x] **H1. Cross-platform sidecar + desktop builds** (macOS, Linux) and CI matrix. — DONE (0.3.0 pass): `.github/workflows/release-builds.yml` (manual/tag trigger, macos+ubuntu+windows matrix, unsigned) + `build-sidecar.sh` mirroring build-sidecar.ps1. Earlier runs 49628610208/49631970581 failed at Tauri `generate_context!` (`icons/32x32.png is not RGBA`); fixed by converting the four RGB PNG icons to RGBA (`6108d13`). **Green runner run 49647491438** (workflow_dispatch on `6108d13`): macos-latest ✓ 8m49s, ubuntu-latest ✓ 5m9s, windows-latest ✓ 12m22s, artifacts uploaded for all three platforms. Bundles built on runners; running them on physical macOS/Linux hardware is still unproven.
- [ ] **H2. Code-signed installer + auto-update + versioning.** — BLOCKED (session 10): no signing certificate available; release-builds.yml builds explicitly unsigned (--no-sign). Provide cert (and updater keys) to unblock.
- [ ] **H3. Crash reporting** (opt-in) and error-boundary telemetry. — Not implemented (session 10): ErrorBoundary exists in web (issue #1) but no opt-in telemetry pipeline. Needs owner decision on endpoint/privacy.
- [~] **H4. E2E release gate** (WebView2/Playwright): add/select/drag/delete, save/open, benchmark load, each study, BOM/report export. This would have caught P0. — Partial: Playwright against real API + built preview, **26 passed** (`apps/web/e2e/smoke.spec.ts`): add/select/drag/delete/undo, annotation, load flow, short circuit (F6), benchmark load, save/open round-trip, TCC, cable sizing, arc flash + labels PDF, BOM XLSX, SLD SVG + PDF, theme persistence, DOCX + RAW downloads, rates editor, OpenDSS/IEEE519/ANDES studies, 15-study sweep (model check, contingency, time series, OPF, DC LF, PTDF, voltage sensitivities, PV/QV curves, classical dynamics, harmonics, motor starting, areas, breaker duty, line constants), dashboard + compliance HTML, ANSI duty view, transient-stability plots, ANDES runtime panel, C7 1k-bus canvas measurement. PyPSA DER/hosting clicks excluded from sweep (8760 h / bisection too slow; listed-only asserted). Packaged WebView2 (Tauri) run still pending (only browser preview) — owner click-through in progress.
- [~] **H5. Performance/scale tests** (15/100/1k buses, study runtime, UI responsiveness). — Partial (`core/tests/test_perf_scale.py`): LF at 15/100/1000 buses with wall+elapsed budgets (5/10/60 s), IEC + ANSI SC at 100 buses (<15 s each). UI responsiveness measured (session 9): 1000-bus canvas stable in 1.5 s at 60.5 fps idle (C7 E2E). **0.3.0 pass:** study-runtime budgets codified beyond LF/SC — IEC SC at 1000 buses (<120 s), classical dynamics on IEEE 39-bus (<30 s), IEEE 80 earthing design (<10 s); all green in the 0.3.0 gate run (7 passed). Utility-scale (10k+) proof remains Phase 2.
- [~] **H6. Accessibility audit** (WCAG, keyboard-only canvas, screen reader). — **0.3.0 pass:** audit written to `docs/accessibility.md` (code-inspected: labelled landmarks/toolbar groups, `role="status"` solver pill, focusable breaker buttons, full keyboard shortcuts for non-canvas UI, Data-tab text equivalent for the canvas). Gaps recorded honestly: canvas nodes not keyboard/SR-operable, no measured contrast pass, no forced-colors check. Stays [~] until the listed fixes land; no WCAG conformance claimed.
- [~] **H7. UI localization** (English/Bangla strings, not just pack locales). — **0.3.0 pass:** EN/BN chrome dictionary (`apps/web/src/model/i18n.ts`, `useLang`/`studyLabel`, persisted `voltengine-lang`, toolbar language toggle) wired into major chrome/study labels in `main.tsx`. Bangla covers major chrome only (module docstring) — full-string localization remains.
- [x] **H8. Docs/tutorials/sample projects/onboarding.** — **0.3.0 pass:** `docs/getting-started.md` (install, sidecar, token, first run), `docs/user-guide.md` (canvas, studies, AI panel, MCP, packs, shortcuts, known limitations) and three sample projects (`docs/sample-projects/industrial-mv.json`, `residential-lv.json`, `solar-plant.json`) added; each sample validated to load and converge in load flow (V ranges 0.988–1.0, 0.98–1.0, 1.0–1.014 p.u.). Plus `docs/formula-review.md` (V3) and `docs/accessibility.md` (H6).
- [~] **H9. Human pass on installer wizard and native Open/Save dialogs.** — Partial: NSIS installer rebuilt per release (0.3.0: **120.25 MiB**); silent install → installed sidecar probes (health 0.3.0, token gate 401/200, 9 packs, LF, EMT SMIB, harmonics phasor, LP SCOPF all PASS on the installed exe) → silent uninstall PASS (0.3.0 pass). Interactive wizard click-through and native dialog pass still pending (no GUI automation; owner click-through); code signing still external (H2).
- [~] **H10. Security hardening:** local API auth token, stricter file/MCP trust boundaries. — Loopback bind (127.0.0.1) default; shared-token gate: env `VOLTENGINE_API_TOKEN` requires `X-VoltEngine-Token` on all but `/health` (constant-time compare, CORS preflight exempt), web fetch interceptor attaches token from `localStorage["voltengine-api-token"]`; `test_api_token_gate` covers 401/200 paths. **0.3.0 pass:** desktop sidecar now enables a token by default — Tauri generates a per-launch token (`generate_api_token` in `lib.rs`), injects `VOLTENGINE_API_TOKEN` into the sidecar env, exposes it via the `api_token` command; web `ensureDesktopApiToken()` stores it before first API call. Packaged-WebView2 end-to-end pass still pending (0.3.0 installer smoke), pack-rate/project endpoints remain local-trust-boundary (documented in endpoint docstrings), MCP writes env-gated (G7).

---

## 4. Phase 2 items (months 7–24) — mostly still ahead

The repo has screening-grade experiments in several Phase 2 areas; none meet the spec.

| Phase 2 requirement | Current state |
|---|---|
| Yjs real-time collaboration, RBAC, on-prem containers | Missing |
| IEC 61970 CGMES import, ELK layout, full node-breaker switching | CGMES import + ELK layout done (D8/C6); node-breaker switching still missing |
| AutoCAD `.dxf` round-trip | Done (C5: import + export) |
| OpenDSS unbalanced PF + IEEE 519 harmonics | OpenDSS + IEEE 519 check done (D2); harmonic phasor frequency-scan mode added 0.3.0 (screening remains default) |
| PyPSA 8,760 h + BESS techno-economic optimization | Done (D3, synthesised profiles by default; LP active-power only) |
| IEEE 1584-2018 arc flash + NFPA 70E labels | Done (A3/A4) |
| IEC 60255 / IEEE C37.112 TCC + LP coordination | TCC engine done (A1); manufacturer curve data blocked (F2/F3) |
| ANDES RMS transient stability + event scenarios | RMS done incl. GENROU detail (D4, task_now 5b); saved UI event scenarios done 0.3.0 |
| Manufacturer relay/fuse/MCCB curve library | Generic presets only; branded data blocked on datasheets (F2/F3) |
| PSS/E RAW v35 / CGMES via VeraGridEngine | RAW v36 export done; CGMES import done; CGMES export missing |
| AI optimization, relay setting assistant, audit narrative, local LLM | BYOK LLM panel done (G1–G6, unverified live); relay-setting assistant missing |
| Regional packs (EU ENTSO-E, India CEA, BNBC/SREDA/RSC, GCC DEWA/SEC) | BNBC + RAJUK/DPDC/DESCO + EU EN 50160 + India CEA + GCC DEWA child packs done 0.3.0 (E6; CEA/GCC numeric limits carry verify-edition notes) |

---

## 5. Six-month roadmap status

| Month | Status | Remaining |
|---|---|---|
| 1 — schema + solver bridge + IEEE/RAW import | Done | Oracle validation (§7) |
| 2 — Tauri shell, SLD canvas, badges, Git | Mostly done | Project folder/explorer, Git branch/diff, pack install |
| 3 — equipment arsenal, VD + breaker checks | Partial | Catalog UI, SQLite decision, automatic cable sizing |
| 4 — AI assistant (LangGraph/MCP explainer, prompt→SLD) | BYOK panel done (G1–G7), live verification pending | LangGraph agent, live-key verification, relay-setting assistant |
| 5 — BOM, cost estimator, compliance reports | Done (E1–E7; regional packs E6 done 0.3.0) | DISCO/CEA/GCC limit verification notes (E6 packs carry verify-edition caveats) |
| 6 — closed beta + field testing | Not started | Beta program, real RMG/solar audits, feedback loop |

---

## 6. Recently closed defects (issue #1) — keep as regression checks

- [x] **J1. Mini-map rendered empty** — fixed in `d278044` (node dimensions).
- [x] **J2. Frequency duplicated** in the status bar — fixed in `d278044`.
- [x] **J3. Raw float study time** — fixed in `d278044`.
- [x] **J4. False "Saved"** after a study — fixed in `d278044`.
- [x] **J5. P0/P1 fixes committed** (`1fc34e5`) and issue #1 closed.
- [x] **J6. `HANDOFF.md` updated** with fixes, tests and the pre-alpha release.

Add these four UI cases to the E2E regression suite (H4) so they stay fixed.

---

## 7. Validation & trust (blocking for any "head-on" claim)

- [~] **V1. PSS/E oracle harness:** run a corpus of RAW cases through both PSS/E 36.7 and VoltEngine; compare bus V/angle, branch flows, SC duties; store tolerances and diffs. — Partial: harness built (`tools/psse_oracle/`, recipe in its README); savnw (23 buses) **PASS** vs PSS®E 36.7.1 — worst |dV| 2.7e-6 p.u., worst |dAngle| 4.8e-5° (report in `tools/psse_oracle/evidence/`). The validation suite (43 cases at 0.3.0) adds PSS/E-anchored ANSI duties (motors/3W/30-cycle/2ph), IEC TR 60909-4 duties, RBTS indices, IEEE 80 B.5 and IEEE 1584 D.2 references. **0.3.0 pass:** branch-flow goldens captured both networks (`psse_run.py --flows`, FROMNUMBER/TONUMBER/O_P/O_Q; evidence `savnw-psse-flows.json` worst |dP| 0.0003 MW over 34 branches, `ieee14-psse-flows.json` worst |dP| 0.053 MW over 20) and a second LF network added — IEEE 14-bus RAW round-trip case `ieee14_psse_lf` (worst |dV| ~2e-6 p.u., |dAngle| 0.0034°); golden tests in `test_psse_oracle_golden.py` (3 passed). Still pending: PSS/E short-circuit-duty oracle corpus.
- [ ] **V2. ETAP worked examples** for LF, SC, TCC, arc flash (the owner has access to reference material). — Still blocked (0.3.0): no licensed ETAP reference material supplied; nothing claims ETAP parity.
- [~] **V3. Independent formula review** of arc flash, protection and ANSI C37 implementations. — **0.3.0 pass (internal, partial):** `docs/formula-review.md` traces IEEE 1584-2018 (Annex D.2 + independent walkthrough anchors), IEC 60255/IEEE C37.112 TCC, ANSI C37.010 duty (incl. documented deviations), IEEE 80 two-layer earthing (Annex B.5), battery Kt precedence and dynamics equations to their anchors/tests, and lists what is *not* covered (ETAP V2, manufacturer data F2/F3, PSS/E SC-duty corpus). A truly external reviewer has not yet signed off — item stays [~].
- [~] **V4. Numerical regression corpus** in CI (benchmarks + hand calcs + golden files). — CI GREEN on GitHub Actions (session 10, runs 49021042145/49023251776: core+web+e2e SUCCESS after core/-path + cross-platform Playwright fixes). Partial: golden corpus (savnw + ieee14 PSS®E goldens incl. branch flows in `core/tests/test_psse_oracle_golden.py` + `core/tests/fixtures/savnw.raw`) and GitHub Actions CI added (session 9, `.github/workflows/ci.yml`: core pytest with all extras, web lint/test/build, Playwright E2E jobs). First Actions run on push will confirm runner-green status. **0.3.0 local gate:** core 558 passed/7 skipped, validation 43 PASS, web lint clean + 120 passed, E2E 26 passed, pack audit 29 passed/7 skipped.
- [x] **V5. Confirm BNBC substation threshold** (50 kW text vs 80 kW notification) with the DISCO. — RESOLVED (session 10, web research 2026-12-12): BNBC 2020 Sec 1.3.18.1 gazetted text = 11/0.4 kV substation above 50 kW (distribution-company rule). The 80 kW figure is BERC Order 2026/22 retail-tariff notification (effective June 2026): new LT connections up to 80 kW approved load at 400 V; 50-80 kW band may be LT or MT. DISCO tables (e.g. DESCO: LT 0-80 kW, MT 50 kW-5 MW) implement the overlap. Both coexist; DISCO sanction letter decides per project. Recorded in pack-bd-bnbc rules.yaml comment; pack trigger stays >50 kW.
- [x] **V6. Pack data audit:** cable/transformer/breaker/relay values and units (33 kV cables already recomputed once). — Done (session 9): scripted audit + regression test `core/tests/test_pack_audit.py` (11 passed, 1 skipped): unique ids, cable family monotonicity + R/theory band (0.5–2.5×), X/C plausibility, trafo vkr<vk & vk∈[1.5,20]%, breaker making≥breaking, inverter efficiency band, every resolved-catalog id priced in every currency (BNBC inheritance resolved). 61 raw script flags triaged: 60 grouping artifacts (Cu/Al same-size pairs, THHN/XHHW equal ampacity), 1 inheritance false positive — zero data defects. Relay TCC catalog still empty (F3). **0.3.0:** audit extended to nine packs / F6-expanded catalog — 29 passed, 7 skipped.

---

## 8. What "head-on with ETAP/PSS®E" would require

Do **not** use that positioning until all of these are true:

- [ ] Validated numerical parity on a public/owned corpus for the studies you claim. (Validation suite covers LF/SC/reliability/earthing/arc-flash references; PSS/E LF corpus now two networks with branch flows — savnw + ieee14 (V1). PSS/E SC-duty corpus and ETAP examples still pending.)
- [x] Protection coordination (TCC) and IEEE 1584-2018 arc flash with labels — no screening caveat. (A1/A3/A4; manufacturer curve data still generic — F3.)
- [x] Cable/breaker auto-sizing and a deliverable-grade cable schedule. (A5/E3.)
- [x] Project workflow: directories, scenarios, branch/diff, pack lifecycle. (B1–B7.)
- [ ] Regional compliance pack depth and manufacturer equipment libraries. (E6 packs done 0.3.0 incl. RAJUK/DPDC/DESCO/EU/CEA/GCC; manufacturer libraries still blocked — F2.)
- [ ] Performance at utility scale (PSS/E: 10k–100k buses) and large distribution feeders (CYME class).
- [ ] Cross-platform, signed installers, auto-update, crash reporting, support/SLA, training material.
- [~] Unbalanced distribution flow, 8760/PyPSA, RMS/EMT dynamics, CGMES/RAW export, scripting parity. (All present in some form — D2/D3/D4/5b/5c/D8/B5; EMT is SMIB-only, CGMES export missing.)
- [x] A release QA gate (E2E) that makes white-screen regressions impossible to ship. (H4 browser-preview gate, 26 tests; packaged-WebView2 pass is the owner click-through.)

**Realistic current position (2026-12-15 audit):** a strong niche product for small/medium industrial LV/MV and Bangladesh/South Asia compliance — roughly **two-thirds of the target MVP**, and **25–35 % of full ETAP-scope depth**. It can win on UX, price, offline operation, open-core/MCP and the BOM→compliance workflow; it cannot yet win a head-to-head feature/validation bake-off.

---

## 9. Suggested order (next work units)

1. **Stabilize the wedge:** add the E2E release gate (H4) and a performance baseline; keep P0/P1/P2/P3 as regression checks.
2. **Make deliverables trustworthy:** TCC + coordination (A1/A2), arc flash 2018 (A3), auto cable sizing (A5), BOM currency/export (E1–E3).
3. **Make it a project tool:** `.volt` directory (B1), explorer (B2), Git diff (B3), pack install (B4), SLD export (C4).
4. **Validate:** PSS/E/ETAP oracle harness (V1–V2), CI regression corpus (V4).
5. **Then differentiate:** AI explainer + prompt-to-topology (G1–G3), OpenDSS/PyPSA (D2/D3), RMS (D4).
6. **Then scale:** cross-platform, signing/auto-update, performance, localization, support.

---

## 10. Verification commands

```powershell
# Core
.venv\Scripts\python -m pytest core -q -p no:cacheprovider

# Web
cd apps\web; npm run lint; npm test -- --run; npm run build

# Sidecar (runs load-flow + all four benchmarks smoke tests)
cd apps\desktop; npm run sidecar

# Desktop release + NSIS installer
cd apps\desktop; npm run build

# Release checks
apps\desktop\src-tauri\target\release\voltengine.exe
apps\desktop\src-tauri\target\release\bundle\nsis\VoltEngine_0.3.0_x64-setup.exe
```

Keep `HANDOFF.md` §6/§8 and this file updated when items land.
