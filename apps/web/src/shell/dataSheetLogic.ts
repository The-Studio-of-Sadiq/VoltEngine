import { elementName, records, updateProperty, type Element } from "../app/helpers";
import { readField } from "../model/draft";
import {
  BUS_FIELDS,
  EXTERNAL_GRID_FIELDS,
  fieldError,
  GENERATOR_FIELDS,
  LINE_FIELDS,
  LOAD_FIELDS,
  MOTOR_FIELDS,
  PV_FIELDS,
  SHUNT_FIELDS,
  STORAGE_FIELDS,
  SWITCH_FIELDS,
  TRANSFORMER3W_FIELDS,
  TRANSFORMER_FIELDS,
  type FieldDef,
} from "../model/fields";
import type { ElementKind, Grid } from "../model/flow";
import type { Bus } from "../model/voltgrid";

export type SheetId = ElementKind | "dc";

export type SheetConfig = {
  kind: ElementKind;
  title: string;
  fields: FieldDef[];
};

export const SHEET_CONFIGS: SheetConfig[] = [
  { kind: "bus", title: "Busbars", fields: BUS_FIELDS },
  { kind: "external_grid", title: "External grids", fields: EXTERNAL_GRID_FIELDS },
  { kind: "transformer", title: "Transformers", fields: TRANSFORMER_FIELDS },
  { kind: "transformer3w", title: "Three-winding transformers", fields: TRANSFORMER3W_FIELDS },
  { kind: "line", title: "Cables and lines", fields: LINE_FIELDS },
  { kind: "load", title: "Loads", fields: LOAD_FIELDS },
  { kind: "motor", title: "Motors", fields: MOTOR_FIELDS },
  { kind: "pv", title: "Solar PV", fields: PV_FIELDS },
  { kind: "generator", title: "Generators", fields: GENERATOR_FIELDS },
  { kind: "storage", title: "Battery BESS", fields: STORAGE_FIELDS },
  { kind: "shunt", title: "Capacitor banks", fields: SHUNT_FIELDS },
  { kind: "switch", title: "Breakers", fields: SWITCH_FIELDS },
];

export const FIELDS_BY_KIND: Record<ElementKind, FieldDef[]> = {
  bus: BUS_FIELDS,
  external_grid: EXTERNAL_GRID_FIELDS,
  transformer: TRANSFORMER_FIELDS,
  transformer3w: TRANSFORMER3W_FIELDS,
  motor: MOTOR_FIELDS,
  line: LINE_FIELDS,
  load: LOAD_FIELDS,
  pv: PV_FIELDS,
  generator: GENERATOR_FIELDS,
  storage: STORAGE_FIELDS,
  shunt: SHUNT_FIELDS,
  switch: SWITCH_FIELDS,
};

const COLUMN_LABEL_OVERRIDES: Partial<Record<ElementKind, Record<string, string>>> = {
  bus: { vn_kv: "Voltage, kV" },
  transformer: {
    sn_mva: "Rating, MVA",
    vn_hv_kv: "HV, kV",
    vn_lv_kv: "LV, kV",
    vk_percent: "Impedance, %",
    vkr_percent: "Resistance, %",
    tap_pos: "Tap position",
  },
  line: {
    length_km: "Length, km",
    r_ohm_per_km: "R, Ω/km",
    x_ohm_per_km: "X, Ω/km",
    max_i_ka: "Rated current, kA",
  },
  load: { p_mw: "Active, MW", q_mvar: "Reactive, Mvar" },
  motor: {
    pn_mech_mw: "Mechanical, MW",
    cos_phi: "Power factor",
    efficiency_percent: "Efficiency, %",
  },
  pv: { p_mw: "Active, MW", q_mvar: "Reactive, Mvar", sn_mva: "Rating, MVA" },
  generator: {
    p_mw: "Active, MW",
    sn_mva: "Rating, MVA",
    vm_pu: "Voltage, pu",
    cos_phi: "Power factor",
    xdss_pu: "X″d, pu",
  },
  switch: {
    rated_current_a: "Rated current, A",
    rated_breaking_ka: "Breaking, kA",
    rated_making_ka: "Making, kA",
  },
};

