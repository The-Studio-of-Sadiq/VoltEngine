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
| `savnw_sc_2ph`, `ieee14/30/39_sc_2ph`, `factory_sc_2ph` | `short_circuit_iec` | Matching savnw, IEEE, and factory cases | PSS®E IECS `fltll`; compared at 2% relative tolerance |
| `factory_sc_1ph`, `ieee14/30/39_sc_1ph` | `short_circuit_iec` | Factory and IEEE cases with paired RAW/SEQ | PSS®E IECS `fltlg`; typical IEEE zero-sequence assumptions below; compared at 2% relative tolerance |
| `savnw_ansi_3ph`, `ieee14/30/39_ansi_3ph`, `factory_ansi_3ph` | `short_circuit_ansi` | Matching savnw, IEEE (60 Hz) and factory (50 Hz) cases | PSS®E 36.7.1 activity ANSI (`ansi_3`): symmetrical and asymmetrical interrupting kA, X/R and multiplying factor at every bus; settings in §2a |
| `factory_ansi_1ph`, `ieee14/30/39_ansi_1ph` | `short_circuit_ansi` | Factory and IEEE cases with paired RAW/SEQ | PSS®E ANSI single-line-to-ground columns (`lg_*`) |
| `factory_ansi_2ph` | `short_circuit_ansi` | Factory substation (50 Hz) | PSS®E ANSI 3ph duty scaled by $\sqrt{3}/2$ ($Z_2=Z_1$ line-to-line; `ansi_3` has no LL columns — probe-verified fixed 3ph/LG/LLG report) |
| `ansi_mf_sweep` | `ansi_mf_sweep` | One-bus 13.8 kV, 60 Hz case | PSS®E multiplying factors at 532 regular points plus 600 random off-grid points (3ph and SLG), abs tolerance 0.003 |
| `ansi_motor_hand` | `hand_check` | 13.8 kV bus: 500 MVA X/R 15 utility, 1500, 300 and 30 hp induction motors | C37.010 E/X arithmetic written out in `runner._run_ansi_motor_hand_case` (first-cycle and interrupting networks, motor multipliers) |
| `factory_sc_hand` | `hand_check` | 11 kV infeed + factory 11/0.4 kV | IEC 60909-0 hand checks (`3ph` max/min, `2ph`, `1ph`) |
| `ieee1584_2018_annex_d2` | `arc_flash` | 480 V, 45 kA bolted, VCB | IEEE Std 1584-2018 Annex D.2 worked example |
| `ieee_roundtrip_consistency` | `consistency` | IEEE 9, 14, 30, 33bw, 39 | pandapower 3.5.6 native AC load-flow round-trip |

\* **Typical SC data applied identically for both tools where missing on IEEE 14/30/39:** generators `xdss_pu = 0.2`, `cos_phi = 0.85`, `rdss_ohm` from `X/R = 20` (with `vn_kv` from the connected bus); external grids `s_sc_max_mva = 1000 MVA`, `rx_max = 0.1`.

### 2a. ANSI C37.010 cases: method and aligned settings

VoltEngine's ANSI solver (`core/src/voltengine/solvers/ansi_c37010.py`) uses the C37.010 E/X method: separate X-only and R-only network reductions give X/R, with first-cycle and interrupting networks and the C37.010 machine reactance multipliers. Multiplying factors come from the C37.010 curves (3ph local, 3ph/SLG remote, SLG local; total or symmetrical rating basis), sampled from PSS®E on a grid of contact parting time 1.5-8 cycles by X/R 1-130 (`solvers/ansi_mf_curves.py`, generated by `tools/psse_oracle/ansi_mf_grid.py`). Between grid points they are interpolated bilinearly; beyond 8 cycles or X/R 130 they are clamped. The 600 off-grid sweep points check the interpolation: the worst error is 0.0009, with PSS®E rounding to 3 decimals.

PSS®E-aligned settings on both sides: subtransient machine reactances; local (ac+dc) decrement forced (PSS®E applies either local or remote to every bus, while VoltEngine's default `auto` interpolates by NACD); IEEE total-current basis; contact parting 0.05 s (3 cycles at 60 Hz, 2.5 at 50 Hz); prefault 1.0 pu; E/Z with R and X from the separate reductions (PSS®E report option "R and X considered"; VoltEngine's default is E/X); R = X/40 for branches and X/80 for machines where R = 0; loads, line charging and shunts zeroed; taps kept; phase shift zeroed; no motors (the PSS®E cases have none).

Tolerances: symmetrical and asymmetrical kA 0.5 % relative; X/R 0.5 % relative or 0.02 absolute, whichever is larger (PSS®E prints 2 decimals); multiplying factor 0.003 absolute. At buses with no zero-sequence path, SLG X/R is undefined (PSS®E prints 1.0 as a placeholder) and is not compared; the currents use the 10 A absolute floor described in §7.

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
2. `tools/psse_oracle/psse_run.py` runs PSS®E `FNSL` and IECS. It selects `flt3ph`, `fltll`, or `fltlg` for each task and loads paired `.seq` using `psspy.resq` for SLG. Two-phase current is recorded from `fltll[i].ib`; 1ph current is recorded from `fltlg[i].ia` only when sequence data loads.
3. `tools/psse_oracle/build_references.py assemble` maps bus numbers back to VoltGrid bus IDs, aligns load-flow angles to the slack bus, and writes `core/src/voltengine/validation/references/<case>.json`.
4. The temporary directory is deleted automatically.

