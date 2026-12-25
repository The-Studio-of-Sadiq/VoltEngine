import type { Grid } from "./flow";
import { gridToFlow } from "./flow";
import { arrangementGroups } from "./busbarTemplates";
import { spotOnBus, transformerSpot } from "./place";
import { boxNodes, drawnBoxes, equipmentBoxes, sldGeometry, type Box } from "./sldGeometry";
import ELK from "elkjs/lib/elk.bundled.js";

/** Width of a busbar that has room for everything hanging from it. */
export function busWidths(grid: Grid): Map<string, number> {
  const taps = new Map<string, number>();
  for (const edge of gridToFlow(grid).edges) {
    for (const end of [edge.source, edge.target]) taps.set(end, (taps.get(end) ?? 0) + 1);
  }
  const grouped = new Set(arrangementGroups(grid).flatMap((g) => g.busIds));
  return new Map((grid.buses ?? []).map((bus) => {
    if (grouped.has(bus.id) && bus.kind === "node") return [bus.id, 20];
    if (grouped.has(bus.id) && bus.layout?.width != null) return [bus.id, bus.layout.width];
    return [bus.id, Math.min(900, Math.max(200, (taps.get(bus.id) ?? 0) * 110))];
  }));
}

type GroupMeta = {
  id: string;
  memberIds: string[];
  minX: number;
  minY: number;
  width: number;
  height: number;
  orig: Map<string, { x: number; y: number }>;
};

function groupedEquipmentBuses(grid: Grid): Map<string, string[]> {
  const byId = new Map<string, string[]>();
  for (const list of [
    grid.external_grids,
    grid.loads,
    grid.motors,
    grid.static_generators,
    grid.generators,
    grid.storages,
    grid.shunts,
  ]) {
    for (const item of list ?? []) byId.set(item.id, [item.bus]);
  }
  for (const item of grid.transformers ?? []) byId.set(item.id, [item.hv_bus, item.lv_bus]);
  for (const item of grid.transformers3w ?? []) byId.set(item.id, [item.hv_bus, item.mv_bus, item.lv_bus]);
  return byId;
}

function groupMetas(grid: Grid, flow: ReturnType<typeof gridToFlow>, widths: Map<string, number>): { metas: GroupMeta[]; memberToGroup: Map<string, string> } {
  const groups = arrangementGroups(grid);
  const memberToGroup = new Map<string, string>();
  if (!groups.length) return { metas: [], memberToGroup };
  const nodeById = new Map(flow.nodes.map((n) => [n.id, n]));
  const equipmentBuses = groupedEquipmentBuses(grid);
  const metas: GroupMeta[] = [];
  for (const g of groups) {
    const memberIds = [...g.busIds];
    for (const [id, busIds] of equipmentBuses) {
      if (busIds.length && busIds.every((busId) => g.busIds.includes(busId))) memberIds.push(id);
    }
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    const orig = new Map<string, { x: number; y: number }>();
    for (const id of memberIds) {
      memberToGroup.set(id, g.id);
      const n = nodeById.get(id);
      if (!n) continue;
      const w = widths.get(id) ?? n.width ?? 180;
      const h = n.height ?? 64;
      orig.set(id, { x: n.position.x, y: n.position.y });
      if (n.position.x < minX) minX = n.position.x;
      if (n.position.y < minY) minY = n.position.y;
      if (n.position.x + w > maxX) maxX = n.position.x + w;
      if (n.position.y + h > maxY) maxY = n.position.y + h;
    }
    metas.push({ id: g.id, memberIds, minX, minY, width: Math.max(20, maxX - minX), height: Math.max(64, maxY - minY), orig });
  }
  return { metas, memberToGroup };
}

const SINGLE = [["external_grids", "external_grid"], ["loads", "load"], ["motors", "motor"], ["static_generators", "pv"], ["generators", "generator"], ["storages", "storage"], ["shunts", "shunt"]] as const;
const touches = (a: Box, b: Box) => a.x1 < b.x2 && b.x1 < a.x2 && a.y1 < b.y2 && b.y1 < a.y2;

