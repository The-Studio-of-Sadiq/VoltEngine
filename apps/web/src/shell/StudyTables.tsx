import { useApp } from "../app/controller";
import { breakerDuty, fixed, power, switchFault, volts } from "../model/annotate";
import { loadingTone, voltageTone } from "../model/results";
import { Meter, VoltageBand } from "./Gauges";
import { DataTable, type Column } from "./DataTable";

export const num = (value: number | null | undefined, digits: number) => (value == null || !Number.isFinite(value) ? "" : fixed(value, digits));
export const TONE_WORD = { normal: "Normal", warning: "Warning", critical: "Critical" } as const;
export const toneRank = (tone: string) => (tone === "critical" ? 2 : tone === "warning" ? 1 : 0);
/** A three-winding result in the shape of the two-winding rows: values at the HV side. */
const wound = (row: { loading_percent: number; i_hv_ka: number; p_hv_mw: number; q_hv_mvar: number; pl_mw?: number } | undefined) =>
  row && { loading_percent: row.loading_percent, i_ka: row.i_hv_ka, p_from_mw: row.p_hv_mw, q_from_mvar: row.q_hv_mvar, pl_mw: row.pl_mw };
const finite = (value: number | null | undefined) => (typeof value === "number" && Number.isFinite(value) ? value : -Infinity);

export function BusVoltages() {
  const { grid, overlays } = useApp();
  const buses = overlays.load_flow?.data.buses;
  const rows = (grid.buses ?? []).map((bus) => {
    const row = buses?.[bus.id];
    const known = row && Number.isFinite(row.vm_pu);
    return { key: bus.id, name: bus.name || bus.id, vn_kv: bus.vn_kv, vm: known ? row.vm_pu : null, va: known ? row.va_degree : null, tone: known ? voltageTone(row.vm_pu) : "" };
  });
  const columns: Column<(typeof rows)[number]>[] = [
    { key: "name", label: "Bus", render: (r) => r.name, text: (r) => r.name, value: (r) => r.name },
    { key: "vn", label: "Nominal voltage", render: (r) => volts(r.vn_kv), text: (r) => volts(r.vn_kv), value: (r) => r.vn_kv },
    { key: "vm", label: "Voltage, pu", render: (r) => (r.vm == null ? "—" : fixed(r.vm, 3)), text: (r) => (r.vm == null ? "" : fixed(r.vm, 3)), value: (r) => (r.vm == null ? -Infinity : r.vm), numeric: true, tone: (r) => r.tone },
    { key: "band", label: "Against its limit", render: (r) => (r.vm == null ? null : <VoltageBand value={r.vm} />), text: () => "", value: () => 0 },
    { key: "va", label: "Angle", render: (r) => (r.va == null ? "—" : `${fixed(r.va, 1)}°`), text: (r) => (r.va == null ? "" : fixed(r.va, 1)), value: (r) => (r.va == null ? -Infinity : r.va), numeric: true },
    { key: "status", label: "Status", render: (r) => r.tone ? TONE_WORD[r.tone as "normal" | "warning" | "critical"] : "No result", text: (r) => r.tone ? TONE_WORD[r.tone as "normal" | "warning" | "critical"] : "No result", value: (r) => (r.tone ? toneRank(r.tone) : -1), tone: (r) => r.tone },
  ];
  return <DataTable columns={columns} rows={rows} rowId={(r) => r.key} rowTone={(r) => r.tone} caption="Bus voltages" empty="No buses on this drawing." />;
}

export function BranchLoading() {
  const { grid, overlays } = useApp();
  const data = overlays.load_flow?.data;
  const entries = [...(grid.transformers ?? []), ...(grid.transformers3w ?? [])].flatMap((item) => { const row = data?.transformers?.[item.id] ?? wound(data?.transformers3w?.[item.id]); return row ? [{ id: item.id, name: item.name || item.id, row }] : []; })
    .concat((grid.lines ?? []).flatMap((item) => { const row = data?.lines?.[item.id]; return row ? [{ id: item.id, name: item.name || item.id, row }] : []; }));
  const rows = entries.map(({ id, name, row }) => {
    const kilo = (mega: number | null | undefined, base: "W" | "var") => { if (mega == null || !Number.isFinite(mega)) return ""; const p = power(mega, base); return `${p.value} ${p.unit}`; };
    return { key: id, name, loading: row.loading_percent, current: row.i_ka * 1000, p: row.p_from_mw, q: row.q_from_mvar, pl: row.pl_mw, active: kilo(row.p_from_mw, "W"), reactive: kilo(row.q_from_mvar, "var"), losses: kilo(row.pl_mw, "W"), tone: loadingTone(row.loading_percent) };
  });
  const columns: Column<(typeof rows)[number]>[] = [
    { key: "name", label: "Branch", render: (r) => r.name, text: (r) => r.name, value: (r) => r.name },
    { key: "limit", label: "Against its limit", render: (r) => <Meter percent={r.loading} />, text: () => "", value: () => 0 },
    { key: "loading", label: "Loading, %", render: (r) => num(r.loading, 1), text: (r) => num(r.loading, 1), value: (r) => (Number.isFinite(r.loading) ? r.loading : -Infinity), numeric: true, tone: (r) => r.tone },
    { key: "current", label: "Current, A", render: (r) => num(r.current, r.current < 10 ? 1 : 0), text: (r) => num(r.current, 1), value: (r) => (Number.isFinite(r.current) ? r.current : -Infinity), numeric: true },
    { key: "active", label: "Active", render: (r) => r.active, text: (r) => r.active, value: (r) => finite(r.p), numeric: true },
    { key: "reactive", label: "Reactive", render: (r) => r.reactive, text: (r) => r.reactive, value: (r) => finite(r.q), numeric: true },
    { key: "losses", label: "Losses", render: (r) => r.losses, text: (r) => r.losses, value: (r) => finite(r.pl), numeric: true },
  ];
  return <DataTable columns={columns} rows={rows} rowId={(r) => r.key} rowTone={(r) => r.tone} caption="Branch loading" empty="No branch results on this drawing." />;
}

