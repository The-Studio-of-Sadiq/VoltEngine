# Formula review — arc flash, protection and ANSI C37 duty (V3)

Status: **internal review, partial** (`remaining_task.md` item V3). This
document records what was checked, against which published anchor, and what
was *not* checked. It is not an independent external review, and it is not a
substitute for the ETAP worked examples in V2 (still blocked — no licensed
ETAP reference material has been supplied). VoltEngine result labels state
the model used; when a label says “IEEE 1584-2018” or “ANSI C37.010” the
implementation below is the one that produced the number.

Review method for every item:

1. Trace the code formula-by-formula to the cited standard clause/equation.
2. Reproduce a published worked example (or PSS/E oracle case) and compare
   within a stated tolerance.
3. Check branch behaviour at model boundaries (range errors, reduced-current
   governing case, two-phase/earth-fault paths) in unit tests.
4. Record superseded models explicitly so legacy numbers are never mistaken
   for current-standard results.

## 1. Arc flash — IEEE Std 1584-2018 (`checks/arc_flash_2018.py`)

- Implements IEEE 1584-2018 clauses 4.4–4.10 with Tables 1–8: electrode
  configurations (VCB/VCBB/HCB/VOA/HOA), enclosure-size correction,
  arcing-current variation factor, reduced-current governing case, incident
  energy and arc-flash boundary, PPE category.
- Above the model range the Lee method is used and labelled as such
  (`method: "Lee (above 15 kV; IEEE 1584-2018 model not valid)"`). Nothing
  is extrapolated: a busbar outside the range of the model gets an error text
  that names it, also shown in the study messages, and no energy, boundary or
  PPE category. The range is 208 to 600 V with 0.5 to 106 kA and a gap of 6.35
  to 76.2 mm, or 601 V to 15 kV with 0.2 to 65 kA and a gap of 19.05 to 254 mm,
  each with a working distance of at least 304.8 mm.
- Typical geometry is used where no gap, distance or enclosure is entered, and
  each row lists it under `assumptions`. Up to 600 V: 25 mm and 457.2 mm. 601 V
  to 1 kV: 32 mm and 457.2 mm. Above 1 kV to 5 kV: 104 mm and 914.4 mm. Above
  5 kV: 152 mm and 914.4 mm. The published low voltage pairs are 25 mm with
  about 455 mm (panels and motor control centres) and 32 mm with 610 mm
  (switchgear), see OSHA 1910.269 Appendix E, tables 4 and 5. From 601 V to 1 kV
  the wider gap is combined with the shorter distance, because this gives more
  energy than either pair. At 690 V, 20 kA and 0.2 s (VCB) it gives
  8.59 cal/cm², against 8.14 and 5.43 for the two pairs. Until December 2026 the
  5 kV values were used in this band and gave 3.04 cal/cm². The boundary in this
  example went from 1639 to 1568 mm, so 5 kV class switchgear used in this band
  needs its real gap entered.
- Anchor 1 — IEEE 1584-2018 Annex D.2 worked example (480 V, 45 kA bolted,
  32 mm gap, 610 mm working distance, VCB): intermediate arcing current
  32.449 kA at 600 V, arcing current 28.793 kA, reduced 25.244 kA,
  enclosure correction 1.085, incident energies 11.585 and 53.156 J/cm²
  (reported in cal/cm²), boundaries 1029 mm / 2669 mm, governing case
  “reduced”, PPE category 3. Tolerances: 0.2 % on currents/correction,
  1 % on energies/boundaries (`validation/cases.py` case
  `ieee1584_2018_annex_d2`; `core/tests/test_arc_flash_2018.py`).
- Anchor 2 — an independent published walkthrough (480 V, 30 kA, VCB,
  25 mm gap, 50 ms clearing): Iarc,600 24.123 kA, Iarc 22.032 kA,
  VarCf 0.247, CF 1.000, E 11.145 J/cm², AFB 753.1 mm
  (`test_arc_flash_2018.py::test_dreiym_480v_30ka_case`).
- Legacy module `checks/arc_flash.py` is the **IEEE 1584-2002** closed-form
  model. It was corrected in December 2026: the energy uses the arcing current
  and not the bolted current, a second division by 4.184 is gone, and the
  distance exponents, typical gaps and typical distances follow the published
  values. Earlier 2002 results were mostly too low, often by 2 to 7 times.
  It is checked against the Phillips 480 V example (0.969 cal/cm², boundary
  0.401 m) and the SEL 4.16 kV example (120 and 125 J/cm²) in
  `core/tests/test_arc_flash.py`. Below 1 kV the 100 % and 85 % arcing currents
  each have their own clearing time, relay or entered (`clearing_times_min`),
  and the higher energy is given. Outside 0.208 to 15 kV, 0.7 to 106 kA or a gap
  of 13 to 153 mm there is an error and no energy; above 15 kV the Lee method
  is used.
- The 2002 docstring and result field (`"model": "IEEE 1584-2002"`) name the model,
  and the standard note warns it is *not* the 2018 revision. It is retained
  only for comparison/backward compatibility; new UI studies use the 2018
  engine.
- Not reviewed here: validation against ETAP arc-flash examples (V2 blocked),
  and clearing times — those come from the protection model (§2) or user
  input, so a wrong relay setting propagates linearly into incident energy.

## 2. Protection / TCC (`checks/tcc.py`)

- IEC 60255 inverse-time families (standard inverse, very inverse, extremely
  inverse, long-time inverse) and definite-time elements, plus IEEE C37.112
  families (moderately/very/extremely inverse) using the published form
  `t = TMS * (A / (M**p - 1) + B)` with the standard A/p/B coefficient sets.
  Curve equations are parameterised by pickup and time multiplier in the
  usual way; tests assert curve values at multiple multiples (`M`) and
  coordination margins between upstream/downstream devices.
