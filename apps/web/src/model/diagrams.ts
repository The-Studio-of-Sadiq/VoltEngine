import type { NodeChange } from "@xyflow/react";
import { arrangementBounds, arrangementGroups, buildArrangement, type ArrangementOptions, type ArrangementResult } from "./busbarTemplates";
import { applyElkLayout, busWidths } from "./elkLayout";
import { allModelIds, applyFlowNodeChanges, gridToFlow, truncateCodePoints, type ElementKind, type FlowNode, type Grid } from "./flow";
import { arrangementObstacles, freeArrangementOrigin, spotForBus, spotOnBus } from "./place";
import type { Annotation, Diagram, DiagramItem, NodeLayout } from "./voltgrid";

export type DiagramStart =
  | { kind: "empty" }
  | { kind: "copy"; of: string | null }
  | { kind: "supplied"; bus: string; of?: string | null };

export type MissingItem = {
  id: string;
  kind: ElementKind;
  name: string;
  busbars: string[];
};

export type MissingFromDiagram = {
  items: MissingItem[];
  connections: number;
};

type Rotation = 0 | 90 | 180 | 270;

type NodeEntry = {
  id: string;
  kind: ElementKind;
  name: string;
  busbars: string[];
  layout?: NodeLayout;
};

const BUS_W = 180;
const BUS_H = 64;
const NODE_W = 116;
const NODE_H = 86;
const NOTE_W = 190;
const NOTE_H = 64;
const PAD = 8;

const viewCache = new WeakMap<Grid, Map<string, Grid>>();

function nodeEntries(grid: Grid): NodeEntry[] {
  const out: NodeEntry[] = [];
  for (const b of grid.buses ?? []) out.push({ id: b.id, kind: "bus", name: b.name || b.id, busbars: [], layout: b.layout });
  for (const e of grid.external_grids ?? []) out.push({ id: e.id, kind: "external_grid", name: e.name || e.id, busbars: [e.bus], layout: e.layout });
  for (const t of grid.transformers ?? []) out.push({ id: t.id, kind: "transformer", name: t.name || t.id, busbars: [t.hv_bus, t.lv_bus], layout: t.layout });
  for (const t of grid.transformers3w ?? []) out.push({ id: t.id, kind: "transformer3w", name: t.name || t.id, busbars: [t.hv_bus, t.mv_bus, t.lv_bus], layout: t.layout });
  for (const l of grid.loads ?? []) out.push({ id: l.id, kind: "load", name: l.name || l.id, busbars: [l.bus], layout: l.layout });
  for (const m of grid.motors ?? []) out.push({ id: m.id, kind: "motor", name: m.name || m.id, busbars: [m.bus], layout: m.layout });
  for (const p of grid.static_generators ?? []) out.push({ id: p.id, kind: "pv", name: p.name || p.id, busbars: [p.bus], layout: p.layout });
  for (const g of grid.generators ?? []) out.push({ id: g.id, kind: "generator", name: g.name || g.id, busbars: [g.bus], layout: g.layout });
  for (const s of grid.storages ?? []) out.push({ id: s.id, kind: "storage", name: s.name || s.id, busbars: [s.bus], layout: s.layout });
  for (const s of grid.shunts ?? []) out.push({ id: s.id, kind: "shunt", name: s.name || s.id, busbars: [s.bus], layout: s.layout });
  return out;
}

function itemLayout(item: DiagramItem): NodeLayout {
  const layout: NodeLayout = { x: item.x, y: item.y, rotation: item.rotation ?? 0 };
  if (item.width !== undefined) layout.width = item.width;
  return layout;
}

function flowPositions(grid: Grid): Map<string, { x: number; y: number }> {
  return new Map(gridToFlow(grid).nodes.map((node) => [node.id, node.position] as const));
}

function toDiagramItem(id: string, layout?: NodeLayout, drawnPos?: { x: number; y: number }): DiagramItem {
  const item: DiagramItem = {
    id,
    x: layout?.x ?? drawnPos?.x ?? 100,
    y: layout?.y ?? drawnPos?.y ?? 100,
    rotation: layout?.rotation ?? 0,
  };
  if (layout?.width != null) item.width = layout.width;
  return item;
}

