/** What to write next to each element, for the study on screen. Shared by the
 *  drawing, the model list and the inspector so they can never disagree. */

import type { Grid } from "./flow";
import type { Load, Motor } from "./voltgrid";
import { arcFlashKey, modelKey } from "./modelKey";
import { loadingTone, voltageTone, type ResultTone } from "./results";
import type { ArcRow, Mode, Overlays } from "../store";

export type Reading = { value: string; unit: string; tone: ResultTone };
export type Note = { sub: string; readings: Reading[]; short: string; tone: ResultTone };
export type FlowDir = "ahead" | "back";
export type Annotations = { notes: Map<string, Note>; flow: Map<string, FlowDir>; faultPath: Set<string>; stale: boolean; solved: boolean };

/** Minus sign, fixed decimals. */
export const fixed = (value: number, digits = 1) => value.toFixed(digits).replace("-", "−");

/** Power in the unit an engineer would say out loud. */
export function power(mega: number, base: "W" | "var" | "VA" = "W"): { value: string; unit: string } {
  const size = Math.abs(mega);
  if (size >= 10) return { value: fixed(mega, size >= 100 ? 0 : 1), unit: `M${base}` };
  const kilo = mega * 1000;
  return { value: fixed(kilo, Math.abs(kilo) >= 10 || kilo === 0 ? 0 : 1), unit: `k${base}` };
}

/** Active power a load draws in the solver: the phases if any are given, otherwise the total. */
export function loadPower(item: Load): number {
  const phases = [item.p_a_mw, item.p_b_mw, item.p_c_mw, item.q_a_mvar, item.q_b_mvar, item.q_c_mvar];
  const total = phases.some((value) => value != null) ? (item.p_a_mw ?? 0) + (item.p_b_mw ?? 0) + (item.p_c_mw ?? 0) : item.p_mw;
  return total * (item.scaling ?? 1);
}

/** Electrical active power (MW) a motor draws from the network. */
export function motorPower(item: Pick<Motor, "pn_mech_mw" | "loading_percent" | "efficiency_percent">): number {
  const pn = item.pn_mech_mw ?? 0;
  const loading = item.loading_percent ?? 100;
  const efficiency = item.efficiency_percent ?? 95;
  if (efficiency <= 0) return 0;
  return (pn * (loading / 100)) / (efficiency / 100);
}

export type ShortCircuitFault = { ikss_ka?: number | null; ip_ka?: number | null; ith_ka?: number | null; skss_mw?: number | null };

/** Return the worse fault level for a switch: bus switches check both ends, matching the engine. */
export function switchFault<T extends ShortCircuitFault>(
  sw: { kind?: string | null; bus: string; element_type?: string | null; element?: string | null; rated_breaking_ka?: number | null; rated_making_ka?: number | null },
  faults: Record<string, T> | undefined,
): T | undefined {
  if (!faults) return undefined;
  const a = faults[sw.bus];
  if (sw.element_type !== "bus" || !sw.element) return a;
  const b = faults[sw.element];
  if (!a) return b;
  if (!b) return a;
  const dutyA = breakerDuty(sw, a);
  const dutyB = breakerDuty(sw, b);
  if (dutyA && dutyB) {
    if (dutyB.used > dutyA.used) return b;
    if (dutyA.used > dutyB.used) return a;
  } else if (dutyB && !dutyA) {
    return b;
  } else if (dutyA && !dutyB) {
    return a;
  }
  const aIk = a.ikss_ka != null && Number.isFinite(a.ikss_ka) ? a.ikss_ka : -Infinity;
  const bIk = b.ikss_ka != null && Number.isFinite(b.ikss_ka) ? b.ikss_ka : -Infinity;
  if (bIk > aIk) return b;
  if (aIk > bIk) return a;
  const aIp = a.ip_ka != null && Number.isFinite(a.ip_ka) ? a.ip_ka : -Infinity;
  const bIp = b.ip_ka != null && Number.isFinite(b.ip_ka) ? b.ip_ka : -Infinity;
  return bIp > aIp ? b : a;
}

/** How hard a fault works a breaker. The worse of breaking and making decides.
 *  `makingUnchecked`: the breaker has a making rating, but this fault type gave no peak current to test it with. */