/** An arrangement is moved as one block, so equipment on it that covers something gets a new place first. */
function spreadEquipment(grid: Grid): Grid {
  let next = grid;
  for (const group of arrangementGroups(grid)) {
    const members = new Set(group.busIds);
    // The board with only the equipment that has its place.
    let board: Grid = {
      id: grid.id, name: grid.name, buses: grid.buses!.filter((bus) => members.has(bus.id)),
      switches: grid.switches!.filter((sw) => sw.element_type === "bus" && members.has(sw.bus) && members.has(sw.element)),
    } as Grid;
    const nodes = boxNodes(board);
    const covered = drawnBoxes(board, nodes, sldGeometry(board, nodes));
    const placed: Array<{ symbol: Box; text: Box }> = [];
    const waiting: Array<() => void> = [];
    const settle = (field: (typeof SINGLE)[number][0] | "transformers" | "transformers3w", kind: string, item: { id: string; layout?: { x?: number; y?: number } }, spot: () => { x: number; y: number }) => {
      const keep = (layout: { x: number; y: number }) => {
        board = { ...board, [field]: [...(board[field] ?? []), { ...item, layout: { ...item.layout, ...layout } }] };
      };
      const [x, y] = [item.layout?.x, item.layout?.y];
      if (x != null && y != null) {
        const box = equipmentBoxes(kind, "", x + 58, y + 43);
        const free = !covered.some((other) => touches(box.symbol, other)) &&
          !placed.some((other) => touches(box.symbol, other.symbol) || touches(box.symbol, other.text) || touches(box.text, other.symbol));
        if (free) { placed.push(box); keep({ x, y }); return; }
      }
      waiting.push(() => {
        const layout = spot();
        keep(layout);
        const move = <T extends { id: string; layout?: object }>(list: T[]) => list.map((other) => other.id === item.id ? { ...other, layout: { ...other.layout, ...layout } } : other);
        next = { ...next, [field]: move(next[field] as Array<{ id: string; layout?: object }>) };
      });
    };
    for (const [field, kind] of SINGLE) {
      for (const item of grid[field] ?? []) if (members.has(item.bus)) settle(field, kind, item, () => spotOnBus(board, item.bus, undefined, kind === "external_grid"));
    }
    for (const item of grid.transformers ?? []) {
      const ends = [item.hv_bus, item.lv_bus];
      if (ends.every((id) => members.has(id))) settle("transformers", "transformer", item, () => transformerSpot(board, ends));
    }
    for (const item of grid.transformers3w ?? []) {
      const ends = [item.hv_bus, item.mv_bus, item.lv_bus];
      if (ends.every((id) => members.has(id))) settle("transformers3w", "transformer3w", item, () => transformerSpot(board, ends));
    }
    waiting.forEach((place) => place());
  }
  return next;
}

/** The network as a top-down graph: sources above, loads below, HV over LV. */
export function buildElkGraph(grid: Grid) {
  const flow = gridToFlow(grid);
  const widths = busWidths(grid);
  const { metas, memberToGroup } = groupMetas(grid, flow, widths);
  const sources = new Set([...(grid.external_grids ?? []), ...(grid.generators ?? [])].map((item) => item.id));
  const children = [
    ...flow.nodes
    .filter((n) => !memberToGroup.has(n.id))
      .map((n) => ({
        id: n.id,
        width: widths.get(n.id) ?? n.width ?? 120,
        height: n.height ?? 48,
      })),
    ...metas.map((m) => ({
      id: m.id,
      width: m.width,
      height: m.height,
    })),
  ];
  const edges = flow.edges.flatMap((e) => {
    // Edges are stored bus first; turn round the ones where power comes in from above.
    const up = sources.has(e.target) || e.targetHandle === "lv" || e.targetHandle === "mv";
    const s = up ? e.target : e.source;
    const t = up ? e.source : e.target;
    const src = memberToGroup.get(s) ?? s;
    const tgt = memberToGroup.get(t) ?? t;
    if (src === tgt) return [];
    return [{ id: e.id, sources: [src], targets: [tgt] }];
  });
  return { id: "root", children, edges };
}

