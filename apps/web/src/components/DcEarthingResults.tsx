type Row = Record<string, unknown>;
const obj = (v: unknown): Row => v && typeof v === "object" ? v as Row : {};
const rows = (v: unknown): Array<[string, Row]> => v && typeof v === "object" ? Object.entries(v as Record<string, unknown>).map(([id, x]) => [id, obj(x)]) : [];
const show = (v: unknown) => typeof v === "number" ? Number.isFinite(v) ? Number(v.toPrecision(5)) : "—" : v == null ? "—" : String(v);
const status = (pass: unknown) => pass === true ? "PASS" : pass === false ? "FAIL" : "—";
export function DcEarthingResults({ action, payload }: { action: string; payload: unknown }) {
  if (action !== "dc_system" && action !== "earthing_ieee80") return null;
  const data = obj(payload);
  if (action === "dc_system") {
    const batteries = rows(data.batteries), chargers = rows(data.chargers), buses = rows(data.buses);
    return <section className="analysis-table dc-results"><h4>Battery sizing</h4><table><thead><tr>{["Battery","Required (Ah)","Installed (Ah)","Uncorrected (Ah)","Temperature factor","Kt source","Status"].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{batteries.map(([id,r])=><tr key={id}><td>{id}</td><td>{show(r.required_ah)}</td><td>{show(r.installed_ah)}</td><td>{show(r.uncorrected_ah)}</td><td>{show(r.temperature_factor)}</td><td>{show(r.kt_source)}</td><td>{status(r.passed)}</td></tr>)}</tbody></table>
      <h4>Charger sizing</h4><table><thead><tr>{["Charger","Continuous load (A)","Removed (Ah)","Required (A)","Rated (A)","Status"].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{chargers.map(([id,r])=><tr key={id}><td>{id}</td><td>{show(r.continuous_load_a)}</td><td>{show(r.removed_ah)}</td><td>{show(r.required_a)}</td><td>{show(r.rated_a)}</td><td>{status(r.passed)}</td></tr>)}</tbody></table>
      <h4>DC bus results</h4><table><thead><tr>{["DC bus","End voltage (V)","Drop (%)","Fault current (A)"].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{buses.map(([id,r])=><tr key={id}><td>{id}</td><td>{show(r.v_end_of_discharge_v)}</td><td>{show(r.drop_percent)}</td><td>{show(r.ik_a)}</td></tr>)}</tbody></table><Notes values={[...asList(data.assumptions),...asList(data.messages)]}/></section>;
  }
  const grids = rows(data.grids);
  return <section className="analysis-table dc-results"><h4>IEEE 80 earthing results</h4><table><thead><tr>{["Grid","Rg (Ω)","GPR (V)","Mesh Em / touch limit (V)","Step Es / step limit (V)","Minimum / installed (mm²)","Ig (A)","Soil model / ρeq (Ω·m)","Status"].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{grids.map(([id,r])=><tr key={id}><td>{id}</td><td>{show(r.rg_ohm)}</td><td>{show(r.gpr_v)}</td><td>{show(r.em_v)} / {show(r.e_touch_tolerable_v)}</td><td>{show(r.es_v)} / {show(r.e_step_tolerable_v)}</td><td>{show(r.min_conductor_mm2)} / {show(r.conductor_mm2)}</td><td>{show(r.ig_a)}</td><td>{r.soil_model ? `${show(r.soil_model)} / ${show(r.rho_eq_ohm_m)}` : "—"}</td><td>{status(r.passed)}</td></tr>)}</tbody></table>{grids.map(([id,r])=><div key={id}><b>{id} assumptions</b><Notes values={asList(r.assumptions)}/></div>)}</section>;
}
function asList(v: unknown): string[] { return Array.isArray(v) ? v.map(String) : []; }
function Notes({ values }: { values: string[] }) { return values.length ? <ul>{values.map((x,i)=><li key={`${i}-${x}`}>{x}</li>)}</ul> : null; }
