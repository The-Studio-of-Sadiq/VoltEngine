/** Live coordination maths for the curve plot. The same IEC 60255 / IEEE C37.112
 *  equations as the solver (core/src/voltengine/checks/tcc.py), so a curve can
 *  follow the pointer without a round trip. */

import { nextId, type Grid } from "./flow";
import type { CoordinationPair, Relay } from "./voltgrid";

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

export type PairCheck = {
  pair: CoordinationPair;
  upstream: Relay;
  downstream: Relay;
  /** Fault current at the downstream busbar, A. */
  current: number | null;
  upstreamTime: number | null;
  downstreamTime: number | null;
  margin: number | null;
  required: number;
  ok: boolean;
};

export function checkPair(grid: Grid, pair: CoordinationPair, currents: Record<string, number>): PairCheck | null {
  const upstream = grid.relays?.find((relay) => relay.id === pair.upstream_relay);
  const downstream = grid.relays?.find((relay) => relay.id === pair.downstream_relay);
  if (!upstream || !downstream) return null;
  const current = currents[downstream.bus] ?? null;
  const upstreamTime = current ? relayTime(upstream, current) : null;
  const downstreamTime = current ? relayTime(downstream, current) : null;
  const margin = upstreamTime != null && downstreamTime != null ? upstreamTime - downstreamTime : null;
  const required = pair.required_cti_s ?? DEFAULT_CTI;
  return { pair, upstream, downstream, current, upstreamTime, downstreamTime, margin, required, ok: margin != null && margin >= required };
}

/** Raise upstream time dials, one 0.01 step at a time, until every pair has its margin. */
export function gradeRelays(grid: Grid, currents: Record<string, number>): { grid: Grid; ok: boolean } {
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

/** Starting point for a study: one device per rated breaker, paired source to load. */
export function relaysFromBreakers(grid: Grid): Grid {
  const relays: Relay[] = [...(grid.relays ?? [])];
  const pairs: CoordinationPair[] = [...(grid.coordination_pairs ?? [])];
  const fitted: Array<{ relay: Relay; from: string }> = [];
  for (const sw of grid.switches ?? []) {
    if (!sw.rated_current_a || (sw.kind ?? "CB") !== "CB") continue;
    const line = grid.lines?.find((item) => item.id === sw.element);
    const bus = line ? (line.from_bus === sw.bus ? line.to_bus : line.from_bus) : sw.element_type === "bus" ? sw.element : sw.bus;
    const relay: Relay = { id: nextId({ ...grid, relays }, "relay"), name: sw.name || sw.id, bus, ct_primary_a: sw.rated_current_a, ct_secondary_a: 5, curve: "iec_standard_inverse", pickup_a: sw.rated_current_a, tms: 0.1 };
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
