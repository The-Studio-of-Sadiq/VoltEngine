import type { ReactNode } from "react";
import { INDUSTRIAL_PLANT, useApp, type NavId } from "../app/controller";
import { benchmarks } from "../app/helpers";
import { SymbolIcon } from "../canvas/SymbolIcon";
import type { ElementKind } from "../model/flow";
import type { FaultCase, FaultType, LoadFlowAlgorithm } from "../model/studies";
import { isAnsiPack } from "../model/studies";
import { useEditor, type Mode } from "../store";
import { Icon, type IconName } from "./icons";
import { Item, Menu } from "./Menu";

export const NAV: Array<[NavId, string]> = [
  ["home", "Home"], ["sld", "SLD Editor"], ["studies", "Studies"], ["sc", "Short Circuit"],
  ["standards", "Standards"], ["annotations", "Annotations"], ["reports", "Reports"], ["benchmarks", "Benchmarks"],
];
export const MODES: Array<[Mode, string, IconName]> = [
  ["build", "SLD Editor", "select"], ["lf", "Load Flow", "flow"], ["sc", "Short Circuit", "bolt"],
  ["tcc", "Coordination", "curve"], ["arc", "Arc Flash", "flame"], ["all", "All Studies", "list"],
];
const FAULTS: Array<[FaultType, string]> = [["3ph", "3-Phase"], ["2ph", "2-Phase"], ["1ph", "Earth Fault"]];
const LEVELS: Array<[FaultCase, string]> = [["max", "Maximum"], ["min", "Minimum"]];

const FRONT: Array<[ElementKind, string]> = [
  ["bus", "Busbar"], ["transformer", "Transformer"], ["line", "Feeder"], ["switch", "Breaker"], ["pv", "Solar PV"], ["load", "Load"], ["motor", "Motor"],
];
const MORE: Array<[ElementKind, string]> = [
  ["external_grid", "Grid"], ["transformer3w", "Three-winding transformer"], ["generator", "Generator"], ["storage", "Battery"], ["shunt", "Capacitor bank"],
];

const Group = ({ label, children }: { label: string; children: ReactNode }) => <div className="ribbon-group" role="group" aria-label={label}>{children}<small aria-hidden="true">{label}</small></div>;
const Tool = ({ icon, label, onClick, active, disabled, title }: { icon: IconName; label: string; onClick: () => void; active?: boolean; disabled?: boolean; title?: string }) => (
  <button type="button" className="tool" aria-pressed={active} disabled={disabled} title={title} onClick={onClick}><Icon name={icon} />{label}</button>
);

export function NavRibbon() {
  const { enterMode, mode, nav, setNav, showPage } = useApp();
  const go = (id: NavId) => {
    setNav(id);
    if (id === "sld") enterMode("build");
    else if (id === "sc") showPage("sc");
    else if (id === "studies" && !["tcc", "arc", "all"].includes(mode)) enterMode("all");
  };
  return <>
    <nav className="main-nav" aria-label="Main">
      {NAV.map(([id, label]) => <button key={id} type="button" data-nav={id} aria-current={nav === id ? "page" : undefined} onClick={() => go(id)}>{label}</button>)}
    </nav>
    <div className="ribbon" role="toolbar" aria-label={`${NAV.find(([id]) => id === nav)?.[1]} tools`}><Ribbon /></div>
  </>;
}

