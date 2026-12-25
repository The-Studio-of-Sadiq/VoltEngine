/** Where everything on the single-line diagram goes: busbar extents, wire
 *  routes, switch and label positions. Pure, so the canvas and the exporter
 *  draw the same picture from the same model. Stored layouts are never changed:
 *  a busbar is only *drawn* longer when equipment hangs just past its end. */

import { gridToFlow, type Grid } from "./flow";
import type { Switch } from "./voltgrid";
import { symbolHalf } from "./symbols";
import { arrangementGroups, intermediateJointIds } from "./busbarTemplates";

export type Pt = [number, number];
export type BoxNode = { id: string; kind: string; x: number; y: number; w: number; h: number; dot: boolean; fixed?: boolean };
export type GeoBar = { id: string; x1: number; x2: number; y: number; dot: boolean };
export type GeoSwitch = { id: string; x: number; y: number; vertical: boolean; subtype: string; closed: boolean; name: string; rating: number | null; hideLabel?: boolean };
export type GeoWire = {
  id: string;
  /** Element whose result and selection this wire shows. */
  elementId: string;
  role: "line" | "coupler" | "lead";
  bus: string;
  points: Pt[];
  /** Busbars this wire passes over without connecting: drawn as a hop. */
  crossings?: Pt[];
  switches: GeoSwitch[];
  label: { x: number; y: number; vertical: boolean; below?: boolean };
  open: boolean;
  hideLabel?: boolean;
  /** No clean path exists: the wire touches something it is not connected to. */
  crowded?: boolean;
};
export type SldGeometry = { bars: Map<string, GeoBar>; centres: Map<string, { cx: number; cy: number }>; wires: GeoWire[] };

/** Equipment this far past the end of a busbar still pulls the bar out to it. */
export const REACH = 280;
const SLOT = 44;
const SWITCH_AT = 38;
const SIDE_OFFSET = 48;
const HOP_R = 6;
/** A smaller hop no longer stands out from the busbar. */
const HOP_MIN = 4.5;
/** Bars and points closer than this in height read as one line. */
const LEVEL = 20;

type Side = "top" | "bottom";
type Terminal = { id: string; x: number; y: number; dir: 1 | -1 };
/** What a wire connects and which switches it carries, for drawing it again. */
type WireSpec = { from: string; to?: string; terminal?: Terminal; atStart: Switch[]; atEnd: Switch[]; coupler?: Switch };

export function sldGeometry(grid: Grid, nodes: BoxNode[]): SldGeometry {
  const groups = arrangementGroups(grid);
  const { geometry, specs, short } = plainGeometry(grid, nodes, groups.length > 0);
  if (!groups.length) return geometry;
  routeArrangements(grid, nodes, geometry, specs, groups);
  geometry.wires.forEach((wire) => {
    if (short.has(`${wire.bus} ${wire.elementId}`) || wire.crossings?.some((at) => !hopRadius(wire.points, wire.crossings!, at))) wire.crowded = true;
  });
  return geometry;
}

/** How far a bar may be drawn to the left and right before it reaches another bar or point on its level. */
export function barLimits(bars: Iterable<GeoBar>, bar: GeoBar): [number, number] {
  let [low, high] = [-Infinity, Infinity];
  for (const other of bars) {
    if (other === bar || Math.abs(other.y - bar.y) >= LEVEL) continue;
    if (other.x1 < bar.x1) low = Math.max(low, other.x2 + LEVEL);
    if (other.x2 > bar.x2) high = Math.min(high, other.x1 - LEVEL);
  }
  return [low, high];
}

/** Drawing boxes of the whole model at its stored positions. */
export function boxNodes(grid: Grid): BoxNode[] {
  return gridToFlow(grid).nodes.map((node) => ({
    id: node.id,
    kind: String(node.data.elementKind),
    x: node.position.x,
    y: node.position.y,
    w: Number(node.width ?? node.style?.width ?? 116),
    h: Number(node.height ?? node.style?.height ?? 86),
    dot: node.data.subtype === "node",
  }));
}

