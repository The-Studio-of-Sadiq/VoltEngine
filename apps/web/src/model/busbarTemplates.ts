import { nextId, type Grid } from "./flow";
import type { Bus, Switch } from "./voltgrid";

export type ArrangementKind = "single" | "double" | "breaker_and_a_half" | "ring";
export type BaysPoint = "down" | "up";

export type ArrangementOptions = {
  kind: ArrangementKind;
  name: string;
  vnKv: number;
  count: number;
  sections?: 1 | 2;
  sectionBreakerClosed?: boolean;
  couplerClosed?: boolean;
  bayBars?: Array<1 | 2>;
  disconnectors?: boolean;
  baysPoint?: BaysPoint;
  ratedCurrentA?: number | null;
  ratedBreakingKa?: number | null;
  ratedMakingKa?: number | null;
  makeSubstation?: boolean;
};

export type ArrangementResult = {
  grid: Grid;
  busIds: string[];
  switchIds: string[];
  mainBusId: string;
  namePrefix: string;
};

export type ArrangementCounts = {
  busbars: number;
  connectionPoints: number;
  breakers: number;
  disconnectors: number;
};

export const ARRANGEMENT_LIMITS: Record<ArrangementKind, { min: number; max: number; defaultCount: number; unit: string }> = {
  single: { min: 1, max: 20, defaultCount: 4, unit: "Bays" },
  double: { min: 2, max: 20, defaultCount: 4, unit: "Bays" },
  breaker_and_a_half: { min: 1, max: 10, defaultCount: 2, unit: "Diameters" },
  ring: { min: 3, max: 8, defaultCount: 4, unit: "Circuits" },
};

const NODE_W = 20;
const NODE_HALF = NODE_W / 2;
const BUS_CY_OFFSET = 32;
const BUS_H = 64;

const snap2 = (v: number) => Math.round(v / 2) * 2;

export function isBusbar(bus: Pick<Bus, "kind">): boolean {
  return bus.kind !== "node";
}

export function isConnectionPoint(bus: Pick<Bus, "kind">): boolean {
  return bus.kind === "node";
}

/** A connection point as the arrangements write it. A busbar whose type was changed to Node is wider or has no width. */
const isTemplatePoint = (bus: Pick<Bus, "kind" | "layout">): boolean => isConnectionPoint(bus) && bus.layout?.width === NODE_HALF * 2;

/** Order bus IDs with busbars first, then connection points, keeping relative order. */
export function sortBusIdsBarFirst(buses: readonly Bus[] | null | undefined): string[] {
  if (!buses?.length) return [];
  const bars: string[] = [];
  const points: string[] = [];
  for (const b of buses) {
    if (isConnectionPoint(b)) points.push(b.id);
    else bars.push(b.id);
  }
  return [...bars, ...points];
}

/** Return the IDs of intermediate joint nodes whose names should be tooltip-only. */
export function intermediateJointIds(grid: Grid): Set<string> {
  const equipBuses = new Set<string>();
  for (const list of [
    grid.external_grids,
    grid.loads,
    grid.motors,
    grid.static_generators,
    grid.generators,
    grid.storages,
    grid.shunts,
  ]) {
    for (const item of list ?? []) equipBuses.add(item.bus);
  }
  for (const ln of grid.lines ?? []) {
    equipBuses.add(ln.from_bus);
    equipBuses.add(ln.to_bus);
  }
  for (const tr of grid.transformers ?? []) {
    equipBuses.add(tr.hv_bus);
    equipBuses.add(tr.lv_bus);
  }
  for (const t3 of grid.transformers3w ?? []) {
    equipBuses.add(t3.hv_bus);
    equipBuses.add(t3.mv_bus);
    equipBuses.add(t3.lv_bus);
  }
  const counts = new Map<string, { total: number; ds: number; nonDs: number }>();
  const recordSw = (busId: string, isDs: boolean) => {
    let entry = counts.get(busId);
    if (!entry) counts.set(busId, (entry = { total: 0, ds: 0, nonDs: 0 }));
    entry.total += 1;
    if (isDs) entry.ds += 1;
    else entry.nonDs += 1;
  };
  for (const sw of grid.switches ?? []) {
    if (sw.element_type !== "bus") {
      equipBuses.add(sw.bus);
      continue;
    }
    const isDs = sw.kind === "DS";
    recordSw(sw.bus, isDs);
    recordSw(sw.element, isDs);
  }
  const out = new Set<string>();
  for (const bus of grid.buses ?? []) {
    if (!isTemplatePoint(bus) || equipBuses.has(bus.id)) continue;
    const c = counts.get(bus.id);
    if (!c) continue;
    if (c.total >= 3 || (c.total === 2 && c.ds > 0 && c.nonDs > 0)) {
      out.add(bus.id);
    }
  }
  return out;
}