function projectDiagram(grid: Grid, diagram: Diagram): Grid {
  const itemById = new Map<string, DiagramItem>();
  for (const item of diagram.items ?? []) {
    if (!itemById.has(item.id)) itemById.set(item.id, item);
  }

  const buses = (grid.buses ?? [])
    .filter((bus) => itemById.has(bus.id))
    .map((bus) => ({ ...bus, layout: itemLayout(itemById.get(bus.id)!) }));
  const shownBuses = new Set(buses.map((bus) => bus.id));

  const single = <T extends { id: string; bus: string; layout?: NodeLayout }>(list: T[] | undefined): T[] =>
    (list ?? [])
      .filter((el) => itemById.has(el.id) && shownBuses.has(el.bus))
      .map((el) => ({ ...el, layout: itemLayout(itemById.get(el.id)!) }));

  const transformers = (grid.transformers ?? [])
    .filter((tr) => itemById.has(tr.id) && shownBuses.has(tr.hv_bus) && shownBuses.has(tr.lv_bus))
    .map((tr) => ({ ...tr, layout: itemLayout(itemById.get(tr.id)!) }));

  const transformers3w = (grid.transformers3w ?? [])
    .filter((tr) => itemById.has(tr.id) && shownBuses.has(tr.hv_bus) && shownBuses.has(tr.mv_bus) && shownBuses.has(tr.lv_bus))
    .map((tr) => ({ ...tr, layout: itemLayout(itemById.get(tr.id)!) }));

  const lines = (grid.lines ?? []).filter((ln) => shownBuses.has(ln.from_bus) && shownBuses.has(ln.to_bus));
  const shownLines = new Set(lines.map((ln) => ln.id));
  const shownTrafos = new Set(transformers.map((tr) => tr.id));
  const shownTrafos3w = new Set(transformers3w.map((tr) => tr.id));

  const switches = (grid.switches ?? []).filter((sw) => {
    if (sw.element_type === "bus") return shownBuses.has(sw.bus) && shownBuses.has(sw.element);
    if (sw.element_type === "line") return shownLines.has(sw.element);
    if (sw.element_type === "transformer") return shownTrafos.has(sw.element);
    if (sw.element_type === "transformer3w") return shownTrafos3w.has(sw.element);
    return false;
  });

  return {
    ...grid,
    buses,
    external_grids: single(grid.external_grids),
    lines,
    transformers,
    transformers3w,
    loads: single(grid.loads),
    static_generators: single(grid.static_generators),
    generators: single(grid.generators),
    motors: single(grid.motors),
    storages: single(grid.storages),
    shunts: single(grid.shunts),
    switches,
    dc_buses: [],
    batteries: [],
    chargers: [],
    dc_loads: [],
    dc_lines: [],
    earthing_grids: [],
    annotations: diagram.annotations ?? [],
    relays: [],
    coordination_pairs: [],
    substations: [],
    voltage_levels: [],
    bays: [],
    diagrams: [],
    results: {},
  };
}

/** Return the projected grid for `diagramId`, or the same `grid` object for null/unknown id. */
export function diagramView(grid: Grid, diagramId: string | null): Grid {
  if (!diagramId) return grid;
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return grid;
  let byId = viewCache.get(grid);
  const cached = byId?.get(diagramId);
  if (cached) return cached;
  const projected = projectDiagram(grid, diagram);
  if (!byId) viewCache.set(grid, (byId = new Map()));
  byId.set(diagramId, projected);
  return projected;
}

function nextDiagramId(grid: Grid): string {
  const taken = allModelIds(grid);
  let n = 1;
  while (taken.has(`diagram-${n}`)) n += 1;
  return `diagram-${n}`;
}

function uniqueDiagramName(grid: Grid, desired: string, excludeId?: string): string {
  const base = truncateCodePoints(desired.trim() || "Diagram", 128);
  const taken = new Set((grid.diagrams ?? []).filter((d) => d.id !== excludeId).map((d) => d.name));
  taken.add("Whole network");
  if (!taken.has(base)) return base;
  let n = 2;
  while (true) {
    const suffix = ` ${n}`;
    const candidate = `${truncateCodePoints(base, 128 - suffix.length)}${suffix}`;
    if (!taken.has(candidate)) return candidate;
    n += 1;
  }
}

export function nextDiagramNoteId(grid: Grid): string {
  const taken = allModelIds(grid);
  let n = 1;
  while (taken.has(`note-${n}`)) n += 1;
  return `note-${n}`;
}

function cloneAnnotationsWithFreshIds(grid: Grid, annotations: Annotation[]): Annotation[] {
  let working = grid;
  return annotations.map((ann) => {
    const id = nextDiagramNoteId(working);
    working = { ...working, annotations: [...(working.annotations ?? []), { ...ann, id }] };
    return { ...ann, id };
  });
}

