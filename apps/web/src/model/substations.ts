import type { Mode, Overlays } from "../store";
import { arcTone, breakerDuty, fixed, switchFault } from "./annotate";
import { addToDiagram, createDiagram } from "./diagrams";
import { allModelIds, gridToFlow, truncateCodePoints, type Grid } from "./flow";
import { arcFlashKey, modelKey } from "./modelKey";
import { loadingTone, voltageTone } from "./results";
import { routeOverview } from "./overviewRouting";
import type { BoxNode, SldGeometry } from "./sldGeometry";
import type { Bus, Substation, Switch, Violation } from "./voltgrid";

export const BLOCK_W = 220;
export const BLOCK_H = 88;
export const UNGROUPED_PREFIX = "__ungrouped__:";
const PORT_GAP = 16;
const CORNER_PAD = 12;
const NODE_W = 116;
const NODE_H = 86;
const GAP_X = 80;
const GAP_Y = 110;
const SUB_GAP_Y = 90;
const MAX_ROW_W = 1600;
const EQUIP_OBST_W = Math.round(NODE_W / 2 + 170);

export type OverviewBlock = Substation & { ungrouped?: true; width: number };

export type OverviewProjection = {
  grid: Grid;
  blocks: Map<string, OverviewBlock>;
};

export type StatusKind = "critical" | "warning" | "ok" | "unchecked" | "stale" | "off";

export interface SubstationProblem {
  kind: "critical" | "warning";
  name: string;
  quantity: string;
  value: string;
  text: string;
  elementId: string;
  excess: number;
}

export interface SubstationStatus {
  kind: StatusKind;
  text: string;
  tooltip?: string;
  elementId?: string;
  unchecked: number;
  problems: SubstationProblem[];
}

const overviewCache = new WeakMap<Grid, OverviewProjection>();
const live = (item: { in_service?: boolean | null }) => item.in_service !== false;

export function isUngroupedBlockId(id: string): boolean {
  return id.startsWith(UNGROUPED_PREFIX);
}

export function blockWidthForPorts(portCount: number): number {
  if (portCount <= 13) return BLOCK_W;
  return Math.max(BLOCK_W, 2 * CORNER_PAD + (portCount - 1) * PORT_GAP);
}

function allTakenIds(grid: Grid): Set<string> {
  return allModelIds(grid);
}

function nextSubstationId(grid: Grid): string {
  const taken = allTakenIds(grid);
  let n = 1;
  while (taken.has(`sub-${n}`)) n += 1;
  return `sub-${n}`;
}

function uniqueSubstationName(grid: Grid, desired: string, excludeId?: string, extraTaken?: Set<string>): string {
  const base = truncateCodePoints(desired.trim() || "Substation", 128);
  const taken = new Set((grid.substations ?? []).filter((s) => s.id !== excludeId).map((s) => s.name));
  if (extraTaken) for (const name of extraTaken) taken.add(name);
  if (!taken.has(base)) return base;
  let n = 2;
  while (true) {
    const suffix = ` ${n}`;
    const candidate = `${truncateCodePoints(base, 128 - suffix.length)}${suffix}`;
    if (!taken.has(candidate)) return candidate;
    n += 1;
  }
}

/** Map each valid busbar id to the first substation that claims it. */
export function substationOfBusMap(grid: Grid): Map<string, Substation> {
  const validBuses = new Set((grid.buses ?? []).map((b) => b.id));
  const map = new Map<string, Substation>();
  for (const sub of grid.substations ?? []) {
    for (const busId of sub.buses ?? []) {
      if (validBuses.has(busId) && !map.has(busId)) {
        map.set(busId, sub);
      }
    }
  }
  return map;
}

/** Return the substation containing `elementId` when all of its busbars are in that same substation. */
export function substationOfElement(grid: Grid, elementId: string): Substation | null {
  const busToSub = substationOfBusMap(grid);
  if ((grid.buses ?? []).some((b) => b.id === elementId)) return busToSub.get(elementId) ?? null;

  const sameSub = (busIds: string[]): Substation | null => {
    if (!busIds.length) return null;
    const first = busToSub.get(busIds[0]);
    if (!first) return null;
    return busIds.every((id) => busToSub.get(id)?.id === first.id) ? first : null;
  };

  for (const list of [
    grid.external_grids,
    grid.loads,
    grid.motors,
    grid.static_generators,
    grid.generators,
    grid.storages,
    grid.shunts,
  ]) {
    const found = list?.find((el) => el.id === elementId);
    if (found) return sameSub([found.bus]);
  }
  const ln = (grid.lines ?? []).find((item) => item.id === elementId);
  if (ln) return sameSub([ln.from_bus, ln.to_bus]);
  const tr = (grid.transformers ?? []).find((item) => item.id === elementId);
  if (tr) return sameSub([tr.hv_bus, tr.lv_bus]);
  const t3 = (grid.transformers3w ?? []).find((item) => item.id === elementId);
  if (t3) return sameSub([t3.hv_bus, t3.mv_bus, t3.lv_bus]);
  const sw = (grid.switches ?? []).find((item) => item.id === elementId);
  if (sw) {
    if (sw.element_type === "bus") return sameSub([sw.bus, sw.element]);
    if (sw.element_type === "line") return substationOfElement(grid, sw.element);
    if (sw.element_type === "transformer" || sw.element_type === "transformer3w") return substationOfElement(grid, sw.element);
  }
  return null;
}

/** Return the overview block (real substation or ungrouped group) containing `elementId` when all of its busbars are in that same block. */
export function blockOfElement(grid: Grid, elementId: string): OverviewBlock | null {
  const { blocks } = overviewGrid(grid);
  const busToBlock = new Map<string, OverviewBlock>();
  for (const block of blocks.values()) {
    for (const busId of block.buses ?? []) {
      if (!busToBlock.has(busId)) busToBlock.set(busId, block);
    }
  }
  if ((grid.buses ?? []).some((b) => b.id === elementId)) return busToBlock.get(elementId) ?? null;

  const sameBlock = (busIds: string[]): OverviewBlock | null => {
    if (!busIds.length) return null;
    const first = busToBlock.get(busIds[0]);
    if (!first) return null;
    return busIds.every((id) => busToBlock.get(id)?.id === first.id) ? first : null;
  };

  for (const list of [
    grid.external_grids,
    grid.loads,
    grid.motors,
    grid.static_generators,
    grid.generators,
    grid.storages,
    grid.shunts,
  ]) {
    const found = list?.find((el) => el.id === elementId);
    if (found) return sameBlock([found.bus]);
  }
  const ln = (grid.lines ?? []).find((item) => item.id === elementId);
  if (ln) return sameBlock([ln.from_bus, ln.to_bus]);
  const tr = (grid.transformers ?? []).find((item) => item.id === elementId);
  if (tr) return sameBlock([tr.hv_bus, tr.lv_bus]);
  const t3 = (grid.transformers3w ?? []).find((item) => item.id === elementId);
  if (t3) return sameBlock([t3.hv_bus, t3.mv_bus, t3.lv_bus]);
  const sw = (grid.switches ?? []).find((item) => item.id === elementId);
  if (sw) {
    if (sw.element_type === "bus") return sameBlock([sw.bus, sw.element]);
    if (sw.element_type === "line" || sw.element_type === "transformer" || sw.element_type === "transformer3w") {
      return blockOfElement(grid, sw.element);
    }
  }
  return null;
}

type Rect = { x: number; y: number; w: number; h: number };

function rectsOverlap(a: Rect, b: Rect, pad = 20): boolean {
  return !(a.x + a.w + pad <= b.x || b.x + b.w + pad <= a.x || a.y + a.h + pad <= b.y || b.y + b.h + pad <= a.y);
}

function nudgeOutOfOverlap(orig: Rect, occupied: Rect[]): { x: number; y: number } {
  for (const pad of [12, 0]) {
    const seen = new Set<string>();
    const queue: Array<{ x: number; y: number; dist: number }> = [{ x: orig.x, y: orig.y, dist: 0 }];
    seen.add(`${orig.x}:${orig.y}`);
    let steps = 0;
    while (queue.length > 0 && steps < 120) {
      queue.sort((a, b) => a.dist - b.dist);
      const cur = queue.shift()!;
      steps += 1;
      const box: Rect = { x: cur.x, y: cur.y, w: orig.w, h: orig.h };
      const blockers = occupied.filter((other) => rectsOverlap(box, other, pad));
      if (blockers.length === 0) return { x: cur.x, y: cur.y };
      for (const b of blockers) {
        const nexts: Array<[number, number]> = [
          [Math.round(b.x + b.w + pad), cur.y],
          [Math.round(b.x - orig.w - pad), cur.y],
          [cur.x, Math.round(b.y + b.h + pad)],
          [cur.x, Math.round(b.y - orig.h - pad)],
        ];
        for (const [nx, ny] of nexts) {
          const key = `${nx}:${ny}`;
          if (seen.has(key)) continue;
          seen.add(key);
          queue.push({ x: nx, y: ny, dist: Math.hypot(nx - orig.x, ny - orig.y) });
        }
      }
    }
  }
  return findFreeSpot(orig, occupied, 80, 100, 12);
}

