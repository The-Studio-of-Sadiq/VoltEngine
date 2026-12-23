import { useApp } from "../app/controller";

/** Duty per ANSI C37.010, shown when the active standards pack is an ANSI one. */
export function AnsiDuty() {
  const { ansiRows, select } = useApp();
  if (!ansiRows.length) return null;
  return (
    <div className="ansi-duty-wrap">
        <div className="section-heading"><span>ANSI C37.010 duty</span><small>first-cycle · interrupting asym at contact parting vs breaker rating · 30-cycle</small></div>
        <div className="results-table-wrap"><table><thead><tr><th>Bus</th><th>1st-cycle sym (kA)</th><th>Peak Ip (kA)</th><th>Interrupting sym (kA)</th><th>Interrupting asym (kA)</th><th>30-cycle sym (kA)</th><th>Breaker check</th><th>Making</th></tr></thead><tbody>
          {ansiRows.map((row) => (
            <tr key={row.bus_id} onClick={() => select(row.bus_id)}>
              <td className="mono">{row.bus_id}</td>
              <td className="mono">{row.momentary_sym_ka != null ? row.momentary_sym_ka.toFixed(2) : "—"}</td>
              <td className="mono">{row.ip_ka != null ? row.ip_ka.toFixed(2) : "—"}</td>
              <td className="mono">{row.interrupting_sym_ka != null ? row.interrupting_sym_ka.toFixed(2) : "—"}</td>
              <td className="mono">{row.interrupting_asym_ka != null ? row.interrupting_asym_ka.toFixed(2) : "—"}</td>
              <td className="mono">{row.delayed_sym_ka != null ? row.delayed_sym_ka.toFixed(2) : "—"}</td>
              <td>{row.breaker_ok == null ? "—" : <span className={`pill ${row.breaker_ok ? "good" : "bad"}`}>{row.breaker_id} · {row.breaker_rating_ka?.toFixed(1)} kA · {row.breaker_ok ? "PASS" : "FAIL"}</span>}</td>
              <td>{row.making_ok == null ? "—" : <span className={`pill ${row.making_ok ? "good" : "bad"}`}>{row.making_ok ? "PASS" : "FAIL"}</span>}</td>
            </tr>
          ))}
        </tbody></table></div>
      </div>
  );
}