export function suppliedBuses(grid: Grid, targetBus: string): Set<string> {
  const activeBuses = new Set((grid.buses ?? []).filter((b) => b.in_service !== false).map((b) => b.id));
  if (!(grid.buses ?? []).some((b) => b.id === targetBus)) return new Set();

  const openLine = new Set<string>();
  const openTrafo = new Set<string>();
  const openTrafo3w = new Map<string, Set<string>>();
  for (const sw of grid.switches ?? []) {
    if (sw.closed !== false) continue;
    if (sw.element_type === "line") openLine.add(sw.element);
    else if (sw.element_type === "transformer") openTrafo.add(sw.element);
    else if (sw.element_type === "transformer3w") {
      let set = openTrafo3w.get(sw.element);
      if (!set) openTrafo3w.set(sw.element, (set = new Set()));
      set.add(sw.bus);
    }
  }

  const adj = new Map<string, string[]>();
  const connect = (a: string, b: string) => {
    if (!activeBuses.has(a) || !activeBuses.has(b)) return;
    let listA = adj.get(a);
    if (!listA) adj.set(a, (listA = []));
    listA.push(b);
    let listB = adj.get(b);
    if (!listB) adj.set(b, (listB = []));
    listB.push(a);
  };

  for (const ln of grid.lines ?? []) {
    if (ln.in_service !== false && !openLine.has(ln.id)) connect(ln.from_bus, ln.to_bus);
  }
  for (const tr of grid.transformers ?? []) {
    if (tr.in_service !== false && !openTrafo.has(tr.id)) connect(tr.hv_bus, tr.lv_bus);
  }
  for (const t3 of grid.transformers3w ?? []) {
    if (t3.in_service === false) continue;
    const blocked = openTrafo3w.get(t3.id);
    const closed = [t3.hv_bus, t3.mv_bus, t3.lv_bus].filter((b) => !blocked?.has(b));
    for (let i = 0; i < closed.length; i += 1) {
      for (let j = i + 1; j < closed.length; j += 1) connect(closed[i], closed[j]);
    }
  }
  for (const sw of grid.switches ?? []) {
    if (sw.element_type === "bus" && sw.closed !== false && sw.in_service !== false) {
      connect(sw.bus, sw.element);
    }
  }

  const sources: string[] = [];
  for (const eg of grid.external_grids ?? []) {
    if (eg.in_service !== false && activeBuses.has(eg.bus)) sources.push(eg.bus);
  }
  for (const gen of grid.generators ?? []) {
    if (gen.in_service !== false && gen.slack === true && activeBuses.has(gen.bus)) sources.push(gen.bus);
  }

  const reachable = (blockedBus: string | null): Set<string> => {
    const visited = new Set<string>();
    const queue: string[] = [];
    for (const s of sources) {
      if (s !== blockedBus && !visited.has(s)) {
        visited.add(s);
        queue.push(s);
      }
    }
    for (let i = 0; i < queue.length; i += 1) {
      const cur = queue[i];
      for (const next of adj.get(cur) ?? []) {
        if (next !== blockedBus && !visited.has(next)) {
          visited.add(next);
          queue.push(next);
        }
      }
    }
    return visited;
  };

  const withBus = reachable(null);
  if (!withBus.has(targetBus)) return new Set([targetBus]);

  const withoutBus = reachable(targetBus);
  const included = new Set<string>([targetBus]);
  for (const bus of withBus) {
    if (!withoutBus.has(bus)) included.add(bus);
  }
  return included;
}

export function createDiagram(
  grid: Grid,
  name: string,
  start: DiagramStart,
  sourceDiagramId: string | null = null,
): { grid: Grid; id: string } {
  const id = nextDiagramId(grid);
  const finalName = uniqueDiagramName(grid, name);
  const entries = nodeEntries(grid);
  const entryById = new Map(entries.map((e) => [e.id, e]));

  let items: DiagramItem[] = [];
  let annotations: Annotation[] = [];

  if (start.kind === "copy") {
    const source = start.of ? grid.diagrams?.find((d) => d.id === start.of) : undefined;
    if (source) {
      const shownBuses = new Set((source.items ?? []).filter((it) => entryById.get(it.id)?.kind === "bus").map((it) => it.id));
      items = (source.items ?? [])
        .filter((it) => {
          const entry = entryById.get(it.id);
          return !!entry && (entry.kind === "bus" || entry.busbars.every((b) => shownBuses.has(b)));
        })
        .map((it) => ({ ...it }));
      annotations = cloneAnnotationsWithFreshIds(grid, source.annotations ?? []);
    } else {
      const drawnPos = flowPositions(grid);
      items = entries.map((e) => toDiagramItem(e.id, e.layout, drawnPos.get(e.id)));
      annotations = cloneAnnotationsWithFreshIds(grid, grid.annotations ?? []);
    }
  } else if (start.kind === "supplied") {
    const buses = suppliedBuses(grid, start.bus);
    const fromId = start.of !== undefined ? start.of : sourceDiagramId;
    const sourceDiagram = fromId ? grid.diagrams?.find((d) => d.id === fromId) : undefined;
    const sourceItems = new Map((sourceDiagram?.items ?? []).map((it) => [it.id, it]));
    const included = entries.filter((e) => (e.kind === "bus" ? buses.has(e.id) : e.busbars.every((b) => buses.has(b))));
    const useSource = !!sourceDiagram && included.every((e) => sourceItems.has(e.id));
    const drawnPos = useSource ? null : flowPositions(grid);
    items = included.map((e) =>
      useSource ? { ...sourceItems.get(e.id)! } : toDiagramItem(e.id, e.layout, drawnPos!.get(e.id)),
    );
  }

  const diagram: Diagram = { id, name: finalName, items, annotations };
  return {
    grid: {
      ...grid,
      schema_version: "1.2",
      diagrams: [...(grid.diagrams ?? []), diagram],
    },
    id,
  };
}

