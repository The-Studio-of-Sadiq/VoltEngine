import { useApp } from "../app/controller";
import { studyLabel } from "../model/i18n";
import { STUDY_ACTIONS, type FaultCase, type FaultType } from "../model/studies";
import type { Mode } from "../store";

export const MODES: Array<[Mode, string]> = [
  ["build", "Build"], ["lf", "Load flow"], ["sc", "Short circuit"], ["tcc", "Coordination"], ["arc", "Arc flash"], ["all", "All studies"],
];

function Segments<T extends string>({ label, value, options, onPick }: { label: string; value: T; options: Array<[T, string]>; onPick: (value: T) => void }) {
  return (
    <div className="segments" role="group" aria-label={label}>
      {options.map(([id, text]) => <button key={id} type="button" aria-pressed={value === id} onClick={() => onPick(id)}>{text}</button>)}
    </div>
  );
}

export function StudyBar() {
  const {
    addNote, autoLayout, busy, coordinationPairs, enterMode, faultCase, faultType, findSettings, lang, mode, redo, relays, runAnalysis, runMode,
    runStudy, setFaultCase, setFaultType, studyId, tccBusy, tccCurrents, undo,
  } = useApp();
  const working = busy || tccBusy;
  const run = (text: string, disabled = false) => (
    <button type="button" className="primary-button" disabled={working || disabled} onClick={() => runMode(mode === "build" ? "lf" : mode)}>
      {working ? "Running…" : text} <kbd>F5</kbd>
    </button>
  );
  const study = STUDY_ACTIONS.find((item) => item.id === studyId);
  const level = (after?: (value: FaultCase) => void) => <Segments<FaultCase> label="Fault level" value={faultCase} options={[["max", "Max"], ["min", "Min"]]} onPick={(value) => { setFaultCase(value); after?.(value); }} />;
  const type = (after?: (value: FaultType) => void) => <Segments<FaultType> label="Fault type" value={faultType} options={[["3ph", "3-phase"], ["2ph", "2-phase"], ["1ph", "Earth fault"]]} onPick={(value) => { setFaultType(value); after?.(value); }} />;
  return (
    <nav className="study-bar" aria-label="Studies">
      {MODES.map(([id, label]) => (
        <button key={id} type="button" className="mode-tab" data-mode={id} aria-pressed={mode === id} onClick={() => enterMode(id)}>{label}</button>
      ))}
      <div className="study-params">
        {mode === "build" && <>
          <button type="button" className="toolbar-btn" onClick={undo} title="Undo (Ctrl Z)">Undo</button>
          <button type="button" className="toolbar-btn" onClick={redo} title="Redo (Ctrl Y)">Redo</button>
          <button type="button" className="toolbar-btn" onClick={addNote}>Add note</button>
          <button type="button" className="toolbar-btn" disabled={busy} onClick={() => void autoLayout()}>Tidy layout</button>
          {run("Run load flow")}
        </>}
        {mode === "lf" && run("Run load flow")}
        {mode === "sc" && <>
          {type((fault) => void runStudy("short-circuit", { fault }))}
          {level((value) => void runStudy("short-circuit", { faultCase: value }))}
          {run("Run")}
        </>}
        {mode === "tcc" && <>
          {coordinationPairs.length > 0 && <button type="button" className="toolbar-btn" disabled={working || !Object.keys(tccCurrents.amps).length} onClick={findSettings} title="Raise upstream time dials until every pair keeps its margin">Find settings</button>}
          {run("Check", !relays.length)}
        </>}
        {mode === "arc" && <><span className="study-note">IEEE 1584-2018, electrodes VCB</span>{level((value) => void runAnalysis("arc_flash", { faultCase: value }))}{run("Run")}</>}
        {mode === "all" && (studyId === "breaker_duty" || studyId === "motor_starting") && <>{type()}{level()}</>}
        {mode === "all" && run(`Run ${study ? studyLabel(study.id, study.label, lang) : ""}`)}
      </div>
    </nav>
  );
}