function generatedNames(prefix: string): Set<string> {
  const options: ArrangementOptions[] = [
    { kind: "single", name: prefix, vnKv: 11, count: 20, sections: 2, disconnectors: true },
    { kind: "double", name: prefix, vnKv: 11, count: 20, disconnectors: true },
    { kind: "breaker_and_a_half", name: prefix, vnKv: 11, count: 10, disconnectors: true },
    { kind: "ring", name: prefix, vnKv: 11, count: 8, disconnectors: true },
  ];
  return new Set(options.flatMap((option) => {
    const generated = generateLocal(option, prefix);
    return [...generated.buses.map((bus) => bus.name), ...generated.switches.map((sw) => sw.name)];
  }));
}

function generatedNamesInUse(grid: Grid, prefix: string): boolean {
  const names = generatedNames(prefix);
  return (grid.buses ?? []).some((bus) => names.has(bus.name ?? ""))
    || (grid.switches ?? []).some((sw) => names.has(sw.name ?? ""));
}

/** Next free default name prefix: "A", "B", ... */
export function defaultArrangementPrefix(grid: Grid): string {
  for (let i = 0; i < 26; i += 1) {
    const candidate = String.fromCharCode(65 + i);
    if (!generatedNamesInUse(grid, candidate)) return candidate;
  }
  let n = 2;
  while (generatedNamesInUse(grid, `A ${n}`)) n += 1;
  return `A ${n}`;
}

export function arrangementNamePrefix(grid: Grid, options: ArrangementOptions): string {
  const desired = options.name;
  const base = desired.trim() || defaultArrangementPrefix(grid);
  const generated = (prefix: string) => {
    const local = generateLocal(options, prefix);
    return [...local.buses.map((bus) => bus.name), ...local.switches.map((sw) => sw.name)];
  };
  const conflicts = (prefix: string) => {
    const names = new Set(generated(prefix));
    return (grid.buses ?? []).some((bus) => names.has(bus.name ?? ""))
      || (grid.switches ?? []).some((sw) => names.has(sw.name ?? ""));
  };
  if (!conflicts(base)) return base;
  let n = 2;
  while (conflicts(`${base} ${n}`)) n += 1;
  return `${base} ${n}`;
}

/** Default voltage in kV: the selected bus's, else the most common of the busbars (of all buses when there is no busbar), else 11 kV. */
export function defaultArrangementVoltage(grid: Grid, selectedId: string | null): number {
  const buses = grid.buses ?? [];
  if (selectedId) {
    const selected = buses.find((b) => b.id === selectedId);
    if (selected && Number.isFinite(selected.vn_kv) && selected.vn_kv > 0) return selected.vn_kv;
  }
  const bars = buses.filter((bus) => bus.kind !== "node");
  const busbars = bars.length ? bars : buses;
  if (busbars.length > 0) {
    const freq = new Map<number, number>();
    for (const b of busbars) {
      if (Number.isFinite(b.vn_kv) && b.vn_kv > 0) {
        freq.set(b.vn_kv, (freq.get(b.vn_kv) ?? 0) + 1);
      }
    }
    let bestKv = busbars[0].vn_kv;
    let bestCount = -1;
    for (const [kv, count] of freq) {
      if (count > bestCount) {
        bestCount = count;
        bestKv = kv;
      }
    }
    if (Number.isFinite(bestKv) && bestKv > 0) return bestKv;
  }
  return 11;
}

type LocalBus = {
  key: string;
  name: string;
  kind: "busbar" | "node";
  x1: number;
  x2: number;
  y: number;
  isMain?: boolean;
};

type LocalSwitch = {
  name: string;
  kind: "CB" | "DS";
  a: string;
  b: string;
  closed: boolean;
};