export function renameDiagram(grid: Grid, diagramId: string, name: string): Grid {
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  const trimmed = name.trim();
  if (!diagram || !trimmed) return grid;
  const finalName = uniqueDiagramName(grid, trimmed, diagramId);
  if (finalName === diagram.name) return grid;
  return {
    ...grid,
    schema_version: "1.2",
    diagrams: (grid.diagrams ?? []).map((d) => (d.id === diagramId ? { ...d, name: finalName } : d)),
  };
}

export function deleteDiagram(grid: Grid, diagramId: string): Grid {
  if (!(grid.diagrams ?? []).some((d) => d.id === diagramId)) return grid;
  return {
    ...grid,
    diagrams: (grid.diagrams ?? []).filter((d) => d.id !== diagramId),
  };
}

type Box = { x: number; y: number; w: number; h: number };

function boxOf(kind: ElementKind | "annotation", x: number, y: number, width?: number | null): Box {
  if (kind === "bus") return { x, y, w: width ?? BUS_W, h: BUS_H };
  if (kind === "annotation") return { x, y, w: NOTE_W, h: NOTE_H };
  return { x, y, w: NODE_W, h: NODE_H };
}

function overlaps(a: Box, b: Box): boolean {
  return !(a.x + a.w + PAD <= b.x || b.x + b.w + PAD <= a.x || a.y + a.h + PAD <= b.y || b.y + b.h + PAD <= a.y);
}

function intersects(a: Box, b: Box): boolean {
  return !(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y);
}

function freeSlot(candidate: Box, occupied: Box[], stepX = 150, stepY = 120): { x: number; y: number } {
  if (occupied.every((box) => !overlaps(candidate, box))) return { x: candidate.x, y: candidate.y };
  for (let row = 0; row < 20; row += 1) {
    const y = candidate.y + row * stepY;
    for (let dx = 0; dx < 2400; dx += stepX) {
      for (const dir of dx === 0 ? [0] : [1, -1]) {
        const x = candidate.x + dir * dx;
        if (x < 0 && dir === -1 && candidate.x >= 0) continue;
        const box = { ...candidate, x, y };
        if (occupied.every((other) => !overlaps(box, other))) return { x, y };
      }
    }
  }
  return { x: candidate.x, y: candidate.y };
}