function findFreeSpot(candidate: Rect, occupied: Rect[], stepX = 80, stepY = 100, pad = 20): { x: number; y: number } {
  if (occupied.every((box) => !rectsOverlap(candidate, box, pad))) return { x: candidate.x, y: candidate.y };
  for (let row = 0; row < 20; row += 1) {
    const y = candidate.y + row * stepY;
    for (let dx = 0; dx <= 2400; dx += stepX) {
      for (const dir of dx === 0 ? [0] : [1, -1]) {
        const x = candidate.x + dir * dx;
        const box = { ...candidate, x, y };
        if (occupied.every((other) => !rectsOverlap(box, other, pad))) return { x, y };
      }
    }
  }
  return { x: candidate.x, y: candidate.y };
}

function buildOverview(grid: Grid): OverviewProjection {
  const buses = grid.buses ?? [];
  const busById = new Map(buses.map((b) => [b.id, b]));
  const busToSub = substationOfBusMap(grid);
  const subs = grid.substations ?? [];

  const takenIds = allTakenIds(grid);
  const blocks = new Map<string, OverviewBlock>();
  const busToNodeId = new Map<string, string>();
  const blockMembers = new Map<string, string[]>();

  for (const sub of subs) {
    let candidate = `__sub__:${sub.id}`;
    while (takenIds.has(candidate)) candidate = `${candidate}_`;
    takenIds.add(candidate);
    const ownedBuses: string[] = [];
    for (const busId of sub.buses ?? []) {
      if (busById.has(busId) && busToSub.get(busId)?.id === sub.id && !busToNodeId.has(busId)) {
        busToNodeId.set(busId, candidate);
        ownedBuses.push(busId);
      }
    }
    blockMembers.set(candidate, ownedBuses);
    blocks.set(candidate, { ...sub, width: BLOCK_W });
  }

  // Group ungrouped busbars by connectivity (lines, 2W/3W transformers, bus couplers) without passing through substations.
  const ungroupedSet = new Set(buses.filter((b) => !busToSub.has(b.id)).map((b) => b.id));
  if (ungroupedSet.size > 0) {
    const ungrAdj = new Map<string, Set<string>>();
    const connectUngrouped = (a: string, b: string) => {
      if (a === b || !ungroupedSet.has(a) || !ungroupedSet.has(b)) return;
      let sa = ungrAdj.get(a);
      if (!sa) ungrAdj.set(a, (sa = new Set()));
      sa.add(b);
      let sb = ungrAdj.get(b);
      if (!sb) ungrAdj.set(b, (sb = new Set()));
      sb.add(a);
    };
    for (const ln of grid.lines ?? []) connectUngrouped(ln.from_bus, ln.to_bus);
    for (const tr of grid.transformers ?? []) connectUngrouped(tr.hv_bus, tr.lv_bus);
    for (const t3 of grid.transformers3w ?? []) {
      connectUngrouped(t3.hv_bus, t3.mv_bus);
      connectUngrouped(t3.hv_bus, t3.lv_bus);
      connectUngrouped(t3.mv_bus, t3.lv_bus);
    }
    for (const sw of grid.switches ?? []) {
      if (sw.element_type === "bus") connectUngrouped(sw.bus, sw.element);
    }

    const visited = new Set<string>();
    for (const bus of buses) {
      if (!ungroupedSet.has(bus.id) || visited.has(bus.id)) continue;
      const comp: string[] = [bus.id];
      visited.add(bus.id);
      for (let i = 0; i < comp.length; i += 1) {
        for (const nxt of ungrAdj.get(comp[i]) ?? []) {
          if (!visited.has(nxt)) {
            visited.add(nxt);
            comp.push(nxt);
          }
        }
      }
      comp.sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
      let id = `${UNGROUPED_PREFIX}${comp[0]}`;
      while (takenIds.has(id)) id = `${id}_`;
      takenIds.add(id);
      const singleBus = comp.length === 1 ? busById.get(comp[0]) : undefined;
      const name = singleBus?.name?.trim() || "Not grouped";
      for (const busId of comp) busToNodeId.set(busId, id);
      blockMembers.set(id, comp);
      blocks.set(id, { id, name, buses: comp, ungrouped: true, width: BLOCK_W });
    }
  }

  const nodeOfBus = (busId: string): string | null => busToNodeId.get(busId) ?? null;

  const drawnLines = (grid.lines ?? []).filter((ln) => {
    const a = nodeOfBus(ln.from_bus);
    const b = nodeOfBus(ln.to_bus);
    return a !== null && b !== null && a !== b;
  });
  const drawnLineIds = new Set(drawnLines.map((ln) => ln.id));

  const drawnTrafos = (grid.transformers ?? []).filter((tr) => {
    const a = nodeOfBus(tr.hv_bus);
    const b = nodeOfBus(tr.lv_bus);
    return a !== null && b !== null && a !== b;
  });
  const drawnTrafoIds = new Set(drawnTrafos.map((tr) => tr.id));

  const drawnTrafos3w = (grid.transformers3w ?? []).filter((tr) => {
    const a = nodeOfBus(tr.hv_bus);
    const b = nodeOfBus(tr.mv_bus);
    const c = nodeOfBus(tr.lv_bus);
    return a !== null && b !== null && c !== null && !(a === b && b === c);
  });
  const drawnTrafo3wIds = new Set(drawnTrafos3w.map((tr) => tr.id));

  const drawnSwitches = (grid.switches ?? []).filter((sw) => {
    if (sw.element_type === "bus") {
      const a = nodeOfBus(sw.bus);
      const b = nodeOfBus(sw.element);
      return a !== null && b !== null && a !== b;
    }
    if (sw.element_type === "line") return drawnLineIds.has(sw.element);
    if (sw.element_type === "transformer") return drawnTrafoIds.has(sw.element);
    if (sw.element_type === "transformer3w") return drawnTrafo3wIds.has(sw.element);
    return false;
  });

  const mappedLines = drawnLines.map((ln) => ({
    ...ln,
    from_bus: nodeOfBus(ln.from_bus)!,
    to_bus: nodeOfBus(ln.to_bus)!,
  }));
  const mappedTrafos = drawnTrafos.map((tr) => ({
    ...tr,
    hv_bus: nodeOfBus(tr.hv_bus)!,
    lv_bus: nodeOfBus(tr.lv_bus)!,
  }));
  const mappedTrafos3w = drawnTrafos3w.map((tr) => ({
    ...tr,
    hv_bus: nodeOfBus(tr.hv_bus)!,
    mv_bus: nodeOfBus(tr.mv_bus)!,
    lv_bus: nodeOfBus(tr.lv_bus)!,
  }));
  const mappedSwitches: Switch[] = drawnSwitches.map((sw) => ({
    ...sw,
    bus: nodeOfBus(sw.bus) ?? sw.bus,
    element: sw.element_type === "bus" ? (nodeOfBus(sw.element) ?? sw.element) : sw.element,
  }));

  type SuperNode = {
    id: string;
    block: OverviewBlock;
    w: number;
    h: number;
    mainX: number;
    fixedPos: { x: number; y: number } | null;
    hasExt: boolean;
    hasGen: boolean;
    row: number;
    physRow: number;
    colIdx: number;
    pos: { x: number; y: number };
  };

  const superNodes = new Map<string, SuperNode>();
  const adj = new Map<string, Set<string>>();
  const addAdj = (a: string, b: string) => {
    if (a === b) return;
    let sa = adj.get(a);
    if (!sa) adj.set(a, (sa = new Set()));
    sa.add(b);
    let sb = adj.get(b);
    if (!sb) adj.set(b, (sb = new Set()));
    sb.add(a);
  };

  const extNodes = new Set<string>();
  for (const eg of grid.external_grids ?? []) {
    const n = nodeOfBus(eg.bus);
    if (n) extNodes.add(n);
  }
  const genNodes = new Set<string>();
  for (const g of grid.generators ?? []) {
    const n = nodeOfBus(g.bus);
    if (n) genNodes.add(n);
  }

  for (const [nodeId, block] of blocks) {
    const memberBuses = (blockMembers.get(nodeId) ?? []).map((id) => busById.get(id)).filter((b): b is Bus => !!b);
    const mainX = memberBuses.length
      ? memberBuses.reduce((sum, b) => sum + (b.layout?.x ?? 0), 0) / memberBuses.length
      : 0;
    superNodes.set(nodeId, {
      id: nodeId,
      block,
      w: BLOCK_W,
      h: BLOCK_H,
      mainX,
      fixedPos: !block.ungrouped && block.layout ? { x: block.layout.x, y: block.layout.y } : null,
      hasExt: extNodes.has(nodeId),
      hasGen: genNodes.has(nodeId),
      row: -1,
      physRow: -1,
      colIdx: -1,
      pos: { x: 0, y: 0 },
    });
  }

  for (const ln of mappedLines) addAdj(ln.from_bus, ln.to_bus);
  for (const tr of mappedTrafos) addAdj(tr.hv_bus, tr.lv_bus);
  for (const t3 of mappedTrafos3w) {
    addAdj(t3.hv_bus, t3.mv_bus);
    addAdj(t3.hv_bus, t3.lv_bus);
    addAdj(t3.mv_bus, t3.lv_bus);
  }
  for (const sw of mappedSwitches) {
    if (sw.element_type === "bus") addAdj(sw.bus, sw.element);
  }

  const bfsFrom = (seeds: string[]) => {
    const queue: string[] = [];
    for (const s of seeds) {
      const sn = superNodes.get(s);
      if (sn && sn.row < 0) {
        sn.row = 0;
        queue.push(s);
      }
    }
    for (let i = 0; i < queue.length; i += 1) {
      const cur = queue[i];
      const curRow = superNodes.get(cur)!.row;
      for (const nxt of adj.get(cur) ?? []) {
        const sn = superNodes.get(nxt);
        if (sn && sn.row < 0) {
          sn.row = curRow + 1;
          queue.push(nxt);
        }
      }
    }
  };

  // 1. Grid infeeds first, then generators for unreached islands, then unconnected last.
  const allOrdered = [...superNodes.values()].sort((a, b) => a.mainX - b.mainX || a.id.localeCompare(b.id));
  bfsFrom(allOrdered.filter((sn) => sn.hasExt).map((sn) => sn.id));
  bfsFrom(allOrdered.filter((sn) => sn.row < 0 && sn.hasGen).map((sn) => sn.id));

  let maxRow = -1;
  for (const sn of superNodes.values()) {
    if (sn.row > maxRow) maxRow = sn.row;
  }
  const unconnectedRow = maxRow + 1;
  for (const sn of superNodes.values()) {
    if (sn.row < 0) sn.row = unconnectedRow;
  }

  // Estimate busiest-edge port demand per block so wide blocks get their true width before row packing.
  const topEst = new Map<string, number>();
  const botEst = new Map<string, number>();
  const bumpTop = (id: string) => topEst.set(id, (topEst.get(id) ?? 0) + 1);
  const bumpBot = (id: string) => botEst.set(id, (botEst.get(id) ?? 0) + 1);
  const bumpPair = (aId: string, bId: string) => {
    const a = superNodes.get(aId);
    const b = superNodes.get(bId);
    if (!a || !b || a.id === b.id) return;
    if (a.row < b.row) {
      bumpBot(aId);
      bumpTop(bId);
    } else if (b.row < a.row) {
      bumpTop(aId);
      bumpBot(bId);
    } else {
      bumpBot(aId);
      bumpBot(bId);
    }
  };
  for (const ln of mappedLines) bumpPair(ln.from_bus, ln.to_bus);
  for (const sw of mappedSwitches) {
    if (sw.element_type === "bus") bumpPair(sw.bus, sw.element);
  }
  for (const tr of mappedTrafos) bumpPair(tr.hv_bus, tr.lv_bus);
  for (const t3 of mappedTrafos3w) {
    bumpBot(t3.hv_bus);
    bumpTop(t3.mv_bus);
    bumpTop(t3.lv_bus);
  }
  for (const sn of superNodes.values()) {
    const busiest = Math.max(topEst.get(sn.id) ?? 0, botEst.get(sn.id) ?? 0);
    sn.w = blockWidthForPorts(busiest);
    sn.block.width = sn.w;
  }

  // Group by logical row.
  const rowsMap = new Map<number, SuperNode[]>();
  for (const sn of superNodes.values()) {
    let list = rowsMap.get(sn.row);
    if (!list) rowsMap.set(sn.row, (list = []));
    list.push(sn);
  }
  const rowKeys = [...rowsMap.keys()].sort((a, b) => a - b);

  type PhysRow = {
    logicalRow: number;
    items: SuperNode[];
  };
  const physRows: PhysRow[] = [];

  for (let rIdx = 0; rIdx < rowKeys.length; rIdx += 1) {
    const r = rowKeys[rIdx];
    const items = rowsMap.get(r)!;

    const upperRank = new Map<string, number | null>();
    for (const sn of items) {
      const upper = [...(adj.get(sn.id) ?? [])]
        .map((nid) => superNodes.get(nid)!)
        .filter((n) => n && n.row < r);
      upperRank.set(
        sn.id,
        upper.length ? upper.reduce((sum, n) => sum + n.colIdx * 300 + n.mainX * 0.001, 0) / upper.length : null,
      );
    }
    items.sort((a, b) => {
      const ua = upperRank.get(a.id) ?? null;
      const ub = upperRank.get(b.id) ?? null;
      if (ua !== null && ub !== null && Math.abs(ua - ub) > 1e-6) return ua - ub;
      if (ua !== null && ub === null) return -1;
      if (ua === null && ub !== null) return 1;
      if (a.mainX !== b.mainX) return a.mainX - b.mainX;
      return a.id.localeCompare(b.id);
    });

    // Partition into physical sub-rows respecting widest blocks and MAX_ROW_W.
    let start = 0;
    while (start < items.length) {
      let rowW = 0;
      let end = start;
      while (end < items.length) {
        const nextW = items[end].w + (end > start ? GAP_X : 0);
        if (end > start && rowW + nextW > MAX_ROW_W) break;
        rowW += nextW;
        end += 1;
      }
      const chunk = items.slice(start, end);
      const pIdx = physRows.length;
      chunk.forEach((sn, cIdx) => {
        sn.physRow = pIdx;
        sn.colIdx = cIdx;
      });
      physRows.push({ logicalRow: r, items: chunk });
      start = end;
    }
  }

  // Estimate vertical channel crossings per physical row and horizontal lane demand per band.
  const crossCount = new Int32Array(physRows.length);
  const laneDemand = new Int32Array(Math.max(1, physRows.length));
  const trafoBetweenPhys = new Set<string>();

  const countEdgeDemand = (aId: string, bId: string, isTrafo = false) => {
    const a = superNodes.get(aId);
    const b = superNodes.get(bId);
    if (!a || !b || a.id === b.id) return;
    const pr1 = a.physRow;
    const pr2 = b.physRow;
    const lo = Math.min(pr1, pr2);
    const hi = Math.max(pr1, pr2);
    if (isTrafo && hi === lo + 1) trafoBetweenPhys.add(`${lo}:${hi}`);
    if (lo === hi) {
      if (Math.abs(a.colIdx - b.colIdx) > 1) laneDemand[lo] += 1;
      return;
    }
    for (let p = lo + 1; p < hi; p += 1) crossCount[p] += 1;
    laneDemand[lo] += 1;
    if (hi - 1 > lo) laneDemand[hi - 1] += 1;
  };

  for (const ln of mappedLines) countEdgeDemand(ln.from_bus, ln.to_bus);
  for (const tr of mappedTrafos) countEdgeDemand(tr.hv_bus, tr.lv_bus, true);
  for (const t3 of mappedTrafos3w) {
    countEdgeDemand(t3.hv_bus, t3.mv_bus, true);
    countEdgeDemand(t3.hv_bus, t3.lv_bus, true);
    countEdgeDemand(t3.mv_bus, t3.lv_bus, true);
  }
  for (const sw of mappedSwitches) {
    if (sw.element_type === "bus") countEdgeDemand(sw.bus, sw.element);
  }

  // 1. Compute automatic layout as if nothing were placed by hand.
  let curY = 120;
  for (let pIdx = 0; pIdx < physRows.length; pIdx += 1) {
    const pRow = physRows[pIdx];
    const chunk = pRow.items;

    const gaps = Math.max(1, chunk.length - 1);
    const rowGapX =
      crossCount[pIdx] > 0 && chunk.length > 1
        ? Math.max(GAP_X, Math.min(240, 28 + Math.ceil(crossCount[pIdx] / gaps) * 14))
        : GAP_X;

    const chunkW = chunk.reduce((s, sn) => s + sn.w, 0) + Math.max(0, chunk.length - 1) * rowGapX;
    let x = Math.round(800 - chunkW / 2);
    if (x < 60) x = 60;
    let rowMaxBottom = curY;

    for (const sn of chunk) {
      sn.pos = { x, y: curY };
      if (curY + sn.h > rowMaxBottom) rowMaxBottom = curY + sn.h;
      x += sn.w + rowGapX;
    }

    const nextP = physRows[pIdx + 1];
    const isSubRowGap = !!nextP && nextP.logicalRow === pRow.logicalRow;
    let nextGap = isSubRowGap ? SUB_GAP_Y : GAP_Y;
    if (laneDemand[pIdx] > 0) {
      nextGap = Math.max(nextGap, 28 + Math.min(laneDemand[pIdx], 120) * 12 + 64);
    }
    if (trafoBetweenPhys.has(`${pIdx}:${pIdx + 1}`)) nextGap = Math.max(nextGap, 170);
    curY = rowMaxBottom + nextGap;
  }

  // Verify busiest-edge port counts on automatic layout so wide blocks keep deterministic widths.
  const actualTop = new Map<string, number>();
  const actualBot = new Map<string, number>();
  const countActualEdge = (aId: string, bId: string) => {
    const a = superNodes.get(aId);
    const b = superNodes.get(bId);
    if (!a || !b || a.id === b.id) return;
    if (a.pos.y + a.h <= b.pos.y - 4) {
      actualBot.set(aId, (actualBot.get(aId) ?? 0) + 1);
      actualTop.set(bId, (actualTop.get(bId) ?? 0) + 1);
    } else if (b.pos.y + b.h <= a.pos.y - 4) {
      actualTop.set(aId, (actualTop.get(aId) ?? 0) + 1);
      actualBot.set(bId, (actualBot.get(bId) ?? 0) + 1);
    } else {
      actualBot.set(aId, (actualBot.get(aId) ?? 0) + 1);
      actualBot.set(bId, (actualBot.get(bId) ?? 0) + 1);
    }
  };
  const countActualLead = (busId: string, ey: number) => {
    const sn = superNodes.get(busId);
    if (!sn) return;
    if (sn.pos.y + sn.h <= ey - 4) actualBot.set(busId, (actualBot.get(busId) ?? 0) + 1);
    else if (sn.pos.y >= ey + 4) actualTop.set(busId, (actualTop.get(busId) ?? 0) + 1);
    else if (Math.abs(sn.pos.y + sn.h - ey) <= Math.abs(sn.pos.y - ey)) actualBot.set(busId, (actualBot.get(busId) ?? 0) + 1);
    else actualTop.set(busId, (actualTop.get(busId) ?? 0) + 1);
  };
  for (const ln of mappedLines) countActualEdge(ln.from_bus, ln.to_bus);
  for (const sw of mappedSwitches) {
    if (sw.element_type === "bus") countActualEdge(sw.bus, sw.element);
  }
  for (const tr of mappedTrafos) {
    const a = superNodes.get(tr.hv_bus);
    const b = superNodes.get(tr.lv_bus);
    if (!a || !b) continue;
    const ey = (a.pos.y + a.h / 2 + b.pos.y + b.h / 2) / 2;
    countActualLead(tr.hv_bus, ey);
    countActualLead(tr.lv_bus, ey);
  }
  for (const t3 of mappedTrafos3w) {
    const pts = [...new Set([superNodes.get(t3.hv_bus), superNodes.get(t3.mv_bus), superNodes.get(t3.lv_bus)].filter(
      (x): x is SuperNode => !!x,
    ))];
    if (!pts.length) continue;
    const ey = pts.reduce((s, n) => s + n.pos.y + n.h / 2, 0) / pts.length;
    countActualLead(t3.hv_bus, ey);
    countActualLead(t3.mv_bus, ey);
    countActualLead(t3.lv_bus, ey);
  }
  for (const pRow of physRows) {
    let shift = 0;
    for (const sn of pRow.items) {
      if (shift > 0) sn.pos.x += shift;
      const needed = blockWidthForPorts(Math.max(actualTop.get(sn.id) ?? 0, actualBot.get(sn.id) ?? 0));
      if (needed > sn.w) {
        shift += needed - sn.w;
        sn.w = needed;
        sn.block.width = needed;
      }
    }
  }

  // 2. Put hand-placed blocks at their stored positions, then move automatic blocks only if they really overlap one.
  const fixedRects: Rect[] = [];
  for (const sn of superNodes.values()) {
    if (sn.fixedPos) {
      sn.pos = { ...sn.fixedPos };
      fixedRects.push({ x: sn.pos.x, y: sn.pos.y, w: sn.w, h: sn.h });
    }
  }

  const occupied: Rect[] = [...fixedRects];
  if (fixedRects.length > 0) {
    const colliding: SuperNode[] = [];
    for (const sn of superNodes.values()) {
      if (sn.fixedPos) continue;
      const rect: Rect = { x: sn.pos.x, y: sn.pos.y, w: sn.w, h: sn.h };
      if (fixedRects.some((fx) => rectsOverlap(rect, fx, 0))) {
        colliding.push(sn);
      } else {
        occupied.push(rect);
      }
    }
    for (const sn of colliding) {
      const nudged = nudgeOutOfOverlap({ x: sn.pos.x, y: sn.pos.y, w: sn.w, h: sn.h }, occupied);
      sn.pos = nudged;
      occupied.push({ x: nudged.x, y: nudged.y, w: sn.w, h: sn.h });
    }
  } else {
    for (const sn of superNodes.values()) {
      occupied.push({ x: sn.pos.x, y: sn.pos.y, w: sn.w, h: sn.h });
    }
  }

  // 3. Place inter-block transformers midway between their connected blocks.
  const equipPos = new Map<string, { x: number; y: number }>();
  for (const tr of mappedTrafos) {
    const a = superNodes.get(tr.hv_bus);
    const b = superNodes.get(tr.lv_bus);
    if (!a || !b) continue;
    const cx = (a.pos.x + a.w / 2 + b.pos.x + b.w / 2) / 2;
    const cy = (a.pos.y + a.h / 2 + b.pos.y + b.h / 2) / 2;
    const cand: Rect = { x: Math.round(cx - NODE_W / 2), y: Math.round(cy - NODE_H / 2), w: EQUIP_OBST_W, h: NODE_H };
    const free = findFreeSpot(cand, occupied, 240, 90, 14);
    equipPos.set(tr.id, { x: free.x, y: free.y });
    occupied.push({ x: free.x, y: free.y, w: EQUIP_OBST_W, h: NODE_H });
  }
  for (const tr of mappedTrafos3w) {
    const pts = [...new Set([superNodes.get(tr.hv_bus), superNodes.get(tr.mv_bus), superNodes.get(tr.lv_bus)].filter(
      (x): x is SuperNode => !!x,
    ))];
    if (!pts.length) continue;
    const cx = pts.reduce((s, n) => s + n.pos.x + n.w / 2, 0) / pts.length;
    const cy = pts.reduce((s, n) => s + n.pos.y + n.h / 2, 0) / pts.length;
    const cand: Rect = { x: Math.round(cx - NODE_W / 2), y: Math.round(cy - NODE_H / 2), w: EQUIP_OBST_W, h: NODE_H };
    const free = findFreeSpot(cand, occupied, 240, 90, 14);
    equipPos.set(tr.id, { x: free.x, y: free.y });
    occupied.push({ x: free.x, y: free.y, w: EQUIP_OBST_W, h: NODE_H });
  }

  const posLayout = (id: string) => {
    const p = equipPos.get(id) ?? { x: 100, y: 100 };
    return { x: p.x, y: p.y, rotation: 0 as const };
  };

  const projectedBuses: Bus[] = [...superNodes.values()].map((sn): Bus => {
    const memberBuses = (blockMembers.get(sn.id) ?? []).map((id) => busById.get(id)).filter((b): b is Bus => !!b);
    const maxKv = memberBuses.length ? Math.max(...memberBuses.map((b) => b.vn_kv)) : 0;
    const anyLive = memberBuses.some((b) => live(b));
    return {
      id: sn.id,
      name: sn.block.name,
      vn_kv: maxKv,
      in_service: anyLive,
      kind: "busbar",
      layout: { x: sn.pos.x, y: sn.pos.y, width: sn.w, rotation: 0 },
    };
  });

  const projectedGrid: Grid = {
    ...grid,
    buses: projectedBuses,
    external_grids: [],
    lines: mappedLines,
    transformers: mappedTrafos.map((e) => ({ ...e, layout: posLayout(e.id) })),
    transformers3w: mappedTrafos3w.map((e) => ({ ...e, layout: posLayout(e.id) })),
    loads: [],
    motors: [],
    static_generators: [],
    generators: [],
    storages: [],
    shunts: [],
    switches: mappedSwitches,
    dc_buses: [],
    batteries: [],
    chargers: [],
    dc_loads: [],
    dc_lines: [],
    earthing_grids: [],
    annotations: [],
    relays: [],
    coordination_pairs: [],
    substations: [],
    voltage_levels: [],
    bays: [],
    diagrams: [],
    results: {},
  };

  return { grid: projectedGrid, blocks };
}

