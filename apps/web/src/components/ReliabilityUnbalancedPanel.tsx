import type { CSSProperties } from "react";

const obj = (v: unknown): Record<string, unknown> => v && typeof v === "object" ? v as Record<string, unknown> : {};
const n = (v: unknown): number | null => typeof v === "number" && Number.isFinite(v) ? v : null;
const f = (v: unknown, digits = 3) => n(v)?.toFixed(digits) ?? "—";
const cellStyle = (bad: boolean): CSSProperties => ({ color: bad ? "var(--danger, #d34b4b)" : "var(--success, #21875e)", fontWeight: 700 });

export function ReliabilityUnbalancedPanel({ action, payload }: { action: string; payload: unknown }) {
  const data = obj(payload);
  if (action === "reliability") {
    const points = Object.entries(obj(data.load_points));
    return <section className="analysis-table"><h4>Load point reliability</h4><table><thead><tr><th>Load</th><th>λ / year</th><th>r (h)</th><th>U (h/year)</th><th>ENS (MWh/year)</th></tr></thead><tbody>{points.map(([id, value]) => { const row = obj(value); return <tr key={id}><td>{id}</td><td>{f(row.lambda_per_year, 4)}</td><td>{f(row.r_h, 2)}</td><td>{f(row.u_h_per_year, 3)}</td><td>{f(row.ens_mwh_per_year, 4)}</td></tr>; })}</tbody></table><h4>System indices (IEEE 1366)</h4><table><tbody>{([["SAIFI (interruptions/customer-year)", "saifi"], ["SAIDI (hours/customer-year)", "saidi"], ["CAIDI (hours/interruption)", "caidi"], ["ASAI", "asai"], ["ENS (MWh/year)", "ens_mwh"], ["AENS (MWh/customer-year)", "aens_mwh"]] as const).map(([label, key]) => <tr key={key}><th>{label}</th><td>{f(data[key], key === "asai" ? 6 : 4)}</td></tr>)}</tbody></table></section>;
  }
  if (action === "unbalanced_lf") {
    const buses = Object.entries(obj(data.buses));
    const branches = Object.entries(obj(data.branch_currents));
    const neutral = obj(data.neutral_currents_ka);
    return <section className="analysis-table"><h4>Per-phase bus voltages and unbalance</h4><table><thead><tr><th>Bus</th><th>Va (pu ∠°)</th><th>Vb (pu ∠°)</th><th>Vc (pu ∠°)</th><th>VUF</th><th>LVUR</th></tr></thead><tbody>{buses.map(([id, value]) => { const row = obj(value); const limit = n(row.vuf_limit_percent) ?? 2; const bad = (n(row.vuf_percent) ?? 0) > limit; return <tr key={id}><td>{id}</td>{(["a", "b", "c"] as const).map((p) => <td key={p}>{f(row[`vm_${p}_pu`], 5)} ∠ {f(row[`va_${p}_degree`], 2)}°</td>)}<td style={cellStyle(bad)}>{f(row.vuf_percent, 3)}% {bad ? "HIGH" : "OK"}</td><td>{f(row.lvur_percent, 3)}%</td></tr>; })}</tbody></table><p>VUF uses |V₂|/|V₁| (IEC 61000); LVUR uses maximum phase-voltage deviation / average phase voltage (NEMA). Neutral currents are {data.neutral_current_available ? "reported where available" : "unavailable"}.</p>{branches.length > 0 && <><h4>Branch currents</h4><table><thead><tr><th>Branch</th><th>Ia (kA)</th><th>Ib (kA)</th><th>Ic (kA)</th><th>In (kA)</th></tr></thead><tbody>{branches.map(([id, value]) => { const row = obj(value); return <tr key={id}><td>{id}</td>{(["a", "b", "c"] as const).map((p) => <td key={p}>{f(row[`i_${p}_ka`], 5)}</td>)}<td>{f(neutral[id])}</td></tr>; })}</tbody></table></>}</section>;
  }
  return null;
}
