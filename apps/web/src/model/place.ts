/** Adding equipment to the model from the canvas or the palette. */

import { addLine, nextId, type ElementKind, type Grid } from "./flow";
import type { Switch } from "./voltgrid";

export type Placement = {
  /** Top-left corner on the canvas. */
  position?: { x: number; y: number };
  /** Busbar to connect to (first busbar for a branch). */
  bus?: string;
  /** Second busbar of a cable or transformer. */
  bus2?: string;
  /** Third busbar of a three-winding transformer. */
  bus3?: string;
  /** Branch a switch is fitted to. */
  element?: string;
};

export const SINGLE_BUS: ElementKind[] = ["external_grid", "load", "motor", "pv", "generator", "storage", "shunt"];
export const TWO_BUS: ElementKind[] = ["line", "transformer"];

const NODE_W = 116;
const SLOT = 150;

/** Free spot under (or, for a grid infeed, above) a busbar, nearest to `wantX`. */
export function spotOnBus(grid: Grid, busId: string, wantX?: number, above = false): { x: number; y: number } {
  const bus = grid.buses?.find((item) => item.id === busId);
  const x = bus?.layout?.x ?? 100;
  const y = bus?.layout?.y ?? 100;
  const width = bus?.layout?.width ?? 180;
  const rows = [grid.external_grids, grid.loads, grid.motors, grid.static_generators, grid.generators, grid.storages, grid.shunts].flatMap((list) => list ?? []);
  const barY = y + 32;
  const used = rows
    .filter((item) => item.bus === busId && ((item.layout?.y ?? 0) + 43 < barY) === above)
    .map((item) => (item.layout?.x ?? 0) + NODE_W / 2);
  (grid.lines ?? []).forEach((line) => {
    const other = line.from_bus === busId ? line.to_bus : line.to_bus === busId ? line.from_bus : null;
    const far = other && grid.buses?.find((item) => item.id === other);
    if (far && ((far.layout?.y ?? 0) < y) === above) used.push((far.layout?.x ?? 0) + (far.layout?.width ?? 180) / 2);
  });
  (grid.transformers ?? []).forEach((item) => {
    if ((item.hv_bus === busId || item.lv_bus === busId) && ((item.layout?.y ?? 0) + 43 < barY) === above) used.push((item.layout?.x ?? 0) + NODE_W / 2);
  });
  const want = wantX ?? x + width / 2;
  let best = want;
  for (let step = 0; step < 4000; step += 10) {
    const hit = [want + step, want - step].find((at) => at >= x - 200 && used.every((taken) => Math.abs(taken - at) >= SLOT));
    if (hit !== undefined) { best = hit; break; }
  }
  return { x: Math.round(best - NODE_W / 2), y: Math.round(above ? barY - 118 : barY + 46) };
}

/** Empty space below the drawing for a new busbar. */
export function spotForBus(grid: Grid): { x: number; y: number } {
  const placed = [grid.buses, grid.loads, grid.motors, grid.static_generators, grid.generators, grid.storages, grid.shunts, grid.transformers]
    .flatMap((list) => (list ?? []) as Array<{ layout?: { x?: number; y?: number } }>);
  if (!placed.length) return { x: 200, y: 160 };
  const lowest = Math.max(...placed.map((item) => item.layout?.y ?? 0));
  const left = Math.min(...placed.map((item) => item.layout?.x ?? 0));
  return { x: left, y: lowest + 130 };
}

/** Typical starting values for a small synchronous generator. A short circuit cannot run without them. */
export const TYPICAL_GENERATOR = { xdss_pu: 0.15, cos_phi: 0.8 };