function Ribbon() {
  const app = useApp();
  const { busy, enterMode, mode, nav, page, panning, setDrawer, setPanning, showPage } = app;
  const tool = useEditor((state) => state.tool);
  const setTool = useEditor((state) => state.setTool);
  const pendingArrangement = useEditor((state) => state.pendingArrangement);
  const pick = (kind: ElementKind) => {
    if (app.overview) {
      if (mode !== "build" || page) enterMode("build");
      app.overviewBlockedNotice();
      return;
    }
    setPanning(false);
    if (mode !== "build" || page) enterMode("build");
    setTool(tool === kind ? null : kind);
  };
  const equipment = ([kind, label]: [ElementKind, string]) => (
    <button key={kind} type="button" className="tool palette-item" data-kind={kind} aria-pressed={tool === kind} draggable
      title={`${label}: click, then click the drawing. Or drag it there.`}
      onDragStart={(event) => { event.dataTransfer.setData("application/voltengine-element", kind); event.dataTransfer.effectAllowed = "move"; }}
      onClick={() => pick(kind)}><SymbolIcon kind={kind} size={24} />{label}</button>
  );
  const help = <Group label="Help"><Tool icon="help" label="Help" title="Search every command" onClick={() => app.setCommandOpen(true)} /></Group>;

  switch (nav) {
    case "home": return <>
      <Group label="File">
        <Tool icon="open" label="Open" onClick={app.triggerOpen} /><Tool icon="save" label="Save" onClick={() => void app.save(false)} />
        <Tool icon="save" label="Save As" onClick={() => void app.save(true)} /><Tool icon="folder" label="Project" onClick={() => setDrawer("project")} />
      </Group>
      <Group label="Edit">
        <Tool icon="undo" label="Undo" onClick={app.undo} /><Tool icon="redo" label="Redo" onClick={app.redo} />
        <Tool icon="rotate" label="Rotate" disabled={app.overviewOnScreen || !app.selected || app.selected.kind === "line" || app.selected.kind === "switch" || !app.selectedOnDiagram} onClick={app.rotateSelected} />
        {app.diagramOnScreen ? <>
          <Tool icon="trash" label="Remove from diagram" disabled={!app.selectedOnDiagram || app.selected?.kind === "line" || app.selected?.kind === "switch"} onClick={app.removeFromActiveDiagram} />
          <Tool icon="trash" label="Delete from network" disabled={!app.selected && !app.selectedAnnotation} onClick={app.deleteSelectedFromNetwork} />
        </> : app.selectedSubstation ? (
          <Tool icon="trash" label="Remove grouping" onClick={app.removeSelected} />
        ) : <Tool icon="trash" label="Delete" disabled={!app.selected && !app.selectedAnnotation} onClick={app.removeSelected} />}
        <Tool icon="tidy" label="Tidy Layout" disabled={busy} onClick={() => void app.autoLayout()} />
      </Group>
      <Group label="Automate"><Tool icon="spark" label="Assistant" onClick={() => setDrawer("ai")} /><Tool icon="code" label="Script" onClick={() => setDrawer("script")} /></Group>
      {help}
    </>;
    case "sld": return <>
      <Group label="Tools">
        <Tool icon="select" label="Select" active={!tool && !pendingArrangement && !panning} onClick={() => { setTool(null); setPanning(false); }} />
        <Tool icon="pan" label="Pan" active={panning && !tool && !pendingArrangement} onClick={() => { setTool(null); setPanning(true); }} />
      </Group>
      <Group label="Equipment">
        {equipment(FRONT[0])}
        <button
          id="arrangement-button"
          type="button"
          className="tool"
          aria-pressed={app.arrangementOpen || !!pendingArrangement}
          title="Place a busbar arrangement"
          onClick={app.openArrangementDialog}
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
            <line x1="3" y1="6" x2="21" y2="6" strokeWidth="2.4" strokeLinecap="round" />
            <line x1="3" y1="11" x2="21" y2="11" strokeWidth="2.4" strokeLinecap="round" />
            <line x1="8" y1="6" x2="8" y2="19" />
            <line x1="16" y1="11" x2="16" y2="19" />
            <rect x="6" y="13.5" width="4" height="4" fill="var(--panel)" />
            <rect x="14" y="13.5" width="4" height="4" fill="var(--panel)" />
          </svg>
          Arrangement
        </button>
        {FRONT.slice(1).map(equipment)}
        <Menu className="tool-menu" title="More equipment" label={<><Icon name="more" />More</>}>
          {MORE.map(([kind, label]) => <button key={kind} type="button" data-kind={kind} onClick={() => pick(kind)}><span className="with-icon"><SymbolIcon kind={kind} size={20} />{label}</span></button>)}
        </Menu>
      </Group>
      <Group label="Analysis"><Tool icon="bolt" label="Short Circuit" onClick={() => enterMode("sc")} /><FaultMenu /></Group>
      <Group label="Export">
        <Tool icon="sheet" label="BOM" onClick={() => showPage("bom")} />
        <Tool icon="download" label="Export PDF" disabled={busy} onClick={() => void app.downloadSldPdf()} />
        <Tool icon="download" label="Export XLSX" disabled={busy} onClick={() => void app.exportXlsx()} />
      </Group>
      {help}
    </>;
    case "studies": return <>
      <Group label="Studies">{MODES.slice(1).map(([id, label, icon]) => <button key={id} type="button" className="tool mode-tab" data-mode={id} aria-pressed={mode === id} onClick={() => (id === "lf" || id === "sc" ? showPage(id) : enterMode(id))}><Icon name={icon} />{label}</button>)}</Group>
      <StudySettings />
      {help}
    </>;
    case "sc": return <>
      <Group label="Analysis"><Tool icon="bolt" label="Run" disabled={busy} onClick={() => app.runMode("sc")} /></Group>
      <FaultSettings />
      <Group label="Related"><Tool icon="curve" label="Coordination" onClick={() => enterMode("tcc")} /><Tool icon="flame" label="Arc Flash" onClick={() => enterMode("arc")} /></Group>
      {help}
    </>;
    case "standards": return <><Group label="Standards"><Tool icon="book" label="Standards Pack" onClick={() => setDrawer("packs")} /></Group>
      <Group label="Active pack"><p className="ribbon-note"><b>{app.activePack?.title ?? app.packId}</b><br />Limits, catalogue and rates come from this pack.</p></Group>{help}</>;
    case "annotations": return <><Group label="Notes"><Tool icon="note" label="Add Note" onClick={app.addNote} /><Tool icon="trash" label="Delete" disabled={!app.selectedAnnotation} onClick={app.removeSelected} /></Group>
      <Group label="How it works"><p className="ribbon-note">Double-click a note to edit it.<br />Drag it to move it.</p></Group>{help}</>;
    case "reports": return <>
      <Group label="Drawing">
        <Tool icon="download" label="SVG" onClick={() => void app.downloadSld("svg")} /><Tool icon="download" label="PNG" onClick={() => void app.downloadSld("png")} />
        <Tool icon="download" label="PDF" disabled={busy} onClick={() => void app.downloadSldPdf()} /><Tool icon="download" label="DXF" disabled={busy} onClick={() => void app.exportDxf()} />
      </Group>
      <Group label="Reports">
        <Tool icon="download" label="Compliance PDF" disabled={busy} onClick={() => void app.exportReportPdf()} /><Tool icon="download" label="Report DOCX" disabled={busy} onClick={() => void app.downloadDocx()} />
        <Tool icon="download" label="Results XLSX" disabled={busy} onClick={() => void app.exportXlsx()} /><Tool icon="download" label="PSS/E RAW" disabled={busy} onClick={() => void app.exportRaw()} />
      </Group>
      <Group label="Costing"><Tool icon="sheet" label="BOM" onClick={() => showPage("bom")} /><Tool icon="folder" label="All Outputs" onClick={() => setDrawer("outputs")} /></Group>
      {help}
    </>;
    case "benchmarks": return <><Group label="Example networks"><Tool icon="tidy" label="Industrial plant" onClick={() => void app.loadBenchmark(INDUSTRIAL_PLANT)} />{benchmarks.map((name) => <Tool key={name} icon="tidy" label={name.replace("ieee", "IEEE ")} onClick={() => void app.loadBenchmark(name)} />)}</Group>{help}</>;
  }
}