/** Return the overview projection `{ grid, blocks }`, cached per `grid` in a WeakMap. */
export function overviewGrid(grid: Grid): OverviewProjection {
  const cached = overviewCache.get(grid);
  if (cached) return cached;
  const built = buildOverview(grid);
  overviewCache.set(grid, built);
  return built;
}

/** Compute SLD geometry for the overview using the dedicated orthogonal router. */
export function overviewGeometry(
  grid: Grid,
  moving?: Map<string, { x: number; y: number }>,
  prevGeometry?: SldGeometry,
): SldGeometry {
  const { grid: shown, blocks } = overviewGrid(grid);
  const { nodes } = gridToFlow(shown);

  const boxes: BoxNode[] = nodes.map((node) => {
    const pos = moving?.get(node.id) ?? node.position;
    const block = blocks.get(node.id);
    const w = block ? block.width : (node.width ?? 116);
    const h = block ? BLOCK_H : (node.height ?? 86);
    return {
      id: node.id,
      kind: node.data.elementKind,
      x: pos.x,
      y: pos.y,
      w,
      h,
      dot: node.data.subtype === "node",
      fixed: !!block,
    };
  });

  return routeOverview(grid, shown, blocks, boxes, moving, prevGeometry);
}

/** Distinct voltage levels of a substation, highest first, formatted like `"11 / 0.4 kV"`. */
export function voltagesOf(grid: Grid, substation: Substation): string {
  const busById = new Map((grid.buses ?? []).map((b) => [b.id, b]));
  const ownerMap = substationOfBusMap(grid);
  const levels = new Set<number>();
  for (const busId of substation.buses ?? []) {
    const owner = ownerMap.get(busId);
    if (owner && owner.id !== substation.id) continue;
    const bus = busById.get(busId);
    if (bus && Number.isFinite(bus.vn_kv)) levels.add(bus.vn_kv);
  }
  if (!levels.size) return "";
  const sorted = [...levels].sort((a, b) => b - a);
  return `${sorted.map((kv) => String(+kv.toFixed(3))).join(" / ")} kV`;
}

