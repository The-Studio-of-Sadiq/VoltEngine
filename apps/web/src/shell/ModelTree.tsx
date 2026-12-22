import { memo, useMemo, useState } from "react";
import { elementName, palette, records } from "../app/helpers";
import { SymbolIcon } from "../canvas/SymbolIcon";
import type { ElementKind } from "../model/flow";
import { useEditor } from "../store";
import { useNotes } from "./useNotes";

const GROUPS: Array<{ title: string; kinds: ElementKind[] }> = [
  { title: "Busbars", kinds: ["bus"] },
  { title: "Sources", kinds: ["external_grid", "generator", "pv", "storage"] },
  { title: "Branches", kinds: ["transformer", "transformer3w", "line", "switch"] },
  { title: "Loads", kinds: ["load", "motor", "shunt"] },
];
const SHORT: Partial<Record<ElementKind, string>> = {
  external_grid: "Grid", transformer3w: "3-winding", line: "Cable", storage: "Battery", shunt: "Capacitor", switch: "Breaker",
};
const PAGE = 150;

export const ModelTree = memo(function ModelTree() {
  const grid = useEditor((state) => state.grid);
  const mode = useEditor((state) => state.mode);
  const tool = useEditor((state) => state.tool);
  const setTool = useEditor((state) => state.setTool);
  const selectedId = useEditor((state) => state.selectedId);
  const select = useEditor((state) => state.select);
  const { notes, stale } = useNotes();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<Record<string, boolean>>({});

  const groups = useMemo(() => GROUPS.map((group) => ({
    title: group.title,
    items: group.kinds.flatMap((kind) => records(grid, kind).map((element) => ({
      id: element.id, name: elementName(element), kind,
      subtype: kind === "switch" ? ((element as { instrument?: string | null }).instrument ?? (element as { kind?: string }).kind ?? undefined) : undefined,
    }))),
  })), [grid]);
  const total = groups.reduce((sum, group) => sum + group.items.length, 0);
  const needle = query.trim().toLowerCase();

  return (
    <aside className={`left-panel${stale ? " stale" : ""}`} aria-label="Model">
      {mode === "build" && <>
        <div className="panel-head">Equipment</div>
        <div className="palette">
          {palette.map(({ kind, label }) => (
            <button
              key={kind}
              type="button"
              className="palette-item"
              data-kind={kind}
              aria-pressed={tool === kind}
              title={`${label}: click, then click the drawing. Or drag it there.`}
              draggable
              onDragStart={(event) => {
                event.dataTransfer.setData("application/voltengine-element", kind);
                event.dataTransfer.effectAllowed = "move";
              }}
              onClick={() => setTool(tool === kind ? null : kind)}
            >
              <SymbolIcon kind={kind} size={26} />{SHORT[kind] ?? label}
            </button>
          ))}
        </div>
      </>}
      {total > 30 && <input className="tree-filter" type="search" placeholder="Filter equipment" aria-label="Filter equipment" value={query} onChange={(event) => setQuery(event.target.value)} />}
      {groups.map(({ title, items }) => {
        const found = needle ? items.filter((item) => `${item.name} ${item.id}`.toLowerCase().includes(needle)) : items;
        if (needle && !found.length) return null;
        const shown = open[title] ? found : found.slice(0, PAGE);
        return (
          <section key={title}>
            <div className="panel-head">{title}<span>{found.length}</span></div>
            {shown.map((item) => {
              const note = notes.get(item.id);
              return (
                <button key={item.id} type="button" className={`tree-row${selectedId === item.id ? " on" : ""}`} data-id={item.id} title={`${item.name} (${item.id})`} onClick={() => select(item.id)}>
                  <SymbolIcon kind={item.kind} subtype={item.subtype} />
                  <span className="n">{item.name}</span>
                  <span className={`v ${note?.tone ?? "normal"}`}>{note?.short}</span>
                </button>
              );
            })}
            {found.length > shown.length && <button type="button" className="link-button" onClick={() => setOpen({ ...open, [title]: true })}>Show all {found.length}</button>}
          </section>
        );
      })}
      {needle && groups.every(({ items }) => !items.some((item) => `${item.name} ${item.id}`.toLowerCase().includes(needle))) && <p className="empty">Nothing matches “{query}”.</p>}
    </aside>
  );
});