## 6. Known Convention Differences vs PSS®E Defaults

Every corpus case above compares like with like and passes within tolerance. To keep default-behavior differences transparent without inflating failure counts, the runner also evaluates VoltEngine's own defaults against PSS®E's default options live and reports them as informational `INFO` rows in [REPORT.md](REPORT.md):

- **`savnw_sc_3ph` (`cos_phi=0.85` vs `1.0`):** `raw_import.py` assumes rated $\cos\varphi_{rG} = 0.85$ when RAW omits IEC machine data, whereas PSS®E `IECS` without a `.iec` file evaluates $K_G = c_{\max}$ ($\cos\varphi_{rG} = 1.0$).
- **`ieee14_sc_3ph` (LV $c_{\max} = 1.10$ vs $1.05$):** VoltEngine defaults to `lv_tol_percent=10` ($c_{\max} = 1.10$, IEC 60038-correct for 230/400 V LV systems), whereas PSS®E `cfactor=0` hard-codes $c_{\max} = 1.05$ (+6% LV tolerance) for all `< 1 kV` buses.
- **`factory_sc_3ph` (PV treatment, rated ratio, and LV $c_{\max}$):** VoltEngine includes `pv-1` inverter fault current (IEC 60909-0:2016 treats full-converter units as current sources), keeps the rated `11/0.415 kV` ratio with $K_T$ (`tpunty=0`), and applies $c_{\max} = 1.10$ at 0.4 kV, whereas PSS®E's default harness (`tpunty=1`, `loadop=2`, `cfactor=0`) resets the ratio to `11/0.400 kV`, drops negative-load PV, and uses $c_{\max} = 1.05$.

## 7. Open Limitations

- **PV / static generators in RAW export:** `raw_export.py` writes `StaticGenerator` (and `Storage`) elements as negative constant-power loads (`PL`), so PSS®E `IECS` (`loadop=2`) ignores them during short-circuit calculations. Inverter fault contribution is validated via VoltEngine's unit tests (`test_short_circuit.py`) rather than via PSS®E RAW export.
- **savnw 1ph is out of scope:** zero-sequence network data exists only in the PSS®E source files and cannot be imported into VoltGrid. VoltGrid has no `.seq` import; this suite only exports VoltGrid sequence data to PSS®E. The savnw 2ph case needs no zero-sequence data because pandapower uses Z2=Z1.
- **Sequence data mirror pandapower, element by element** (`raw_export.grid_to_seq_text`, mapping table in its docstring): generators Z2 = Z1 = R''+jX'' and an isolated zero sequence (pandapower stamps a finite 1/(1000+j1000) shunt per generator bus; the SEQ file earths the machine through ZRG = 9999 pu); external grid X0 = x0x*X1, R0 = r0x0*X0, solidly earthed; lines r0/x0/c0; transformers by vector group with PSS/E connection codes YNyn = 1, YNd = 2, Dyn = 3, anything else = 4 (no path). VoltGrid generators carry no own zero- or negative-sequence fields, so a machine with an earthed neutral cannot be represented yet.
- **Buses with no zero-sequence path (1ph):** PSS/E returns exactly 0 kA; VoltEngine returns a few amperes from pandapower's finite generator shunt (6.2 A at worst, IEEE 14 LV buses). A relative error against 0 is undefined, so these rows use an explicit 10 A absolute floor, labelled in REPORT.md. All other rows keep the 2 % relative tolerance.
- **IEEE 1ph typical sequence assumptions:** Identically in both tools, lines use `r0=3*r1`, `x0=3*x1`, `c0=c1`; transformers use `vk0=vk`, `vkr0=vkr`, vector group `YNd11` (grounded-wye HV and delta LV); external grids use `x0/x1=1`, `r0/x0=0.1`. Generator data remain `xdss_pu=0.2`, `cos_phi=0.85`, X/R=20; ext-grid positive-sequence data remain 1000 MVA, rx=0.1.
- **ANSI limitations:** VoltGrid has no synchronous motors, no transient or synchronous reactances (so no 30-cycle network) and no three-winding transformers. Induction motors come from `Load(kind="motor")` with stated defaults (rating from P and Q, or P/0.85; LRC 6; X/R by size; hp from P at 0.92 efficiency), each overridable through the `ansi_lrc`, `ansi_xr` and `ansi_hp` tags. In NACD, induction motors and external grids count as remote sources (their AC decay is already in the reactance multipliers); generators are local unless they are behind two or more transformations or their effective reactance is above 1.5 X''d. Motor contribution is validated by the hand check only: PSS®E's ANSI activity was not run with motors. No 2ph ANSI calculation.
- **Generator zero sequence in the SEQ export** is earthed through ZRG + jZXG = 9999 + j9999 pu. With ZXG = 0, PSS®E's X-only reduction (ANSI) saw a solid earth at every generator bus, while the IEC results were unaffected.
- **IEC TR 60909-4 test network not yet in the corpus:** The standard IEC TR 60909-4 multi-voltage benchmark network requires three-winding transformers and asynchronous/induction-motor short-circuit sources, both of which are absent from the frozen `VoltGrid v1.0` schema.