export function addToDiagram(
  grid: Grid,
  diagramId: string,
  ids: string[],
  withAttached = false,
  explicitPositions?: Map<string, { x: number; y: number }>,
): Grid {
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return grid;

  const entries = nodeEntries(grid);
  const entryById = new Map(entries.map((e) => [e.id, e]));
  const existingIds = new Set((diagram.items ?? []).map((it) => it.id));
  const wanted = new Set<string>();
  const requestedBuses = new Set<string>();

  for (const id of ids) {
    const entry = entryById.get(id);
    if (!entry) continue;
    wanted.add(id);
    if (entry.kind === "bus") requestedBuses.add(id);
    for (const busId of entry.busbars) {
      if (entryById.get(busId)?.kind === "bus") wanted.add(busId);
    }
  }

  const targetBuses = new Set<string>(
    [...existingIds, ...wanted].filter((id) => entryById.get(id)?.kind === "bus"),
  );

  if (withAttached) {
    for (const entry of entries) {
      if (entry.kind === "bus") continue;
      if (entry.busbars.length === 1 && requestedBuses.has(entry.busbars[0])) {
        wanted.add(entry.id);
      } else if (
        entry.busbars.length > 1 &&
        entry.busbars.some((b) => requestedBuses.has(b)) &&
        entry.busbars.every((b) => targetBuses.has(b))
      ) {
        wanted.add(entry.id);
      }
    }
  }

  const toAdd = [...wanted]
    .filter((id) => {
      if (existingIds.has(id)) return false;
      const entry = entryById.get(id);
      return !!entry && entry.busbars.every((b) => targetBuses.has(b));
    })
    .sort((a, b) => {
      const rank = (kind: ElementKind) => (kind === "bus" ? 0 : kind === "transformer" || kind === "transformer3w" ? 1 : 2);
      return rank(entryById.get(a)!.kind) - rank(entryById.get(b)!.kind);
    });

  if (!toAdd.length) return grid;

  const currentItems = [...(diagram.items ?? [])];
  const itemById = new Map(currentItems.map((it) => [it.id, it]));
  const drawnPos = flowPositions(grid);
  const wholePosOf = (id: string) => {
    const pos = drawnPos.get(id);
    if (pos) return pos;
    const layout = entryById.get(id)?.layout;
    return { x: layout?.x ?? 100, y: layout?.y ?? 100 };
  };
  const occupied: Box[] = [
    ...currentItems.flatMap((it) => {
      const entry = entryById.get(it.id);
      return entry ? [boxOf(entry.kind, it.x, it.y, it.width)] : [];
    }),
    ...(diagram.annotations ?? []).map((ann) => boxOf("annotation", ann.x ?? 0, ann.y ?? 0)),
  ];

  // Keep arrangement groups together so "Add to diagram" never tears template nodes apart.
  const arrGroupByBus = new Map<string, { id: string; busIds: string[] }>();
  for (const g of arrangementGroups(grid)) {
    for (const bid of g.busIds) arrGroupByBus.set(bid, g);
  }
  const groupShift = new Map<string, { dx: number; dy: number }>();
  const computeGroupShift = (g: { id: string; busIds: string[] }): { dx: number; dy: number } => {
    const cached = groupShift.get(g.id);
    if (cached) return cached;
    const addingBuses = toAdd.filter((bid) => g.busIds.includes(bid));
    // The part already shown may have been moved, and single members dragged: follow most of them.
    const shown = new Map<string, { dx: number; dy: number; ids: string[] }>();
    for (const bid of g.busIds) {
      const existing = itemById.get(bid);
      if (!existing) continue;
      const w = wholePosOf(bid);
      const [dx, dy] = [existing.x - w.x, existing.y - w.y];
      const entry = shown.get(`${dx},${dy}`) ?? { dx, dy, ids: [] };
      entry.ids.push(bid);
      shown.set(`${dx},${dy}`, entry);
    }
    const common = [...shown.values()].sort((p, q) => q.ids.length - p.ids.length)[0];
    if (common) {
      const boxes = addingBuses.map((bid) => {
        const w = wholePosOf(bid);
        return boxOf("bus", w.x + common.dx, w.y + common.dy, entryById.get(bid)?.layout?.width ?? null);
      });
      const others = currentItems.filter((it) => !common.ids.includes(it.id)).map((it) => boxOf(entryById.get(it.id)?.kind ?? "bus", it.x, it.y, it.width));
      const notes = (diagram.annotations ?? []).map((ann) => boxOf("annotation", ann.x ?? 0, ann.y ?? 0));
      const shift = { dx: common.dx, dy: common.dy };
      if (boxes.some((box) => [...others, ...notes].some((other) => intersects(box, other)))) {
        const [x, y] = [Math.min(...boxes.map((box) => box.x)), Math.min(...boxes.map((box) => box.y))];
        const block = { x, y, w: Math.max(...boxes.map((box) => box.x + box.w)) - x, h: Math.max(...boxes.map((box) => box.y + box.h)) - y };
        const slot = freeSlot(block, occupied);
        const free = occupied.every((other) => !overlaps({ ...block, ...slot }, other));
        shift.dx += slot.x - x;
        shift.dy += (free ? slot.y : Math.max(...occupied.map((other) => other.y + other.h)) + 44) - y;
      }
      groupShift.set(g.id, shift);
      return shift;
    }
    const existingBusesAtWhole = currentItems.every((it) => {
      if (entryById.get(it.id)?.kind !== "bus") return true;
      const w = wholePosOf(it.id);
      return it.x === w.x && it.y === w.y;
    });
    const wholeFits =
      existingBusesAtWhole &&
      addingBuses.every((bid) => {
        const w = wholePosOf(bid);
        const width = entryById.get(bid)?.layout?.width ?? null;
        const box = boxOf("bus", w.x, w.y, width);
        return occupied.every((other) => !overlaps(box, other));
      });
    if (wholeFits) {
      const shift = { dx: 0, dy: 0 };
      groupShift.set(g.id, shift);
      return shift;
    }
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const bid of addingBuses) {
      const w = wholePosOf(bid);
      const width = entryById.get(bid)?.layout?.width ?? BUS_W;
      if (w.x < minX) minX = w.x;
      if (w.y < minY) minY = w.y;
      if (w.x + width > maxX) maxX = w.x + width;
      if (w.y + BUS_H > maxY) maxY = w.y + BUS_H;
    }
    const tempGrid = projectDiagram(grid, { ...diagram, items: currentItems });
    const spot = spotForBus(tempGrid);
    const placed = freeSlot({ x: spot.x, y: spot.y, w: Math.max(BUS_W, maxX - minX), h: Math.max(BUS_H, maxY - minY) }, occupied);
    const shift = { dx: placed.x - minX, dy: placed.y - minY };
    groupShift.set(g.id, shift);
    return shift;
  };

  for (const id of toAdd) {
    const entry = entryById.get(id)!;
    const width = entry.kind === "bus" ? (entry.layout?.width ?? null) : undefined;
    const rotation = entry.layout?.rotation ?? 0;

    let pos: { x: number; y: number };
    const explicit = explicitPositions?.get(id);
    if (explicit) {
      pos = explicit;
    } else if (entry.kind === "bus") {
      const arrGroup = arrGroupByBus.get(id);
      if (arrGroup) {
        const shift = computeGroupShift(arrGroup);
        const w = wholePosOf(id);
        pos = { x: w.x + shift.dx, y: w.y + shift.dy };
      } else {
        const existingBusesAtWhole = currentItems.every((it) => {
          if (entryById.get(it.id)?.kind !== "bus") return true;
          const w = wholePosOf(it.id);
          return it.x === w.x && it.y === w.y;
        });
        const wholePos = wholePosOf(id);
        const wholeBox = boxOf(entry.kind, wholePos.x, wholePos.y, width);
        if (existingBusesAtWhole && occupied.every((box) => !overlaps(wholeBox, box))) {
          pos = wholePos;
        } else {
          const tempGrid = projectDiagram(grid, { ...diagram, items: currentItems });
          const spot = spotForBus(tempGrid);
          pos = freeSlot(boxOf(entry.kind, spot.x, spot.y, width), occupied);
        }
      }
    } else {
      const busShifts = entry.busbars.map((b) => {
        const it = itemById.get(b);
        if (!it) return null;
        const w = wholePosOf(b);
        return { dx: it.x - w.x, dy: it.y - w.y };
      });
      const firstShift = busShifts[0];
      const sameShift =
        firstShift !== null &&
        busShifts.every((s) => s !== null && s.dx === firstShift.dx && s.dy === firstShift.dy);
      const wholePos = wholePosOf(id);
      const shiftedPos = firstShift ? { x: wholePos.x + firstShift.dx, y: wholePos.y + firstShift.dy } : wholePos;
      const shiftedBox = boxOf(entry.kind, shiftedPos.x, shiftedPos.y, width);
      // Equipment of an arrangement keeps its place beside its bay; other equipment needs the usual distance.
      const inArrangement = entry.busbars.some((b) => arrGroupByBus.has(b));
      const fits = inArrangement
        ? sameShift && occupied.every((box) => !intersects(shiftedBox, box))
        : sameShift && firstShift.dx === 0 && firstShift.dy === 0 && occupied.every((box) => !overlaps(shiftedBox, box));
      if (fits) {
        pos = shiftedPos;
      } else if (entry.busbars.length === 1) {
        const tempGrid = projectDiagram(grid, { ...diagram, items: currentItems });
        const spot = spotOnBus(tempGrid, entry.busbars[0], undefined, entry.kind === "external_grid");
        pos = freeSlot(boxOf(entry.kind, spot.x, spot.y, width), occupied);
      } else {
        const busItems = entry.busbars.map((b) => itemById.get(b)).filter((it): it is DiagramItem => !!it);
        if (busItems.length) {
          const avgCx = busItems.reduce((sum, it) => sum + it.x + (it.width ?? BUS_W) / 2, 0) / busItems.length;
          const avgCy = busItems.reduce((sum, it) => sum + it.y + BUS_H / 2, 0) / busItems.length;
          pos = freeSlot(boxOf(entry.kind, Math.round(avgCx - NODE_W / 2), Math.round(avgCy - NODE_H / 2), width), occupied);
        } else {
          const maxBottom = occupied.length ? Math.max(...occupied.map((b) => b.y + b.h)) : 120;
          const minLeft = occupied.length ? Math.min(...occupied.map((b) => b.x)) : 200;
          pos = freeSlot(boxOf(entry.kind, minLeft, maxBottom + 44, width), occupied);
        }
      }
    }

    const added: DiagramItem = { id, x: pos.x, y: pos.y, rotation };
    if (width != null) added.width = width;
    currentItems.push(added);
    itemById.set(id, added);
    occupied.push(boxOf(entry.kind, added.x, added.y, added.width));
  }

  return {
    ...grid,
    schema_version: "1.2",
    diagrams: (grid.diagrams ?? []).map((d) => (d.id === diagramId ? { ...d, items: currentItems } : d)),
  };
}

