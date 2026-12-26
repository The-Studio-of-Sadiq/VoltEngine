import { useState } from "react";
import { useApp } from "../../app/controller";
import { fixed } from "../../model/annotate";
import type { ComparedValue } from "../../model/caseResults";
import { studyName } from "../../model/studyNames";
import { DataTable, type Column } from "../DataTable";
import { Card, PageFrame } from "./Page";

type Compared = { id: string; what: string; digits: number } & ComparedValue;

/** Every saved case with its last answer; run them together, then set two side by side. */
export function CasesPage() {
  const { cancelCases, caseResultFor, cases, compareCaseResults, grid, openCase, runAllCases, runAllProgress } = useApp();
  const [picked, setPicked] = useState<[string, string]>(["", ""]);
  const [changedOnly, setChangedOnly] = useState(true);
  const running = runAllProgress.total > 0;
  const solvable = cases.filter((item) => !item.scenario_missing && (item.study_type === "load_flow" || item.study_type === "short_circuit" || item.study_type === "arc_flash"));
  const solved = solvable.filter((item) => caseResultFor(item.id).result);
  const study = cases.find((item) => item.id === picked[0])?.study_type;
  const { result: compared, error } = picked[0] && picked[1] ? compareCaseResults(picked[0], picked[1]) : { result: null, error: null };
  const names = new Map([...(grid.buses ?? []), ...(grid.lines ?? []), ...(grid.transformers ?? []), ...(grid.transformers3w ?? [])].map((item) => [item.id, item.name || item.id]));
  const caseLabel = (id: string) => cases.find((item) => item.id === id)?.name || id;
  const rows: Compared[] = !compared ? [] : ([["Voltage, pu", compared.voltages, 3], ["Loading, %", compared.loadings, 1], ["Fault current, kA", compared.faultCurrents, 2], ["Incident energy, cal/cm²", compared.incidentEnergy, 1]] as const)
    .flatMap(([what, values, digits]) => Object.entries(values).map(([id, value]) => ({ id, what, digits, ...value })))
    .filter((row) => (row.a != null || row.b != null) && (!changedOnly || (row.difference == null ? row.changed : Math.abs(row.difference) >= 0.5 * 10 ** -row.digits)));
  const missing = study === "arc_flash" ? "not assessed" : "no supply";
  const show = (value: number | null, digits: number) => (value == null ? missing : fixed(value, digits));
  const columns: Column<Compared>[] = [
    { key: "name", label: "Equipment", render: (r) => names.get(r.id) ?? r.id, text: (r) => names.get(r.id) ?? r.id, value: (r) => names.get(r.id) ?? r.id },
    { key: "what", label: "Value", render: (r) => r.what, text: (r) => r.what, value: (r) => r.what },
    { key: "a", label: caseLabel(picked[0]), render: (r) => show(r.a, r.digits), text: (r) => show(r.a, r.digits), value: (r) => r.a ?? -Infinity, numeric: true },
    { key: "b", label: caseLabel(picked[1]), render: (r) => show(r.b, r.digits), text: (r) => show(r.b, r.digits), value: (r) => r.b ?? -Infinity, numeric: true },
    { key: "difference", label: "Difference", render: (r) => (r.difference == null ? "" : `${r.difference > 0 ? "+" : ""}${fixed(r.difference, r.digits)}`), text: (r) => (r.difference == null ? "" : fixed(r.difference, r.digits)), value: (r) => (r.difference == null ? Infinity : Math.abs(r.difference)), numeric: true },
  ];
  const problem = (key: string) => { const [rule, element, severity] = key.split("|"); return `${names.get(element) ?? element}: ${rule.split(".").pop()?.replace(/_/g, " ")} (${severity})`; };

  return (
    <PageFrame title="Study cases" subtitle="Saved networks with their study and options"
      status={running ? `Running ${runAllProgress.current ?? ""}, ${runAllProgress.done} of ${runAllProgress.total}` : `${solved.length} of ${solvable.length} solved`}
      note="Results are kept while the app is open.">
      <Card title="Cases" tools={running
        ? <button type="button" className="toolbar-btn" onClick={cancelCases}>Stop after this case</button>
        : <button type="button" className="toolbar-btn" disabled={!solvable.length} onClick={() => void runAllCases(solvable.map((item) => item.id))}>Run all cases</button>}>
        {cases.length ? <table className="cases-table">
          <thead><tr><th>Case</th><th>Study</th><th>Scenario</th><th>Result</th><th className="r">Problems</th><th /></tr></thead>
          <tbody>{cases.map((item) => {
            const { fresh, reason, result } = caseResultFor(item.id);
            const count = result?.result.violations?.length ?? 0;
            return <tr key={item.id}>
              <td>{item.name || item.id}</td><td>{studyName(item.study_type)}</td><td className={item.scenario_missing ? "critical" : undefined}>{item.scenario_missing ? "missing" : item.scenario_id ?? "this session"}</td>
              <td className={result && (!fresh || !result.result.converged) ? "warning" : undefined}>{!result ? "Not run" : !result.result.converged ? "Did not converge" : fresh ? "Solved" : `Out of date: ${reason}`}</td>
              <td className={`r ${count ? "warning" : ""}`}>{result ? count : ""}</td>
              <td className="r"><button type="button" className="link-button" disabled={item.scenario_missing || running} onClick={() => void openCase(item.id)}>Open</button></td>
            </tr>;
          })}</tbody>
        </table> : <p className="empty">No study cases yet. Save the current study as a case in the project panel.</p>}
        {runAllProgress.error && <p className="empty warning">{runAllProgress.error}</p>}
      </Card>
      <Card title="Compare two cases" tools={<>
        {([0, 1] as const).map((side) => <select key={side} aria-label={side ? "Second case" : "First case"} value={picked[side]} onChange={(event) => setPicked(side ? [picked[0], event.target.value] : [event.target.value, ""])}>
          <option value="">{side ? "Second case" : "First case"}</option>
          {solved.filter((item) => !side || (item.id !== picked[0] && item.study_type === study)).map((item) => <option key={item.id} value={item.id}>{item.name || item.id}</option>)}
        </select>)}
        <label className="data-check"><input type="checkbox" checked={changedOnly} onChange={(event) => setChangedOnly(event.target.checked)} /> Differences only</label>
      </>}>
        {error ? <p className="empty">{error}</p> : !compared ? <p className="empty">Run the cases, then choose two of the same study.</p> : <>
          {(compared.violationsAdded.length > 0 || compared.violationsCleared.length > 0) && <div className="case-problems">
            {compared.violationsAdded.length > 0 && <p><b>New problems</b> {compared.violationsAdded.map(problem).join("; ")}</p>}
            {compared.violationsCleared.length > 0 && <p><b>Cleared problems</b> {compared.violationsCleared.map(problem).join("; ")}</p>}
          </div>}
          <DataTable columns={columns} rows={rows} rowId={(r) => `${r.id}:${r.what}`} selectId={(r) => r.id} caption="Case comparison" empty="The two cases give the same results." />
        </>}
      </Card>
    </PageFrame>
  );
}
