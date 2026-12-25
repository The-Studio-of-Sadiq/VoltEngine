import { describe, expect, it } from "vitest";
import factory from "../../../../examples/factory_substation.volt.json";
import plant from "../../../../examples/industrial_plant.volt.json";
import overloaded from "../../../../examples/overloaded_feeder.volt.json";
import { gridToFlow, type Grid } from "./flow";
import type { GeoWire, Pt, SldGeometry } from "./sldGeometry";
import {
  BLOCK_H,
  areasOf,
  createFromAreas,
  createSubstation,
  moveSubstation,
  overviewGeometry,
  overviewGrid,
} from "./substations";

const plantGrid = plant as unknown as Grid;
const factoryGrid = factory as unknown as Grid;
const overloadedGrid = overloaded as unknown as Grid;

type Rect = { id: string; isBlock: boolean; x1: number; y1: number; x2: number; y2: number };

function wireEndpoints(shown: Grid, wire: GeoWire): [string, string] {
  if (wire.role === "line") {
    const ln = shown.lines!.find((l) => l.id === wire.elementId)!;
    return [ln.from_bus, ln.to_bus];
  }
  if (wire.role === "coupler") {
    const sw = shown.switches!.find((s) => s.id === wire.elementId)!;
    return [sw.bus, sw.element];
  }
  return [wire.bus, wire.elementId];
}

function collectObstacles(grid: Grid, moving?: Map<string, { x: number; y: number }>): {
  shown: Grid;
  rects: Rect[];
  rectById: Map<string, Rect>;
} {
  const { grid: shown, blocks } = overviewGrid(grid);
  const { nodes } = gridToFlow(shown);
  const rects: Rect[] = [];
  const rectById = new Map<string, Rect>();

  for (const node of nodes) {
    const pos = moving?.get(node.id) ?? node.position;
    const block = blocks.get(node.id);
    const w = block ? block.width : (node.width ?? 116);
    const h = block ? BLOCK_H : (node.height ?? 86);
    if (block) {
      const r: Rect = { id: node.id, isBlock: true, x1: pos.x, y1: pos.y, x2: pos.x + w, y2: pos.y + h };
      rects.push(r);
      rectById.set(r.id, r);
    } else {
      const cx = pos.x + w / 2;
      const r: Rect = {
        id: node.id,
        isBlock: false,
        x1: Math.min(pos.x, cx - 28),
        y1: pos.y,
        x2: Math.max(pos.x + w, cx + 170),
        y2: pos.y + h,
      };
      rects.push(r);
      rectById.set(r.id, r);
    }
  }
  return { shown, rects, rectById };
}

function segIntersectsRectStrict(a: Pt, b: Pt, r: Rect): boolean {
  const minX = Math.min(a[0], b[0]);
  const maxX = Math.max(a[0], b[0]);
  const minY = Math.min(a[1], b[1]);
  const maxY = Math.max(a[1], b[1]);
  if (Math.abs(a[1] - b[1]) < 0.5) {
    return a[1] >= r.y1 && a[1] <= r.y2 && maxX >= r.x1 && minX <= r.x2;
  }
  return a[0] >= r.x1 && a[0] <= r.x2 && maxY >= r.y1 && minY <= r.y2;
}

function segEntersBlockInterior(a: Pt, b: Pt, r: Rect): boolean {
  const minX = Math.min(a[0], b[0]);
  const maxX = Math.max(a[0], b[0]);
  const minY = Math.min(a[1], b[1]);
  const maxY = Math.max(a[1], b[1]);
  if (Math.abs(a[1] - b[1]) < 0.5) {
    return a[1] > r.y1 + 0.5 && a[1] < r.y2 - 0.5 && maxX > r.x1 + 0.5 && minX < r.x2 - 0.5;
  }
  return a[0] > r.x1 + 0.5 && a[0] < r.x2 - 0.5 && maxY > r.y1 + 0.5 && minY < r.y2 - 0.5;
}