/** Place a new arrangement near `origin`. On a diagram it gets two places: a free one there, and a free one on the whole network. */
export function addArrangement(grid: Grid, options: ArrangementOptions, origin: { x: number; y: number }, diagramId: string | null): ArrangementResult {
  const bounds = arrangementBounds(options);
  const whole = freeArrangementOrigin(origin, bounds, arrangementObstacles(grid));
  const built = buildArrangement(grid, options, whole);
  if (!diagramId) return built;
  const onDiagram = freeArrangementOrigin(origin, bounds, arrangementObstacles(diagramView(grid, diagramId)));
  const added = new Set(built.busIds);
  const positions = new Map((built.grid.buses ?? []).filter((bus) => added.has(bus.id)).map((bus) =>
    [bus.id, { x: bus.layout!.x! + onDiagram.x - whole.x, y: bus.layout!.y! + onDiagram.y - whole.y }] as const));
  return { ...built, grid: addToDiagram(built.grid, diagramId, built.busIds, false, positions) };
}

export function removeFromDiagram(grid: Grid, diagramId: string, id: string): Grid {
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return grid;

  if ((diagram.annotations ?? []).some((ann) => ann.id === id)) {
    return {
      ...grid,
      diagrams: (grid.diagrams ?? []).map((d) =>
        d.id === diagramId ? { ...d, annotations: (d.annotations ?? []).filter((ann) => ann.id !== id) } : d,
      ),
    };
  }

  if (!(diagram.items ?? []).some((it) => it.id === id)) return grid;
  const toRemove = new Set<string>([id]);
  if ((grid.buses ?? []).some((b) => b.id === id)) {
    for (const entry of nodeEntries(grid)) {
      if (entry.busbars.includes(id)) toRemove.add(entry.id);
    }
  }

  return {
    ...grid,
    diagrams: (grid.diagrams ?? []).map((d) =>
      d.id === diagramId ? { ...d, items: (d.items ?? []).filter((it) => !toRemove.has(it.id)) } : d,
    ),
  };
}

