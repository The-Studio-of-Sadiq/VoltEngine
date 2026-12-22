import { useApp } from "../app/controller";
import { useMemo } from "react";
import { elementName, formatCell, palette, records } from "../app/helpers";
import { DcEarthingResults } from "../components/DcEarthingResults";
import { DynamicsPlots } from "../components/DynamicsPlots";
import { ReliabilityUnbalancedPanel } from "../components/ReliabilityUnbalancedPanel";

const UNITS: Record<string, string> = { percent: "%", pu: "pu", ka: "kA", kv: "kV", mw: "MW", mvar: "Mvar", mva: "MVA", ms: "ms", hz: "Hz", mm: "mm", degree: "°" };
/** "max_loading_percent" becomes "Max loading, %". */
function columnLabel(key: string): string {
  const words = key.split("_").filter((word) => word !== "id");
  const unit = words.length > 1 ? UNITS[words[words.length - 1]] : undefined;
  if (unit) words.pop();
  const text = words.join(" ") || key;
  return text[0].toUpperCase() + text.slice(1) + (unit ? `, ${unit}` : "");
}

export function StudyResultTab() {
  const {
    analysis,
    analysisStale,
    analysisTable,
    applyCable,
    busy,
    cableReport,
    downloadArcLabels,
    select,
  } = useApp();

  const { grid } = useApp();
  /** Element ids read better as the names used on the drawing. */
  const names = useMemo(() => new Map(palette.flatMap(({ kind }) => records(grid, kind).map((element) => [element.id, elementName(element)] as const))), [grid]);
  const named = (value: unknown): string => {
    if (Array.isArray(value)) return value.length ? value.map(named).join(", ") : "None";
    return typeof value === "string" ? names.get(value) ?? value : formatCell(value);
  };

  return analysis
    ? <div className="analysis-wrap">
        <div className="analysis-head"><b>{analysis.title}</b><ul className="analysis-summary">{analysis.summary.map((line, index) => <li key={index}>{line}</li>)}</ul>{analysis.action === "arc_flash" && <button className="toolbar-btn" disabled={busy} onClick={() => void downloadArcLabels()}>NFPA 70E labels (PDF)</button>}</div>
        <ReliabilityUnbalancedPanel action={analysis.action} payload={analysis.payload} />
        <DynamicsPlots action={analysis.action} payload={analysis.payload} />
        <DcEarthingResults action={analysis.action} payload={analysis.payload} />
        {analysisTable && <div className="results-table-wrap analysis-table"><table><thead><tr>{analysisTable.columns.map((col) => <th key={col}>{columnLabel(col)}</th>)}</tr></thead><tbody>
          {analysisTable.rows.slice(0, 200).map((row, index) => <tr key={index}>{analysisTable.columns.map((col) => <td className="mono" key={col}>{named(row[col])}</td>)}</tr>)}
        </tbody></table></div>}
        {cableReport && <div className="cable-table-wrap"><table><thead><tr><th>Line</th><th>Load (A)</th><th>Current cable</th><th>Ampacity (A)</th><th>Drop %</th><th>SC min (mm²)</th><th>Proposal</th><th>Status</th><th></th></tr></thead><tbody>
          {cableReport.rows.map((row) => (
            <tr key={row.line_id} onClick={() => select(row.line_id)}>
              <td className="mono">{row.line_id}</td>
              <td className="mono">{row.current_a != null ? Math.round(row.current_a) : "—"}</td>
              <td className="mono">{row.current_cable.size_mm2 > 0 ? `${row.current_cable.size_mm2} mm²` : row.current_cable.catalog_ref ?? "custom"}</td>
              <td className="mono">{row.current_checks ? `${Math.round(row.current_checks.ampacity_a)}${row.current_checks.ampacity_ok ? "" : " !"}` : "—"}</td>
              <td className="mono">{row.current_checks?.drop_percent != null ? row.current_checks.drop_percent.toFixed(2) : "—"}</td>
              <td className="mono">{row.current_checks?.min_sc_mm2 != null ? Math.round(row.current_checks.min_sc_mm2) : "—"}</td>
              <td className="mono">{row.proposed_cable ? `${row.proposed_cable.size_mm2} mm² (${row.proposed_cable.catalog_ref ?? "custom"})` : "—"}</td>
              <td><span className={`pill ${row.status === "ok" ? "good" : row.status === "undersized" ? "bad" : "neutral"}`}>{row.status}</span></td>
              <td>{row.proposed_cable && <button className="mini-button" disabled={analysisStale} onClick={(event) => { event.stopPropagation(); applyCable(row.line_id, cableReport); }}>Apply</button>}</td>
            </tr>
          ))}
        </tbody></table>
        {cableReport.notes && <div className="cable-notes">{cableReport.notes.map((note, index) => <p key={index}>{note}</p>)}</div>}
        </div>}
        <details className="analysis-json"><summary>Raw JSON</summary><pre>{JSON.stringify(analysis.payload, null, 2)}</pre></details>
      </div>
    : <div className="drawer-empty">The result appears here after a run.</div>;
}