function formatProblemText(name: string, quantity: string, value: string): string {
  if (quantity === "no supply") return `No supply: ${name}`;
  if (
    quantity === "loading" ||
    quantity === "voltage" ||
    quantity === "reactive power" ||
    quantity === "arc energy" ||
    quantity === "other"
  ) {
    return value ? `${name} ${value}` : name;
  }
  if ((quantity === "breaking capacity" || quantity === "making capacity") && value.endsWith("%")) {
    return `${name} ${value} of ${quantity}`;
  }
  return value ? `${name} ${quantity} ${value}` : `${name} ${quantity}`;
}

function makeProblem(
  kind: "critical" | "warning",
  name: string,
  quantity: string,
  value: string,
  elementId: string,
  excess: number,
): SubstationProblem {
  return {
    kind,
    name,
    quantity,
    value,
    text: formatProblemText(name, quantity, value),
    elementId,
    excess,
  };
}

function finalizeProblems(problems: SubstationProblem[], unchecked: number, okText = "Within limits"): SubstationStatus {
  if (problems.length > 0) {
    problems.sort((a, b) => {
      if (a.kind !== b.kind) return a.kind === "critical" ? -1 : 1;
      if (a.excess !== b.excess) return b.excess - a.excess;
      return a.elementId.localeCompare(b.elementId) || a.quantity.localeCompare(b.quantity);
    });
    const worst = problems[0];
    return { kind: worst.kind, text: worst.text, elementId: worst.elementId, unchecked, problems };
  }
  if (unchecked > 0) {
    return { kind: "unchecked", text: `${unchecked} not checked`, unchecked, problems: [] };
  }
  return { kind: "ok", text: okText, unchecked: 0, problems: [] };
}