const DEFAULT_COLUMNS_BY_KIND: Partial<Record<ElementKind, string[]>> = {
  bus: ["vn_kv"],
  transformer: ["sn_mva", "vn_hv_kv", "vn_lv_kv", "vk_percent", "vkr_percent", "tap_pos"],
  line: ["length_km", "r_ohm_per_km", "x_ohm_per_km", "max_i_ka"],
  load: ["p_mw", "q_mvar"],
  motor: ["pn_mech_mw", "cos_phi", "efficiency_percent"],
  pv: ["p_mw", "q_mvar", "sn_mva"],
  generator: ["p_mw", "sn_mva", "vm_pu", "cos_phi", "xdss_pu"],
  switch: ["rated_current_a", "rated_breaking_ka", "rated_making_ka"],
};

export const AMBIGUOUS_NUMBER_ERROR = "Ambiguous number: use 1234 or 1.234";

const textCollator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

export function columnLabel(kind: ElementKind, def: FieldDef): string {
  const override = COLUMN_LABEL_OVERRIDES[kind]?.[def.key];
  if (override) return override;
  return def.unit ? `${def.label}, ${def.unit}` : def.label;
}

export function defaultColumnKeys(kind: ElementKind): Set<string> {
  const legacy = DEFAULT_COLUMNS_BY_KIND[kind];
  if (legacy) return new Set(["name", ...legacy]);
  return new Set(FIELDS_BY_KIND[kind].filter((d) => d.quick).map((d) => d.key));
}

export function visibleColumns(kind: ElementKind, visibleKeys: ReadonlySet<string>): FieldDef[] {
  const defs = FIELDS_BY_KIND[kind];
  const nameDef = defs.find((d) => d.key === "name");
  const rest = defs.filter((d) => d.key !== "name" && visibleKeys.has(d.key));
  return nameDef ? [nameDef, ...rest] : rest;
}

export function exactInputValue(value: unknown): string {
  return value == null ? "" : String(value);
}

export function formatCellDisplay(def: FieldDef, value: unknown, buses: readonly Bus[]): string {
  if (value == null || value === "") return "—";
  if (def.kind === "flag") {
    return value ? (def.flagLabels?.[0] ?? "Yes") : (def.flagLabels?.[1] ?? "No");
  }
  if (def.kind === "choice") {
    const found = def.options?.find(([id]) => id === value);
    return found ? found[1] : String(value);
  }
  if (def.kind === "bus") {
    const bus = buses.find((b) => b.id === value);
    return bus ? (bus.name || bus.id) : String(value);
  }
  return String(value);
}

export type NumberParseResult =
  | { ok: true; value: number | null }
  | { ok: false; error: string };

export function parseNumberInput(raw: string): NumberParseResult {
  const trimmed = raw.trim();
  if (trimmed === "") return { ok: true, value: null };

  const hasComma = trimmed.includes(",");
  const hasDot = trimmed.includes(".");

  if (hasComma && hasDot) {
    // Valid US grouping with decimal dot: e.g. 1,234.5 or -1,234,567.89
    if (/^[+-]?\d{1,3}(,\d{3})+\.\d+([eE][+-]?\d+)?$/.test(trimmed)) {
      const num = Number(trimmed.replace(/,/g, ""));
      return Number.isFinite(num) ? { ok: true, value: num } : { ok: false, error: "Not a number" };
    }
    // Ambiguous EU/mixed grouping: e.g. 1.234,5
    if (
      /^[+-]?\d{1,3}(\.\d{3})+,\d+([eE][+-]?\d+)?$/.test(trimmed) ||
      (/^[+-]?[\d.,]+([eE][+-]?\d+)?$/.test(trimmed) && trimmed.lastIndexOf(",") > trimmed.lastIndexOf("."))
    ) {
      return { ok: false, error: AMBIGUOUS_NUMBER_ERROR };
    }
    return { ok: false, error: "Not a number" };
  }

  if (hasComma) {
    // Multiple comma-separated 3-digit groups (e.g. 1,234,567) is unambiguously thousands grouping
    if (/^[+-]?\d{1,3}(,\d{3}){2,}$/.test(trimmed)) {
      const num = Number(trimmed.replace(/,/g, ""));
      return Number.isFinite(num) ? { ok: true, value: num } : { ok: false, error: "Not a number" };
    }
    // Single comma with digits (e.g. 1,234 or 1,5) is ambiguous between thousands and decimal comma
    if (/^[+-]?\d+,\d+$/.test(trimmed)) {
      return { ok: false, error: AMBIGUOUS_NUMBER_ERROR };
    }
    return { ok: false, error: "Not a number" };
  }

  const num = Number(trimmed);
  return Number.isFinite(num) ? { ok: true, value: num } : { ok: false, error: "Not a number" };
}