/** Short routes that look only at the two ends. Networks without an arrangement are drawn entirely this way. */
function plainGeometry(grid: Grid, nodes: BoxNode[], keepApart: boolean): { geometry: SldGeometry; specs: WireSpec[]; short: Set<string> } {
  const bars = new Map<string, GeoBar>();
  const centres = new Map<string, { cx: number; cy: number }>();
  const fixed = new Set<string>();
  for (const node of nodes) {
    const cx = node.x + node.w / 2;
    const cy = node.y + node.h / 2;
    if (node.kind === "bus") {
      bars.set(node.id, { id: node.id, x1: node.dot ? cx : node.x, x2: node.dot ? cx : node.x + node.w, y: cy, dot: !!node.dot });
      if (node.fixed) fixed.add(node.id);
    } else centres.set(node.id, { cx, cy });
  }

  const terminals: Array<{ id: string; kind: string; bus: string }> = [
    ...(grid.external_grids ?? []).map((e) => ({ id: e.id, kind: "external_grid", bus: e.bus })),
    ...(grid.static_generators ?? []).map((e) => ({ id: e.id, kind: "pv", bus: e.bus })),
    ...(grid.generators ?? []).map((e) => ({ id: e.id, kind: "generator", bus: e.bus })),
    ...(grid.storages ?? []).map((e) => ({ id: e.id, kind: "storage", bus: e.bus })),
    ...(grid.loads ?? []).map((e) => ({ id: e.id, kind: "load", bus: e.bus })),
    ...(grid.motors ?? []).map((e) => ({ id: e.id, kind: "motor", bus: e.bus })),
    ...(grid.shunts ?? []).map((e) => ({ id: e.id, kind: "shunt", bus: e.bus })),
  ];

  // 1. Pull busbars out to the equipment that hangs just past their ends.
  const short = new Set<string>();
  const reach = (busId: string, elementId: string) => {
    const bar = bars.get(busId);
    const at = centres.get(elementId);
    if (!bar || !at || bar.dot || fixed.has(busId)) return;
    const left = at.cx - 20 < bar.x1 && bar.x1 - at.cx < REACH;
    const right = at.cx + 20 > bar.x2 && at.cx - bar.x2 < REACH;
    if (!left && !right) return;
    const [low, high] = keepApart ? barLimits(bars.values(), bar) : [-Infinity, Infinity];
    if (left) bar.x1 = Math.min(bar.x1, Math.max(low, at.cx - 20));
    if (right) bar.x2 = Math.max(bar.x2, Math.min(high, at.cx + 20));
    if (at.cx < bar.x1 || at.cx > bar.x2) short.add(`${busId} ${elementId}`);
  };
  terminals.forEach((e) => reach(e.bus, e.id));
  (grid.transformers ?? []).forEach((e) => { reach(e.hv_bus, e.id); reach(e.lv_bus, e.id); });
  (grid.transformers3w ?? []).forEach((e) => { reach(e.hv_bus, e.id); reach(e.mv_bus, e.id); reach(e.lv_bus, e.id); });

  // 2. Attachment points already taken on each side of each busbar.
  const taken = new Map<string, number[]>();
  const slots = (bus: string, side: Side) => {
    const key = `${side}:${bus}`;
    let list = taken.get(key);
    if (!list) taken.set(key, (list = []));
    return list;
  };
  const clamp = (bar: GeoBar, x: number) => bar.x2 - bar.x1 < 24 ? (bar.x1 + bar.x2) / 2 : Math.min(bar.x2 - 10, Math.max(bar.x1 + 10, x));
  /** Free x in [lo, hi] nearest to `want`, clear of every list given. */
  const free = (lo: number, hi: number, want: number, lists: number[][]) => {
    const ok = (x: number) => lists.every((list) => list.every((used) => Math.abs(used - x) >= SLOT));
    for (let step = 0; step <= hi - lo + SLOT; step += 8) {
      if (want + step <= hi && ok(want + step)) return want + step;
      if (want - step >= lo && ok(want - step)) return want - step;
    }
    return want;
  };

  const switchesOf = new Map<string, Switch[]>();
  (grid.switches ?? []).forEach((sw) => {
    const list = switchesOf.get(sw.element) ?? [];
    list.push(sw);
    switchesOf.set(sw.element, list);
  });
  const wires: GeoWire[] = [];
  const specs: WireSpec[] = [];
  const push = (wire: Omit<GeoWire, "switches" | "label" | "open">, startSwitches: Switch[], endSwitches: Switch[], ends: Pick<WireSpec, "from" | "to" | "terminal">) => {
    const points = tidy(wire.points);
    const placed: GeoSwitch[] = [];
    const place = (list: Switch[], from: Pt[]) => list.forEach((sw, index) => {
      const at = along(from, SWITCH_AT + index * 44);
      placed.push(geoSwitch(sw, at.x, at.y, at.vertical));
    });
    place(startSwitches, points);
    place(endSwitches, [...points].reverse());
    wires.push({ ...wire, points, switches: placed, label: labelSpot(points, startSwitches.length, endSwitches.length), open: placed.some((sw) => !sw.closed) });
    specs.push({ ...ends, atStart: startSwitches, atEnd: endSwitches });
  };

  /** From a terminal (leaving in `dir`) to a busbar, bar end first. */
  const lead = (id: string, elementId: string, busId: string, x: number, y: number, dir: 1 | -1) => {
    const bar = bars.get(busId);
    if (!bar) return;
    const ahead = (bar.y - y) * dir > 6;
    const side: Side = (ahead ? dir < 0 : dir > 0) ? "bottom" : "top";
    let points: Pt[];
    const direct = clamp(bar, x);
    if (ahead && Math.abs(direct - x) < 11) {
      slots(busId, side).push(x);
      points = [[x, bar.y], [x, y]];
    } else if (ahead) {
      const at = free(bar.x1, bar.x2, direct, [slots(busId, side)]);
      slots(busId, side).push(at);
      const mid = y + dir * Math.max(12, Math.abs(bar.y - y) / 2);
      points = [[at, bar.y], [at, mid], [x, mid], [x, y]];
    } else {
      // The busbar is behind the terminal: go round the symbol.
      const round = x + (direct < x ? -64 : 64);
      const at = free(bar.x1, bar.x2, clamp(bar, round), [slots(busId, side)]);
      slots(busId, side).push(at);
      points = [[at, bar.y], [at, y + dir * 14], [x, y + dir * 14], [x, y]];
    }
    push({ id, elementId, role: "lead", bus: busId, points }, (switchesOf.get(elementId) ?? []).filter((sw) => sw.element_type !== "bus" && sw.bus === busId), [],
      { from: busId, terminal: { id: elementId, x, y, dir } });
  };

  for (const e of terminals) {
    const at = centres.get(e.id);
    const bar = bars.get(e.bus);
    if (!at || !bar) continue;
    const dir = at.cy >= bar.y ? -1 : 1;
    lead(`connection-${e.id}`, e.id, e.bus, at.cx, at.cy + dir * symbolHalf(e.kind), dir);
  }
  for (const e of grid.transformers ?? []) {
    const at = centres.get(e.id);
    if (!at) continue;
    const hvUp = (bars.get(e.hv_bus)?.y ?? 0) <= (bars.get(e.lv_bus)?.y ?? 0);
    const half = symbolHalf("transformer");
    lead(`connection-${e.id}-hv`, e.id, e.hv_bus, at.cx, at.cy + (hvUp ? -half : half), hvUp ? -1 : 1);
    lead(`connection-${e.id}-lv`, e.id, e.lv_bus, at.cx, at.cy + (hvUp ? half : -half), hvUp ? 1 : -1);
  }
  for (const e of grid.transformers3w ?? []) {
    const at = centres.get(e.id);
    if (!at) continue;
    const middle = (id: string) => { const bar = bars.get(id); return bar ? (bar.x1 + bar.x2) / 2 : 0; };
    const mvLeft = middle(e.mv_bus) <= middle(e.lv_bus);
    lead(`connection-${e.id}-hv`, e.id, e.hv_bus, at.cx, at.cy - 25, -1);
    lead(`connection-${e.id}-mv`, e.id, e.mv_bus, at.cx + (mvLeft ? -10 : 10), at.cy + 25, 1);
    lead(`connection-${e.id}-lv`, e.id, e.lv_bus, at.cx + (mvLeft ? 10 : -10), at.cy + 25, 1);
  }

  // 3. Busbar to busbar: cables, lines and bus couplers.
  let bend = 0;
  const between = (from: GeoBar, to: GeoBar): Pt[] => {
    if (Math.abs(from.y - to.y) >= 36) {
      const [up, low] = from.y < to.y ? [from, to] : [to, from];
      const lo = Math.max(up.x1, low.x1) + (up.dot || low.dot ? 0 : 10);
      const hi = Math.min(up.x2, low.x2) - (up.dot || low.dot ? 0 : 10);
      const upSlots = slots(up.id, "bottom");
      const lowSlots = slots(low.id, "top");
      let points: Pt[];
      if (lo <= hi) {
        const narrow = up.x2 - up.x1 < low.x2 - low.x1 ? up : low;
        const x = free(lo, hi, Math.min(hi, Math.max(lo, (narrow.x1 + narrow.x2) / 2)), [upSlots, lowSlots]);
        upSlots.push(x);
        lowSlots.push(x);
        points = [[x, up.y], [x, low.y]];
      } else {
        const ux = free(up.x1, up.x2, clamp(up, (low.x1 + low.x2) / 2), [upSlots]);
        const lx = free(low.x1, low.x2, clamp(low, (up.x1 + up.x2) / 2), [lowSlots]);
        upSlots.push(ux);
        lowSlots.push(lx);
        const mid = (up.y + low.y) / 2 + ((bend++ % 5) - 2) * 9;
        points = [[ux, up.y], [ux, mid], [lx, mid], [lx, low.y]];
      }
      return from === up ? points : points.reverse();
    }
    const [left, right] = from.x1 + from.x2 <= to.x1 + to.x2 ? [from, to] : [to, from];
    let points: Pt[];
    if (left.x2 < right.x1) {
      const mid = (left.x2 + right.x1) / 2;
      points = [[left.x2, left.y], [mid, left.y], [mid, right.y], [right.x1, right.y]];
    } else {
      const drop = Math.max(left.y, right.y) + 44 + (bend++ % 5) * 9;
      points = [[left.x1 + 10, left.y], [left.x1 + 10, drop], [right.x2 - 10, drop], [right.x2 - 10, right.y]];
    }
    return from === left ? points : points.reverse();
  };
  for (const e of grid.lines ?? []) {
    const from = bars.get(e.from_bus);
    const to = bars.get(e.to_bus);
    if (!from || !to || from === to) continue;
    const own = (switchesOf.get(e.id) ?? []).filter((sw) => sw.element_type === "line");
    push({ id: e.id, elementId: e.id, role: "line", bus: e.from_bus, points: between(from, to) },
      own.filter((sw) => sw.bus !== e.to_bus), own.filter((sw) => sw.bus === e.to_bus),
      { from: e.from_bus, to: e.to_bus });
  }
  for (const sw of (grid.switches ?? []).filter((item) => item.element_type === "bus")) {
    const from = bars.get(sw.bus);
    const to = bars.get(sw.element);
    if (!from || !to || from === to) continue;
    const points = tidy(between(from, to));
    const at = along(points, pathLength(points) / 2);
    wires.push({
      id: sw.id, elementId: sw.id, role: "coupler", bus: sw.bus, points,
      switches: [geoSwitch(sw, at.x, at.y, at.vertical)], label: { x: at.x, y: at.y, vertical: at.vertical }, open: sw.closed === false,
    });
    specs.push({ from: sw.bus, to: sw.element, atStart: [], atEnd: [], coupler: sw });
  }
  return { geometry: { bars, centres, wires }, specs, short };
}

const geoSwitch = (sw: Switch, x: number, y: number, vertical: boolean): GeoSwitch => ({
  id: sw.id, x, y, vertical,
  subtype: [sw.kind ?? "CB", sw.instrument ?? ""].filter(Boolean).join("+").toUpperCase(),
  closed: sw.closed !== false,
  name: sw.name || sw.id,
  rating: sw.rated_breaking_ka ?? null,
});

// ---- Networks with a busbar arrangement -----------------------------------
// Wires that touch an arrangement, or pass through its box, are drawn again on
// a path that is clear of everything else. All other wires stay as they are.

export type Box = { x1: number; y1: number; x2: number; y2: number };
type Obstacle = Box & {
  kind: "symbol" | "dot" | "corner" | "text" | "reading";
  /** Element or connection point it belongs to. */
  id?: string;
  arranged: boolean;
};
/** A straight piece of a wire. `tap` is the connection point it leaves from: another wire of that point may share it. */
type Run = Box & { vertical: boolean; tap?: string; arranged: boolean };
type Bar = Box & { id: string; y: number; arranged: boolean };
type Scene = { obstacles: Cells<Obstacle>; runs: Cells<Run>; bars: Cells<Bar> };

/** Items sorted into squares, so that a question about a small area does not look at the whole drawing. */
class Cells<T extends Box> {
  readonly all: T[] = [];
  private readonly squares = new Map<number, number[]>();
  private readonly wide: number[] = [];
  private seen: number[] = [];
  private round = 0;

  private range(box: Box): [number, number, number, number] {
    // Beyond the limit a square number plus one would be the same number again.
    const square = (value: number) => Math.max(-1e9, Math.min(1e9, Math.floor(value / 200)));
    return [square(box.x1), square(box.x2), square(box.y1), square(box.y2)];
  }

