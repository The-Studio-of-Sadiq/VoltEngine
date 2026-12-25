/** Adding equipment to the model from the canvas or the palette. */

import { addLine, nextId, type ElementKind, type Grid } from "./flow";
import { arrangementGroups } from "./busbarTemplates";
import { REACH, barLimits, boxNodes, drawnBoxes, equipmentBoxes, sldGeometry, type Box } from "./sldGeometry";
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
const NODE_H = 86;
const SLOT = 150;

/** Find the nearest clear arrangement origin, or place it below every obstacle. */
export function freeArrangementOrigin(
  origin: { x: number; y: number },
  bounds: { width: number; height: number },
  obstacles: Box[],
): { x: number; y: number } {
  const snap2 = (value: number) => Math.round(value / 2) * 2;
  const x0 = snap2(origin.x);
  const y0 = snap2(origin.y);
  const fits = (x: number, y: number) => obstacles.every((obstacle) =>
    x + bounds.width <= obstacle.x1 || obstacle.x2 <= x || y + bounds.height <= obstacle.y1 || obstacle.y2 <= y);
  if (fits(x0, y0)) return { x: x0, y: y0 };
  for (let radius = 40; radius <= 2400; radius += 40) {
    const offsets: Array<{ dx: number; dy: number; distance: number }> = [];
    for (let dx = -radius; dx <= radius; dx += 40) {
      offsets.push({ dx, dy: -radius, distance: Math.hypot(dx, radius) });
      offsets.push({ dx, dy: radius, distance: Math.hypot(dx, radius) });
    }
    for (let dy = -radius + 40; dy < radius; dy += 40) {
      offsets.push({ dx: -radius, dy, distance: Math.hypot(radius, dy) });
      offsets.push({ dx: radius, dy, distance: Math.hypot(radius, dy) });
    }
    offsets.sort((a, b) => a.distance - b.distance);
    for (const offset of offsets) {
      const x = snap2(x0 + offset.dx);
      const y = snap2(y0 + offset.dy);
      if (fits(x, y)) return { x, y };
    }
  }
  const bottom = obstacles.length ? Math.max(...obstacles.map((obstacle) => obstacle.y2)) : y0;
  return { x: x0, y: snap2(bottom + 40) };
}

/** Everything on a drawing that a new arrangement must stay clear of. */
export function arrangementObstacles(grid: Grid): Box[] {
  const buses = (grid.buses ?? []).map(({ layout }) => {
    const [x, y] = [layout?.x ?? 100, layout?.y ?? 100];
    return { x1: x - 40, y1: y - 60, x2: x + (layout?.width ?? 180) + 40, y2: y + 124 };
  });
  const equipment = [grid.external_grids, grid.transformers, grid.transformers3w, grid.loads, grid.motors, grid.static_generators, grid.generators, grid.storages, grid.shunts]
    .flatMap((list) => (list ?? []) as Array<{ layout?: { x?: number; y?: number } }>)
    .map(({ layout }) => {
      const [x, y] = [layout?.x ?? 100, layout?.y ?? 100];
      return { x1: x - 40, y1: y - 40, x2: x + 180, y2: y + 126 };
    });
  const notes = (grid.annotations ?? []).map(({ x = 0, y = 0 }) => ({ x1: x - 20, y1: y - 20, x2: x + 210, y2: y + 84 }));
  return [...buses, ...equipment, ...notes];
}

type Spot = { x: number; y: number };
const overlap = (a: Box, b: Box) => a.x1 < b.x2 && b.x1 < a.x2 && a.y1 < b.y2 && b.y1 < a.y2;
const topLeft = (centre: Spot): Spot => ({ x: Math.round(centre.x - NODE_W / 2), y: Math.round(centre.y - NODE_H / 2) });

/** First centre point where a new item on `busIds` covers nothing and all wires still find a clean way.
 *  A place beyond another board (`across`) is only the second choice.
 *  `add` returns the network with the item, called `id`, placed at the given corner. */
