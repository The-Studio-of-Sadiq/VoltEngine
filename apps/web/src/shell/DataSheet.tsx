import { useCallback, useEffect, useMemo, useRef, useState, type ClipboardEvent, type KeyboardEvent, type MouseEvent } from "react";
import { useApp } from "../app/controller";
import { elementName, records, updateProperty, type Element } from "../app/helpers";
import { DcEarthingEditor } from "../components/DcEarthingEditor";
import { readField } from "../model/draft";
import type { FieldDef } from "../model/fields";
import type { ElementKind } from "../model/flow";
import { sortBusIdsBarFirst } from "../model/busbarTemplates";
import type { Bus } from "../model/voltgrid";
import {
  applyBulkEdit,
  applyPastePreview,
  buildPastePreview,
  columnLabel,
  defaultColumnKeys,
  exactInputValue,
  FIELDS_BY_KIND,
  filterRows,
  isTabularPaste,
  SHEET_CONFIGS,
  sortRows,
  visibleColumns,
  type PastePreview,
  type SheetId,
} from "./dataSheetLogic";
import "./dataSheet.css";

const ROW_HEIGHT = 34;
const VISIBLE_PAD = 6;

type FocusedCell = { rowId: string; colKey: string };

type TextCellProps = {
  value: string;
  numeric: boolean;
  ariaLabel: string;
  onFocusCell: () => void;
  onCommit: (next: string) => void;
};

function TextCell({ value, numeric, ariaLabel, onFocusCell, onCommit }: TextCellProps) {
  const [draft, setDraft] = useState(value);
  const escapedRef = useRef(false);

  useEffect(() => {
    setDraft(value);
  }, [value]);

  const commit = () => {
    if (escapedRef.current) {
      escapedRef.current = false;
      return;
    }
    if (draft !== value) {
      onCommit(draft);
      setDraft(value);
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      event.currentTarget.blur();
    } else if (event.key === "Escape") {
      event.preventDefault();
      escapedRef.current = true;
      setDraft(value);
      event.currentTarget.value = value;
      event.currentTarget.blur();
    }
  };

  return (
    <input
      className={numeric ? "sheet-input" : "sheet-input text"}
      type="text"
      inputMode={numeric ? "decimal" : undefined}
      aria-label={ariaLabel}
      value={draft}
      onFocus={() => {
        escapedRef.current = false;
        onFocusCell();
      }}
      onChange={(event) => setDraft(event.target.value)}
      onKeyDown={handleKeyDown}
      onBlur={commit}
    />
  );
}

type CellEditorProps = {
  def: FieldDef;
  row: Element;
  kind: ElementKind;
  buses: readonly Bus[];
  onFocusCell: (rowId: string, colKey: string) => void;
  onUpdate: (rowId: string, key: string, raw: string) => void;
};

function CellEditor({ def, row, kind, buses, onFocusCell, onUpdate }: CellEditorProps) {
  const label = `${columnLabel(kind, def)}, ${elementName(row)}`;
  const raw = readField(row, def);

  if (def.kind === "flag") {
    const checked = raw == null ? def.fallback === true : Boolean(raw);
    return (
      <input
        type="checkbox"
        className="sheet-check"
        aria-label={label}
        checked={checked}
        onFocus={() => onFocusCell(row.id, def.key)}
        onChange={(event) => onUpdate(row.id, def.key, event.target.checked ? "true" : "false")}
      />
    );
  }

  if (def.kind === "choice") {
    const current = raw != null ? String(raw) : (def.fallback != null ? String(def.fallback) : "");
    const options = def.options ?? [];
    const hasEmpty = options.some(([id]) => id === "");
    const hasCurrent = options.some(([id]) => id === current);
    return (
      <select
        className="sheet-select"
        aria-label={label}
        value={current}
        onFocus={() => onFocusCell(row.id, def.key)}
        onChange={(event) => onUpdate(row.id, def.key, event.target.value)}
      >
        {def.optional && !hasEmpty && <option value="">—</option>}
        {options.map(([id, text]) => (
          <option key={id} value={id}>{text}</option>
        ))}
        {current !== "" && !hasCurrent && <option value={current}>{current}</option>}
      </select>
    );
  }

  if (def.kind === "bus") {
    const current = raw != null ? String(raw) : "";
    const hasCurrent = current !== "" && buses.some((b) => b.id === current);
    return (
      <select
        className="sheet-select"
        aria-label={label}
        value={current}
        onFocus={() => onFocusCell(row.id, def.key)}
        onChange={(event) => onUpdate(row.id, def.key, event.target.value)}
      >
        {(current === "" || def.optional) && <option value="">—</option>}
        {buses.map((bus) => (
          <option key={bus.id} value={bus.id}>{bus.name || bus.id}</option>
        ))}
        {current !== "" && !hasCurrent && <option value={current}>{current}</option>}
      </select>
    );
  }

  return (
    <TextCell
      value={exactInputValue(raw)}
      numeric={def.kind === "number" || def.kind === "integer"}
      ariaLabel={label}
      onFocusCell={() => onFocusCell(row.id, def.key)}
      onCommit={(next) => onUpdate(row.id, def.key, next)}
    />
  );
}