function violationParts(v: Violation): { quantity: string; value: string } {
  if (v.rule === "load_flow.bus_voltage_pu") return { quantity: "voltage", value: `${fixed(v.value, 3)} pu` };
  if (v.rule === "load_flow.thermal_loading_percent") return { quantity: "loading", value: `${fixed(v.value, 0)} %` };
  if (v.rule === "load_flow.voltage_drop_percent") return { quantity: "voltage drop", value: `${fixed(v.value, 1)} %` };
  if (v.rule === "load_flow.breaker_loading_percent") return { quantity: "breaker current", value: `${fixed(v.value, 0)} %` };
  if (v.rule === "load_flow.generator_q_limit") return { quantity: "reactive power", value: `${fixed(v.value, 2)} Mvar` };
  if (v.rule === "short_circuit.breaker_duty") {
    if (Number.isFinite(v.value) && Number.isFinite(v.limit) && v.limit > 0) {
      return { quantity: "breaking capacity", value: `${fixed((v.value / v.limit) * 100, 0)} %` };
    }
    return { quantity: "breaking capacity", value: `${fixed(v.value, 1)} kA` };
  }
  if (v.rule === "short_circuit.peak_making") {
    if (Number.isFinite(v.value) && Number.isFinite(v.limit) && v.limit > 0) {
      return { quantity: "making capacity", value: `${fixed((v.value / v.limit) * 100, 0)} %` };
    }
    return { quantity: "making capacity", value: `${fixed(v.value, 1)} kA` };
  }
  if (v.rule.endsWith("_pu")) return { quantity: "voltage", value: `${fixed(v.value, 3)} pu` };
  if (v.rule.endsWith("_percent")) return { quantity: "other", value: `${fixed(v.value, 0)} %` };
  if (v.rule.startsWith("short_circuit.") || v.rule.endsWith("_ka")) return { quantity: "other", value: `${fixed(v.value, 1)} kA` };
  if (v.rule.endsWith("_kv")) return { quantity: "other", value: `${fixed(v.value, 2)} kV` };
  if (v.rule.endsWith("_mw")) return { quantity: "other", value: `${fixed(v.value, 2)} MW` };
  if (v.rule.endsWith("_mvar")) return { quantity: "reactive power", value: `${fixed(v.value, 2)} Mvar` };
  if (v.rule.endsWith("_a")) return { quantity: "breaker current", value: `${fixed(v.value, 0)} A` };
  return { quantity: "other", value: fixed(v.value, 2) };
}

function violationExcess(v: Violation): number {
  if (!Number.isFinite(v.value) || !Number.isFinite(v.limit)) return 0;
  if (v.rule === "load_flow.bus_voltage_pu") return Math.abs(v.value - v.limit);
  if (v.rule.includes("percent")) return Math.abs(v.value - v.limit) / 100;
  return Math.abs(v.value - v.limit) / Math.max(Math.abs(v.limit), 1e-6);
}

function scOkText(fault: string | null | undefined): string {
  if (!fault || fault === "3ph") return "Within limits";
  if (fault === "1ph") return "Within limits (1-phase fault)";
  if (fault === "2ph") return "Within limits (2-phase fault)";
  return `Within limits (${fault})`;
}

const isProtectiveSwitch = (sw: Switch) => !sw.kind || sw.kind === "CB" || sw.kind === "FUSE";

