import { useState } from "react";
import { useApp } from "../app/controller";
import { useEditor } from "../store";
import { arcClearingInfo, arcTone } from "../model/annotate";
import type { Mode } from "../store";
import { AnsiDuty } from "../panels/AnsiDuty";
import { StudyResultTab } from "../panels/StudyResultTab";
import { CoordinationTable } from "./CoordinationTable";
import { BranchLoading, BreakerDuties, BusVoltages, FaultCurrents, LogList, num, Problems } from "./StudyTables";
import { DataTable, type Column } from "./DataTable";
import { nameOf, useStudySummary } from "./useStudySummary";
import { ResizeHandle } from "./ResizeHandle";

const TITLES = { build: "", lf: "Load flow results", sc: "Fault currents", tcc: "Protection devices", arc: "Arc flash hazard", all: "Study result" } as const;

/** Results under the drawing. Load flow and short circuit have a page of their own, so there they start folded. */
export function Dock() {
  const { activeTab, busy, downloadArcLabels, mode, overlays, setActiveTab, violations } = useApp();
  const workspace = useEditor((state) => state.workspace);
  const setPanelSize = useEditor((state) => state.setPanelSize);
  const collapsePanel = useEditor((state) => state.collapsePanel);
  const [shown, setShown] = useState<Partial<Record<Mode, boolean>>>({});
  const collapsedDock = workspace.collapsed.dock;
  const open = !collapsedDock && (shown[mode] ?? (mode !== "lf" && mode !== "sc"));
  const show = (tab: typeof activeTab) => { setActiveTab(tab); setShown({ ...shown, [mode]: true }); if (collapsedDock) collapsePanel("dock", false); };
  const { stale, summary } = useStudySummary(() => show("Problems"));
  const arc = overlays.arc_flash?.data;

  return (
    <section className={`dock mode-${mode}${open ? "" : " min"}${stale ? " stale" : ""}`} aria-label="Results">
      <div className="dock-head">
        <div className="drawer-tabs" role="tablist">
          {([["Results", TITLES[mode]], ["Problems", violations.length ? `Problems ${violations.length}` : "Problems"], ["Log", "Log"]] as const).map(([id, label]) => (
            <button key={id} type="button" role="tab" data-tab={id} aria-selected={activeTab === id} onClick={() => show(id)}>{label}</button>
          ))}
        </div>
        <span className="study-status" role="status">{summary}</span>
        {mode === "arc" && !!arc?.length && <button type="button" className="toolbar-btn" disabled={busy} onClick={() => void downloadArcLabels()}>NFPA 70E labels (PDF)</button>}
        <button type="button" className="icon-button" aria-label={open ? "Collapse table" : "Expand table"} aria-expanded={open} onClick={() => { setShown({ ...shown, [mode]: !open }); if (collapsedDock) collapsePanel("dock", false); }}>
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d={open ? "M3 5l4 4 4-4" : "M3 9l4-4 4 4"} /></svg>
        </button>
      </div>
      {open && <div className="dock-body">
        {activeTab === "Log" ? <LogList />
          : activeTab === "Problems" ? <Problems />
          : mode === "lf" ? (overlays.load_flow ? <><BusVoltages /><BranchLoading /></> : <p className="empty">Voltages, loadings and losses appear here and on the drawing after a run.</p>)
          : mode === "sc" ? (overlays.short_circuit ? <><FaultCurrents /><BreakerDuties /><AnsiDuty /></> : <p className="empty">Fault currents and breaker duties appear here and on the drawing after a run.</p>)
          : mode === "arc" ? <><ArcMessages /><ArcTable /></>
          : mode === "tcc" ? <CoordinationTable />
          : <StudyResultTab />}
      </div>}
      <ResizeHandle edge="top" size={workspace.dockHeight} onResize={(next) => setPanelSize("dock", next)} onReset={() => setPanelSize("dock", 204)} />
    </section>
  );
}

function ArcMessages() {
  const { overlays } = useApp();
  const messages = overlays.arc_flash?.messages ?? [];
  if (!messages.length) return null;
  return <ul className="analysis-summary">{messages.map((msg, i) => <li key={i}>{msg}</li>)}</ul>;
}

function ArcTable() {
  const { grid, overlays } = useApp();
  const rows = (overlays.arc_flash?.data ?? []).map((row) => ({ ...row, key: row.bus_id }));
  const finite = (value: number | null | undefined) => (typeof value === "number" && Number.isFinite(value) ? value : -Infinity);
  const notes = (row: (typeof rows)[number]) => [row.error, ...(row.warnings ?? [])].filter(Boolean).join(" ");
  const boundary = (row: (typeof rows)[number]) => (row.arc_flash_boundary_mm == null ? null : row.arc_flash_boundary_mm / 1000);
  const columns: Column<(typeof rows)[number]>[] = [
    { key: "bus", label: "Busbar", render: (r) => nameOf(grid.buses, r.bus_id), text: (r) => nameOf(grid.buses, r.bus_id), value: (r) => String(r.bus_id) },
    { key: "energy", label: "Incident energy, cal/cm²", render: (r) => num(r.incident_energy_cal_cm2, 1), text: (r) => num(r.incident_energy_cal_cm2, 1), value: (r) => finite(r.incident_energy_cal_cm2), numeric: true, tone: (r) => (r.incident_energy_cal_cm2 == null ? "" : arcTone(r.incident_energy_cal_cm2)) },
    { key: "ppe", label: "PPE category", render: (r) => r.ppe_category ?? "", text: (r) => String(r.ppe_category ?? ""), value: (r) => String(r.ppe_category ?? "") },
    { key: "boundary", label: "Boundary, m", render: (r) => num(boundary(r), 2), text: (r) => num(boundary(r), 2), value: (r) => finite(boundary(r)), numeric: true },
    { key: "current", label: "Arcing current, kA", render: (r) => num(r.arcing_current_ka, 1), text: (r) => num(r.arcing_current_ka, 1), value: (r) => finite(r.arcing_current_ka), numeric: true },
    { key: "clearing", label: "Clearing time", render: (r) => arcClearingInfo(r).text, text: (r) => arcClearingInfo(r).text, value: (r) => finite(arcClearingInfo(r).timeS), numeric: true },
    { key: "distance", label: "Working distance, mm", render: (r) => num(r.working_distance_mm, 0), text: (r) => num(r.working_distance_mm, 0), value: (r) => finite(r.working_distance_mm), numeric: true },
    { key: "notes", label: "Notes", render: notes, text: notes, value: notes },
  ];
  return <DataTable columns={columns} rows={rows} rowId={(r) => r.key} rowTone={(r) => (r.incident_energy_cal_cm2 == null ? "" : arcTone(r.incident_energy_cal_cm2))} className="arc-table" caption="Arc flash" empty="No arc flash results on this drawing." />;
}