function generateLocal(options: ArrangementOptions, prefix: string): { buses: LocalBus[]; switches: LocalSwitch[] } {
  const ds = !!options.disconnectors;
  const pointUp = options.kind !== "ring" && options.baysPoint === "up";
  const buses: LocalBus[] = [];
  const switches: LocalSwitch[] = [];

  const bar = (key: string, name: string, x1: number, x2: number, y: number, isMain = false) => {
    buses.push({ key, name, kind: "busbar", x1, x2, y, isMain });
  };
  const dot = (key: string, name: string, cx: number, cy: number, isMain = false) => {
    buses.push({ key, name, kind: "node", x1: cx - NODE_HALF, x2: cx + NODE_HALF, y: cy, isMain });
  };
  const sw = (name: string, kind: "CB" | "DS", a: string, b: string, closed = true) => {
    switches.push({ name, kind, a, b, closed });
  };
  const cbChain = (cbName: string, ds1Name: string, ds2Name: string, j1Name: string, j2Name: string, a: string, b: string, x1: number, y1: number, x2: number, y2: number, closed = true) => {
    if (!ds) {
      sw(cbName, "CB", a, b, closed);
      return;
    }
    const j1Key = `${cbName}__j1`;
    const j2Key = `${cbName}__j2`;
    dot(j1Key, j1Name, x1 + (x2 - x1) / 3, y1 + (y2 - y1) / 3);
    dot(j2Key, j2Name, x1 + (2 * (x2 - x1)) / 3, y1 + (2 * (y2 - y1)) / 3);
    sw(ds1Name, "DS", a, j1Key, true);
    sw(cbName, "CB", j1Key, j2Key, closed);
    sw(ds2Name, "DS", j2Key, b, true);
  };

  if (options.kind === "single") {
    const n = Math.max(1, Math.min(20, Math.round(options.count)));
    const sections = options.sections === 2 ? 2 : 1;
    const per = sections === 2 ? [Math.ceil(n / 2), Math.floor(n / 2)] : [n];
    const P = 160;
    const L = ds ? 300 : 120;
    const gap = ds ? 440 : 120;
    let x = 0;
    let k = 0;
    const sectionEnds: number[] = [];

    per.forEach((m, s) => {
      const w = Math.max(1, m) * P;
      const barKey = `BB${s + 1}`;
      bar(barKey, `${prefix} Bar ${s + 1}`, x, x + w, 0, s === 0);
      sectionEnds.push(x + w);
      for (let i = 0; i < m; i += 1) {
        k += 1;
        const cx = x + 80 + i * P;
        const bayKey = `F${k}`;
        dot(bayKey, `${prefix} Bay ${k}`, cx, L);
        cbChain(
          `${prefix} CB ${k}`,
          `${prefix} DS ${k}.1`,
          `${prefix} DS ${k}.2`,
          `${prefix} J${k}.1`,
          `${prefix} J${k}.2`,
          barKey,
          bayKey,
          cx,
          0,
          cx,
          L,
          true,
        );
      }
      x += w + gap;
    });

    if (sections === 2) {
      const e = sectionEnds[0];
      const closed = !!options.sectionBreakerClosed;
      if (ds) {
        dot("Sa", `${prefix} Section J1`, e + 140, 0);
        dot("Sb", `${prefix} Section J2`, e + 300, 0);
        sw(`${prefix} Section DS 1`, "DS", "BB1", "Sa", true);
        sw(`${prefix} Section CB`, "CB", "Sa", "Sb", closed);
        sw(`${prefix} Section DS 2`, "DS", "Sb", "BB2", true);
      } else {
        sw(`${prefix} Section CB`, "CB", "BB1", "BB2", closed);
      }
    }
  } else if (options.kind === "double") {
    const n = Math.max(2, Math.min(20, Math.round(options.count)));
    const P = 240;
    const D = 160;
    const J = 260;
    const slots = n + 1;
    const c = Math.floor(n / 2);
    const odd = n % 2;
    const W = (slots + odd) * P;
    const mid = W / 2;
    const couplerClosed = options.couplerClosed !== false;

    bar("BB1", `${prefix} Bar 1`, 0, W, 0, true);
    bar("BB2", `${prefix} Bar 2`, 0, W, D);
    if (ds) {
      dot("Ca", `${prefix} Coupler J1`, mid - 80, J);
      dot("Cb", `${prefix} Coupler J2`, mid + 80, J);
      sw(`${prefix} C-DS 1`, "DS", "BB1", "Ca", true);
      sw(`${prefix} Coupler`, "CB", "Ca", "Cb", couplerClosed);
      sw(`${prefix} C-DS 2`, "DS", "BB2", "Cb", true);
    } else {
      sw(`${prefix} Coupler`, "CB", "BB1", "BB2", couplerClosed);
    }

    let k = 0;
    for (let s = 0; s < slots + odd && k < n; s += 1) {
      const cx = s * P + P / 2;
      const skip = odd ? Math.abs(cx - mid) < 60 : s === c;
      if (skip) continue;
      k += 1;
      const selBar: 1 | 2 = options.bayBars?.[k - 1] ?? (k % 2 === 1 ? 1 : 2);
      const jKey = `J${k}`;
      const fKey = `F${k}`;
      dot(jKey, `${prefix} J${k}`, cx, J);
      sw(`${prefix} DS ${k}.1`, "DS", "BB1", jKey, selBar === 1);
      sw(`${prefix} DS ${k}.2`, "DS", "BB2", jKey, selBar === 2);
      const endY = J + (ds ? 220 : 120);
      dot(fKey, `${prefix} Bay ${k}`, cx, endY);
      if (ds) {
        const mKey = `M${k}`;
        dot(mKey, `${prefix} J${k}.1`, cx, J + 120);
        sw(`${prefix} CB ${k}`, "CB", jKey, mKey, true);
        sw(`${prefix} DS ${k}.3`, "DS", mKey, fKey, true);
      } else {
        sw(`${prefix} CB ${k}`, "CB", jKey, fKey, true);
      }
    }
  } else if (options.kind === "breaker_and_a_half") {
    const n = Math.max(1, Math.min(10, Math.round(options.count)));
    const P = ds ? 640 : 400;
    const G = ds ? 480 : 200;
    const D = 160;
    const Y = ds ? 460 : 400;
    const W = n * P;

    bar("BB1", `${prefix} Bar 1`, 0, W, 0, true);
    bar("BB2", `${prefix} Bar 2`, 0, W, D);

    for (let d = 1; d <= n; d += 1) {
      const x = 80 + (d - 1) * P;
      const aKey = `A${d}`;
      const bKey = `B${d}`;
      dot(aKey, `${prefix} Bay ${d}A`, x, Y);
      dot(bKey, `${prefix} Bay ${d}B`, x + G, Y);

      if (!ds) {
        sw(`${prefix} CB ${d}.1`, "CB", "BB1", aKey, true);
        sw(`${prefix} CB ${d}.2`, "CB", aKey, bKey, true);
        sw(`${prefix} CB ${d}.3`, "CB", "BB2", bKey, true);
      } else {
        const col = (idx: 1 | 3, barKey: string, cx: number, endKey: string) => {
          const j1 = `Q${d}_${idx}a`;
          const j2 = `Q${d}_${idx}b`;
          dot(j1, `${prefix} J${d}.${idx}.1`, cx, 260);
          dot(j2, `${prefix} J${d}.${idx}.2`, cx, 360);
          sw(`${prefix} DS ${d}.${idx}.1`, "DS", barKey, j1, true);
          sw(`${prefix} CB ${d}.${idx}`, "CB", j1, j2, true);
          sw(`${prefix} DS ${d}.${idx}.2`, "DS", j2, endKey, true);
        };
        col(1, "BB1", x, aKey);
        const m1 = `Q${d}_2a`;
        const m2 = `Q${d}_2b`;
        dot(m1, `${prefix} J${d}.2.1`, x + 160, Y);
        dot(m2, `${prefix} J${d}.2.2`, x + 320, Y);
        sw(`${prefix} DS ${d}.2.1`, "DS", aKey, m1, true);
        sw(`${prefix} CB ${d}.2`, "CB", m1, m2, true);
        sw(`${prefix} DS ${d}.2.2`, "DS", m2, bKey, true);
        col(3, "BB2", x + G, bKey);
      }
    }
  } else {
    // Ring: 3..8 circuits
    const n = Math.max(3, Math.min(8, Math.round(options.count)));
    // Tall enough that the labels of the two disconnectors at a corner stay apart.
    const tall = 420;
    if (n === 3) {
      const P = ds ? 480 : 400;
      const H = ds ? tall : 200;
      dot("N1", `${prefix} Bay 1`, 0, 0, true);
      dot("N2", `${prefix} Bay 2`, P, 0);
      if (!ds) {
        dot("N3", `${prefix} Bay 3`, P / 2, H);
        sw(`${prefix} CB 1`, "CB", "N1", "N2", true);
        sw(`${prefix} CB 2`, "CB", "N2", "N3", true);
        sw(`${prefix} CB 3`, "CB", "N3", "N1", true);
      } else {
        dot("N3", `${prefix} Bay 3`, P, H);
        const seg = (i: number, aKey: string, zKey: string, p: [number, number], q: [number, number]) => {
          const j1 = `Q${i}a`;
          const j2 = `Q${i}b`;
          dot(j1, `${prefix} J${i}.1`, p[0], p[1]);
          dot(j2, `${prefix} J${i}.2`, q[0], q[1]);
          sw(`${prefix} DS ${i}.1`, "DS", aKey, j1, true);
          sw(`${prefix} CB ${i}`, "CB", j1, j2, true);
          sw(`${prefix} DS ${i}.2`, "DS", j2, zKey, true);
        };
        seg(1, "N1", "N2", [160, 0], [320, 0]);
        seg(2, "N2", "N3", [P, H / 3], [P, (2 * H) / 3]);
        seg(3, "N3", "N1", [0, H], [0, 140]);
      }
    } else {
      const top = Math.ceil(n / 2);
      const bot = n - top;
      const H = ds ? tall : 140;
      const P = ds ? 480 : 200;
      const at: Array<[number, number]> = [];
      for (let i = 0; i < top; i += 1) at.push([i * P, 0]);
      const span = (top - 1) * P;
      for (let i = 0; i < bot; i += 1) at.push([bot === 1 ? 0 : span - i * (span / (bot - 1)), H]);
      at.forEach(([x, y], i) => {
        dot(`N${i + 1}`, `${prefix} Bay ${i + 1}`, x, y, i === 0);
      });
      at.forEach(([x, y], i) => {
        const j = (i + 1) % n;
        const [u, v] = at[j];
        const aKey = `N${i + 1}`;
        const zKey = `N${j + 1}`;
        if (!ds) {
          sw(`${prefix} CB ${i + 1}`, "CB", aKey, zKey, true);
          return;
        }
        const j1 = `Q${i + 1}a`;
        const j2 = `Q${i + 1}b`;
        dot(j1, `${prefix} J${i + 1}.1`, x + (u - x) / 3, y + (v - y) / 3);
        dot(j2, `${prefix} J${i + 1}.2`, x + (2 * (u - x)) / 3, y + (2 * (v - y)) / 3);
        sw(`${prefix} DS ${i + 1}.1`, "DS", aKey, j1, true);
        sw(`${prefix} CB ${i + 1}`, "CB", j1, j2, true);
        sw(`${prefix} DS ${i + 1}.2`, "DS", j2, zKey, true);
      });
    }
  }

  if (pointUp && buses.length > 0) {
    const maxY = Math.max(...buses.map((b) => b.y));
    for (const b of buses) b.y = maxY - b.y;
  }

  // Normalise so the layout bounding box starts at local (0, 0).
  const minLayoutX = Math.min(...buses.map((b) => b.x1));
  const minLayoutY = Math.min(...buses.map((b) => b.y - BUS_CY_OFFSET));
  for (const b of buses) {
    b.x1 -= minLayoutX;
    b.x2 -= minLayoutX;
    b.y -= minLayoutY + BUS_CY_OFFSET;
  }

  return { buses, switches };
}