/** Fault type and level. Choosing one runs the study again when it is on screen. */
function useFault() {
  const { faultCase, faultType, mode, runAnalysis, runStudy, setFaultCase, setFaultType } = useApp();
  return {
    faultCase, faultType,
    pickType: (fault: FaultType) => { setFaultType(fault); if (mode === "sc") void runStudy("short-circuit", { fault }); },
    pickLevel: (level: FaultCase) => { setFaultCase(level); if (mode === "sc") void runStudy("short-circuit", { faultCase: level }); else if (mode === "arc") void runAnalysis("arc_flash", { faultCase: level }); },
  };
}
function FaultMenu() {
  const { faultCase, faultType, pickLevel, pickType } = useFault();
  return (
    <Menu className="tool-menu" title="Fault type and level" label={<><Icon name="chevron" />{FAULTS.find(([id]) => id === faultType)?.[1]}</>}>
      {FAULTS.map(([id, label]) => <Item key={id} checked={faultType === id} onClick={() => pickType(id)}>{label}</Item>)}<hr />
      {LEVELS.map(([id, label]) => <Item key={id} checked={faultCase === id} onClick={() => pickLevel(id)}>{label} fault level</Item>)}
    </Menu>
  );
}
function Segments<T extends string>({ label, value, options, onPick }: { label: string; value: T; options: Array<[T, string]>; onPick: (value: T) => void }) {
  return <div className="segments" role="group" aria-label={label}>{options.map(([id, text]) => <button key={id} type="button" aria-pressed={value === id} onClick={() => onPick(id)}>{text}</button>)}</div>;
}
function FaultSettings({ type = true }: { type?: boolean }) {
  const { faultCase, faultType, pickLevel, pickType } = useFault();
  return <>
    {type && <Group label="Fault type"><Segments label="Fault type" value={faultType} options={FAULTS} onPick={pickType} /></Group>}
    <Group label="Fault level"><Segments label="Fault level" value={faultCase} options={LEVELS} onPick={pickLevel} /></Group>
  </>;
}
function ShortCircuitOptionsSettings({ ansi }: { ansi: boolean }) {
  const app = useApp();
  const { scContactPartingCycles, setScContactPartingCycles, scThermalTimeS, setScThermalTimeS } = app;
  const diffs: string[] = [];
  if (scContactPartingCycles !== 3) diffs.push("contact parting");
  if (scThermalTimeS !== 1) diffs.push("thermal time");
  return <>
    {ansi && <Group label="Contact parting time (cycles)">
      <input type="number" key={`c${scContactPartingCycles}`} min="0" step="any" defaultValue={scContactPartingCycles} onBlur={(e) => { const next = Number(e.target.value); if (e.target.value !== "" && next > 0) setScContactPartingCycles(next); else e.target.value = String(scContactPartingCycles); }} />
    </Group>}
    <Group label="Thermal time (s)">
      <input type="number" key={`t${scThermalTimeS}`} min="0" step="any" defaultValue={scThermalTimeS} onBlur={(e) => { const next = Number(e.target.value); if (e.target.value !== "" && next > 0) setScThermalTimeS(next); else e.target.value = String(scThermalTimeS); }} />
    </Group>
    {diffs.length > 0 && <Group label="Differ from default"><small>{diffs.join(", ")}</small></Group>}
  </>;
}
function LoadFlowSettings() {
  const app = useApp();
  const { lfAlgorithm, setLfAlgorithm, lfEnforceQlims, setLfEnforceQlims } = app;
  const diffs = [];
  if (lfAlgorithm !== "nr") diffs.push("algorithm");
  if (lfEnforceQlims !== false) diffs.push("reactive limits");
  return <>
    <Group label="Solution method">
      <select value={lfAlgorithm} onChange={(e) => setLfAlgorithm(e.target.value as LoadFlowAlgorithm)} aria-label="Load flow algorithm">
        <option value="nr">Newton-Raphson</option>
        <option value="bfsw">Backward-forward sweep</option>
        <option value="fdxr">Fast decoupled (X)</option>
      </select>
    </Group>
    <Group label="Generator reactive limits">
      <label><input type="checkbox" checked={lfEnforceQlims} onChange={(e) => setLfEnforceQlims(e.target.checked)} /> Enforce limits</label>
    </Group>
    {diffs.length > 0 && <Group label="Differ from default"><small>{diffs.join(", ")}</small></Group>}
  </>;
}

