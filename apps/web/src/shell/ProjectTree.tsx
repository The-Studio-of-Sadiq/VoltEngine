import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useApp } from "../app/controller";
import { useEditor } from "../store";
import { elementName, records } from "../app/helpers";
import { SymbolIcon } from "../canvas/SymbolIcon";
import { overlayState } from "../model/annotate";
import { isConnectionPoint, sortBusIdsBarFirst } from "../model/busbarTemplates";
import type { ElementKind, Grid } from "../model/flow";
import type { CaseEntry } from "../model/project";
import { Icon } from "./icons";
import { studyName } from "../model/studyNames";
import { useNotes } from "./useNotes";

type GroupId = "sources" | "buses" | "transformers" | "branches" | "loads";
const GROUPS: Record<GroupId, ElementKind[]> = {
  sources: ["external_grid", "generator", "storage"],
  buses: ["bus"],
  transformers: ["transformer", "transformer3w"],
  branches: ["line", "switch"],
  loads: ["load", "motor", "shunt", "pv"],
};
const PAGE = 150;
const many = (count: number, one: string, more = `${one}s`) => `${count} ${count === 1 ? one : more}`;

const listOf = (grid: Grid, group: GroupId) => GROUPS[group].flatMap((kind) => {
  const items = kind === "bus"
    ? (() => {
        const raw = grid.buses ?? [];
        const byId = new Map(raw.map((b) => [b.id, b]));
        return sortBusIdsBarFirst(raw).map((id) => byId.get(id)!);
      })()
    : records(grid, kind);
  return items.map((element) => ({
    id: element.id, name: elementName(element), kind,
    subtype: kind === "switch" ? ((element as { instrument?: string | null }).instrument ?? (element as { kind?: string }).kind ?? undefined) : undefined,
  }));
});

