# VoltEngine engineering depth plan

Last updated 2026-12-25.

**Goal:** make VoltEngine feel like a professional power-system tool. First show the engineering data and control the engine already has, then add what is missing. The visual style stays as it is in the Figma design.

**Approach, decided by the owner on 2026-12-24:** build everything first, fix later. Problems found along the way go into the [fix list](#fix-stage) and are cleared together after the last build task and before any release.

## Contents

1. [Status](#status)
2. [Left to build](#left-to-build)
3. [Rules for every task](#rules-for-every-task)
4. [Part A: Equipment editors](#part-a-equipment-editors) (tasks A1 to A8)
5. [Part B: Realistic example](#part-b-realistic-example) (B1, B2)
6. [Part C: Study cases](#part-c-study-cases) (C1 to C5)
7. [Part D: Denser workspace](#part-d-denser-workspace) (D1 to D4)
8. [Part E: Substations and several diagrams](#part-e-substations-and-several-diagrams) (E1 to E5)
9. [Fix stage](#fix-stage) (F1 to F61)
10. [Who does what](#who-does-what)
11. [Not in this plan](#not-in-this-plan)
12. [Risks](#risks)
13. [Appendix: starting point](#appendix-starting-point)

## Status

**All 24 build tasks are built.** Everything is in `main` (pull requests 19 to 21 and 23). The fix stage is under way: the release blockers were merged in pull request 24.

### Built

| Task | Result | Notes |
|---|---|---|
| Before A1 | Engine fixes, transformer editor, cable editor | Merged in pull requests 6 to 9 |
| A1 | Shared editor window | Merged in pull request 10 |
| A2 to A6 | Breaker, generator, external grid, motor, load, solar PV, storage, shunt, bus and three-winding editors | Reviewed and corrected on 25 December, see [below](#problems-found-when-everything-was-merged) |
| A7, A8 | Data page with every setting, multi-edit and paste from Excel | Rewritten on 25 December. Extra pasted rows are counted but cannot create new equipment yet (F23) |
| B1, B2 | Industrial plant: 54 buses, three scenarios, six cases | Rebuilt on 25 December. Opens from Benchmarks; the small network is still the one shown at start |
| C1, C2, C5 | Study options, saved cases, cases in the HTML report | PDF and Word reports do not name the case yet (F24) |
| C3, C4 | Results kept per case, run all, compare | The Study cases page was added on 25 December. Results last while the app is open |
| D1, D3, D4 | Flexible panels, colouring, results tables | Colour limits match the results tables; they are not read from the standards pack yet (F22) |
| D2 | Choose what the drawing shows | One value type at a time. Saving your own label sets has no control in the app yet (F22) |
| E1, E2 | Design document, file format 1.2 | Voltage levels and bays are stored but not checked, and nothing in the app uses them yet (F27) |
| E3 | Several diagrams | Create, copy, rename and delete diagrams. "Remove from diagram" and "Delete from network" are separate |
| E4 | Overview and navigation | The Substations tab: one block per substation, with its worst problem |
| E5 | Busbar arrangements | Four arrangements placed in one step. Every study now follows closed bus switches |

### Left to build

| Order | Task | Result | Needs | State |
|---|---|---|---|---|
| 1 | F31, F32, F35, F41, F42 to F47 | Wrong or too favourable results | E5 merged | Merged in pull request 24, [issue 22](https://github.com/The-Studio-of-Sadiq/VoltEngine/issues/22) is closed |
| 2 | F50 to F54 | Remaining differences in study results | Row 1 merged | Merged in pull request 25 |
| 3 | F55, F57 to F60, F62 to F65 | More study results | Row 2 merged | Built on `fix/study-accuracy-2`, waiting to be merged |
| 4 | F9, F10, F12, F20 to F29, F33, F34, F36 to F40, F48, F49, F56, F61, F66 to F72 | Rest of the fix stage | | Open |

## Rules for every task

1. **Honest inputs.** A setting counts as active only if a solver or check reads it. Otherwise it is hidden or marked "Stored, not used in studies yet".
2. **Honest data.** Catalogue values keep their quality label. Typical data is never shown as manufacturer data.
3. **Files stay safe.** Old projects open unchanged. Every edit can be undone in one step.
4. **Tests.** Each task adds its own unit and browser tests. Type check, unit tests, browser tests and the 1000-bus speed test pass before the pull request. Python tests also run when `core/` changes.
5. **Build first.** A problem that does not block the task goes into the fix list with its evidence. Two kinds are fixed at once, because waiting makes them worse: anything that damages a saved project, and anything that stops the next task.
6. **Do not copy known problems.** New editors must not repeat F1 to F7 or F13 to F18.

---

## Part A: Equipment editors

**Aim:** every setting a solver uses can be edited, with checks, help and catalogue data where they exist.

All editors follow the approved transformer editor: double-click or "Open editor", tabs, a help line with "Used in", one undo step per save, and a Results tab when results exist.

### A1. Shared editor window (built)

**Why:** `shell/TransformerEditor.tsx` (855 lines) and `shell/CableLineEditor.tsx` (914 lines) repeat most of their code. Seven more copies would be slow to build and to fix.

**Build**

1. `shell/editor/EditorDialog.tsx`: window, title, tabs, keyboard handling, focus, warnings and save.
2. `shell/editor/FieldInput.tsx`: one input for each field kind in `model/fields.ts`.
3. `shell/editor/CataloguePicker.tsx`: loading, filters, list and now/new preview. Each equipment type supplies its columns, filters and conversion.
4. `model/draft.ts`: build a draft, read values, list what changed. Replaces the two copies.
5. One `openEditor(kind, id)` in `app/controller.tsx` replaces `editorId` and `lineEditorId`.
6. Move the transformer and cable editors onto these parts.

**Tests:** the existing transformer and cable tests pass without being edited.

**Done when:** a new editor needs only a field list, its checks, its calculated values and, where one exists, its catalogue conversion.

### A2. Breaker and switch editor (built, known problems F13 to F18)

| Tab | Settings |
|---|---|
| General | Name, type (breaker, load-break switch, disconnector, fuse), CT or PT, bus, connected equipment, open or closed, in service |
| Ratings | Rated current, breaking capacity, making capacity |
| Reliability | Failure rate, repair time, switching time |
| Results | Load current against rating; breaking and making duty against capacity |

**Build**

1. `SWITCH_FIELDS` in `model/fields.ts` and checks in `model/switch.ts`: the bus must be one end of the connected equipment, and making capacity should not be below breaking capacity.
2. Say that the overload check covers breakers only. CT or PT is a drawing label, not used in studies.
3. Show "not calculated" where a duty number is missing, never "ok".
4. Catalogue picker for the 35 IEC breakers (22 typical, 13 datasheet). Ten datasheet records give a current range, such as 630 to 4000 A: the user enters the rating and it is checked against the range.
5. Clean the breaker names built wrongly, such as "2000 A kV VCB 1250 A, 25 kA", whose rated current is 2000 A. Rebuild the names from the fields and report any record that contradicts itself.

**Tests:** choosing a breaker below the fault level shows the duty as failed, and undo restores the old one. A range record cannot be applied without a rating inside its range.

**Done when:** the switch editor opens from a double-click or "Open editor"; the bus, coupler and making/breaking checks hold; range records are blocked until a rating inside the range is entered; names are rebuilt from the ratings and contradictory catalogue names are reported; and the duty shows "not calculated" when a number is missing instead of "ok".

### A3. Generator editor

| Tab | Settings |
|---|---|
| Rating | Name, bus, rated power, rated voltage, power factor, active power, voltage setpoint, slack, in service |
| Reactive limits | Minimum and maximum reactive power |
| Short circuit | Subtransient and transient reactance, resistance |
| Dynamics | Synchronous reactance, open-circuit time constants, inertia, damping |
| Stored data | Negative- and zero-sequence values, neutral earthing, earthing impedance |
| Reliability, Results | As in the other editors |

**Build**

1. `GENERATOR_FIELDS` and `model/generator.ts`.
2. Checks: subtransient ≤ transient ≤ synchronous reactance; minimum below maximum reactive power; active power within the rating.
3. Calculated values: rated current, reactances in ohms, and the resistance the engine assumes when it is left empty.
4. The "Stored data" tab says that no solver reads these values yet. The neutral earthing type only triggers a warning.
5. Say that reactive limits are checked but not enforced in load flow until C1 adds the option.
6. The catalogue has no generators. Offer the defaults used for a newly placed generator, labelled as typical.

**Tests:** changing the subtransient reactance changes the fault current. An exceeded reactive limit shows its warning.

**Done when:** the generator editor opens from a double-click or "Open editor"; the reactance order, reactive-limit and active-power checks hold; rated current, ohm reactances and the X/R = 20 resistance are shown; typical defaults are offered and labelled typical; and changing X″d changes the fault current while reversed limits warn.

### A4. External grid, motor and load editors

**External grid:** voltage and angle; maximum and minimum fault level with their R/X; zero-sequence ratios. Shows the fault current each level gives. Warns when the minimum is above the maximum, or when earth-fault data is missing.

**Motor:** machine type, rated power and voltage, power factor, efficiency, loading, starting current, R/X, poles, reactances, ANSI horsepower. Shows rated and starting current. Synchronous reactances appear only for synchronous motors. Synchronous reactance `xd_pu` is marked stored, because no motor study reads it.

**Load:** type, active and reactive power, scaling, connection, phases, per-phase values, customers. The type matters: ANSI short circuit counts a "motor" load as a fault source, so the help line says so. Shows apparent power, power factor and current. Per-phase boxes appear only when the load is unbalanced. Totals and phases always agree, using the existing rule in `app/helpers.tsx`.

**Tests:** the minimum fault level changes the minimum fault current; the starting current changes the fault contribution; load scaling changes the load flow.

### A5. Solar PV, storage, shunt and bus editors

**Solar PV:** type, active and reactive power, rating, fault contribution, scaling. Inverter picker after a data move:

- 10 of the 12 records in `fuses.json` are PV inverters. Move them to `inverters.json`, which has 4 typical records.
- They give a maximum output current, not a power rating. Calculate apparent power from voltage and current, and label it as calculated.
- Existing records use kW, the model uses MVA. Convert once, in one function with a test.

**Storage:** power, energy, state of charge, rating. Shows hours at the present power.

**Shunt:** reactive and active power, rated voltage. Says in words whether the values supply or absorb reactive power.

**Bus:** name, type, nominal voltage, area, reliability. Warns when connected equipment has a different rated voltage.

**Tests:** an inverter is applied and undone; changing the fault contribution changes the fault current; a shunt changes the bus voltage.

### A6. Three-winding transformer editor

| Tab | Settings |
|---|---|
| Rating | Three buses, voltages and ratings; vector group and two phase shifts |
| Impedance and losses | Short-circuit voltage and resistive part for HV-MV, MV-LV and HV-LV; no-load losses and current |
| Tap changer | Side, step, range, neutral, position |
| Earth faults | Six zero-sequence values |
| Reliability, Results | As in the other editors |

**Build:** show each impedance beside the winding pair it belongs to, because the field names (`vk_mv_percent` is MV-LV) are easy to misread. Derive both phase shifts from the vector group. Check that each resistive part is not above its impedance.

**Tests:** a tap change moves the LV voltage; the vector group sets both shifts.

### A7. Data page: every setting, multi-edit

**Today:** `shell/DataSheet.tsx` has 8 fixed equipment tables with a few number columns each, and skips cleared cells.

**Build**

1. Build the columns from the field lists, with a column chooser. Add tables for external grids, three-winding transformers, storage and shunts.
2. Text, choice and yes/no cells as well as numbers.
3. Sort and filter each table.
4. Select several rows and set one value for all of them, as one undo step.
5. Replace the long `updateProperty` switch in `app/helpers.tsx` with one function that uses the field lists.
6. Keep 1000 rows fast by drawing only the visible ones.

**Tests:** one value set on five loads and undone in one step; an invalid value is refused and named.

### A8. Data page: paste from Excel

**Build**

1. Paste a copied block at the selected cell.
2. Preview it first: old value, new value, and bad cells with the reason. Nothing is written until the user confirms.
3. Accept decimal points and thousands separators. When a number is ambiguous, ask instead of guessing.
4. Extra rows offer to create new equipment only when every required value is present.
5. The whole paste is one undo step.

**Tests:** a 3 × 4 paste is applied and undone; a paste with one bad cell writes nothing until the cell is fixed or skipped.

**Part A is done when** every setting a solver uses can be edited in the app, and files made before Part A open unchanged.

---

## Part B: Realistic example

**Aim:** later screens are designed and tested on a network like the ones users have. The default example has 3 buses today.

### B1. Industrial plant network

An invented plant, not copied from another product:

- Two 33 kV grid infeeds and two 33/11 kV transformers.
- An 11 kV board in two sections with a normally open coupler.
- 11/0.4 kV substations, each with a main board and motor control centres. 50 or more buses in total.
- Large 11 kV motors, groups of small motors, a standby generator, rooftop PV and capacitor banks.
- Complete zero-sequence, breaker, relay and reliability data. Invented values are labelled in the file description.

**Build**

1. A script that writes `examples/industrial_plant.volt.json`, so the network can be rebuilt and reviewed.
2. A hand-made layout that reads like a real single-line diagram.
3. Make it the default example. Keep the three-bus file for quick tests, which many tests depend on.

**Tests:** it validates, load flow converges, every main study runs without missing data, and load flow and faults agree with a second solver.

### B2. Ready-made study cases

Normal operation, one transformer out, coupler closed, largest motor starting, maximum fault and minimum fault. Depends on C2.

---

## Part C: Study cases

**Aim:** a study can be set up once, saved, repeated and compared. A study case is a name, a study type, its options, a standards pack and a scenario.

### C1. Study options visible in the app

The engine already accepts these, but the app never sends some of them:

| Study | Option | Sent today |
|---|---|---|
| Load flow | Solution method, generator reactive limits | No |
| Short circuit | Fault type, maximum or minimum | Yes |
| Short circuit | Contact parting time, thermal time | No |

**Build:** an options panel for each study. Options that do not apply to the standard in use are hidden. Defaults match today's behaviour, so existing results do not change. Show which options differ from the default.

**Tests:** turning on reactive limits changes the bus voltage on a test network; a longer thermal time changes the thermal current.

### C2. Save study cases

**Build**

1. Store cases as `cases/<id>.json` in the project folder, beside `scenarios/`, using the same safe writing and name checks as `core/src/voltengine/project/project.py`.
2. API to list, save, copy, rename and delete.
3. A "Study cases" group in the project tree.
4. If a scenario is deleted, its cases stay and are marked "scenario missing" until another is chosen.
5. Without a project folder, cases last for the session and the app says so.

**Tests:** a case survives closing and reopening the project; old projects without `cases/` open normally.

### C3. Results kept per case

**Why:** results are matched to the network only (`model/modelKey.ts`), so two cases with different options would share one result.

**Build**

1. Match results on network, study, options and pack version.
2. Show the case name on every result, table and drawing.
3. Mark a result out of date when anything it used changes, and say what changed.
4. Keep results outside the grid file, so files stay small and Git differences stay readable.

**Tests:** maximum and minimum fault results exist side by side; changing an option marks only that case out of date.

### C4. Run all and compare

**Build**

1. Run the selected cases in turn, with progress and cancel. One failure does not stop the rest.
2. Compare two cases: voltage, loading and fault current, with the difference in each row.
3. List new and cleared violations first.
4. Filter to changes above a chosen size, and export the table.

**Tests:** comparing "normal" with "one transformer out" shows the higher loading and any new violations.

### C5. Cases in reports

Every report states the case, scenario, pack version, options and run time. A report made from an out-of-date result says so on its first page.

---

## Part D: Denser workspace

**Aim:** more drawing, less chrome, and control over what is shown. No engine changes. The Figma colours, type and symbols stay.

### D1. Flexible panels

- Drag to resize the left panel, right panel and results area. Double-click the edge to reset. Each can be collapsed.
- Sizes are remembered between sessions.
- The compact ribbon is one row; one click opens the full one. The full ribbon is 98 px high today.

**Done when:** at 1920 × 1080 the drawing gets at least 25 % more area than today with both side panels open.

### D2. Choose what the drawing shows

- Pick the values beside buses and branches: p.u. or kV, angle, MW, Mvar, current, loading, losses.
- Save named sets, such as "Voltages" or "Loading".
- Hide labels when zoomed out too far to read them.

### D3. Colour the drawing

- Colour by voltage level, loading or voltage deviation, with a legend and limits from the standards pack.
- Never rely on colour alone: problems also get a mark or text.

### D4. Results tables

- Sort, filter, choose columns, show violations only and copy to Excel.
- Selecting a row selects the equipment on the drawing, and the reverse.

**Later, not in this part:** a view in a second window. The desktop app needs separate work for it.

**Tests for Part D:** panel sizes survive a reload; the label choice changes the drawing; the 1000-bus drawing stays at 55 fps or more.

---

## Part E: Substations and several diagrams

**Aim:** large networks can be split into an overview and detailed drawings. This changes the file format (schema 1.2), so it comes last.

### E1. Design document

The owner approves this before any code. It must settle:

- How substations, voltage levels and bays are stored, and what happens to equipment outside them.
- How symbol positions move from equipment to diagrams.
- How old files convert, and whether older app versions can open new files.
- The effect on RAW, CGMES and DXF exchange, Git comparison, PDF and DXF drawings, automatic layout and undo.

### E2. File format and conversion

Add the containers and diagrams to `cgm/models.py`. Convert old files when opened. Solvers ignore the new parts, which also stay out of the result matching.

**Done when:** every example and validation case gives identical results before and after conversion.

### E3. Several diagrams (built)

Create, rename and delete diagrams. One item can appear on several. "Remove from diagram" and "delete from network" are clearly different actions.

**As built**

- "Whole network" always shows everything and cannot be deleted. It keeps using the position stored on each item, so files without extra diagrams do not change.
- Each extra diagram stores its own list of items and positions, and its own notes.
- An item is on a diagram only together with its busbars. Cables, lines and breakers appear by themselves when both ends are there.
- A tag on the drawing says what is connected but not shown, with a button to add it.
- Studies, tables and reports always use the whole network. Drawing exports use the diagram on screen.

### E4. Overview and navigation (built)

Substations appear as blocks with their voltage and worst problem. Double-click to open one; a path at the top leads back.

**As built**

- The "Substations" tab sits next to "Whole network". Substations are made from area names, from a busbar and everything it feeds, or by choosing busbars.
- A substation is a list of busbars. Equipment whose busbars are all in it is inside the block. Only what connects two blocks is drawn between them.
- Connected busbars in no substation share one dashed "Not grouped" block, so nothing is hidden.
- A block shows the worst problem of the study on screen. It never says "Within limits" when something was not checked.
- Double-click opens the substation's own diagram, made the first time. "Remove grouping" only removes the block; the equipment stays.
- Equipment cannot be placed on this tab. Drawing exports from it contain the whole network (F29).
- Closed breakers on cables between blocks are not drawn; open ones are.

### E5. Busbar templates (built)

Single, double, breaker-and-a-half and ring arrangements, placed with their switches connected.

**As built**

- "Arrangement" in the ribbon, or "Place a busbar arrangement" in the command search. Choose the arrangement, voltage, number of bays and options, then click where it should go. One undo removes all of it.
- An arrangement is made of ordinary busbars, connection points and switches. The file format did not change, and every part can be edited or deleted like any other.
- Breaker ratings stay empty unless they are typed in. Nothing is made up.
- A wire that crosses a busbar without joining it gets a small arc. A wire with no free path is drawn lighter and says so.
- It can become a substation in the same step. Tidy layout moves an arrangement as one piece.
- Before this task, ANSI short circuit, DC load flow, harmonics, stability, OpenDSS, optimisation and RAW export ignored closed bus switches. All of them now treat joined busbars as one, leave out parts without a supply and name them.
- PDF, DXF and Word drawings show whether a switch is open or closed.
- An arc-flash time taken from relays counts as certain only with one supply. Otherwise it is marked "assumed" and never goes below the slowest known relay or the default time.

**Part E is done when** a two-substation network opens, edits and saves on three diagrams.

---

## Fix stage

Starts after the last build task. **No release goes out before F1 to F7, F13 to F18, F31, F32, F41, F42 and F47 are fixed**, because F1 to F3, F13, F14, F31, F32, F41, F42 and F47 show wrong engineering numbers. New problems are added here as they are found.

### Known problems in the cable editor (pull request 9; fixed in pull request 13)

| No. | Problem | Evidence | Fix |
|---|---|---|---|
| F1 | Charging current about 333 times too high | An 11 kV, 5 km cable at 300 nF/km shows 998 A; the right value is 3.0 A | Correct the units in `lineTotals` |
| F2 | Charging power one third of the right value | The same cable shows 0.019 Mvar instead of 0.057 | Use the three-phase formula |
| F3 | Totals ignore parallel circuits | One and two circuits give the same impedance and charging | Include `parallel` |
| F4 | No cables offered for 0.4 kV lines by default | 0 of 109 match, although 49 are rated 1 kV | Offer cables rated at or above the line voltage, nearest first |
| F5 | Missing zero-sequence capacitance shown as 0 | The engine treats it as missing; the editor does not warn, and typing 0 is not saved | Leave the field empty |
| F6 | Bus couplers harder to select | Only the breaker symbol can be clicked, not the coupler's wire | Restore the click area |
| F7 | Some "Used in" labels wrong | Changing cable/overhead changed no load-flow or fault result; rated current did not change fault currents | Correct the labels |

F1 to F3 affect only the figures shown in the editor. Study results are not affected.

F1 to F7 are fixed: three-phase charging and parallel totals, at-or-above cable voltage fitting, empty zero-sequence capacitance, coupler wire selection, and corrected Used in labels.

### Breaker editor problems found in pull request 11 (fixed in pull request 11)

Checked in the running app on 2026-12-24 with the example network.

| No. | Problem | Evidence | Fix |
|---|---|---|---|
| F13 | Overload percentage 1000 times too low, so an overload is never shown | 418 A through a breaker set to 100 A shows 0 % instead of 418 % | Convert kA to A before dividing in `SwitchEditor.tsx` |
| F14 | A breaker on a transformer's LV side shows the HV current | 31.3 A shown; about 824 A flows on the LV side | Use the current on the breaker's own side, as `_evaluate_breaker_overload` in `checks/rules.py` does |
| F15 | The window has no background, border or fixed size, so the drawing shows through the text | `switch-dialog` has no rule in `style.css` | Give all editors one shared dialog class, so later editors cannot miss it |
| F16 | "Changed from catalogue" shows although the ratings match | Both example breakers show it, because only the name differs | Do not compare names |
| F17 | Choosing a type replaces the breaker's own name | "MCCB 630A" becomes "200 A MCCB, 36 kA" | Keep the user's name |
| F18 | Garbled names are still in the catalogue file | `breakers.json` is unchanged; "2000 A kV VCB 1250 A, 25 kA" still appears in the list with a warning | Correct the file itself |

F13 and F14 affect only the editor's Results tab. The overload check in the load-flow results is correct.

All six are fixed in this pull request: the Results uses amperes and the breaker's own transformer side, every editor shares the equipment-dialog class, applying a type keeps the user's name, and the catalogue names are corrected. The table is kept as the record.

### Problems found when everything was merged

Found and fixed on 25 December 2026, on `integration/everything`.

| Area | What was wrong |
|---|---|
| Start-up | The app showed a blank page |
| Loads | Editing the power of an ordinary load set it to 0 kW; saving a load from its editor could store a type the engine refuses |
| Editors | Solar PV reactive power was described with the wrong sign; single-phase load current was too low by a factor of 1.73; the assumed generator resistance and the external grid defaults did not match the engine; several cleared fields made every study fail |
| Data page | Rounded values were written back when leaving a cell; yes/no cells did not work; numbers were sorted as text; paste skipped the first row |
| Study cases | Saving could overwrite a scenario; failed cases counted as solved; running a case changed the user's options and the drawing |
| Exports | PDF drawing, Word report and RAW file lost the solved results |
| Short circuit | The thermal time setting was ignored with IEC packs |
| Panels | Resizing and collapsing did not work, and the project panel cut off its footer |
| Three-winding transformers | Results were missing from the drawing and the loading table |
| Example plant | 24 buses had no supply, and there were no cables, motors or relays |

### Checks and clean-up left for the end

| No. | Work |
|---|---|
| F8 | Done: warn when the two ends of a cable or line are at different voltages |
| F9 | Measure every "Used in" label by changing the field and comparing results |
| F10 | Build and test the desktop app with the new design; it has only been tested in the browser |
| F11 | Done on 26 December 2026: the owner checked all 191 Bengali texts and corrected 29. Texts now live in one file per language |
| F12 | Full review of Parts A to E by a second AI vendor, then the complete Python, unit, browser and validation tests |
| F19 | Files saved as version 1.2 cannot be opened by older app versions, although the E1 design says they can. Since E3, an older file keeps its version until it gets an extra diagram. Decided on 26 December 2026: that is acceptable |
| F20 | The OpenDSS load-flow check now includes motors, every supply and the vector group. Three-winding transformers are still missing (F36), so it can only check part of the example plant |
| F21 | Model check: it asks for a catalogue type on generators, motors and shunts, which have no catalogue, and calls a bus with only a motor unused |
| F22 | Drawing: choose several values at once, save label sets, take colour limits from the standards pack |
| F23 | Paste from Excel: offer to create equipment from extra rows |
| F24 | Name the study case in the PDF and Word reports |
| F25 | The overloaded-feeder benchmark has no cable end temperature, so its minimum fault study fails |
| F26 | Project files are written with Windows line endings on Windows, which makes Git differences noisy |
| F27 | Check voltage levels and bays when a file is opened; today any content is accepted. Diagrams are checked since E3, substations since E4 |
| F28 | The PDF, DXF and Word drawings are made by their own code and look different from the screen. Since E5 their wires keep clear of busbars, connection points and each other, but names still overlap in dense drawings such as the example plant. Draw them like the SVG export |
| F29 | Export the Substations tab as a drawing; today its exports contain the whole network |
| F30 | Done in E5: the engine judges fuses as well as circuit breakers |
| F31 | Done: the eight wrong results in stability, OpenDSS, harmonics and PSS/E RAW, see [issue 22](https://github.com/The-Studio-of-Sadiq/VoltEngine/issues/22) |
| F32 | Done: each relay is read at its own share of the arcing current, relays can name the circuit they protect, and a time that is not certain is marked "assumed" |
| F33 | Calculate the current through busbar breakers and disconnectors and compare it with their rating |
| F34 | Reliability and N-1 do not include busbar or breaker faults, so all four arrangements look equally reliable |
| F35 | Done: a generator that is out can no longer help after its own outage, and the grid balances the load |
| F36 | Three-winding transformers are not modelled in OpenDSS, ANDES, PyPSA and classical stability. Those studies say so. A generator connected only through one is refused in the stability studies |
| F37 | Unbalanced load flow gives no result when the network has a synchronous generator |
| F38 | CGMES import leaves out breakers and disconnectors, with a warning |
| F39 | The catalogue has no breakers above 40.5 kV, and the US pack only has 0.48 kV |
| F40 | Arrangements: transfer bar and earthing switches; change the voltage of the whole board at once; let Feeder and Transformer dragged from the ribbon ask for their busbars |
| F41 | Done: motors draw their power in the DC load flow, OpenDSS, PyPSA, ANDES and every study built on them |
| F42 | Done: the security study and N-1 check three-winding transformers |
| F43 | Done: PyPSA splits power between parallel branches by their impedance |
| F44 | Done: the security study (LP) counts parallel transformers in their limit |
| F45 | Done: voltage sensitivity allows for the scaling factor of a load |
| F46 | Done: OpenDSS uses the voltage set on a slack generator and models every connected supply |
| F47 | Done: synchronous motors feed the IEC maximum fault. One without a subtransient reactance is refused |
| F48 | Dragging is slow when an arrangement sits in the middle of hundreds of long cables (about 50 ms a step), or with many boards joined by many cables |
| F49 | Drawing: the tags at the top left and the legend can cover busbar names, loads and substation blocks after a study; a wire can cross a voltage reading after Tidy layout |
| F50 | Done: every generator, grid and motor group counts with its own R/X, so the order no longer matters and the peak current matches a hand calculation |
| F51 | Done: an R/X of 0 gives the right peak current, and a minimum study names the cables without an end temperature |
| F52 | Done: an imported transformer without a vector group gets one that fits its phase shift, marked as assumed. All five benchmarks agree with the balanced load flow. Entered zero-sequence impedances are used |
| F53 | Done: benchmark generators have realistic ratings, marked as estimates where no published value was confirmed. Machines more than 180 degrees apart at the end of the run count as out of step |
| F54 | Done: the 2002 method was wrong in four ways and gave 2 to 7 times too little energy in most cases. It now matches two published examples. Outside the range of either method a busbar gets a message and no energy |
| F55 | Done: each relay of a pair is read at the current it really measures, across transformers and with parallel supplies. A pair that cannot be judged does not pass and says why |
| F56 | PSS/E RAW: check the codes of the induction motor record; a motor at 0 % load is written as 100 %. CGMES import leaves out motor ratings |
| F57 | Done: both stability studies put the entered fault level of the grid behind a constant voltage. Without a fault level the grid stays stiff and a message says so |
| F58 | Done: motors count as shunts in the harmonic study |
| F59 | Done: a branch counts as overloaded from 100.05 %. Prices for solar are used; the LP refuses prices for storage, which it cannot dispatch |
| F60 | Done: a case saved from the arc-flash page is an arc-flash case and keeps the longest exposure time |
| F61 | Python tests sometimes print "Windows fatal exception 0xe0465043" although they pass. Find the cause |
| F62 | Done: generators have an optional MW limit. OPF, the security study, N-1 and PyPSA use it. Without one the MVA rating counts, as before |
| F63 | Done (API and MCP): the 2002 method takes the equipment type, and counts a system as grounded only when the network shows it |
| F64 | Done: busbars joined by closed bus switches share an entered clearing time. The longest one counts |
| F65 | Done: three-winding transformers keep their vector group in RAW and CGMES. A missing one is assumed, named and marked until confirmed |
| F66 | Translation of the remaining fixed English texts. Set aside for now, see [issue 26](https://github.com/The-Studio-of-Sadiq/VoltEngine/issues/26) |
| F67 | PSS/E RAW files older than revision 35: the generator and branch records have another layout, so ratings and impedances may be read one field too far. Test with a real old file |
| F68 | Optimal power flow of IEEE 39 is called optimal although the load flow after it finds no solution, so there is no dispatch. A message says so |
| F69 | IEEE 519 check: the fault current can include what motors feed in, which can choose a limit that is too generous |
| F70 | ANDES: a second external grid on another busbar gives no active power (a message names it), and a grid angle far from zero finds no solution |
| F71 | Coordination: two-phase faults behind a delta-star transformer, earth-fault relays and minimum faults are not checked. The file does not say whether one relay measures all parallel cables |
| F72 | Transformers have no field for the earthing impedance of the neutral, so a star winding with a neutral counts as solidly earthed. A one-phase fault with a YNynyn transformer stops without naming it |

### Results that changed with the release blockers

| Study | Before | Now |
|---|---|---|
| Arc flash, busbar SUB1_04 of the industrial plant | 13.7 cal/cm2 | 83.2 cal/cm2, from the relay settings |
| DC load flow of the industrial plant, transformer T1 | 2.18 MW | 8.47 MW, motors included |
| Reliability of the industrial plant, energy not supplied | 1.47 MWh a year | 3.36 MWh a year |
| OpenDSS, overloaded feeder, lowest voltage | 0.866 pu | 0.828 pu |
| Synchronous motors in the load flow | Held the voltage at 1.0 pu | Draw their entered power |
| Harmonics limits (IEEE 519) | Assumed 25 kA when no fault level was known | Asks for a three-phase short-circuit study first |

Choices made on the way, which the owner can change:

- A relay that does not trip gives 2 seconds, marked "assumed".
- The security study says "not secure" when it has to cut load or move generation after an outage. An outage that only cuts busbars off does not count.
- "Scale loads" also scales motors.
- Solar and storage cannot be raised above their present output in the security study and the optimal power flow.
- A generator without a damping value gets 1 per unit on its own rating.

### Results that changed with F50 to F54

| Study | Before | Now |
|---|---|---|
| Arc flash 2002, 480 V, 30 kA, 0.0167 s | 0.43 cal/cm2 | 0.97 cal/cm2 (published: 0.97) |
| Arc flash 2002, 4.16 kV, 24.7 kA, 0.77 s | 4.8 cal/cm2 | 28.7 cal/cm2 (published: about 29) |
| Arc flash 2018, 690 V, 20 kA, 0.2 s, typical values | 3.0 cal/cm2 | 8.6 cal/cm2, low-voltage working distance |
| Peak current, 0.4 kV grid of 20 MVA with a 0.5 MW motor | 80.1 kA | 81.8 kA |
| Two unlike generators on a grid busbar, initial current | 27.0 or 25.3 kA, by order | 26.2 kA |
| IEEE 14 in OpenDSS, largest voltage difference | 0.085 pu | 0.00015 pu |
| IEEE 9, 0.1 s fault | Unstable | Stable, 52 degrees |

The short-circuit and 2018 arc-flash results of the example projects did not change.

---

### Results that changed with F55 and F57 to F65

Load flow, short circuit, N-1 and the 2018 arc flash give the same results as before in the three example projects and the five benchmarks.

| Study | Network | Before | Now |
|---|---|---|---|
| Coordination | HV relay above an LV feeder relay, 33/11 kV | 5,269 A for both, too close | 1,756 / 5,269 A, selective |
| Coordination | Two parallel transformers, HV relay above LV incomer | selective | 1,596 / 4,789 A, margin 0.21 s, too close |
| Stability | 90 MW machine, 500 MVA grid, 0.2 s fault at the grid | 23° | 126° |
| Harmonics | Example plant, busbar M1_11 | THD 6.14 % | THD 4.55 % |
| Optimal power flow | IEEE 14 | 4,992 per hour, condensers give 88 MW | 7,824 per hour, condensers give 0 MW |
| Optimal power flow | IEEE 30 | 3,361 per hour | 3,736 per hour |
| Arc flash 2002 | Example plant, 11 kV busbar B1 | 19.4 cal/cm² | 25.2 cal/cm² (no earthed neutral at 11 kV) |

## Who does what

| Who | Work |
|---|---|
| Gemini 4 Hydrogen (Antigravity) | Writes most code from a written brief for each task |
| Claude | Writes the briefs, reviews and tests every change, keeps this plan current |
| A second AI vendor | Checks solver changes |
| Owner | Approves the E1 design and every merge, and may build any task directly |

Before starting a task, check for open pull requests, so the same work is not done twice.

## Not in this plan

- Copying the screens, text or files of ETAP, PowerFactory or PSS/E.
- New study types.
- Cable derating for grouping, soil or temperature. The model has no fields for it.
- Real manufacturer data and prices, tracked in issue 3.
- Signed installers and macOS or Linux builds, tracked in issue 2.

## Risks

| Risk | How it is handled |
|---|---|
| Fixing late lets problems spread | A1 comes first, so a shared fault is fixed in one place; rule 6 stops known faults being copied |
| Wrong numbers are trusted because the app looks professional | No release before F1 to F7 and F13 to F18; calculated values are tested against hand calculations |
| Pull requests pile up and conflict | One task per pull request; merge each before starting work that needs it |
| Impossible values are entered | Limits and cross-checks run before saving |
| Part E breaks old files | The design is approved first; conversion is tested on every example and benchmark |

## Appendix: starting point

Editable settings before this work began, measured in the code at 8bf0ab5. Name, ID, connections, layout and reliability are not counted.

| Equipment | Editable | Main gaps | Task |
|---|---|---|---|
| Two-winding transformer | 3 of 18 | Voltages, tap changer, vector group, losses, zero sequence | Built |
| Cable or line | 4 of 11 | Capacitance, zero sequence, parallel circuits, end temperature | Built |
| Breaker or switch | 6 of 6 | Editor, checks and catalogue | Built (A2) |
| Generator | 6 of 23 | Reactive limits, slack, reactances, time constants | A3 |
| External grid | 3 of 8 | Minimum fault level, zero sequence, angle | A4 |
| Motor | 8 of 13 | Voltage, poles, reactances | A4 |
| Load | 10 of 13 | Scaling, kind, connection | A4 |
| Solar PV | 3 of 6 | Kind, fault contribution, scaling | A5 |
| Storage, shunt, bus | 6 of 10 | Ratings, bus kind, area | A5 |
| Three-winding transformer | 14 of 29 | Tap changer, vector group, losses, zero sequence | A6 |
| **All** | **63 of 137** | | |

Completed first, in pull requests 6 and 7: generators placed in the app no longer break short-circuit studies; missing duty numbers are never shown as "ok"; mismatched vector group and phase shift are reported; exceeded reactive limits are reported; breaker overload is checked; missing three-winding earth-fault data is reported; the OpenDSS neutral tap is fixed.