/** Evaluate status of every block (substation or ungrouped) in O(B + E) time. */
export function allSubstationStatuses(
  grid: Grid,
  overlays: Overlays,
  mode: Mode,
  extraBlocks?: Iterable<Substation>,
): Map<string, SubstationStatus> {
  const result = new Map<string, SubstationStatus>();
  const subs = extraBlocks ? [...extraBlocks] : (grid.substations ?? []);
  if (!subs.length) return result;

  const busById = new Map((grid.buses ?? []).map((b) => [b.id, b]));
  const busLive = (busId: string): boolean => {
    const b = busById.get(busId);
    return !!b && live(b);
  };
  const studyMode: "lf" | "sc" | "arc" = mode === "sc" ? "sc" : mode === "arc" ? "arc" : "lf";
  const overlay =
    studyMode === "sc"
      ? overlays.short_circuit
      : studyMode === "arc"
        ? overlays.arc_flash
        : overlays.load_flow;
  const key = studyMode === "arc" ? arcFlashKey(grid) : modelKey(grid);
  const stale = !!overlay && overlay.key !== key;

  // Index block memberships once (real substations first when `extraBlocks` puts them before ungrouped blocks).
  const subBusSets = new Map<string, Set<string>>();
  const subForBus = new Map<string, string>();
  const sortedSubs = [...subs].sort((a, b) => {
    const au = (a as OverviewBlock).ungrouped ? 1 : 0;
    const bu = (b as OverviewBlock).ungrouped ? 1 : 0;
    return au - bu;
  });
  for (const sub of sortedSubs) {
    const set = new Set<string>();
    for (const id of sub.buses ?? []) {
      if (busById.has(id) && !subForBus.has(id)) {
        set.add(id);
        subForBus.set(id, sub.id);
      }
    }
    subBusSets.set(sub.id, set);
  }

  // Group branches and switches by substation (an element connecting two substations counts for both).
  const addForBuses = <T>(target: Map<string, T[]>, subIds: Iterable<string>, item: T) => {
    for (const subId of subIds) {
      let list = target.get(subId);
      if (!list) target.set(subId, (list = []));
      list.push(item);
    }
  };
  const touchingSubs = (busIds: string[]): Set<string> => {
    const out = new Set<string>();
    for (const b of busIds) {
      const s = subForBus.get(b);
      if (s) out.add(s);
    }
    return out;
  };

  const linesBySub = new Map<string, NonNullable<Grid["lines"]>>();
  const trafosBySub = new Map<string, NonNullable<Grid["transformers"]>>();
  const trafos3wBySub = new Map<string, NonNullable<Grid["transformers3w"]>>();
  const switchesBySub = new Map<string, NonNullable<Grid["switches"]>>();
  const openSwitchTerminals = new Set<string>();

  let scEnergizedBuses: Set<string> | null = null;
  if (studyMode === "lf") {
    for (const ln of grid.lines ?? []) {
      if (live(ln)) addForBuses(linesBySub, touchingSubs([ln.from_bus, ln.to_bus]), ln);
    }
    for (const tr of grid.transformers ?? []) {
      if (live(tr)) addForBuses(trafosBySub, touchingSubs([tr.hv_bus, tr.lv_bus]), tr);
    }
    for (const t3 of grid.transformers3w ?? []) {
      if (live(t3)) addForBuses(trafos3wBySub, touchingSubs([t3.hv_bus, t3.mv_bus, t3.lv_bus]), t3);
    }
    for (const sw of grid.switches ?? []) {
      if (live(sw) && sw.closed === false && sw.element_type !== "bus") {
        openSwitchTerminals.add(`${sw.element_type}:${sw.element}:${sw.bus}`);
      }
    }
  } else if (studyMode === "sc") {
    for (const sw of grid.switches ?? []) {
      if (!live(sw) || !isProtectiveSwitch(sw)) continue;
      const buses = sw.element_type === "bus" ? [sw.bus, sw.element] : [sw.bus];
      addForBuses(switchesBySub, touchingSubs(buses), sw);
    }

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
    const scAdj = new Map<string, string[]>();
    const connectSc = (a: string, b: string) => {
      if (!busLive(a) || !busLive(b) || a === b) return;
      let la = scAdj.get(a);
      if (!la) scAdj.set(a, (la = []));
      la.push(b);
      let lb = scAdj.get(b);
      if (!lb) scAdj.set(b, (lb = []));
      lb.push(a);
    };
    for (const ln of grid.lines ?? []) {
      if (live(ln) && !openLine.has(ln.id)) connectSc(ln.from_bus, ln.to_bus);
    }
    for (const tr of grid.transformers ?? []) {
      if (live(tr) && !openTrafo.has(tr.id)) connectSc(tr.hv_bus, tr.lv_bus);
    }
    for (const t3 of grid.transformers3w ?? []) {
      if (!live(t3)) continue;
      const blocked = openTrafo3w.get(t3.id);
      const closed = [t3.hv_bus, t3.mv_bus, t3.lv_bus].filter((b) => !blocked?.has(b));
      for (let i = 0; i < closed.length; i += 1) {
        for (let j = i + 1; j < closed.length; j += 1) connectSc(closed[i], closed[j]);
      }
    }
    for (const sw of grid.switches ?? []) {
      if (sw.element_type === "bus" && sw.closed !== false && live(sw)) connectSc(sw.bus, sw.element);
    }

    scEnergizedBuses = new Set<string>();
    const scQueue: string[] = [];
    const seedSc = (busId: string) => {
      if (busLive(busId) && !scEnergizedBuses!.has(busId)) {
        scEnergizedBuses!.add(busId);
        scQueue.push(busId);
      }
    };
    for (const list of [grid.external_grids, grid.generators, grid.static_generators, grid.motors, grid.storages]) {
      for (const src of list ?? []) {
        if (live(src)) seedSc(src.bus);
      }
    }
    for (let i = 0; i < scQueue.length; i += 1) {
      for (const nxt of scAdj.get(scQueue[i]) ?? []) {
        if (!scEnergizedBuses.has(nxt)) {
          scEnergizedBuses.add(nxt);
          scQueue.push(nxt);
        }
      }
    }
  }

  // Index element names and touching busbars for merging overlay violations (LF and SC).
  const violationsBySub = new Map<string, Array<{ problem: SubstationProblem }>>();
  if ((studyMode === "lf" || studyMode === "sc") && overlay && !stale) {
    const studyViolations = (overlay.data as { violations?: Violation[] }).violations ?? [];
    if (studyViolations.length > 0) {
      const elementName = new Map<string, string>();
      const elementBuses = new Map<string, string[]>();
      const switchById = new Map((grid.switches ?? []).map((s) => [s.id, s]));
      const lineById = new Map((grid.lines ?? []).map((l) => [l.id, l]));
      const trafoById = new Map((grid.transformers ?? []).map((t) => [t.id, t]));
      const trafo3wById = new Map((grid.transformers3w ?? []).map((t) => [t.id, t]));

      for (const b of grid.buses ?? []) {
        elementName.set(b.id, b.name || b.id);
        elementBuses.set(b.id, [b.id]);
      }
      for (const list of [
        grid.external_grids,
        grid.loads,
        grid.motors,
        grid.static_generators,
        grid.generators,
        grid.storages,
        grid.shunts,
        grid.earthing_grids,
      ]) {
        for (const el of list ?? []) {
          elementName.set(el.id, el.name || el.id);
          elementBuses.set(el.id, [el.bus]);
        }
      }
      for (const ln of grid.lines ?? []) {
        elementName.set(ln.id, ln.name || ln.id);
        elementBuses.set(ln.id, [ln.from_bus, ln.to_bus]);
      }
      for (const tr of grid.transformers ?? []) {
        elementName.set(tr.id, tr.name || tr.id);
        elementBuses.set(tr.id, [tr.hv_bus, tr.lv_bus]);
      }
      for (const t3 of grid.transformers3w ?? []) {
        elementName.set(t3.id, t3.name || t3.id);
        elementBuses.set(t3.id, [t3.hv_bus, t3.mv_bus, t3.lv_bus]);
      }
      for (const sw of grid.switches ?? []) {
        elementName.set(sw.id, sw.name || sw.id);
        if (sw.element_type === "bus") {
          elementBuses.set(sw.id, [sw.bus, sw.element]);
        } else if (studyMode === "sc") {
          elementBuses.set(sw.id, [sw.bus]);
        } else if (sw.element_type === "line") {
          const ln = lineById.get(sw.element);
          elementBuses.set(sw.id, ln ? [sw.bus, ln.from_bus, ln.to_bus] : [sw.bus]);
        } else if (sw.element_type === "transformer") {
          const tr = trafoById.get(sw.element);
          elementBuses.set(sw.id, tr ? [sw.bus, tr.hv_bus, tr.lv_bus] : [sw.bus]);
        } else if (sw.element_type === "transformer3w") {
          const t3 = trafo3wById.get(sw.element);
          elementBuses.set(sw.id, t3 ? [sw.bus, t3.hv_bus, t3.mv_bus, t3.lv_bus] : [sw.bus]);
        }
      }

      for (const v of studyViolations) {
        if (!v.element || (v.severity !== "critical" && v.severity !== "warning")) continue;
        if (studyMode === "sc") {
          const sw = switchById.get(v.element);
          if (sw && !isProtectiveSwitch(sw)) continue;
        }
        const buses = elementBuses.get(v.element);
        if (!buses?.length) continue;
        const subsHit = touchingSubs(buses);
        if (!subsHit.size) continue;
        const { quantity, value } = violationParts(v);
        const problem = makeProblem(
          v.severity,
          elementName.get(v.element) ?? v.element,
          quantity,
          value,
          v.element,
          violationExcess(v),
        );
        for (const subId of subsHit) {
          let list = violationsBySub.get(subId);
          if (!list) violationsBySub.set(subId, (list = []));
          list.push({ problem });
        }
      }
    }
  }

  const arcMap =
    studyMode === "arc" && overlay && !stale
      ? new Map((overlays.arc_flash?.data ?? []).map((row) => [row.bus_id, row]))
      : null;

  for (const sub of sortedSubs) {
    const busSet = subBusSets.get(sub.id)!;
    if (busSet.size === 0) {
      result.set(sub.id, { kind: "off", text: "No busbars", unchecked: 0, problems: [] });
      continue;
    }
    const liveBuses = [...busSet].map((id) => busById.get(id)!).filter((b) => live(b));
    if (liveBuses.length === 0) {
      result.set(sub.id, { kind: "off", text: "Out of service", unchecked: 0, problems: [] });
      continue;
    }
    if (!overlay) {
      result.set(sub.id, { kind: "unchecked", text: "Not checked", unchecked: 0, problems: [] });
      continue;
    }
    if (stale) {
      result.set(sub.id, { kind: "stale", text: "Results out of date", unchecked: 0, problems: [] });
      continue;
    }
    if (studyMode !== "arc" && (overlay.data as { converged?: boolean }).converged === false) {
      const msg = (overlay.data as { messages?: string[] }).messages?.filter(Boolean).join(" ").trim();
      result.set(sub.id, {
        kind: "unchecked",
        text: studyMode === "sc" ? "Study not completed" : "Did not converge",
        ...(msg ? { tooltip: msg } : {}),
        unchecked: 0,
        problems: [],
      });
      continue;
    }

    const problems: SubstationProblem[] = [];
    const byElementQty = new Map<string, number>();
    const pushProblem = (p: SubstationProblem) => {
      const k = `${p.elementId}::${p.quantity}`;
      const idx = byElementQty.get(k);
      if (idx === undefined) {
        byElementQty.set(k, problems.length);
        problems.push(p);
        return;
      }
      const prev = problems[idx];
      const pPct = p.value.endsWith("%");
      const prevPct = prev.value.endsWith("%");
      if (pPct !== prevPct) {
        if (pPct) problems[idx] = p;
        return;
      }
      const rank = (kind: "critical" | "warning") => (kind === "critical" ? 2 : 1);
      if (rank(p.kind) > rank(prev.kind) || (rank(p.kind) === rank(prev.kind) && p.excess > prev.excess + 1e-6)) {
        problems[idx] = p;
      }
    };
    let unchecked = 0;

    if (studyMode === "lf") {
      const lf = overlays.load_flow!.data;
      const busHasVoltage = (busId: string): boolean => {
        if (!busLive(busId)) return false;
        const vm = lf.buses?.[busId]?.vm_pu;
        return vm != null && Number.isFinite(vm) && vm !== 0;
      };
      const isDeenergised = (elementType: string, elementId: string, busIds: string[]): boolean =>
        busIds.some((b) => !busLive(b)) ||
        busIds.every((b) => openSwitchTerminals.has(`${elementType}:${elementId}:${b}`) || !busHasVoltage(b));

      for (const bus of liveBuses) {
        const vm = lf.buses?.[bus.id]?.vm_pu;
        const name = bus.name || bus.id;
        if (vm == null || !Number.isFinite(vm) || vm === 0) {
          pushProblem(makeProblem("critical", name, "no supply", "", bus.id, Number.POSITIVE_INFINITY));
          continue;
        }
        const tone = voltageTone(vm);
        if (tone === "critical" || tone === "warning") {
          const limit = tone === "critical" ? (vm < 0.93 ? 0.93 : 1.07) : (vm < 0.95 ? 0.95 : 1.05);
          const excess = Math.abs(vm - limit);
          pushProblem(makeProblem(tone, name, "voltage", `${fixed(vm, 3)} pu`, bus.id, excess));
        }
      }
      for (const ln of linesBySub.get(sub.id) ?? []) {
        const loading = lf.lines?.[ln.id]?.loading_percent;
        if (loading == null || !Number.isFinite(loading)) {
          if (!isDeenergised("line", ln.id, [ln.from_bus, ln.to_bus])) unchecked += 1;
          continue;
        }
        const tone = loadingTone(loading);
        if (tone === "critical" || tone === "warning") {
          const limit = tone === "critical" ? 100 : 80;
          pushProblem(makeProblem(tone, ln.name || ln.id, "loading", `${fixed(loading, 0)} %`, ln.id, (loading - limit) / 100));
        }
      }
      for (const tr of trafosBySub.get(sub.id) ?? []) {
        const loading = lf.transformers?.[tr.id]?.loading_percent;
        if (loading == null || !Number.isFinite(loading)) {
          if (!isDeenergised("transformer", tr.id, [tr.hv_bus, tr.lv_bus])) unchecked += 1;
          continue;
        }
        const tone = loadingTone(loading);
        if (tone === "critical" || tone === "warning") {
          const limit = tone === "critical" ? 100 : 80;
          pushProblem(makeProblem(tone, tr.name || tr.id, "loading", `${fixed(loading, 0)} %`, tr.id, (loading - limit) / 100));
        }
      }
      for (const t3 of trafos3wBySub.get(sub.id) ?? []) {
        const loading = lf.transformers3w?.[t3.id]?.loading_percent;
        if (loading == null || !Number.isFinite(loading)) {
          if (!isDeenergised("transformer3w", t3.id, [t3.hv_bus, t3.mv_bus, t3.lv_bus])) unchecked += 1;
          continue;
        }
        const tone = loadingTone(loading);
        if (tone === "critical" || tone === "warning") {
          const limit = tone === "critical" ? 100 : 80;
          pushProblem(makeProblem(tone, t3.name || t3.id, "loading", `${fixed(loading, 0)} %`, t3.id, (loading - limit) / 100));
        }
      }
      for (const { problem } of violationsBySub.get(sub.id) ?? []) {
        pushProblem(problem);
      }
      result.set(sub.id, finalizeProblems(problems, unchecked));
    } else if (studyMode === "sc") {
      const scData = overlays.short_circuit!.data;
      const sc = scData.short_circuit;
      const breakers = switchesBySub.get(sub.id) ?? [];
      let activeBreakers = 0;
      for (const sw of breakers) {
        const ends = sw.element_type === "bus" ? [sw.bus, sw.element].filter(busLive) : busLive(sw.bus) ? [sw.bus] : [];
        if (!ends.length) continue;
        const activeEnds = ends.filter((end) => {
          const f = sc?.[end];
          const hasFault = f?.ikss_ka != null && Number.isFinite(f.ikss_ka);
          return scEnergizedBuses!.has(end) || (hasFault && f!.ikss_ka !== 0);
        });
        if (!activeEnds.length) continue;
        activeBreakers += 1;
        const endFaults: Record<string, NonNullable<typeof sc>[string]> = {};
        for (const end of activeEnds) {
          if (sc?.[end]) endFaults[end] = sc[end];
        }
        const worstFault = sw.element_type === "bus"
          ? switchFault({ ...sw, bus: activeEnds[0], element: activeEnds[1] ?? activeEnds[0] }, endFaults)
          : sc?.[activeEnds[0]];
        const duty = breakerDuty(sw, worstFault);
        if (!duty) {
          unchecked += 1;
          continue;
        }
        if (duty.makingUnchecked) unchecked += 1;
        if (duty.tone === "critical" || duty.tone === "warning") {
          const limit = duty.tone === "critical" ? 100 : 80;
          const qty = duty.limitedByMaking ? "making capacity" : "breaking capacity";
          pushProblem(makeProblem(duty.tone, sw.name || sw.id, qty, `${fixed(duty.used, 0)} %`, sw.id, (duty.used - limit) / 100));
        }
      }
      for (const { problem } of violationsBySub.get(sub.id) ?? []) {
        pushProblem(problem);
      }
      if (activeBreakers === 0 && problems.length === 0) {
        result.set(sub.id, { kind: "unchecked", text: "No breakers to check", unchecked: 0, problems: [] });
        continue;
      }
      if (problems.length === 0 && unchecked === 0 && scData.case === "min") {
        result.set(sub.id, { kind: "unchecked", text: "Minimum fault level only", unchecked: 0, problems: [] });
        continue;
      }
      result.set(sub.id, finalizeProblems(problems, unchecked, scOkText(scData.fault)));
    } else {
      for (const bus of liveBuses) {
        const energy = arcMap?.get(bus.id)?.incident_energy_cal_cm2;
        if (energy == null || !Number.isFinite(energy)) {
          unchecked += 1;
          continue;
        }
        const tone = arcTone(energy);
        if (tone === "critical" || tone === "warning") {
          const limit = tone === "critical" ? 40 : 8;
          pushProblem(makeProblem(tone, bus.name || bus.id, "arc energy", `${fixed(energy, 1)} cal/cm²`, bus.id, (energy - limit) / limit));
        }
      }
      result.set(sub.id, finalizeProblems(problems, unchecked));
    }
  }

  return result;
}