/** Returns the new model and the id of the new element, or an explanation. */
export function placeElement(grid: Grid, kind: ElementKind, at: Placement = {}): { grid: Grid; id: string } | { error: string } {
  const buses = grid.buses ?? [];
  if (kind !== "bus" && !buses.length) return { error: "Add a busbar first. Everything else connects to one." };
  const bus = at.bus ?? buses[0]?.id;
  const others = buses.filter((item) => item.id !== bus).map((item) => item.id);
  const id = nextId(grid, kind === "external_grid" ? "grid" : kind);
  const add = (field: keyof Grid, item: Record<string, unknown>) => ({
    grid: { ...grid, [field]: [...((grid[field] as unknown[] | undefined) ?? []), item] } as Grid,
    id: String(item.id),
  });
  const layout = kind === "bus" ? at.position ?? spotForBus(grid) : at.position ?? spotOnBus(grid, bus, undefined, kind === "external_grid");
  const between = () => {
    const a = buses.find((item) => item.id === bus);
    const b = buses.find((item) => item.id === (at.bus2 ?? others[0] ?? bus));
    const middle = (item?: typeof a) => (item?.layout?.x ?? 100) + (item?.layout?.width ?? 180) / 2;
    const narrow = (a?.layout?.width ?? 180) < (b?.layout?.width ?? 180) ? a : b;
    return at.position ?? { x: Math.round(middle(narrow) - NODE_W / 2), y: Math.round(((a?.layout?.y ?? 100) + (b?.layout?.y ?? 300)) / 2 - 11) };
  };
  switch (kind) {
    case "bus":
      return add("buses", { id, name: `Bus ${id.slice(4)}`, vn_kv: 0.4, layout });
    case "external_grid":
      return add("external_grids", { id, name: "Grid infeed", bus, vm_pu: 1, s_sc_max_mva: 250, rx_max: 0.1, layout });
    case "transformer": {
      const second = at.bus2 ?? others[0];
      if (!second) return { error: "A transformer needs two busbars." };
      const kv = (busId: string) => buses.find((item) => item.id === busId)?.vn_kv ?? 0;
      const [hv, lv] = kv(bus) >= kv(second) ? [bus, second] : [second, bus];
      return add("transformers", { id, name: "Transformer", hv_bus: hv, lv_bus: lv, sn_mva: 1, vn_hv_kv: kv(hv) || 11, vn_lv_kv: kv(lv) || 0.4, vk_percent: 5, vkr_percent: 1.1, layout: between() });
    }
    case "transformer3w": {
      if (others.length < 2) return { error: "A three-winding transformer needs three busbars." };
      const picked = at.bus2 && at.bus3 ? [bus, at.bus2, at.bus3] : [bus, ...others].slice(0, 3);
      const [hv, mv, lv] = picked
        .map((busId) => buses.find((item) => item.id === busId)!)
        .sort((a, b) => b.vn_kv - a.vn_kv);
      return add("transformers3w", { id, name: "Three-winding transformer", hv_bus: hv.id, mv_bus: mv.id, lv_bus: lv.id, sn_hv_mva: 10, sn_mv_mva: 10, sn_lv_mva: 5, vn_hv_kv: hv.vn_kv, vn_mv_kv: mv.vn_kv, vn_lv_kv: lv.vn_kv, vk_hv_percent: 10, vk_mv_percent: 8, vk_lv_percent: 12, vkr_hv_percent: 0.5, vkr_mv_percent: 0.4, vkr_lv_percent: 0.6, layout });
    }
    case "line": {
      const second = at.bus2 ?? others[0];
      if (!second || second === bus) return { error: "A cable or line needs two different busbars." };
      return { grid: addLine(grid, bus, second), id };
    }
    case "load": return add("loads", { id, name: "Load", bus, p_mw: 0.1, q_mvar: 0.03, layout });
    case "motor": return add("motors", { id, name: "Motor", bus, kind: "induction", pn_mech_mw: 0.1, cos_phi: 0.85, efficiency_percent: 95, loading_percent: 100, lrc_pu: 6, layout });
    case "pv": return add("static_generators", { id, name: "Solar PV", bus, kind: "pv", p_mw: 0.1, q_mvar: 0, layout });
    case "generator": return add("generators", { id, name: "Generator", bus, p_mw: 0.1, sn_mva: 0.2, ...TYPICAL_GENERATOR, layout });
    case "storage": return add("storages", { id, name: "Battery", bus, p_mw: 0, max_e_mwh: 1, layout });
    case "shunt": return add("shunts", { id, name: "Capacitor bank", bus, q_mvar: -0.05, layout });
    case "switch": {
      const fitted = new Set((grid.switches ?? []).map((item) => `${item.bus}:${item.element}`));
      const spots: Array<Pick<Switch, "bus" | "element_type" | "element">> = [
        ...(grid.lines ?? []).flatMap((item) => [item.from_bus, item.to_bus].map((end) => ({ bus: end, element_type: "line" as const, element: item.id }))),
        ...(grid.transformers ?? []).flatMap((item) => [item.lv_bus, item.hv_bus].map((end) => ({ bus: end, element_type: "transformer" as const, element: item.id }))),
      ].filter((spot) => !fitted.has(`${spot.bus}:${spot.element}`));
      const spot = at.element
        ? spots.find((item) => item.element === at.element && (!at.bus || item.bus === at.bus)) ?? spots.find((item) => item.element === at.element)
        : spots[0];
      if (!spot) return { error: at.element ? "That branch already has a breaker at both ends." : "Add a cable or transformer first. A breaker is fitted to one." };
      return add("switches", { id, name: "Circuit breaker", kind: "CB", ...spot, closed: true, rated_breaking_ka: 36, rated_making_ka: 75.6 });
    }
  }
}
