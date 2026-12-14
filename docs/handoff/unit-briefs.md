# Unit briefs sent to delegated AIs (2026-12-08)

Verbatim prompts from the first build session, kept so a new agent can see the exact scope and acceptance criteria of each unit.


---

## Brief 1: ask_antigravity (2026-12-08T12:24:14.979Z)

````text
Reply with exactly: OK
````

---

## Brief 2: ask_antigravity (2026-12-08T12:24:15.289Z)

````text
Reply with exactly: OK
````

---

## Brief 3: ask_chatgpt (2026-12-08T12:24:24.886Z)

````text
Reply with exactly: OK
````

---

## Brief 4: ask_copilot (2026-12-08T12:24:36.009Z)

````text
Reply with exactly: OK
````

---

## Brief 5: ask_chatgpt (2026-12-08T12:27:35.826Z)

````text
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service.

ROLE: Senior power-systems software engineer (Python, pandapower, IEC 60909), working as one unit of a multi-AI team.

MISSION: Build the VoltEngine Python solver core: VoltGrid -> pandapower compiler, load flow, IEC 60909 short circuit, rule checks, benchmark importers, and a FastAPI sidecar, with tests that pass.

CONTEXT:
VoltEngine is an open-source power-systems IDE (think a modern, open ETAP). Repo: C:\Users\rashe\Documents\voltengine (git, Windows). The Canonical Grid Model "VoltGrid v1.0" is FROZEN in core/src/voltengine/cgm/models.py — read it first; it is the contract shared with the web UI. Do NOT rename/remove fields. If you find a real bug in it, fix minimally and list it in your report. Example grid: examples/factory_substation.volt.json (11 kV grid 250 MVA, 1 MVA 11/0.415 kV Dyn11 transformer, cable to MCC, loads, 150 kWp PV, two breakers with ratings).
Python env: repo-root .venv (Python 3.12) already has pandapower 3.5.6, pydantic 2.14, fastapi, uvicorn, pyyaml, jsonschema, pytest, httpx, openpyxl; the core package is installed editable. Run tests with: .venv\Scripts\python -m pytest core -q
Another unit is concurrently building core/src/voltengine/packs/ and standards/ (Standards Packs: rules.yaml etc.). Another builds apps/web. Do NOT touch those paths. Do NOT git commit (the lead reviews and commits).

The rules.yaml format (from the active Standards Pack) your checks must accept as a plain dict:
load_flow:
  bus_voltage_pu: {normal_min: 0.95, normal_max: 1.05, warning_min: 0.93, warning_max: 1.07}
  voltage_drop_percent: {lv_lighting_max: 3.0, lv_power_feeder_max: 5.0, total_from_transformer_max: 5.0}
  thermal_loading_percent: {cable_warning: 80.0, cable_critical: 100.0, transformer_warning: 80.0, transformer_critical: 100.0}
short_circuit:
  standard: IEC_60909
  c_factor_max_lv: 1.05
  c_factor_max_hv: 1.10
  breaker_duty_safety_margin_percent: 10.0   # warning if Ik'' > 90% of Icu; critical if Ik'' > Icu
  require_peak_making_check: true            # check ip <= Icm

DELIVERABLES (create these):
1. core/src/voltengine/solvers/pandapower_bridge.py
   - to_pandapower(grid: VoltGrid) -> (net, IdMap) where IdMap maps VoltGrid ids <-> pandapower (table, index) both ways. Map every element type in models.py: buses, ext grids (incl. sc params), lines (parallel, zero-seq, endtemp), 2W transformers (shift_degree, vector_group, taps, zero-seq), loads, static gens (k_sc -> pandapower sgen k; generator_type for SC), generators (slack flag -> slack=True; xdss_pu/rdss_ohm/cos_phi for SC), storages, shunts, switches (element_type line/transformer/bus -> et l/t/b; closed). Respect in_service. Set net.f_hz from grid.frequency_hz and net.sn_mva.
   - from_pandapower(net, grid_id, name) -> VoltGrid: inverse converter for benchmark import (buses, ext_grid, line, trafo, load, sgen, gen, shunt, switch, storage). Generate ids like "bus-<idx>". If the pp net has bus_geodata/geo, use it for layout; otherwise lay buses out on a simple grid.
2. core/src/voltengine/solvers/studies.py
   - run_load_flow(grid, rules: dict|None=None, algorithm="nr", enforce_q_lims=False) -> StudyResults (from models.py), keyed by VoltGrid ids, with converged, solver="pandapower", solver_version, elapsed_ms, messages (non-convergence caught -> converged=False with a helpful message, never raise).
   - run_short_circuit(grid, rules=None, fault="3ph", case="max") -> StudyResults with short_circuit[bus_id] = ikss_ka, ip_ka, ith_ka, skss_mw (IEC 60909 via pandapower.shortcircuit.calc_sc with ip=True, ith=True). Grids lacking ext grid SC data -> converged=False + clear message.
   - Both may also write the results into grid.results[study] when a flag write_back=True.
3. core/src/voltengine/checks/rules.py
   - evaluate_load_flow(grid, results, rules) -> list[Violation]: bus voltage bands (warning vs critical), line/cable and transformer thermal loading, per-cable voltage drop % = |vm_from - vm_to| * 100 for LV (vn_kv <= 1) cables vs lv_power_feeder_max, and total drop from the nearest upstream transformer LV bus to each LV load bus vs total_from_transformer_max (use network graph traversal; pandapower.topology or networkx is fine).
   - evaluate_short_circuit(grid, results, rules) -> list[Violation]: for each CB switch with rated_breaking_ka, compare Ik'' at its bus (critical if Ik'' > Icu, warning if Ik'' > (1-margin)*Icu); if require_peak_making_check and rated_making_ka, compare ip.
   - Rule names are dotted paths like "load_flow.bus_voltage_pu", "short_circuit.breaker_duty". Missing rule sections are skipped, never crash.
   - studies.run_* should attach violations when rules are given.
