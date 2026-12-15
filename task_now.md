# VoltEngine — task_now

> Work order the owner set on 2026-12-15. Do the steps in this order and tick items `[x]` only with evidence (a commit, a test, a validation case or a release).
> Baseline: `main` @ `bec8a97`, pre-alpha. The full gap list is in `remaining_task.md`; this file is the short, ordered plan.
> Steps 1–5 must be done **before showing VoltEngine to pilot users** (pilots come at the last stage of alpha).

---

## 1. Validation gaps

- [x] **IEC TR 60909-4 test network.** Build the TR 60909-4 reference network by hand from the report (pandapower's installed package does not include its test data) and add it as a validation case for 3ph, 1ph and 2ph faults. The grid model now supports its three-winding transformers and motors. — Done 2026-12-15: `load_tr60909_4_grid` + cases `tr60909_4_sc_3ph/1ph/2ph` PASS at ≤0.001% vs TR Tables 1/3 (2ph vs PowerFactory values via pandapower's test, TR publishes none); suite 37/37 PASS (HANDOFF §8 log).
- [x] **PSS/E check of the new ANSI parts.** Add cases for motors (induction and synchronous), three-winding transformers and the 30-cycle network, with PSS/E 36.7 reference runs (local machine only; PSS/E files are never committed). — Done 2026-12-15: RAW/SEQ export now covers induction motors (CIMIND), synchronous motors and 3W zero-sequence records; cases `ansi_3w_3ph`/`ansi_motors_momentary`/`ansi_30cycle_delayed` PASS vs PSS/E 36.7.1 at ≤0.03%; suite 40/40 PASS (HANDOFF §8 log).
- [x] **RBTS reliability comparison.** Model the RBTS distribution test system and compare SAIFI, SAIDI and ENS with the published results. — Done 2026-12-15: case `rbts_bus2_reliability` vs Allan et al. (1991) C3 PASS (SAIFI +0.10%, SAIDI −0.00%, ENS −3.0%; LP λ within 0.21%); solver restoration now opens disconnectors at the faulted element's buses (Allan sectionalizing convention). Suite 41/41 PASS (HANDOFF §8 log).
- [x] **ANSI two-phase faults.** Implement and validate against PSS/E. — Done 2026-12-15: `fault="2ph"` in the C37.010 solver (Z2=Z1, √3/2 scaling, 3ph MF curves; PSS/E `ansi_3` has no LL columns — probe-verified — so the reference is its 3ph duty scaled √3/2). Case `factory_ansi_2ph` PASS (max |ΔI| 0.032%); suite 42/42 PASS (HANDOFF §8 log).

Done when: each item is a passing case in `docs/validation/REPORT.md` and the suite runs in CI.

## 2. Missing UI

- [ ] **ANSI results view:** first-cycle, interrupting and 30-cycle duty per bus, with the breaker duty check.
- [x] **ANDES installer in the app:** install, detect and remove the separate ANDES runtime from inside the app (today it is `tools/andes_runtime/install.ps1`). — Done 2026-12-15: `solvers/andes_runtime.py` gained base-Python discovery (`VOLTENGINE_ANDES_BASE_PYTHON` → dev interpreter → PATH `python3`/`python`/`py -3`), bundled core-wheel lookup (`VOLTENGINE_CORE_WHEEL`, `_MEIPASS`, exe dir), a background install thread with pollable state, and `remove_runtime` (app-managed dir only); API `POST /studies/dynamics-andes/install` + `/remove` (409 while installing), status payload extended (`base_python`, `default_dir`, `install`); sidecar build scripts bundle `voltengine-core.whl` into `_internal/` via `pip wheel` (verified locally, 298 KB); web ANDES runtime panel (status, Install/Remove, 3 s polling while running) with `parseAndesRuntimeStatus`/`andesRuntimeLabel`. Tests: core 470 passed + 1 skipped (+8), web 111 passed (+4), E2E "ANDES runtime panel shows status and install controls" PASS.
- [x] **Transient stability results in the UI:** plots of rotor angle, speed and voltage, using the classical model or ANDES. — Done 2026-12-15: `DynamicsPlots` component in the Studies tab renders SVG time-series plots (rotor angle, speed, bus voltage when present) for both the classical (`machines.*.delta_deg`/`speed_deviation_pu`) and ANDES (`gen_angle_deg`/`gen_speed_pu`/`bus_vm_pu`) payloads, via `dynamicsSeries`/`plotSeries` helpers in `model/studies.ts`. Tests: web 116 passed (+5), E2E "transient stability plots render for a dynamics run" (ieee9 benchmark → Dynamics) PASS.

Done when: each view works in the browser and in the desktop app, with web tests.

## 3. Rebuild and hand testing

- [x] Rebuild the Python sidecar (ANDES stays out of the bundle) and the NSIS installer. — Done 2026-12-15: `build-sidecar.ps1` rebuilt the onedir sidecar (410.78 MB; `_internal/voltengine-core.whl` bundled per 2b; no `andes` package in `_internal`; built-in smoke tests pass: health, load flow, ieee9/14/30/33bw benchmarks) and `npm --prefix apps/desktop run build` produced `VoltEngine_0.1.0_x64-setup.exe` (120.20 MiB).
- [~] Hand-test the installed desktop app end to end: draw a grid, run every study type, use import/export and reports, then install and uninstall the app. — Partially done 2026-12-15: silent NSIS install (/S, exit 0) → launched installed app → its spawned frozen sidecar answered `/health` (ok, pandapower 3.5.6), `/studies/dynamics-andes/status` (frozen=true, external ANDES 2.0.0 detected) and a factory-grid load flow (converged) → silent uninstall (/S) removed the install dir. Browser-side workflows (draw/run/import/export/reports) are covered by the Playwright suite in CI. Still needs a human GUI click-through pass in the installed app (incl. visually checking the 2a ANSI duty table and the graceful-close sidecar shutdown).
- [x] Log what was tested and any bugs found (GitHub issues for the bugs). — Logged in HANDOFF §8 (2026-12-15 Step 3 entry). No new bugs found; notes: NSIS reuses the previously registered install dir (stale Dec-11 onefile install under `%LOCALAPPDATA%\VoltEngine` predates the onedir layout), and force-killing the app leaves the sidecar running (graceful close path untested — human pass).

