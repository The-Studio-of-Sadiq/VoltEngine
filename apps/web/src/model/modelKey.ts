import type { Grid } from "./flow";

const cache = new WeakMap<object, string>();
/** Fields that no solver reads: moving or renaming something does not change an answer.
 *  An empty list and a missing one also mean the same network. */
const IGNORED = new Set([
  "layout",
  "results",
  "annotations",
  "name",
  "description",
  "relays",
  "coordination_pairs",
  "reliability",
  "diagrams",
  "substations",
  "voltage_levels",
  "bays",
  "schema_version",
]);

/** Fingerprint of everything the network solvers read. Two grids with the same
 *  key have the same load flow and fault currents, so results stay current. */
export function modelKey(grid: Grid): string {
  const known = cache.get(grid);
  if (known !== undefined) return known;
  const key = JSON.stringify(grid, (field, value) => (IGNORED.has(field) || (Array.isArray(value) && !value.length) ? undefined : value));
  cache.set(grid, key);
  return key;
}

export function arcFlashKey(grid: Grid): string {
  const relays = (grid.relays ?? []).map((relay) => ({
    id: relay.id,
    bus: relay.bus,
    element: relay.element ?? null,
    curve: relay.curve ?? null,
    pickup_a: relay.pickup_a ?? null,
    tms: relay.tms ?? null,
  }));
  return `${modelKey(grid)}|${JSON.stringify(relays)}`;
}