  push(...items: T[]): void {
    for (const item of items) {
      const index = this.all.push(item) - 1;
      const [x1, x2, y1, y2] = this.range(item);
      if (!((x2 - x1 + 1) * (y2 - y1 + 1) <= 60)) { this.wide.push(index); continue; }
      for (let x = x1; x <= x2; x += 1) for (let y = y1; y <= y2; y += 1) {
        const key = x * 65536 + y;
        const list = this.squares.get(key);
        if (list) list.push(index);
        else this.squares.set(key, [index]);
      }
    }
  }

  /** Items that overlap `box`. */
  in(box: Box): T[] {
    const out: T[] = [];
    const [x1, x2, y1, y2] = this.range(box);
    if (!((x2 - x1 + 1) * (y2 - y1 + 1) <= this.all.length)) return this.all.filter((item) => hit(item, box));
    this.round += 1;
    const take = (index: number) => {
      if (this.seen[index] === this.round) return;
      this.seen[index] = this.round;
      if (hit(this.all[index], box)) out.push(this.all[index]);
    };
    this.wide.forEach(take);
    for (let x = x1; x <= x2; x += 1) for (let y = y1; y <= y2; y += 1) this.squares.get(x * 65536 + y)?.forEach(take);
    return out;
  }
}
/** "cut" is where a passing wire enters or leaves the area that is drawn again. */
type End = { kind: "dot" | "terminal" | "bar" | "cut"; id: string; x1: number; x2: number; y: number };
type Clearance = { pad: number; gap: number; text: boolean; readings: boolean };

/** Tried in this order. The last one runs over text, so its wires are marked crowded. */
const ROOMY: Clearance = { pad: 8, gap: 14, text: true, readings: true };
const TIGHT: Clearance = { pad: 0, gap: 8, text: true, readings: false };
const OVER_TEXT: Clearance = { pad: 0, gap: 8, text: false, readings: false };

const BEND = 40;
const CROSS = 100;
const HOP = 80;
/** Keeps one busy drawing from freezing the canvas; wires beyond it are marked crowded. */
const SEARCH_LIMIT = 6_000_000;
const MOST_LANES = 180;

const EVERYWHERE: Box = { x1: -Infinity, y1: -Infinity, x2: Infinity, y2: Infinity };
const join = (a: Box, b: Box): Box => ({ x1: Math.min(a.x1, b.x1), y1: Math.min(a.y1, b.y1), x2: Math.max(a.x2, b.x2), y2: Math.max(a.y2, b.y2) });
const hit = (a: Box, b: Box) => a.x1 < b.x2 && b.x1 < a.x2 && a.y1 < b.y2 && b.y1 < a.y2;
const grow = (box: Box, x: number, y = x): Box => ({ x1: box.x1 - x, y1: box.y1 - y, x2: box.x2 + x, y2: box.y2 + y });
const around = (points: Pt[]): Box => {
  const box = { x1: Infinity, y1: Infinity, x2: -Infinity, y2: -Infinity };
  for (const [x, y] of points) {
    box.x1 = Math.min(box.x1, x);
    box.y1 = Math.min(box.y1, y);
    box.x2 = Math.max(box.x2, x);
    box.y2 = Math.max(box.y2, y);
  }
  return box;
};
/** Names longer than the bay pitch cannot be kept clear, so the width is limited. */
const textSize = (text: string, limit: number) => Math.min(limit, text.length * 7.2);

function switchBoxes(sw: GeoSwitch): { symbol: Box; text: Box } {
  const width = textSize(sw.name, 84);
  return sw.vertical
    ? { symbol: { x1: sw.x - 13, y1: sw.y - 16, x2: sw.x + 13, y2: sw.y + 16 }, text: { x1: sw.x + 24, y1: sw.y - 14, x2: sw.x + 24 + width, y2: sw.y + 16 } }
    : { symbol: { x1: sw.x - 16, y1: sw.y - 13, x2: sw.x + 16, y2: sw.y + 13 }, text: { x1: sw.x - 20, y1: sw.y + 20, x2: sw.x - 20 + width, y2: sw.y + 50 } };
}

function lineLabelBox(label: GeoWire["label"], name: string): Box {
  const width = Math.max(48, textSize(name, 110));
  if (label.vertical) return { x1: label.x - 8, y1: label.y - 14, x2: label.x + 16 + width, y2: label.y + 16 };
  return label.below
    ? { x1: label.x - 12, y1: label.y + 4, x2: label.x - 12 + width, y2: label.y + 32 }
    : { x1: label.x - 40, y1: label.y - 26, x2: label.x - 40 + width, y2: label.y - 2 };
}

/** Symbol and label of one item of equipment, centred on `cx`, `cy`. */
export function equipmentBoxes(kind: string, name: string, cx: number, cy: number): { symbol: Box; text: Box } {
  const transformer = kind === "transformer" || kind === "transformer3w";
  const half = symbolHalf(kind);
  const side = kind === "transformer3w" ? 24 : 15;
  const start = transformer ? 30 : 24;
  const width = Math.max(transformer ? 112 : 64, textSize(name, 130));
  return {
    symbol: { x1: cx - side, y1: cy - half, x2: cx + side, y2: cy + half },
    text: { x1: cx + start, y1: cy - 16, x2: cx + start + width, y2: cy + 18 },
  };
}

const EQUIPMENT = [
  ["external_grids", "external_grid"], ["loads", "load"], ["motors", "motor"], ["static_generators", "pv"], ["generators", "generator"],
  ["storages", "storage"], ["shunts", "shunt"], ["transformers", "transformer"], ["transformers3w", "transformer3w"],
] as const;

/** Everything but the wires, as far as it lies in `area`. */
function emptyScene(grid: Grid, nodes: BoxNode[], geometry: SldGeometry, area: Box, arranged: (id: string) => boolean): Scene {
  const scene: Scene = { obstacles: new Cells(), runs: new Cells(), bars: new Cells() };
  const hidden = intermediateJointIds(grid);
  for (const bus of grid.buses ?? []) {
    const bar = geometry.bars.get(bus.id);
    if (!bar || !hit({ x1: bar.x1 - 1, y1: bar.y - 1, x2: bar.x2 + 1, y2: bar.y + 1 }, area)) continue;
    const own = arranged(bar.id);
    const width = textSize(bus.name || bus.id, bar.dot ? 84 : 170);
    if (!bar.dot) {
      scene.bars.push({ id: bar.id, y: bar.y, arranged: own, x1: bar.x1, y1: bar.y - 3, x2: bar.x2, y2: bar.y + 3 });
      scene.obstacles.push({ kind: "text", id: bar.id, arranged: own, x1: bar.x1, y1: bar.y - 22, x2: bar.x1 + width, y2: bar.y - 7 });
      continue;
    }
    scene.obstacles.push({ kind: "dot", id: bar.id, arranged: own, x1: bar.x1 - 5, y1: bar.y - 5, x2: bar.x1 + 5, y2: bar.y + 5 });
    if (hidden.has(bar.id)) continue;
    scene.obstacles.push({ kind: "text", id: bar.id, arranged: own, x1: bar.x1 + 9, y1: bar.y - 22, x2: bar.x1 + 9 + width, y2: bar.y - 7 });
    scene.obstacles.push({ kind: "reading", id: bar.id, arranged: own, x1: bar.x1 + 9, y1: bar.y + 6, x2: bar.x1 + 79, y2: bar.y + 20 });
  }
  for (const [field, kind] of EQUIPMENT) {
    for (const item of grid[field] ?? []) {
      const at = geometry.centres.get(item.id);
      if (!at || !hit({ x1: at.cx - 20, y1: at.cy - 20, x2: at.cx + 160, y2: at.cy + 20 }, area)) continue;
      const own = arranged(item.id);
      const { symbol, text } = equipmentBoxes(kind, item.name || item.id, at.cx, at.cy);
      scene.obstacles.push({ kind: "symbol", id: item.id, arranged: own, ...symbol }, { kind: "text", id: item.id, arranged: own, ...text });
    }
  }
  for (const node of nodes) {
    if (node.kind === "annotation") scene.obstacles.push({ kind: "text", id: node.id, arranged: false, x1: node.x, y1: node.y, x2: node.x + node.w, y2: node.y + node.h });
  }
  return scene;
}