4. core/src/voltengine/benchmarks.py: load_benchmark(name) for "ieee9", "ieee14", "ieee30", "ieee33bw" (pandapower.networks case9, case14, case30, case33bw) returned as VoltGrid via from_pandapower.
5. core/src/voltengine/api/app.py (FastAPI) + main() that serves uvicorn on 127.0.0.1:8765 (env VOLTENGINE_PORT override). Endpoints: GET /health {status, version, pandapower}; GET /schema/voltgrid (JSON Schema from cgm.json_schema()); POST /validate {grid} -> {valid, errors}; POST /studies/load-flow {grid, rules?, options?} -> StudyResults; POST /studies/short-circuit {grid, rules?, fault?, case?} -> StudyResults; GET /benchmarks and GET /benchmarks/{name} -> VoltGrid. CORS allow http://localhost:5173, http://127.0.0.1:5173 and tauri://localhost. Add __init__.py files.
6. Tests in core/tests/:
   - test_parity.py: for ieee9/14/30/33bw: pp net -> from_pandapower -> to_pandapower -> runpp, compare res_bus vm_pu and va_degree against runpp on the original net; max abs diff <= 1e-5 (the project's acceptance gate). Also line/trafo loading.
   - test_short_circuit.py: (a) hand-calculated case: single 11 kV bus + ext grid s_sc_max_mva=250, rx 0.1 -> Ik''max = 1.1*250/(sqrt(3)*11) = 14.434 kA (tolerance 1e-3 kA); (b) the example grid runs, LV bus Ik'' is plausible (roughly 15–25 kA for 1 MVA 5% transformer) and the 0.4 kV breaker checks produce no false violation when ratings exceed duty, and a critical violation when you lower rated_breaking_ka below Ik''.
   - test_rules.py: undervoltage/overload/voltage-drop violations on small synthetic grids.
   - test_api.py: FastAPI TestClient on all endpoints with the example grid.

CONSTRAINTS: Python 3.12, type hints, no new heavy deps (networkx is allowed if pandapower already pulls it). Keep modules small and readable; docstrings say the engineering meaning. Never compute physics yourself where pandapower does it. Deterministic. All tests must pass on Windows.

DEFINITION OF DONE: `.venv\Scripts\python -m pytest core -q` passes; parity <= 1e-5 p.u. on all 4 benchmarks; hand-calc SC within 1e-3 kA; API runs.
Your final message must be a SHORT report (<= 25 lines): files created, test summary line, any change to models.py, known limitations. Work steadily and keep the report short.
If anything is ambiguous, state your assumption and continue.
````

---

## Brief 6: ask_chatgpt (2026-12-08T12:28:01.825Z)

````text
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service.

ROLE: Electrical design engineer + Python engineer, working as one unit of a multi-AI team.

MISSION: Build the VoltEngine Standards Pack repository (`standards/`) with three packs, their JSON Schemas, a registry, and the Python pack loader + `volt-pack` CLI in core, with tests.

CONTEXT:
VoltEngine is an open-source power-systems IDE. Core is country-agnostic; all regional rules, equipment catalogs, rate cards, report templates and AI RAG corpus live in "Standards Packs". Repo: C:\Users\rashe\Documents\voltengine (git, Windows). Read the spec first: docs/03_Tech_Stack_and_Components/04_Standards_Pack_Repository_Schema_Spec.md (manifest pack.volt.json, rules.yaml, catalog, rates, registry.json, extends inheritance, volt-pack validate/test/lock). Also read core/src/voltengine/cgm/models.py (VoltGrid v1.0, frozen — do not edit): catalog records must map onto its fields (cables -> Line: r_ohm_per_km, x_ohm_per_km, c_nf_per_km, max_i_ka, optional r0/x0; transformers -> Transformer2W: sn_mva, vn_hv_kv, vn_lv_kv, vk_percent, vkr_percent, pfe_kw, i0_percent, vector_group, shift_degree; breakers -> Switch: rated_breaking_ka, rated_making_ka, rated_current_a).
Python env: repo-root .venv (Python 3.12) has pydantic 2, pyyaml, jsonschema, pytest; core installed editable (pyproject already declares script `volt-pack = "voltengine.packs.cli:main"`). Run tests: .venv\Scripts\python -m pytest core\tests\test_packs.py -q
Another unit is concurrently writing core/src/voltengine/{solvers,checks,api,benchmarks.py} and other core/tests files; another writes apps/web. Do NOT touch those. Do NOT git commit. standards/schemas/voltgrid.v1.schema.json exists already; leave it.

DELIVERABLES:
1. standards/schemas/: pack.volt.schema.json, rules.schema.json, catalog.schema.json (cable, transformer, breaker, inverter record types; discriminated by a "type" field or by file), rates.schema.json. JSON Schema draft 2020-12.
2. standards/packs/pack-iec-global/ (50 Hz, IEC): pack.volt.json (as in spec), rules.yaml (exactly the spec's rules block), catalog/cables.json (Cu and Al XLPE 0.6/1 kV multicore, sizes 16..300 mm², plus 11 kV and 33 kV XLPE single-core sizes; typical IEC 60502 / IEC 60228 values: realistic R at 90°C AC, X at 50 Hz, C, ampacity in air or ground — state the installation basis in a field), catalog/transformers.json (11/0.415 kV 250–2500 kVA standard ratings with IEC 60076-5 typical uk%: 4% ≤630 kVA, 6% above; 33/11 kV 5–20 MVA; realistic losses), catalog/breakers.json (MCCB 100–630 A, ACB 800–4000 A with Icu/Icm per IEC 60947-2 ratios (Icm = n×Icu, n=2.1 for 50 kA etc.), 11 kV VCB 630/1250 A 25 kA), catalog/inverters.json (PV string/central inverters 50–250 kW), catalog/relays_tcc.json (IEC 60255 SI/VI/EI/LTI curve constants k, alpha: 0.14/0.02, 13.5/1, 80/2, 120/1). rates/usd.json and rates/eur.json covering every catalog id (clearly mark as indicative placeholder rates with source_note). templates/compliance_report.html.j2 (clean, printable HTML report skeleton: project, pack id+version+sha256 footer, load flow table, short-circuit table, violations; uses Jinja2 variables you document at the top), rag_corpus/ (2–3 short markdown summaries in your own words: IEC 60909 basics, IEC 60364-5-52 voltage drop, IEC 60947-2 breaker ratings), locales/en.json (UI strings for rule names/severity).
3. standards/packs/pack-ansi-us/ (60 Hz, ANSI/IEEE/NEC): same structure, imperial units noted, AWG/kcmil copper THHN/XHHW cables converted to ohm/km, 480 V and 12.47 kV transformers (ANSI C57 typical %Z), rules.yaml with ANSI C84.1 Range A (0.95–1.05) / Range B (0.917–1.058) bands and NEC informational voltage-drop guidance 3% feeder / 5% total, short_circuit.standard ANSI_C37 (note: core solver currently computes IEC 60909; record this in the pack as a limitation note).
4. standards/packs/pack-bd-bnbc/ (Bangladesh): "extends": "pack-iec-global@1.0.0"; overrides only: default_currency BDT, rates/bdt.json for the inherited catalog ids (indicative), locales/bn.json (Bangla UI strings), rules.yaml override with a note-referenced BNBC 2020 voltage drop limit and a conditional trigger for substations > 50 kW load; rag_corpus/bnbc_2020_electrical_summary.md (short, in your own words, flag anything uncertain as "verify").
5. standards/registry.json with sha256 per pack (computed by your lock command, not by hand), and standards/README.md (how packs work, how to add one).
6. core/src/voltengine/packs/__init__.py, models.py (Pydantic models for the manifest, catalog records, rate cards), loader.py: `load_pack(pack_id, root=default standards/packs path or env VOLTENGINE_STANDARDS)` resolving `extends` recursively (detect cycles), merge semantics per spec: rules = deep-merge (child overrides leaf values), catalog = concatenation by id (child overrides same id), rates/locales/templates = per-key override. Returns a ResolvedPack with .id, .version, .sha256, .grid_defaults, .rules (dict), .catalog (dict id->record), .rates (currency->dict), .templates (name->absolute path), .locales. Also `list_packs()`, `compute_pack_sha256(path)` (deterministic: sorted relative paths + file bytes, LF-normalised so Windows checkouts hash the same), and `lookup_rate(pack, item_id, currency)`.
7. core/src/voltengine/packs/cli.py: `volt-pack validate <path>` (schema-validate all files, check every rates id exists in catalog, extends resolves), `volt-pack lock [--root]` (recompute sha256s into registry.json), `volt-pack list`. Exit code non-zero on failure.
8. core/tests/test_packs.py: validate all three packs pass; bd pack inherits iec catalog and overrides currency; cycle detection; sha256 stable; every catalog cable/transformer can be turned into a valid VoltGrid Line/Transformer2W (construct the pydantic models).

CONSTRAINTS: Engineering values must be realistic typical values; if unsure of a figure, choose a conservative typical value and mark the record "data_quality": "typical" (vs "datasheet"). No copyrighted standard text copied — summaries in your own words. Keep files readable (pretty JSON, 2-space indent).

DEFINITION OF DONE: `.venv\Scripts\volt-pack validate standards\packs\pack-iec-global` (and the other two) exit 0; `.venv\Scripts\volt-pack lock` updates registry.json; test_packs.py passes.
Your final message must be a SHORT report (<= 25 lines): files created (by folder, counts), test result line, any figures you are unsure of. If anything is ambiguous, state your assumption and continue.
````

---

## Brief 7: ask_copilot (2026-12-08T12:28:26.049Z)

````text
ROLE: Senior frontend engineer (React 19, TypeScript, React Flow), working as one unit of a multi-AI team. Do the work yourself.

MISSION: Build the VoltEngine web IDE in apps/web: a single-line-diagram (SLD) editor on React Flow that edits a VoltGrid JSON model and shows load-flow / short-circuit results from a local Python API.

CONTEXT:
VoltEngine is an open-source power-systems IDE (a modern ETAP). Repo: C:\Users\rashe\Documents\voltengine (git, Windows, Node 24, npm 11). Later it gets wrapped in a Tauri v2 desktop shell, so keep it a plain Vite SPA with no server-side code.
- Data contract (frozen): JSON Schema at standards/schemas/voltgrid.v1.schema.json, generated from core/src/voltengine/cgm/models.py (read both). A grid has buses, external_grids, lines (cables/overhead, between from_bus/to_bus), transformers (hv_bus/lv_bus), loads, static_generators (PV), generators, storages (BESS), shunts, switches (breakers on a bus terminal of a line/transformer, or bus coupler), plus layout (NodeLayout x/y/rotation/width on node-like elements; EdgeLayout waypoints on lines) and results. Generate TS types from the schema (json-schema-to-typescript as a devDependency + an npm script `gen:types`, commit the generated file) .
- Sample grid: examples/factory_substation.volt.json — load it on startup (import it via Vite from ../../examples).
- Backend (being built in parallel by another unit, may not be running): FastAPI at http://127.0.0.1:8765 (override with VITE_API_URL). Endpoints: GET /health; POST /validate {grid}; POST /studies/load-flow {grid, rules?} and POST /studies/short-circuit {grid, rules?, fault?, case?} return StudyResults (see schema: buses{id:{vm_pu,va_degree,p_mw,q_mvar}}, lines/transformers{id:{loading_percent,i_ka,...}}, short_circuit{busId:{ikss_ka,ip_ka,ith_ka}}, violations[{rule,element,severity,value,limit,message}], converged, messages, elapsed_ms, solver_version). GET /benchmarks/{ieee9|ieee14|ieee30|ieee33bw} returns a VoltGrid. Handle the API being offline gracefully (status pill "Solver offline", no crash).
- UI reference images (look at them): docs/ui-mockups/VoltEngine_UI_Global_IDE_SLD_Copilot_Mockup.jpg and docs/ui-mockups/VoltEngine_UI_IDE_SLD_Copilot_Mockup.jpg. Spec: docs/VoltEngine_Execution_Plan_Features_UI-UX_Specification.md section 4/5 (skip embedded base64 images in that file).
Other units are concurrently editing core/ and standards/. Do NOT touch those. Do NOT git commit.

DELIVERABLES (apps/web):
1. Vite + React 19 + TypeScript (strict) + @xyflow/react. No UI kit needed; plain CSS modules or one CSS file with design tokens.
2. Layout (VS Code / Linear style, dark): top bar 48px (logo "VoltEngine", green "Run Load Flow" (F5) and "Short Circuit" (F6) buttons, Standards pack dropdown with "IEC Global (50 Hz)", "ANSI US (60 Hz)", "Bangladesh BNBC (50 Hz)" values stored in grid.standards_pack, solver status pill, Open/Save .volt.json buttons, benchmark loader menu); left sidebar 260px: project panel (grid name, element counts) + IEC 60617 symbol palette with drag-and-drop tiles (Busbar, External Grid, Transformer, Cable/Line tool, Load, Solar PV, Generator, Battery BESS, Capacitor bank, Circuit Breaker); center React Flow canvas with dot grid, minimap, zoom controls; right 340px Inspector: edit properties of the selected element with typed numeric inputs (units in labels), delete button; bottom drawer 220px with tabs: Results (sortable table buses/branches/SC), Problems (violations list, click selects element on canvas), Console (log lines with timestamps).
3. Canvas model: a pure, unit-tested converter module `src/model/flow.ts`: gridToFlow(grid) -> {nodes, edges} and applyFlowChange helpers that write positions back to grid layout. Buses render as horizontal bar nodes (width from layout.width, many connection handles along top and bottom). Single-terminal equipment (ext grid, load, PV, generator, BESS, shunt) are symbol nodes connected to their bus by a "connection" edge. Transformers are symbol nodes (two overlapping circles, IEC style) with HV handle on top and LV handle at bottom, connected to hv_bus/lv_bus. Lines/cables are edges between two buses (orthogonal/step edges), label shows name. Breakers: render a small square CB marker on the related edge (edge label or custom edge), clickable to toggle closed/open (open = hollow + dashed). Connecting a new edge from a bus to a bus creates a Line with sensible defaults; dropping a symbol near/onto the canvas creates the element; connecting a single-terminal symbol to a bus sets its bus field. Every new element gets a unique id (e.g., "load-3").
   Draw symbols as inline SVG React components (IEC 60617 style): ext grid (square with hatched grid), transformer (two circles), load (arrow), PV (panel with sun), generator (circle G), BESS (battery), capacitor (two plates), CB (square).
4. Result overlays: after a load flow, pill badges on buses "0.99 p.u." and on lines/transformers "72%"; after short circuit, "14.2 kA" on buses. Colors: normal #10B981 (0.95–1.05 p.u., loading < 80%), warning #F59E0B (80–100% or 0.93–0.95/1.05–1.07), critical #EF4444, focus/AI #38BDF8. Badges clear when the grid is edited.
5. Design tokens: bg #0F172A, panels #1E293B, borders #334155, text #E2E8F0, muted #94A3B8; fonts Inter for UI and JetBrains Mono (tabular-nums) for all numbers (load from Google Fonts in index.html). Keyboard: F5 load flow, F6 short circuit, Delete removes selection, R rotates selected symbol 90°, Ctrl+S saves, Ctrl+K opens a simple command palette listing actions.
6. State: one store (zustand is fine) holding grid, results, selection, logs; undo/redo (Ctrl+Z / Ctrl+Y) of grid edits.
7. Tests: vitest for src/model/flow.ts (round trip of the example grid, adding line, deleting a bus removes dependent elements) and for the result-color helper. Scripts: dev, build, test, gen:types, lint (tsc --noEmit).
8. apps/web/README.md: how to run with the backend.

DEFINITION OF DONE: `npm install`, `npm run build` and `npm test` all succeed in apps/web; dev server renders the example substation (11 kV bus, transformer, 0.4 kV bus, MCC bus, loads, PV, breakers) without console errors.
Your final message must be a SHORT report (<= 25 lines): what was built, commands run with their results, known gaps. If anything is ambiguous, state your assumption and continue.
````

---

## Brief 8: ask_chatgpt (2026-12-08T12:35:49.600Z)

````text
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service. Keep working until the definition of done is met; do not stop early.

ROLE: Senior power-systems software engineer (Python, pandapower 3.5.6, IEC 60909).

MISSION: Finish and fix the VoltEngine solver core in C:\Users\rashe\Documents\voltengine\core. A first pass exists but was rejected in review. Rewrite it to production quality and complete every deliverable below.

REVIEW FINDINGS ON THE FIRST PASS (fix all):
1. BUG (critical): core/src/voltengine/solvers/pandapower_bridge.py passes transformer args positionally in the wrong order. pandapower 3.x signature is create_transformer_from_parameters(net, hv_bus, lv_bus, sn_mva, vn_hv_kv, vn_lv_kv, vkr_percent, vk_percent, pfe_kw, i0_percent, ...). The example transformer was built with vk=1.1 / vkr=5.0 -> load flow fails with "invalid value encountered in divide". Use KEYWORD arguments for every pandapower create_* call.
2. pandapower 3 needs tap_changer_type="Ratio" when a transformer has taps (tap_step_percent>0), else taps are ignored/NaN.
3. Fake zero-sequence defaults (r0/x0/c0 = 0.01, endtemp 20) are wrong: only pass zero-sequence/endtemp params when the VoltGrid value is set. For IEC 60909 3ph they are not needed.
4. from_pandapower: shunt sign is inverted (pandapower shunt q_mvar > 0 absorbs, same convention as VoltGrid — do NOT negate). Transformer taps (tap_side/neutral/min/max/pos/step_percent), line r0/x0/c0, ext grid x0x/r0x0, gen xdss/rdss/cos_phi/slack/limits are not imported. Generator p_mw clamped with max(0, ...) silently changes data. Geodata: pandapower 3 stores bus coordinates in net.bus["geo"] (GeoJSON strings), not net.bus_geodata — handle both, fall back to a grid layout.
5. Code style: statements are crammed onto single lines with semicolons. Rewrite readable: one call per statement, black-style formatting, docstrings explaining engineering meaning, type hints. Split from_pandapower into its own module (solvers/import_pandapower.py).
6. Missing deliverables: rules checks are a stub, parity/short-circuit/rules/API tests do not exist, API is minimal.
7. Your sandbox may block writing core/.pytest_cache; run pytest with `-p no:cacheprovider`.

CONTEXT: VoltEngine is an open-source power-systems IDE. The Canonical Grid Model "VoltGrid v1.0" is FROZEN in core/src/voltengine/cgm/models.py — read it; do not rename/remove fields. Example grid: examples/factory_substation.volt.json (11 kV grid 250 MVA, 1 MVA 11/0.415 kV Dyn11 transformer uk 5%, cable to MCC, loads, 120 kW PV, two breakers with ratings). Env: repo-root .venv (Python 3.12, pandapower 3.5.6, pydantic 2, fastapi, httpx, pytest, pyyaml). Test: .venv\Scripts\python -m pytest core -q -p no:cacheprovider
Other units are concurrently writing core/src/voltengine/packs/, core/tests/test_packs.py, standards/ and apps/web — do NOT touch those. Do NOT git commit.

rules.yaml section format your checks receive as a plain dict:
load_flow:
  bus_voltage_pu: {normal_min: 0.95, normal_max: 1.05, warning_min: 0.93, warning_max: 1.07}
  voltage_drop_percent: {lv_lighting_max: 3.0, lv_power_feeder_max: 5.0, total_from_transformer_max: 5.0}
  thermal_loading_percent: {cable_warning: 80.0, cable_critical: 100.0, transformer_warning: 80.0, transformer_critical: 100.0}
short_circuit: {standard: IEC_60909, c_factor_max_lv: 1.05, c_factor_max_hv: 1.10, breaker_duty_safety_margin_percent: 10.0, require_peak_making_check: true}
Semantics: bus voltage outside normal but inside warning band -> warning; outside warning band -> critical. Breaker: Ik'' > Icu -> critical; Ik'' > (1 - margin/100) * Icu -> warning; if require_peak_making_check and rated_making_ka set: ip > Icm -> critical.

DELIVERABLES:
1. solvers/pandapower_bridge.py: to_pandapower(grid) -> (net, IdMap) mapping all element types (buses, ext grids incl. SC data, lines incl. parallel, transformers incl. taps/shift/vector group, loads, static gens with k and generator_type="current_source", generators (slack -> pp gen with slack=True, not an ext_grid; SC params xdss_pu/rdss_ohm/cos_phi as columns), storages, shunts, switches et l/t/b). IdMap maps VoltGrid id <-> (table, index) both ways.
2. solvers/import_pandapower.py: from_pandapower(net, grid_id, name) -> VoltGrid (full inverse).
3. solvers/studies.py: run_load_flow(grid, rules=None, algorithm="nr", enforce_q_lims=False, write_back=False) and run_short_circuit(grid, rules=None, fault="3ph", case="max", write_back=False) -> StudyResults keyed by VoltGrid ids (buses, lines, transformers with loading_percent, i_ka (lines: max of from/to; trafos: hv side), p/q from/to, losses; SC: ikss_ka, ip_ka, ith_ka, skss_mw via pandapower.shortcircuit.calc_sc(ip=True, ith=True)). Never raise on solver failure: converged=False + clear message (e.g. "Load flow did not converge: check slack/ext grid, isolated buses: [...]"; SC without ext grid s_sc data -> message naming the ext grid). Attach violations when rules given. elapsed_ms, solver_version.
4. checks/rules.py: evaluate_load_flow (voltage bands; line/cable and transformer loading; per-cable voltage drop for LV cables (both buses vn_kv <= 1.0): |vm_from - vm_to|*100 vs lv_power_feeder_max; total drop from nearest upstream transformer LV bus to each LV bus with a load vs total_from_transformer_max, via graph traversal over closed switches/in-service branches) and evaluate_short_circuit (breaker duty as above). Rule names: "load_flow.bus_voltage_pu", "load_flow.thermal_loading_percent", "load_flow.voltage_drop_percent", "short_circuit.breaker_duty", "short_circuit.peak_making". Missing sections skipped.
5. benchmarks.py: load_benchmark(name) for ieee9, ieee14, ieee30, ieee33bw (pandapower.networks case9, case14, case30, case33bw); list_benchmarks().
6. api/app.py FastAPI + main() (uvicorn 127.0.0.1:8765, env VOLTENGINE_PORT): GET /health {status, version, pandapower}; GET /schema/voltgrid; POST /validate {grid} -> {valid, errors} (never 500 on bad input); POST /studies/load-flow {grid, rules?, options?{algorithm, enforce_q_lims}}; POST /studies/short-circuit {grid, rules?, fault?, case?}; GET /benchmarks; GET /benchmarks/{name}. CORS: http://localhost:5173, http://127.0.0.1:5173, tauri://localhost, http://tauri.localhost.
7. Tests (replace core/tests/test_core.py with these):
   - test_parity.py: for each benchmark, run pp.runpp on the original pandapower net, and on to_pandapower(from_pandapower(net)); assert max |Δvm_pu| <= 1e-5 and max |Δva_degree| <= 1e-4, and line/trafo loading match within 1e-4 %.
   - test_short_circuit.py: (a) single 11 kV bus + ext grid s_sc_max_mva=250, rx_max=0.1 -> Ik''max = 1.1*250/(sqrt(3)*11) = 14.434 kA within 1e-3; (b) example grid: 0.4 kV bus Ik'' between 15 and 30 kA, no breaker violations with the example's ratings; lowering cb-tr1-lv rated_breaking_ka below Ik'' gives a critical short_circuit.breaker_duty violation.
   - test_load_flow.py: example grid converges; bus-04kv vm_pu within 0.95–1.05; results keyed by VoltGrid ids; out-of-service/isolated cases give converged=False with a message and no exception.
   - test_rules.py: synthetic undervoltage, overload and LV voltage-drop violations detected with correct severity.
   - test_api.py: TestClient on every endpoint with the example grid, plus /validate on an invalid grid.

DEFINITION OF DONE: `.venv\Scripts\python -m pytest core -q -p no:cacheprovider` passes (test_packs.py may belong to the other unit; ignore it if it is in progress). Report SHORT (<= 25 lines): files, test summary line (paste it), parity max deviations observed, SC values observed for the example, any limitation. If anything is ambiguous, state your assumption and continue.
````

---

## Brief 9: ask_antigravity — Unit D, Tauri v2 desktop shell (2026-12-09)

````text
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate onward. Keep working until the definition of done is met.

ROLE: Senior desktop engineer (Tauri v2, Rust, TypeScript/React 19, Python packaging with PyInstaller), on Windows 11.

MISSION: Turn VoltEngine into an OFFLINE DESKTOP APP. VoltEngine is an open-source power-systems IDE (a modern ETAP). Product decision: it ships as a Tauri v2 desktop app wrapping the existing React UI (apps/web), with the existing Python FastAPI solver running as a local sidecar process. No internet needed at runtime.

READ FIRST: HANDOFF.md (repo root) sections 3-6; apps/web/src/main.tsx (API base is `import.meta.env.VITE_API_URL || "http://127.0.0.1:8765"` at line ~29; Open/Save buttons, Ctrl+S); core/src/voltengine/api/app.py (`main()` runs uvicorn on 127.0.0.1, port from env VOLTENGINE_PORT); core/src/voltengine/packs/loader.py (pack root from env VOLTENGINE_STANDARDS, else repo standards/). Repo: C:\Users\rashe\Documents\voltengine. Toolchain: rustc 1.100 stable-msvc, VS Build Tools 2026, Node 24/npm 11, Python venv at .venv (3.12, core installed editable; pip install pyinstaller into it).

DELIVERABLES:
1. apps/desktop/ : package.json (devDependency @tauri-apps/cli v2; scripts "tauri", "dev" = tauri dev, "build" = tauri build, "sidecar" = build the Python sidecar) and src-tauri/ (Cargo.toml, tauri.conf.json, build.rs, src/main.rs + lib.rs, capabilities/default.json, icons/).
   - tauri.conf.json: productName "VoltEngine", identifier "org.voltengine.app", window 1440x900 min 1100x700, title "VoltEngine". build.devUrl http://localhost:5173, frontendDist ../../web/dist, beforeDevCommand / beforeBuildCommand run apps/web's dev/build. bundle targets ["nsis"], externalBin ["binaries/voltengine-api"], resources: the repo's standards/packs directory and standards/registry.json (bundled read-only). CSP that allows connect-src to http://127.0.0.1:* only.
   - Icons: make a simple original lightning-bolt-on-dark-square SVG (#0F172A bg, #10B981 bolt) and generate all sizes with `tauri icon`.
2. Sidecar lifecycle in Rust:
   - On setup, pick a free port (bind TcpListener to 127.0.0.1:0, read the port, drop it).
   - Release build: spawn the bundled sidecar `voltengine-api` via tauri-plugin-shell with env VOLTENGINE_PORT=<port> and VOLTENGINE_STANDARDS=<resource dir>/standards (or wherever resources land; verify the real path).
   - Debug build (`tauri dev`): spawn <repo>/.venv/Scripts/python.exe -m voltengine.api.app (add `if __name__ == "__main__": main()` to app.py if missing - the ONLY core change allowed) with the same env, so devs don't need to rebuild the sidecar.
   - Expose a command `api_base_url() -> String` ("http://127.0.0.1:<port>"). Log sidecar stdout/stderr to the Tauri log. Kill the child on app exit (RunEvent::Exit / ExitRequested) - no orphan python processes. If the sidecar dies, emit an event the UI shows in the Console tab.
3. Sidecar build: apps/desktop/scripts/build-sidecar.ps1 - PyInstaller --onefile from a small entry script (apps/desktop/sidecar/entry.py calling voltengine.api.app.main), collect pandapower/pandas/scipy/numpy data & hidden imports as needed (pandapower needs its package data and std_types), exclude matplotlib/IPython/tkinter if unused to keep size down. Output renamed to apps/desktop/src-tauri/binaries/voltengine-api-x86_64-pc-windows-msvc.exe (Tauri's target-triple naming; get the triple from `rustc -vV`). Add binaries/ and target/ to .gitignore (do not commit the exe). Smoke-test the exe: run it with VOLTENGINE_PORT=8799 and VOLTENGINE_STANDARDS, GET /health and POST /studies/load-flow with examples/factory_substation.volt.json and pack_id "pack-iec-global" must succeed.
4. Web app integration (apps/web, keep it working in a plain browser too):
   - src/platform.ts: isTauri() (window.__TAURI_INTERNALS__), getApiBase() (Tauri -> invoke("api_base_url"); browser -> VITE_API_URL or http://127.0.0.1:8765), openGridFile()/saveGridFile(grid, path?) using @tauri-apps/plugin-dialog + @tauri-apps/plugin-fs in Tauri (filters: VoltGrid *.volt.json / *.json), and the existing browser download/upload behaviour otherwise.
   - main.tsx: use getApiBase(); while the sidecar starts, poll /health and show status pill "Starting solver…", then "Solver ready". Ctrl+O open, Ctrl+S save (to current path, or Save As if none), Ctrl+Shift+S save as. Track current file path and dirty flag; window title "<file name>[*] — VoltEngine".
   - Keep `npm run lint`, `npm test`, `npm run build` green; add vitest for platform.ts browser fallbacks.
5. docs: apps/desktop/README.md (prereqs, `npm run sidecar`, `npm run dev`, `npm run build`, where the installer lands, troubleshooting) and update the root README quick start with the desktop section.

CONSTRAINTS: Don't touch standards/, core/ (except the one __main__ guard), examples/. Do NOT git commit. Tauri v2 APIs only (not v1). Minimal capability permissions (dialog open/save, fs read/write limited to user-chosen files, shell sidecar execute for voltengine-api only). No telemetry, no network at runtime besides 127.0.0.1.

DEFINITION OF DONE (paste the final lines of each):
- `npm run sidecar` builds the exe and its smoke test passes.
- `npm run build` in apps/desktop produces an NSIS installer (give its path and size, and the sidecar exe size).
- Launching the built app (the exe in src-tauri/target/release) starts the sidecar on a free port; the example grid loads; a load flow returns results; closing the app leaves no voltengine-api / python process running (check with tasklist).
- apps/web: lint, test, build pass. `.venv\Scripts\python -m pytest core -q -p no:cacheprovider` still passes.
FINAL MESSAGE (<= 30 lines): files created, the commands and their results, sizes, anything not verified, known limitations.
````

---

## Brief 10: ask_antigravity — Unit S, fast sidecar startup (2026-12-14)

````text
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate onward. Keep working until the definition of done is met. Do NOT git commit.

ROLE: Senior desktop/packaging engineer (Tauri v2, Rust, PyInstaller, Python import-time optimisation), Windows 11.

CONTEXT: VoltEngine (repo C:\Users\rashe\Documents\voltengine; read HANDOFF.md first) is an offline desktop app: Tauri v2 shell (apps/desktop/src-tauri) + React UI (apps/web) + Python FastAPI solver (core/src/voltengine/api/app.py) frozen with PyInstaller and started by Rust (src/lib.rs spawn_sidecar: release uses `.sidecar("voltengine-api")` from tauri.conf.json externalBin; debug uses .venv python). Build scripts: apps/desktop/scripts/build-sidecar.ps1 and build-sidecar.sh; CI: .github/workflows/release-builds.yml (step "Build sidecar (PyInstaller onefile)", uploads binaries/voltengine-api-*).

MEASURED BASELINE (lead, 2026-12-14, current --onefile exe = 306 MB):
- time from process start to GET /health 200: 15.1 s, 15.6 s, 29.6 s (3 runs); first POST /studies/load-flow (examples/factory_substation.volt.json, pack_id pack-iec-global) finished at 18.4 / 19.0 / 33.9 s.
- `python -X importtime -c "import voltengine.api.app"` in .venv: 8.9 s cumulative; pandapower alone 8.2 s, mostly pandapower.plotting -> seaborn / scipy.stats / plotly pulled in via pandapower.create._utils -> plotting.geo.
So two causes: (a) onefile unpacks ~300 MB to %TEMP% on every launch (plus antivirus scanning), (b) eager heavy imports before uvicorn starts.

TASKS:
1. PyInstaller --onedir. Change build-sidecar.ps1 and build-sidecar.sh to build a one-folder bundle (keep every existing --collect/--hidden-import/--exclude option unless you prove it's unneeded). Output to apps/desktop/src-tauri/sidecar-dist/voltengine-api/ (gitignored). Remove the externalBin entry; bundle the folder as a Tauri resource (e.g. "sidecar-dist/voltengine-api/": "sidecar/"). In lib.rs release path, spawn <resource_dir>/sidecar/voltengine-api(.exe) with tauri-plugin-shell `.command(path)` (or std::process with CREATE_NO_WINDOW) — keep the same env vars (VOLTENGINE_PORT, VOLTENGINE_STANDARDS), stdout/stderr logging, sidecar-terminated event, and process-tree kill on exit. Make sure no console window flashes. Update CI release-builds.yml to build/upload the onedir bundle for Windows/macOS/Linux (macOS/Linux: executable bit, no .exe). Smoke test in the scripts must still run against the built folder exe.
2. Lazy imports + background warm-up in the API. Importing voltengine.api.app must NOT import pandapower, pandas-heavy solvers, andes, opendssdirect, pypsa, xhtml2pdf/reportlab, docx, openpyxl, ezdxf, etc. Move those imports into the endpoint functions or behind small lazy helpers. uvicorn must be serving /health within ~1 s of interpreter start. Add a FastAPI startup hook that starts a daemon thread importing pandapower + voltengine.solvers.studies + checks (the load-flow/short-circuit path) so the first study is fast; /health returns {"status":"ok", ..., "warm": true|false}. Keep the existing /health keys. pandapower version in /health may be read via importlib.metadata.version("pandapower") (no import).
   Also try to cut pandapower's own import cost in the frozen app: seaborn/plotly are already excluded there — verify pandapower imports cleanly without them (it must, since they're optional) and measure the frozen import time; if pandapower.plotting is still heavy, find a safe way (e.g. exclude geopandas/shapely-heavy paths) without breaking any test.
3. Web: while /health answers but warm=false, the status pill shows "Solver warming up…"; studies still work (they just wait). Keep `npm run lint`, `npm test`, `npm run build` green.
4. Tests: core test that `import voltengine.api.app` leaves "pandapower" not in sys.modules (run in a subprocess for isolation), and that /health works before warm-up and reports warm. Full core suite must still pass: .venv\Scripts\python -m pytest core -q -p no:cacheprovider (currently 342 passed, 1 skipped).
5. Measure AFTER with exactly the baseline method: start the built onedir exe with VOLTENGINE_PORT and VOLTENGINE_STANDARDS=<repo>/standards, poll /health every 100 ms, then POST the example load flow; 3 runs; report time-to-health and time-to-first-LF-done for each run. Also report: onedir folder size + file count, installer size, and run `npm run build` in apps/desktop to produce the NSIS installer.
6. Install-level check: run the NSIS installer silently (/S) to a temp dir if supported or default location, launch the installed VoltEngine.exe, confirm the solver starts from the installed resources and a load flow works (use the api_base_url port from the log or netstat), close it normally (CloseMainWindow) and confirm no voltengine-api/python processes remain; then uninstall silently.
7. Docs: update apps/desktop/README.md (onedir layout, how to rebuild) and the root README if it mentions onefile.

TARGETS (definition of done): median time-to-health <= 3 s and median time-to-first-LF <= 10 s on this machine (report honestly if not met and why); all tests green; installer builds; installed app works and closes cleanly.
FINAL MESSAGE (<= 30 lines): files changed, before/after timing table, sizes, test summary lines, anything not verified.
````

---

## Brief 11 — Unit V: published validation suite (roadmap step 1), 2026-12-14, Antigravity Orchestrator (Neon)

````
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service.
ROLE: Senior power-systems software engineer (IEC 60909, PSS/E, pandapower), one unit of a multi-AI team.
MISSION: Build VoltEngine's automated validation suite: a registry of benchmark cases with external reference values, a runner that compares VoltEngine results to them, and a generated public report (Markdown + JSON), plus the RAW import/export and PSS/E harness fixes the suite needs.

CONTEXT
- Repo: C:\Users\rashe\Documents\voltengine (git, branch main). Python core in core/src/voltengine (pandapower 3.5.6 based). Venv: .venv\Scripts\python.exe at repo root. Tests run like CI: `cd core; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider` (CI: .github/workflows/ci.yml). Read HANDOFF.md sections 1-4 first.
- Grid model "VoltGrid v1.0" (core/src/voltengine/cgm/models.py + standards/schemas/voltgrid.v1.schema.json) is FROZEN: do not change either file. It has no three-winding transformers and no induction-motor short-circuit sources.
- Existing evidence to fold into the suite (reuse their numbers, do not duplicate logic badly): core/tests/test_psse_oracle_golden.py (PSS/E 36.7.1 savnw load-flow golden, fixture core/tests/fixtures/savnw.raw, worst |dV| 2.7e-6 pu); core/tests/test_parity.py (IEEE 9/14/30/33bw round trip vs pandapower); core/tests/test_arc_flash_2018.py (IEEE 1584-2018 Annex D.2); core/tests/test_short_circuit.py and core/tests/test_unbalanced_sc.py (IEC 60909 hand checks on examples/factory_substation.volt.json, e.g. 3ph max at 11 kV = 250/(sqrt3*11) = 13.122 kA, 3ph min = 7.873 kA, 2ph = sqrt3/2 * 3ph).
- PSS/E oracle harness: tools/psse_oracle/ (README.md explains PATH/dll setup; PSS/E Python is C:\Python314\python.exe, NOT the venv). PSS/E 36.7 is installed locally (C:\Program Files\PTI\PSSE36\36.7, 50-bus licence). Verified by the lead: IEC 60909 short circuit works via `import arrbox.iecs; r = arrbox.iecs.iecs_currents(0, 1, flt3ph=1, fltlg=1, cfactor=0, genxop=0, tpunty=1, lnchrg=1, shntop=1, loadop=2, brktim=0.1)`; results are per-unit on SBASE: r.fltbus is the list of bus numbers, r.flt3ph[i] / r.fltlg[i] (i = position in fltbus) have complex .ia (Ik''), .ipb (peak ip), .idc, .ibsym. kA = |I_pu| * SBASE / (sqrt3 * BASEKV). 1ph needs a .seq file loaded with psspy.resq(file). Load a case with psspy.case(bare_filename) from its own directory, or a RAW with psspy.read(0, bare_filename).
- Lead's findings that block short-circuit validation today (fix these):
  1. raw_import.py ignores generator ZSORCE (ZR, ZX on MBASE, columns after MBASE in the generator record) -> Generator.xdss_pu stays None and IEC SC fails on every imported case.
  2. The swing machine becomes an ExternalGrid with s_sc_max_mva = MBASE and no rx_max -> pandapower raises "rx_max needs to be specified".
  3. Three-winding transformer records (K != 0, 5 lines in the record) desync the parser: following records come out as "transformer 30-0 skipped: unknown bus" (reproduce with C:\Program Files\PTI\PSSE36\36.7\EXAMPLE\iec60909_testnetwork_50Hz.raw; read it, never copy it into the repo).

WORK
1. raw_import.py: map ZX -> xdss_pu (pu on MBASE) and ZR -> rdss_ohm (check the bridge's units: core/src/voltengine/solvers/pandapower_bridge.py ~line 178); cos_phi is not in RAW: use 0.85 with a warning. Swing bus ExternalGrid: s_sc_max_mva = MBASE/|ZSORCE| (combine parallel machines at the bus), rx_max = ZR/ZX, and also set s_sc_min_mva/rx_min (and x0x/r0x0 only if known); always set an rx so SC never crashes (0.1 + warning if unknown). Three-winding records: consume the correct number of lines, keep skipping them with a clear warning. Unit tests with small synthetic RAW snippets.
2. raw_export.py: write ZR/ZX for generators (from xdss_pu/rdss_ohm) and for the external grid's equivalent swing machine (consistent with item 1), so export -> import round trips SC results within 0.1%. Test it.
3. tools/psse_oracle/psse_run.py: add `--raw-in` (load RAW instead of .sav), `--seq <file>`, `--iecs <out.json>` (per-bus number, base_kv, ik3_ka, ip3_ka, ik1_ka when seq loaded, with the IECS options above recorded in the JSON). Add tools/psse_oracle/build_references.py (venv side) + a PowerShell driver that, for each corpus case, exports RAW from VoltEngine, runs PSS/E (py314) for LF + IECS, and writes core/src/voltengine/validation/references/<case>.json (numbers + provenance: PSS/E version, options, date). You may run PSS/E locally to test; only derived numbers go in the repo, never PSS/E files or manual text.
4. New package core/src/voltengine/validation/: cases.py (ValidationCase: id, title, study [load_flow | short_circuit_iec | arc_flash | hand_check | consistency], grid factory, reference file, reference source citation, compared quantities, tolerances), runner.py (per-quantity rows: element, VoltEngine value, reference, abs/rel delta, pass), report.py (REPORT.md: summary table case | study | reference source | n compared | worst delta | tolerance | PASS/FAIL/NO REFERENCE, then per-case detail; plus report.json; header with VoltEngine git sha, pandapower version, date), __main__.py (`python -m voltengine.validation --out <dir>`, exit 1 on any FAIL). Cases whose reference file is missing report NO REFERENCE (not fail).
   Corpus v1: savnw LF vs PSS/E (move GOLDEN into references/savnw_lf.json; keep the old test working); savnw IEC 3ph vs PSS/E; IEEE 14, 30, 39 (add ieee39 = pn.case39 to benchmarks.py) LF and IEC 3ph vs PSS/E, with typical SC data added where missing (generators xdss_pu 0.2, cos_phi 0.85, rdss from X/R 20; external grid 1000 MVA, rx 0.1) applied identically for both tools and stated in the case citation; factory example IEC 3ph vs PSS/E; factory IEC hand checks; IEEE 1584-2018 Annex D.2; IEEE round-trip consistency.
   Tolerances: LF |dV| <= 1e-3 pu and |dAngle| <= 0.05 deg; IEC SC vs PSS/E |rel dIk''| <= 2%; hand checks and arc flash as in their existing tests. NEVER loosen a tolerance to make a case pass: report the discrepancy and your diagnosis.
5. core/tests/test_validation_suite.py: parametrized over cases that have references; asserts PASS.
6. CI: after "Core tests" add a step running `python -m voltengine.validation --out validation-report` (working-directory core) and actions/upload-artifact of that folder.
7. docs/validation/README.md: method, corpus, tolerances and why, how to regenerate references with PSS/E. Generate docs/validation/REPORT.md with whatever references you produced.

CONSTRAINTS: Python 3.12 core; no new heavy dependencies; do NOT git commit or push (the lead commits); do not edit the frozen schema files; no PSS/E files, manuals or manual text in the repo; keep the API/desktop untouched.
DEFINITION OF DONE: all core tests pass (currently 344 passed, 1 skipped) plus new tests; `python -m voltengine.validation --out ..\docs\validation` writes REPORT.md + report.json; every discrepancy found is listed with a diagnosis.
FINAL MESSAGE (<= 40 lines): files changed, test summary line, the REPORT.md summary table, discrepancies + diagnosis, which references you generated with PSS/E and which are missing, anything not verified.
If anything is ambiguous, state your assumption and continue.
````

---

## Brief 12 — Unit V2: unbalanced faults (1ph, 2ph) vs PSS/E, 2026-12-14, ChatGPT (Codex) — Antigravity out of credits

````
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service.
ROLE: Senior power-systems software engineer (IEC 60909 sequence networks, PSS/E RAW/SEQ formats, pandapower), one unit of a multi-AI team.
MISSION: Extend VoltEngine's validation suite so IEC 60909 phase-to-phase (2ph) and single-line-to-ground (1ph) fault currents are compared against PSS/E, which needs a PSS/E .seq (sequence data) export from VoltGrid.

CONTEXT
- Repo C:\Users\rashe\Documents\voltengine (branch main). Read HANDOFF.md §1-4, docs/validation/README.md and docs/validation/REPORT.md first. Venv .venv\Scripts\python.exe; core tests: `cd core; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider` (baseline 364 passed, 1 skipped). Validation: `cd core; ..\.venv\Scripts\python -m voltengine.validation --out ..\docs\validation` (baseline 12 PASS).
- Suite code: core/src/voltengine/validation/{cases.py,runner.py,report.py}, references in core/src/voltengine/validation/references/*.json (derived numbers only). PSS/E harness: tools/psse_oracle/psse_run.py (already has --raw-in, --seq, --iecs; currently records ik3_ka, ip3_ka, ik1_ka), build_references.py (prepare/assemble) + build_references.ps1. The existing 3ph cases use "aligned assumptions" stated per case (e.g. lv_tol_percent=6 so LV c_max=1.05 like PSS/E; factory: PSS/E tpunty=0, PV out of service in both tools; savnw: VoltEngine cos_phi=1.0). Keep that pattern.
- Lead's PSS/E probe (verified): `arrbox.iecs.iecs_currents(0, 1, flt3ph=1, fltlg=1, fltll=1, ...)` works; per bus position i, r.flt3ph[i].ia = Ik''3; r.fltll[i].ib = Ik''2 (phase b; on savnw |Ik2|/|Ik3| = 0.8660); r.fltlg[i].ia = Ik''1. Values in pu on SBASE; kA = |I| * SBASE / (sqrt3 * BASEKV). Sequence data is loaded with psspy.resq(bare_filename) after the case is read.
- VoltGrid v1.0 is FROZEN (core/src/voltengine/cgm/models.py, standards/schemas/voltgrid.v1.schema.json: do not edit). Zero-sequence fields available: ExternalGrid x0x_max, r0x0_max; Line r0_ohm_per_km, x0_ohm_per_km, c0_nf_per_km; Transformer2W vector_group (e.g. "Dyn11", "YNd5", "YNyn0", "Yd11"), vk0_percent, vkr0_percent. Generators have NO zero-sequence or negative-sequence fields. The bridge to pandapower is core/src/voltengine/solvers/pandapower_bridge.py; VoltEngine 1ph/2ph run via voltengine.solvers.studies.run_short_circuit(grid, fault="1ph"|"2ph", case="max", lv_tol_percent=...).

WORK
1. core/src/voltengine/solvers/raw_export.py: add `grid_to_seq_text(grid)` / `write_seq_file(grid, path)` producing a PSS/E v36-compatible .seq file for the RAW written by write_raw_file (same bus numbers, same circuit ids, same swing machine for the external grid). The sequence data MUST represent exactly what pandapower's IEC 60909 calculation assumes for each element, so the comparison measures the solver, not different data: check pandapower 3.5.6's sequence models in the installed package (.venv\Lib\site-packages\pandapower\shortcircuit and build_branch/build_gen) for: generator negative-sequence (expected Z2 = Z1 = subtransient) and zero-sequence (state what pandapower does), external grid zero sequence from x0x_max/r0x0_max, line zero sequence (r0/x0/c0), and transformer zero sequence by vector group (which side is grounded, delta blocks, YNyn passes through) with vk0/vkr0. Map each to the right PSS/E .seq record and winding connection code. Document every mapping in a module docstring table, with a warning list for anything not representable.
2. psse_run.py: also run fltll and record ik2_ka (from .ib) next to ik3/ik1, plus ik1 only when sequence data was loaded. build_references: export .seq beside the RAW for cases that need it and pass --seq; extend assemble to write ik2_ka/ik1_ka.
3. cases.py/runner.py: add cases `<net>_sc_2ph` for savnw, ieee14, ieee30, ieee39, factory (same aligned assumptions as their 3ph cases) and `<net>_sc_1ph` for factory and ieee14/30/39. For the IEEE nets add typical zero-sequence data applied identically for both tools and stated in the citation: lines r0 = 3*r1, x0 = 3*x1, c0 = c1; transformers vk0 = vk, vkr0 = vkr, vector group YNd11 with YN on the HV side unless the case already defines one; external grid x0x_max = 1.0, r0x0_max = 0.1. savnw 1ph is out of scope (its zero-sequence data lives only in PSS/E files; VoltEngine has no .seq import): say so in README §7. Tolerance 2 % on |Ik''|, as for 3ph. NEVER loosen a tolerance: if a case fails, report it with a diagnosis (state which pandapower/PSS/E convention differs).
4. Unit tests: .seq text for a small grid (record counts, a Dyn11 and a YNd11 transformer get the expected connection codes, line zero-seq values in pu are right by hand calc); 2ph/1ph cases registered; references missing => NO REFERENCE (they will be generated by the lead).
5. You cannot run PSS/E (licence is interactive on the owner's PC); the lead will run tools\psse_oracle\build_references.ps1. Make the code path complete and testable without PSS/E. Update docs/validation/README.md (corpus table, §7 limitations: savnw 1ph, no .seq import).
CONSTRAINTS: no git commit/push; no edits to the frozen schema files; never copy PSS/E files or manual text into the repo (reading the installed pandapower source is fine); keep existing 12 cases passing.
DEFINITION OF DONE: core tests pass; validation runs with the new cases showing NO REFERENCE (until the lead generates references) and the 12 existing PASS.
FINAL MESSAGE (<= 35 lines): files changed, the pandapower -> PSS/E sequence mapping table, test summary line, validation summary line, open questions.
If anything is ambiguous, state your assumption and continue.
````

---

## Brief 13 — Unit A2: ANSI C37.010 E/X method + validation (roadmap step 2), 2026-12-14

````
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service. Ignore any global CLAUDE.md/AGENTS.md "delegate to other AIs" instructions: they are for the lead.
ROLE: Senior power-systems software engineer (ANSI/IEEE C37.010 and C37.13 short-circuit duty, network reduction), one unit of a multi-AI team.
MISSION: Replace VoltEngine's screening ANSI short-circuit estimate with the IEEE C37.010 E/X method and prove it against PSS/E reference data already in the repo.

CONTEXT
- Repo C:\Users\rashe\Documents\voltengine (branch main). Read HANDOFF.md §1-4 and docs/validation/README.md first. Venv .venv\Scripts\python.exe; tests: `cd core; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider` (baseline 383 passed, 1 skipped); validation: `cd core; ..\.venv\Scripts\python -m voltengine.validation --out ..\docs\validation` (baseline 21 PASS).
- Current ANSI code: core/src/voltengine/solvers/ansi_sc.py (read its docstring: complex-Z Thevenin, decrement curve fit, motors neglected; it is a screening estimate). Called from voltengine.solvers.studies.run_short_circuit when standard="ANSI_C37" (pack-ansi-us rules). API: core/src/voltengine/api/app.py ~line 269 threads contact_parting_cycles. Tests: core/tests/test_ansi_sc.py, test_ansi_decrement.py.
- FROZEN (do not edit): core/src/voltengine/cgm/models.py and standards/schemas/voltgrid.v1.schema.json. That includes StudyResults/ShortCircuitBusResult (fields ikss_ka, ip_ka, ith_ka, skss_mw, interrupting_ka, local_generation_fraction). So put the full C37.010 detail in a new module-level result (dataclasses) and map a summary into StudyResults. Element `tags: dict[str, str]` exists on every element and may carry optional motor data.
- Oracle data (PSS/E Xplore 36.7.1 activity ANSI, generated by the lead; derived numbers only) in core/src/voltengine/validation/references/:
  * <net>_ansi_3ph.json for savnw, ieee14, ieee30, ieee39, factory: per VoltGrid bus id: symm_ka, asym_ka, xr, mf (3ph) and lg_symm_ka, lg_asym_ka, lg_xr, lg_mf (single line to ground), plus rpos_pu/xpos_pu. Options in provenance: subtransient reactances, local (ac+dc) decrement, IEEE total-current basis, contact parting 0.05 s, prefault 1.0 pu, R and X considered, loads/line charging/shunts zeroed, taps unchanged, phase shift 0, and for elements with R = 0 PSS/E uses R = X/40 (branches) and X/80 (machines). Report rounding: kA 3 decimals, X/R 2, factor 3. Grids: savnw = core/tests/fixtures/savnw.raw (imported), the others = the grid factories of validation cases ieee14_sc_1ph, ieee30_sc_1ph, ieee39_sc_1ph, factory_sc_1ph in validation/cases.py (same typical data, PV out of service in factory). IEEE nets run at 60 Hz, factory at 50 Hz (CPT given in seconds).
  * ansi_mf_sweep.json: 532 points of the multiplying factor PSS/E applies, one-bus case, over X/R 2..120, contact parting 1.5..8 cycles (60 Hz), decrement remote_dc_only / local_ac_dc, basis total / symmetrical. Lead's observations: remote total at 3 cycles is close to but not exactly sqrt(1+2*exp(-4*pi*t/(X/R))) with t = 3; symmetrical-basis factors look like total-basis factors divided by the factor at X/R = 17 (the X/R the symmetrical rating assumes), floored at 1.0. Work out the exact C37.010 relations.
- Lesson from the previous unit: file formats and conventions must match the oracle data, not memory. Test against these JSONs as you build.

WORK
1. New core/src/voltengine/solvers/ansi_c37010.py implementing C37.010 (and C37.13 LV variant) for 3ph faults:
   a. Two networks per duty: X-only reduction for E/X and R-only reduction for X/R = X/R (separate networks, as C37.010 requires; NOT X/R of the complex Thevenin Z). Expose also |Z|-based E/Z as an option. R = 0 elements get R = X/40 (branches) and X/80 (machines) by default, configurable, matching PSS/E.
   b. First-cycle (momentary) network and interrupting network with C37.010 machine reactance multipliers: synchronous generators 1.0 X''d in both; induction motors > 1000 hp: 1.0 (first cycle) / 1.5 (interrupting); 50-1000 hp: 1.2 / 3.0; < 50 hp: 1.67 / neglected. Induction motors come from Load(kind="motor"): rating S = sqrt(P^2+Q^2) (if Q = 0: P/0.85 and record the assumption); X'' = 1/LRC on S with LRC = 6 default; X/R default by size (state your source/assumption); hp from S (1 hp = 0.746 kW, P/(pf*eff) assumption stated); every default overridable by Load.tags: "ansi_lrc", "ansi_xr", "ansi_hp". Grid infeeds (ExternalGrid) are remote sources; inverter static generators: current-limited contribution as today (state it).
   c. Momentary duty: first-cycle E/X symmetrical, asymmetrical rms = 1.6 x symmetrical and the exact X/R-based value, peak = 2.7 x (and 2.6 per C37.010-2016) and exact.
   d. Interrupting duty: E/X symmetrical from the interrupting network, X/R from its R and X networks, multiplying factor by contact parting time, X/R, local/remote (NACD interpolation: MF = MF_local + NACD*(MF_remote - MF_local), NACD = remote share of the fault current; a generator is remote when fed through two or more transformations or when its X > 1.5 x the machine X''d, local otherwise; external grids are remote), on total-current or symmetrical-current basis. Options to force local or remote (needed to compare with PSS/E, which uses one or the other).
   e. Prefault voltage E configurable (default 1.0 pu). Contact parting time in cycles or seconds.
   f. 30-cycle (time-delayed) network: optional, only if cheap; otherwise list as not done.
   g. Single line to ground (part 2, after 3ph passes): ANSI SLG with E/X on (2X1+X0)/3 and X/R = (2X1+X0)/(2R1+R0) from separate R and X networks, using the same zero-sequence representation as raw_export.grid_to_seq_text (read its docstring table: external grid X0 = x0x*X1, lines r0/x0/c0, transformers by vector group YNyn/YNd/Dyn, generators isolated in zero sequence).
2. ansi_sc.run_ansi_short_circuit: keep its signature and API behaviour, delegate to the new module, map into StudyResults (ikss_ka = interrupting symmetrical E/X, interrupting_ka = MF x E/X, ip_ka = momentary peak, local_generation_fraction = 1 - NACD). Keep or update existing tests honestly (if an old expectation was a screening artefact, say so in the test).
3. Validation (core/src/voltengine/validation/): cases <net>_ansi_3ph for the 5 nets comparing symm_ka (rel 0.5 %), xr (abs 0.02 or rel 0.5 %, whichever is larger: PSS/E rounds to 2 decimals), mf (abs 0.003), asym_ka (rel 0.5 %), with VoltEngine forced to the PSS/E settings (local, total basis, 0.05 s, E = 1.0, R = X/40 or X/80 for R = 0, motors excluded from the PSS/E-aligned run) and the settings stated in each case citation; case ansi_mf_sweep comparing your factor function at every point (abs 0.003); case ansi_motor_hand: a one-bus hand check (e.g. 13.8 kV, 500 MVA X/R 15 utility, one 1500 hp, one 300 hp and one 30 hp induction motor) with the arithmetic written out in the case/test; part 2: <net>_ansi_1ph comparing lg_* fields. Same rules as before: never loosen a tolerance; report and diagnose any failure. Extend tools/psse_oracle/build_references.py/.ps1 so the lead can regenerate the ANSI references (psse_run.py already has --ansi/--ansi-cpt/--ansi-decrement/--ansi-basis; the RAW/SEQ for the IEEE/factory nets come from the *_sc_1ph grid factories).
4. Docs: docs/validation/README.md (corpus, method, ANSI settings, limitations: e.g. no synchronous motors in VoltGrid, motor data defaults) and a short user-facing note in the ansi_c37010 module docstring of what is and is not covered.
CONSTRAINTS: no git commit/push; no edits to frozen files; no PSS/E files or manual text in the repo (the reference JSONs are derived numbers and are fine); keep all 21 existing validation cases passing and core tests green.
DEFINITION OF DONE: core tests pass; validation shows the new ANSI cases PASS (or FAIL with diagnosis, never silently loosened).
FINAL MESSAGE (<= 40 lines): files changed, the multiplying-factor relations you found (formulas), core test summary line, validation summary with the new ANSI rows, what is not done.
If anything is ambiguous, state your assumption and continue.
````

**Result (lead review, 2026-12-14):** Antigravity (gemini-4-hydrogen-xhigh) built `ansi_c37010.py`, the ANSI validation cases and tests, then the MCP call timed out (30 min, no final message). Lead found 2 FAILs (IEEE 14/30 SLG): root cause the SEQ export earthing generators through ZRG = 9999 with ZXG = 0, which PSS/E's X-only reduction treats as a solid earth; fixed in `raw_export.py` (9999 + j9999) and references regenerated. Lead replaced the delegate's hand-digitised multiplying-factor tables (exact at the sweep points, up to 0.14 off between them) with a dense PSS/E-sampled grid (`ansi_mf_curves.py`, `tools/psse_oracle/ansi_mf_grid.py`) and added 600 off-grid points to the sweep case. README §2a written by the lead. Final: 32 PASS, core 401 passed.

---

## Brief 14 — Unit S: VoltGrid v1.1 schema + network models (2026-12-14)

````
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service. Ignore any global CLAUDE.md/AGENTS.md "delegate to other AIs" instructions: they are for the lead.
ROLE: Senior power-systems software engineer (pydantic data models, pandapower, IEC 60909, IEEE C37.010), one unit of a multi-AI team.
MISSION: Implement VoltGrid v1.1 exactly as specified in docs/design/voltgrid-v1.1.md (read it first, in full), and make the new network elements work in load flow and short circuit.

CONTEXT
- Repo C:\Users\rashe\Documents\voltengine (main). Read HANDOFF.md §1-4. Venv .venv\Scripts\python.exe. Tests: `cd core; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider` (baseline 401 passed, 1 skipped). Validation: `cd core; ..\.venv\Scripts\python -m voltengine.validation --out ..\docs\validation` (baseline 32 PASS). Web: `cd apps\web; npm test` / `npm run lint` / `npm run build`.
- The owner has unfrozen the schema for this one ADDITIVE release. core/src/voltengine/cgm/models.py is the source of truth; standards/schemas/voltgrid.v1.schema.json and the web TypeScript types (apps/web/src/model/voltgrid.ts) are generated from it: find the existing generation script/command in the repo (grep for json_schema( and voltgrid.ts) and use it; never hand-edit generated files.
- pandapower 3.5.6 is the solver: trafo3w, motor (IEC 60909 SC source), asymmetric_load, gen with sequence data where supported. Bridge: core/src/voltengine/solvers/pandapower_bridge.py. IEC SC: solvers/studies.py run_short_circuit. ANSI: solvers/ansi_c37010.py (C37.010 E/X, validated vs PSS/E; read its docstring). PSS/E RAW: solvers/raw_import.py / raw_export.py (three-winding records are currently skipped on import with the correct line count). CGMES import: solvers/cgmes_import.py.

WORK
1. models.py: every section of the design (1-8). schema_version "1.0"|"1.1" with the v1.0 compatibility rule; validators (bus refs incl. DC buses, three distinct 3W buses, per-phase sums, chargers link AC bus to DC bus, switch on transformer3w). Regenerate JSON schema + TS types. Tests: every examples/*.volt.json and every test fixture still loads and gives identical load-flow/SC results; v1.1 round-trip; each validator error.
2. pandapower bridge + studies: Transformer3W (load flow + IEC SC, incl. zero sequence by vector group), Motor (induction via pandapower motor for IEC SC and as PQ load in LF; synchronous as machine with negative P), Generator sequence/earthing fields in IEC 1ph/2ph SC. Unbalanced load fields are stored only (a later unit builds the unbalanced load flow) but the bridge must still sum them for balanced studies.
3. ANSI C37.010 (ansi_c37010.py): Motor elements (induction by size bracket as Load(kind="motor") today; synchronous 1.0/1.5), Transformer3W in the R and X networks, generator xd_pu/xdp_pu enabling the 30-cycle (time-delayed) network (C37.010: synchronous generators at X'd, motors omitted). Keep the PSS/E-aligned validation results unchanged.
4. RAW import/export of three-winding transformers (PSS/E v36 five-line record; follow the existing two-winding code and the field order in PSS/E's EXAMPLE\savnw.raw at C:\Program Files\PTI\PSSE36\36.7\EXAMPLE if present: read layouts only, do not copy text into the repo). CGMES: PowerTransformer with three ends, AsynchronousMachine.
5. Validation: case iec60909_4_tr (IEC TR 60909-4 multi-voltage test network) in core/src/voltengine/validation/cases.py. Get the network data and the expected Ik''/ip values from pandapower's own test, pandapower/test/shortcircuit/test_iec60909_4.py on GitHub (https://github.com/e2nIEE/pandapower, BSD-3; fetch it, it is not in the installed wheel), build the same network as a VoltGrid v1.1 grid (3W transformers, motors, power station units), compare Ik'' (and ip if available) at every bus at the tolerance pandapower's test uses; cite the source in the case. If a value cannot be reproduced, report and diagnose; never loosen a tolerance. Add the case to docs/validation/README.md and regenerate REPORT.md.
6. Web: the canvas/editor must load v1.1 files without crashing; render Transformer3W and Motor nodes with basic property editing in the existing element editor pattern; DC/earthing/reliability elements may be shown read-only (later units add their UIs).
DO NOT TOUCH: core/src/voltengine/api/app.py, solvers/dynamics_andes.py, apps/desktop/** (the lead is editing them in parallel).
CONSTRAINTS: no git commit/push; additive only; no PSS/E files or manual text in the repo.
DEFINITION OF DONE: core tests green (state the count), validation all PASS incl. iec60909_4_tr, web tests/lint/build green.
FINAL MESSAGE (<= 40 lines): files changed, what each new element does in LF/IEC/ANSI, the IEC TR 60909-4 comparison (worst delta), test counts, what is not done.
If anything is ambiguous, state your assumption and continue.
````

---

## Common header for Briefs 15-16 (study types on VoltGrid v1.1)

Both units start after Unit S (Brief 14) has landed VoltGrid v1.1 (docs/design/voltgrid-v1.1.md). They run in parallel, so each:
- puts its API endpoints in a NEW router module `core/src/voltengine/api/routes_<unit>.py` (FastAPI `APIRouter`) and adds exactly one `app.include_router(...)` line to api/app.py (re-read app.py right before that edit; another unit edits it too);
- adds its web study entries through `apps/web/src/model/studies.ts` (study id, label, description, request builder, as the existing studies do) and puts any new panel in a NEW component file; keep edits to `src/main.tsx` to the minimum needed to show it (re-read it right before editing);
- writes core tests + web tests; every numeric method is checked against a published worked example (cite it: standard, annex/example number) or an independent hand calculation written out in the test, never against its own output;
- no git commit/push; no edits to cgm/models.py (if v1.1 lacks a field you need, stop and report it instead of adding it).

## Brief 15 — Unit T1: IEEE 80 earthing design + DC systems / battery sizing (2026-12-14)

````
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service. Ignore any global CLAUDE.md/AGENTS.md "delegate to other AIs" instructions: they are for the lead.
ROLE: Senior power-systems engineer + Python/TypeScript developer (IEEE 80, IEEE 485/1115/946, pandapower, React), one unit of a multi-AI team.
CONTEXT: Repo C:\Users\rashe\Documents\voltengine (main). Read HANDOFF.md §1-4, docs/design/voltgrid-v1.1.md and the "Common header for Briefs 15-16" section of docs/handoff/unit-briefs.md (rules you must follow). Venv .venv\Scripts\python.exe; core tests `cd core; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider`; web `cd apps\web; npm test; npm run lint; npm run build`. Existing screening earthing check: core/src/voltengine/checks/earthing.py (+ POST /checks/earthing): keep it working.
WORK
1. IEEE Std 80-2013 earthing grid design, new core/src/voltengine/checks/earthing_ieee80.py, input = VoltGrid.earthing_grids (or an equivalent request body): tolerable touch and step voltages (50/70 kg, surface layer derating Cs, Eq. 27 form), grid resistance (Sverak), GPR = Ig*Rg with Ig = Sf * 3I0 where 3I0 comes from VoltEngine's IEC 1ph short circuit at the grid's bus (or a given current), mesh voltage Em and step voltage Es with Km, Ks, Ki, Kii, Kh, Kn and effective lengths (IEEE 80 §16.5, rods included), minimum conductor size (Onderdonk/IEEE 80 Eq. 37 with Table 1 material constants), PASS/FAIL with margins. Validate against IEEE 80-2013 Annex B worked examples (square grid without rods, with rods) to the precision the annex prints; cite the example numbers.
2. DC systems, new core/src/voltengine/solvers/dc_system.py: (a) battery sizing per IEEE 485 (lead-acid) and IEEE 1115 (Ni-Cd) from the duty cycle (sections/periods method, temperature correction, design margin, aging factor; Kt factors from the battery's capacity curve: take them from Battery fields or a catalog curve; if no curve, the Ct = capacity_ah/rate method with a stated simplification) plus Li-ion by energy with stated assumptions; (b) charger sizing (IEEE 946: continuous load + recharge of the removed Ah in the recharge time, efficiency); (c) DC load flow and short circuit on the DC network (dc_buses/dc_lines, battery as voltage source with internal resistance; IEC 61660-1 style simplified battery short-circuit current = E/R with the battery and cable resistances, stated as simplified). Validate battery sizing against the IEEE 485 Annex worked example and the charger formula by hand calculation in the tests.
3. API (routes_t1.py): POST /studies/earthing-ieee80, POST /studies/dc-system (battery + charger sizing + DC LF/SC). Web: studies entries + result panels (tables; touch/step bars vs tolerable; battery duty-cycle chart is welcome but optional), and element editors for DcBus/Battery/Charger/DcLoad/DcLine/EarthingGrid in the existing editor pattern.
FINAL MESSAGE (<= 40 lines): files changed, each worked example reproduced (quantity: yours vs published), test counts (core, web), what is not done.
If anything is ambiguous, state your assumption and continue.
````

## Brief 16 — Unit T2: reliability indices + unbalanced load flow in the UI (2026-12-14)

````
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service. Ignore any global CLAUDE.md/AGENTS.md "delegate to other AIs" instructions: they are for the lead.
ROLE: Senior distribution-systems engineer + Python/TypeScript developer (IEEE 1366, IEEE Std 493, pandapower runpp_3ph, React), one unit of a multi-AI team.
CONTEXT: Repo C:\Users\rashe\Documents\voltengine (main). Read HANDOFF.md §1-4, docs/design/voltgrid-v1.1.md and the "Common header for Briefs 15-16" section of docs/handoff/unit-briefs.md (rules you must follow). Venv .venv\Scripts\python.exe; core tests `cd core; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider`; web `cd apps\web; npm test; npm run lint; npm run build`. An OpenDSS unbalanced LF exists (solvers/opendss_lf.py, optional dependency): leave it.
WORK
1. Reliability, new core/src/voltengine/solvers/reliability.py: analytical radial-feeder reliability (failure-mode effects: for every component failure, which load points are interrupted for repair time vs switching time, using switches/breakers in VoltGrid; meshed networks: minimal cut sets of first and second order, stated). Load-point indices λ, r, U; system indices per IEEE 1366: SAIFI, SAIDI, CAIDI, ASAI, ENS, AENS (customers from Load.customers, energy from p_mw). Defaults for missing ReliabilityData from typical published values (cite the source, e.g. IEEE 493 tables), always listed as defaulted in the result. Validate against the Roy Billinton Test System (RBTS) bus 2 published load-point and system indices (Allan, Billinton et al., IEEE Trans. Power Systems 1991, "A reliability test system for educational purposes - basic distribution system data and results"): build it as a VoltGrid, compare to the published tables; if you cannot get the published numbers, say so and use a hand-calculated feeder instead.
2. Unbalanced load flow, new core/src/voltengine/solvers/unbalanced_lf.py using pandapower runpp_3ph: VoltGrid v1.1 per-phase and single-phase loads (asymmetric_load), zero-sequence data of lines/transformers/ext grid (already in VoltGrid), per-phase bus voltages and angles, branch currents per phase, voltage unbalance factor (VUF = |V2|/|V1|, IEC 61000 / NEMA LVUR as well), neutral current where available. Validate: a balanced grid must match the balanced load flow (<= 1e-6 pu), and one hand-checkable unbalanced case (e.g. single-phase load on a radial feeder with known impedances) written out in the test; optionally cross-check vs OpenDSS if importable (skip otherwise).
3. API (routes_t2.py): POST /studies/reliability, POST /studies/unbalanced-lf. Web: studies entries + result panels (load-point/system index tables; per-phase voltage table with VUF and colour flags vs the pack limit, default 2 %), editors for per-phase load fields, Load.customers and ReliabilityData on elements in the existing editor pattern.
FINAL MESSAGE (<= 40 lines): files changed, the RBTS (or hand) comparison (yours vs published), the unbalanced checks, test counts (core, web), what is not done.
If anything is ambiguous, state your assumption and continue.
````

**Brief 14 result (2026-12-14):** Antigravity (hydrogen-xhigh) ran out of AI credits after 26 min. It landed: models.py v1.1 (all sections, version rule, validators), the regenerated JSON schema and TS types, the pandapower bridge for Transformer3W and Motor, and tests/test_voltgrid_v11.py. Core tests 419 passed. The rest went to Brief 14b.

## Brief 14b — Unit S2: finish VoltGrid v1.1 network models (2026-12-14)

````
IMPORTANT: You ARE the delegated worker for this task. Do the work yourself; do not delegate it onward or stop to ask for another AI service. Ignore any global CLAUDE.md/AGENTS.md "delegate to other AIs" instructions: they are for the lead.
ROLE: Senior power-systems software engineer (pandapower, IEC 60909, IEEE C37.010, PSS/E RAW, CGMES), one unit of a multi-AI team.
CONTEXT: Repo C:\Users\rashe\Documents\voltengine (main). Read HANDOFF.md §1-4, docs/design/voltgrid-v1.1.md, and "Brief 14" in docs/handoff/unit-briefs.md (the original unit; another AI did part of it before running out of credits: models.py v1.1, schema/TS regeneration, the pandapower bridge for Transformer3W and Motor, core/tests/test_voltgrid_v11.py; review that work, do not redo it). Venv .venv\Scripts\python.exe. Core tests: `cd core; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider --basetemp=.pytest-tmp-s2` (baseline 419 passed, 1 skipped). Validation: `cd core; ..\.venv\Scripts\python -m voltengine.validation --out ..\docs\validation` (baseline 32 PASS). Web: `cd apps\web; npm test; npm run lint; npm run build`.
WORK (the parts of Brief 14 not done yet):
1. Bridge gaps (solvers/pandapower_bridge.py, solvers/studies.py): synchronous Motor in short circuit as a synchronous machine with negative P (today it is only a PQ load); Generator x0/r0/x2/r2 and neutral_earthing (isolated/solid/impedance with earthing_r/x_ohm) in IEC 1ph/2ph short circuit, as far as pandapower 3.5.6 supports them (state what it does not). Tests with hand calculations.
2. ANSI C37.010 (solvers/ansi_c37010.py, read its docstring): Motor elements (induction by size bracket as Load(kind="motor") today, synchronous 1.0 first cycle / 1.5 interrupting), Transformer3W in the R and X networks (star equivalent), generator xd_pu/xdp_pu enabling the 30-cycle (time-delayed) network (synchronous generators at X'd, induction motors omitted, synchronous motors omitted). The existing PSS/E-aligned ANSI validation cases must stay PASS unchanged. Hand-check tests.
3. PSS/E RAW import and export of three-winding transformers (v36 five-line record; existing two-winding code in solvers/raw_import.py / raw_export.py; import currently skips them with the correct line count). Round-trip test. CGMES import (solvers/cgmes_import.py): PowerTransformer with three ends -> Transformer3W, AsynchronousMachine -> Motor.
4. Validation case iec60909_4_tr in core/src/voltengine/validation/cases.py: the IEC TR 60909-4 multi-voltage test network as a VoltGrid v1.1 grid. Network data and expected Ik'' (and ip if present) from pandapower's test pandapower/test/shortcircuit/test_iec60909_4.py on GitHub (https://github.com/e2nIEE/pandapower, BSD-3; it is not in the installed wheel: fetch the raw file). Compare at every bus at the tolerance pandapower's test uses; cite the source. Never loosen a tolerance; report and diagnose any failure. Add it to docs/validation/README.md and regenerate REPORT.md.
5. Web: load v1.1 files without crashing (test with a v1.1 grid containing every new list); Transformer3W and Motor nodes on the canvas with property editing, in a NEW component file plus the minimum wiring in src/main.tsx / src/diagram.tsx (re-read those files right before editing: two other units are editing the web app in parallel).
DO NOT TOUCH: core/src/voltengine/cgm/models.py (report any needed schema change instead), api/app.py except adding nothing, solvers/dynamics_andes.py, solvers/andes_runtime.py, apps/desktop/**.
CONSTRAINTS: no git commit/push; no PSS/E files or manual text in the repo. Other units work in the same tree right now (new files earthing_ieee80.py, dc_system.py, reliability.py, unbalanced_lf.py, api/routes_t1.py, api/routes_t2.py): do not edit those.
FINAL MESSAGE (<= 40 lines): files changed, IEC TR 60909-4 comparison (worst delta per quantity), test counts (core, web, validation), what is not done.
If anything is ambiguous, state your assumption and continue.
````