function firstCleanSpot(grid: Grid, kind: ElementKind, name: string, id: string, busIds: string[], centres: Spot[], add: (corner: Spot) => Grid): { corner: Spot; across: boolean } | null {
  const nodes = boxNodes(grid);
  const geometry = sldGeometry(grid, nodes);
  const drawn = drawnBoxes(grid, nodes, geometry);
  const crowded = geometry.wires.filter((wire) => wire.crowded).length;
  const groups = arrangementGroups(grid);
  const home = new Set([...busIds, ...groups.filter((group) => group.busIds.some((item) => busIds.includes(item))).flatMap((group) => group.busIds)]);
  const foreignBars = [...geometry.bars.values()].filter((bar) => !bar.dot && !home.has(bar.id));
  const foreignBoards = groups.filter((group) => !home.has(group.busIds[0])).map((group) => {
    const members = group.busIds.flatMap((item) => geometry.bars.get(item) ?? []);
    return { x1: Math.min(...members.map((bar) => bar.x1)), y1: Math.min(...members.map((bar) => bar.y)), x2: Math.max(...members.map((bar) => bar.x2)), y2: Math.max(...members.map((bar) => bar.y)) };
  });
  // A bar is pulled out to an item near its end, but not up to the next bar or point.
  const reaches = busIds.flatMap((item) => {
    const bar = geometry.bars.get(item);
    if (!bar || bar.dot) return [];
    const [low, high] = barLimits(geometry.bars.values(), bar);
    return [{ bar, low: Math.min(low, bar.x1), high: Math.max(high, bar.x2) }];
  });
  let across: Spot | null = null;
  let best: Spot | null = null;
  let fewest = Infinity;
  let clean = 0;
  let tries = 0;
  for (const centre of centres) {
    if (reaches.some(({ bar, low, high }) => (centre.x - 20 < low && bar.x1 - centre.x < REACH) || (centre.x + 20 > high && centre.x - bar.x2 < REACH))) continue;
    const corner = topLeft(centre);
    const { symbol, text } = equipmentBoxes(kind, name, corner.x + NODE_W / 2, corner.y + NODE_H / 2);
    const wide = { x1: symbol.x1 - 14, y1: symbol.y1 - 14, x2: symbol.x2 + 14, y2: symbol.y2 + 14 };
    if (drawn.some((box) => overlap(box, wide) || overlap(box, text))) continue;
    const next = add(corner);
    const { wires } = sldGeometry(next, boxNodes(next));
    const own = wires.filter((wire) => wire.elementId === id);
    if (!own.some((wire) => wire.crowded) && wires.filter((wire) => wire.crowded).length <= crowded) {
      const beyond = foreignBoards.some((box) => overlap(box, symbol)) || own.some((wire) => wire.crossings?.some(([x, y]) =>
        foreignBars.some((bar) => Math.abs(bar.y - y) < 0.5 && x >= bar.x1 - 1 && x <= bar.x2 + 1)));
      if (beyond) {
        across ??= corner;
        tries += 1;
        if (tries >= 40) break;
        continue;
      }
      // A transformer whose wires wind about may do better a little further on.
      const bends = Math.max(...own.map((wire) => wire.points.length - 2));
      if (bends <= 3 || !kind.startsWith("transformer")) return { corner, across: false };
      if (bends < fewest) [best, fewest] = [corner, bends];
      clean += 1;
      if (clean >= 8) break;
    }
    // Every try draws the whole network once.
    tries += 1;
    if (tries >= 40) break;
  }
  const corner = best ?? across;
  return corner && { corner, across: !best };
}

/** 0, 1, -1, 2, -2, ... times `least`, up to `limit`. Over very long distances the steps are wider. */
const outward = (least: number, limit: number) => {
  const step = Math.max(least, limit / 200);
  return Array.from({ length: Math.floor(limit / step) * 2 + 1 }, (_, i) => Math.ceil(i / 2) * (i % 2 ? step : -step));
};