/** Find connected components of buses joined by bus switches that represent an arrangement
 *  (at least 2 buses, at least one connection point as the templates write it, and already positioned). */
export function arrangementGroups(grid: Grid): Array<{ id: string; busIds: string[] }> {
  const buses = grid.buses ?? [];
  if (!buses.some(isTemplatePoint) || !grid.switches?.some((sw) => sw.element_type === "bus")) return [];
  const busById = new Map(buses.map((b) => [b.id, b]));
  const adj = new Map<string, string[]>();
  for (const sw of grid.switches ?? []) {
    if (sw.element_type !== "bus") continue;
    if (!busById.has(sw.bus) || !busById.has(sw.element) || sw.bus === sw.element) continue;
    adj.set(sw.bus, [...(adj.get(sw.bus) ?? []), sw.element]);
    adj.set(sw.element, [...(adj.get(sw.element) ?? []), sw.bus]);
  }
  const visited = new Set<string>();
  const groups: Array<{ id: string; busIds: string[] }> = [];
  for (const bus of buses) {
    if (visited.has(bus.id) || !adj.has(bus.id)) continue;
    const comp: string[] = [bus.id];
    visited.add(bus.id);
    for (let i = 0; i < comp.length; i += 1) {
      for (const nxt of adj.get(comp[i]) ?? []) {
        if (!visited.has(nxt)) {
          visited.add(nxt);
          comp.push(nxt);
        }
      }
    }
    if (comp.length < 2) continue;
    if (!comp.some((id) => isTemplatePoint(busById.get(id)!))) continue;
    const spots = new Set(comp.map((id) => {
      const l = busById.get(id)?.layout;
      return l?.x == null || l.y == null ? "none" : `${Math.round(l.x)},${Math.round(l.y)}`;
    }));
    if (spots.has("none") || spots.size < 2) continue;
    groups.push({ id: `__arr__:${comp[0]}`, busIds: comp });
  }
  return groups;
}

