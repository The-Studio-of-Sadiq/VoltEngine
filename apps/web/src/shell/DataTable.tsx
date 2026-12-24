import { useMemo, useState } from "react";
import type { ReactNode } from "react";
import { useApp } from "../app/controller";

export type Column<T> = {
  key: string;
  label: string;
  numeric?: boolean;
  render: (row: T) => ReactNode;
  /** Plain text used for filtering and copying to a spreadsheet. */
  text: (row: T) => string;
  /** Sort key: numbers sort numerically, strings lexicographically. */
  value: (row: T) => number | string;
  /** "warning" or "critical" colours the cell. */
  tone?: (row: T) => string;
};

function copyText(text: string) {
  try {
    void navigator.clipboard?.writeText(text);
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    document.body.appendChild(area);
    area.select();
    try { document.execCommand("copy"); } catch { /* clipboard unavailable */ }
    document.body.removeChild(area);
  }
}

export function DataTable<T>({ columns, rows, rowId, rowTone, empty, caption, className, selectId }: {
  columns: Column<T>[];
  rows: T[];
  rowId: (row: T) => string;
  rowTone?: (row: T) => string;
  empty?: ReactNode;
  caption?: string;
  className?: string;
  /** Equipment a row stands for, when it is not the row id itself. */
  selectId?: (row: T) => string;
}) {
  const [query, setQuery] = useState("");
  const [violationsOnly, setViolationsOnly] = useState(false);
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 } | null>(null);
  const [choosing, setChoosing] = useState(false);

  const visible = columns.filter((column) => !hidden.has(column.key));
  const visibleRows = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return rows.filter((row) => {
      if (violationsOnly && rowTone && rowTone(row) !== "warning" && rowTone(row) !== "critical") return false;
      if (!needle) return true;
      return visible.some((column) => column.text(row).toLowerCase().includes(needle));
    });
  }, [rows, query, violationsOnly, rowTone, visible]);

  const sorted = useMemo(() => {
    if (!sort) return visibleRows;
    const column = columns.find((item) => item.key === sort.key);
    if (!column) return visibleRows;
    return [...visibleRows].sort((a, b) => {
      const left = column.value(a);
      const right = column.value(b);
      const cmp = typeof left === "number" && typeof right === "number" ? left - right : String(left).localeCompare(String(right));
      return cmp * sort.dir;
    });
  }, [visibleRows, sort, columns]);

  const toggleSort = (key: string) => {
    setSort((current) => (!current || current.key !== key ? { key, dir: 1 } : current.dir === 1 ? { key, dir: -1 } : null));
  };

  const toggleColumn = (key: string) => {
    setHidden((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key); else next.add(key);
      return next;
    });
  };

  const headerFor = (column: Column<T>) => {
    const active = sort?.key === column.key;
    return (
      <th key={column.key} scope="col" className={column.numeric ? "r" : undefined} aria-sort={active ? (sort?.dir === 1 ? "ascending" : "descending") : "none"}>
        <button type="button" className={active ? "sorted" : ""} onClick={() => toggleSort(column.key)}>
          {column.label}{active ? (sort?.dir === 1 ? " ▲" : " ▼") : ""}
        </button>
      </th>
    );
  };

  return (
    <div className="data-table">
      <div className="data-toolbar">
        <label className="data-filter"><span>Filter</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="search rows…" aria-label="Filter results" /></label>
        {rowTone && <label className="data-check"><input type="checkbox" checked={violationsOnly} onChange={(event) => setViolationsOnly(event.target.checked)} /> Violations only</label>}
        <div className="data-columns">
          <button type="button" onClick={() => setChoosing((current) => !current)} aria-expanded={choosing}>Columns</button>
          {choosing && (
            <div className="data-column-menu">
              {columns.map((column) => (
                <label key={column.key}><input type="checkbox" checked={!hidden.has(column.key)} onChange={() => toggleColumn(column.key)} />{column.label}</label>
              ))}
            </div>
          )}
        </div>
        <button type="button" onClick={() => copyText(`${visible.map((c) => c.label).join("\t")}\n${sorted.map((row) => visible.map((c) => c.text(row)).join("\t")).join("\n")}`)}>Copy to Excel</button>
        <span className="data-count">{sorted.length} of {rows.length}</span>
      </div>
      {sorted.length ? <table className={className}>
        {caption ? <caption>{caption}</caption> : null}
        <thead><tr>{visible.map(headerFor)}</tr></thead>
        <tbody>{sorted.map((row) => <Row key={rowId(row)} id={(selectId ?? rowId)(row)}>{visible.map((column) => <td key={column.key} className={`${column.numeric ? "r " : ""}${column.tone?.(row) ?? ""}`.trim() || undefined}>{column.render(row)}</td>)}</Row>)}</tbody>
      </table> : <p className="empty">{rows.length ? "No rows match." : empty ?? "Nothing to show."}</p>}
    </div>
  );
}

export function Row({ id, children }: { id: string; children: ReactNode }) {
  const { select, selectedId } = useApp();
  return <tr data-id={id} className={selectedId === id ? "on" : ""} onClick={() => select(id)}>{children}</tr>;
}