/** Add a finished wire to the scene, so that later wires keep clear of it. */
function record(scene: Scene, wire: GeoWire, spec: WireSpec, bars: Map<string, GeoBar>, arranged: boolean, lineName = ""): void {
  const { points } = wire;
  const symbols = wire.switches.map(switchBoxes);
  const last = points.length - 1;
  const tap = (id: string | undefined) => (id && bars.get(id)?.dot ? id : undefined);
  for (let i = 1; i <= last; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    const vertical = Math.abs(a[0] - b[0]) < 0.5;
    const box = around([a, b]);
    const [low, high] = vertical ? [box.y1, box.y2] : [box.x1, box.x2];
    const add = (from: number, to: number, id?: string) => {
      if (to - from > 0.5) scene.runs.push({ ...box, ...(vertical ? { y1: from, y2: to } : { x1: from, x2: to }), vertical, tap: id, arranged });
    };
    const forward = vertical ? b[1] > a[1] : b[0] > a[0];
    const [startTap, endTap] = [i === 1 ? tap(spec.from) : undefined, i === last ? tap(spec.to) : undefined];
    const [lowTap, highTap] = forward ? [startTap, endTap] : [endTap, startTap];
    // Up to its first switch a wire is still the connection point itself. A cable is so only right beside it.
    const edges = symbols.filter(({ symbol }) => hit(symbol, grow(box, 1))).map(({ symbol }) => (vertical ? [symbol.y1, symbol.y2] : [symbol.x1, symbol.x2]));
    const reach = wire.role === "line" ? 40 : high - low;
    const lowEnd = lowTap ? Math.min(low + reach, high, ...edges.map((edge) => edge[0])) : low;
    const highEnd = highTap ? Math.max(high - reach, lowEnd, ...edges.map((edge) => edge[1])) : high;
    add(low, lowEnd, lowTap);
    // The next wire may start right behind the switch, so the rest gives way a little.
    add(lowEnd + (lowTap ? 5 : 0), highEnd - (highTap ? 5 : 0));
    add(highEnd, high, highTap);
    if (i < last) {
      scene.obstacles.push({ kind: "corner", id: startTap ?? (i === last - 1 ? tap(spec.to) : undefined), arranged, x1: b[0] - 3, y1: b[1] - 3, x2: b[0] + 3, y2: b[1] + 3 });
    }
  }
  for (const { symbol, text } of symbols) scene.obstacles.push({ kind: "symbol", arranged, ...symbol }, { kind: "text", arranged, ...text });
  if (wire.role === "line") scene.obstacles.push({ kind: "text", arranged, ...lineLabelBox(wire.label, lineName) });
}

/** Everything a finished drawing covers, for finding room for new items. */
export function drawnBoxes(grid: Grid, nodes: BoxNode[], geometry: SldGeometry): Box[] {
  const { obstacles, bars } = emptyScene(grid, nodes, geometry, EVERYWHERE, () => false);
  const names = new Map((grid.lines ?? []).map((line) => [line.id, line.name || line.id]));
  return [
    ...obstacles.all.filter((item) => item.kind !== "reading"),
    ...bars.all,
    ...geometry.wires.flatMap((wire) => [
      ...wire.points.slice(1).map((point, i) => around([wire.points[i], point])),
      ...wire.switches.flatMap((sw) => Object.values(switchBoxes(sw))),
      ...(wire.role === "line" ? [lineLabelBox(wire.label, names.get(wire.elementId) ?? "")] : []),
    ]),
  ];
}

/** What a horizontal piece, a vertical piece and a bend must stay out of, and what costs extra to cross. */
type Rules = { h: Box[]; v: Box[]; turn: Box[]; stop: Box[]; crossH: Box[]; crossV: Box[]; hop: Box[]; shareH: Box[]; shareV: Box[] };

function rulesFor(scene: Scene, ends: End[], room: Clearance, area: Box, only: "all" | "arranged" | "arranged wires" = "all", barred?: Set<Run>): Rules {
  const rules: Rules = { h: [], v: [], turn: [], stop: [], crossH: [], crossV: [], hop: [], shareH: [], shareV: [] };
  const mine = new Set(ends.map((end) => end.id));
  const near = grow(area, 24);
  for (const item of scene.obstacles.in(near)) {
    if (only === "arranged" && !item.arranged) continue;
    const own = item.id !== undefined && mine.has(item.id);
    if (item.kind === "text" || item.kind === "reading") {
      if (item.kind === "text" ? !room.text : !room.readings) continue;
      const box = grow(item, 2 + room.pad / 4);
      rules.h.push(box);
      rules.v.push(box);
    } else if (item.kind === "dot" && own) {
      // A wire may only leave its own connection point straight, and bends further out.
      const [x, y] = [(item.x1 + item.x2) / 2, (item.y1 + item.y2) / 2];
      const wide = { x1: x - 12, y1: y - 12, x2: x + 12, y2: y + 12 };
      rules.h.push({ ...wide, y2: y }, { ...wide, y1: y });
      rules.v.push({ ...wide, x2: x }, { ...wide, x1: x });
      rules.turn.push({ ...wide, x2: x }, { ...wide, x1: x }, { ...wide, y2: y }, { ...wide, y1: y });
    } else if (item.kind === "symbol" && own) {
      rules.h.push(grow(item, 6 + room.pad, 12));
      rules.v.push({ ...item, x1: item.x1 - 6 - room.pad, x2: item.x2 + 6 + room.pad });
    } else if (item.kind !== "corner" || !own) {
      const margin = item.kind === "corner" ? 5 : 6 + room.pad;
      // A switch may stand close to the end of its wire, where the next wire goes on in line with it.
      const inLine = item.kind === "symbol" && !item.id ? 2 : margin;
      const upright = item.y2 - item.y1 > item.x2 - item.x1;
      rules.h.push(grow(item, upright ? margin : inLine, margin));
      rules.v.push(grow(item, margin, upright ? inLine : margin));
    }
  }
  for (const bar of scene.bars.in(near)) {
    const box = { x1: bar.x1 - 8, y1: bar.y - 12, x2: bar.x2 + 8, y2: bar.y + 12 };
    if (only === "arranged" && !bar.arranged) continue;
    if (mine.has(bar.id)) {
      rules.h.push({ ...box, x1: bar.x1, x2: bar.x2 });
      rules.stop.push({ ...box, y1: bar.y - 1, y2: bar.y + 1 });
    } else {
      rules.h.push(grow(box, 0, room.pad / 2));
      rules.v.push({ ...box, x2: bar.x1 + 4 }, { ...box, x1: bar.x2 - 4 });
      rules.hop.push({ x1: bar.x1, y1: bar.y, x2: bar.x2, y2: bar.y });
    }
  }
  for (const run of scene.runs.in(near)) {
    if (only !== "all" && !run.arranged) continue;
    const shared = !!run.tap && mine.has(run.tap) && !barred?.has(run);
    const { x1, y1, x2, y2 } = run;
    const box = { x1, y1, x2, y2 };
    if (shared) {
      // On the shared piece itself, but not close beside it.
      const wide = run.vertical ? grow(box, room.gap, 0) : grow(box, 0, room.gap);
      const sides: Box[] = run.vertical ? [{ ...wide, x2: x1 }, { ...wide, x1 }] : [{ ...wide, y2: y1 }, { ...wide, y1 }];
      (run.vertical ? rules.v : rules.h).push(...sides);
      rules.turn.push(...sides);
      (run.vertical ? rules.shareV : rules.shareH).push(box);
    } else {
      (run.vertical ? rules.v : rules.h).push(run.vertical ? grow(box, room.gap, 6) : grow(box, 6, room.gap));
      rules.turn.push(grow(box, 8));
      (run.vertical ? rules.crossH : rules.crossV).push(box);
    }
  }
  return rules;
}

const inside = (box: Box, x: number, y: number) => x > box.x1 && x < box.x2 && y > box.y1 && y < box.y2;

/** True when a whole path keeps to the rules, from its first point to its last. */
function pathClear(points: Pt[], rules: Rules): boolean {
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    const vertical = Math.abs(a[0] - b[0]) < 0.5;
    const box = around([a, b]);
    if ((vertical ? rules.v : rules.h).some((other) => hit(box, other))) return false;
    if (i < points.length - 1 && (rules.turn.some((other) => inside(other, b[0], b[1])) || rules.stop.some((other) => inside(other, b[0], b[1])))) return false;
    if (vertical && rules.stop.some((other) => box.x1 > other.x1 && box.x1 < other.x2 && box.y1 < other.y1 && box.y2 > other.y2)) return false;
  }
  return true;
}

/** A piece that a path shares with another wire of the same connection point, but not in one stretch from that point.
 *  It would look like a second joint. */
function strayRun(points: Pt[], scene: Scene, ends: End[]): Run | undefined {
  const runs = scene.runs.in(grow(around(points), 1)).filter((run) => run.tap && ends.some((end) => end.id === run.tap));
  if (!runs.length) return undefined;
  for (const end of ends) {
    const path = Math.abs(points[0][0] - end.x1) < 1 && Math.abs(points[0][1] - end.y) < 1 ? points : [...points].reverse();
    const shared: Array<{ from: number; to: number; run: Run }> = [];
    let walked = 0;
    for (let i = 1; i < path.length; i += 1) {
      const [a, b] = [path[i - 1], path[i]];
      const vertical = Math.abs(a[0] - b[0]) < 0.5;
      const [along, across] = vertical ? [1, 0] : [0, 1];
      for (const run of runs) {
        if (run.tap !== end.id || run.vertical !== vertical || Math.abs((vertical ? run.x1 : run.y1) - a[across]) > 0.5) continue;
        const [low, high] = vertical ? [run.y1, run.y2] : [run.x1, run.x2];
        const from = Math.max(low, Math.min(a[along], b[along]));
        const to = Math.min(high, Math.max(a[along], b[along]));
        if (to - from < 0.5) continue;
        const distances = [Math.abs(from - a[along]), Math.abs(to - a[along])];
        shared.push({ from: walked + Math.min(...distances), to: walked + Math.max(...distances), run });
      }
      walked += segment(a, b);
    }
    shared.sort((p, q) => p.from - q.from);
    let reached = 0;
    for (const piece of shared) {
      if (piece.from > reached + 0.5) return piece.run;
      reached = Math.max(reached, piece.to);
    }
  }
  return undefined;
}

