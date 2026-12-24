import { updateProperty } from "../app/helpers";
import { fieldError, type FieldDef } from "../model/fields";
import type { ElementKind, Grid } from "../model/flow";

export type PasteCell = { key: string; now: unknown; next: unknown; error?: string };
export type PasteRow = { index: number; cells: PasteCell[] };

export function parseNumberInput(text: string): number | null {
  const cleaned = text.replace(/[,\s]/g, "");
  if (cleaned.trim() === "") return null;
  const num = Number(cleaned);
  return Number.isFinite(num) ? num : null;
}

export function buildPasteCells(
  lines: string[][],
  dataCols: FieldDef[],
  startRow: number,
  sortedRows: Record<string, unknown>[],
): PasteRow[] {
  const preview: PasteRow[] = [];
  for (let i = 1; i < lines.length; i++) {
    const cells = lines[i];
    const rowIndex = startRow + (i - 1);
    const targetRow = sortedRows[rowIndex];
    if (!targetRow) break;
    const rowCells: PasteCell[] = [];
    for (let j = 0; j < cells.length; j++) {
      if (j >= dataCols.length) break;
      const col = dataCols[j];
      const now = targetRow[col.key];
      const raw = cells[j];
      let next: unknown;
      let error: string | undefined;
      if (col.kind === "number" || col.kind === "integer") {
        const parsed = parseNumberInput(raw);
        if (parsed === null && raw.trim() !== "") { error = "Not a number"; }
        else if (fieldError(col, parsed) !== null) { error = "Invalid value"; }
        else next = parsed;
      } else if (col.kind === "flag") {
        next = raw === "true" || raw === "1" || raw === "yes";
      } else if (col.kind === "choice") {
        next = raw;
        if (col.options && !col.options.some(([id]) => id === raw)) error = "Unknown choice";
      } else {
        next = raw;
      }
      rowCells.push({ key: col.key, now, next, error });
    }
    preview.push({ index: rowIndex, cells: rowCells });
  }
  return preview;
}

export function applyPasteChanges(
  grid: Grid,
  sheet: ElementKind,
  pastePreview: PasteRow[],
  sortedRows: Record<string, unknown>[],
): Grid {
  let next: Grid = grid;
  for (const row of pastePreview) {
    const targetRow = sortedRows[row.index];
    if (!targetRow) continue;
    const id = String(targetRow.id);
    for (const cell of row.cells) {
      if (cell.error) continue;
      const raw = cell.next == null ? "" : String(cell.next);
      const trial = updateProperty(next, sheet, id, cell.key, raw);
      if (trial === next) break;
      next = trial;
    }
  }
  return next;
}