export type CellParseResult =
  | { ok: true; value: unknown; rawForUpdate: string }
  | { ok: false; error: string };

function allowsEmpty(def: FieldDef): boolean {
  if (def.optional) return true;
  if (def.kind === "choice" && def.options?.some(([id]) => id === "")) return true;
  return false;
}

export function parseCellInput(def: FieldDef, raw: string, buses: readonly Bus[]): CellParseResult {
  const trimmed = raw.trim();

  if (trimmed === "") {
    if (!allowsEmpty(def)) {
      return { ok: false, error: fieldError(def, null) ?? "Required field cannot be empty." };
    }
    if (def.kind === "number" || def.kind === "integer") {
      return { ok: true, value: null, rawForUpdate: "" };
    }
    if (def.kind === "flag") {
      return { ok: true, value: null, rawForUpdate: "" };
    }
    return { ok: true, value: "", rawForUpdate: "" };
  }

  if (def.kind === "number" || def.kind === "integer") {
    const parsed = parseNumberInput(trimmed);
    if (!parsed.ok) return parsed;
    const err = fieldError(def, parsed.value);
    if (err) return { ok: false, error: err };
    return { ok: true, value: parsed.value, rawForUpdate: parsed.value === null ? "" : String(parsed.value) };
  }

  if (def.kind === "flag") {
    const lower = trimmed.toLowerCase();
    if (lower === "yes" || lower === "true" || lower === "1") {
      return { ok: true, value: true, rawForUpdate: "true" };
    }
    if (lower === "no" || lower === "false" || lower === "0") {
      return { ok: true, value: false, rawForUpdate: "false" };
    }
    return { ok: false, error: "Use Yes, No, true, false, 1, or 0." };
  }

  if (def.kind === "choice") {
    const lower = trimmed.toLowerCase();
    const matched = def.options?.find(
      ([id, label]) => id.toLowerCase() === lower || label.toLowerCase() === lower,
    );
    if (matched) {
      return { ok: true, value: matched[0], rawForUpdate: matched[0] };
    }
    if (def.open) {
      return { ok: true, value: trimmed, rawForUpdate: trimmed };
    }
    return { ok: false, error: "Unknown choice." };
  }

  if (def.kind === "bus") {
    const lower = trimmed.toLowerCase();
    const matched =
      buses.find((b) => b.id === trimmed) ??
      buses.find((b) => b.id.toLowerCase() === lower) ??
      buses.find((b) => b.name === trimmed) ??
      buses.find((b) => (b.name ?? "").toLowerCase() === lower);
    if (!matched) {
      return { ok: false, error: "Unknown busbar." };
    }
    return { ok: true, value: matched.id, rawForUpdate: matched.id };
  }

  // text
  const err = fieldError(def, raw);
  if (err) return { ok: false, error: err };
  return { ok: true, value: raw, rawForUpdate: raw };
}

function isEmptySortValue(value: unknown): boolean {
  return value === undefined || value === null || (typeof value === "string" && value.trim() === "");
}

export function filterRows(
  rows: readonly Element[],
  filterText: string,
  cols: readonly FieldDef[],
  buses: readonly Bus[],
): Element[] {
  const query = filterText.trim().toLowerCase();
  if (!query) return [...rows];
  return rows.filter((row) => {
    const parts = [elementName(row), row.id];
    for (const col of cols) {
      const val = readField(row, col);
      parts.push(exactInputValue(val));
      parts.push(formatCellDisplay(col, val, buses));
    }
    return parts.join(" ").toLowerCase().includes(query);
  });
}

