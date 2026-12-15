# Two-layer soil earthing — method and validation

Task_now Step 5 / EN 50522 Annex L soil modelling. Implemented in
`core/src/voltengine/checks/earthing_ieee80.py` (design path,
`EarthingGrid.soil_resistivity2_ohm_m` + `soil_layer_depth_m`) and
`checks/earthing.py` (screening path).

## Method

Two-layer soil: upper layer resistivity ρ1 to depth d, lower layer ρ2
(infinite), reflection coefficient K = (ρ2−ρ1)/(ρ2+ρ1).

- **Grid resistance (Sverak Eq. 52)** uses the Sullivan-type equivalent
  resistivity ρ_eq = ρ1 (1+K) / (1 + K·exp(−(d+2h)/2h)), h = burial depth.
  Limits: K→0 ⇒ ρ_eq = ρ1; thick upper layer ⇒ harmonic mean
  2ρ1ρ2/(ρ1+ρ2). Published Sullivan/Nahman/Salama transcriptions differ in
  detail (see Nassereddine et al., IJEE 4(4), 2013, Eqs. 3–4); this
  single-expression form was selected because its limits are correct and it
  reproduces the Annex B.5 BEM result below.
- **Mesh/step voltages (Eq. 85/98)** keep ρ1 — the layer the grid conductors
  sit in; mesh voltages are a near-surface phenomenon.
- **Tolerable touch/step** unchanged (ρ1 with surface-layer derating Cs).
- `wenner_apparent_resistivity(ρ1, ρ2, d, a)` is the exact Sunde image series
  for Wenner traverses in two-layer soil (EN 50522 Annex L.1.3.3 fitting
  target); no automated curve fitting yet.

## Validation — IEEE Std 80 Annex B.5 (EPRI TR-100622 BEM)

Grid: 61 m × 61 m, 4 meshes/side (5 conductors/side, D = 15.25 m), 9 rods ×
9.2 m on the perimeter, wire Ø 0.01 m at 0.5 m, ρ1 = 300 Ω·m to 4.6 m over
ρ2 = 100 Ω·m (K = −0.5, ρ_eq = 150.3 Ω·m).

| Quantity | Published (BEM) | VoltEngine | Δ |
|---|---|---|---|
| Grid resistance Rg | 1.353 Ω | 1.299 Ω | −4.0 % |
| Corner-mesh voltage | 49.66 % of GPR | 47.61 % of GPR | −4.1 % |
| Max step voltage | 18.33 % of GPR | 21.60 % of GPR | +17.8 % |

Uniform-soil (ρ1 only) would give Rg = 2.594 Ω (+92 %). Independent tools
report Rg = 1.237 Ω (ETAP) and 1.576 Ω (current simulation method,
Mondal et al. 2017), so VoltEngine sits inside the published tool spread.
Test: `core/tests/test_earthing_two_layer.py`.

Caveat: rods penetrating into layer 2 are credited at their full length in
the Sverak/Schwarz length terms (as in the uniform IEEE 80 formulas); a
segment-level BEM would credit the lower-layer rod portion separately.
