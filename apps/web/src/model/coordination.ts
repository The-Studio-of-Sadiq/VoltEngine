/** Live coordination maths for the curve plot. The same IEC 60255 / IEEE C37.112
 *  equations as the solver (core/src/voltengine/checks/tcc.py), so a curve can
 *  follow the pointer without a round trip. */

import { nextId, type Grid } from "./flow";
import { modelKey } from "./modelKey";
import type { CoordinationPair, Relay, Switch } from "./voltgrid";

const IEEE: Record<string, [number, number, number]> = {
  ieee_moderately_inverse: [0.0515, 0.114, 0.02],
  ieee_very_inverse: [19.61, 0.491, 2],
  ieee_extremely_inverse: [28.2, 0.1217, 2],
};

export const DEFAULT_CTI = 0.3;
export const relayPickup = (relay: Relay) => relay.pickup_a ?? 200;
export const relayTms = (relay: Relay) => relay.tms ?? 0.5;
const relayCurve = (relay: Relay) => relay.curve ?? "iec_standard_inverse";

/** Operating time in seconds, or null when the relay does not trip. */
export function relayTime(relay: Relay, current: number): number | null {
  const m = current / relayPickup(relay);
  const tms = relayTms(relay);
  if (!(m > 1)) return null;
  const curve = relayCurve(relay);
  if (curve === "iec_standard_inverse") return (tms * 0.14) / (m ** 0.02 - 1);
  if (curve === "iec_very_inverse") return (tms * 13.5) / (m - 1);
  if (curve === "iec_extremely_inverse") return (tms * 80) / (m ** 2 - 1);
  if (curve === "definitive_time") return tms;
  const k = IEEE[curve];
  return k ? tms * (k[0] / (m ** k[2] - 1) + k[1]) : null;
}

export type TccCurrents = {
  key: string;
  relays: Record<string, number | null>;
  pairs: Record<string, { upstream: number | null; downstream: number | null; messages: string[] }>;
  messages: string[];
};

export const NO_CURRENTS: TccCurrents = { key: "", relays: {}, pairs: {}, messages: [] };

/** Key covering network topology/impedances plus relay placement and pairs, ignoring settings. */
export function coordinationKey(grid: Grid): string {
  const relays = (grid.relays ?? []).map((relay) => ({
    id: relay.id,
    bus: relay.bus,
    element: relay.element ?? null,
  }));
  const pairs = (grid.coordination_pairs ?? []).map((pair) => ({
    id: pair.id,
    upstream_relay: pair.upstream_relay,
    downstream_relay: pair.downstream_relay,
  }));
  return `${modelKey(grid)}|${JSON.stringify({ relays, pairs })}`;
}

export type VoltageScale = {
  baseKv: number | null;
  mixed: boolean;
  factor: (relay: Relay) => number;
  busKv: (busId: string) => number | null;
};

/** Scale relay currents to one voltage base (the lowest busbar vn_kv among the relays shown). */
export function relayVoltageScale(grid: Grid, relays: readonly Relay[]): VoltageScale {
  const kvByBus = new Map<string, number>();
  for (const bus of grid.buses ?? []) {
    if (typeof bus.vn_kv === "number" && Number.isFinite(bus.vn_kv) && bus.vn_kv > 0) {
      kvByBus.set(bus.id, bus.vn_kv);
    }
  }
  const kvs = relays.map((relay) => kvByBus.get(relay.bus)).filter((kv): kv is number => kv != null);
  const baseKv = kvs.length ? Math.min(...kvs) : null;
  const mixed = new Set(kvs).size > 1;
  const busKv = (busId: string) => kvByBus.get(busId) ?? null;
  const factor = (relay: Relay) => {
    if (baseKv == null) return 1;
    const kv = kvByBus.get(relay.bus);
    return kv != null ? kv / baseKv : 1;
  };
  return { baseKv, mixed, factor, busKv };
}

export type PairCheck = {
  pair: CoordinationPair;
  upstream: Relay;
  downstream: Relay;
  upstreamCurrent: number | null;
  downstreamCurrent: number | null;
  messages: string[];
  known: boolean;
  upstreamTime: number | null;
  downstreamTime: number | null;
  margin: number | null;
  required: number;
  ok: boolean;
};

