import type { ReactNode } from "react";
import { useApp } from "../app/controller";
import { checkPair } from "../model/coordination";
import { num } from "./StudyTables";
import { useNotes } from "./useNotes";

const FAULTS: Record<string, string> = { "3ph": "Three-phase", "2ph": "Two-phase", "1ph": "Line-to-earth" };
const LEVELS: Record<string, string> = { max: "maximum", min: "minimum" };
export const nameOf = (list: Array<{ id: string; name?: string | null }> | undefined, id: string) => list?.find((item) => item.id === id)?.name || id;

/** One line on how the study on screen went, and whether it is out of date. */
export function useStudySummary(onProblems: () => void): { summary: ReactNode; stale: boolean } {
  const app = useApp();
  const { analysis, analysisStale, arcCase, arcExposure, arcMaxExposureS, busy, coordinationPairs, elapsedLabel, faultCase, faultType, grid, mode, overlays, runError, tccCurrents, violations } = app;
  const { solved, stale: edited } = useNotes();
  const stale = edited || (mode === "all" && analysisStale);
  const lf = overlays.load_flow?.data;
  const sc = overlays.short_circuit?.data;
  const arc = overlays.arc_flash?.data;

  let summary: ReactNode = null;
  if (runError) summary = <span className="critical" role="alert">{runError}</span>;
  else if (busy) summary = "Running…";
  else if (stale) summary = <span className="warning">Out of date. Press F5 to run again.</span>;
  else if ((mode === "sc" && sc && (sc.fault !== faultType || sc.case !== faultCase)) || (mode === "arc" && arc && (arcCase !== faultCase || arcExposure !== arcMaxExposureS))) summary = <span className="warning">{mode === "sc" && sc?.fault ? `Showing ${FAULTS[sc.fault]?.toLowerCase()}, ${LEVELS[sc.case ?? "max"]}.` : `Showing ${LEVELS[arcCase]} fault level${arcExposure != null ? `, ${arcExposure} s limit` : ""}.`} Press F5 for the new setting.</span>;
  else if (mode === "lf" || mode === "sc") {
    const data = mode === "lf" ? lf : sc;
    if (!data) summary = "Not run yet. Press F5.";
    else if (!data.converged) summary = <span className="critical">{mode === "lf" ? "Load flow" : "Short circuit"} did not converge. See Problems.</span>;
    else if (mode === "sc") summary = `Short circuit converged. ${FAULTS[data.fault ?? "3ph"]}, ${LEVELS[data.case ?? "max"]}. Select a busbar to move the fault.`;
    else {
      const worst = violations.length;
      summary = <>Load flow converged in {elapsedLabel}. {worst ? <button type="button" className="link-button warning" onClick={() => onProblems()}>{worst} outside limits</button> : "Everything is within limits."}</>;
    }
  } else if (mode === "arc") {
    const arcMessages = overlays.arc_flash?.messages ?? [];
    const rated = arc?.filter((row) => row.incident_energy_cal_cm2 != null) ?? [];
    const top = rated.reduce((a, b) => ((b.incident_energy_cal_cm2 ?? 0) > (a.incident_energy_cal_cm2 ?? 0) ? b : a), rated[0]);
    const headline = top ? <>IEEE 1584-2018. Highest at {nameOf(grid.buses, top.bus_id)}, {num(top.incident_energy_cal_cm2, 1)} cal/cm².</> : solved ? "No busbar could be assessed." : "Not run yet. Press F5.";
    summary = arcMessages.length ? <><span className="warning">{arcMessages[0]}</span> {headline}</> : headline;
  } else if (mode === "tcc") {
    const checks = coordinationPairs.map((pair) => checkPair(grid, pair, tccCurrents.pairs));
    const known = checks.filter((check) => check?.known).length;
    const bad = checks.filter((check) => check?.known && !check.ok).length;
    const unknown = checks.length - known;
    summary = !app.relays.length ? "Add the devices to compare." : !checks.length ? "Add a pair to check that two devices are selective." : !tccCurrents.key ? "Fault currents not known yet. Press F5."
      : bad && unknown ? <><span className="critical">{bad} of {checks.length} pairs are not selective.</span> <span className="warning">{unknown} of {checks.length} pairs could not be checked. See the table.</span></>
        : bad ? <span className="critical">{bad} of {checks.length} pairs are not selective.</span>
          : unknown ? <span className="warning">{unknown} of {checks.length} pairs could not be checked. See the table.</span>
            : "Every pair keeps its margin.";
  } else summary = analysis ? null : "Pick a study above, then press F5.";
  return { summary, stale };
}