function rectsOverlap(a: { x1: number; y1: number; x2: number; y2: number }, b: { x1: number; y1: number; x2: number; y2: number }): boolean {
  return !(a.x2 <= b.x1 || b.x2 <= a.x1 || a.y2 <= b.y1 || b.y2 <= a.y1);
}

function ptOnBlockEdge(pt: Pt, r: Rect): boolean {
  const onTopOrBot =
    (Math.abs(pt[1] - r.y1) < 0.5 || Math.abs(pt[1] - r.y2) < 0.5) &&
    pt[0] >= r.x1 + 11.5 &&
    pt[0] <= r.x2 - 11.5;
  const onLeftOrRight =
    (Math.abs(pt[0] - r.x1) < 0.5 || Math.abs(pt[0] - r.x2) < 0.5) &&
    pt[1] >= r.y1 + 11.5 &&
    pt[1] <= r.y2 - 11.5;
  return onTopOrBot || onLeftOrRight;
}

function assertCleanGeometry(
  grid: Grid,
  moving?: Map<string, { x: number; y: number }>,
  options: { checkPorts?: boolean; minWireSep?: number; precomputedGeo?: SldGeometry } = {},
): { geo: SldGeometry; rects: Rect[]; blockRects: Rect[] } {
  const { checkPorts = true, minWireSep = 6, precomputedGeo } = options;
  const geo = precomputedGeo ?? overviewGeometry(grid, moving);
  const { shown, rects, rectById } = collectObstacles(grid, moving);
  const blockRects = rects.filter((r) => r.isBlock);

  // 1. Every wire is orthogonal, avoids all non-endpoint obstacles, never enters block interiors, and ends on its own block edge.
  for (const wire of geo.wires) {
    expect(wire.points.length).toBeGreaterThanOrEqual(2);
    const [endA, endB] = wireEndpoints(shown, wire);
    const rectA = rectById.get(endA)!;
    const rectB = rectById.get(endB)!;
    if (rectA.isBlock) {
      expect(
        ptOnBlockEdge(wire.points[0], rectA),
        `wire ${wire.id} start [${wire.points[0]}] not on block ${endA} edge [${rectA.x1}..${rectA.x2}, ${rectA.y1}..${rectA.y2}]`,
      ).toBe(true);
    }
    if (rectB.isBlock) {
      const last = wire.points[wire.points.length - 1];
      expect(
        ptOnBlockEdge(last, rectB),
        `wire ${wire.id} end [${last}] not on block ${endB} edge [${rectB.x1}..${rectB.x2}, ${rectB.y1}..${rectB.y2}]`,
      ).toBe(true);
    }

    for (let i = 1; i < wire.points.length; i += 1) {
      const a = wire.points[i - 1];
      const b = wire.points[i];
      const isH = Math.abs(a[1] - b[1]) < 0.5;
      const isV = Math.abs(a[0] - b[0]) < 0.5;
      expect(isH || isV, `non-orthogonal segment on ${wire.id}`).toBe(true);

      for (const r of rects) {
        if (r.id === endA || r.id === endB) {
          if (r.isBlock && segEntersBlockInterior(a, b, r)) {
            expect.fail(`wire ${wire.id} enters interior of endpoint block ${r.id}`);
          }
          continue;
        }
        if (segIntersectsRectStrict(a, b, r)) {
          expect.fail(`wire ${wire.id} seg ${i} intersects obstacle ${r.id} (${r.x1},${r.y1},${r.x2},${r.y2})`);
        }
      }
    }
  }

  // 2. No two different wires share a collinear overlapping piece or run closer than minWireSep side by side.
  type Seg = { wireId: string; horiz: boolean; coord: number; lo: number; hi: number };
  const hSegs: Seg[] = [];
  const vSegs: Seg[] = [];
  for (const wire of geo.wires) {
    for (let i = 1; i < wire.points.length; i += 1) {
      const a = wire.points[i - 1];
      const b = wire.points[i];
      if (Math.abs(a[1] - b[1]) < 0.5) {
        hSegs.push({ wireId: wire.id, horiz: true, coord: a[1], lo: Math.min(a[0], b[0]), hi: Math.max(a[0], b[0]) });
      } else {
        vSegs.push({ wireId: wire.id, horiz: false, coord: a[0], lo: Math.min(a[1], b[1]), hi: Math.max(a[1], b[1]) });
      }
    }
  }
  for (const group of [hSegs, vSegs]) {
    group.sort((a, b) => a.coord - b.coord);
    for (let i = 0; i < group.length; i += 1) {
      const s1 = group[i];
      for (let j = i + 1; j < group.length; j += 1) {
        const s2 = group[j];
        const dist = s2.coord - s1.coord;
        if (dist >= minWireSep) break;
        if (s1.wireId === s2.wireId) continue;
        const overlap = Math.min(s1.hi, s2.hi) - Math.max(s1.lo, s2.lo);
        if (overlap > 0) {
          expect.fail(
            `parallel wire proximity (${dist}px < ${minWireSep}px) between ${s1.wireId} and ${s2.wireId} at ${s1.horiz ? "y" : "x"}=${s1.coord}`,
          );
        }
      }
    }
  }

  // 3. Port spacing on block top/bottom edges >= 16 px.
  if (checkPorts) {
    for (const br of blockRects) {
      const topPorts: number[] = [];
      const botPorts: number[] = [];
      for (const wire of geo.wires) {
        for (const pt of [wire.points[0], wire.points[wire.points.length - 1]]) {
          if (pt[0] >= br.x1 && pt[0] <= br.x2) {
            if (Math.abs(pt[1] - br.y1) < 0.5) topPorts.push(pt[0]);
            else if (Math.abs(pt[1] - br.y2) < 0.5) botPorts.push(pt[0]);
          }
        }
      }
      for (const list of [topPorts, botPorts]) {
        list.sort((a, b) => a - b);
        for (let k = 1; k < list.length; k += 1) {
          expect(list[k] - list[k - 1]).toBeGreaterThanOrEqual(16);
        }
      }
    }
  }

  // 4. Visible cable labels (170x46) never overlap any block, outside symbol, or other visible label.
  const labelBoxes: Array<{ id: string; x1: number; y1: number; x2: number; y2: number }> = [];
  for (const wire of geo.wires) {
    if (wire.role !== "line" || wire.hideLabel) continue;
    const box = {
      id: wire.id,
      x1: wire.label.x,
      y1: wire.label.y - 23,
      x2: wire.label.x + 170,
      y2: wire.label.y + 23,
    };
    for (const r of rects) {
      expect(rectsOverlap(box, r), `label of ${wire.id} overlaps ${r.id}`).toBe(false);
    }
    for (const prev of labelBoxes) {
      expect(rectsOverlap(box, prev), `label of ${wire.id} overlaps label of ${prev.id}`).toBe(false);
    }
    labelBoxes.push(box);
  }

  return { geo, rects, blockRects };
}