/** Index of the first value above `at` in a sorted list. */
function above(list: ArrayLike<number>, at: number): number {
  let [low, high] = [0, list.length];
  while (low < high) {
    const middle = (low + high) >> 1;
    if (list[middle] > at + 0.001) high = middle;
    else low = middle + 1;
  }
  return low;
}

/** Cheapest clear path from one end to the other: short, few bends, few crossings. */
function search(from: End, to: End, rules: Rules, area: Box, budget: { left: number }): Pt[] | null {
  const xs: number[] = [];
  const ys: number[] = [];
  for (const list of [rules.h, rules.v, rules.turn]) {
    for (const box of list) { xs.push(box.x1, box.x2); ys.push(box.y1, box.y2); }
  }
  const middle = (from.y + to.y) / 2;
  const columns = [area.x1, area.x2];
  for (const end of [from, to]) {
    if (end.kind === "bar") columns.push(end.x1, end.x2, end.x1 + 10, end.x2 - 10, (end.x1 + end.x2) / 2);
    else columns.push(end.x1, end.x1 - SIDE_OFFSET, end.x1 + SIDE_OFFSET);
  }
  const lanes = (list: number[], needed: number[], low: number, high: number) => {
    const distinct = (values: number[]) => {
      const sorted = Float64Array.from(values.filter((at) => at >= low && at <= high)).sort();
      let count = 0;
      for (const at of sorted) if (!count || at - sorted[count - 1] > 0.01) sorted[count++] = at;
      return sorted.subarray(0, count);
    };
    const every = distinct([...list, ...needed]);
    if (every.length <= MOST_LANES) return every;
    // Long wires in a busy drawing: fewer lanes to choose from, but each is still checked in full.
    const stride = every.length / MOST_LANES;
    return distinct([...Array.from({ length: MOST_LANES }, (_, i) => every[Math.floor(i * stride)]), ...needed]);
  };
  const X = lanes(xs, columns, area.x1, area.x2);
  const Y = lanes(ys, [area.y1, area.y2, middle, from.y, to.y], area.y1, area.y2);
  const [nx, ny] = [X.length, Y.length];
  const size = nx * ny;
  if (size > budget.left) return null;
  budget.left -= size;

  // Mark on the lanes what is blocked or costs extra. A piece runs from its node to the next one right or down.
  const shutH = new Uint8Array(size);
  const shutV = new Uint8Array(size);
  const noTurn = new Uint8Array(size);
  const closed = new Uint8Array(size);
  const extraH = new Float32Array(size);
  const extraV = new Float32Array(size);
  const first = (list: Float64Array, at: number) => above(list, at);
  const before = (list: Float64Array, at: number) => above(list, at - 0.002);
  const cells = (box: Box, wide: boolean, tall: boolean, mark: (cell: number) => void) => {
    const i1 = Math.max(0, first(X, box.x1) - (wide ? 1 : 0));
    const i2 = before(X, box.x2);
    const j1 = Math.max(0, first(Y, box.y1) - (tall ? 1 : 0));
    const j2 = before(Y, box.y2);
    for (let j = j1; j < j2; j += 1) for (let i = i1; i < i2; i += 1) mark(j * nx + i);
  };
  for (const box of rules.h) cells(box, true, false, (at) => { shutH[at] = 1; });
  for (const box of rules.v) cells(box, false, true, (at) => { shutV[at] = 1; });
  for (const box of rules.turn) cells(box, false, false, (at) => { noTurn[at] = 1; });
  for (const box of rules.stop) cells(box, false, false, (at) => { closed[at] = 1; });
  // A crossing is counted once, on the piece that starts on or before it.
  const across = (box: Box, extra: Float32Array, cost: number) => {
    if (extra === extraH) {
      const i = first(X, box.x1) - 1;
      if (i < 0) return;
      for (let j = first(Y, box.y1); j < before(Y, box.y2); j += 1) extra[j * nx + i] += cost;
    } else {
      const j = first(Y, box.y1) - 1;
      if (j < 0) return;
      for (let i = first(X, box.x1); i < before(X, box.x2); i += 1) extra[j * nx + i] += cost;
    }
  };
  for (const box of rules.crossH) across(box, extraH, CROSS);
  for (const box of rules.crossV) across(box, extraV, CROSS);
  for (const box of rules.hop) across(box, extraV, HOP);
  // Sharing the first piece of another wire is correct but reads less well than an own way out.
  for (const box of rules.shareH) cells(grow(box, 0, 0.5), true, false, (at) => { extraH[at] += 3 * (X[at % nx + 1] - X[at % nx] || 0); });
  for (const box of rules.shareV) cells(grow(box, 0.5, 0), false, true, (at) => { extraV[at] += 3 * (Y[Math.floor(at / nx) + 1] - Y[Math.floor(at / nx)] || 0); });

  const column = (x: number) => Math.min(nx - 1, before(X, x + 0.002) - 1);
  const row = (y: number) => Math.min(ny - 1, before(Y, y + 0.002) - 1);
  const V = 1;
  const goals = new Uint8Array(size * 2);
  const starts: number[] = [];
  const mark = (end: End, use: (state: number) => void) => {
    const j = row(end.y);
    if (end.kind === "bar") {
      for (let i = 0; i < nx; i += 1) if (X[i] >= end.x1 + 9.9 && X[i] <= end.x2 - 9.9) use((j * nx + i) * 2 + V);
      if (from.kind !== "terminal" && to.kind !== "terminal" && Math.abs(from.y - to.y) < 36) {
        use((j * nx + column(end.x1)) * 2);
        use((j * nx + column(end.x2)) * 2);
      }
    } else {
      const at = (j * nx + column(end.x1)) * 2;
      use(at + V);
      if (end.kind !== "terminal") use(at);
    }
  };
  mark(from, (state) => starts.push(state));
  mark(to, (state) => { goals[state] = 1; });
  // What is left at least: the way there, and a bend if the direction is wrong.
  const estimate = (i: number, j: number, vertical: number) => {
    const [dx, dy] = [Math.max(0, to.x1 - X[i], X[i] - to.x2), Math.abs(Y[j] - to.y)];
    return dx + dy + ((vertical ? dx : dy) > 0.01 ? BEND : 0);
  };

  const cost = new Float64Array(size * 2).fill(Infinity);
  const back = new Int32Array(size * 2).fill(-1);
  const heap = new Heap();
  for (const state of starts) {
    cost[state] = 0;
    const cell = state >> 1;
    heap.push(estimate(cell % nx, Math.floor(cell / nx), state & 1), state);
  }
  for (;;) {
    const state = heap.pop();
    if (state < 0) return null;
    if (state >= size * 2) continue;
    const done = cost[state];
    if (done < 0) continue;
    const cell = state >> 1;
    const vertical = state & 1;
    const i = cell % nx;
    const j = (cell - i) / nx;
    if (goals[state] && back[state] >= 0) {
      const points: Pt[] = [];
      for (let at = state; at >= 0; at = back[at]) points.push([X[(at >> 1) % nx], Y[Math.floor((at >> 1) / nx)]]);
      return straighten(points.reverse());
    }
    cost[state] = -1 - done;
    const start = back[state] < 0;
    if (!start && closed[cell]) continue;
    const go = (next: number, price: number, turned: number) => {
      const at = next * 2 + turned;
      if (cost[at] < 0) return;
      const total = done + price;
      if (total >= cost[at] - 1e-9) return;
      cost[at] = total;
      back[at] = state;
      const ni = next % nx;
      heap.push(total + estimate(ni, (next - ni) / nx, turned), at);
    };
    // Lanes halfway between both ends look best, so bends further away cost slightly more.
    const bend = BEND + 0.03 * Math.abs(Y[j] - middle);
    const mayTurn = !start && !noTurn[cell];
    if (!vertical || mayTurn) {
      const extra = vertical ? bend : 0;
      if (i + 1 < nx && !shutH[cell]) go(cell + 1, X[i + 1] - X[i] + extraH[cell] + extra, 0);
      if (i > 0 && !shutH[cell - 1]) go(cell - 1, X[i] - X[i - 1] + extraH[cell - 1] + extra, 0);
    }
    if (vertical || mayTurn) {
      const extra = vertical ? 0 : bend;
      if (j + 1 < ny && !shutV[cell]) go(cell + nx, Y[j + 1] - Y[j] + extraV[cell] + extra, 1);
      if (j > 0 && !shutV[cell - nx]) go(cell - nx, Y[j] - Y[j - 1] + extraV[cell - nx] + extra, 1);
    }
  }
}

