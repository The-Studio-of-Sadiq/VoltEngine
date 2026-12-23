import type { ReactNode } from "react";
import { useApp } from "../app/controller";
import { breakerDuty, fixed, power, volts } from "../model/annotate";
import { loadingTone, voltageTone } from "../model/results";
import { Meter, VoltageBand } from "./Gauges";

export const num = (value: number | null | undefined, digits: number) => (value == null || !Number.isFinite(value) ? "" : fixed(value, digits));
export const TONE_WORD = { normal: "Normal", warning: "Warning", critical: "Critical" } as const;

export function Row({ id, children }: { id: string; children: ReactNode }) {
  const { select, selectedId } = useApp();
  return <tr data-id={id} className={selectedId === id ? "on" : ""} onClick={() => select(id)}>{children}</tr>;
}

export function BusVoltages() {
  const { grid, overlays } = useApp();
  const buses = overlays.load_flow?.data.buses;
  return (
    <table>
      <thead><tr><th>Bus</th><th>Nominal voltage</th><th>Voltage, pu</th><th>Against its limit</th><th>Angle</th><th>Status</th></tr></thead>
      <tbody>{(grid.buses ?? []).map((bus) => {
        const row = buses?.[bus.id];
        const known = row && Number.isFinite(row.vm_pu);
        return <Row key={bus.id} id={bus.id}>
          <td>{bus.name || bus.id}</td><td>{volts(bus.vn_kv)}</td><td>{known ? fixed(row.vm_pu, 3) : "—"}</td><td>{known && <VoltageBand value={row.vm_pu} />}</td>
          <td>{known ? `${fixed(row.va_degree, 1)}°` : "—"}</td><td className={known ? voltageTone(row.vm_pu) : ""}>{known ? TONE_WORD[voltageTone(row.vm_pu)] : "No result"}</td>
        </Row>;
      })}</tbody>
    </table>
  );
}

export function BranchLoading() {
  const { grid, overlays } = useApp();
  const data = overlays.load_flow?.data;
  const branches = [...(grid.transformers ?? []), ...(grid.transformers3w ?? [])].map((item) => ({ id: item.id, name: item.name || item.id, row: data?.transformers?.[item.id] }))
    .concat((grid.lines ?? []).map((item) => ({ id: item.id, name: item.name || item.id, row: data?.lines?.[item.id] })));
  const kilo = (mega: number | null | undefined, base: "W" | "var") => { if (mega == null || !Number.isFinite(mega)) return ""; const p = power(mega, base); return `${p.value} ${p.unit}`; };
  return (
    <table>
      <thead><tr><th>Branch</th><th>Against its limit</th><th className="r">Loading, %</th><th className="r">Current, A</th><th className="r">Active</th><th className="r">Reactive</th><th className="r">Losses</th></tr></thead>
      <tbody>{branches.map(({ id, name, row }) => row && <Row key={id} id={id}>
        <td>{name}</td><td><Meter percent={row.loading_percent} /></td><td className={`r ${loadingTone(row.loading_percent)}`}>{num(row.loading_percent, 1)}</td><td className="r">{num(row.i_ka * 1000, row.i_ka < 0.01 ? 1 : 0)}</td>
        <td className="r">{kilo(row.p_from_mw, "W")}</td><td className="r">{kilo(row.q_from_mvar, "var")}</td><td className="r">{kilo(row.pl_mw, "W")}</td>
      </Row>)}</tbody>
    </table>
  );
}

export function FaultCurrents() {
  const { grid, overlays } = useApp();
  const faults = overlays.short_circuit?.data.short_circuit;
  return (
    <table>
      <thead><tr><th>Bus</th><th>Nominal voltage</th><th className="r">I″k, kA</th><th className="r">Peak ip, kA</th><th className="r">Thermal Ith, kA</th><th className="r">Fault power, MVA</th></tr></thead>
      <tbody>{(grid.buses ?? []).map((bus) => {
        const row = faults?.[bus.id];
        return row && <Row key={bus.id} id={bus.id}><td>{bus.name || bus.id}</td><td>{volts(bus.vn_kv)}</td><td className="r">{num(row.ikss_ka, 2)}</td><td className="r">{num(row.ip_ka, 1)}</td><td className="r">{num(row.ith_ka, 1)}</td><td className="r">{num(row.skss_mw, 1)}</td></Row>;
      })}</tbody>
    </table>
  );
}

export function BreakerDuties() {
  const { grid, overlays } = useApp();
  const faults = overlays.short_circuit?.data.short_circuit;
  const rows = (grid.switches ?? []).flatMap((sw) => { const fault = faults?.[sw.bus]; const duty = breakerDuty(sw, fault); return duty && fault ? [{ sw, fault, duty }] : []; });
  if (!rows.length) return <p className="empty">No breaker here has a breaking rating to check.</p>;
  return (
    <table>
      <thead><tr><th>Breaker</th><th>Duty against rating</th><th className="r">I″k, kA</th><th className="r">Peak ip, kA</th><th className="r">Breaking, kA</th><th className="r">Making, kA</th><th className="r">Used, %</th></tr></thead>
      <tbody>{rows.map(({ sw, fault, duty }) => <Row key={sw.id} id={sw.id}>
        <td>{sw.name || sw.id}</td><td><Meter percent={duty.used} /></td><td className="r">{num(fault.ikss_ka, 2)}</td><td className="r">{num(fault.ip_ka, 1)}</td><td className="r">{num(sw.rated_breaking_ka, 1)}</td><td className="r">{num(sw.rated_making_ka, 1)}</td>
        <td className={`r ${duty.tone}`}>{num(duty.used, 0)}{duty.limitedByMaking ? " (making)" : duty.makingUnchecked ? " (making not checked)" : ""}</td>
      </Row>)}</tbody>
    </table>
  );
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