/** Free spot under (or, for a grid infeed, above) a busbar, nearest to `wantX`. */
export function spotOnBus(grid: Grid, busId: string, wantX?: number, above = false): Spot {
  const groups = arrangementGroups(grid);
  if (!groups.length) return plainSpotOnBus(grid, busId, wantX, above);
  const bus = grid.buses?.find((item) => item.id === busId);
  const centreOf = (item?: typeof bus): Spot => ({ x: (item?.layout?.x ?? 100) + (item?.layout?.width ?? 180) / 2, y: (item?.layout?.y ?? 100) + 32 });
  const at = centreOf(bus);
  const members = groups.find((group) => group.busIds.includes(busId))?.busIds ?? [];
  const row = (up: boolean, index: number) => at.y + (up ? -75 - index * 120 : 89 + index * 120);
  const centres: Spot[] = [];
  if (members.length && bus?.kind === "node") {
    const others = (grid.buses ?? []).filter((item) => members.includes(item.id) && item.id !== busId);
    const spots = [bus, ...others].map(centreOf);
    const ring = others.every((item) => item.kind === "node");
    const linked = (grid.switches ?? []).filter((sw) => sw.element_type === "bus" && (sw.bus === busId || sw.element === busId))
      .map((sw) => centreOf(grid.buses?.find((item) => item.id === (sw.bus === busId ? sw.element : sw.bus))).y);
    const middleY = (Math.min(...spots.map((p) => p.y)) + Math.max(...spots.map((p) => p.y))) / 2;
    // Equipment goes on the side the bay points to; in a ring, away from its middle.
    const up = ring ? at.y <= middleY
      : linked.some((y) => y > at.y + 10) && !linked.some((y) => y < at.y - 10) ? true
        : linked.some((y) => y < at.y - 10) ? false : above;
    const aside = !ring ? 0 : at.x >= Math.max(...spots.map((p) => p.x)) ? SLOT : at.x <= Math.min(...spots.map((p) => p.x)) ? -SLOT : 0;
    for (let index = 0; index < 6; index += 1) {
      centres.push({ x: at.x, y: row(up, index) });
      if (aside) centres.push({ x: at.x + aside, y: row(up, index) });
    }
    for (let index = 0; index < 6; index += 1) for (const dx of outward(50, 600)) centres.push({ x: at.x + dx, y: row(up, index) });
  } else {
    const first = plainSpotOnBus(grid, busId, wantX, above);
    if (!members.length) centres.push({ x: first.x + NODE_W / 2, y: first.y + NODE_H / 2 });
    const want = wantX ?? at.x;
    const half = (bus?.layout?.width ?? 180) / 2;
    const columns = outward(10, half + 260).map((dx) => want + dx).filter((x) => Math.abs(x - at.x) <= half + 260);
    const near = columns.filter((x) => Math.abs(x - want) <= 300);
    for (const list of [near, columns]) {
      for (const up of [above, !above]) for (const x of list) centres.push({ x, y: row(up, 0) });
    }
    for (let index = 1; index < 8; index += 1) for (const up of [above, !above]) for (const x of columns) centres.push({ x, y: row(up, index) });
  }
  const id = "__spot__";
  const name = "Capacitor bank";
  const found = firstCleanSpot(grid, above ? "external_grid" : "load", name, id, [busId], centres, (corner) => above
    ? { ...grid, external_grids: [...(grid.external_grids ?? []), { id, name, bus: busId, layout: corner } as NonNullable<Grid["external_grids"]>[number]] }
    : { ...grid, loads: [...(grid.loads ?? []), { id, name, bus: busId, p_mw: 0, layout: corner } as NonNullable<Grid["loads"]>[number]] });
  return found?.corner ?? plainSpotOnBus(grid, busId, wantX, above);
}