export function sortRows(
  rows: readonly Element[],
  sortKey: string | null,
  sortDir: "asc" | "desc",
  defs: readonly FieldDef[],
  buses: readonly Bus[],
): Element[] {
  const list = [...rows];
  if (!sortKey) return list;

  const dir = sortDir === "asc" ? 1 : -1;
  const def = defs.find((d) => d.key === sortKey);

  list.sort((a, b) => {
    if (sortKey === "id") {
      return dir * textCollator.compare(a.id, b.id);
    }

    const va = def ? readField(a, def) : (a as unknown as Record<string, unknown>)[sortKey];
    const vb = def ? readField(b, def) : (b as unknown as Record<string, unknown>)[sortKey];

    if (def?.kind === "number" || def?.kind === "integer") {
      const na = isEmptySortValue(va) ? NaN : Number(va);
      const nb = isEmptySortValue(vb) ? NaN : Number(vb);
      const emptyA = !Number.isFinite(na);
      const emptyB = !Number.isFinite(nb);
      if (emptyA && emptyB) return 0;
      if (emptyA) return 1;
      if (emptyB) return -1;
      return dir * (na - nb);
    }

    if (def?.kind === "flag") {
      const ba = va == null ? (def.fallback === true ? 1 : 0) : (va ? 1 : 0);
      const bb = vb == null ? (def.fallback === true ? 1 : 0) : (vb ? 1 : 0);
      return dir * (ba - bb);
    }

    const sa = def
      ? (def.kind === "bus" || def.kind === "choice" ? formatCellDisplay(def, va, buses) : exactInputValue(va))
      : exactInputValue(va);
    const sb = def
      ? (def.kind === "bus" || def.kind === "choice" ? formatCellDisplay(def, vb, buses) : exactInputValue(vb))
      : exactInputValue(vb);

    const emptyA = isEmptySortValue(va) || sa === "—";
    const emptyB = isEmptySortValue(vb) || sb === "—";
    if (emptyA && emptyB) return 0;
    if (emptyA) return 1;
    if (emptyB) return -1;

    return dir * textCollator.compare(sa, sb);
  });

  return list;
}

export function isSameFieldValue(def: FieldDef, currentRaw: unknown, nextVal: unknown): boolean {
  if (def.kind === "flag") {
    const effective = currentRaw == null ? def.fallback === true : Boolean(currentRaw);
    return effective === nextVal;
  }
  if ((currentRaw === undefined || currentRaw === null || currentRaw === "") && (nextVal === null || nextVal === "")) {
    return true;
  }
  if (typeof currentRaw === "number" && typeof nextVal === "number") {
    return currentRaw === nextVal;
  }
  return currentRaw === nextVal;
}

export type BulkEditResult = {
  grid: Grid;
  error: string | null;
};

export function applyBulkEdit(
  grid: Grid,
  kind: ElementKind,
  ids: ReadonlySet<string>,
  def: FieldDef,
  rawValue: string,
): BulkEditResult {
  if (ids.size === 0) return { grid, error: null };
  const buses = grid.buses ?? [];
  const allItems = records(grid, kind);
  const targets = allItems.filter((item) => ids.has(item.id));
  if (targets.length === 0) return { grid, error: null };

  const parsed = parseCellInput(def, rawValue, buses);
  if (!parsed.ok) {
    return { grid, error: `${elementName(targets[0])}: ${parsed.error}` };
  }

  let nextGrid = grid;
  for (const target of targets) {
    const currentVal = readField(target, def);
    if (isSameFieldValue(def, currentVal, parsed.value)) {
      continue;
    }
    const trial = updateProperty(nextGrid, kind, target.id, def.key, parsed.rawForUpdate);
    if (trial === nextGrid) {
      const reason = fieldError(def, parsed.value) ?? "conflicts with this equipment's other settings";
      return { grid, error: `${elementName(target)}: ${reason}` };
    }
    nextGrid = trial;
  }

  return { grid: nextGrid, error: null };
}

export type PasteCell = {
  rowId: string;
  rowName: string;
  key: string;
  fieldLabel: string;
  oldDisplay: string;
  newDisplay: string;
  rawForUpdate: string;
  unchanged: boolean;
  error?: string;
};

export type PasteRow = {
  rowIndex: number;
  rowId: string;
  rowName: string;
  cells: PasteCell[];
};

export type PastePreview = {
  rows: PasteRow[];
  badCount: number;
  extraRows: number;
  skippedHeader: boolean;
};

export function isTabularPaste(text: string): boolean {
  const stripped = text.replace(/\r?\n$/, "");
  return stripped.includes("\t") || stripped.includes("\n") || stripped.includes("\r");
}

export function parseClipboardTable(text: string): string[][] {
  const normalized = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n").replace(/\n$/, "");
  if (normalized === "") return [];
  return normalized.split("\n").map((line) => line.split("\t"));
}

export function isHeaderRow(
  firstLine: readonly string[],
  startCol: number,
  cols: readonly FieldDef[],
  kind: ElementKind,
): boolean {
  let nonEmpty = 0;
  let matches = 0;
  for (let j = 0; j < firstLine.length; j += 1) {
    const colIdx = startCol + j;
    if (colIdx >= cols.length) break;
    const cell = firstLine[j].trim();
    if (cell === "") continue;
    nonEmpty += 1;
    const col = cols[colIdx];
    const lower = cell.toLowerCase();
    if (
      lower === columnLabel(kind, col).toLowerCase() ||
      lower === col.label.toLowerCase() ||
      lower === col.key.toLowerCase()
    ) {
      matches += 1;
    }
  }
  return nonEmpty > 0 && matches * 2 >= nonEmpty;
}