function ArcFlashOptionsSettings() {
  const { arcMaxExposureS, setArcMaxExposureS } = useApp();
  const display = arcMaxExposureS == null ? "" : String(arcMaxExposureS);
  return (
    <Group label="Longest exposure time (s)">
      <input
        type="number"
        key={`exp${display}`}
        min="0"
        step="any"
        placeholder="None"
        aria-label="Longest exposure time (s)"
        title="Exposure limit in seconds (empty = none)"
        defaultValue={display}
        onBlur={(e) => {
          const raw = e.target.value.trim();
          if (raw === "") {
            setArcMaxExposureS(null);
            return;
          }
          const next = Number(raw);
          if (Number.isFinite(next) && next > 0) setArcMaxExposureS(next);
          else e.target.value = display;
        }}
      />
    </Group>
  );
}

function StudySettings() {
  const app = useApp();
  const { activePack, busy, coordinationPairs, findSettings, mode, studyId, tccBusy, tccCurrents } = app;
  if (mode === "arc") return <><FaultSettings type={false} /><ArcFlashOptionsSettings /></>;
  if (mode === "lf") return <LoadFlowSettings />;
  if (mode === "all" && (studyId === "breaker_duty" || studyId === "motor_starting")) return <FaultSettings />;
  if (mode === "sc") {
    const ansi = isAnsiPack(activePack?.id ?? app.packId);
    return <>
      <FaultSettings />
      <ShortCircuitOptionsSettings ansi={ansi} />
    </>;
  }
  if (mode === "tcc" && coordinationPairs.length > 0) return <Group label="Coordination"><Tool icon="tidy" label="Find Settings" disabled={busy || tccBusy || !Object.keys(tccCurrents.pairs).length} title="Raise upstream time dials until every pair keeps its margin" onClick={findSettings} /></Group>;
  return null;
}

