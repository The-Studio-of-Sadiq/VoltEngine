# Sample projects

Three real, loadable VoltGrid v1.1 grids. Open any of them with
**File → Open** (or **Ctrl+O**) in the desktop app, or load them through
the API/core (`VoltGrid.model_validate`). Each grid carries canvas
annotations pointing at the studies to try on it.

All three were validated on 2026-12-15 by reloading the JSON with
`VoltGrid.model_validate` and running an AC load flow
(`run_load_flow`): **all converge**.

## residential-lv.json — 400 V residential feeder

11 kV infeed → 250 kVA Dyn11 11/0.4 kV transformer → LV main bus → three
cable feeders (A/B/C) serving 22 houses (lighting/general loads) plus a
common-area HVAC load. Feeder cables carry zero-sequence data and
reliability rates; loads carry customer counts.

- Load flow: converged; LV bus voltages 0.980–0.989 p.u., transformer
  46% loaded, feeders 26–29%.
- EV-ready **by annotation only**: the notes at the Feeder C end explain
  modelling 7 kW/house EV charging (no EV load is included yet — add one
  per house at `bus-feeder-c`).

Try: **F5** load flow → **Scale loads ×2** (Studies) and watch Feeder C
voltage fall → **PV curve** (nose point) → **F6** short circuit (IEC
3ph/1ph) → **Contingency N-1** → **Distribution reliability** (customer
counts are set).

## industrial-mv.json — 11 kV factory with motors, capacitor, earthing

Built from `examples/factory_substation.volt.json` (11/0.415 kV,
1000 kVA transformer, MCC feeder, rooftop PV) and extended with v1.1
elements: two induction **Motors** (75 kW, 37 kW) and one synchronous
**Motor** (110 kW), a 150 kvar **capacitor shunt** (q = −0.15 Mvar) at the
LV busbar, and an **IEEE 80 earthing grid** (40×30 m, two-layer soil
100 Ω·m over 50 Ω·m at 1.5 m, 6 rods).

- Load flow: converged; MCC 0.988 p.u., transformer 90% loaded
  (capacitor + PV in service).
- The MCC load also remains as a motor-kind load, as in the factory base.

Try: **Motor starting** with target bus MCC-1 → **F6** short circuit in
IEC and again with the **ANSI pack** (duty view: momentary/interrupting/
30-cycle vs the ACB/MCCB ratings) → **QV curve** at the LV bus (then set
the shunt out of service in the Data tab and compare) → **IEEE 80
earthing** (then clear ρ₂/depth for the uniform-soil comparison) →
**Auto-size cables**.

## solar-plant.json — PV + BESS at an 11 kV MV bus

Utility PV: two 3.5 MWp blocks (static generators injecting 3.2 MW each)
on 0.8 kV collector buses stepping up through 4 MVA 11/0.8 kV
transformers to an 11 kV MV collection bus; a **2 MW / 4 MWh BESS**
storage on the MV bus (p_mw = −1.0, i.e. discharging 1 MW in this
snapshot; +p_mw = charging), plant auxiliary load, and an 11 kV overhead
line to the grid point of connection (slack).

- Load flow: converged; MV bus 1.007 p.u., transformers 79% loaded,
  POC line 83% (net export ≈ 6.3 MW toward the grid).

Try: **F5** then flip the BESS to charging in the Data tab (p_mw +1.0)
and re-run → **Hosting capacity** at the MV bus → **PV curve** /
**Time series** → set PV scaling to 0 for the night case (BESS +
auxiliaries only). Note: the PyPSA DER/BESS 8760 h dispatch runs only in
a Python/API install — the packaged desktop sidecar excludes PyPSA by
design (see `../user-guide.md` §5.9).

## Validation summary

| File | Schema | Loads? (`model_validate`) | Load flow converged | Key voltages |
|---|---|---|---|---|
| `residential-lv.json` | 1.1 | yes | **yes** | 0.980–1.000 p.u. |
| `industrial-mv.json` | 1.1 | yes | **yes** | 0.988–1.000 p.u. |
| `solar-plant.json` | 1.1 | yes | **yes** | 1.000–1.014 p.u. |

Re-check locally:

```powershell
.\.venv\Scripts\python.exe -c "import json; from voltengine.cgm.models import VoltGrid; from voltengine.solvers.studies import run_load_flow; g=VoltGrid.model_validate(json.load(open('docs/sample-projects/solar-plant.json'))); r=run_load_flow(g); print(r.converged, {k: round(v.vm_pu,4) for k,v in r.buses.items()})"
```
