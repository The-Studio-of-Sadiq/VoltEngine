import { useState, type ReactNode } from "react";
import { useApp } from "../app/controller";
import { arcTone, breakerDuty, fixed, power } from "../model/annotate";
import { checkPair } from "../model/coordination";
import { loadingTone, voltageTone } from "../model/results";
import { AnsiDuty } from "../panels/AnsiDuty";
import { StudyResultTab } from "../panels/StudyResultTab";
import { CoordinationTable } from "./CoordinationTable";
import { DataSheet } from "./DataSheet";
import { Meter, VoltageBand } from "./Gauges";
import { useNotes } from "./useNotes";

const TITLES = { build: "Model data", lf: "Load flow results", sc: "Fault currents", tcc: "Protection devices", arc: "Arc flash hazard", all: "Study result" } as const;
const FAULTS: Record<string, string> = { "3ph": "Three-phase", "2ph": "Two-phase", "1ph": "Line-to-earth" };
const LEVELS: Record<string, string> = { max: "maximum", min: "minimum" };
const num = (value: number | null | undefined, digits: number) => (value == null || !Number.isFinite(value) ? "" : fixed(value, digits));

export function Dock() {
  const app = useApp();
  const { activeTab, analysis, analysisStale, arcCase, busy, coordinationPairs, elapsedLabel, faultCase, faultType, grid, logs, mode, overlays, runError, setActiveTab, tccCurrents, violations } = app;
  const { solved, stale: edited } = useNotes();
  const stale = edited || (mode === "all" && analysisStale);
  const [open, setOpen] = useState(true);
  const lf = overlays.load_flow?.data;
  const sc = overlays.short_circuit?.data;
  const arc = overlays.arc_flash?.data;

  let summary: ReactNode = null;
  if (runError) summary = <span className="critical" role="alert">{runError}</span>;
  else if (busy) summary = "Running…";
  else if (stale) summary = <span className="warning">Out of date. Press F5 to run again.</span>;
  else if ((mode === "sc" && sc && (sc.fault !== faultType || sc.case !== faultCase)) || (mode === "arc" && arc && arcCase !== faultCase)) summary = <span className="warning">{mode === "sc" && sc?.fault ? `Showing ${FAULTS[sc.fault]?.toLowerCase()}, ${LEVELS[sc.case ?? "max"]}.` : `Showing ${LEVELS[arcCase]} fault level.`} Press F5 for the new setting.</span>;
  else if (mode === "build") summary = "Type into a cell to change the model.";
  else if (mode === "lf" || mode === "sc") {
    const data = mode === "lf" ? lf : sc;
    if (!data) summary = "Not run yet. Press F5.";
    else if (!data.converged) summary = <span className="critical">{mode === "lf" ? "Load flow" : "Short circuit"} did not converge. See Problems.</span>;
    else if (mode === "sc") summary = `Short circuit converged. ${FAULTS[data.fault ?? "3ph"]}, ${LEVELS[data.case ?? "max"]}. Select a busbar to move the fault.`;
    else {
      const worst = violations.length;
      summary = <>Load flow converged in {elapsedLabel}. {worst ? <button type="button" className="link-button warning" onClick={() => setActiveTab("Problems")}>{worst} outside limits</button> : "Everything is within limits."}</>;
    }
  } else if (mode === "arc") {
    const top = arc?.reduce((a, b) => ((b.incident_energy_cal_cm2 ?? 0) > (a.incident_energy_cal_cm2 ?? 0) ? b : a), arc[0]);
    summary = top ? <>IEEE 1584-2018. Highest at {nameOf(grid.buses, top.bus_id)}, {num(top.incident_energy_cal_cm2, 1)} cal/cm².</> : solved ? "No busbar could be assessed." : "Not run yet. Press F5.";
  } else if (mode === "tcc") {
    const checks = coordinationPairs.map((pair) => checkPair(grid, pair, tccCurrents.amps));
    const bad = checks.filter((check) => check?.current && !check.ok).length;
    summary = !app.relays.length ? "Add the devices to compare." : !checks.length ? "Add a pair to check that two devices are selective." : !checks.some((check) => check?.current) ? "Fault currents not known yet. Press F5."
      : bad ? <span className="critical">{bad} of {checks.length} pairs too close</span> : "Every pair keeps its margin.";
  } else summary = analysis ? null : "Pick a study above, then press F5.";

  return (
    <section className={`dock mode-${mode}${open ? "" : " min"}${stale ? " stale" : ""}`} aria-label="Results">
      <div className="dock-head">
        <div className="drawer-tabs" role="tablist">
          {([["Results", TITLES[mode]], ["Problems", violations.length ? `Problems ${violations.length}` : "Problems"], ["Log", "Log"]] as const).map(([id, label]) => (
            <button key={id} type="button" role="tab" data-tab={id} aria-selected={activeTab === id} onClick={() => { setActiveTab(id); setOpen(true); }}>{label}</button>
          ))}
        </div>
        <span className="study-status" role="status">{summary}</span>
        {mode === "arc" && !!arc?.length && <button type="button" className="toolbar-btn" disabled={busy} onClick={() => void app.downloadArcLabels()}>NFPA 70E labels (PDF)</button>}
        <button type="button" className="icon-button" aria-label={open ? "Collapse table" : "Expand table"} aria-expanded={open} onClick={() => setOpen(!open)}>
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d={open ? "M3 5l4 4 4-4" : "M3 9l4-4 4 4"} /></svg>
        </button>
      </div>
      {open && <div className="dock-body">
        {activeTab === "Log" ? <div className="console-list">{logs.map((entry, index) => <div className={`console-line ${entry.level}`} key={`${entry.time}-${index}`}><time>{entry.time}</time><span>{entry.text}</span></div>)}</div>
          : activeTab === "Problems" ? <Problems />
          : mode === "build" ? <DataSheet />
          : mode === "lf" ? <LoadFlowTable />
          : mode === "sc" ? <><FaultTable /><AnsiDuty /></>
          : mode === "arc" ? <ArcTable />
          : mode === "tcc" ? <CoordinationTable />
          : <StudyResultTab />}
      </div>}
    </section>
  );
}

