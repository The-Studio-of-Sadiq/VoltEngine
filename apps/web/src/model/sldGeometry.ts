/** Where everything on the single-line diagram goes: busbar extents, wire
 *  routes, switch and label positions. Pure, so the canvas and the exporter
 *  draw the same picture from the same model. Stored layouts are never changed:
 *  a busbar is only *drawn* longer when equipment hangs just past its end. */

import type { Grid } from "./flow";
import type { Switch } from "./voltgrid";
import { symbolHalf } from "./symbols";

export type Pt = [number, number];
export type BoxNode = { id: string; kind: string; x: number; y: number; w: number; h: number; dot?: boolean; fixed?: boolean };
export type GeoBar = { id: string; x1: number; x2: number; y: number; dot: boolean };
export type GeoSwitch = { id: string; x: number; y: number; vertical: boolean; subtype: string; closed: boolean; name: string; rating: number | null; hideLabel?: boolean };
export type GeoWire = {
  id: string;
  /** Element whose result and selection this wire shows. */
  elementId: string;
  role: "line" | "coupler" | "lead";
  bus: string;
  points: Pt[];
  switches: GeoSwitch[];
  label: { x: number; y: number; vertical: boolean };
  open: boolean;
  hideLabel?: boolean;
  crowded?: boolean;
};
export type SldGeometry = { bars: Map<string, GeoBar>; centres: Map<string, { cx: number; cy: number }>; wires: GeoWire[] };

/** Equipment this far past the end of a busbar still pulls the bar out to it. */
const REACH = 280;
const SLOT = 44;
const SWITCH_AT = 38;

type Side = "top" | "bottom";

export function sldGeometry(grid: Grid, nodes: BoxNode[]): SldGeometry {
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
  const reach = (busId: string, elementId: string) => {
    const bar = bars.get(busId);
    const at = centres.get(elementId);
    if (!bar || !at || bar.dot || fixed.has(busId)) return;
    if (at.cx - 20 < bar.x1 && bar.x1 - at.cx < REACH) bar.x1 = at.cx - 20;
    if (at.cx + 20 > bar.x2 && at.cx - bar.x2 < REACH) bar.x2 = at.cx + 20;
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
  const geoSwitch = (sw: Switch, x: number, y: number, vertical: boolean): GeoSwitch => ({
    id: sw.id, x, y, vertical,
    subtype: [sw.kind ?? "CB", sw.instrument ?? ""].filter(Boolean).join("+").toUpperCase(),
    closed: sw.closed !== false,
    name: sw.name || sw.id,
    rating: sw.rated_breaking_ka ?? null,
  });

  const wires: GeoWire[] = [];
  const push = (wire: Omit<GeoWire, "switches" | "label" | "open">, startSwitches: Switch[], endSwitches: Switch[]) => {
    const points = tidy(wire.points);
    const placed: GeoSwitch[] = [];
    const place = (list: Switch[], from: Pt[]) => list.forEach((sw, index) => {
      const at = along(from, SWITCH_AT + index * 44);
      placed.push(geoSwitch(sw, at.x, at.y, at.vertical));
    });
    place(startSwitches, points);
    place(endSwitches, [...points].reverse());
    wires.push({ ...wire, points, switches: placed, label: labelSpot(points, startSwitches.length, endSwitches.length), open: placed.some((sw) => !sw.closed) });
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
    push({ id, elementId, role: "lead", bus: busId, points }, (switchesOf.get(elementId) ?? []).filter((sw) => sw.element_type !== "bus" && sw.bus === busId), []);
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
      own.filter((sw) => sw.bus !== e.to_bus), own.filter((sw) => sw.bus === e.to_bus));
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
  }
  return { bars, centres, wires };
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

export const pathOf = (points: Pt[]) => points.map((point, i) => `${i ? "L" : "M"}${point[0].toFixed(1)} ${point[1].toFixed(1)}`).join("");
