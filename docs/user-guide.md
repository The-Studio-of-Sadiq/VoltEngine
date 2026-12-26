# VoltEngine User Guide

A tour of the app by workflow. For installation, the solver sidecar,
optional ANDES/API-token setup, where files live, and uninstall, see
[Getting started](getting-started.md). Example grids are in
[sample-projects/](sample-projects/) (and `examples/` in the repo).

> **Status:** pre-alpha (0.2.0-alpha.1). Installers are **unsigned**;
> manufacturer relay/breaker libraries are generic presets (see
> [Limitations](#known-limitations)); the AI panel needs your own provider
> key. Everything below is local-first — studies run on your machine.

## 1. Canvas / SLD editing

VoltEngine is an SLD editor: the diagram *is* the model. Every element you
place is stored, with its canvas position, in one VoltGrid JSON grid.

- **Equipment palette** (toolbar / palette panel): Busbar, External Grid,
  Transformer, Three-winding transformer, Cable/Line, Load, Motor, Solar PV
  (static generator), Generator, Battery BESS (storage), Capacitor bank
  (shunt), Circuit breaker/switch. Click to add, or drag onto the canvas.
  Lines/cables are drawn between buses; transformers between HV/LV buses.
- **Editing**: click an element to select it and edit its parameters in the
  inspector (name, buses, ratings, impedance, tap, catalog reference,
  reliability data, in-service flag, …). Drag to move; **R** rotates the
  selected self-contained element; **Delete** removes it.
- **Annotations**: free-text notes pinned to the canvas (stored in the
  grid). Double-click to edit (Enter commits, Esc cancels), drag to move.
  The sample projects use annotations to point at the studies worth trying.
- **Result badges**: after a load flow, buses show voltage and branches
  show loading on the canvas. After a short circuit, buses show fault kA.
- **Symbols — IEC/IEEE toggle**: the canvas symbols switch between
  IEC 60617 and IEEE 315 sets (buttons in the toolbar; persisted per user,
  `voltengine-symbols`). The choice is a display preference only — it never
  changes the electrical model. (Note: transformer glyphs are shared
  between the two sets, and the SLD PDF export currently always uses its
  own schematic rendering.)
- **Themes**: light (default) and dark, toggled from the title-bar gear
  menu and persisted (`voltengine-theme`). The SLD PDF export honours the
  active theme.
- **Workspace tabs**: several grids can be open as tabs above the canvas;
  unsaved changes show a dirty dot. Switching tabs snapshots the current
  grid.
- **Benchmarks**: IEEE 9/14/30/33-bus (and 39 via API) test systems load
  from the benchmark controls — handy first grids if you have no project yet.

## 2. Data tab (spreadsheet editing) and the DC/earthing editor

The **Data** drawer tab is a bulk-edit spreadsheet over the same grid:
buses, transformers, lines, loads and PV (and the other elements) as
editable tables that commit on blur — faster than clicking elements one
by one. It also hosts the **DC & earthing editor**:

- **DC system**: DC buses, batteries (chemistry, cells, capacity/rate,
  float/end cell voltage, ageing & margin factors, optional manufacturer
  `kt_curve` or a built-in published Kt table), chargers, DC loads with
  duty cycles, and DC feeder lines.
- **Earthing grids**: geometry, conductor, rods, soil resistivity — with
  optional **two-layer soil** (upper-layer resistivity ρ1 + depth *d*,
  lower-layer ρ2). Set both ρ2 and *d* or neither; the editor enforces the pair.

## 3. Projects: files, scenarios, Git, packs

- **Single-file grids**: open/save `.volt.json` / `.json` VoltGrid files
  (File menu, **Ctrl+O**, **Ctrl+S** save, **Ctrl+Shift+S** save-as via the
  native dialogs in the desktop app). The window title shows unsaved state.
- **`.volt` project directories**: a folder `<name>.volt/` containing
  `project.json`, `scenarios/`, `reports/` and pinned `packs/`. Save
  named **scenarios** into it, set one active, open/delete scenarios from
  the Project sidebar, and search across the project (search results open
  the scenario and select the element).
- **Git snapshots, branches and diff**: initialise Git for a project from
  the sidebar, commit snapshots (it saves first), list/create/checkout
  branches (checkout is refused on a dirty tree unless forced), and view a
  **parameter-level diff** against HEAD or another grid — added / removed /
  changed elements; clicking a diff row selects the element on the canvas.
  Study results are ignored by the diff.
- **Pinned packs**: a project can pin its own Standards Pack copy;
  pack install/rollback is covered in [§10](#10-standards-packs-catalog-and-rates).

## 4. Command palette

**Ctrl+K** (or Cmd+K) toggles the centred command palette; **Esc** closes
it. Type to filter commands — studies, exports, symbol/theme toggles,
project actions and more are all reachable without hunting through menus.

## 5. Studies

Run studies from the Studies section (top bar fault-type/case selectors
apply to fault studies), or with **F5** (load flow) / **F6** (short
circuit). The **Studies drawer tab** shows a plain-language summary, a
results table and the raw JSON for the last run. Choose a **target bus**
(and motor kVA where relevant) for bus-specific studies.

### 5.1 Steady state

| Study | What it does |
|---|---|
| Load flow (F5) | AC load flow via pandapower; convergence, bus V/angle, branch loading/current |
| Model check | Islands, dangling references, bad parameters (the PSS/E CHECK equivalent) — run this first on imported/.volt files |
| DC load flow | Lossless DC angles + branch flows against the slack reference |
| Unbalanced load flow | Per-phase voltages/currents and voltage-unbalance factor (VUF, 2% default limit) |
| Time series | Load flow at scaled snapshots (the UI runs base ×1.0 / peak ×1.5 / stress ×2.0) and reports the worst step |
| OPF | Cost-minimised generation dispatch |
| SCOPF | Security-constrained OPF: base OPF → N-1 screening → corrective redispatch loop until N-1 secure (heuristic) |
| Contingency N-1 | Every single-element outage vs the base case, incl. buses isolated by the outage |
| PV curve | Scale load up until voltage collapse (nose point) |
| QV curve | Target-bus voltage vs capacitive injection swept at that bus |
| Flow sensitivities (PTDF) | Branch-flow sensitivity matrix vs bus injections |
| Voltage sensitivities | dV/dP and dV/dQ at injection buses |
| Line constants | Per-km R/X/C (positive + zero sequence) from overhead geometry or coaxial cable geometry — the mini-form has overhead/cable presets |
| Areas / Scale loads | Load & generation totals per area; replace the grid with scaled loads (undoable) |

### 5.2 Faults: short circuit and breaker duty

- **IEC 60909** (F6): 3-phase, 1-phase and 2-phase faults, max/min cases
  from the top-bar fault-type and case selectors. Needs the slack's
  short-circuit power (S″k, R/X) and, for 1-phase, zero-sequence data —
  the model check warns when these are missing.
- **ANSI C37.010**: select the ANSI pack (or `standard: ANSI_C37`) for the
  E/X duty calculation. Results show a dedicated **duty view** per bus —
  first-cycle (momentary) symmetrical kA, interrupting symmetrical and
  asymmetrical kA at contact parting, 30-cycle delayed duty, peak making
  current — each checked against the smallest rated CB at the bus
  (breaking Icu and making rating). Motors (induction brackets, synchronous
  machines) and 3-winding transformers are included in the ANSI model.
- **Breaker duty**: every switch's fault duty vs its ratings, incl. margin.

### 5.3 Protection, safety and sizing

- **Auto-size cables**: per line, the smallest pack-catalogue cable (same
  conductor/insulation/voltage family) passing ampacity, voltage-drop
  (default 2.5%) and adiabatic short-circuit withstand
  (S ≥ Ik·√t/k). The Studies table offers **Apply** per undersized line
  (undoable with Ctrl+Z); re-run to verify.
- **Motor starting**: starting voltage dip, voltage during start and
  starting current for a motor of the given kVA at the target bus.
- **Arc flash (IEEE 1584-2018)**: incident energy, arc-flash boundary and
  NFPA 70E PPE category per bus (average + reduced arcing-current cases;
  electrode configuration / enclosure / working-distance options via the
  API). **NFPA 70E labels**: after a 2018 run, generate the printable
  PDF label sheet (one label per bus row).
  The clearing time comes from the relay settings when a relay protects
  every supply to the busbar. It is read at the part of the **arcing**
  current that flows through that relay, then the breaker time is added.
  The table says where each time comes from:
  - *from relay settings*: every supply has a relay that trips;
  - *assumed*: something is uncertain, and a message says what. A relay
    that does not trip at the arcing current gives 2 s;
  - *default*: no usable relay, 0.2 s. The real time, and so the energy,
    can be higher.

  A busbar outside the range of the method (2018: 0.5 to 106 kA up to 600 V,
  0.2 to 65 kA above) gets a message and no energy. From 601 V to 1 kV the
  typical values are a gap of 32 mm and a working distance of 457 mm; enter
  your own for 5 kV class switchgear.

  Set **Longest exposure time (s)** if people can move away from the arc;
  leave it empty for no limit. Changing a relay marks the arc-flash result
  as out of date.
- **TCC / protection coordination**: the TCC drawer tab edits
  relays (bus, circuit, CT ratio, primary pickup, curve, TMS — with
  sliders) and
  upstream/downstream pairs, plots IEC 60255 SI/VI/EI and IEEE C37.112
  MI/VI/EI curves on log-log axes, and reports PASS/FAIL against the
  required CTI margin. If no fault currents are supplied, they come from
  an internal 3-phase short-circuit run. The fault is at the busbar of the
  downstream relay, and each relay is read at the current it measures itself,
  also across a transformer. The plot shows all currents at the lowest
  voltage. Not covered: two-phase faults behind a delta-star transformer,
  where one phase on the high-voltage side carries 15 % more, and earth-fault
  relays. TCC-derived clearing times can also feed the
  arc-flash study. **Circuit** is the line, transformer or supply whose
  current the relay measures. Set it: without it, arc flash cannot tell an
  incomer relay from a feeder relay, and coordination has to assume one.
- **Explainer**: rule-based explanations of violations and
  non-convergence, in the language chosen in the settings menu (API: `lang`).

### 5.4 Earthing (IEEE 80)

The **IEEE 80 earthing** study designs/checks each earthing grid in the
model: grid resistance (Sverak), mesh and step voltages vs tolerable
limits, GPR, and conductor thermal sizing. With two-layer soil data it
uses the Sullivan equivalent resistivity ρ_eq for grid resistance while
retaining ρ1 for mesh/step/tolerable voltages, and reports the model and
reflection coefficient used. With no second layer it is the uniform-soil
model. (Validated against the IEEE Std 80 Annex B example — see
`docs/validation/REPORT.md`.)

### 5.5 DC systems

The **DC system** study sizes each battery bank by the IEEE 485 section
method (built-in published Kt tables for common lead-acid/NiCd families —
clearly flagged in the assumptions when one is auto-selected; add your
own `kt_curve` for a specific manufacturer's cell), sizes chargers per
IEEE 946, and reports radial DC voltage drop and DC fault current per
path. Li-ion banks use the Ah/energy method.

### 5.6 Reliability

**Distribution reliability**: load-point FMECA with breaker protection
zones, normally-open ties and sectionalising, reporting IEEE 1366
SAIFI/SAIDI/CAIDI/ASAI and ENS/AENS. Element failure/repair/switching
data can be set per element (inspector or Data tab); missing fields are
defaulted and listed in the result. Validated against the published RBTS
Bus 2 indices by hand calculation; tie-feeder capacity limits are not
modelled.

### 5.7 Power quality

- **Harmonic scan**: frequency scan with illustrative harmonic injections
  at the target bus (the UI injects 5th = 50 A, 7th = 30 A) → bus THD.
  Motors are included as impedances; take converter-fed motors out of
  service for this study. Treat it as a screening scan: replace injections with your converter's
  spectrum for a design study (API).
- **IEEE 519 check**: per-order harmonic-current limits from Isc/IL at
  the target bus (default 5th/7th/11th), TDD and overall PASS/FAIL. Run a
  three-phase short circuit first: the limits depend on the fault current.
  Busbars joined by closed breakers count as one connection point.

### 5.8 Dynamics and stability

Three engines, all with rotor-angle / speed / voltage plots in the
Studies tab:

1. **Dynamics (classical)**: swing-equation transient stability for a
   fault at the target bus (1.0–1.15 s, z = 0.05 p.u.) or a saved
   scenario, using generator H, damping and X'd where set.
2. **ANDES detailed RMS**: fault at the target bus (UI default
   1.0–1.15 s, z = 0.05 p.u.). Generators with transient data set
   (`xd` present, or forced detailed) run as GENROU machines with EXST1
   exciter and TGOV1 governor instead of classical models. ANDES is not
   bundled — install the optional runtime from the Studies tab panel
   (see [Getting started](getting-started.md#4-optional-andes-dynamics-runtime-studies-tab));
   in a Python/API install it works in-process if installed.
3. **EMT SMIB**: dq-flux single-machine infinite-bus simulation with a
   balanced terminal fault and instantaneous va/ia waveforms.
   **SMIB only** — it is a teaching/screening model of one machine
   against an infinite bus, not a multi-machine EMT study.

### 5.9 DER, storage and hosting (Python/API installs)

- **DER/BESS dispatch (PyPSA)**: hourly LP dispatch + storage arbitrage
  over 8760 h (UI) with synthesised profiles; objective, curtailed
  energy, peak loading and per-storage charge/discharge.
- **PV hosting capacity**: additional PV (MW) the target bus can host
  before overload/curtailment binds (168 h representative week in the UI).

> These two need PyPSA, which is **excluded from the packaged desktop
> sidecar by design** — they work in a Python/API install
> (`pip install -e core[pypsa]`) and return 501 in the frozen app.

### 5.10 OpenDSS

**OpenDSS unbalanced LF** runs a three-phase unbalanced load flow through
OpenDSSDirect as an independent cross-check of the pandapower result
(per-phase bus voltages, losses, iterations). Included in the packaged app.

An imported transformer without a vector group gets an assumed one. Studies that
depend on it say so. Open the transformer editor, Rating tab, and confirm the
group or choose the right one: earth-fault currents depend on it.

## 6. AI panel (bring your own key)

The **AI assistant** panel is BYOK: configure any OpenAI-compatible
provider (OpenAI, Ollama `http://localhost:11434/v1`, vLLM, LiteLLM) with
base URL + model (+ API key when the provider needs one). The key is sent
only to your local sidecar per request and is not stored by the app; for
API installs the same settings come from `VOLTENGINE_LLM_BASE_URL`,
`VOLTENGINE_LLM_MODEL`, `VOLTENGINE_LLM_API_KEY` (and
`VOLTENGINE_LLM_TIMEOUT_S`). **There is no bundled model and no VoltEngine
key — LLM features need your own provider.**

- **Prompt-to-grid**: describe a grid in words; the reply is validated
  against the VoltGrid schema (with one repair pass), laid out, and load-flow
  checked. Nothing changes in your canvas until you explicitly apply it —
  review the proposed grid first.
- **Narrate report**: plain-language narration of the current results;
  without a provider it falls back to the rule-based explainer.
- **Suggest fixes (autofix)**: preview-only fix suggestions for model
  problems — apply nothing automatically.
- **Pack RAG**: questions answered from the active Standards Pack text
  with citations (`/llm/rag`).

## 7. Script terminal

A guarded Python console runs small scripts against the current grid on
the local sidecar (e.g. `lf = run_load_flow(grid)` then print
`lf['converged']`). Output and errors come back in the console. It is a
convenience for quick what-if checks in your own local app — write it as
untrusted-input-free, short-lived code; it exposes the same study helpers
as the API, not a sandbox for untrusted scripts.

## 8. Import / export

**Import**

| Format | Notes |
|---|---|
| PSS/E RAW (v33+) | Sequential RAW dialect; auto-layout (ELK) positions the imported SLD. RAW re-import does not recreate induction motors from CIMIND records. A machine that draws power comes back as a synchronous motor, or as a load if it also supplies reactive power. |
| CGMES | CIM XML import (IEC 61970) into VoltGrid |
| DXF | Layered DXF import (also exported, below) |
| VoltGrid `.volt.json` / `.volt/` | Native project files (§3) |
| Benchmarks | IEEE 9/14/30/33bw built-in |

**Export** (toolbar/palette buttons and Ctrl+K commands)

| Format | Notes |
|---|---|
| SLD SVG / PNG | Schematic from the canvas layout; PNG renders at 2× |
| SLD PDF | ReportLab PDF, light/dark theme, optional load-flow overlay, A4/A3 auto-fit |
| DOCX report | Engineering report: summary, SLD schematic, LF/SC tables, cable schedule, arc-flash and violations tables |
| Compliance report | HTML and PDF, per-pack templates (incl. BNBC filing template) |
| Compliance dashboard | PASS/FAIL/WARNING/NOT-EVALUATED roll-up per pack |
| BOM — JSON / XLSX / CSV | XLSX has BOM, cable schedule (grouped by catalogue ref, parallel metres), switchgear and totals sheets; currency follows the pack currency selector (USD/GBP/INR/AED/BDT per pack rate cards) |
| Results XLSX | Study results as a spreadsheet |
| PSS/E RAW (v36) | Export incl. 3-winding and CIMIND motor records |
| DXF | Layered drawing export (substation layout) |
| Arc-flash labels PDF | NFPA 70E label sheet (§5.3) |

## 9. MCP tools

VoltEngine ships a Model Context Protocol server (`volt-mcp`, stdio) with
20 tools, and the in-app **MCP TOOLS** panel runs the same catalogue
against your local API so you can try them without a chat client:
`list_packs`, `run_load_flow`, `run_short_circuit`, `generate_bom`,
`export_compliance_report`, `check_model`, `run_contingency`,
`run_time_series`, `run_opf`, `pv_curve`, `qv_curve`, `run_dynamics`,
`harmonic_scan`, `motor_starting`, `arc_flash`, `breaker_duty`,
`size_cables`, `search_catalog`, `explain_issues`,
`compliance_dashboard`. Connect any MCP client to `volt-mcp` to drive
studies from an agent; tools take the same payloads as the REST API.

## 10. Standards Packs, catalog and rates

Country rules never live in core — they ship as **Standards Packs**
(IEC global, ANSI US, Bangladesh BNBC which extends IEC). The pack
manager (fed by `GET /packs`) shows each pack's version, frequency,
currency cards and registry hash; click a pack to activate it for checks
and BOM/report currency. Voltage bands, drop limits and duty margins in
results always come from the active pack.

- **Catalog search**: search pack catalogue records (cables, breakers,
  transformers, inverters…) by text/kind in the Standards section
  (`volt-pack search <pack> <query>` on the CLI does the same).
- **Rate cards**: view/edit pack currency rate cards in Outputs
  (edits validate against the resolved catalogue and write atomically);
  replace indicative rates with supplier quotes for real estimates.
- **Catalog library**: export/import catalogue records as JSON/CSV.
- **Pack lifecycle**: install a pack from a folder or `.zip` (validated
  by trial load), with force-gated replacement, timestamped backups and
  rollback; or pin a pack copy inside a `.volt/` project.
- **Manufacturer presets**: generic, zero-priced IEC/ANSI protection
  presets (`generic_typical`) are included. Branded libraries wait on
  owner-supplied datasheets — nothing branded is fabricated (issue #3).

## 11. Keyboard shortcuts

Verified from the app's key handlers (`Ctrl` works as Cmd ⌘ on macOS):

| Shortcut | Action |
|---|---|
| Ctrl+O | Open project/grid |
| Ctrl+S | Save |
| Ctrl+Shift+S | Save as |
| Ctrl+K | Toggle command palette |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| F5 | Run load flow |
| F6 | Run short circuit |
| Delete | Delete selected element (when not editing text) |
| R | Rotate selected element (when not editing text) |
| Esc | Close command palette (cancels annotation editing) |

In annotation editing: **Enter** commits, **Esc** cancels. F5/F6/Delete/R
are ignored while you are typing in a text field, so they never fight the
inspector or Data tab.

## Known limitations

- **Unsigned installers / pre-alpha**: SmartScreen/Gatekeeper warnings are
  expected; signing needs a certificate the project does not yet have.
- **EMT is SMIB-only**: one machine vs infinite bus, not multi-machine EMT.
- **Manufacturer data is generic**: protection/breaker presets are
  `generic_typical` and zero-priced; battery Kt tables are published
  generic tables unless you supply your own `kt_curve`. No branded values
  are invented.
- **LLM features need your own key/provider** (§6); there is no bundled model.
- **Desktop sidecar excludes PyPSA** (DER/hosting studies, §5.9) **and
  ANDES** (optional runtime install, §5.8) by design.
- RAW re-import does not recreate induction motors from CIMIND records.
- OpenDSS and the three-phase load flow refuse a network, with a message, when
  a transformer connection cannot be modelled with loads that differ between
  the phases.
- The stability studies use the entered fault level of the external grid, the
  minimum if given. Without one the grid is perfectly stiff and the result is
  too favourable.
- A generator connected only through a three-winding transformer cannot be
  simulated in the stability studies.
- Motors are constant power in the load-flow studies and constant impedance
  in the stability studies, where stalling is not checked.
- ANSI SLG still has no zero-sequence path through 3-winding transformers;
  ANSI duty is documented screening accuracy in places (see
  `docs/validation/REPORT.md` for what is validated against PSS/E).
- Reliability ties have no capacity limits.