export function breakerDuty(sw: { kind?: string | null; rated_breaking_ka?: number | null; rated_making_ka?: number | null }, fault: { ikss_ka?: number | null; ip_ka?: number | null } | undefined) {
  if (sw.kind && sw.kind !== "CB" && sw.kind !== "FUSE") return null;
  if (!sw.rated_breaking_ka || fault?.ikss_ka == null || !Number.isFinite(fault.ikss_ka)) return null;
  const breaking = (fault.ikss_ka / sw.rated_breaking_ka) * 100;
  const isFuse = sw.kind === "FUSE";
  const making = !isFuse && sw.rated_making_ka && fault.ip_ka != null && Number.isFinite(fault.ip_ka) ? (fault.ip_ka / sw.rated_making_ka) * 100 : null;
  const limitedByMaking = making != null && making > breaking;
  const used = limitedByMaking ? making : breaking;
  return { breaking, making, used, limitedByMaking, makingUnchecked: !isFuse && !!sw.rated_making_ka && making == null, tone: loadingTone(used) };
}

const live = (item: { in_service?: boolean | null }) => item.in_service !== false;

export const volts = (kv: number) => (kv < 1 ? `${+(kv * 1000).toFixed(0)} V` : `${+kv.toFixed(2)} kV`);

export type VoltageClass = "ehv" | "hv" | "lv";
export const voltageClass = (kv: number): VoltageClass => (kv > 36 ? "ehv" : kv > 1 ? "hv" : "lv");

const CLEARING_SOURCES: Record<string, string> = {
  tcc: "from relay settings",
  assumed: "assumed",
  default: "default",
  entered: "entered",
};

/** Governing clearing time and plain-English source for an arc-flash row. */
export function arcClearingInfo(row: ArcRow): { timeS: number | null; source: string | null; text: string } {
  let timeS = row.clearing_time_s ?? null;
  let source = row.clearing_source ?? null;
  if (row.governing_case === "reduced" && row.clearing_time_min_s != null) {
    source = row.clearing_source_min ?? (row.clearing_time_min_s === row.clearing_time_s ? source : null);
    timeS = row.clearing_time_min_s;
  }
  if (timeS == null || !Number.isFinite(timeS)) {
    return { timeS: null, source, text: "" };
  }
  const sourceLabel = source ? (CLEARING_SOURCES[source] ?? source) : "";
  const parts = [sourceLabel, row.exposure_limited ? "limited to the exposure time" : ""].filter(Boolean);
  const text = `${fixed(timeS, 3)} s${parts.length ? ` (${parts.join(", ")})` : ""}`;
  return { timeS, source, text };
}
/** Above 8 cal/cm² everyday arc-rated clothing (PPE category 2) is not enough; above 40 no category covers live work. */
export const arcTone = (energy: number): ResultTone => (energy > 40 ? "critical" : energy > 8 ? "warning" : "normal");

const overlayFor: Record<Mode, keyof Overlays | null> = { build: null, lf: "load_flow", sc: "short_circuit", arc: "arc_flash", tcc: null, all: null };

export function overlayState(grid: Grid, overlays: Overlays, mode: Mode): { solved: boolean; stale: boolean } {
  const field = overlayFor[mode];
  const overlay = field ? overlays[field] : undefined;
  const key = mode === "arc" ? arcFlashKey(grid) : modelKey(grid);
  return { solved: !!overlay, stale: !!overlay && overlay.key !== key };
}