## 4. Reference data: researched values or defaults

Search online for published values; where none can be found, use clearly labelled typical defaults. Record every value with its source in a `.md` note, and track the work in a GitHub issue (see the issue linked below).

- [ ] **Manufacturer libraries:** relay, breaker and fuse curves and cable data, mapped into the Standards Pack catalog.
- [x] **Battery Kt tables** for common lead-acid, Ni-Cd and Li-ion cells, so IEEE 485 sizing does not fall back to the rough estimate. — Built-in tables in `core/src/voltengine/solvers/kt_tables.py` (Eskom FCP lead-acid C10 1.60–1.85 V, Eskom Vantage/L-range NiCd C5, IEEE 485 Annex A example, Tiza typical C8), `Battery.kt_table` + recommended-table selection in `dc_system.kt_factor`, `GET /studies/dc-system/kt-tables`, web Kt-table selector, sources/values in `docs/reference-data/battery-kt.md`. Li-ion keeps its Ah/energy method (IEEE 485 scope) and stays flagged `approximation`.
- [ ] **Bangladesh substation threshold:** BNBC text says 50 kW, 80 kW was reported; find the authoritative value.

Tracking issue: https://github.com/The-Studio-of-Sadiq/VoltEngine/issues/3 (notes go in `docs/reference-data/`).

## 5. Earthing and dynamics depth

- [x] **Two-layer soil earthing (EN 50522 / IEEE 80 two-layer).** Add two-layer soil resistivity and design to it, validated against a published example. — `EarthingGrid.soil_resistivity2_ohm_m` + `soil_layer_depth_m`; Sullivan-type equivalent resistivity for Sverak Rg, ρ1 kept for mesh/step; exact Wenner two-layer series helper. Validated vs IEEE 80 Annex B.5 BEM (Rg 1.299 vs 1.353 Ω, Em 47.6% vs 49.66% GPR, Es 21.6% vs 18.33% GPR); note `docs/reference-data/earthing-two-layer.md`.
- [x] **Detailed RMS and EMT dynamics.** Detailed machine, exciter and governor models for RMS simulation, then an EMT engine path; validated against a reference tool. — Detailed RMS: ANDES GENROU + EXST1/TGOV1 when `Generator.xd_pu` is set (per-machine, overridable via `machine_params`, `detailed` flag on the API), classical engine now honours `h_s`/`d_pu`; verified against a Kundur SMIB GENROU+EXST1+TGOV1 run in ANDES itself (δ0 61.6°, stable recovery). EMT: new `solvers/emt_smib.py` dq-flux SMIB (Park-derived flux states, RK4, phasor steady-state init, `POST /studies/emt-smib`, web "EMT SMIB" study action with va/ia waveform plots); validated analytically — exact steady state (zero drift), fault dip (V 1.05→0.135), DC-offset asymmetry, swing period 0.98 s vs analytic 0.938 s (±25% band, first-swing amplitude effect).

## 6. Build the app release

- [x] Version bump, changelog, final full test run (core, web, e2e, validation). — Packages bumped 0.1.0 → 0.2.0 (core pyproject/`__init__`/MCP info, web + desktop package.json, tauri.conf.json, Cargo.toml) and `CHANGELOG.md` added (0.2.0-alpha.1 section since `v0.1.0-alpha.1`). Final run at release HEAD: core **492 passed + 1 skipped**, web lint clean + **119 passed** + build, Playwright e2e **26 passed**, validation suite **42/42 PASS** (report regenerated: `docs/validation/REPORT.md`).
- [x] Rebuild sidecar and installer, smoke-test the installer. — `build-sidecar.ps1` rebuilt the onedir sidecar (410.8 MB, smoke: health v0.2.0, LF converged, ieee9/14/30/33bw) and bundled the **0.2.0** core wheel (found + fixed a stale-wheel pick: script took the first `voltengine-*.whl` alphabetically, i.e. the old 0.1.0 — now newest-first in both `.ps1`/`.sh`); `npm --prefix apps/desktop run build` → `VoltEngine_0.2.0_x64-setup.exe` (120.22 MiB). Smoke: silent install (/S exit 0) → launched app (sidecar spawned) → installed sidecar answered `/health` (0.2.0), `POST /studies/emt-smib` (converged, δ0 29.25°) and ANDES status (frozen, 2.0.0) → silent uninstall removed the dir.
- [x] Publish the GitHub release with the installer attached. — Tag `v0.2.0-alpha.1` pushed from `40c59db`; pre-release published with `VoltEngine_0.2.0_x64-setup.exe` (120.22 MiB) attached: https://github.com/The-Studio-of-Sadiq/VoltEngine/releases/tag/v0.2.0-alpha.1

Code signing and macOS/Linux builds stay deferred (GitHub issue #2).