export function FaultCurrents() {
  const { grid, overlays } = useApp();
  const faults = overlays.short_circuit?.data.short_circuit;
  const rows = (grid.buses ?? []).flatMap((bus) => {
    const row = faults?.[bus.id];
    return row ? [{ key: bus.id, name: bus.name || bus.id, vn_kv: bus.vn_kv, ikss: row.ikss_ka, ip: row.ip_ka, ith: row.ith_ka, skss: row.skss_mw }] : [];
  });
  const columns: Column<(typeof rows)[number]>[] = [
    { key: "name", label: "Bus", render: (r) => r.name, text: (r) => r.name, value: (r) => r.name },
    { key: "vn", label: "Nominal voltage", render: (r) => volts(r.vn_kv), text: (r) => volts(r.vn_kv), value: (r) => r.vn_kv },
    { key: "ikss", label: "I″k, kA", render: (r) => num(r.ikss, 2), text: (r) => num(r.ikss, 2), value: (r) => finite(r.ikss), numeric: true },
    { key: "ip", label: "Peak ip, kA", render: (r) => num(r.ip, 1), text: (r) => num(r.ip, 1), value: (r) => finite(r.ip), numeric: true },
    { key: "ith", label: "Thermal Ith, kA", render: (r) => num(r.ith, 1), text: (r) => num(r.ith, 1), value: (r) => finite(r.ith), numeric: true },
    { key: "skss", label: "Fault power, MVA", render: (r) => num(r.skss, 1), text: (r) => num(r.skss, 1), value: (r) => finite(r.skss), numeric: true },
  ];
  return <DataTable columns={columns} rows={rows} rowId={(r) => r.key} caption="Fault currents" empty="No short-circuit results on this drawing." />;
}

export function BreakerDuties() {
  const { grid, overlays } = useApp();
  const faults = overlays.short_circuit?.data.short_circuit;
  const entries = (grid.switches ?? []).flatMap((sw) => { const fault = switchFault(sw, faults); const duty = breakerDuty(sw, fault); return duty && fault ? [{ sw, fault, duty }] : []; });
  const rows = entries.map(({ sw, fault, duty }) => ({ key: sw.id, name: sw.name || sw.id, ikss: fault.ikss_ka, ip: fault.ip_ka, breaking: sw.rated_breaking_ka, making: sw.rated_making_ka, used: duty.used, note: duty.limitedByMaking ? " (making)" : duty.makingUnchecked ? " (making not checked)" : "", tone: duty.tone }));
  const columns: Column<(typeof rows)[number]>[] = [
    { key: "name", label: "Breaker", render: (r) => r.name, text: (r) => r.name, value: (r) => r.name },
    { key: "limit", label: "Duty against rating", render: (r) => <Meter percent={r.used} />, text: () => "", value: () => 0 },
    { key: "ikss", label: "I″k, kA", render: (r) => num(r.ikss, 2), text: (r) => num(r.ikss, 2), value: (r) => finite(r.ikss), numeric: true },
    { key: "ip", label: "Peak ip, kA", render: (r) => num(r.ip, 1), text: (r) => num(r.ip, 1), value: (r) => finite(r.ip), numeric: true },
    { key: "breaking", label: "Breaking, kA", render: (r) => num(r.breaking, 1), text: (r) => num(r.breaking, 1), value: (r) => finite(r.breaking), numeric: true },
    { key: "making", label: "Making, kA", render: (r) => num(r.making, 1), text: (r) => num(r.making, 1), value: (r) => finite(r.making), numeric: true },
    { key: "used", label: "Used, %", render: (r) => `${num(r.used, 0)}${r.note}`, text: (r) => `${num(r.used, 0)}${r.note}`, value: (r) => finite(r.used), numeric: true, tone: (r) => r.tone },
  ];
  return <DataTable columns={columns} rows={rows} rowId={(r) => r.key} rowTone={(r) => r.tone} caption="Breaker duties" empty="No breaker here has a breaking rating to check." />;
}

export function Problems() {
  const { checked, select, violations } = useApp();
  if (!violations.length) return <p className="empty">{checked ? "Nothing is outside its limits." : "Press F5 to check the limits."}</p>;
  return <div className="problem-list">{violations.map((problem, index) => (
    <button key={`${problem.element}-${problem.rule}-${index}`} type="button" className="problem-row" onClick={() => select(problem.element)}>
      <span className={problem.severity === "critical" ? "critical" : "warning"}>{problem.severity}</span><b>{problem.element}</b><span>{problem.message}</span>
    </button>
  ))}</div>;
}

export function LogList() {
  const { logs } = useApp();
  return <div className="console-list">{logs.map((entry, index) => <div className={`console-line ${entry.level}`} key={`${entry.time}-${index}`}><time>{entry.time}</time><span>{entry.text}</span></div>)}</div>;
}

export { Row } from "./DataTable";