export function annotate(grid: Grid, overlays: Overlays, mode: Mode, faultBus: string | null): Annotations {
  const notes = new Map<string, Note>();
  const flow = new Map<string, FlowDir>();
  const { solved, stale } = overlayState(grid, overlays, mode);
  const lf = mode === "lf" ? overlays.load_flow?.data : undefined;
  const sc = mode === "sc" ? overlays.short_circuit?.data : undefined;
  const arc = mode === "arc" ? new Map((overlays.arc_flash?.data ?? []).map((row: ArcRow) => [row.bus_id, row])) : undefined;
  const put = (id: string, sub: string, readings: Reading[] = [], short?: string) => {
    const tone = readings.find((r) => r.tone === "critical")?.tone ?? readings.find((r) => r.tone === "warning")?.tone ?? "normal";
    notes.set(id, { sub, readings, short: short ?? (readings[0] ? `${readings[0].value} ${readings[0].unit}` : sub), tone });
  };
  const plain = (p: { value: string; unit: string }): Reading => ({ ...p, tone: "normal" });

  for (const bus of grid.buses ?? []) {
    const nominal = volts(bus.vn_kv);
    const vm = lf?.buses?.[bus.id]?.vm_pu;
    const fault = sc?.short_circuit?.[bus.id]?.ikss_ka;
    const energy = arc?.get(bus.id)?.incident_energy_cal_cm2;
    if (vm != null && Number.isFinite(vm)) put(bus.id, nominal, [{ value: fixed(vm, 3), unit: "pu", tone: voltageTone(vm) }], fixed(vm, 3));
    else if (fault != null) put(bus.id, nominal, [{ value: fixed(fault, 1), unit: "kA", tone: "normal" }]);
    else if (energy != null) put(bus.id, nominal, [{ value: fixed(energy, 1), unit: "cal/cm²", tone: arcTone(energy) }]);
    else put(bus.id, nominal);
  }

  const branch = (id: string, sub: string, short: string, result: { loading_percent: number; p_from_mw: number } | undefined) => {
    if (!result || !Number.isFinite(result.loading_percent)) return put(id, sub, [], short);
    put(id, sub, [
      { value: fixed(result.loading_percent, 0), unit: "%", tone: loadingTone(result.loading_percent) },
      plain(power(Math.abs(result.p_from_mw))),
    ]);
  };
  for (const item of grid.transformers ?? []) {
    const result = lf?.transformers?.[item.id];
    const rating = power(item.sn_mva, "VA");
    if (!live(item)) { put(item.id, "Out of service"); continue; }
    branch(item.id, [`${rating.value} ${rating.unit}`, `${+item.vn_hv_kv.toFixed(3)}/${+item.vn_lv_kv.toFixed(3)} kV`, item.vector_group].filter(Boolean).join(", "), `${rating.value} ${rating.unit}`, result);
    if (result && Math.abs(result.p_from_mw) > 1e-6) {
      flow.set(`connection-${item.id}-hv`, result.p_from_mw > 0 ? "ahead" : "back");
      flow.set(`connection-${item.id}-lv`, result.p_to_mw > 0 ? "ahead" : "back");
    }
  }
  for (const item of grid.transformers3w ?? []) {
    const rating = power(item.sn_hv_mva, "VA");
    const wound = lf?.transformers3w?.[item.id];
    if (!live(item)) { put(item.id, "Out of service"); continue; }
    branch(item.id, `${rating.value} ${rating.unit}, ${+item.vn_hv_kv.toFixed(2)}/${+item.vn_mv_kv.toFixed(2)}/${+item.vn_lv_kv.toFixed(2)} kV`, `${rating.value} ${rating.unit}`, wound && { loading_percent: wound.loading_percent, p_from_mw: wound.p_hv_mw });
    if (wound) for (const [side, p] of [["hv", wound.p_hv_mw], ["mv", -wound.p_mv_mw], ["lv", -wound.p_lv_mw]] as const) {
      if (Math.abs(p) > 1e-6) flow.set(`connection-${item.id}-${side}`, side === "hv" ? (p > 0 ? "ahead" : "back") : p > 0 ? "back" : "ahead");
    }
  }
  for (const item of grid.lines ?? []) {
    if (!live(item)) { put(item.id, "Out of service"); continue; }
    const result = lf?.lines?.[item.id];
    const length = item.length_km < 1 ? `${+(item.length_km * 1000).toFixed(0)} m` : `${+item.length_km.toFixed(2)} km`;
    branch(item.id, [length, (item.parallel ?? 1) > 1 ? `${item.parallel} in parallel` : ""].filter(Boolean).join(", "), length, result);
    if (result && Math.abs(result.p_from_mw) > 1e-6) flow.set(item.id, result.p_from_mw > 0 ? "ahead" : "back");
  }
  for (const item of grid.switches ?? []) {
    const rating = item.rated_breaking_ka;
    const duty = breakerDuty(item, switchFault(item, sc?.short_circuit));
    const sub = [item.closed === false ? "Open" : "", rating ? `Icu ${+rating.toFixed(1)} kA` : item.rated_current_a ? `${item.rated_current_a} A` : ""].filter(Boolean).join(", ");
    if (duty) put(item.id, sub, [{ value: fixed(duty.used, 0), unit: duty.limitedByMaking ? "% of Icm" : duty.makingUnchecked ? "% of Icu, not Icm" : "% of Icu", tone: duty.tone }], `${fixed(duty.used, 0)} %`);
    else put(item.id, sub, [], item.closed === false ? "Open" : rating ? `${+rating.toFixed(1)} kA` : "");
  }

  const terminal = (item: { id: string; in_service?: boolean | null }, mega: number, base: "W" | "var", supplies: boolean) => {
    const { id } = item;
    if (!live(item)) return put(id, "Out of service");
    const p = power(Math.abs(mega), base);
    if (lf) put(id, "", [plain(p)]);
    else put(id, `${p.value} ${p.unit}`);
    if (lf && Math.abs(mega) > 1e-6) flow.set(`connection-${id}`, (mega > 0) === supplies ? "back" : "ahead");
  };
  (grid.loads ?? []).forEach((item) => terminal(item, loadPower(item), "W", false));
  (grid.motors ?? []).forEach((item) => terminal(item, motorPower(item), "W", false));
  (grid.static_generators ?? []).forEach((item) => terminal(item, item.p_mw * (item.scaling ?? 1), "W", true));
  (grid.generators ?? []).forEach((item) => terminal(item, item.p_mw, "W", true));
  (grid.storages ?? []).forEach((item) => terminal(item, item.p_mw ?? 0, "W", false));
  (grid.shunts ?? []).forEach((item) => {
    if (!live(item)) return put(item.id, "Out of service");
    const q = power(Math.abs(item.q_mvar), "var");
    if (lf) put(item.id, "", [plain(q)]);
    else put(item.id, `${q.value} ${q.unit}`);
  });
  for (const item of grid.external_grids ?? []) {
    const sub = item.s_sc_max_mva ? `${+item.s_sc_max_mva.toFixed(0)} MVA` : "";
    if (!live(item)) { put(item.id, "Out of service"); continue; }
    const taken = lf ? infeedPower(grid, item.bus, lf.buses?.[item.bus]?.p_mw) : null;
    if (taken == null) put(item.id, sub);
    else {
      put(item.id, sub, [plain(power(Math.abs(taken)))]);
      if (Math.abs(taken) > 1e-6) flow.set(`connection-${item.id}`, taken > 0 ? "back" : "ahead");
    }
  }
  return { notes, flow, stale, solved, faultPath: mode === "sc" && sc && faultBus ? faultPath(grid, faultBus) : new Set() };
}