/** The project as numbered steps. The model steps open to list their equipment. */
export function ProjectTree() {
  const { activePack, cases, casesBusy, copyCase, deleteCase, enterMode, faultCase, faultType, grid, mode, openCase, overlays, packId, page, renameCase, saveCurrentCase, select, selectedId, sessionOnly, setDrawer, showDiagram, showPage } = useApp();
  const { notes, stale } = useNotes();
  const workspace = useEditor((state) => state.workspace);
  const collapsePanel = useEditor((state) => state.collapsePanel);
  const [open, setOpen] = useState<Partial<Record<GroupId, boolean>>>({});
  const [all, setAll] = useState<Partial<Record<GroupId, boolean>>>({});
  const [shut, setShut] = useState<Record<string, boolean>>({});
  const [query, setQuery] = useState("");
  const box = useRef<HTMLElement>(null);
  const [caseName, setCaseName] = useState("");
  const collapsedLeft = workspace.collapsed.left;
  const lists = useMemo(() => Object.fromEntries((Object.keys(GROUPS) as GroupId[]).map((id) => [id, listOf(grid, id)])) as Record<GroupId, ReturnType<typeof listOf>>, [grid]);
  const total = Object.values(lists).reduce((sum, list) => sum + list.length, 0);
  const needle = query.trim().toLowerCase();

  // Whatever is selected on the drawing or in a table is also shown here.
  const latest = useRef(lists);
  latest.current = lists;
  useEffect(() => {
    if (!selectedId) return;
    const group = (Object.keys(GROUPS) as GroupId[]).find((id) => latest.current[id].some((item) => item.id === selectedId));
    if (!group) return;
    setOpen((before) => (before[group] ? before : { ...before, [group]: true }));
    setShut((before) => (before.Model ? { ...before, Model: false } : before));
    if (latest.current[group].findIndex((item) => item.id === selectedId) >= PAGE) setAll((before) => ({ ...before, [group]: true }));
    const frame = requestAnimationFrame(() => box.current?.querySelector(".tree-row.on")?.scrollIntoView({ block: "nearest" }));
    return () => cancelAnimationFrame(frame);
  }, [selectedId]);

  let count = 0;
  const step = (label: string, hint: ReactNode, onClick: () => void, extra: { current?: boolean; dot?: string; expanded?: boolean } = {}) => (
    <button type="button" className="step-row" aria-current={extra.current ? "step" : undefined} aria-expanded={extra.expanded} onClick={onClick}>
      <span className="step">{(count += 1)}</span><span className="n">{label}</span><small className={extra.dot ? `dot ${extra.dot}` : ""}>{hint}</small>
    </button>
  );
  const group = (id: GroupId, label: string, hint: string) => {
    const found = needle ? lists[id].filter((item) => `${item.name} ${item.id}`.toLowerCase().includes(needle)) : lists[id];
    const expanded = needle ? found.length > 0 : !!open[id];
    const shown = all[id] ? found : found.slice(0, PAGE);
    return <>
      {step(label, hint, () => setOpen({ ...open, [id]: !open[id] }), { expanded })}
      {expanded && <div className="step-items">
        {shown.map((item) => {
          const note = notes.get(item.id);
          return (
            <button key={item.id} type="button" className={`tree-row${selectedId === item.id ? " on" : ""}`} data-id={item.id} title={`${item.name} (${item.id})`} onClick={() => { select(item.id); if (page === "overview" || page === "bom" || page === "log") showDiagram(); }}>
              <SymbolIcon kind={item.kind} subtype={item.subtype} size={16} /><span className="n">{item.name}</span><span className={`v ${note?.tone ?? "normal"}`}>{note?.short}</span>
            </button>
          );
        })}
        {found.length > shown.length && <button type="button" className="link-button" onClick={() => setAll({ ...all, [id]: true })}>Show all {found.length}</button>}
        {!found.length && <p className="step-empty">None on this drawing yet.</p>}
      </div>}
    </>;
  };
  const section = (title: string, body: () => ReactNode) => <section>
    <button type="button" className="section-toggle" aria-expanded={!shut[title]} onClick={() => setShut({ ...shut, [title]: !shut[title] })}><Icon name="chevron" size={14} />{title}</button>
    {!shut[title] && body()}
  </section>;

  const caseRow = (item: CaseEntry) => {
    const missing = Boolean(item.scenario_missing);
    return (
      <div key={item.id} className="case-row" title={item.name || item.id}>
        <span className="n">{item.name || item.id}</span>
        {(item.study_type || missing) && <span className={`v ${missing ? "warning" : "normal"}`}>{missing ? "scenario missing" : studyName(item.study_type)}</span>}
        <div className="case-tools">
          <button type="button" className="link-button" disabled={missing} onClick={() => { if (!missing) void openCase(item.id); }} aria-label={`Open case ${item.id}`}>Open</button>
          <button type="button" className="link-button" onClick={() => { const next = window.prompt(`Copy "${item.name || item.id}" as`, item.name || item.id); if (next) void copyCase(item.id, next); }} aria-label={`Copy case ${item.id}`}>Copy</button>
          <button type="button" className="link-button" onClick={() => { const next = window.prompt(`Rename "${item.name || item.id}" to`, item.name || item.id); if (next !== null) void renameCase(item.id, next); }} aria-label={`Rename case ${item.id}`}>Rename</button>
          <button type="button" className="link-button" onClick={() => { if (window.confirm(`Delete case "${item.name || item.id}"?`)) void deleteCase(item.id); }} aria-label={`Delete case ${item.id}`}>Delete</button>
        </div>
      </div>
    );
  };

  const status = (which: "lf" | "sc", solved: () => string): [string, string | undefined] => {
    const state = overlayState(grid, overlays, which);
    return !state.solved ? ["not run", undefined] : state.stale ? ["out of date", "amber"] : [solved(), "green"];
  };
  const breaches = overlays.load_flow?.data.violations?.length ?? 0;
  const [lfHint, lfDot] = status("lf", () => many(breaches, "violation"));
  const [scHint, scDot] = status("sc", () => `${overlays.short_circuit?.data.case === "min" ? "Min" : "Max"} fault`);
  const pv = records(grid, "pv").length;
  const busbarCount = (grid.buses ?? []).filter((b) => !isConnectionPoint(b)).length;
  const connectionPointCount = (grid.buses ?? []).filter((b) => isConnectionPoint(b)).length;
  const busesHint = connectionPointCount > 0
    ? `${many(busbarCount, "busbar")}, ${many(connectionPointCount, "connection point")}`
    : many(lists.buses.length, "bus", "buses");
  const hertz = grid.frequency_hz ?? activePack?.frequency_hz ?? 50;

  return (
    <aside className={`left-panel${stale ? " stale" : ""}`} aria-label="Project" ref={box}>
      <header className="project-head"><h2>Project</h2><p>{grid.name || grid.id}</p>
        <button type="button" className="icon-button" aria-label={collapsedLeft ? "Expand left panel" : "Collapse left panel"} title={collapsedLeft ? "Expand left panel" : "Collapse left panel"} onClick={() => collapsePanel("left", !collapsedLeft)}>
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">{collapsedLeft ? <polyline points="4 4 8 8 4 12" /> : <polyline points="10 4 6 8 10 12" />}</svg>
        </button>
      </header>
      {total > 30 && <input className="tree-filter" type="search" placeholder="Filter equipment" aria-label="Filter equipment" value={query} onChange={(event) => setQuery(event.target.value)} />}
      {section("Setup", () => <>
        {step("Project Settings", "done", () => setDrawer("project"), { dot: "green" })}
        {step("Standards Pack", `${(activePack?.title ?? packId.replace("pack-", "")).split(" ")[0]} ${hertz} Hz`, () => setDrawer("packs"))}
      </>)}
      {(count = 2) && section("Model", () => <>
        {group("sources", "Grid & Sources", many(lists.sources.length, "source"))}
        {group("buses", "Busbars", busesHint)}
        {step("SLD Editor", mode === "build" && !page ? "active" : "", () => enterMode("build"), { current: mode === "build" && !page, dot: mode === "build" && !page ? "green" : undefined })}
        {group("transformers", "Transformers", many(lists.transformers.length, "unit"))}
        {group("branches", "Feeders & Breakers", many(lists.branches.length, "item"))}
        {group("loads", "Loads & PV", `${many(lists.loads.length - pv, "load")}${pv ? `, ${pv} PV` : ""}`)}
        {needle && Object.values(lists).every((list) => !list.some((item) => `${item.name} ${item.id}`.toLowerCase().includes(needle))) && <p className="step-empty">Nothing matches “{query}”.</p>}
      </>)}
      {(count = 8) && section("Analysis", () => <>
        {step("Load Flow", lfHint, () => showPage("lf"), { current: mode === "lf", dot: breaches && lfDot === "green" ? "red" : lfDot })}
        {step("Short Circuit", scHint === "not run" ? `${faultCase === "min" ? "Min" : "Max"} ${faultType}` : scHint, () => showPage("sc"), { current: mode === "sc", dot: scDot })}
      </>)}
      {section("Study cases", () => <>
        <form className="case-save" onSubmit={(event) => { event.preventDefault(); if (!caseName.trim() || casesBusy) return; setCaseName(""); void saveCurrentCase(caseName.trim()); }}>
          <input type="text" placeholder="Case name" value={caseName} onChange={(event) => setCaseName(event.target.value)} aria-label="Study case name" />
          <button type="submit" className="toolbar-btn" title="Save the current study as a case" disabled={!caseName.trim() || casesBusy}>Save</button>
        </form>
        {sessionOnly && <p className="step-empty">Kept for this session only: no project folder is open.</p>}
        {cases.map(caseRow)}
        <button type="button" className="link-button case-all" onClick={() => showPage("cases")}>Run and compare cases</button>
      </>)}
      <footer>
        <button type="button" onClick={() => setDrawer("outputs")}><Icon name="download" size={14} />Outputs</button>
        <button type="button" onClick={() => setDrawer("project")}><Icon name="branch" size={14} />Project Git</button>
        <button type="button" onClick={() => setDrawer("mcp")}><Icon name="plug" size={14} />MCP Tools</button>
      </footer>
    </aside>
  );
}