function groupEachBusAsSubstation(base: Grid): Grid {
  let g: Grid = { ...base, substations: [] };
  for (const bus of base.buses ?? []) {
    g = createSubstation(g, bus.name || bus.id, [bus.id]).grid;
  }
  return g;
}

function makeStarGrid(feeders: number): Grid {
  const buses = [
    { id: "b-main", name: "Main", vn_kv: 33 },
    ...Array.from({ length: feeders }, (_, i) => ({ id: `b-${i}`, name: `Sub ${i}`, vn_kv: 11 })),
  ];
  const lines = Array.from({ length: feeders }, (_, i) => ({
    id: `l-${i}`,
    name: `Feeder ${i}`,
    from_bus: "b-main",
    to_bus: `b-${i}`,
    length_km: 0.5,
    r_ohm_per_km: 0.1,
    x_ohm_per_km: 0.1,
    max_i_ka: 0.4,
  }));
  return {
    id: `star-${feeders}`,
    buses,
    external_grids: [{ id: "eg", bus: "b-main", vm_pu: 1 }],
    lines,
    substations: buses.map((b, i) => ({
      id: i === 0 ? "sub-main" : `sub-${i - 1}`,
      name: b.name,
      buses: [b.id],
    })),
  };
}

function makeMeshGrid(count: number, handPlacedOrder?: "grid" | "shuffled"): Grid {
  const cols = Math.ceil(Math.sqrt(count));
  const buses = Array.from({ length: count }, (_, i) => ({
    id: `b-${i}`,
    name: `Bus ${i}`,
    vn_kv: i === 0 ? 33 : 11,
  }));
  const lines: NonNullable<Grid["lines"]> = [];
  for (let i = 0; i < count; i += 1) {
    const r = Math.floor(i / cols);
    const c = i % cols;
    if (c + 1 < cols && i + 1 < count) {
      lines.push({
        id: `h-${i}`,
        name: `H${i}`,
        from_bus: `b-${i}`,
        to_bus: `b-${i + 1}`,
        length_km: 0.5,
        r_ohm_per_km: 0.1,
        x_ohm_per_km: 0.1,
        max_i_ka: 0.4,
      });
    }
    if (r + 1 < Math.ceil(count / cols) && i + cols < count) {
      lines.push({
        id: `v-${i}`,
        name: `V${i}`,
        from_bus: `b-${i}`,
        to_bus: `b-${i + cols}`,
        length_km: 0.5,
        r_ohm_per_km: 0.1,
        x_ohm_per_km: 0.1,
        max_i_ka: 0.4,
      });
    }
  }
  const indices = Array.from({ length: count }, (_, i) => i);
  if (handPlacedOrder === "shuffled") {
    // Deterministic Fisher-Yates shuffle
    let seed = 1337;
    for (let i = indices.length - 1; i > 0; i -= 1) {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      const j = seed % (i + 1);
      [indices[i], indices[j]] = [indices[j], indices[i]];
    }
  }
  const substations = buses.map((b, i) => {
    if (!handPlacedOrder) return { id: `sub-${i}`, name: `Sub ${i}`, buses: [b.id] };
    const slot = indices[i];
    const r = Math.floor(slot / cols);
    const c = slot % cols;
    return {
      id: `sub-${i}`,
      name: `Sub ${i}`,
      buses: [b.id],
      layout: { x: 100 + c * 360, y: 100 + r * 260 },
    };
  });
  return {
    id: `mesh-${count}-${handPlacedOrder ?? "auto"}`,
    buses,
    external_grids: [{ id: "eg", bus: "b-0", vm_pu: 1 }],
    lines,
    substations,
  };
}

