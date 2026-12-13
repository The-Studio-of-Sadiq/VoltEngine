# VoltEngine Published Validation Suite

Automated numerical verification suite comparing VoltEngine's solvers against external reference benchmarks (Siemens PSS®E Xplore 36.7.1, IEC 60909-0 hand calculations, IEEE Std 1584-2018 Annex D.2, and pandapower native benchmark networks).

Latest generated output: [REPORT.md](REPORT.md) and [report.json](report.json).

## 1. Method

1. **Case registry (`core/src/voltengine/validation/cases.py`):** Each benchmark is registered as a `ValidationCase` with its VoltGrid factory, external reference JSON path (if external), citation, compared quantities, and pass/fail tolerances.
2. **Runner (`core/src/voltengine/validation/runner.py`):** Solves each case in VoltEngine (`run_load_flow`, `run_short_circuit`, `arc_flash_2018`, or pandapower round-trip) with case assumptions aligned to the external reference, computes per-element absolute and relative deltas, and classifies each case as `PASS`, `FAIL`, or `NO REFERENCE` (when an external reference JSON is absent). It also runs live informational checks (`INFO` only) comparing VoltEngine's default conventions against PSS®E's default options.
3. **Report (`core/src/voltengine/validation/report.py`):** Produces `REPORT.md` (summary table, live `Known convention differences vs PSS/E defaults` table, and per-case scalar comparison rows) and machine-readable `report.json`.
4. **Strict tolerance policy:** Tolerances are never loosened to force a pass. Any case exceeding its tolerance reports `FAIL` alongside an explicit engineering diagnosis.
5. **Licensing hygiene:** No Siemens PSS®E binaries, `.sav`/`.raw`/`.seq` example files, or manual text are copied into the repository by the reference generator. Only derived scalar numbers and provenance metadata are committed under `core/src/voltengine/validation/references/`.

## 2. Corpus (v1)

| Case ID | Study | Network / Benchmark | Reference Source & Aligned Assumptions |
|---|---|---|---|
| `savnw_lf` | `load_flow` | PSS®E `savnw` (23 buses) | PSS®E 36.7.1 `FNSL` on `savnw.sav` (angles aligned to `bus-3011`) |
| `savnw_sc_3ph` | `short_circuit_iec` | PSS®E `savnw` (23 buses) | PSS®E 36.7.1 `IECS` (`3ph` max, `tpunty=1`) on `savnw.sav`; VoltEngine sets `cos_phi=1.0` on all generators to match PSS®E without `.iec` machine data |
| `ieee14_lf` | `load_flow` | IEEE 14-bus (`pn.case14`) | PSS®E 36.7.1 `FNSL` on RAW exported from VoltEngine |
| `ieee14_sc_3ph` | `short_circuit_iec` | IEEE 14-bus with typical SC data* | PSS®E 36.7.1 `IECS` (`cfactor=0`, `tpunty=1`) on exported RAW; VoltEngine uses `lv_tol_percent=6` (`c_max=1.05` on LV `<1 kV` buses) matching PSS®E |
| `ieee30_lf` | `load_flow` | IEEE 30-bus (`pn.case30`) | PSS®E 36.7.1 `FNSL` on RAW exported from VoltEngine |
| `ieee30_sc_3ph` | `short_circuit_iec` | IEEE 30-bus with typical SC data* | PSS®E 36.7.1 `IECS` (`cfactor=0`, `tpunty=1`) on exported RAW; VoltEngine uses `lv_tol_percent=6` (`c_max=1.05` on LV `<1 kV` buses) matching PSS®E |
| `ieee39_lf` | `load_flow` | IEEE 39-bus (`pn.case39`) | PSS®E 36.7.1 `FNSL` on RAW exported from VoltEngine |
| `ieee39_sc_3ph` | `short_circuit_iec` | IEEE 39-bus with typical SC data* | PSS®E 36.7.1 `IECS` (`cfactor=0`, `tpunty=1`) on exported RAW; VoltEngine uses `lv_tol_percent=6` (`c_max=1.05` on LV `<1 kV` buses) matching PSS®E |
| `factory_sc_3ph` | `short_circuit_iec` | `examples/factory_substation.volt.json` | PSS®E 36.7.1 `IECS` (`cfactor=0`, `tpunty=0` keeping rated `11/0.415 kV` ratio, `loadop=2`) on exported RAW; PV (`pv-1`) out of service in both tools; VoltEngine uses `lv_tol_percent=6` |
| `factory_sc_hand` | `hand_check` | 11 kV infeed + factory 11/0.4 kV | IEC 60909-0 hand checks (`3ph` max/min, `2ph`, `1ph`) |
| `ieee1584_2018_annex_d2` | `arc_flash` | 480 V, 45 kA bolted, VCB | IEEE Std 1584-2018 Annex D.2 worked example |
| `ieee_roundtrip_consistency` | `consistency` | IEEE 9, 14, 30, 33bw, 39 | pandapower 3.5.6 native AC load-flow round-trip |

\* **Typical SC data applied identically for both tools where missing on IEEE 14/30/39:** generators `xdss_pu = 0.2`, `cos_phi = 0.85`, `rdss_ohm` from `X/R = 20` (with `vn_kv` from the connected bus); external grids `s_sc_max_mva = 1000 MVA`, `rx_max = 0.1`.

## 3. Tolerances and Rationale