const nameOf = (list: Array<{ id: string; name?: string | null }> | undefined, id: string) => list?.find((item) => item.id === id)?.name || id;

function Row({ id, children }: { id: string; children: ReactNode }) {
  const { select, selectedId } = useApp();
  return <tr data-id={id} className={selectedId === id ? "on" : ""} onClick={() => select(id)}>{children}</tr>;
}

function Problems() {
  const { checked, select, violations } = useApp();
  if (!violations.length) return <p className="empty">{checked ? "Nothing is outside its limits." : "Press F5 to check the limits."}</p>;
  return <div className="problem-list">{violations.map((problem, index) => (
    <button key={`${problem.element}-${problem.rule}-${index}`} type="button" className="problem-row" onClick={() => select(problem.element)}>
      <span className={problem.severity === "critical" ? "critical" : "warning"}>{problem.severity}</span><b>{problem.element}</b><span>{problem.message}</span>
    </button>
  ))}</div>;
}

function LoadFlowTable() {
  const { grid, overlays } = useApp();
  const data = overlays.load_flow?.data;
  if (!data) return <p className="empty">Voltages, loadings and losses appear here and on the drawing after a run.</p>;
  const branches = [...(grid.transformers ?? []), ...(grid.transformers3w ?? [])].map((item) => ({ id: item.id, name: item.name || item.id, row: data.transformers?.[item.id] }))
    .concat((grid.lines ?? []).map((item) => ({ id: item.id, name: item.name || item.id, row: data.lines?.[item.id] })));
  const kilo = (mega: number | null | undefined, base: "W" | "var") => { if (mega == null || !Number.isFinite(mega)) return ""; const p = power(mega, base); return `${p.value} ${p.unit}`; };
  return (
    <table>
      <thead><tr><th>Element</th><th>Against its limit</th><th className="r">Voltage, pu</th><th className="r">Loading, %</th><th className="r">Current, A</th><th className="r">Active</th><th className="r">Reactive</th><th className="r">Losses</th></tr></thead>
      <tbody>
        {(grid.buses ?? []).map((bus) => {
          const row = data.buses?.[bus.id];
          return row && <Row key={bus.id} id={bus.id}><td>{bus.name || bus.id}</td><td><VoltageBand value={row.vm_pu} /></td><td className={`r ${voltageTone(row.vm_pu)}`}>{num(row.vm_pu, 3)}</td><td /><td /><td /><td /><td /></Row>;
        })}
        {branches.map(({ id, name, row }) => row && <Row key={id} id={id}><td>{name}</td><td><Meter percent={row.loading_percent} /></td><td /><td className={`r ${loadingTone(row.loading_percent)}`}>{num(row.loading_percent, 1)}</td><td className="r">{num(row.i_ka * 1000, row.i_ka < 0.01 ? 1 : 0)}</td><td className="r">{kilo(row.p_from_mw, "W")}</td><td className="r">{kilo(row.q_from_mvar, "var")}</td><td className="r">{kilo(row.pl_mw, "W")}</td></Row>)}
      </tbody>
    </table>
  );
}