/** Evaluate status of a single substation. */
export function substationStatus(grid: Grid, overlays: Overlays, mode: Mode, substation: Substation): SubstationStatus {
  const existing = (grid.substations ?? []).some((s) => s.id === substation.id);
  const targetGrid = existing ? grid : { ...grid, substations: [...(grid.substations ?? []), substation] };
  return allSubstationStatuses(targetGrid, overlays, mode).get(substation.id) ?? {
    kind: "off",
    text: "No busbars",
    unchecked: 0,
    problems: [],
  };
}

/** Distinct `bus.zone` values with count of free busbars (not already in any substation). */
export function areasOf(grid: Grid): Array<{ zone: string; count: number; busbars: number; connectionPoints: number }> {
  const claimed = substationOfBusMap(grid);
  const counts = new Map<string, { count: number; busbars: number; connectionPoints: number }>();
  for (const bus of grid.buses ?? []) {
    if (claimed.has(bus.id)) continue;
    const zone = typeof bus.zone === "string" ? bus.zone.trim() : "";
    if (!zone) continue;
    const count = counts.get(zone) ?? { count: 0, busbars: 0, connectionPoints: 0 };
    count.count += 1;
    if (bus.kind === "node") count.connectionPoints += 1;
    else count.busbars += 1;
    counts.set(zone, count);
  }
  return [...counts.entries()].map(([zone, count]) => ({ zone, ...count }));
}