export function checkPair(grid: Grid, pair: CoordinationPair, currents: TccCurrents["pairs"]): PairCheck | null {
  const upstream = grid.relays?.find((relay) => relay.id === pair.upstream_relay);
  const downstream = grid.relays?.find((relay) => relay.id === pair.downstream_relay);
  if (!upstream || !downstream) return null;
  const entry = currents[pair.id];
  const upstreamCurrent = entry?.upstream ?? null;
  const downstreamCurrent = entry?.downstream ?? null;
  const messages = entry?.messages ?? [];
  const known = entry != null && upstreamCurrent != null && downstreamCurrent != null;
  const upstreamTime = upstreamCurrent != null && upstreamCurrent > 0 ? relayTime(upstream, upstreamCurrent) : null;
  const downstreamTime = downstreamCurrent != null && downstreamCurrent > 0 ? relayTime(downstream, downstreamCurrent) : null;
  const margin = upstreamTime != null && downstreamTime != null ? upstreamTime - downstreamTime : null;
  const required = pair.required_cti_s ?? DEFAULT_CTI;
  const ok = known && upstreamCurrent > 0 && downstreamCurrent > 0 && margin != null && margin >= required;
  return { pair, upstream, downstream, upstreamCurrent, downstreamCurrent, messages, known, upstreamTime, downstreamTime, margin, required, ok };
}

/** Raise upstream time dials, one 0.01 step at a time, until every pair has its margin. */
export function gradeRelays(grid: Grid, currents: TccCurrents["pairs"]): { grid: Grid; ok: boolean } {
  let next = grid;
  for (let guard = 0; guard < 4000; guard += 1) {
    const failing = (next.coordination_pairs ?? []).map((pair) => checkPair(next, pair, currents)).find((check) => check && !check.ok && check.margin != null);
    if (!failing) break;
    const tms = Math.round((relayTms(failing.upstream) + 0.01) * 100) / 100;
    if (tms > 3) break;
    next = { ...next, relays: next.relays?.map((relay) => (relay.id === failing.upstream.id ? { ...relay, tms } : relay)) };
  }
  const checks = (next.coordination_pairs ?? []).map((pair) => checkPair(next, pair, currents));
  return { grid: next, ok: checks.length > 0 && checks.every((check) => check?.ok) };
}

/** Busbars joined to `busId` by closed, in-service bus switches (matching engine bus fusion). */
export function busGroup(grid: Grid, busId: string): Set<string> {
  const inService = new Set((grid.buses ?? []).filter((b) => b.in_service !== false).map((b) => b.id));
  if (!inService.has(busId)) return new Set([busId]);
  const adj = new Map<string, string[]>();
  for (const sw of grid.switches ?? []) {
    if (sw.element_type !== "bus" || sw.closed === false || sw.in_service === false) continue;
    if (!inService.has(sw.bus) || !inService.has(sw.element)) continue;
    adj.set(sw.bus, [...(adj.get(sw.bus) ?? []), sw.element]);
    adj.set(sw.element, [...(adj.get(sw.element) ?? []), sw.bus]);
  }
  const group = new Set<string>([busId]);
  const queue = [busId];
  for (let i = 0; i < queue.length; i += 1) {
    for (const nxt of adj.get(queue[i]) ?? []) {
      if (group.has(nxt)) continue;
      group.add(nxt);
      queue.push(nxt);
    }
  }
  return group;
}

function circuitsInBuses(grid: Grid, buses: ReadonlySet<string>): Array<{ id: string; label: string }> {
  const seen = new Set<string>();
  const out: Array<{ id: string; label: string }> = [];
  const add = (id: string, name: string | null | undefined) => {
    if (seen.has(id)) return;
    seen.add(id);
    out.push({ id, label: name || id });
  };
  for (const ln of grid.lines ?? []) {
    if (buses.has(ln.from_bus) || buses.has(ln.to_bus)) add(ln.id, ln.name);
  }
  for (const tr of grid.transformers ?? []) {
    if (buses.has(tr.hv_bus) || buses.has(tr.lv_bus)) add(tr.id, tr.name);
  }
  for (const t3 of grid.transformers3w ?? []) {
    if (buses.has(t3.hv_bus) || buses.has(t3.mv_bus) || buses.has(t3.lv_bus)) add(t3.id, t3.name);
  }
  for (const eg of grid.external_grids ?? []) {
    if (buses.has(eg.bus)) add(eg.id, eg.name);
  }
  for (const gen of grid.generators ?? []) {
    if (buses.has(gen.bus)) add(gen.id, gen.name);
  }
  return out;
}