export function buildPastePreview(
  grid: Grid,
  kind: ElementKind,
  text: string,
  sortedRows: readonly Element[],
  editableCols: readonly FieldDef[],
  startRow: number,
  startCol: number,
): PastePreview {
  const lines = parseClipboardTable(text);
  if (lines.length === 0) {
    return { rows: [], badCount: 0, extraRows: 0, skippedHeader: false };
  }

  const skippedHeader = isHeaderRow(lines[0], startCol, editableCols, kind);
  const dataLines = skippedHeader ? lines.slice(1) : lines;
  if (dataLines.length === 0) {
    return { rows: [], badCount: 0, extraRows: 0, skippedHeader };
  }

  const buses = grid.buses ?? [];
  const previewRows: PasteRow[] = [];
  let badCount = 0;
  let extraRows = 0;
  let trialGrid = grid;

  for (let i = 0; i < dataLines.length; i += 1) {
    const rowIndex = startRow + i;
    const targetRow = sortedRows[rowIndex];
    if (!targetRow) {
      extraRows += 1;
      continue;
    }

    const rowCells: PasteCell[] = [];
    const lineCells = dataLines[i];
    const rowName = elementName(targetRow);

    for (let j = 0; j < lineCells.length; j += 1) {
      const colIndex = startCol + j;
      if (colIndex >= editableCols.length) break;
      const col = editableCols[colIndex];
      const raw = lineCells[j];
      const fieldLabel = columnLabel(kind, col);

      const currentItem = records(trialGrid, kind).find((item) => item.id === targetRow.id) ?? targetRow;
      const oldVal = readField(currentItem, col);
      const oldDisplay = formatCellDisplay(col, oldVal, buses);

      const parsed = parseCellInput(col, raw, buses);
      if (!parsed.ok) {
        badCount += 1;
        rowCells.push({
          rowId: targetRow.id,
          rowName,
          key: col.key,
          fieldLabel,
          oldDisplay,
          newDisplay: raw.trim() === "" ? "—" : raw,
          rawForUpdate: "",
          unchanged: false,
          error: parsed.error,
        });
        continue;
      }

      const newDisplay = formatCellDisplay(col, parsed.value, buses);
      if (isSameFieldValue(col, oldVal, parsed.value)) {
        rowCells.push({
          rowId: targetRow.id,
          rowName,
          key: col.key,
          fieldLabel,
          oldDisplay,
          newDisplay,
          rawForUpdate: parsed.rawForUpdate,
          unchanged: true,
        });
        continue;
      }

      const nextTrial = updateProperty(trialGrid, kind, targetRow.id, col.key, parsed.rawForUpdate);
      if (nextTrial === trialGrid) {
        badCount += 1;
        rowCells.push({
          rowId: targetRow.id,
          rowName,
          key: col.key,
          fieldLabel,
          oldDisplay,
          newDisplay,
          rawForUpdate: parsed.rawForUpdate,
          unchanged: false,
          error: "Conflicts with this equipment's other settings.",
        });
        continue;
      }

      trialGrid = nextTrial;
      rowCells.push({
        rowId: targetRow.id,
        rowName,
        key: col.key,
        fieldLabel,
        oldDisplay,
        newDisplay,
        rawForUpdate: parsed.rawForUpdate,
        unchanged: false,
      });
    }

    if (rowCells.length > 0) {
      previewRows.push({
        rowIndex,
        rowId: targetRow.id,
        rowName,
        cells: rowCells,
      });
    }
  }

  return { rows: previewRows, badCount, extraRows, skippedHeader };
}

export function applyPastePreview(
  grid: Grid,
  kind: ElementKind,
  preview: PastePreview,
  skipBad: boolean,
): Grid {
  if (!skipBad && preview.badCount > 0) return grid;
  let next = grid;
  for (const row of preview.rows) {
    for (const cell of row.cells) {
      if (cell.error || cell.unchanged) continue;
      const trial = updateProperty(next, kind, cell.rowId, cell.key, cell.rawForUpdate);
      if (trial !== next) next = trial;
    }
  }
  return next;
}
