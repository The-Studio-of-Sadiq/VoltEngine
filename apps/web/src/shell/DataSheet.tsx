import { useCallback, useMemo, useRef, useState } from "react";
import { useApp } from "../app/controller";
import { updateProperty } from "../app/helpers";
import { fieldError, type FieldDef, BUS_FIELDS, EXTERNAL_GRID_FIELDS, GENERATOR_FIELDS, LINE_FIELDS, LOAD_FIELDS, MOTOR_FIELDS, PV_FIELDS, SHUNT_FIELDS, STORAGE_FIELDS, SWITCH_FIELDS, TRANSFORMER_FIELDS, TRANSFORMER3W_FIELDS } from "../model/fields";
import type { ElementKind, Grid } from "../model/flow";

const ROW_HEIGHT = 30;
const VISIBLE_PAD = 4;

const FIELDS_BY_KIND: Record<ElementKind, FieldDef[]> = {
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

const COLLECTION_BY_KIND: Record<ElementKind, keyof Grid> = {
  bus: "buses",
  external_grid: "external_grids",
  transformer: "transformers",
  transformer3w: "transformers3w",
  motor: "motors",
  line: "lines",
  load: "loads",
  pv: "static_generators",
  generator: "generators",
  storage: "storages",
  shunt: "shunts",
  switch: "switches",
};

const SHEET_LABELS: Record<ElementKind, string> = {
  bus: "Busbars",
  external_grid: "External Grids",
  transformer: "Transformers",
  transformer3w: "Three-Winding Transformers",
  motor: "Motors",
  line: "Cables and Lines",
  load: "Loads",
  pv: "Solar PV",
  generator: "Generators",
  storage: "Battery BESS",
  shunt: "Capacitor Banks",
  switch: "Breakers and Switches",
};

type PasteCell = { key: string; now: unknown; next: unknown; error?: string };
type PasteRow = { index: number; cells: PasteCell[] };

function parseNumberInput(text: string): number | null {
  const cleaned = text.replace(/[,\s]/g, "");
  if (cleaned.trim() === "") return null;
  const num = Number(cleaned);
  return Number.isFinite(num) ? num : null;
}

export function DataSheet() {
  const { grid, updateGrid } = useApp();
  const [sheet, setSheet] = useState<ElementKind>("load");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [filterText, setFilterText] = useState("");
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [bulkField, setBulkField] = useState<string | null>(null);
  const [bulkValue, setBulkValue] = useState("");
  const [pastePreview, setPastePreview] = useState<PasteRow[] | null>(null);
  const [visibleCols, setVisibleCols] = useState<Record<string, Set<string>>>({});
  const [showColumnChooser, setShowColumnChooser] = useState(false);
  const [scrollTop, setScrollTop] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);

  const defs = FIELDS_BY_KIND[sheet];
  const collection = COLLECTION_BY_KIND[sheet];
  const rows: Record<string, unknown>[] = (grid[collection] as unknown[] ?? []) as Record<string, unknown>[];

  const defaultVisible = useMemo(() => new Set(defs.filter((d) => d.quick).map((d) => d.key)), [defs]);
  const stored = visibleCols[sheet] ?? defaultVisible;
  const cols = useMemo(() => defs.filter((d) => d.key === "name" || stored.has(d.key)), [defs, stored]);

  const sortedRows = useMemo(() => {
    let list = [...rows];
    if (filterText) {
      const f = filterText.toLowerCase();
      list = list.filter((r) => {
        const text = [r.name, String(r.id), ...cols.map((c) => String(r[c.key] ?? ""))].join(" ").toLowerCase();
        return text.includes(f);
      });
    }
    if (sortKey) {
      list.sort((a, b) => {
        const cmp = String(a[sortKey] ?? "").localeCompare(String(b[sortKey] ?? ""));
        return sortDir === "asc" ? cmp : -cmp;
      });
    }
    return list;
  }, [rows, filterText, sortKey, sortDir, cols]);

  const totalHeight = sortedRows.length * ROW_HEIGHT;
  const viewport = containerRef.current?.clientHeight ?? 300;
  const visibleCount = Math.ceil(viewport / ROW_HEIGHT) + VISIBLE_PAD * 2;
  const start = Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - VISIBLE_PAD);
  const visibleRows = sortedRows.slice(start, start + visibleCount);

  const applyGrid = useCallback((next: Grid) => {
    if (next !== grid) updateGrid(() => next);
  }, [grid, updateGrid]);

  const handleCellChange = useCallback((id: string, key: string, rawValue: string) => {
    const next = updateProperty(grid, sheet, id, key, rawValue);
    applyGrid(next);
  }, [grid, sheet, applyGrid]);

  const handleToggleSelect = useCallback((id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }, []);

  const handleSelectAll = useCallback(() => {
    if (selectedIds.size === sortedRows.length && sortedRows.length > 0) setSelectedIds(new Set());
    else setSelectedIds(new Set(sortedRows.map((r) => String(r.id))));
  }, [selectedIds.size, sortedRows.length, sortedRows]);

  const handleBulkApply = useCallback(() => {
    if (!bulkField || bulkValue === "") return;
    let next: Grid = grid;
    for (const id of selectedIds) {
      const trial = updateProperty(next, sheet, String(id), bulkField, bulkValue);
      if (trial === next) return;
      next = trial;
    }
    applyGrid(next);
    setSelectedIds(new Set());
    setBulkField(null);
    setBulkValue("");
  }, [grid, sheet, applyGrid, selectedIds, bulkField, bulkValue]);

  const handleColumnToggle = useCallback((key: string) => {
    setVisibleCols((prev) => {
      const next = new Set(prev[sheet] ?? defaultVisible);
      if (next.has(key)) next.delete(key); else next.add(key);
      return { ...prev, [sheet]: next };
    });
  }, [sheet, defaultVisible]);

  const handleScroll = useCallback((event: React.UIEvent<HTMLDivElement>) => {
    setScrollTop(event.currentTarget.scrollTop);
  }, []);

  const handlePaste = useCallback((event: React.ClipboardEvent) => {
    if (pastePreview) return;
    const text = event.clipboardData?.getData("text/plain");
    if (!text) return;
    event.preventDefault();
    const lines = text.split("\n").map((line) => line.split("\t"));
    if (lines.length < 2) return;
    const preview: PasteRow[] = [];
    const dataCols = cols.filter((c) => c.key !== "name" && c.key !== "id");
    const dataStart = start;
    for (let i = 1; i < lines.length; i++) {
      const cells = lines[i];
      const rowIndex = dataStart + (i - 1);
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
    if (preview.length > 0) setPastePreview(preview);
  }, [pastePreview, grid, sheet, sortedRows, cols, start]);

  const handlePasteConfirm = useCallback(() => {
    if (!pastePreview) return;
    let next: Grid = grid;
    for (const row of pastePreview) {
      const targetRow = sortedRows[row.index];
      if (!targetRow) continue;
      const id = String(targetRow.id);
      for (const cell of row.cells) {
        if (cell.error) continue;
        const trial = updateProperty(next, sheet, id, cell.key, String(cell.next));
        if (trial === next) break;
        next = trial;
      }
    }
    applyGrid(next);
    setPastePreview(null);
  }, [grid, sheet, applyGrid, pastePreview, sortedRows]);

  const handlePasteCancel = useCallback(() => setPastePreview(null), []);

  const isSelected = (id: string) => selectedIds.has(id);
  const someSelected = selectedIds.size > 0;

  const pasteDisabled = pastePreview ? pastePreview.some((row) => row.cells.some((c) => c.error)) : false;

  return (
    <div className="data-wrap">
      <div className="sheet-toolbar" role="toolbar" aria-label="Data sheet controls">
        <div className="sheet-tabs" role="group" aria-label="Equipment kind">
          {(Object.keys(SHEET_LABELS) as ElementKind[]).map((kind) => {
            const rowsForKind = (grid[COLLECTION_BY_KIND[kind]] as unknown[] ?? []) as Record<string, unknown>[];
            return (
              <button key={kind} type="button" aria-pressed={sheet === kind} onClick={() => setSheet(kind)}>
                {SHEET_LABELS[kind]} <span>{rowsForKind.length}</span>
              </button>
            );
          })}
        </div>
        <div className="sheet-filters">
          <input
            className="sheet-filter"
            type="text"
            placeholder="Filter rows"
            value={filterText}
            onChange={(event) => setFilterText(event.target.value)}
          />
          <button type="button" className="sheet-columns" onClick={() => setShowColumnChooser(true)}>
            Columns
          </button>
          <button type="button" className="sheet-reset-cols" onClick={() => setVisibleCols((prev) => ({ ...prev, [sheet]: defaultVisible }))}>
            Reset
          </button>
        </div>
      </div>

      {pastePreview ? (
        <div className="paste-preview" role="dialog" aria-modal="true" aria-label="Paste preview">
          <div className="paste-header">
            <h3>Paste {pastePreview.length} row{pastePreview.length === 1 ? "" : "s"}</h3>
            <p>Review changes before applying. Nothing is written until you confirm.</p>
          </div>
          <table className="paste-table">
            <thead>
              <tr><th>Row</th><th>Field</th><th>Old</th><th>New</th><th>Status</th></tr>
            </thead>
            <tbody>
              {pastePreview.flatMap((row, ri) =>
                row.cells.map((cell) => (
                  <tr key={`${ri}-${cell.key}`}>
                    <td>{ri + 1}</td>
                    <td>{cell.key}</td>
                    <td className="r">{cell.now == null ? "—" : String(cell.now)}</td>
                    <td className={cell.error ? "invalid" : ""}>{cell.next == null ? "—" : String(cell.next)}</td>
                    <td>{cell.error || "OK"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
          <div className="paste-actions">
            <button type="button" onClick={handlePasteCancel}>Cancel</button>
            <button type="button" onClick={handlePasteConfirm} disabled={pasteDisabled}>Apply paste</button>
          </div>
        </div>
      ) : (
        <div className="sheet-container" ref={containerRef} onScroll={handleScroll} onPaste={handlePaste}>
          <div className="sheet-table-wrap" style={{ height: `${totalHeight}px`, position: "relative" }}>
            <table className="sheet-table">
              <thead>
                <tr>
                  <th className="select-col" style={{ width: 34 }}>
                    <input type="checkbox" checked={selectedIds.size === sortedRows.length && sortedRows.length > 0} onChange={handleSelectAll} />
                  </th>
                  <th className="name-col" onClick={() => {
                    if (sortKey === "name") setSortDir(sortDir === "asc" ? "desc" : "asc");
                    else { setSortKey("name"); setSortDir("asc"); }
                  }}>
                    Name <span className="dir">{sortKey === "name" ? (sortDir === "asc" ? "▲" : "▼") : ""}</span>
                  </th>
                  <th className="id-col dim" onClick={() => {
                    if (sortKey === "id") setSortDir(sortDir === "asc" ? "desc" : "asc");
                    else { setSortKey("id"); setSortDir("asc"); }
                  }}>
                    ID <span className="dir">{sortKey === "id" ? (sortDir === "asc" ? "▲" : "▼") : ""}</span>
                  </th>
                  {cols.map((col) => (
                    <th key={col.key} className="r" onClick={() => {
                      if (sortKey === col.key) setSortDir(sortDir === "asc" ? "desc" : "asc");
                      else { setSortKey(col.key); setSortDir("asc"); }
                    }}>
                      {col.label} <span className="dir">{sortKey === col.key ? (sortDir === "asc" ? "▲" : "▼") : ""}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody style={{ transform: `translateY(${start * ROW_HEIGHT}px)`, display: "block" }}>
                {visibleRows.map((row) => {
                  const sel = isSelected(String(row.id));
                  return (
                    <tr key={String(row.id)} className={sel ? "on" : ""} onClick={() => handleToggleSelect(String(row.id))} style={{ display: "table-row" }}>
                      <td className="select-col"><input type="checkbox" checked={sel} onChange={(e) => e.stopPropagation()} /></td>
                      <td className="name-col">{String((row as { name?: string }).name || row.id)}</td>
                      <td className="id-col dim">{String(row.id)}</td>
                      {cols.map((col) => {
                        const val = row[col.key];
                        let display: string;
                        if (val == null) display = "—";
                        else if (col.kind === "flag") display = Boolean(val) ? "Yes" : "No";
                        else if (col.kind === "choice" && col.options) {
                          const found = col.options.find(([id]) => id === val);
                          display = found ? found[1] : String(val);
                        } else if (typeof val === "number") display = Number.isInteger(val) ? String(val) : val.toFixed(3);
                        else display = String(val);
                        return (
                          <td key={col.key} className={col.kind === "number" || col.kind === "integer" ? "r" : ""}>
                            <input
                              className="sheet-input"
                              type={col.kind === "flag" ? "checkbox" : "text"}
                              inputMode={col.kind === "number" || col.kind === "integer" ? "decimal" : undefined}
                              value={col.kind === "flag" ? undefined : display}
                              checked={col.kind === "flag" ? Boolean(val) : undefined}
                              onChange={(event) => handleCellChange(String(row.id), col.key, event.target.value)}
                              onBlur={(event) => {
                                const raw = event.target.value;
                                const trial = updateProperty(grid, sheet, String(row.id), col.key, raw);
                                applyGrid(trial);
                              }}
                            />
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
                {sortedRows.length === 0 && (
                  <tr><td className="empty" colSpan={3 + cols.length}>None on this drawing yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {someSelected && (
        <div className="bulk-edit" role="dialog" aria-modal="true" aria-label="Bulk edit selected rows">
          <h3>Set a field for {selectedIds.size} selected row{selectedIds.size === 1 ? "" : "s"}</h3>
          <div className="bulk-fields">
            <label>Field</label>
            <select value={bulkField ?? ""} onChange={(event) => setBulkField(event.target.value || null)}>
              <option value="">— choose a field —</option>
              {cols.map((col) => <option key={col.key} value={col.key}>{col.label}</option>)}
            </select>
          </div>
          <div className="bulk-value">
            <label>Value</label>
            <input type="text" value={bulkValue} onChange={(event) => setBulkValue(event.target.value)} />
          </div>
          <div className="bulk-actions">
            <button type="button" onClick={() => { setBulkField(null); setBulkValue(""); }}>Cancel</button>
            <button type="button" onClick={handleBulkApply} disabled={!bulkField || bulkValue === ""}>Apply to all selected</button>
          </div>
        </div>
      )}

      {showColumnChooser && (
        <div className="paste-preview" role="dialog" aria-modal="true" aria-label="Choose columns">
          <div className="paste-header">
            <h3>Columns</h3>
            <p>Choose which fields to show.</p>
          </div>
          <div className="column-chooser">
            {defs.map((col) => (
              <label key={col.key} className="column-choice">
                <input
                  type="checkbox"
                  checked={stored.has(col.key)}
                  onChange={() => handleColumnToggle(col.key)}
                />
                {col.label}
              </label>
            ))}
          </div>
          <div className="paste-actions">
            <button type="button" onClick={() => setShowColumnChooser(false)}>Done</button>
          </div>
        </div>
      )}
    </div>
  );
}

export default DataSheet;