/** Circuits and supplies with a terminal in the relay's busbar group. */
export function circuitsAtBusGroup(grid: Grid, busId: string): Array<{ id: string; label: string }> {
  return circuitsInBuses(grid, busGroup(grid, busId));
}

function baySideCircuit(grid: Grid, sw: Switch): string | undefined {
  const qualify = (start: string): { bay: Set<string>; circuit: string } | undefined => {
    const bay = new Set<string>([start]);
    const queue = [start];
    for (let i = 0; i < queue.length; i += 1) {
      const cur = queue[i];
      for (const other of grid.switches ?? []) {
        if (other.id === sw.id || other.element_type !== "bus") continue;
        if (other.closed === false || other.in_service === false || (other.kind ?? "CB") === "CB") continue;
        const nxt = other.bus === cur ? other.element : other.element === cur ? other.bus : null;
        if (nxt && !bay.has(nxt)) {
          bay.add(nxt);
          queue.push(nxt);
        }
      }
    }
    if ([...bay].some((id) => (grid.buses ?? []).find((bus) => bus.id === id)?.kind !== "node")) return undefined;
    for (const other of grid.switches ?? []) {
      if (other.id !== sw.id && other.element_type === "bus" && (other.kind ?? "CB") === "CB") {
        if (bay.has(other.bus) || bay.has(other.element)) return undefined;
      }
    }
    const circuits = circuitsInBuses(grid, bay);
    if (circuits.length !== 1) return undefined;
    const circuit = circuits[0].id;
    const ownBreaker = (grid.switches ?? []).some((other) =>
      other.id !== sw.id
      && (other.element_type === "line" || other.element_type === "transformer")
      && other.element === circuit
      && bay.has(other.bus)
      && (other.kind ?? "CB") === "CB",
    );
    return ownBreaker ? undefined : { bay, circuit };
  };
  const fromElement = qualify(sw.element);
  const fromBus = qualify(sw.bus);
  if (fromElement && !fromBus) return fromElement.circuit;
  if (fromBus && !fromElement) return fromBus.circuit;
  return undefined;
}

/** Starting point for a study: one device per rated breaker, paired source to load. */
export function relaysFromBreakers(grid: Grid): Grid {
  const relays: Relay[] = [...(grid.relays ?? [])];
  const pairs: CoordinationPair[] = [...(grid.coordination_pairs ?? [])];
  const fitted: Array<{ relay: Relay; from: string }> = [];
  for (const sw of grid.switches ?? []) {
    if (!sw.rated_current_a || (sw.kind ?? "CB") !== "CB") continue;
    const line = grid.lines?.find((item) => item.id === sw.element);
    const bus = line ? (line.from_bus === sw.bus ? line.to_bus : line.from_bus) : sw.element_type === "bus" ? sw.element : sw.bus;
    const element = sw.element_type === "bus" ? baySideCircuit(grid, sw) : sw.element || undefined;
    const relay: Relay = {
      id: nextId({ ...grid, relays }, "relay"),
      name: sw.name || sw.id,
      bus,
      ...(element ? { element } : {}),
      ct_primary_a: sw.rated_current_a,
      ct_secondary_a: 5,
      curve: "iec_standard_inverse",
      pickup_a: sw.rated_current_a,
      tms: 0.1,
    };
    relays.push(relay);
    // A line breaker is fed from the busbar it sits on; a transformer LV breaker feeds that busbar.
    fitted.push({ relay, from: line || sw.element_type === "bus" ? sw.bus : "" });
  }
  for (const down of fitted) {
    const up = fitted.find((item) => item !== down && item.relay.bus === down.from);
    if (up) pairs.push({ id: nextId({ ...grid, relays, coordination_pairs: pairs }, "pair"), upstream_relay: up.relay.id, downstream_relay: down.relay.id, required_cti_s: DEFAULT_CTI });
  }
  return { ...grid, relays, coordination_pairs: pairs };
}