function FaultTable() {
  const { grid, overlays } = useApp();
  const faults = overlays.short_circuit?.data.short_circuit;
  if (!faults) return <p className="empty">Fault currents and breaker duties appear here and on the drawing after a run.</p>;
  return (
    <table>
      <thead><tr><th>Element</th><th>Duty against rating</th><th className="r">I″k, kA</th><th className="r">Peak, kA</th><th className="r">Breaking, kA</th><th className="r">Making, kA</th><th className="r">Used, %</th></tr></thead>
      <tbody>
        {(grid.buses ?? []).map((bus) => faults[bus.id] && <Row key={bus.id} id={bus.id}><td>{bus.name || bus.id}</td><td /><td className="r">{num(faults[bus.id].ikss_ka, 2)}</td><td className="r">{num(faults[bus.id].ip_ka, 1)}</td><td /><td /><td /></Row>)}
        {(grid.switches ?? []).map((sw) => {
          const row = faults[sw.bus];
          const duty = breakerDuty(sw, row);
          if (!duty) return null;
          return <Row key={sw.id} id={sw.id}><td>{sw.name || sw.id}</td><td><Meter percent={duty.used} /></td><td className="r">{num(row.ikss_ka, 2)}</td><td className="r">{num(row.ip_ka, 1)}</td><td className="r">{num(sw.rated_breaking_ka, 1)}</td><td className="r">{num(sw.rated_making_ka, 1)}</td><td className={`r ${duty.tone}`}>{num(duty.used, 0)}{duty.limitedByMaking ? " (making)" : ""}</td></Row>;
        })}
      </tbody>
    </table>
  );
}

function ArcTable() {
  const { grid, overlays } = useApp();
  const rows = overlays.arc_flash?.data;
  if (!rows) return <p className="empty">Incident energy and the arc flash boundary appear here and on the drawing after a run.</p>;
  return (
    <table className="arc-table">
      <thead><tr><th>Busbar</th><th className="r">Incident energy, cal/cm²</th><th className="r">PPE category</th><th className="r">Boundary, m</th><th className="r">Arcing current, kA</th><th className="r">Working distance, mm</th><th>Notes</th></tr></thead>
      <tbody>{rows.map((row) => (
        <Row key={row.bus_id} id={row.bus_id}>
          <td>{nameOf(grid.buses, row.bus_id)}</td>
          <td className={`r ${row.incident_energy_cal_cm2 == null ? "" : arcTone(row.incident_energy_cal_cm2)}`}>{num(row.incident_energy_cal_cm2, 1)}</td>
          <td className="r">{row.ppe_category ?? ""}</td><td className="r">{num(row.arc_flash_boundary_mm == null ? null : row.arc_flash_boundary_mm / 1000, 2)}</td>
          <td className="r">{num(row.arcing_current_ka, 1)}</td><td className="r">{num(row.working_distance_mm, 0)}</td><td className="wrap">{row.warnings?.join(" ")}</td>
        </Row>
      ))}</tbody>
    </table>
  );
}