/** Power from a grid infeed: what the solver reports at its busbar, less what else is connected there. */
function infeedPower(grid: Grid, busId: string, atBus: number | null | undefined): number | null {
  if (atBus == null) return null;
  const here = <T extends { bus: string; in_service?: boolean | null }>(list: T[] | undefined) => (list ?? []).filter((item) => item.bus === busId && live(item));
  // Anything whose share cannot be told apart from the infeed: say nothing rather than guess.
  if (here(grid.external_grids).length > 1 || here(grid.generators).length || here(grid.motors).length || here(grid.storages).length || here(grid.shunts).length) return null;
  const local = here(grid.loads).reduce((sum, item) => sum + loadPower(item), 0) - here(grid.static_generators).reduce((sum, item) => sum + item.p_mw * (item.scaling ?? 1), 0);
  return local - atBus;
}

/** Branches and leads that carry fault current from the sources to a busbar. */
export function faultPath(grid: Grid, busId: string): Set<string> {
  const openAt = new Set((grid.switches ?? []).filter((sw) => sw.closed === false).map((sw) => sw.element_type === "bus" ? sw.id : sw.element));
  const links = new Map<string, Array<{ to: string; ids: string[] }>>();
  const link = (a: string, b: string, ids: string[]) => {
    links.set(a, [...(links.get(a) ?? []), { to: b, ids }]);
    links.set(b, [...(links.get(b) ?? []), { to: a, ids }]);
  };
  (grid.lines ?? []).filter((e) => live(e) && !openAt.has(e.id)).forEach((e) => link(e.from_bus, e.to_bus, [e.id]));
  (grid.transformers ?? []).filter((e) => live(e) && !openAt.has(e.id)).forEach((e) => link(e.hv_bus, e.lv_bus, [`connection-${e.id}-hv`, `connection-${e.id}-lv`]));
  (grid.transformers3w ?? []).filter((e) => live(e) && !openAt.has(e.id)).forEach((e) => {
    link(e.hv_bus, e.mv_bus, [`connection-${e.id}-hv`, `connection-${e.id}-mv`]);
    link(e.hv_bus, e.lv_bus, [`connection-${e.id}-hv`, `connection-${e.id}-lv`]);
  });
  (grid.switches ?? []).filter((sw) => sw.element_type === "bus" && sw.closed !== false).forEach((sw) => link(sw.bus, sw.element, [sw.id]));

  const cameBy = new Map<string, { from: string; ids: string[] } | null>([[busId, null]]);
  const queue = [busId];
  for (let i = 0; i < queue.length; i += 1) {
    for (const next of links.get(queue[i]) ?? []) {
      if (cameBy.has(next.to)) continue;
      cameBy.set(next.to, { from: queue[i], ids: next.ids });
      queue.push(next.to);
    }
  }
  const path = new Set<string>();
  for (const source of [...(grid.external_grids ?? []), ...(grid.generators ?? [])]) {
    if (!live(source) || !cameBy.has(source.bus)) continue;
    path.add(`connection-${source.id}`);
    for (let at = cameBy.get(source.bus); at; at = cameBy.get(at.from)) at.ids.forEach((id) => path.add(id));
  }
  return path;
}
