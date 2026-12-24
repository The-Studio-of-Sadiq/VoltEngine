import type { Grid } from "./flow";
import { gridToFlow } from "./flow";
import ELK from "elkjs/lib/elk.bundled.js";

/** Width of a busbar that has room for everything hanging from it. */
export function busWidths(grid: Grid): Map<string, number> {
  const taps = new Map<string, number>();
  for (const edge of gridToFlow(grid).edges) {
    for (const end of [edge.source, edge.target]) taps.set(end, (taps.get(end) ?? 0) + 1);
  }
  return new Map((grid.buses ?? []).map((bus) => [bus.id, Math.min(900, Math.max(200, (taps.get(bus.id) ?? 0) * 110))]));
}

/** The network as a top-down graph: sources above, loads below, HV over LV. */
export function buildElkGraph(grid: Grid) {
  const flow = gridToFlow(grid);
  const widths = busWidths(grid);
  const sources = new Set([...(grid.external_grids ?? []), ...(grid.generators ?? [])].map((item) => item.id));
  const children = flow.nodes.map((n) => ({
    id: n.id,
    width: widths.get(n.id) ?? n.width ?? 120,
    height: n.height ?? 48,
  }));
  const edges = flow.edges.map((e) => {
    // Edges are stored bus first; turn round the ones where power comes in from above.
    const up = sources.has(e.target) || e.targetHandle === "lv" || e.targetHandle === "mv";
    return { id: e.id, sources: [up ? e.target : e.source], targets: [up ? e.source : e.target] };
  });
  return { id: "root", children, edges };
}

export async function elkLayoutPositions(grid: Grid): Promise<Map<string, { x: number; y: number }>> {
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
    positions.set(child.id, { x: child.x ?? 0, y: child.y ?? 0 });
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
