import type { ReactNode } from "react";
import { useApp, type PageId } from "../../app/controller";
import { elementName, records } from "../../app/helpers";
import { breakerDuty, fixed, volts } from "../../model/annotate";
import type { ElementKind, Grid } from "../../model/flow";
import { voltageTone, type ResultTone } from "../../model/results";
import { AnsiDuty } from "../../panels/AnsiDuty";
import { DataSheet } from "../DataSheet";
import { BranchLoading, BreakerDuties, BusVoltages, FaultCurrents, LogList, Problems, TONE_WORD } from "../StudyTables";
import { useStudySummary } from "../useStudySummary";
import { BomPage } from "./BomPage";
import { CasesPage } from "./CasesPage";

export type Figure = { label: string; value: string | null; tone?: ResultTone; none?: string };

/** Title, three figures, tables, and the way back to the drawing: the frame every page shares. */
export function PageFrame({ title, subtitle, status, figures, note, stale, children }: { title: string; subtitle: string; status?: ReactNode; figures?: Figure[]; note?: ReactNode; stale?: boolean; children: ReactNode }) {
  const { showDiagram } = useApp();
  return (
    <article className={`page${stale ? " stale" : ""}`} aria-label={title}>
      <header><div><h1>{title}</h1><p>{subtitle}</p></div>{status !== undefined && <span className="study-status" role="status">{status}</span>}</header>
      {figures && <div className="figures">{figures.map(({ label, none, tone = "normal", value }) => <div className="figure" key={label}><span>{label}</span><b className={value == null ? "none" : tone} title={value ?? undefined}>{value ?? none}</b></div>)}</div>}
      {children}
      <footer><span>{note}</span><button type="button" className="back-button" onClick={showDiagram}><span aria-hidden="true">←</span>Back to diagram</button></footer>
    </article>
  );
}
export const Card = ({ title, tools, children }: { title: string; tools?: ReactNode; children: ReactNode }) => (
  <section className="page-card"><h2>{title}{tools && <span className="page-tools">{tools}</span>}</h2><div className="table-wrap">{children}</div></section>
);

export const branchCount = (grid: Grid) => (grid.lines?.length ?? 0) + (grid.transformers?.length ?? 0) + (grid.transformers3w?.length ?? 0);
export const voltageLevels = (grid: Grid) => [...new Set((grid.buses ?? []).map((bus) => bus.vn_kv))].sort((a, b) => b - a);
export function useHertz() {
  const { activePack, grid } = useApp();
  return `${grid.frequency_hz ?? activePack?.frequency_hz ?? 50} Hz`;
}

export function Page({ id }: { id: PageId }) {
  switch (id) {
    case "overview": return <Overview />;
    case "lf": return <LoadFlowPage />;
    case "sc": return <ShortCircuitPage />;
    case "bom": return <BomPage />;
    case "data": return <DataPage />;
    case "cases": return <CasesPage />;
    case "log": return <PageFrame title="Activity log" subtitle="What the app did in this session"><Card title="Messages"><LogList /></Card></PageFrame>;
  }
}

const INVENTORY: Array<[string, ElementKind[]]> = [
  ["Busbars", ["bus"]], ["Connection points", ["bus"]], ["Transformers", ["transformer", "transformer3w"]], ["Cables and lines", ["line"]], ["Sources", ["external_grid", "generator", "storage"]],
  ["Solar PV", ["pv"]], ["Loads", ["load", "motor"]], ["Capacitor banks", ["shunt"]], ["Breakers", ["switch"]], ["Disconnectors", ["switch"]], ["Other switches", ["switch"]],
];
const NAMED = 6;

function Overview() {
  const { activePack, checked, grid, packId, violations } = useApp();
  const hertz = useHertz();
  const levels = voltageLevels(grid);
  const switchesById = new Map((grid.switches ?? []).map((item) => [item.id, item]));
  const busesById = new Map((grid.buses ?? []).map((item) => [item.id, item]));
  const rows = INVENTORY.map(([label, kinds]) => {
    let items = kinds.flatMap((kind) => records(grid, kind));
    if (label === "Busbars") items = items.filter((item) => busesById.get(item.id)?.kind !== "node");
    else if (label === "Connection points") items = items.filter((item) => busesById.get(item.id)?.kind === "node");
    else if (label === "Breakers") items = items.filter((item) => {
      const kind = switchesById.get(item.id)?.kind;
      return !kind || kind === "CB";
    });
    else if (label === "Disconnectors") items = items.filter((item) => switchesById.get(item.id)?.kind === "DS");
    else if (label === "Other switches") items = items.filter((item) => {
      const kind = switchesById.get(item.id)?.kind;
      return !!kind && kind !== "CB" && kind !== "DS";
    });
    return { label, items };
  }).filter(({ items }) => items.length);
  return (
    <PageFrame title={grid.name || grid.id} note="Open the diagram to select equipment and edit its properties."
      subtitle={[levels.length ? `${(levels.length > 3 ? [levels[0], levels[levels.length - 1]] : levels).map(volts).join(levels.length > 3 ? " to " : " / ")} network` : "", activePack?.title ?? packId, hertz].filter(Boolean).join("  ·  ")}
      figures={[
        { label: "Buses", value: String(grid.buses?.length ?? 0) }, { label: "Branches", value: String(branchCount(grid)) },
        { label: "Violations", value: checked ? String(violations.length) : null, none: "Not checked yet", tone: violations.some((item) => item.severity === "critical") ? "critical" : violations.length ? "warning" : "normal" },
      ]}>
      <Card title="Model inventory">
        <table>
          <thead><tr><th>Category</th><th>In model</th><th>Equipment</th></tr></thead>
          <tbody>
            {rows.map(({ label, items }) => <tr key={label}><td>{label}</td><td>{items.length}</td><td className="wrap">{items.slice(0, NAMED).map(elementName).join(", ")}{items.length > NAMED ? ` and ${items.length - NAMED} more` : ""}</td></tr>)}
            {!rows.length && <tr><td colSpan={3}>The drawing is empty.</td></tr>}
          </tbody>
        </table>
      </Card>
    </PageFrame>
  );
}