export function missingFrom(grid: Grid, diagramId: string | null): MissingFromDiagram {
  if (!diagramId) return { items: [], connections: 0 };
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return { items: [], connections: 0 };

  const itemIds = new Set((diagram.items ?? []).map((it) => it.id));
  const shownBuses = new Set((grid.buses ?? []).filter((b) => itemIds.has(b.id)).map((b) => b.id));
  const items: MissingItem[] = [];
  for (const entry of nodeEntries(grid)) {
    if (entry.kind === "bus" || (itemIds.has(entry.id) && entry.busbars.every((b) => shownBuses.has(b)))) continue;
    if (entry.busbars.some((b) => shownBuses.has(b))) {
      items.push({ id: entry.id, kind: entry.kind, name: entry.name, busbars: entry.busbars });
    }
  }

  let connections = 0;
  for (const ln of grid.lines ?? []) {
    if (shownBuses.has(ln.from_bus) !== shownBuses.has(ln.to_bus)) connections += 1;
  }
  for (const sw of grid.switches ?? []) {
    if (sw.element_type === "bus" && shownBuses.has(sw.bus) !== shownBuses.has(sw.element)) connections += 1;
  }
  return { items, connections };
}

export function isOnDiagram(grid: Grid, diagramId: string | null, elementId: string): boolean {
  const view = diagramView(grid, diagramId);
  return (
    (view.buses ?? []).some((e) => e.id === elementId) ||
    (view.external_grids ?? []).some((e) => e.id === elementId) ||
    (view.lines ?? []).some((e) => e.id === elementId) ||
    (view.transformers ?? []).some((e) => e.id === elementId) ||
    (view.transformers3w ?? []).some((e) => e.id === elementId) ||
    (view.loads ?? []).some((e) => e.id === elementId) ||
    (view.motors ?? []).some((e) => e.id === elementId) ||
    (view.static_generators ?? []).some((e) => e.id === elementId) ||
    (view.generators ?? []).some((e) => e.id === elementId) ||
    (view.storages ?? []).some((e) => e.id === elementId) ||
    (view.shunts ?? []).some((e) => e.id === elementId) ||
    (view.switches ?? []).some((e) => e.id === elementId) ||
    (view.annotations ?? []).some((e) => e.id === elementId)
  );
}

export function moveOnDiagram(
  grid: Grid,
  diagramId: string | null,
  positions: Map<string, { x: number; y: number }>,
): Grid {
  if (!positions.size) return grid;
  if (!diagramId) {
    const changes: NodeChange<FlowNode>[] = [...positions.entries()].map(([id, position]) => ({
      id,
      type: "position",
      position,
      dragging: false,
    }));
    return applyFlowNodeChanges(grid, changes);
  }

  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return grid;

  let changed = false;
  const items = (diagram.items ?? []).map((it) => {
    const next = positions.get(it.id);
    if (!next || (it.x === next.x && it.y === next.y)) return it;
    changed = true;
    return { ...it, x: next.x, y: next.y };
  });
  const annotations = (diagram.annotations ?? []).map((ann) => {
    const next = positions.get(ann.id);
    if (!next || (ann.x === next.x && ann.y === next.y)) return ann;
    changed = true;
    return { ...ann, x: next.x, y: next.y };
  });
  if (!changed) return grid;

  return {
    ...grid,
    diagrams: (grid.diagrams ?? []).map((d) => (d.id === diagramId ? { ...d, items, annotations } : d)),
  };
}

export function applyDiagramNodeChanges(
  grid: Grid,
  diagramId: string | null,
  changes: NodeChange<FlowNode>[],
): Grid {
  if (!diagramId) return applyFlowNodeChanges(grid, changes);
  const view = diagramView(grid, diagramId);
  const currentPositions = new Map(gridToFlow(view).nodes.map((n) => [n.id, n.position] as const));
  const positions = new Map<string, { x: number; y: number }>();
  for (const change of changes) {
    if (change.type !== "position" || !change.position || change.dragging === true) continue;
    const current = currentPositions.get(change.id);
    if (current?.x === change.position.x && current?.y === change.position.y) continue;
    positions.set(change.id, change.position);
  }
  return moveOnDiagram(grid, diagramId, positions);
}