/** Both ends in one line with nothing between them: the plain straight wire. */
function straightPaths(from: End, to: End): Pt[][] {
  const inset = (end: End) => (end.kind === "bar" ? 10 : 0);
  const low = Math.max(from.x1 + inset(from), to.x1 + inset(to));
  const high = Math.min(from.x2 - inset(from), to.x2 - inset(to));
  if (low <= high + 0.5 && Math.abs(from.y - to.y) > 0.5) {
    const narrow = from.x2 - from.x1 < to.x2 - to.x1 ? from : to;
    const want = Math.min(high, Math.max(low, (narrow.x1 + narrow.x2) / 2));
    const columns = [want];
    for (let step = 8; step <= Math.min(400, high - low); step += 8) columns.push(want + step, want - step);
    return columns.filter((x) => x >= low - 0.5 && x <= high + 0.5).map((x) => [[x, from.y], [x, to.y]]);
  }
  if (Math.abs(from.y - to.y) < 0.5 && from.kind !== "terminal" && to.kind !== "terminal") {
    if (from.x2 < to.x1) return [[[from.x2, from.y], [to.x1, to.y]]];
    if (to.x2 < from.x1) return [[[from.x1, from.y], [to.x2, to.y]]];
  }
  return [];
}

function routeArrangements(grid: Grid, nodes: BoxNode[], geometry: SldGeometry, specs: WireSpec[], groups: Array<{ busIds: string[] }>): void {
  const { bars, centres, wires } = geometry;
  const groupOf = new Map<string, number>();
  groups.forEach((group, index) => group.busIds.forEach((id) => groupOf.set(id, index)));

  // Equipment on one arrangement only belongs to its box; everything connected to an arrangement counts as part of it.
  const arranged = new Set(groupOf.keys());
  const equipment = new Map<string, number | null>();
  specs.forEach((spec) => {
    if (!spec.terminal) return;
    const group = groupOf.get(spec.from) ?? null;
    const known = equipment.get(spec.terminal.id);
    equipment.set(spec.terminal.id, known === undefined || known === group ? group : null);
    if (group !== null) arranged.add(spec.terminal.id);
  });
  const boxes = groups.map((): Box => ({ x1: Infinity, y1: Infinity, x2: -Infinity, y2: -Infinity }));
  const widen = (index: number | null | undefined, item: Box) => { if (typeof index === "number") boxes[index] = join(boxes[index], item); };
  groupOf.forEach((index, id) => {
    const bar = bars.get(id);
    if (bar) widen(index, { x1: bar.x1 - 10, y1: bar.y - 24, x2: bar.dot ? bar.x2 + 90 : bar.x2, y2: bar.y + 10 });
  });
  equipment.forEach((index, id) => {
    const at = centres.get(id);
    if (at) widen(index, { x1: at.cx - 24, y1: at.cy - 24, x2: at.cx + 90, y2: at.cy + 24 });
  });

  const own: number[] = [];
  const passing: number[] = [];
  const others: number[] = [];
  let area = boxes.reduce(join);
  wires.forEach((wire, index) => {
    const spec = specs[index];
    if (groupOf.has(spec.from) || (spec.to !== undefined && groupOf.has(spec.to)) || (spec.terminal && arranged.has(spec.terminal.id))) {
      own.push(index);
      const [first, last] = [wire.points[0], wire.points[wire.points.length - 1]];
      area = join(area, around([first, last]));
      return;
    }
    const passes = boxes.some((box) => wire.points.some(([bx, by], i) => {
      if (!i) return false;
      const [ax, ay] = wire.points[i - 1];
      return Math.min(ax, bx) < box.x2 + 8 && Math.max(ax, bx) > box.x1 - 8 && Math.min(ay, by) < box.y2 + 8 && Math.max(ay, by) > box.y1 - 8;
    }));
    (passes ? passing : others).push(index);
  });
  // No route goes further out than this, so the rest of a large drawing can be left aside.
  area = grow(area, 600);
  const scene = emptyScene(grid, nodes, geometry, area, (id) => arranged.has(id));
  const lineNames = new Map((grid.lines ?? []).map((line) => [line.id, line.name || line.id]));
  const remember = (index: number, isArranged: boolean) =>
    record(scene, wires[index], specs[index], bars, isArranged, lineNames.get(wires[index].elementId));
  for (const index of others) {
    const { points } = wires[index];
    if (points.some(([x, y], i) => i > 0 && hit({ x1: Math.min(x, points[i - 1][0]) - 1, y1: Math.min(y, points[i - 1][1]) - 1, x2: Math.max(x, points[i - 1][0]) + 1, y2: Math.max(y, points[i - 1][1]) + 1 }, area))) remember(index, false);
  }

  const budget = { left: SEARCH_LIMIT };
  const endAt = (id: string): End => {
    const bar = bars.get(id)!;
    return { kind: bar.dot ? "dot" : "bar", id, x1: bar.x1, x2: bar.x2, y: bar.y };
  };
  const endsOf = (spec: WireSpec): [End, End] => {
    const { terminal } = spec;
    return [endAt(spec.from), terminal ? { kind: "terminal", id: terminal.id, x1: terminal.x, x2: terminal.x, y: terminal.y } : endAt(spec.to!)];
  };

  /** Busbars that a path passes over. */
  const hops = (points: Pt[], ends: string[]): Pt[] => scene.bars.in(grow(around(points), 1)).flatMap((bar) => ends.includes(bar.id) ? [] : points.flatMap((b, i): Pt[] => {
    const a = points[i - 1];
    return a && Math.abs(a[0] - b[0]) < 0.5 && b[0] >= bar.x1 - 1 && b[0] <= bar.x2 + 1 && Math.min(a[1], b[1]) < bar.y - 2 && Math.max(a[1], b[1]) > bar.y + 2 ? [[b[0], bar.y]] : [];
  }));
  const covered = (box: Box, kinds: Array<Obstacle["kind"]>) => scene.obstacles.in(box).some((item) => kinds.includes(item.kind));
  const symbolFree = (symbol: Box, crossings: Pt[]) =>
    // The ends of a symbol are plain wire, so they may touch a connection point.
    !covered(grow(symbol, -2), ["dot"]) && !covered(symbol, ["symbol", "corner"]) &&
    !scene.runs.in(grow(symbol, 3)).length &&
    !scene.bars.in(symbol).length &&
    !crossings.some(([x, y]) => hit({ x1: x - 1, y1: y - 8, x2: x + 1, y2: y + 8 }, symbol));

  /** First place for a switch where its symbol covers nothing, tried in order of `distances` along the path. */
  const fitSwitch = (sw: Switch, points: Pt[], distances: number[], crossings: Pt[], placed: GeoSwitch[], clearText: boolean): GeoSwitch | null => {
    for (const distance of distances) {
      let left = distance;
      for (let i = 1; i < points.length; i += 1) {
        const [a, b] = [points[i - 1], points[i]];
        const length = segment(a, b);
        if (left > length) { left -= length; continue; }
        if (left < 18 || length - left < 18) break;
        const vertical = Math.abs(a[0] - b[0]) < 0.5;
        const item = geoSwitch(sw, a[0] + (b[0] - a[0]) * left / length, a[1] + (b[1] - a[1]) * left / length, vertical);
        const { symbol, text } = switchBoxes(item);
        if (symbolFree(symbol, crossings) && !placed.some((other) => hit(switchBoxes(other).symbol, symbol)) &&
          !(clearText && (covered(text, ["symbol", "dot", "text"]) || scene.runs.in(text).length > 0 || points.some((point, k) => k > 0 && hit(around([points[k - 1], point]), text))))) return item;
        break;
      }
    }
    return null;
  };
  /** A bus switch sits in the middle of the longest free stretch of its wire. */
  const couplerDistances = (points: Pt[], crossings: Pt[]): number[] => {
    const stretches: Array<[number, number]> = [];
    let walked = 0;
    for (let i = 1; i < points.length; i += 1) {
      const [a, b] = [points[i - 1], points[i]];
      const length = segment(a, b);
      const cuts = crossings.filter(([x, y]) => Math.abs(x - a[0]) < 0.5 && Math.abs(x - b[0]) < 0.5 && y > Math.min(a[1], b[1]) && y < Math.max(a[1], b[1]))
        .map(([, y]) => Math.abs(y - a[1])).sort((p, q) => p - q);
      [0, ...cuts].forEach((low, k) => stretches.push([walked + low, walked + (cuts[k] ?? length)]));
      walked += length;
    }
    const step = Math.max(10, walked / 400);
    const every = Array.from({ length: Math.floor(walked / step) }, (_, i) => i * step);
    return [...stretches.sort((p, q) => (q[1] - q[0]) - (p[1] - p[0])).map(([low, high]) => (low + high) / 2), ...every];
  };

  const lineLabel = (points: Pt[], placed: GeoSwitch[], name: string): GeoWire["label"] => {
    const spots: Array<{ label: GeoWire["label"]; rank: number }> = [];
    for (let i = 1; i < points.length; i += 1) {
      const [a, b] = [points[i - 1], points[i]];
      const vertical = Math.abs(a[0] - b[0]) < 0.5;
      const length = segment(a, b);
      if (length < (vertical ? 40 : 90)) continue;
      for (let k = 1; k < 16; k += 1) {
        const part = k / 16;
        spots.push({ rank: Math.min(length, 400) - Math.abs(part - 0.5) * 200, label: { x: a[0] + (b[0] - a[0]) * part, y: a[1] + (b[1] - a[1]) * part, vertical, ...(vertical ? {} : { below: true }) } });
      }
    }
    spots.sort((p, q) => q.rank - p.rank);
    const overlaps = (label: GeoWire["label"]): number => {
      const box = lineLabelBox(label, name);
      const beside = label.vertical ? { ...box, x1: label.x + 12 } : box;
      const onItem = covered(box, ["symbol", "dot", "text"]) || scene.bars.in(box).length > 0 ||
        placed.some((sw) => { const { symbol, text } = switchBoxes(sw); return hit(symbol, box) || hit(text, box); });
      const onWire = scene.runs.in(box).length > 0 || points.some((point, i) => i > 0 && hit(around([points[i - 1], point]), beside));
      return (onItem ? 2 : 0) + (onWire ? 1 : 0);
    };
    let best = { label: labelSpot(points, 0, 0), overlap: 4 };
    for (const { label } of spots) {
      const overlap = overlaps(label);
      if (overlap < best.overlap) best = { label, overlap };
      if (!overlap) break;
    }
    return best.label;
  };

  /** Put switches and label on a path. Null when a switch finds no room, unless the path is taken anyway. */
  const dress = (index: number, points: Pt[], anyway: boolean, clearText: boolean): GeoWire | null => {
    const { atStart, atEnd, coupler, from, to } = specs[index];
    const wire = wires[index];
    const crossings = hops(points, [from, to ?? ""]);
    const placed: GeoSwitch[] = [];
    let crowded = false;
    const put = (sw: Switch, path: Pt[], distances: number[], fallback: number) => {
      const fit = fitSwitch(sw, path, distances, crossings, placed, clearText);
      if (!fit) crowded = true;
      const at = along(path, fallback);
      placed.push(fit ?? geoSwitch(sw, at.x, at.y, at.vertical));
    };
    const fromEnd = (list: Switch[], path: Pt[]) => list.forEach((sw, k) => {
      const first = SWITCH_AT + k * 44;
      const reach = Math.max(first, pathLength(path) - 18);
      const step = Math.max(6, (reach - first) / 400);
      put(sw, path, Array.from({ length: Math.floor((reach - first) / step) + 1 }, (_, i) => first + i * step), first);
    });
    if (coupler) put(coupler, points, couplerDistances(points, crossings), pathLength(points) / 2);
    fromEnd(atStart, points);
    fromEnd(atEnd, [...points].reverse());
    if (crowded && !anyway) return null;
    const { crowded: _, ...rest } = wire;
    return {
      ...rest, points, crossings, switches: placed, open: placed.some((sw) => !sw.closed), ...(crowded ? { crowded } : {}),
      label: coupler ? { x: placed[0].x, y: placed[0].y, vertical: placed[0].vertical }
        : wire.role === "line" ? lineLabel(points, placed, lineNames.get(wire.elementId) ?? "") : labelSpot(points, atStart.length, atEnd.length),
    };
  };
  /** An end that already lies on something else can never be drawn without a false joint. */
  const misplaced = (end: End): boolean => {
    if (end.kind === "cut") return false;
    const mine = end.kind === "terminal" ? scene.obstacles.in({ x1: end.x1 - 30, x2: end.x1 + 30, y1: end.y - 60, y2: end.y + 60 }).find((item) => item.kind === "symbol" && item.id === end.id) : undefined;
    const box = mine ?? (end.kind === "dot" ? grow({ x1: end.x1, x2: end.x2, y1: end.y, y2: end.y }, 9) : undefined);
    if (!box) return false;
    return scene.bars.in(grow(box, 3, 2)).length > 0 ||
      scene.obstacles.in(box).some((item) => (item.kind === "symbol" || item.kind === "dot") && item.id !== end.id && item.id !== undefined);
  };
  const accept = (index: number, wire: GeoWire) => {
    wires[index] = endsOf(specs[index]).some(misplaced) ? { ...wire, crowded: true } : wire;
    remember(index, true);
  };

  const straight = (index: number): boolean => {
    const spec = specs[index];
    const [from, to] = endsOf(spec);
    let paths = straightPaths(from, to);
    // A terminal is left upwards or downwards, never back through its own symbol.
    if (spec.terminal && (from.y - to.y) * spec.terminal.dir <= 0) paths = [];
    if (!paths.length) return false;
    const rules = rulesFor(scene, [from, to], TIGHT, around(paths.flat()));
    for (const path of paths) {
      const wire = pathClear(path, rules) && !strayRun(path, scene, [from, to]) ? dress(index, path, false, false) : null;
      if (wire) { accept(index, wire); return true; }
    }
    return false;
  };

  /** A second selector disconnector: down beside the connection point and into its side. */
  const beside = (index: number): boolean => {
    const [from, to] = endsOf(specs[index]);
    const [bar, dot] = from.kind === "bar" ? [from, to] : [to, from];
    if (bar.kind !== "bar" || dot.kind !== "dot") return false;
    const paths: Pt[][] = [];
    for (const offset of [SIDE_OFFSET, SIDE_OFFSET + 20, SIDE_OFFSET + 40]) {
      for (const x of [dot.x1 + offset, dot.x1 - offset]) {
        if (x >= bar.x1 + 10 && x <= bar.x2 - 10) paths.push([[x, bar.y], [x, dot.y], [dot.x1, dot.y]]);
      }
    }
    if (!paths.length) return false;
    const rules = rulesFor(scene, [from, to], TIGHT, around(paths.flat()));
    for (const path of paths) {
      const wire = pathClear(path, rules) && !strayRun(path, scene, [from, to]) ? dress(index, path, false, true) : null;
      if (wire) {
        accept(index, from === bar ? wire : { ...wire, points: [...path].reverse() });
        return true;
      }
    }
    return false;
  };

  const find = (from: End, to: End, tries: Array<[Clearance, number]>, rulesOf: (room: Clearance, area: Box, barred: Set<Run>) => Rules, ok: (path: Pt[], attempt: number) => boolean): void => {
    const span = around([[from.x1, from.y], [to.x1, to.y], ...(from.kind === "bar" && to.kind === "bar" ? [[from.x2, from.y], [to.x2, to.y]] as Pt[] : [])]);
    for (const [attempt, [room, margin]] of tries.entries()) {
      const zone = grow(span, margin);
      const barred = new Set<Run>();
      while (barred.size < 4) {
        const path = search(from, to, rulesOf(room, zone, barred), zone, budget);
        const stray = path && strayRun(path, scene, [from, to]);
        if (stray) { barred.add(stray); continue; }
        if (path && ok(path, attempt)) return;
        break;
      }
    }
  };
  const route = (index: number) => {
    const [from, to] = endsOf(specs[index]);
    let drawn: GeoWire | null = null;
    const tries: Array<[Clearance, number]> = [[ROOMY, 120], [TIGHT, 120], [TIGHT, 500], [ROOMY, 120], [TIGHT, 120], [OVER_TEXT, 500]];
    find(from, to, tries, (room, zone, barred) => rulesFor(scene, [from, to], room, zone, "all", barred), (path, attempt) => {
      const last = attempt === tries.length - 1;
      // A switch name may be crossed only when no path leaves it free.
      drawn = dress(index, path, last, attempt < 3);
      if (drawn && last) drawn = { ...drawn, crowded: true };
      return !!drawn;
    });
    if (!drawn) {
      // The plain route may stop beside a connection point.
      const { points } = wires[index];
      const reach = (end: End, [x, y]: Pt): Pt[] => (end.kind === "dot" && Math.abs(x - end.x1) > 0.5 ? [[end.x1, y]] : []);
      drawn = { ...dress(index, [...reach(from, points[0]), ...points, ...reach(to, points[points.length - 1])], true, false)!, crowded: true };
    }
    accept(index, drawn);
  };

  /** A wire that only passes keeps its way outside the arrangement and is led around inside it. */
  const lead = (index: number) => {
    const wire = wires[index];
    const spec = specs[index];
    const [from, to] = endsOf(spec);
    const { points } = wire;
    const kept = rulesFor(scene, [from, to], TIGHT, around(points), "arranged");
    if (pathClear(points, kept) && wire.switches.every((sw) => symbolFree(switchBoxes(sw).symbol, []))) {
      wires[index] = { ...wire, crossings: hops(points, [spec.from, spec.to ?? ""]) };
      remember(index, true);
      return;
    }
    const zones = boxes.map((box) => grow(box, 40)).filter((zone) => points.some((p, i) => i > 0 && hit(around([points[i - 1], p]), zone)));
    const zone = zones.reduce(join);
    const enter = (path: Pt[], end: End): { end: End; outside: Pt[] } => {
      if (inside(zone, path[0][0], path[0][1])) return { end, outside: [] };
      for (let i = 1; i < path.length; i += 1) {
        const [a, b] = [path[i - 1], path[i]];
        if (!hit(around([a, b]), zone)) continue;
        const at: Pt = Math.abs(a[0] - b[0]) < 0.5 ? [a[0], a[1] < b[1] ? zone.y1 : zone.y2] : [a[0] < b[0] ? zone.x1 : zone.x2, a[1]];
        return { end: { kind: "cut", id: "", x1: at[0], x2: at[0], y: at[1] }, outside: [...path.slice(0, i), at] };
      }
      return { end, outside: [] };
    };
    const head = enter(points, from);
    const tail = enter([...points].reverse(), to);
    let drawn: GeoWire | null = null;
    // Other passing wires were never kept apart, so only the arrangement and its wires count here.
    find(head.end, tail.end, [[TIGHT, 120], [TIGHT, 400]], (room, area, barred) => {
      const rules = rulesFor(scene, [head.end, tail.end], room, area, "arranged wires", barred);
      for (const outside of [head.outside, tail.outside]) {
        outside.forEach((point, i) => {
          if (!i) return;
          const box = around([outside[i - 1], point]);
          if (Math.abs(outside[i - 1][0] - point[0]) < 0.5) rules.v.push(grow(box, 8, 0));
          else rules.h.push(grow(box, 0, 8));
        });
      }
      return rules;
    }, (path) => {
      const whole = straighten([...head.outside.slice(0, -1), ...path, ...tail.outside.slice(0, -1).reverse()]);
      drawn = dress(index, whole, false, false);
      return !!drawn;
    });
    accept(index, drawn ?? { ...wire, crossings: hops(points, [spec.from, spec.to ?? ""]), crowded: true });
  };

  // Straight wires first, so that no detour takes their place.
  const later = own.filter((index) => !(wires[index].role !== "line" && !specs[index].terminal && straight(index)));
  const leads = later.filter((index) => wires[index].role === "lead" && !straight(index));
  later.filter((index) => wires[index].role === "coupler").forEach((index) => { if (!beside(index)) route(index); });
  leads.forEach(route);
  passing.forEach(lead);
  later.filter((index) => wires[index].role === "line").forEach((index) => { if (!straight(index)) route(index); });
}