function LoadFlowPage() {
  const { grid, overlays, selectedId, violations } = useApp();
  const hertz = useHertz();
  const { stale, summary } = useStudySummary(() => document.getElementById("problems")?.scrollIntoView({ behavior: "smooth" }));
  const data = overlays.load_flow?.data;
  const solved = (grid.buses ?? []).filter((bus) => Number.isFinite(data?.buses?.[bus.id]?.vm_pu));
  const off = (id: string) => Math.abs(data!.buses![id].vm_pu - 1);
  const picked = solved.find((bus) => bus.id === selectedId);
  const bus = picked ?? [...solved].sort((a, b) => off(b.id) - off(a.id))[0];
  const vm = bus && data?.buses?.[bus.id]?.vm_pu;
  const tone = vm == null ? "normal" : voltageTone(vm);
  return (
    <PageFrame title="Load Flow" subtitle={`${grid.name || grid.id}  ·  ${hertz}`} status={summary} stale={stale} note="Click a row to see that bus in the figures above. The diagram shows the same results."
      figures={[
        { label: picked ? "Selected bus" : "Bus furthest from nominal", value: bus ? bus.name || bus.id : null, none: "No result" },
        { label: "Voltage", value: vm == null ? null : `${fixed(vm, 3)} pu`, none: "No result", tone },
        { label: "Bus status", value: vm == null ? null : TONE_WORD[tone], none: "No result", tone },
      ]}>
      <Card title="Bus voltages"><BusVoltages /></Card>
      {data && branchCount(grid) > 0 && <Card title="Branch loading"><BranchLoading /></Card>}
      {violations.length > 0 && <div id="problems"><Card title={`Outside limits (${violations.length})`}><Problems /></Card></div>}
    </PageFrame>
  );
}

function ShortCircuitPage() {
  const { ansiRows, grid, overlays, selectedId, violations } = useApp();
  const hertz = useHertz();
  const { stale, summary } = useStudySummary(() => undefined);
  const faults = overlays.short_circuit?.data.short_circuit;
  const solved = (grid.buses ?? []).filter((bus) => faults?.[bus.id]?.ikss_ka != null);
  const picked = solved.find((bus) => bus.id === selectedId);
  const bus = picked ?? [...solved].sort((a, b) => faults![b.id].ikss_ka! - faults![a.id].ikss_ka!)[0];
  const fault = bus && faults?.[bus.id];
  const duty = bus && (grid.switches ?? []).filter((sw) => sw.bus === bus.id).flatMap((sw) => breakerDuty(sw, fault) ?? []).sort((a, b) => b.used - a.used)[0];
  return (
    <PageFrame title="Short Circuit" subtitle={`${grid.name || grid.id}  ·  ${hertz}`} status={summary} stale={stale} note="Fault type and level are in the ribbon above. The diagram shows the fault path."
      figures={[
        { label: picked ? "Selected bus" : "Bus with the highest fault current", value: bus ? bus.name || bus.id : null, none: "No result" },
        { label: "Short-circuit current (I″k)", value: fault?.ikss_ka == null ? null : `${fixed(fault.ikss_ka, 1)} kA`, none: "No result" },
        { label: "Highest breaker duty at this bus", value: duty ? duty.makingUnchecked ? `${fixed(duty.used, 0)} %, making not checked` : `${fixed(duty.used, 0)} % of ${duty.limitedByMaking ? "making" : "breaking"} rating` : null, none: fault ? "No rated breaker" : "No result", tone: duty?.makingUnchecked && duty.tone === "normal" ? "warning" : duty?.tone },
      ]}>
      <Card title="Fault currents">{faults ? <FaultCurrents /> : <p className="empty">Fault currents appear here after a run.</p>}</Card>
      {faults && <Card title="Breaker duty"><BreakerDuties /></Card>}
      {ansiRows.length > 0 && <section className="page-card"><AnsiDuty /></section>}
      {violations.length > 0 && <Card title={`Outside limits (${violations.length})`}><Problems /></Card>}
    </PageFrame>
  );
}

function DataPage() {
  const { currentFileName, grid } = useApp();
  const hertz = useHertz();
  return (
    <PageFrame title="Model data" subtitle={`${currentFileName ?? grid.name ?? grid.id}  ·  Type into a cell to change the model`} note="Enter saves a cell. Ctrl Z undoes it."
      figures={[{ label: "System frequency", value: hertz }, { label: "Bus count", value: String(grid.buses?.length ?? 0) }, { label: "Branch count", value: String(branchCount(grid)) }]}>
      <Card title="Equipment data"><DataSheet /></Card>
    </PageFrame>
  );
}