- Endpoint/API behaviour is covered by `core/tests/test_tcc.py` and
  `test_tcc_endpoint.py`; earthing clearing-time interaction by
  `test_earthing_tcc_clearing.py`.
- **Data limitation (F2/F3, blocked):** manufacturer relay/breaker/fuse
  curves are *not* in the catalog. Presets shipped are generic/labelled
  typical (`data_quality: "typical"`, generic IEC families); the relay TCC
  catalog is empty rather than filled with invented branded curves. Formula
  review therefore covers the mathematics and the generic IEC/IEEE curve
  families only — device-specific verification needs owner-supplied
  datasheets (remaining_task F2/F3).

## 3. ANSI short-circuit duty — IEEE C37.010 (`solvers/ansi_c37010.py`)

- Implements the C37.010 E/X method for three-phase faults and the
  documented extensions used by the app: first-cycle (momentary) and
  interrupting networks with C37.010 multiplying factors, remote/local
  generator treatment, motor contribution with size-based X/R defaults,
  decrement curves, and two-phase / single-line-to-ground duty paths.
  Crest factors follow C37.010-2016 (2.7× / 2.6×) with exact-√2 variants
  selectable where the standard allows.
- Anchors: the validation suite carries PSS/E-anchored ANSI duties
  (motors, 3-winding transformers, 30-cycle, two-phase) in
  `validation/cases.py` plus factory-grid cases; unit tests in
  `test_ansi_c37010.py`, `test_ansi_sc.py`, `test_ansi_v11.py`,
  `test_ansi_decrement.py`.
- Documented deviations/limits: (a) accuracy is screening-grade in places —
  see `docs/validation/REPORT.md` per-case comparison; (b) ANSI SLG has no
  zero-sequence path through 3-winding transformers; (c) multiplying-factor
  curves are digitised grids (`ansi_mf_curves.py`) — interpolation error is
  bounded by grid density, not zero. These are stated in the module
  docstring and result messages rather than hidden.

## 4. Neighbouring formulas reviewed with the same method

- **IEC 60909 short circuit** (incl. TR 60909-4 worked cases for unbalanced
  faults): validation cases in `validation/cases.py`; see REPORT.md.
- **IEEE 80 earthing, two-layer soil** (`checks/earthing_ieee80.py`):
  Sullivan equivalent resistivity
  `rho_eq = rho1 (1+K) / (1 + K·exp(−(d+2h)/2h))`, K = (ρ2−ρ1)/(ρ2+ρ1),
  applied to grid resistance while mesh/step voltages keep ρ1. Validated
  against IEEE Std 80 Annex B.5/Exhibit 1 (Rg 1.299 Ω vs published 1.353 Ω,
  Em within ~4 %, Es within ~18 %) — `core/tests/test_earthing_two_layer.py`.
  Wenner apparent-resistivity inversion for two-layer interpretation is in
  the same module; method note in `docs/reference-data/earthing-two-layer.md`.
- **Battery discharge Kt** (`solvers/kt_tables.py`): precedence
  `kt_curve` → named `kt_table` → recommended published table (chemistry +
  end-voltage match within 0.03 V) → Peukert fallback; lithium-ion tables are
  labelled `kt_source="approximation"`. Notes in
  `docs/reference-data/battery-kt.md`.
- **Load flow vs PSS/E oracle (V1):** savnw (23 buses) worst |dV| 2.7e-6 p.u.,
  worst slack-aligned |dAngle| 4.8e-5°; branch flows over 34 branches worst
  |dP| 0.0003 MW / |dQ| 0.006 Mvar. IEEE 14-bus RAW round-trip (second LF
  network): worst |dV| ~2e-6 p.u., |dAngle| 0.0034°, flows ≤0.053 MW /
  0.012 Mvar over 20 branches. Golden tests:
  `core/tests/test_psse_oracle_golden.py`; evidence in
  `tools/psse_oracle/evidence/`. Remaining V1 gap: PSS/E short-circuit-duty
  oracle corpus (LF flows done; SC duty vs PSS/E still only factory/ANSI
  anchored).
- **Dynamics:** classical model honours per-machine `h_s`/`d_pu`; ANDES
  detailed machines (GENROU+EXST1+TGOV1) selected by `Generator.xd_pu` /
  `detailed=true`; EMT SMIB uses Park-derived dq flux states
  `[δ, ωpu, ψ1, ψ2, λE]` with swing equation
  `dω/dt = (Pm − Te − D(ω−1)) / (2H)` (no extra ω₀ factor — early draft bug
  found and fixed against analytic SMIB period 0.938 s; EMT measured
  0.98 s). See `HANDOFF.md` step 5b/5c entries and
  `core/tests/test_emt_smib.py`, `test_dynamics_andes_detailed.py`.

## 5. What remains open (honest status)

- V2 ETAP worked examples (LF/SC/TCC/arc flash): **blocked** — reference
  material not supplied; nothing in this document claims ETAP parity.
- True independent review: this review was performed by the project
  maintainers against published worked examples. An external reviewer with
  the standard texts could still find transcription errors in coefficient
  tables; the worked-example anchors bound, but do not eliminate, that risk.
- Manufacturer device data (F2/F3): **blocked** on owner-supplied datasheets.
- PSS/E SC-duty oracle corpus and a third LF network: pending (V1 partial).

## 6. How to re-run the evidence

```powershell
.\.venv\Scripts\python.exe -m pytest core/tests/test_arc_flash_2018.py core/tests/test_tcc.py core/tests/test_ansi_c37010.py core/tests/test_psse_oracle_golden.py core/tests/test_earthing_two_layer.py -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m voltengine.validation --out docs\validation
```