export function rotateOnDiagram(grid: Grid, diagramId: string | null, elementId: string): Grid {
  const nextRot = (r?: Rotation): Rotation => (((r ?? 0) + 90) % 360) as Rotation;
  if (!diagramId) {
    let found = false;
    const rot = <T extends { id: string; layout?: NodeLayout }>(list: T[] | undefined): T[] | undefined => {
      if (!list?.some((el) => el.id === elementId)) return list;
      found = true;
      return list.map((el) => (el.id === elementId ? { ...el, layout: { ...el.layout, rotation: nextRot(el.layout?.rotation) } } : el));
    };
    const next: Grid = {
      ...grid,
      buses: rot(grid.buses),
      external_grids: rot(grid.external_grids),
      transformers: rot(grid.transformers),
      transformers3w: rot(grid.transformers3w),
      loads: rot(grid.loads),
      motors: rot(grid.motors),
      static_generators: rot(grid.static_generators),
      generators: rot(grid.generators),
      storages: rot(grid.storages),
      shunts: rot(grid.shunts),
    };
    return found ? next : grid;
  }

  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram || !(diagram.items ?? []).some((it) => it.id === elementId)) return grid;
  return {
    ...grid,
    diagrams: (grid.diagrams ?? []).map((d) =>
      d.id === diagramId
        ? {
            ...d,
            items: (d.items ?? []).map((it) => (it.id === elementId ? { ...it, rotation: nextRot(it.rotation) } : it)),
          }
        : d,
    ),
  };
}

export function applyDiagramElkLayout(
  grid: Grid,
  diagramId: string | null,
  positions: Map<string, { x: number; y: number }>,
): Grid {
  if (!diagramId) return applyElkLayout(grid, positions);
  if (!positions.size) return grid;
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return grid;

  const view = diagramView(grid, diagramId);
  const widths = busWidths(view);
  const busIds = new Set((view.buses ?? []).map((b) => b.id));

  let changed = false;
  const items = (diagram.items ?? []).map((it) => {
    const pos = positions.get(it.id);
    if (!pos) return it;
    const isBus = busIds.has(it.id);
    const nextWidth = isBus ? (widths.get(it.id) ?? it.width ?? BUS_W) : it.width;
    if (it.x === pos.x && it.y === pos.y && (!isBus || it.width === nextWidth)) return it;
    changed = true;
    const next: DiagramItem = { ...it, x: pos.x, y: pos.y };
    if (isBus) next.width = nextWidth;
    return next;
  });
  const annotations = (diagram.annotations ?? []).map((ann) => {
    const pos = positions.get(ann.id);
    if (!pos || (ann.x === pos.x && ann.y === pos.y)) return ann;
    changed = true;
    return { ...ann, x: pos.x, y: pos.y };
  });
  if (!changed) return grid;

  return {
    ...grid,
    diagrams: (grid.diagrams ?? []).map((d) => (d.id === diagramId ? { ...d, items, annotations } : d)),
  };
}

export function addDiagramAnnotation(
  grid: Grid,
  diagramId: string,
  position?: { x: number; y: number },
  text = "New note",
  id?: string,
): Grid {
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return grid;
  const noteId = id ?? nextDiagramNoteId(grid);
  const existing = diagram.annotations ?? [];
  const x = position?.x ?? 220 + (existing.length % 4) * 40;
  const y = position?.y ?? 200 + existing.length * 36;
  return {
    ...grid,
    schema_version: "1.2",
    diagrams: (grid.diagrams ?? []).map((d) =>
      d.id === diagramId ? { ...d, annotations: [...existing, { id: noteId, text, x, y }] } : d,
    ),
  };
}

export function setDiagramAnnotationText(grid: Grid, diagramId: string, annotationId: string, text: string): Grid {
  const diagram = grid.diagrams?.find((d) => d.id === diagramId);
  if (!diagram) return grid;
  return {
    ...grid,
    diagrams: (grid.diagrams ?? []).map((d) =>
      d.id === diagramId
        ? {
            ...d,
            annotations: (d.annotations ?? []).map((ann) => (ann.id === annotationId ? { ...ann, text } : ann)),
          }
        : d,
    ),
  };
}

/** Drop diagram items whose equipment no longer exists (or lost a busbar).
 *  Returns the exact same grid reference when nothing changes. */
export function pruneDiagrams(grid: Grid): Grid {
  const diagrams = grid.diagrams;
  if (!diagrams?.length) return grid;

  const entryById = new Map(nodeEntries(grid).map((e) => [e.id, e]));
  const busIds = new Set((grid.buses ?? []).map((b) => b.id));

  let anyChanged = false;
  const nextDiagrams = diagrams.map((diagram) => {
    const items = diagram.items ?? [];
    const seen = new Set<string>();
    const kept = items.filter((it) => {
      if (seen.has(it.id)) return false;
      const entry = entryById.get(it.id);
      if (!entry) return false;
      if (entry.busbars.some((b) => !busIds.has(b))) return false;
      seen.add(it.id);
      return true;
    });
    if (kept.length === items.length) return diagram;
    anyChanged = true;
    return { ...diagram, items: kept };
  });

  return anyChanged ? { ...grid, diagrams: nextDiagrams } : grid;
}