/** Width and height of the layout bounding box for previewing and overlap checking. */
export function arrangementBounds(options: ArrangementOptions): { width: number; height: number } {
  const { buses } = generateLocal(options, options.name || "Busbar A");
  if (!buses.length) return { width: 160, height: 120 };
  const maxX = Math.max(...buses.map((b) => b.x2));
  const maxY = Math.max(...buses.map((b) => b.y + BUS_H));
  return { width: maxX, height: maxY };
}

/** Live item counts shown in the dialog. */
export function countArrangement(options: ArrangementOptions): ArrangementCounts {
  const { buses, switches } = generateLocal(options, options.name || "Busbar A");
  return {
    busbars: buses.filter((b) => b.kind === "busbar").length,
    connectionPoints: buses.filter((b) => b.kind === "node").length,
    breakers: switches.filter((s) => s.kind === "CB").length,
    disconnectors: switches.filter((s) => s.kind === "DS").length,
  };
}

function finitePos(v: number | null | undefined): number | undefined {
  return typeof v === "number" && Number.isFinite(v) && v > 0 ? v : undefined;
}

/** Build a complete busbar arrangement and add it to `grid` at `origin` (top-left of layout box). */
export function buildArrangement(
  grid: Grid,
  options: ArrangementOptions,
  origin: { x: number; y: number } = { x: 100, y: 100 },
): ArrangementResult {
  const ox = snap2(origin.x);
  const oy = snap2(origin.y);
  const prefix = arrangementNamePrefix(grid, options);
  const { buses: localBuses, switches: localSwitches } = generateLocal(options, prefix);

  const workingBuses = [...(grid.buses ?? [])];
  const workingSwitches = [...(grid.switches ?? [])];
  const working: Grid = { ...grid, buses: workingBuses, switches: workingSwitches };

  const keyToId = new Map<string, string>();
  const busIds: string[] = [];
  let mainBusId = "";

  for (const lb of localBuses) {
    const id = nextId(working, "bus");
    const bus: Bus = {
      id,
      name: lb.name,
      kind: lb.kind,
      vn_kv: options.vnKv,
      layout: {
        x: snap2(ox + lb.x1),
        y: snap2(oy + lb.y),
        width: snap2(lb.x2 - lb.x1),
      },
    };
    workingBuses.push(bus);
    keyToId.set(lb.key, id);
    busIds.push(id);
    if (lb.isMain && !mainBusId) mainBusId = id;
  }

  const ratedA = finitePos(options.ratedCurrentA);
  const ratedIcu = finitePos(options.ratedBreakingKa);
  const ratedIcm = finitePos(options.ratedMakingKa);
  const switchIds: string[] = [];

  for (const ls of localSwitches) {
    const id = nextId(working, "switch");
    const sw: Switch = {
      id,
      name: ls.name,
      kind: ls.kind,
      bus: keyToId.get(ls.a)!,
      element_type: "bus",
      element: keyToId.get(ls.b)!,
      closed: ls.closed,
      ...(ratedA !== undefined ? { rated_current_a: ratedA } : {}),
      ...(ls.kind === "CB" && ratedIcu !== undefined ? { rated_breaking_ka: ratedIcu } : {}),
      ...(ls.kind === "CB" && ratedIcm !== undefined ? { rated_making_ka: ratedIcm } : {}),
    };
    workingSwitches.push(sw);
    switchIds.push(id);
  }

  return {
    grid: {
      ...grid,
      buses: workingBuses,
      switches: workingSwitches,
      results: {},
    },
    busIds,
    switchIds,
    mainBusId: mainBusId || busIds[0] || "",
    namePrefix: prefix,
  };
}