export async function elkLayoutPositions(drawn: Grid): Promise<Map<string, { x: number; y: number }>> {
  const grid = spreadEquipment(drawn);
  const flow = gridToFlow(grid);
  const widths = busWidths(grid);
  const { metas } = groupMetas(grid, flow, widths);
  const metaById = new Map(metas.map((m) => [m.id, m]));
  const graph = buildElkGraph(grid);
  const elk = new ELK();
  const result = await elk.layout(graph, {
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": "DOWN",
      "elk.spacing.nodeNode": "80",
      "elk.layered.spacing.nodeNodeBetweenLayers": "50",
    },
  });
  const positions = new Map<string, { x: number; y: number }>();
  for (const child of result.children ?? []) {
    const gx = child.x ?? 0;
    const gy = child.y ?? 0;
    const meta = metaById.get(child.id);
    if (meta) {
      const rx = Math.round(gx / 2) * 2;
      const ry = Math.round(gy / 2) * 2;
      for (const memberId of meta.memberIds) {
        const orig = meta.orig.get(memberId);
        if (orig) {
          positions.set(memberId, { x: rx + (orig.x - meta.minX), y: ry + (orig.y - meta.minY) });
        }
      }
    } else {
      positions.set(child.id, { x: gx, y: gy });
    }
  }
  return positions;
}

export function applyElkLayout(grid: Grid, positions: Map<string, { x: number; y: number }>): Grid {
  if (!positions.size) return grid;
  const widths = busWidths(grid);
  let changed = false;

  const updateList = <T extends { id: string; layout?: { x?: number; y?: number; width?: number | null } }>(
    items: T[] | undefined,
    withWidth = false,
  ): T[] | undefined => {
    if (!items) return items;
    let listChanged = false;
    const next = items.map((item) => {
      const pos = positions.get(item.id);
      if (!pos) return item;
      const nextWidth = withWidth ? widths.get(item.id) : item.layout?.width;
      if (item.layout?.x === pos.x && item.layout?.y === pos.y && (!withWidth || item.layout?.width === nextWidth)) {
        return item;
      }
      listChanged = true;
      changed = true;
      return {
        ...item,
        layout: {
          ...item.layout,
          x: pos.x,
          y: pos.y,
          ...(withWidth ? { width: nextWidth } : {}),
        },
      };
    });
    return listChanged ? next : items;
  };

  const nextAnnotations = grid.annotations
    ? (() => {
        let annChanged = false;
        const mapped = grid.annotations.map((item) => {
          const pos = positions.get(item.id);
          if (!pos || (item.x === pos.x && item.y === pos.y)) return item;
          annChanged = true;
          changed = true;
          return { ...item, ...pos };
        });
        return annChanged ? mapped : grid.annotations;
      })()
    : grid.annotations;

  const next: Grid = {
    ...grid,
    buses: updateList(grid.buses, true),
    external_grids: updateList(grid.external_grids),
    transformers: updateList(grid.transformers),
    transformers3w: updateList(grid.transformers3w),
    loads: updateList(grid.loads),
    motors: updateList(grid.motors),
    static_generators: updateList(grid.static_generators),
    generators: updateList(grid.generators),
    storages: updateList(grid.storages),
    shunts: updateList(grid.shunts),
    annotations: nextAnnotations,
  };
  return changed ? next : grid;
}

/** True when most busbars have no position or crowd onto the same few spots, as in files from
 *  other tools (some store coordinates only a unit apart). A drawing somebody made is left alone. */
export function needsLayout(grid: Grid): boolean {
  const buses = grid.buses ?? [];
  if (buses.length < 2) return false;
  const spots = new Set(buses.map(({ layout }) => (layout?.x == null || layout.y == null ? "none" : `${Math.round(layout.x / 60)},${Math.round(layout.y / 60)}`)));
  return spots.size <= Math.max(1, buses.length / 2);
}

/** A network that can be read on screen: laid out here if it arrives without usable positions. */
export async function withLayout(grid: Grid, always = false): Promise<Grid> {
  if (!always && !needsLayout(grid)) return grid;
  try {
    return applyElkLayout(grid, await elkLayoutPositions(grid));
  } catch {
    return grid; // The network itself is fine; "Tidy layout" can be tried by hand.
  }
}