- **AC Load Flow vs PSS®E (`|dV| <= 1e-3 pu`, `|dAngle| <= 0.05 deg`):** Tight enough to verify full admittance/tap/shunt/phase-shift parity across solvers while allowing minor Newton-Raphson convergence residual differences and fixed-width ASCII RAW formatting precision.
- **IEC 60909 3-phase Short Circuit vs PSS®E (`|rel dIk''| <= 2%`):** Confirms network Thevenin reduction, transformer/generator impedance scaling, and voltage factor $c_{\max}$ agreement when both tools are configured with matching standard assumptions.
- **IEC 60909 Hand Checks (`<= 1e-3..1e-2 kA` abs, `<= 0.5%` rel):** Matches the exact acceptance bounds verified in `core/tests/test_short_circuit.py` and `core/tests/test_unbalanced_sc.py`.
- **IEEE 1584-2018 Annex D.2 (`<= 0.2%` rel on currents/CF, `<= 1.0%` rel on energy/AFB):** Matches `core/tests/test_arc_flash_2018.py`.
- **pandapower Round-Trip Consistency (`|dV| <= 1e-5 pu`, `|dAngle| <= 1e-4 deg`, `|dLoading| <= 1e-4 %`):** Matches `core/tests/test_parity.py`.

## 4. Running the Suite & Regenerating Reports

Run from `core/` using the project virtual environment (does **not** require PSS®E installed):

```powershell
cd core
..\.venv\Scripts\python -m voltengine.validation --out ..\docs\validation
```

Exit code is `0` when no case reports `FAIL` (`NO REFERENCE` and `INFO` rows never fail), and `1` if any corpus case reports `FAIL`.

## 5. Regenerating PSS®E Reference Fixtures

Regenerating the PSS®E reference JSONs requires a local licensed PSS®E 36.7 installation (50-bus starter license suffices for all corpus cases up to 39 buses) with PSS®E Python 3.14 at `C:\Python314\python.exe` and the project `.venv`:

```powershell
powershell -ExecutionPolicy Bypass -File tools\psse_oracle\build_references.ps1
```

Under the hood:
1. `tools/psse_oracle/build_references.py prepare` exports RAW files and bus-number maps into a temporary `%TEMP%` directory.
2. `tools/psse_oracle/psse_run.py` runs PSS®E `FNSL` and `arrbox.iecs.iecs_currents(0, 1, flt3ph=1, fltlg=1, cfactor=0, genxop=0, tpunty=..., lnchrg=1, shntop=1, loadop=2, brktim=0.1)` with per-case `tpunty` (`0` for `factory_sc_3ph` to preserve rated `11/0.415 kV` winding ratios; `1` for `savnw`/`ieee14/30/39`), plus `factory_sc_3ph_psse_defaults.json` under default harness options (`tpunty=1`) for the live convention-differences check. Pass `--seq <file>` if a `.seq` file is supplied for `1ph` SLG extraction.
3. `tools/psse_oracle/build_references.py assemble` maps bus numbers back to VoltGrid bus IDs, aligns load-flow angles to the slack bus, and writes `core/src/voltengine/validation/references/<case>.json`.
4. The temporary directory is deleted automatically.

## 6. Known Convention Differences vs PSS®E Defaults

Every corpus case above compares like with like and passes within tolerance. To keep default-behavior differences transparent without inflating failure counts, the runner also evaluates VoltEngine's own defaults against PSS®E's default options live and reports them as informational `INFO` rows in [REPORT.md](REPORT.md):

- **`savnw_sc_3ph` (`cos_phi=0.85` vs `1.0`):** `raw_import.py` assumes rated $\cos\varphi_{rG} = 0.85$ when RAW omits IEC machine data, whereas PSS®E `IECS` without a `.iec` file evaluates $K_G = c_{\max}$ ($\cos\varphi_{rG} = 1.0$).
- **`ieee14_sc_3ph` (LV $c_{\max} = 1.10$ vs $1.05$):** VoltEngine defaults to `lv_tol_percent=10` ($c_{\max} = 1.10$, IEC 60038-correct for 230/400 V LV systems), whereas PSS®E `cfactor=0` hard-codes $c_{\max} = 1.05$ (+6% LV tolerance) for all `< 1 kV` buses.
- **`factory_sc_3ph` (PV treatment, rated ratio, and LV $c_{\max}$):** VoltEngine includes `pv-1` inverter fault current (IEC 60909-0:2016 treats full-converter units as current sources), keeps the rated `11/0.415 kV` ratio with $K_T$ (`tpunty=0`), and applies $c_{\max} = 1.10$ at 0.4 kV, whereas PSS®E's default harness (`tpunty=1`, `loadop=2`, `cfactor=0`) resets the ratio to `11/0.400 kV`, drops negative-load PV, and uses $c_{\max} = 1.05$.

## 7. Open Limitations

- **PV / static generators in RAW export:** `raw_export.py` writes `StaticGenerator` (and `Storage`) elements as negative constant-power loads (`PL`), so PSS®E `IECS` (`loadop=2`) ignores them during short-circuit calculations. Inverter fault contribution is validated via VoltEngine's unit tests (`test_short_circuit.py`) rather than via PSS®E RAW export.
- **Unbalanced (`1ph` / `2ph`) faults not yet compared to PSS®E:** Cross-tool PSS®E short-circuit comparisons currently cover 3-phase (`3ph`) symmetrical faults only; comparing `1ph`/`2ph` faults against PSS®E requires `.seq` sequence-data export in `raw_export.py` and `--seq` assembly. Unbalanced `1ph` and `2ph` faults are currently verified against IEC 60909 analytical hand checks (`factory_sc_hand`).
- **IEC TR 60909-4 test network not yet in the corpus:** The standard IEC TR 60909-4 multi-voltage benchmark network requires three-winding transformers and asynchronous/induction-motor short-circuit sources, both of which are absent from the frozen `VoltGrid v1.0` schema.