/** Position of a transformer between two (or three) busbars, on the whole network or on one diagram's view of it. */
export function transformerSpot(grid: Grid, busIds: string[]): Spot {
  const buses = busIds.map((id) => grid.buses?.find((item) => item.id === id));
  const [a, b] = buses;
  const middle = (item?: typeof a) => (item?.layout?.x ?? 100) + (item?.layout?.width ?? 180) / 2;
  const narrow = (a?.layout?.width ?? 180) < (b?.layout?.width ?? 180) ? a : b;
  const plain = busIds.length > 2
    ? plainSpotOnBus(grid, busIds[0])
    : { x: Math.round(middle(narrow) - NODE_W / 2), y: Math.round(((a?.layout?.y ?? 100) + (b?.layout?.y ?? 300)) / 2 - 11) };
  const groups = arrangementGroups(grid);
  if (!groups.length) return plain;

  // An arrangement is one box; so is a plain busbar.
  const boxes = buses.map((bus): Box => {
    const group = groups.find((item) => item.busIds.includes(bus?.id ?? ""));
    const members = group ? (grid.buses ?? []).filter((item) => group.busIds.includes(item.id)) : [bus];
    return {
      x1: Math.min(...members.map((item) => item?.layout?.x ?? 100)),
      y1: Math.min(...members.map((item) => item?.layout?.y ?? 100)) + 8,
      x2: Math.max(...members.map((item) => (item?.layout?.x ?? 100) + (item?.layout?.width ?? 180))),
      y2: Math.max(...members.map((item) => item?.layout?.y ?? 100)) + 40,
    };
  });
  const mean = {
    x: buses.reduce((sum, bus) => sum + middle(bus), 0) / buses.length,
    y: buses.reduce((sum, bus) => sum + (bus?.layout?.y ?? 100) + 32, 0) / buses.length,
  };
  const reach = (spot: Spot) => buses.reduce((sum, bus) => sum + Math.abs(middle(bus) - spot.x) + Math.abs((bus?.layout?.y ?? 100) + 32 - spot.y), 0);
  const gap = (low: "x1" | "y1", high: "x2" | "y2"): [number, number] | null => {
    const [from, to] = [Math.min(...boxes.map((box) => box[high])), Math.max(...boxes.map((box) => box[low]))];
    return to - from >= NODE_H ? [from, to] : null;
  };
  const between: Spot[] = [];
  const rows = gap("y1", "y2");
  const columns = gap("x1", "x2");
  if (rows) {
    const centre = (rows[0] + rows[1]) / 2;
    const heights = outward(20, (rows[1] - rows[0]) / 2 - 30).map((dy) => centre + dy);
    for (const dx of outward(20, 600)) for (const y of heights) between.push({ x: mean.x + dx, y });
  } else if (columns) {
    const centre = (columns[0] + columns[1]) / 2;
    const across = outward(20, (columns[1] - columns[0]) / 2 - 20).map((dx) => centre + dx);
    for (const dy of outward(20, 600)) for (const x of across) between.push({ x, y: mean.y + dy });
  }
  const left = Math.min(...boxes.map((box) => box.x1)) - 200;
  const right = Math.max(...boxes.map((box) => box.x2)) + 200;
  const top = Math.min(...boxes.map((box) => box.y1)) - 200;
  const bottom = Math.max(...boxes.map((box) => box.y2)) + 200;
  const everywhere = (): Spot[] => {
    const [stepX, stepY] = [Math.max(40, (right - left) / 60), Math.max(40, (bottom - top) / 60)];
    const spots: Spot[] = [];
    for (let i = 0; i <= (right - left) / stepX; i += 1) for (let j = 0; j <= (bottom - top) / stepY; j += 1) spots.push({ x: left + i * stepX, y: top + j * stepY });
    return spots.sort((p, q) => reach(p) - reach(q));
  };

  const id = "__spot__";
  const [hv, second, third] = [...buses].sort((p, q) => (q?.vn_kv ?? 0) - (p?.vn_kv ?? 0)).map((bus) => bus?.id ?? "");
  const kind = busIds.length > 2 ? "transformer3w" : "transformer";
  const add = (layout: Spot): Grid => busIds.length > 2
    ? { ...grid, transformers3w: [...(grid.transformers3w ?? []), { id, hv_bus: hv, mv_bus: second, lv_bus: third, layout } as NonNullable<Grid["transformers3w"]>[number]] }
    : { ...grid, transformers: [...(grid.transformers ?? []), { id, hv_bus: hv, lv_bus: second, layout } as NonNullable<Grid["transformers"]>[number]] };
  const inArrangement = busIds.some((busId) => groups.some((group) => group.busIds.includes(busId)));
  const first: Spot[] = inArrangement ? [] : [{ x: plain.x + NODE_W / 2, y: plain.y + NODE_H / 2 }];
  let across: Spot | null = null;
  for (const centres of [() => first, () => between, everywhere, () => [{ x: right, y: mean.y }]]) {
    const found = firstCleanSpot(grid, kind, "Transformer", id, busIds, centres(), add);
    if (found && !found.across) return found.corner;
    across ??= found?.corner ?? null;
  }
  return across ?? topLeft({ x: right, y: mean.y });
}