/** Smallest value first. */
class Heap {
  private readonly keys: number[] = [];
  private readonly values: number[] = [];

  push(key: number, value: number): void {
    let at = this.keys.length;
    while (at > 0) {
      const parent = (at - 1) >> 1;
      if (this.keys[parent] <= key) break;
      this.keys[at] = this.keys[parent];
      this.values[at] = this.values[parent];
      at = parent;
    }
    this.keys[at] = key;
    this.values[at] = value;
  }

  /** -1 when empty. */
  pop(): number {
    if (!this.keys.length) return -1;
    const result = this.values[0];
    const key = this.keys.pop()!;
    const value = this.values.pop()!;
    const size = this.keys.length;
    if (size) {
      let at = 0;
      for (;;) {
        let child = at * 2 + 1;
        if (child >= size) break;
        if (child + 1 < size && this.keys[child + 1] < this.keys[child]) child += 1;
        if (this.keys[child] >= key) break;
        this.keys[at] = this.keys[child];
        this.values[at] = this.values[child];
        at = child;
      }
      this.keys[at] = key;
      this.values[at] = value;
    }
    return result;
  }
}

/** Keep only the ends and the bends. */
function straighten(points: Pt[]): Pt[] {
  return points.filter((point, i) => {
    const [a, b] = [points[i - 1], points[i + 1]];
    return !a || !b || !((Math.abs(a[0] - point[0]) < 0.01 && Math.abs(point[0] - b[0]) < 0.01) || (Math.abs(a[1] - point[1]) < 0.01 && Math.abs(point[1] - b[1]) < 0.01));
  });
}

