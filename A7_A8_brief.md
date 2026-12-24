# Brief: A7 Data Page (every setting, multi-edit) + A8 Paste from Excel

## Context

Repo: `C:\Users\rashe\Documents\voltengine`
Branch: `feat/load-editor` (untracked A5/A6 work is present but not yet committed; do NOT touch it).
Plan: `docs/design/engineering-depth-plan.md` — Part A tasks A7 and A8.

A7 depends on A2–A6 (all built). A8 depends on A7. One task per pull request; build A7 first, then A8 on top.

## What already exists (do not rewrite unless needed)

- `apps/web/src/model/fields.ts`: field lists for every equipment kind:
  - `BUS_FIELDS` (line 1596), `EXTERNAL_GRID_FIELDS` (check exists), `TRANSFORMER_FIELDS` (line 69), `TRANSFORMER3W_FIELDS` (line 297), `PV_FIELDS` (line 1365), `STORAGE_FIELDS` (line 1461), `SHUNT_FIELDS` (line 1534), `MOTOR_FIELDS`, `LINE_FIELDS`, `LOAD_FIELDS`, `GENERATOR_FIELDS`, `SWITCH_FIELDS`.
  - `FieldDef`: `{ key, label, unit?, tab, kind: "number"|"integer"|"text"|"bus"|"choice"|"flag", options?, min?, max?, optional?, fallback?, help, usedIn, quick? }`.
- `apps/web/src/model/draft.ts`: `readField`, `buildDraft`, `parseValue`, `draftAsItem`, `draftPatch`, `previewRows`, `applyMapped`. Reuse these.
- `apps/web/src/model/voltgrid.ts`: generated TS types for VoltGrid (`Bus`, `ExternalGrid`, `Transformer2W`, `Transformer3W`, `Motor`, `Line`, `Load`, `StaticGenerator`, `Generator`, `Storage`, `Shunt`, `Switch`).
- `apps/web/src/app/helpers.tsx`:
  - `records(grid, kind)` (line 105) — returns the array for each kind.
  - `elementName(element)` (line 122).
  - `specsFor(kind, element)` (line 130) — builds PropertySpec from field lists.
  - `updateProperty(grid, kind, id, field, rawValue)` (line 184) — the long switch to replace.
  - `patchItem(items, id, patch)` (line 180).
- `apps/web/src/shell/DataSheet.tsx` (48 lines) — current data sheet with hardcoded `SHEETS` columns per kind, number-only inputs, no column chooser, no sort/filter, no multi-select.
- `apps/web/src/app/controller.tsx` — `useApp()` hook returns `{ grid, updateGrid, select, selectedId, ... }`.
- Existing editor components under `apps/web/src/shell/editor/` (EditorDialog, FieldInput, CataloguePicker) — patterns to follow for cells.

## A7: Data page — every setting, multi-edit

**Goal:** Replace the hardcoded DataSheet with one that builds columns from field lists, supports all field kinds (text, choice, flag, number), column chooser, sort/filter, multi-row single-value edit (one undo step), virtual rendering for 1000 rows, and tables for every equipment kind including external grids, 3W transformers, storage, shunts.

### Build steps

1. **Field-list-driven columns.** For each equipment kind, build table columns from its `FieldDef[]` list. Include `name` + `id` + all non-reliability fields. Reliability fields can be a separate optional column group or omitted from the main grid (flag them as "in editor only"). Add tables for: external grids, transformer3w, storage, shunt (in addition to existing bus, transformer, line, load, motor, pv, generator, switch).

2. **Cell types.** Render each cell according to `def.kind`:
   - `number`/`integer`: numeric input (step any).
   - `text`: text input.
   - `choice`: select with `def.options`.
   - `flag`: yes/no select.
   - `bus`: select of bus IDs (read from grid).

3. **Column chooser.** A toggle (checkbox list) to show/hide columns per table. Persist choices in localStorage.

4. **Sort and filter.** Click a column header to sort (toggle asc/desc). A filter input per table that filters rows by name or any visible column value.

5. **Multi-row select + set one value.** Click rows to select (Ctrl/Cmd for multiple). A "Set value for selected" control: pick a field, enter a value, apply to all selected rows as ONE undo step (single `updateGrid` call with one patch per row). Undo restores all.