describe("overview orthogonal routing (Item 19)", () => {
  it("routes industrial_plant (14 blocks) under 1700 px width with zero block/wire/label collisions", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const { geo, blockRects } = assertCleanGeometry(customPlant);

    expect(blockRects).toHaveLength(14);
    expect(geo.wires.length).toBeGreaterThanOrEqual(13);
    const minX = Math.min(...blockRects.map((b) => b.x1));
    const maxX = Math.max(...blockRects.map((b) => b.x2));
    expect(maxX - minX).toBeLessThan(1700);
    const visibleLabels = geo.wires.filter((w) => w.role === "line" && !w.hideLabel);
    expect(visibleLabels.length).toBeGreaterThanOrEqual(10);
  });

  it("shows breaker names only where they are free, and only open breakers on cables", () => {
    const grid = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const { wires } = overviewGeometry(grid);
    const { rects } = collectObstacles(grid);
    for (const wire of wires) {
      for (const sw of wire.switches) {
        if (wire.role === "line") expect(sw.closed).toBe(false);
        if (sw.hideLabel) continue;
        const box = sw.vertical
          ? { x1: sw.x + 21, x2: sw.x + 150, y1: sw.y - 19, y2: sw.y + 19 }
          : { x1: sw.x - 20, x2: sw.x + 110, y1: sw.y + 20, y2: sw.y + 52 };
        for (const r of rects.filter((item) => item.isBlock)) {
          expect(box.x1 < r.x2 && box.x2 > r.x1 && box.y1 < r.y2 && box.y2 > r.y1).toBe(false);
        }
      }
    }
    expect(wires.find((w) => w.role === "coupler")!.switches).toHaveLength(1);
  });

  it("routes factory_substation and overloaded_feeder grouped by one busbar each cleanly", () => {
    assertCleanGeometry(groupEachBusAsSubstation(factoryGrid));
    assertCleanGeometry(groupEachBusAsSubstation(overloadedGrid));
  });

  it("routes a meshed synthetic network with cycles, parallel cables, and same-row non-neighbour cables", () => {
    const mesh: Grid = {
      id: "mesh",
      buses: [
        { id: "b0", name: "Infeed", vn_kv: 33 },
        { id: "b1", name: "S1", vn_kv: 11 },
        { id: "b2", name: "S2", vn_kv: 11 },
        { id: "b3", name: "S3", vn_kv: 11 },
        { id: "b4", name: "S4", vn_kv: 11 },
        { id: "b5", name: "S5", vn_kv: 11 },
      ],
      external_grids: [{ id: "eg0", bus: "b0", vm_pu: 1 }],
      lines: [
        { id: "l01", name: "L01", from_bus: "b0", to_bus: "b1", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l02", name: "L02", from_bus: "b0", to_bus: "b2", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l03", name: "L03", from_bus: "b0", to_bus: "b3", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l12", name: "L12", from_bus: "b1", to_bus: "b2", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l13", name: "L13", from_bus: "b1", to_bus: "b3", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l24a", name: "L24a", from_bus: "b2", to_bus: "b4", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l24b", name: "L24b", from_bus: "b2", to_bus: "b4", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l45", name: "L45", from_bus: "b4", to_bus: "b5", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l35", name: "L35", from_bus: "b3", to_bus: "b5", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
      ],
      substations: [
        { id: "s0", name: "Sub 0", buses: ["b0"] },
        { id: "s1", name: "Sub 1", buses: ["b1"] },
        { id: "s2", name: "Sub 2", buses: ["b2"] },
        { id: "s3", name: "Sub 3", buses: ["b3"] },
        { id: "s4", name: "Sub 4", buses: ["b4"] },
        { id: "s5", name: "Sub 5", buses: ["b5"] },
      ],
    };
    const { geo } = assertCleanGeometry(mesh);
    expect(geo.wires).toHaveLength(9);
  });

  it("routes networks with ungrouped busbars and 3W transformers clear of 170 px equipment text", () => {
    const mixed: Grid = {
      id: "mixed-outside",
      buses: [
        { id: "b-hv", name: "HV", vn_kv: 33 },
        { id: "b-mv", name: "MV", vn_kv: 11 },
        { id: "b-out", name: "Outside LV Bus", vn_kv: 0.4 },
        { id: "b-sub2", name: "Sub 2", vn_kv: 0.4 },
      ],
      external_grids: [{ id: "eg-hv", name: "Grid", bus: "b-hv", vm_pu: 1 }],
      transformers3w: [
        {
          id: "t3",
          name: "T3W Main",
          hv_bus: "b-hv",
          mv_bus: "b-mv",
          lv_bus: "b-out",
          sn_hv_mva: 10,
          sn_mv_mva: 10,
          sn_lv_mva: 5,
          vn_hv_kv: 33,
          vn_mv_kv: 11,
          vn_lv_kv: 0.4,
          vk_hv_percent: 10,
          vk_mv_percent: 8,
          vk_lv_percent: 12,
          vkr_hv_percent: 0.5,
          vkr_mv_percent: 0.4,
          vkr_lv_percent: 0.6,
        },
      ],
      loads: [{ id: "ld-out", name: "Outside Load", bus: "b-out", p_mw: 0.5, q_mvar: 0.1 }],
      lines: [
        { id: "ln-1", name: "LV Feeder", from_bus: "b-out", to_bus: "b-sub2", length_km: 0.2, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "ln-2", name: "MV Bypass", from_bus: "b-mv", to_bus: "b-sub2", length_km: 0.3, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
      ],
      substations: [
        { id: "sub-1", name: "Primary Sub", buses: ["b-hv", "b-mv"] },
        { id: "sub-2", name: "Secondary Sub", buses: ["b-sub2"] },
      ],
    };
    const { geo } = assertCleanGeometry(mixed);
    expect(geo.wires.length).toBe(5);
  });

  it("101 property: routes industrial_plant cleanly with every single area left out in turn, and with only one area grouped in turn", () => {
    const allZones = areasOf(plantGrid).map((a) => a.zone);
    expect(allZones).toHaveLength(14);

    for (const omitted of allZones) {
      const partial = createFromAreas(plantGrid, allZones.filter((z) => z !== omitted));
      assertCleanGeometry(partial);
    }

    for (const single of allZones) {
      const partial = createFromAreas(plantGrid, [single]);
      assertCleanGeometry(partial);
    }
  });

  it("102 property: routes stars with 12, 30, 40, and 60 feeders with every end on its own block edge >= 16 px apart", () => {
    for (const count of [12, 30, 40, 60]) {
      const star = makeStarGrid(count);
      const { geo } = assertCleanGeometry(star);
      expect(geo.wires).toHaveLength(count);
    }
  });

  it("103: avoids crossing a block dropped 44 px below a 12-feeder star", () => {
    const star12 = makeStarGrid(12);
    const { grid: ov, blocks } = overviewGrid(star12);
    const mainBus = ov.buses!.find((b) => blocks.get(b.id)?.id === "sub-main")!;
    const moved = moveSubstation(star12, "sub-3", {
      x: Math.round(mainBus.layout!.x!),
      y: Math.round(mainBus.layout!.y! + BLOCK_H + 44),
    });
    const { geo } = assertCleanGeometry(moved);
    expect(geo.wires.every((w) => !w.crowded)).toBe(true);
  });

  it("103 property: drops each industrial_plant block at 5 clear positions with zero block crossings", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const { grid: ov, blocks } = overviewGrid(customPlant);
    const blockRects = ov.buses!
      .filter((b) => blocks.has(b.id))
      .map((b) => ({ id: blocks.get(b.id)!.id, x: b.layout!.x!, y: b.layout!.y!, w: b.layout!.width ?? 220, h: BLOCK_H }));
    const offsets = [
      [40, -110],
      [270, -40],
      [-260, 40],
      [0, 120],
      [180, 110],
    ] as const;

    for (const br of blockRects) {
      for (const [dx, dy] of offsets) {
        const candX = br.x + dx;
        const candY = br.y + dy;
        const tooClose = blockRects.some(
          (other) =>
            other.id !== br.id &&
            !(
              candX + br.w + 24 <= other.x ||
              other.x + other.w + 24 <= candX ||
              candY + br.h + 24 <= other.y ||
              other.y + other.h + 24 <= candY
            ),
        );
        if (tooClose) continue;
        const moved = moveSubstation(customPlant, br.id, { x: candX, y: candY });
        assertCleanGeometry(moved);
      }
    }
  });

  it("103 & 107: routes 40- and 200-block meshes (automatic, regular hand-placed, shuffled hand-placed) and fast drag steps", () => {
    const mesh40 = makeMeshGrid(40);
    assertCleanGeometry(mesh40);

    const mesh200Auto = makeMeshGrid(200);
    const tAuto0 = performance.now();
    const geoAuto = overviewGeometry(mesh200Auto);
    const tAuto = performance.now() - tAuto0;
    assertCleanGeometry(mesh200Auto, undefined, { precomputedGeo: geoAuto });
    expect(geoAuto.wires.length).toBeGreaterThan(300);

    const mesh200Grid = makeMeshGrid(200, "grid");
    const tGrid0 = performance.now();
    const geoGrid = overviewGeometry(mesh200Grid);
    const tGrid = performance.now() - tGrid0;
    assertCleanGeometry(mesh200Grid, undefined, { precomputedGeo: geoGrid });

    const mesh200Shuffled = makeMeshGrid(200, "shuffled");
    const tShuf0 = performance.now();
    const geoShuf = overviewGeometry(mesh200Shuffled);
    const tShuf = performance.now() - tShuf0;
    assertCleanGeometry(mesh200Shuffled, undefined, { precomputedGeo: geoShuf });

    // Live drag step on 200 blocks (re-routes only attached wires provisionally)
    const { grid: ov200, blocks: blocks200 } = overviewGrid(mesh200Auto);
    const dragEntry = [...blocks200.entries()][15];
    const dragBus = ov200.buses!.find((b) => b.id === dragEntry[0])!;
    const moving = new Map([[dragEntry[0], { x: (dragBus.layout?.x ?? 0) + 60, y: (dragBus.layout?.y ?? 0) + 40 }]]);
    const tDrag0 = performance.now();
    const dragGeo = overviewGeometry(mesh200Auto, moving, geoAuto);
    const tDrag = performance.now() - tDrag0;
    expect(dragGeo.wires).toHaveLength(geoAuto.wires.length);

    // Log real timings for reporting; assert 3x generous limits for slow CI machines
    console.info(
      `[overviewRouting timings] 200 auto: ${tAuto.toFixed(1)} ms, 200 grid: ${tGrid.toFixed(1)} ms, 200 shuffled: ${tShuf.toFixed(1)} ms, 200 drag step: ${tDrag.toFixed(2)} ms`,
    );
    expect(tAuto).toBeLessThan(450);
    expect(tGrid).toBeLessThan(900);
    expect(tShuf).toBeLessThan(900);
    expect(tDrag).toBeLessThan(48);
  }, 20_000);

  it("never drops coupler, transformer lead, or open cable breaker symbols across all single, pair, and all-but-one groupings of industrial_plant", () => {
    const allZones = areasOf(plantGrid).map((a) => a.zone);
    // Open one cable breaker (CB_SUB1_FDR) in addition to CB_COUP so open cable breakers are tested too
    const plantWithOpenCable: Grid = {
      ...plantGrid,
      switches: plantGrid.switches!.map((sw) => (sw.id === "CB_SUB1_FDR" ? { ...sw, closed: false } : sw)),
    };

    const groupings: string[][] = [];
    for (let i = 0; i < allZones.length; i += 1) {
      groupings.push([allZones[i]]);
      groupings.push(allZones.filter((_, idx) => idx !== i));
      for (let j = i + 1; j < allZones.length; j += 1) {
        groupings.push([allZones[i], allZones[j]]);
      }
    }

    for (const zones of groupings) {
      const grouped = createFromAreas(plantWithOpenCable, zones);
      const { grid: shown } = overviewGrid(grouped);
      const geo = overviewGeometry(grouped);
      const drawnLineIds = new Set((shown.lines ?? []).map((l) => l.id));
      const drawnTrafoIds = new Set((shown.transformers ?? []).map((t) => t.id));
      const drawnTrafo3wIds = new Set((shown.transformers3w ?? []).map((t) => t.id));
      const symbolCounts = new Map<string, number>();
      for (const wire of geo.wires) {
        for (const sw of wire.switches) {
          symbolCounts.set(sw.id, (symbolCounts.get(sw.id) ?? 0) + 1);
        }
      }

      for (const sw of shown.switches ?? []) {
        if (sw.element_type === "bus") {
          expect(symbolCounts.get(sw.id), `coupler ${sw.id} for zones [${zones.join(",")}]`).toBe(1);
        }
      }
      for (const sw of plantWithOpenCable.switches ?? []) {
        if (
          (sw.element_type === "transformer" && drawnTrafoIds.has(sw.element)) ||
          (sw.element_type === "transformer3w" && drawnTrafo3wIds.has(sw.element))
        ) {
          expect(symbolCounts.get(sw.id), `trafo switch ${sw.id} for zones [${zones.join(",")}]`).toBe(1);
        } else if (sw.element_type === "line" && drawnLineIds.has(sw.element)) {
          if (sw.closed === false) {
            expect(symbolCounts.get(sw.id), `open cable switch ${sw.id} for zones [${zones.join(",")}]`).toBe(1);
          } else {
            expect(symbolCounts.get(sw.id) ?? 0, `closed cable switch ${sw.id}`).toBe(0);
          }
        }
      }
    }
  });
});