function normalizeBusIds(grid: Grid, buses: string[]): string[] {
  const valid = new Set((grid.buses ?? []).map((b) => b.id));
  const seen = new Set<string>();
  const out: string[] = [];
  for (const id of buses) {
    if (valid.has(id) && !seen.has(id)) {
      seen.add(id);
      out.push(id);
    }
  }
  return out;
}

/** Create a substation with `buses`. Moves a busbar from another substation only if explicitly passed in `buses`. */
export function createSubstation(grid: Grid, name: string, buses: string[]): { grid: Grid; id: string } {
  const id = nextSubstationId(grid);
  const finalName = uniqueSubstationName(grid, name);
  const picked = normalizeBusIds(grid, buses);
  const pickedSet = new Set(picked);

  const existing = (grid.substations ?? []).map((sub) => {
    const kept = (sub.buses ?? []).filter((b) => !pickedSet.has(b));
    return kept.length === (sub.buses ?? []).length ? sub : { ...sub, buses: kept };
  });

  const sub: Substation = { id, name: finalName, buses: picked };
  return {
    grid: {
      ...grid,
      schema_version: "1.2",
      substations: [...existing, sub],
    },
    id,
  };
}

/** Create one substation per chosen `bus.zone` value, taking only free busbars. */
export function createFromAreas(grid: Grid, zones: string[]): Grid {
  if (!zones.length) return grid;
  const wanted = new Set(zones.map((z) => z.trim()).filter(Boolean));
  if (!wanted.size) return grid;

  const claimed = substationOfBusMap(grid);
  const byZone = new Map<string, string[]>();
  for (const bus of grid.buses ?? []) {
    if (claimed.has(bus.id)) continue;
    const zone = typeof bus.zone === "string" ? bus.zone.trim() : "";
    if (!zone || !wanted.has(zone)) continue;
    let list = byZone.get(zone);
    if (!list) byZone.set(zone, (list = []));
    list.push(bus.id);
  }
  if (!byZone.size) return grid;

  const takenIds = allTakenIds(grid);
  const extraNames = new Set<string>();
  const added: Substation[] = [];
  let seq = 1;

  for (const [zone, busIds] of byZone) {
    while (takenIds.has(`sub-${seq}`)) seq += 1;
    const id = `sub-${seq}`;
    takenIds.add(id);
    const name = uniqueSubstationName(grid, zone, undefined, extraNames);
    extraNames.add(name);
    added.push({ id, name, buses: busIds });
  }

  return {
    ...grid,
    schema_version: "1.2",
    substations: [...(grid.substations ?? []), ...added],
  };
}

/** Rename a substation, keeping names unique. Returns exact same `grid` if unchanged. */
export function renameSubstation(grid: Grid, id: string, name: string): Grid {
  const sub = grid.substations?.find((s) => s.id === id);
  const trimmed = name.trim();
  if (!sub || !trimmed) return grid;
  const finalName = uniqueSubstationName(grid, trimmed, id);
  if (finalName === sub.name) return grid;
  return {
    ...grid,
    substations: (grid.substations ?? []).map((s) => (s.id === id ? { ...s, name: finalName } : s)),
  };
}

/** Replace the busbars of substation `id`, removing them from any other substation. */
export function setSubstationBuses(grid: Grid, id: string, buses: string[]): Grid {
  const sub = grid.substations?.find((s) => s.id === id);
  if (!sub) return grid;
  const picked = normalizeBusIds(grid, buses);
  const pickedSet = new Set(picked);

  const cur = sub.buses ?? [];
  const curSet = new Set(cur);
  const sameOwn = cur.length === picked.length && curSet.size === pickedSet.size && picked.every((b) => curSet.has(b));
  const othersHave = (grid.substations ?? []).some((s) => s.id !== id && (s.buses ?? []).some((b) => pickedSet.has(b)));
  if (sameOwn && !othersHave) return grid;

  return {
    ...grid,
    substations: (grid.substations ?? []).map((s) => {
      if (s.id === id) return { ...s, buses: picked };
      const kept = (s.buses ?? []).filter((b) => !pickedSet.has(b));
      return kept.length === (s.buses ?? []).length ? s : { ...s, buses: kept };
    }),
  };
}

/** Remove a substation grouping; equipment and its diagram stay in the network. */
export function removeSubstation(grid: Grid, id: string): Grid {
  if (!(grid.substations ?? []).some((s) => s.id === id)) return grid;
  return {
    ...grid,
    substations: (grid.substations ?? []).filter((s) => s.id !== id),
  };
}

/** Store a substation block's overview position. */
export function moveSubstation(grid: Grid, id: string, position: { x: number; y: number }): Grid {
  const sub = grid.substations?.find((s) => s.id === id);
  if (!sub) return grid;
  if (sub.layout?.x === position.x && sub.layout?.y === position.y) return grid;
  return {
    ...grid,
    substations: (grid.substations ?? []).map((s) =>
      s.id === id ? { ...s, layout: { x: position.x, y: position.y } } : s,
    ),
  };
}

/** Clear all stored overview block positions so automatic arrangement takes over. */
export function clearOverviewLayout(grid: Grid): Grid {
  const subs = grid.substations;
  if (!subs?.some((s) => s.layout != null)) return grid;
  return {
    ...grid,
    substations: subs.map((s) => (s.layout != null ? { ...s, layout: null } : s)),
  };
}

/** Return the existing diagram for substation `id`, or create one showing its busbars and everything inside it. */
export function openSubstation(grid: Grid, id: string): { grid: Grid; diagramId: string | null } {
  const sub = grid.substations?.find((s) => s.id === id);
  if (!sub) return { grid, diagramId: null };

  if (sub.diagram_id && (grid.diagrams ?? []).some((d) => d.id === sub.diagram_id)) {
    return { grid, diagramId: sub.diagram_id };
  }

  const created = createDiagram(grid, sub.name, { kind: "empty" });
  const validBuses = normalizeBusIds(grid, sub.buses ?? []);
  let nextGrid = created.grid;
  if (validBuses.length > 0) {
    const mainPos = new Map(gridToFlow(grid).nodes.map((n) => [n.id, n.position] as const));
    nextGrid = addToDiagram(nextGrid, created.id, validBuses, true, mainPos);
  }
  nextGrid = {
    ...nextGrid,
    schema_version: "1.2",
    substations: (nextGrid.substations ?? []).map((s) =>
      s.id === id ? { ...s, diagram_id: created.id } : s,
    ),
  };
  return { grid: nextGrid, diagramId: created.id };
}

/** Drop deleted busbars, duplicate busbar claims (first substation wins), and dead diagram_id; keep empty substations. Returns same grid when unchanged. */
export function pruneSubstations(grid: Grid): Grid {
  const subs = grid.substations;
  if (!subs?.length) return grid;

  const busIds = new Set((grid.buses ?? []).map((b) => b.id));
  const diagramIds = new Set((grid.diagrams ?? []).map((d) => d.id));
  const seen = new Set<string>();
  let anyChanged = false;

  const nextSubs = subs.flatMap((sub) => {
    if (isUngroupedBlockId(sub.id)) {
      anyChanged = true;
      return [];
    }
    const prevBuses = sub.buses ?? [];
    const keptBuses = prevBuses.filter((b) => {
      if (!busIds.has(b) || seen.has(b)) return false;
      seen.add(b);
      return true;
    });
    const deadDiagram = !!sub.diagram_id && !diagramIds.has(sub.diagram_id);
    const busesChanged = keptBuses.length !== prevBuses.length;
    if (!busesChanged && !deadDiagram) return [sub];
    anyChanged = true;
    return [{
      ...sub,
      buses: keptBuses,
      ...(deadDiagram ? { diagram_id: null } : {}),
    }];
  });

  return anyChanged ? { ...grid, substations: nextSubs } : grid;
}