/** Drop zero-length and collinear points. */
function tidy(points: Pt[]): Pt[] {
  const out: Pt[] = [];
  for (const point of points) {
    const last = out[out.length - 1];
    if (last && Math.abs(last[0] - point[0]) < 0.5 && Math.abs(last[1] - point[1]) < 0.5) continue;
    const before = out[out.length - 2];
    if (last && before && ((before[0] === last[0] && last[0] === point[0]) || (before[1] === last[1] && last[1] === point[1]))) out.pop();
    out.push(point);
  }
  return out;
}

const segment = (a: Pt, b: Pt) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const pathLength = (points: Pt[]) => points.slice(1).reduce((sum, point, i) => sum + segment(points[i], point), 0);

/** Point `distance` along a path, kept off corners and off the far end. */
function along(points: Pt[], distance: number): { x: number; y: number; vertical: boolean } {
  let left = Math.min(distance, pathLength(points) / 2);
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    const length = segment(a, b);
    if (left <= length || i === points.length - 1) {
      const ratio = length ? Math.min(1, left / length) : 0;
      return { x: a[0] + (b[0] - a[0]) * ratio, y: a[1] + (b[1] - a[1]) * ratio, vertical: Math.abs(a[0] - b[0]) < 0.5 };
    }
    left -= length;
  }
  return { x: points[0]?.[0] ?? 0, y: points[0]?.[1] ?? 0, vertical: true };
}

/** Middle of the longest run that switches do not already occupy. */
function labelSpot(points: Pt[], atStart: number, atEnd: number): GeoWire["label"] {
  let best = { x: points[0]?.[0] ?? 0, y: points[0]?.[1] ?? 0, vertical: true };
  let longest = -1;
  const space = (count: number) => (count ? SWITCH_AT + (count - 1) * 44 + 18 : 0);
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    const length = segment(a, b);
    const from = i === 1 ? Math.min(space(atStart), length) : 0;
    const to = i === points.length - 1 ? Math.max(length - space(atEnd), from) : length;
    if (to - from > longest) {
      longest = to - from;
      const ratio = length ? (from + to) / 2 / length : 0;
      best = { x: a[0] + (b[0] - a[0]) * ratio, y: a[1] + (b[1] - a[1]) * ratio, vertical: Math.abs(a[0] - b[0]) < 0.5 };
    }
  }
  return best;
}

/** Radius of the hop over the busbar at `at`: smaller where a bend, an end or the next hop is near, 0 when there is no room. */
function hopRadius(points: Pt[], crossings: Pt[], [x, y]: Pt): number {
  let room = 0;
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    if (Math.abs(a[0] - b[0]) >= 0.5 || Math.abs(a[0] - x) >= 1) continue;
    room = Math.max(room, Math.min(y - Math.min(a[1], b[1]), Math.max(a[1], b[1]) - y) - 0.5);
  }
  for (const [otherX, otherY] of crossings) {
    if (Math.abs(otherX - x) < 1 && Math.abs(otherY - y) > 0.01) room = Math.min(room, Math.abs(otherY - y) / 2);
  }
  return room >= HOP_MIN - 1e-6 ? Math.min(HOP_R, room) : 0;
}

export const pathOf = (points: Pt[], crossings?: Pt[]): string => {
  if (!points.length) return "";
  if (!crossings?.length) {
    return points.map((point, i) => `${i ? "L" : "M"}${point[0].toFixed(1)} ${point[1].toFixed(1)}`).join("");
  }
  const parts: string[] = [`M${points[0][0].toFixed(1)} ${points[0][1].toFixed(1)}`];
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    if (Math.abs(a[0] - b[0]) < 0.5) {
      const x = (a[0] + b[0]) / 2;
      const yMin = Math.min(a[1], b[1]);
      const yMax = Math.max(a[1], b[1]);
      const down = b[1] > a[1];
      const onSeg = crossings
        .filter(([cx, cy]) => Math.abs(cx - x) < 1 && cy > yMin + 2 && cy < yMax - 2)
        .sort((p, q) => (down ? p[1] - q[1] : q[1] - p[1]));
      for (const [, cy] of onSeg) {
        const radius = hopRadius(points, crossings, [x, cy]);
        const y0 = down ? cy - radius : cy + radius;
        const y1 = down ? cy + radius : cy - radius;
        if (radius) {
          const size = +radius.toFixed(1);
          parts.push(`L${x.toFixed(1)} ${y0.toFixed(1)}A${size} ${size} 0 0 ${down ? 1 : 0} ${x.toFixed(1)} ${y1.toFixed(1)}`);
        }
      }
    }
    parts.push(`L${b[0].toFixed(1)} ${b[1].toFixed(1)}`);
  }
  return parts.join("");
};