6. **Replace `updateProperty` switch.** Refactor `updateProperty` in `apps/web/src/app/helpers.tsx` so it uses field lists generically instead of the per-kind switch. Keep `transformer`/`transformer3w` special-casing only where genuinely needed (vector_group → shift derivation, load p/q phase totals). The generic path:
   - Find field def by key for the kind.
   - Parse raw value via `parseValue(def, rawValue)`.
   - Validate via `fieldError(def, parsed)` → refuse if invalid.
   - Apply patch via `patchItem`.
   - For `vector_group`, derive shifts from `clockShift`/`clockShift3W`.
   - For load `p_a_mw`/`q_a_mvar` etc., keep the total/phase agreement rule.
   - Return `grid` unchanged on invalid input (caller can detect "refused").

7. **Virtual rendering.** Only render visible rows (windowed list) so 1000-row tables stay fast. Use a fixed row height and translate the visible slice.

**Definition of done (A7):**
- All equipment kinds have a table in the data sheet.
- Columns built from field lists; column chooser works.
- Text/choice/flag/number cells render and save correctly.
- Sort and filter work on each table.
- Setting one value on five selected loads is one undo step (Ctrl+Z restores all five).
- An invalid value (e.g., negative impedance) is refused and the field is named in an error message.
- `updateProperty` refactored to use field lists generically; existing transformer/transformer3w tests still pass.
- 1000-row table renders without lag (virtualized).

### A7 tests to add

- `apps/web/src/model/dataSheet.test.ts` (vitest):
  - one value set on five loads, undone in one step restores all five.
  - an invalid value on a field is refused and names the field.
  - sort/filter change the visible rows.
  - column chooser hides/shows a column.

## A8: Data page — paste from Excel

**Goal:** Paste a copied block of cells into the data sheet at the selected cell, with a preview dialog (old value → new value, bad cells with reasons), decimal/thousands separator handling, new-row creation from extra rows, and one undo step for the whole paste.

### Build steps

1. **Paste trigger.** `Ctrl+V` (or a Paste button) when a cell is selected in the data sheet. Read `navigator.clipboard.readText()` to get tab/newline-separated text.

2. **Parse block.** Split into rows (newlines) and cells (tabs). Map to grid coordinates starting at the selected cell (row index + column index within the current table).

3. **Preview dialog.** Before writing anything, show:
   - For each cell: old value, new value, field kind/label.
   - Bad cells with a reason (non-numeric for a number field, out of range, unknown choice, invalid bus ref, etc.).
   - Nothing is written until the user confirms.

4. **Number parsing.** Accept `.` decimal and `,`/` ` thousands separators. When a number is ambiguous (e.g. "1.234" could be 1.234 or 1,234 depending on locale), show an "ask" prompt in the preview instead of guessing.

5. **Extra rows.** Rows below the last existing row offer to create new equipment — only when every required value for that kind is present (name, bus, and at least the required numeric fields per field list `optional: false`).

6. **One undo step.** The whole paste (including any created rows) is a single `updateGrid` call; Ctrl+Z undoes it all.

**Definition of done (A8):**
- Paste reads clipboard and shows a preview dialog.
- Preview shows old → new per cell and flags bad cells with reasons.
- Confirmed paste writes all good cells in one undo step.
- Decimal and thousands separators handled; ambiguous numbers prompt.
- Extra rows create new equipment only when all required values present.
- A paste with one bad cell writes nothing until the cell is fixed or skipped.

### A8 tests to add

- `apps/web/src/model/dataSheetPaste.test.ts` (vitest):
  - 3×4 paste applied and undone (Ctrl+Z restores).
  - Paste with one bad cell writes nothing until fixed or skipped.

## Constraints

- Do NOT modify A5/A6 untracked files.
- Do NOT change the visual style (Figma design; keep existing CSS classes like `.data-wrap`, `.sheet-tabs`, `.sheet-input`).
- Follow existing code style (no comments unless asked — per Kilo instructions, do NOT add comments).
- TypeScript strict; `npm run lint` (tsc) must pass.
- Vitest tests must pass; add tests for new behavior.
- Each task = one PR. Build A7, get it green, then build A8 on top.

## Commands

- Lint/typecheck: `cd apps/web && npm run lint` (tsc)
- Unit tests: `cd apps/web && npm test -- --run`
- Build: `cd apps/web && npm run build`
- Core tests (if helpers change affects Python? No — helpers.tsx is web-only; no Python change needed).

## Deliverable

Write code (no commit — the lead commits). Return:
1. List of files created/modified.
2. Summary of what was built.
3. Any open questions or deviations from the plan.
