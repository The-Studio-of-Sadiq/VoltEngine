import { useState } from "react";
import { useApp } from "../app/controller";
import { useEditor } from "../store";
import { arcTone } from "../model/annotate";
import type { Mode } from "../store";
import { AnsiDuty } from "../panels/AnsiDuty";
import { StudyResultTab } from "../panels/StudyResultTab";
import { CoordinationTable } from "./CoordinationTable";
import { BranchLoading, BreakerDuties, BusVoltages, FaultCurrents, LogList, num, Problems, Row } from "./StudyTables";
import { nameOf, useStudySummary } from "./useStudySummary";
import { ResizeHandle } from "./ResizeHandle";

const TITLES = { build: "", lf: "Load flow results", sc: "Fault currents", tcc: "Protection devices", arc: "Arc flash hazard", all: "Study result" } as const;

/** Results under the drawing. Load flow and short circuit have a page of their own, so there they start folded. */
export function Dock() {
  const { activeTab, busy, downloadArcLabels, mode, overlays, setActiveTab, violations } = useApp();
  const { workspace, setPanelSize, collapsePanel } = useEditor((state) => ({ workspace: state.workspace, setPanelSize: state.setPanelSize, collapsePanel: state.collapsePanel }));
  const [shown, setShown] = useState<Partial<Record<Mode, boolean>>>({});
  const open = shown[mode] ?? (mode !== "lf" && mode !== "sc");
  const show = (tab: typeof activeTab) => { setActiveTab(tab); setShown({ ...shown, [mode]: true }); };
  const { stale, summary } = useStudySummary(() => show("Problems"));
  const arc = overlays.arc_flash?.data;
  const collapsedDock = workspace.collapsed.dock;

  return (
    <section className={`dock mode-${mode}${open ? "" : " min"}${stale ? " stale" : ""}${collapsedDock ? " collapsed" : ""}`} aria-label="Results">
      <div className="dock-head">
        <div className="drawer-tabs" role="tablist">
          {([["Results", TITLES[mode]], ["Problems", violations.length ? `Problems ${violations.length}` : "Problems"], ["Log", "Log"]] as const).map(([id, label]) => (
            <button key={id} type="button" role="tab" data-tab={id} aria-selected={activeTab === id} onClick={() => show(id)}>{label}</button>
          ))}
        </div>
        <span className="study-status" role="status">{summary}</span>
        {mode === "arc" && !!arc?.length && <button type="button" className="toolbar-btn" disabled={busy} onClick={() => void downloadArcLabels()}>NFPA 70E labels (PDF)</button>}
        <button type="button" className="icon-button" aria-label={open ? "Collapse table" : "Expand table"} aria-expanded={open} onClick={() => setShown({ ...shown, [mode]: !open })}>
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d={open ? "M3 5l4 4 4-4" : "M3 9l4-4 4 4"} /></svg>
        </button>
        <button type="button" className="icon-button" aria-label={collapsedDock ? "Expand results area" : "Collapse results area"} title={collapsedDock ? "Expand results area" : "Collapse results area"} onClick={() => collapsePanel("dock", !collapsedDock)}>
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">{collapsedDock ? <polyline points="10 4 6 8 10 12" /> : <polyline points="4 4 8 8 4 12" />}</svg>
        </button>
      </div>
      {open && !collapsedDock && <div className="dock-body">
        {activeTab === "Log" ? <LogList />
          : activeTab === "Problems" ? <Problems />
          : mode === "lf" ? (overlays.load_flow ? <><BusVoltages /><BranchLoading /></> : <p className="empty">Voltages, loadings and losses appear here and on the drawing after a run.</p>)
          : mode === "sc" ? (overlays.short_circuit ? <><FaultCurrents /><BreakerDuties /><AnsiDuty /></> : <p className="empty">Fault currents and breaker duties appear here and on the drawing after a run.</p>)
          : mode === "arc" ? <ArcTable />
          : mode === "tcc" ? <CoordinationTable />
          : <StudyResultTab />}
      </div>}
      <ResizeHandle axis="y" size={workspace.dockHeight} onResize={(next) => setPanelSize("dock", next)} onReset={() => setPanelSize("dock", 204)} />
    </section>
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