function defaultBulkValue(def: FieldDef | null, buses: readonly Bus[]): string {
  if (!def) return "";
  if (def.kind === "flag") return "true";
  if (def.kind === "choice") {
    if (def.fallback != null) return String(def.fallback);
    return def.options?.[0]?.[0] ?? "";
  }
  if (def.kind === "bus") return buses[0]?.id ?? "";
  return "";
}

export function DataSheet() {
  const { grid, select, selectedId, updateGrid } = useApp();
  const [sheet, setSheet] = useState<SheetId>("load");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [filterText, setFilterText] = useState("");
  const [checkedIds, setCheckedIds] = useState<Set<string>>(new Set());
  const lastCheckedRef = useRef<string | null>(null);
  const [bulkField, setBulkField] = useState<string | null>(null);
  const [bulkValue, setBulkValue] = useState("");
  const [bulkError, setBulkError] = useState<string | null>(null);
  const [pastePreview, setPastePreview] = useState<PastePreview | null>(null);
  const [skipBadCells, setSkipBadCells] = useState(false);
  const [visibleCols, setVisibleCols] = useState<Record<string, Set<string>>>({});
  const [popoverPos, setPopoverPos] = useState<{ top: number; right: number } | null>(null);
  const [scrollStart, setScrollStart] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(480);

  const containerRef = useRef<HTMLDivElement>(null);
  const selectAllRef = useRef<HTMLInputElement>(null);
  const colBtnRef = useRef<HTMLButtonElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);
  const focusedCellRef = useRef<FocusedCell | null>(null);

  const buses = useMemo(() => {
    const raw = grid.buses ?? [];
    const byId = new Map(raw.map((bus) => [bus.id, bus]));
    return sortBusIdsBarFirst(raw).map((id) => byId.get(id)!);
  }, [grid.buses]);
  const activeKind: ElementKind | null = sheet === "dc" ? null : sheet;

  const defs = useMemo(() => (activeKind ? FIELDS_BY_KIND[activeKind] : []), [activeKind]);
  const defaultVisible = useMemo(
    () => (activeKind ? defaultColumnKeys(activeKind) : new Set<string>()),
    [activeKind],
  );
  const stored = (activeKind && visibleCols[activeKind]) || defaultVisible;

  const cols = useMemo(
    () => (activeKind ? visibleColumns(activeKind, stored) : []),
    [activeKind, stored],
  );
  const nameDef = cols[0]?.key === "name" ? cols[0] : null;
  const dataCols = useMemo(() => (nameDef ? cols.slice(1) : cols), [cols, nameDef]);
  const editableCols = cols;

  const rows = useMemo(() => (activeKind ? records(grid, activeKind) : []), [grid, activeKind]);
  const filteredRows = useMemo(
    () => filterRows(rows, filterText, cols, buses),
    [rows, filterText, cols, buses],
  );
  const sortedRows = useMemo(
    () => sortRows(filteredRows, sortKey, sortDir, defs, buses),
    [filteredRows, sortKey, sortDir, defs, buses],
  );

  // Keep checkedIds valid if rows are deleted externally
  const validCheckedIds = useMemo(() => {
    if (checkedIds.size === 0) return checkedIds;
    const present = new Set(rows.map((r) => r.id));
    const filtered = new Set([...checkedIds].filter((id) => present.has(id)));
    return filtered.size === checkedIds.size ? checkedIds : filtered;
  }, [checkedIds, rows]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    setViewportHeight(el.clientHeight || 480);
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        setViewportHeight(entry.contentRect.height || 480);
      }
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [sheet]);

  // Close column chooser popover on outside click or Escape
  useEffect(() => {
    if (!popoverPos) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (
        target &&
        !popoverRef.current?.contains(target) &&
        !colBtnRef.current?.contains(target)
      ) {
        setPopoverPos(null);
      }
    };
    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") setPopoverPos(null);
    };
    window.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [popoverPos]);

  const visibleCount = Math.ceil(viewportHeight / ROW_HEIGHT) + VISIBLE_PAD * 2;
  const maxStart = Math.max(0, sortedRows.length - visibleCount);
  const start = Math.min(scrollStart, maxStart);
  const end = Math.min(sortedRows.length, start + visibleCount);
  const visibleRows = sortedRows.slice(start, end);
  const topSpacer = start * ROW_HEIGHT;
  const bottomSpacer = Math.max(0, (sortedRows.length - end) * ROW_HEIGHT);

  const switchSheet = useCallback((next: SheetId) => {
    setSheet(next);
    setCheckedIds(new Set());
    lastCheckedRef.current = null;
    setBulkField(null);
    setBulkValue("");
    setBulkError(null);
    setPastePreview(null);
    setSkipBadCells(false);
    setSortKey(null);
    setSortDir("asc");
    setPopoverPos(null);
    setScrollStart(0);
    focusedCellRef.current = null;
    if (containerRef.current) containerRef.current.scrollTop = 0;
  }, []);

  const handleSort = useCallback((key: string) => {
    setSortKey((prevKey) => {
      if (prevKey === key) {
        setSortDir((prevDir) => (prevDir === "asc" ? "desc" : "asc"));
        return prevKey;
      }
      setSortDir("asc");
      return key;
    });
  }, []);

  const handleCellUpdate = useCallback(
    (rowId: string, key: string, rawValue: string) => {
      if (!activeKind) return;
      updateGrid((model) => updateProperty(model, activeKind, rowId, key, rawValue));
    },
    [activeKind, updateGrid],
  );

  const handleFocusCell = useCallback((rowId: string, colKey: string) => {
    focusedCellRef.current = { rowId, colKey };
  }, []);

  const handleRowCheckClick = useCallback(
    (event: MouseEvent<HTMLInputElement>, id: string) => {
      event.stopPropagation();
      const shift = event.shiftKey;
      const anchor = lastCheckedRef.current;

      setCheckedIds((prev) => {
        const next = new Set(prev);
        const targetChecked = !prev.has(id);
        if (shift && anchor) {
          const i1 = sortedRows.findIndex((r) => r.id === anchor);
          const i2 = sortedRows.findIndex((r) => r.id === id);
          if (i1 >= 0 && i2 >= 0) {
            const lo = Math.min(i1, i2);
            const hi = Math.max(i1, i2);
            for (let i = lo; i <= hi; i += 1) {
              if (targetChecked) next.add(sortedRows[i].id);
              else next.delete(sortedRows[i].id);
            }
            return next;
          }
        }
        if (targetChecked) next.add(id);
        else next.delete(id);
        return next;
      });

      lastCheckedRef.current = id;
      setBulkError(null);
    },
    [sortedRows],
  );

  const allChecked = sortedRows.length > 0 && sortedRows.every((r) => validCheckedIds.has(r.id));
  const someChecked = validCheckedIds.size > 0 && !allChecked;

  useEffect(() => {
    if (selectAllRef.current) {
      selectAllRef.current.indeterminate = someChecked;
    }
  }, [someChecked]);

  const handleSelectAll = useCallback(() => {
    setBulkError(null);
    if (allChecked) {
      setCheckedIds(new Set());
      lastCheckedRef.current = null;
    } else {
      setCheckedIds(new Set(sortedRows.map((r) => r.id)));
    }
  }, [allChecked, sortedRows]);

  const bulkDef = useMemo(
    () => (bulkField ? defs.find((d) => d.key === bulkField) ?? null : null),
    [bulkField, defs],
  );

  const handleBulkFieldChange = useCallback(
    (nextKey: string) => {
      const def = nextKey ? defs.find((d) => d.key === nextKey) ?? null : null;
      setBulkField(nextKey || null);
      setBulkValue(defaultBulkValue(def, buses));
      setBulkError(null);
    },
    [defs, buses],
  );

  const handleBulkApply = useCallback(() => {
    if (!activeKind || !bulkDef) return;
    const result = applyBulkEdit(grid, activeKind, validCheckedIds, bulkDef, bulkValue);
    if (result.error) {
      setBulkError(result.error);
      return;
    }
    setBulkError(null);
    if (result.grid !== grid) {
      updateGrid(() => result.grid);
    }
  }, [activeKind, bulkDef, bulkValue, grid, updateGrid, validCheckedIds]);

  const handleBulkClear = useCallback(() => {
    setCheckedIds(new Set());
    lastCheckedRef.current = null;
    setBulkField(null);
    setBulkValue("");
    setBulkError(null);
  }, []);

  const handleColumnToggle = useCallback(
    (key: string) => {
      if (!activeKind || key === "name") return;
      setVisibleCols((prev) => {
        const next = new Set(prev[activeKind] ?? defaultVisible);
        if (next.has(key)) next.delete(key);
        else next.add(key);
        return { ...prev, [activeKind]: next };
      });
    },
    [activeKind, defaultVisible],
  );

  const toggleColumnPopover = useCallback(() => {
    if (popoverPos) {
      setPopoverPos(null);
      return;
    }
    const rect = colBtnRef.current?.getBoundingClientRect();
    if (!rect) return;
    setPopoverPos({
      top: Math.min(rect.bottom + 4, window.innerHeight - 200),
      right: Math.max(8, window.innerWidth - rect.right),
    });
  }, [popoverPos]);

  const handleScroll = useCallback((event: React.UIEvent<HTMLDivElement>) => {
    const nextStart = Math.max(0, Math.floor(event.currentTarget.scrollTop / ROW_HEIGHT) - VISIBLE_PAD);
    setScrollStart((prev) => (prev === nextStart ? prev : nextStart));
  }, []);

  const handlePaste = useCallback(
    (event: ClipboardEvent<HTMLDivElement>) => {
      if (!activeKind || pastePreview) return;
      const text = event.clipboardData?.getData("text/plain");
      if (!text || !isTabularPaste(text)) return;

      event.preventDefault();
      const focus = focusedCellRef.current;
      const startRow = focus
        ? Math.max(0, sortedRows.findIndex((r) => r.id === focus.rowId))
        : 0;
      const startCol = focus
        ? Math.max(0, editableCols.findIndex((c) => c.key === focus.colKey))
        : 0;

      const preview = buildPastePreview(grid, activeKind, text, sortedRows, editableCols, startRow, startCol);
      if (preview.rows.length > 0) {
        setSkipBadCells(false);
        setPastePreview(preview);
      }
    },
    [activeKind, pastePreview, grid, sortedRows, editableCols],
  );

  const handlePasteConfirm = useCallback(() => {
    if (!activeKind || !pastePreview) return;
    const next = applyPastePreview(grid, activeKind, pastePreview, skipBadCells);
    if (next !== grid) {
      updateGrid(() => next);
    }
    setPastePreview(null);
    setSkipBadCells(false);
  }, [activeKind, grid, pastePreview, skipBadCells, updateGrid]);

  const handlePasteCancel = useCallback(() => {
    setPastePreview(null);
    setSkipBadCells(false);
  }, []);

  const totalColSpan = 2 + cols.length; // checkbox + id + cols (name + dataCols)

  return (
    <div className="data-wrap">
      <div className="sheet-toolbar" role="toolbar" aria-label="Data sheet controls">
        <div className="sheet-tabs" role="group" aria-label="Equipment kind">
          {SHEET_CONFIGS.map((cfg) => (
            <button
              key={cfg.kind}
              type="button"
              aria-pressed={sheet === cfg.kind}
              onClick={() => switchSheet(cfg.kind)}
            >
              {cfg.title} <span>{records(grid, cfg.kind).length}</span>
            </button>
          ))}
          <button
            type="button"
            aria-pressed={sheet === "dc"}
            onClick={() => switchSheet("dc")}
          >
            DC and earthing
          </button>
        </div>

        {activeKind && (
          <div className="sheet-filters">
            <input
              className="sheet-filter"
              type="text"
              aria-label="Filter rows"
              placeholder="Filter rows"
              value={filterText}
              onChange={(event) => setFilterText(event.target.value)}
            />
            <div className="sheet-col-anchor">
              <button
                ref={colBtnRef}
                type="button"
                className="sheet-columns"
                aria-expanded={popoverPos !== null}
                onClick={toggleColumnPopover}
              >
                Columns
              </button>
            </div>
            <button
              type="button"
              className="sheet-reset-cols"
              onClick={() => setVisibleCols((prev) => ({ ...prev, [activeKind]: defaultVisible }))}
            >
              Reset
            </button>
          </div>
        )}
      </div>

      {sheet === "dc" ? (
        <DcEarthingEditor grid={grid} updateGrid={updateGrid} />
      ) : (
        <>
          {validCheckedIds.size > 0 && (
            <div className="bulk-bar" role="region" aria-label="Bulk edit selected rows">
              <span className="bulk-bar-count">{validCheckedIds.size} selected</span>
              <label>
                Field
                <select
                  aria-label="Bulk field"
                  value={bulkField ?? ""}
                  onChange={(event) => handleBulkFieldChange(event.target.value)}
                >
                  <option value="">Choose a field…</option>
                  {defs.map((col) => (
                    <option key={col.key} value={col.key}>
                      {columnLabel(activeKind!, col)}
                    </option>
                  ))}
                </select>
              </label>

              {bulkDef && (
                <label className={bulkDef.kind === "flag" ? "bulk-bar-flag" : undefined}>
                  Value
                  {bulkDef.kind === "choice" ? (
                    <select
                      aria-label="Bulk value"
                      value={bulkValue}
                      onChange={(event) => setBulkValue(event.target.value)}
                    >
                      {bulkDef.optional && !bulkDef.options?.some(([id]) => id === "") && (
                        <option value="">—</option>
                      )}
                      {(bulkDef.options ?? []).map(([id, text]) => (
                        <option key={id} value={id}>{text}</option>
                      ))}
                    </select>
                  ) : bulkDef.kind === "bus" ? (
                    <select
                      aria-label="Bulk value"
                      value={bulkValue}
                      onChange={(event) => setBulkValue(event.target.value)}
                    >
                      {bulkDef.optional && <option value="">—</option>}
                      {buses.map((bus) => (
                        <option key={bus.id} value={bus.id}>{bus.name || bus.id}</option>
                      ))}
                    </select>
                  ) : bulkDef.kind === "flag" ? (
                    <>
                      <input
                        type="checkbox"
                        aria-label="Bulk value"
                        checked={bulkValue === "true"}
                        onChange={(event) => setBulkValue(event.target.checked ? "true" : "false")}
                      />
                      <span>
                        {bulkValue === "true"
                          ? (bulkDef.flagLabels?.[0] ?? "Yes")
                          : (bulkDef.flagLabels?.[1] ?? "No")}
                      </span>
                    </>
                  ) : (
                    <input
                      type="text"
                      aria-label="Bulk value"
                      inputMode={bulkDef.kind === "number" || bulkDef.kind === "integer" ? "decimal" : undefined}
                      value={bulkValue}
                      onChange={(event) => setBulkValue(event.target.value)}
                    />
                  )}
                </label>
              )}

              <div className="bulk-bar-actions">
                <button
                  type="button"
                  className="bulk-bar-btn primary"
                  disabled={!bulkDef}
                  onClick={handleBulkApply}
                >
                  Apply
                </button>
                <button
                  type="button"
                  className="bulk-bar-btn secondary"
                  onClick={handleBulkClear}
                >
                  Clear
                </button>
              </div>

              {bulkError && (
                <div className="bulk-bar-error" role="alert">
                  {bulkError}
                </div>
              )}
            </div>
          )}

          <div
            className="sheet-container"
            ref={containerRef}
            onScroll={handleScroll}
            onPaste={handlePaste}
          >
            <table className="sheet-table">
              <thead>
                <tr>
                  <th className="select-col">
                    <input
                      ref={selectAllRef}
                      type="checkbox"
                      aria-label="Select all rows"
                      checked={allChecked}
                      onChange={handleSelectAll}
                    />
                  </th>
                  {nameDef && (
                    <th
                      scope="col"
                      className="name-col"
                      aria-sort={sortKey === "name" ? (sortDir === "asc" ? "ascending" : "descending") : undefined}
                    >
                      <button
                        type="button"
                        className="sheet-sort-btn"
                        aria-description="Sortable"
                        onClick={() => handleSort("name")}
                      >
                        {columnLabel(activeKind!, nameDef)}
                        <span className="dir" aria-hidden="true">
                          {sortKey === "name" ? (sortDir === "asc" ? "▲" : "▼") : ""}
                        </span>
                      </button>
                    </th>
                  )}
                  <th
                    scope="col"
                    className="id-col dim"
                    aria-sort={sortKey === "id" ? (sortDir === "asc" ? "ascending" : "descending") : undefined}
                  >
                    <button
                      type="button"
                      className="sheet-sort-btn"
                      aria-description="Sortable"
                      onClick={() => handleSort("id")}
                    >
                      ID
                      <span className="dir" aria-hidden="true">
                        {sortKey === "id" ? (sortDir === "asc" ? "▲" : "▼") : ""}
                      </span>
                    </button>
                  </th>
                  {dataCols.map((col) => {
                    const isNumeric = col.kind === "number" || col.kind === "integer";
                    const sorted = sortKey === col.key;
                    return (
                      <th
                        key={col.key}
                        scope="col"
                        className={isNumeric ? "r" : undefined}
                        aria-sort={sorted ? (sortDir === "asc" ? "ascending" : "descending") : undefined}
                      >
                        <button
                          type="button"
                          className="sheet-sort-btn"
                          aria-description="Sortable"
                          onClick={() => handleSort(col.key)}
                        >
                          {columnLabel(activeKind!, col)}
                          <span className="dir" aria-hidden="true">
                            {sorted ? (sortDir === "asc" ? "▲" : "▼") : ""}
                          </span>
                        </button>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {topSpacer > 0 && (
                  <tr className="sheet-spacer" aria-hidden="true">
                    <td colSpan={totalColSpan} style={{ height: `${topSpacer}px`, padding: 0, border: 0 }} />
                  </tr>
                )}
                {visibleRows.map((row, idx) => {
                  const rowIndex = start + idx;
                  const checked = validCheckedIds.has(row.id);
                  const isAppSelected = selectedId === row.id;
                  return (
                    <tr
                      key={row.id}
                      className={`sheet-row${rowIndex % 2 === 1 ? " even" : ""}${isAppSelected ? " on" : ""}`}
                      onClick={() => select(row.id)}
                    >
                      <td className="select-col" onClick={(event) => event.stopPropagation()}>
                        <input
                          type="checkbox"
                          className="sheet-check"
                          aria-label={`Select ${elementName(row)}`}
                          checked={checked}
                          onClick={(event) => handleRowCheckClick(event, row.id)}
                          onChange={() => {}}
                        />
                      </td>
                      {nameDef && (
                        <td className="name-col">
                          <CellEditor
                            def={nameDef}
                            row={row}
                            kind={activeKind!}
                            buses={buses}
                            onFocusCell={handleFocusCell}
                            onUpdate={handleCellUpdate}
                          />
                        </td>
                      )}
                      <td className="id-col dim">{row.id}</td>
                      {dataCols.map((col) => {
                        const align =
                          col.kind === "number" || col.kind === "integer"
                            ? "r"
                            : col.kind === "flag"
                              ? "c"
                              : undefined;
                        return (
                          <td key={col.key} className={align}>
                            <CellEditor
                              def={col}
                              row={row}
                              kind={activeKind!}
                              buses={buses}
                              onFocusCell={handleFocusCell}
                              onUpdate={handleCellUpdate}
                            />
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
                {bottomSpacer > 0 && (
                  <tr className="sheet-spacer" aria-hidden="true">
                    <td colSpan={totalColSpan} style={{ height: `${bottomSpacer}px`, padding: 0, border: 0 }} />
                  </tr>
                )}
                {sortedRows.length === 0 && (
                  <tr className="plain">
                    <td className="empty" colSpan={totalColSpan}>
                      None on this drawing yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}

      {popoverPos && activeKind && (
        <div
          ref={popoverRef}
          className="col-popover"
          style={{ top: `${popoverPos.top}px`, right: `${popoverPos.right}px` }}
          role="region"
          aria-label="Choose columns"
        >
          <div className="col-popover-head">
            <h3>Columns</h3>
            <button type="button" className="bulk-bar-btn secondary" onClick={() => setPopoverPos(null)}>
              Done
            </button>
          </div>
          <div className="col-popover-list">
            {defs.map((col) => {
              const isName = col.key === "name";
              return (
                <label key={col.key} className={`column-choice${isName ? " disabled" : ""}`}>
                  <input
                    type="checkbox"
                    checked={isName || stored.has(col.key)}
                    disabled={isName}
                    onChange={() => handleColumnToggle(col.key)}
                  />
                  {columnLabel(activeKind, col)}
                </label>
              );
            })}
          </div>
        </div>
      )}

      {pastePreview && (
        <div className="paste-preview" role="dialog" aria-modal="true" aria-label="Paste preview">
          <div className="paste-card">
            <div className="paste-header">
              <h3>
                Paste {pastePreview.rows.length} row{pastePreview.rows.length === 1 ? "" : "s"}
              </h3>
              <p>Review changes before applying. Nothing is written until you confirm.</p>
            </div>
            {(pastePreview.extraRows > 0 || pastePreview.badCount > 0) && (
              <div className="paste-meta">
                {pastePreview.extraRows > 0 && (
                  <span>
                    {pastePreview.extraRows} extra row{pastePreview.extraRows === 1 ? "" : "s"} ignored
                  </span>
                )}
                {pastePreview.badCount > 0 && (
                  <label className="paste-skip-bad">
                    <input
                      type="checkbox"
                      checked={skipBadCells}
                      onChange={(event) => setSkipBadCells(event.target.checked)}
                    />
                    Skip {pastePreview.badCount} bad cell{pastePreview.badCount === 1 ? "" : "s"}
                  </label>
                )}
              </div>
            )}
            <table className="paste-table">
              <thead>
                <tr>
                  <th>Equipment</th>
                  <th>Field</th>
                  <th>Old</th>
                  <th>New</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {pastePreview.rows.flatMap((row) =>
                  row.cells.map((cell) => (
                    <tr key={`${row.rowId}-${cell.key}`}>
                      <td>{cell.rowName}</td>
                      <td>{cell.fieldLabel}</td>
                      <td className="r">{cell.oldDisplay}</td>
                      <td className={cell.error ? "invalid" : ""}>{cell.newDisplay}</td>
                      <td className={cell.error ? "paste-reason-bad" : cell.unchanged ? "paste-reason-dim" : ""}>
                        {cell.error ?? (cell.unchanged ? "Unchanged" : "OK")}
                      </td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
            <div className="paste-actions">
              <button type="button" className="bulk-bar-btn secondary" onClick={handlePasteCancel}>
                Cancel
              </button>
              <button
                type="button"
                className="bulk-bar-btn primary"
                onClick={handlePasteConfirm}
                disabled={pastePreview.badCount > 0 && !skipBadCells}
              >
                Apply paste
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default DataSheet;
