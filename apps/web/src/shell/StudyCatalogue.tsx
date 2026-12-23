import { useState } from "react";
import { useApp } from "../app/controller";
import { studyLabel } from "../model/i18n";
import { STUDY_ACTIONS, type StudyActionId } from "../model/studies";
import type { Mode } from "../store";

type Entry = StudyActionId | { mode: Mode; label: string; description: string };
const GROUPS: Array<[string, Entry[]]> = [
  ["Is the network healthy?", [{ mode: "lf", label: "Load flow", description: "Voltages, loadings and losses" }, "run_contingency", "unbalanced_lf", "opendss_lf", "run_time_series", "dc_load_flow", "check_model", "explain", "areas"]],
  ["Is it safe under fault?", [{ mode: "sc", label: "Short circuit", description: "IEC 60909 and ANSI C37.010 fault currents" }, { mode: "tcc", label: "Coordination", description: "Time-current curves and margins" }, "arc_flash", "breaker_duty", "earthing_ieee80"]],
  ["Does it stay stable?", ["run_dynamics", "dynamics_andes", "emt_smib", "pv_curve", "qv_curve"]],
  ["Is the power clean?", ["harmonic_scan", "ieee519", "motor_starting"]],
  ["What size should it be?", ["cable_sizing", "dc_system", "line_constants"]],
  ["How do we run and grow it?", ["run_opf", "scopf", "hosting_capacity", "pypsa_der", "reliability", "flow_sensitivities", "voltage_sensitivities", "scale_loads"]],
];
/** Every study the solver offers must be listed; guarded by a test. */
export const CATALOGUED = GROUPS.flatMap(([, entries]) => entries.filter((entry): entry is StudyActionId => typeof entry === "string"));

export function StudyCatalogue() {
  const { enterMode, lang, setStudyId, showPage, studyId } = useApp();
  const [query, setQuery] = useState("");
  const needle = query.trim().toLowerCase();
  const groups = GROUPS.map(([title, entries]) => ({
    title,
    rows: entries.map((entry) => {
      if (typeof entry !== "string") return { id: entry.mode as string, label: entry.label, description: entry.description, open: () => (entry.mode === "lf" || entry.mode === "sc" ? showPage(entry.mode) : enterMode(entry.mode)) };
      const study = STUDY_ACTIONS.find((item) => item.id === entry)!;
      return { id: entry as string, label: studyLabel(entry, study.label, lang), description: study.description, open: () => (entry === "arc_flash" ? enterMode("arc") : setStudyId(entry)) };
    }).filter((row) => `${row.label} ${row.description}`.toLowerCase().includes(needle)),
  })).filter((group) => group.rows.length);
  return (
    <div className="catalogue">
      <div className="catalogue-head"><h1>All studies</h1><input type="search" aria-label="Filter studies" placeholder="Filter studies" value={query} onChange={(event) => setQuery(event.target.value)} /></div>
      <div className="catalogue-cols">
        {groups.map((group) => (
          <section key={group.title}>
            <h2>{group.title}</h2>
            {group.rows.map((row) => (
              <button key={row.id} type="button" className="study-row" data-study={row.id} aria-pressed={studyId === row.id} onClick={row.open}><b>{row.label}</b><span>{row.description}</span></button>
            ))}
          </section>
        ))}
      </div>
      {!groups.length && <p className="empty">No study matches “{query}”.</p>}
    </div>
  );
}