/** Free spot under (or above) a busbar that looks only at what is connected to it. */
function plainSpotOnBus(grid: Grid, busId: string, wantX?: number, above = false): { x: number; y: number } {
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
  const single = () => at.position ?? spotOnBus(grid, bus, undefined, kind === "external_grid");
  switch (kind) {
    case "bus":
      return add("buses", { id, name: `Bus ${id.slice(4)}`, vn_kv: 0.4, layout: at.position ?? spotForBus(grid) });
    case "external_grid":
      return add("external_grids", { id, name: "Grid infeed", bus, vm_pu: 1, s_sc_max_mva: 250, rx_max: 0.1, layout: single() });
    case "transformer": {
      const second = at.bus2 ?? others[0];
      if (!second) return { error: "A transformer needs two busbars." };
      const kv = (busId: string) => buses.find((item) => item.id === busId)?.vn_kv ?? 0;
      const [hv, lv] = kv(bus) >= kv(second) ? [bus, second] : [second, bus];
      return add("transformers", { id, name: "Transformer", hv_bus: hv, lv_bus: lv, sn_mva: 1, vn_hv_kv: kv(hv) || 11, vn_lv_kv: kv(lv) || 0.4, vk_percent: 5, vkr_percent: 1.1, layout: at.position ?? transformerSpot(grid, [bus, second]) });
    }
    case "transformer3w": {
      if (others.length < 2) return { error: "A three-winding transformer needs three busbars." };
      const picked = at.bus2 && at.bus3 ? [bus, at.bus2, at.bus3] : [bus, ...others].slice(0, 3);
      const [hv, mv, lv] = picked
        .map((busId) => buses.find((item) => item.id === busId)!)
        .sort((a, b) => b.vn_kv - a.vn_kv);
      return add("transformers3w", { id, name: "Three-winding transformer", hv_bus: hv.id, mv_bus: mv.id, lv_bus: lv.id, sn_hv_mva: 10, sn_mv_mva: 10, sn_lv_mva: 5, vn_hv_kv: hv.vn_kv, vn_mv_kv: mv.vn_kv, vn_lv_kv: lv.vn_kv, vk_hv_percent: 10, vk_mv_percent: 8, vk_lv_percent: 12, vkr_hv_percent: 0.5, vkr_mv_percent: 0.4, vkr_lv_percent: 0.6, layout: at.position ?? transformerSpot(grid, picked) });
    }
    case "line": {
      const second = at.bus2 ?? others[0];
      if (!second || second === bus) return { error: "A cable or line needs two different busbars." };
      return { grid: addLine(grid, bus, second), id };
    }
    case "load": return add("loads", { id, name: "Load", bus, p_mw: 0.1, q_mvar: 0.03, layout: single() });
    case "motor": return add("motors", { id, name: "Motor", bus, kind: "induction", pn_mech_mw: 0.1, cos_phi: 0.85, efficiency_percent: 95, loading_percent: 100, lrc_pu: 6, layout: single() });
    case "pv": return add("static_generators", { id, name: "Solar PV", bus, kind: "pv", p_mw: 0.1, q_mvar: 0, layout: single() });
    case "generator": return add("generators", { id, name: "Generator", bus, p_mw: 0.1, sn_mva: 0.2, ...TYPICAL_GENERATOR, layout: single() });
    case "storage": return add("storages", { id, name: "Battery", bus, p_mw: 0, max_e_mwh: 1, layout: single() });
    case "shunt": return add("shunts", { id, name: "Capacitor bank", bus, q_mvar: -0.05, layout: single() });
    case "switch": {
      if (at.element && (grid.switches ?? []).some((item) => item.id === at.element && item.element_type === "bus")) {
        return { error: "This is a bus switch already." };
      }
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
