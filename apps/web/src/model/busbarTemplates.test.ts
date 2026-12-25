import { describe, expect, it } from "vitest";
import factorySubstation from "../../../../examples/factory_substation.volt.json";
import industrialPlant from "../../../../examples/industrial_plant.volt.json";
import overloadedFeeder from "../../../../examples/overloaded_feeder.volt.json";
import { annotate, breakerDuty, switchFault } from "./annotate";
import {
  arrangementGroups,
  buildArrangement,
  countArrangement,
  defaultArrangementPrefix,
  defaultArrangementVoltage,
  intermediateJointIds,
  arrangementNamePrefix,
  sortBusIdsBarFirst,
  type ArrangementOptions,
} from "./busbarTemplates";
import { addToDiagram, createDiagram, diagramView } from "./diagrams";
import { applyElkLayout, buildElkGraph, busWidths, elkLayoutPositions } from "./elkLayout";
import type { Grid } from "./flow";
import { modelKey } from "./modelKey";
import { freeArrangementOrigin, placeElement } from "./place";
import { buildSldSvg } from "./sldExport";
import { checkGeometry, emptyGrid, geom, sweepSizes } from "./busbarTemplates.testkit";
import { pathOf } from "./sldGeometry";
import { allSubstationStatuses, areasOf, createSubstation } from "./substations";
import { canApplySwitchCatalogue } from "./switch";
import { useEditor } from "../store";

describe("busbarTemplates model", () => {
  it("places an arrangement outside the drawing when no nearby clear spot exists", () => {
    const origin = { x: 120, y: 180 };
    const obstacle = { x1: -3000, y1: -3000, x2: 3000, y2: 3000 };
    const placed = freeArrangementOrigin(origin, { width: 2000, height: 1000 }, [obstacle]);
    expect(placed.x).toBe(120);
    expect(placed.y).toBeGreaterThan(obstacle.y2);
    expect(placed.x + 2000 <= obstacle.x1 || obstacle.x2 <= placed.x || placed.y + 1000 <= obstacle.y1 || obstacle.y2 <= placed.y).toBe(true);
  });

  it("builds single busbar with 1 or 2 sections, spread bays, default open section CB, and no invented ratings", () => {
    const res = buildArrangement(emptyGrid(), {
      kind: "single",
      name: "Alpha",
      vnKv: 11,
      count: 5,
      sections: 2,
      disconnectors: true,
    });
    const buses = res.grid.buses!;
    const switches = res.grid.switches!;
    const bars = buses.filter((b) => b.kind === "busbar");
    const nodes = buses.filter((b) => b.kind === "node");
    expect(bars).toHaveLength(2);
    expect(bars[0].name).toBe("Alpha Bar 1");
    expect(bars[1].name).toBe("Alpha Bar 2");
    expect(res.mainBusId).toBe(bars[0].id);
    // First section gets extra bay: 3 and 2.
    expect(switches.filter((s) => s.kind === "DS" && s.bus === bars[0].id)).toHaveLength(4); // 3 bays + 1 section DS
    expect(switches.filter((s) => s.kind === "DS" && s.bus === bars[1].id)).toHaveLength(2); // 2 bays (section DS2 ends on bar 2)
    const sectionCb = switches.find((s) => s.name === "Alpha Section CB")!;
    expect(sectionCb.closed).toBe(false);
    // Ratings stay empty by default.
    for (const sw of switches) {
      expect(sw.rated_current_a).toBeUndefined();
      expect(sw.rated_breaking_ka).toBeUndefined();
      expect(sw.rated_making_ka).toBeUndefined();
    }
    // Every node has width 20 and even snapped coordinates.
    for (const n of nodes) {
      expect(n.layout?.width).toBe(20);
      expect(n.layout!.x! % 2).toBe(0);
      expect(n.layout!.y! % 2).toBe(0);
    }
  });

  it("builds double busbar with alternating bar selectors, exactly one closed per bay, and coupler default closed", () => {
    const res = buildArrangement(emptyGrid(), {
      kind: "double",
      name: "Sub A",
      vnKv: 33,
      count: 4,
      disconnectors: true,
      ratedCurrentA: 1250,
      ratedBreakingKa: 31.5,
      ratedMakingKa: 78.75,
    });
    const coupler = res.grid.switches!.find((s) => s.name === "Sub A Coupler")!;
    expect(coupler.closed).toBe(true);
    expect(coupler.rated_current_a).toBe(1250);
    expect(coupler.rated_breaking_ka).toBe(31.5);
    expect(coupler.rated_making_ka).toBe(78.75);

    // Disconnectors get only the current rating.
    for (const ds of res.grid.switches!.filter((s) => s.kind === "DS")) {
      expect(ds.rated_current_a).toBe(1250);
      expect(ds.rated_breaking_ka).toBeUndefined();
      expect(ds.rated_making_ka).toBeUndefined();
    }

    // Exactly one selector DS closed per bay, alternating bar 1 / bar 2.
    for (let k = 1; k <= 4; k += 1) {
      const s1 = res.grid.switches!.find((s) => s.name === `Sub A DS ${k}.1`)!;
      const s2 = res.grid.switches!.find((s) => s.name === `Sub A DS ${k}.2`)!;
      expect(s1.closed !== s2.closed).toBe(true);
      expect(s1.closed).toBe(k % 2 === 1);
    }
  });

  it("builds 20-bay double busbar with disconnectors quickly and uniquely", () => {
    const t0 = performance.now();
    const res = buildArrangement(emptyGrid(), {
      kind: "double",
      name: "Fast",
      vnKv: 132,
      count: 20,
      disconnectors: true,
    });
    const elapsed = performance.now() - t0;
    expect(elapsed).toBeLessThan(200);
    expect(new Set(res.busIds).size).toBe(res.busIds.length);
    expect(new Set(res.switchIds).size).toBe(res.switchIds.length);
  });

  it("picks next free default prefix and voltage, and hides only intermediate joint names", () => {
    const first = buildArrangement(emptyGrid(), { kind: "single", name: "A", vnKv: 33, count: 2, disconnectors: true });
    expect(first.grid.buses![0].name).toBe("A Bar 1");
    expect(defaultArrangementPrefix(first.grid)).toBe("B");
    expect(defaultArrangementVoltage(first.grid, first.mainBusId)).toBe(33);
    expect(defaultArrangementVoltage({
      ...first.grid,
      buses: [
        { id: "main-33", name: "Main", kind: "busbar", vn_kv: 33 },
        { id: "joint-11", name: "Joint", kind: "node", vn_kv: 11 },
      ],
    }, "joint-11")).toBe(11);
    const ring132 = buildArrangement(emptyGrid(), { kind: "ring", name: "R", vnKv: 132, count: 4 });
    expect(defaultArrangementVoltage(ring132.grid, null)).toBe(132);

    const joints = intermediateJointIds(first.grid);
    expect(joints.size).toBe(4); // 2 bays * 2 intermediate DS-CB-DS joints
    for (const b of first.grid.buses!) {
      if (b.name?.includes("Bay")) expect(joints.has(b.id)).toBe(false);
      if (b.name?.includes("J")) expect(joints.has(b.id)).toBe(true);
    }
    const substationOnly = createSubstation(emptyGrid(), "Alpha", []);
    expect(arrangementNamePrefix(substationOnly.grid, { kind: "single", name: "Alpha", vnKv: 11, count: 1 })).toBe("Alpha");
    const unrelated = { ...emptyGrid(), buses: [{ id: "bus-1", name: "Alpha Main", kind: "busbar" as const, vn_kv: 11 }] };
    expect(arrangementNamePrefix(unrelated, { kind: "single", name: "Alpha", vnKv: 11, count: 1 })).toBe("Alpha");
    const duplicate = buildArrangement(first.grid, { kind: "single", name: "A", vnKv: 33, count: 2 });
    expect(duplicate.namePrefix).toBe("A 2");
    const withZones = { ...first.grid, buses: first.grid.buses!.map((bus) => ({ ...bus, zone: "North yard" })) };
    expect(areasOf(withZones)).toEqual([{ zone: "North yard", count: 7, busbars: 1, connectionPoints: 6 }]);

    // Ring corner nodes keep their names visible (not hidden as intermediate joints).
    const ring = buildArrangement(emptyGrid(), { kind: "ring", name: "R", vnKv: 110, count: 4, disconnectors: true });
    const ringJoints = intermediateJointIds(ring.grid);
    for (const b of ring.grid.buses!) {
      if (b.name?.includes("Bay")) expect(ringJoints.has(b.id)).toBe(false);
      else expect(ringJoints.has(b.id)).toBe(true);
    }
    const svg = buildSldSvg(ring.grid).svg;
    expect(svg).toContain("R Bay 1");
    expect(svg).toContain("<title>R J1.1</title>");
    expect(svg).not.toMatch(/<text[^>]*>R J1\.1<\/text>/);
  });

  it("countArrangement matches buildArrangement counts", () => {
    const opts: ArrangementOptions = { kind: "breaker_and_a_half", name: "X", vnKv: 220, count: 3, disconnectors: true };
    const counts = countArrangement(opts);
    const built = buildArrangement(emptyGrid(), opts);
    expect(counts.busbars).toBe(built.grid.buses!.filter((b) => b.kind === "busbar").length);
    expect(counts.connectionPoints).toBe(built.grid.buses!.filter((b) => b.kind === "node").length);
    expect(counts.breakers).toBe(built.grid.switches!.filter((s) => s.kind === "CB").length);
    expect(counts.disconnectors).toBe(built.grid.switches!.filter((s) => s.kind === "DS").length);
  });
});

describe("geometry property tests over all arrangements, equipment, and second arrangement cables", () => {
  it("draws every arrangement, size, option, and direction with zero overlaps and marked busbar crossings", () => {
    const cases: ArrangementOptions[] = [];
    for (const n of [1, 2, 3, 5, 10, 20]) {
      for (const ds of [false, true]) {
        for (const dir of ["down", "up"] as const) {
          cases.push({ kind: "single", name: "S", vnKv: 11, count: n, sections: 1, disconnectors: ds, baysPoint: dir });
          if (n >= 2) {
            cases.push({ kind: "single", name: "S2", vnKv: 11, count: n, sections: 2, disconnectors: ds, baysPoint: dir });
            cases.push({ kind: "double", name: "D", vnKv: 33, count: n, disconnectors: ds, baysPoint: dir });
          }
        }
      }
    }
    for (const d of [1, 2, 3, 5, 10]) {
      for (const ds of [false, true]) {
        for (const dir of ["down", "up"] as const) {
          cases.push({ kind: "breaker_and_a_half", name: "B", vnKv: 220, count: d, disconnectors: ds, baysPoint: dir });
        }
      }
    }
    for (const r of [3, 4, 5, 6, 7, 8]) {
      for (const ds of [false, true]) {
        cases.push({ kind: "ring", name: "R", vnKv: 132, count: r, disconnectors: ds });
      }
    }

    for (const opts of cases) {
      const built = buildArrangement(emptyGrid(), opts, { x: 100, y: 100 });
      const geo = geom(built.grid);
      const res = checkGeometry(built.grid, geo);
      expect(res.bad, `${opts.kind} n=${opts.count} ds=${opts.disconnectors} dir=${opts.baysPoint}`).toEqual([]);
      expect(res.unmarkedCrossings, `${opts.kind} unmarked crossings`).toEqual([]);
      expect(geo.wires.filter((wire) => wire.crowded).map((wire) => wire.id), `${opts.kind} crowded wires`).toEqual([]);
      if (opts.kind === "double" || opts.kind === "breaker_and_a_half") {
        expect(geo.wires.some((w) => (w.crossings?.length ?? 0) > 0)).toBe(true);
        const svg = buildSldSvg(built.grid).svg;
        expect(svg).toContain("A6 6");
      }
      for (const wire of geo.wires) {
        const arcs = pathOf(wire.points, wire.crossings).match(/A6 6/g) ?? [];
        expect(arcs, `${wire.id} has one visible hop for every crossing`).toHaveLength(wire.crossings?.length ?? 0);
      }
    }
  });

  it("keeps generated routes clear or visibly crowded across double, breaker-and-a-half and ring sizes and moved busbars", () => {
    const crowdedCases = sweepSizes(["double", "breaker_and_a_half", "ring"]);
    expect(crowdedCases.filter((entry) => !entry.includes("(compressed bar/node)"))).toEqual([]);
  }, 120_000);

  it("draws loads, motors, PV, and transformers on bays cleanly without overlaps", () => {
    for (const opts of [
      { kind: "single", name: "S", vnKv: 11, count: 4, disconnectors: true, baysPoint: "down" } as ArrangementOptions,
      { kind: "single", name: "SU", vnKv: 11, count: 4, disconnectors: true, baysPoint: "up" } as ArrangementOptions,
      { kind: "double", name: "D", vnKv: 33, count: 4, disconnectors: true, baysPoint: "down" } as ArrangementOptions,
      { kind: "breaker_and_a_half", name: "B", vnKv: 220, count: 2, disconnectors: true, baysPoint: "down" } as ArrangementOptions,
      { kind: "ring", name: "R", vnKv: 132, count: 4, disconnectors: true } as ArrangementOptions,
    ]) {
      const built = buildArrangement(emptyGrid(), opts, { x: 100, y: 100 });
      const bays = built.grid.buses!.filter((b) => b.name?.includes("Bay"));
      let g = built.grid;
      const kinds = ["load", "motor", "pv", "external_grid"] as const;
      bays.forEach((bay, idx) => {
        const placed = placeElement(g, kinds[idx % kinds.length], { bus: bay.id });
        if ("error" in placed) throw new Error(placed.error);
        g = placed.grid;
      });
      const res = checkGeometry(g, geom(g));
      expect(res.bad, `${opts.kind} with equipment`).toEqual([]);
    }
  });

  it("routes a cable from any bay to any bay of a second arrangement placed below, above, or beside without wire overlaps", () => {
    const offsets: Array<[string, { x: number; y: number }]> = [
      ["below", { x: 100, y: 860 }],
      ["above", { x: 100, y: -760 }],
      ["beside", { x: 1400, y: 100 }],
    ];
    const templateKinds: Array<{ label: string; opts: ArrangementOptions }> = [
      { label: "single", opts: { kind: "single", name: "A", vnKv: 11, count: 3, disconnectors: false } },
      { label: "single-ds", opts: { kind: "single", name: "A", vnKv: 11, count: 3, disconnectors: true } },
      { label: "double", opts: { kind: "double", name: "A", vnKv: 33, count: 3, disconnectors: false } },
      { label: "double-ds", opts: { kind: "double", name: "A", vnKv: 33, count: 3, disconnectors: true } },
      { label: "bah", opts: { kind: "breaker_and_a_half", name: "A", vnKv: 220, count: 2, disconnectors: false } },
      { label: "ring", opts: { kind: "ring", name: "A", vnKv: 132, count: 4, disconnectors: false } },
    ];
    for (const tk of templateKinds) {
      for (const [label, pos2] of offsets) {
        const a = buildArrangement(emptyGrid(), tk.opts, { x: 100, y: 100 });
        const b = buildArrangement(a.grid, { ...tk.opts, name: "B" }, pos2);
        const baysA = b.grid.buses!.filter((x) => x.name?.startsWith("A Bay"));
        const baysB = b.grid.buses!.filter((x) => x.name?.startsWith("B Bay"));
        for (const ba of baysA) {
          for (const bb of baysB) {
            const placed = placeElement(b.grid, "line", { bus: ba.id, bus2: bb.id });
            if ("error" in placed) throw new Error(placed.error);
            const geo = geom(placed.grid);
            const res = checkGeometry(placed.grid, geo);
            expect(res.bad, `${tk.label} ${label} ${ba.name} -> ${bb.name}`).toEqual([]);
            expect(res.unmarkedCrossings, `${tk.label} ${label} ${ba.name} -> ${bb.name} unmarked crossings`).toEqual([]);
          }
        }
      }
    }
  });

  it("routes transformers between two arrangements without using another bay's wires or symbols", () => {
    const templates: ArrangementOptions[] = [
      { kind: "single", name: "A", vnKv: 132, count: 3, baysPoint: "down" },
      { kind: "double", name: "A", vnKv: 132, count: 3, baysPoint: "down" },
      { kind: "breaker_and_a_half", name: "A", vnKv: 132, count: 2, baysPoint: "down" },
      { kind: "ring", name: "A", vnKv: 132, count: 4 },
    ];
    for (const upperOptions of templates) {
      for (const lowerOptions of templates) {
        const upper = buildArrangement(emptyGrid(), upperOptions, { x: 100, y: 100 });
        const lower = buildArrangement(upper.grid, { ...lowerOptions, name: "B", vnKv: 33 }, { x: 100, y: 900 });
        const upperBay = lower.grid.buses!.find((b) => b.name === "A Bay 1" || b.name === "A Bay 1A")!;
        const lowerBay = lower.grid.buses!.find((b) => b.name === "B Bay 1" || b.name === "B Bay 1A")!;
        const placed = placeElement(lower.grid, "transformer", { bus: upperBay.id, bus2: lowerBay.id });
        if ("error" in placed) throw new Error(placed.error);
        const geo = geom(placed.grid);
        const res = checkGeometry(placed.grid, geo);
        expect(res.bad, `${upperOptions.kind} to ${lowerOptions.kind}: ${JSON.stringify(geo.wires.map((wire) => [wire.id, wire.points]))}`).toEqual([]);
        expect(res.unmarkedCrossings, `${upperOptions.kind} to ${lowerOptions.kind}`).toEqual([]);
      }
    }
  });

  it("keeps inter-arrangement transformers clear in eight positions before and after Tidy and in extra diagrams", async () => {
    const templates: ArrangementOptions[] = [
      { kind: "single", name: "A", vnKv: 132, count: 4, baysPoint: "down" },
      { kind: "single", name: "A", vnKv: 132, count: 4, baysPoint: "up", disconnectors: true },
      { kind: "double", name: "A", vnKv: 132, count: 4, baysPoint: "down" },
      { kind: "double", name: "A", vnKv: 132, count: 4, baysPoint: "up", disconnectors: true },
      { kind: "breaker_and_a_half", name: "A", vnKv: 132, count: 2, baysPoint: "down" },
      { kind: "breaker_and_a_half", name: "A", vnKv: 132, count: 2, baysPoint: "up", disconnectors: true },
      { kind: "ring", name: "A", vnKv: 132, count: 4 },
      { kind: "ring", name: "A", vnKv: 132, count: 8, disconnectors: true },
    ];
    const positions: Array<{ x: number; y: number }> = [
      { x: 100, y: 900 },
      { x: 100, y: -700 },
      { x: 1400, y: 100 },
      { x: -1200, y: 100 },
      { x: 900, y: 900 },
      { x: -700, y: 900 },
      { x: 900, y: -700 },
      { x: -700, y: -700 },
    ];
    const check = (grid: Grid, label: string) => {
      const geometry = geom(grid);
      expect(geometry.wires.filter((wire) => wire.crowded).map((wire) => wire.id), `${label} crowded: ${JSON.stringify({
        transformer: grid.transformers?.[0]?.layout,
        wires: geometry.wires.filter((wire) => wire.crowded),
      })}`).toEqual([]);
      expect(checkGeometry(grid, geometry).bad, label).toEqual([]);
    };
    for (let i = 0; i < positions.length; i += 1) {
      const upperOptions = templates[i];
      const lowerOptions = templates[(i + 3) % templates.length];
      const upper = buildArrangement(emptyGrid(), upperOptions, { x: 100, y: 100 });
      const lower = buildArrangement(upper.grid, { ...lowerOptions, name: "B", vnKv: 33 }, positions[i]);
      const upperBay = lower.grid.buses!.find((bus) => bus.name === "A Bay 1" || bus.name === "A Bay 1A")!;
      const lowerBay = lower.grid.buses!.find((bus) => bus.name === "B Bay 1" || bus.name === "B Bay 1A")!;
      const placed = placeElement(lower.grid, "transformer", { bus: upperBay.id, bus2: lowerBay.id });
      if ("error" in placed) throw new Error(placed.error);
      check(placed.grid, `${upperOptions.kind} to ${lowerOptions.kind} at ${JSON.stringify(positions[i])}`);

      const tidied = applyElkLayout(placed.grid, await elkLayoutPositions(placed.grid));
      check(tidied, `${upperOptions.kind} to ${lowerOptions.kind} tidy at ${JSON.stringify(positions[i])}`);
      const diagram = createDiagram(tidied, "Transformer connections", { kind: "empty" });
      const added = addToDiagram(diagram.grid, diagram.id, [...upper.busIds, ...lower.busIds], true);
      const view = diagramView(added, diagram.id);
      check(view, `${upperOptions.kind} to ${lowerOptions.kind} diagram at ${JSON.stringify(positions[i])}`);
    }
  }, 120_000);

  it("leaves example drawings free of overlaps and preserves pathOf without crossings", () => {
    for (const example of [factorySubstation, overloadedFeeder, industrialPlant]) {
      const g = example as Grid;
      const geo = geom(g);
      for (const w of geo.wires) {
        expect(w.crossings ?? []).toEqual([]);
        expect(pathOf(w.points, w.crossings)).toBe(pathOf(w.points));
      }
    }
  });
});

describe("ELK layout and addToDiagram preservation", () => {
  it("keeps coupler symbols clear of shifted busbar crossings", () => {
    const cases: Array<{ options: ArrangementOptions; busName: string; offset: number }> = [
      { options: { kind: "double", name: "D", vnKv: 33, count: 3, disconnectors: false }, busName: "D Bar 2", offset: -20 },
      { options: { kind: "breaker_and_a_half", name: "B", vnKv: 220, count: 2, disconnectors: true }, busName: "B Bar 2", offset: 40 },
    ];
    for (const { options, busName, offset } of cases) {
      const built = buildArrangement(emptyGrid(), options, { x: 100, y: 100 });
      const moved = {
        ...built.grid,
        buses: built.grid.buses!.map((bus) => bus.name === busName
          ? { ...bus, layout: { ...bus.layout!, y: bus.layout!.y! + offset } }
          : bus),
      };
      const geometry = geom(moved);
      for (const wire of geometry.wires.filter((item) => item.role === "coupler")) {
        expect(wire.crowded, `${wire.id}: ${JSON.stringify({ points: wire.points, crossings: wire.crossings, symbols: wire.switches })}`).not.toBe(true);
        const symbol = wire.switches[0];
        for (const [x, y] of wire.crossings ?? []) {
          expect(Math.hypot(symbol.x - x, symbol.y - y), wire.id).toBeGreaterThan(24);
        }
      }
    }
  });

  it("keeps template nodes width 20 and moves an arrangement as one rigid block in ELK", async () => {
    const built = buildArrangement(emptyGrid(), { kind: "double", name: "D", vnKv: 33, count: 3, disconnectors: true }, { x: 100, y: 100 });
    const bay1 = built.grid.buses!.find((b) => b.name === "D Bay 1")!;
    const loaded = placeElement(built.grid, "load", { bus: bay1.id });
    if ("error" in loaded) throw new Error(loaded.error);

    const groups = arrangementGroups(loaded.grid);
    expect(groups).toHaveLength(1);

    const widths = busWidths(loaded.grid);
    for (const b of loaded.grid.buses!) {
      if (b.kind === "node") expect(widths.get(b.id)).toBe(20);
    }

    const graph = buildElkGraph(loaded.grid);
    expect(graph.children.some((c) => c.id.startsWith("__arr__:"))).toBe(true);

    const beforeRel = new Map(
      loaded.grid.buses!.map((b) => [b.id, { x: b.layout!.x! - built.grid.buses![0].layout!.x!, y: b.layout!.y! - built.grid.buses![0].layout!.y! }]),
    );
    const load = loaded.grid.loads![0];
    const loadBefore = { x: load.layout!.x! - built.grid.buses![0].layout!.x!, y: load.layout!.y! - built.grid.buses![0].layout!.y! };
    const positions = await elkLayoutPositions(loaded.grid);
    const tidied = applyElkLayout(loaded.grid, positions);

    const base = tidied.buses![0];
    for (const b of tidied.buses!) {
      if (b.kind === "node") expect(b.layout?.width).toBe(20);
      const rel = beforeRel.get(b.id)!;
      expect(b.layout!.x! - base.layout!.x!).toBeCloseTo(rel.x, 4);
      expect(b.layout!.y! - base.layout!.y!).toBeCloseTo(rel.y, 4);
    }
    const tidiedLoad = tidied.loads!.find((item) => item.id === load.id)!;
    expect(tidiedLoad.layout!.x! - base.layout!.x!).toBeCloseTo(loadBefore.x, 4);
    expect(tidiedLoad.layout!.y! - base.layout!.y!).toBeCloseTo(loadBefore.y, 4);
    expect(checkGeometry(tidied, geom(tidied)).bad).toEqual([]);
  });

  it("addToDiagram does not move template nodes apart even alongside moved existing buses", () => {
    const a = buildArrangement(emptyGrid(), { kind: "single", name: "A", vnKv: 11, count: 2 }, { x: 100, y: 100 });
    const d = createDiagram(a.grid, "Custom", { kind: "empty" });
    const withFirst = addToDiagram(d.grid, d.id, [a.mainBusId], false, new Map([[a.mainBusId, { x: 40, y: 40 }]]));

    const b = buildArrangement(withFirst, { kind: "double", name: "B", vnKv: 33, count: 3, disconnectors: true }, { x: 100, y: 100 });
    const added = addToDiagram(b.grid, d.id, b.busIds, false);
    const view = diagramView(added, d.id);
    const origById = new Map(b.grid.buses!.map((x) => [x.id, x]));
    const firstB = view.buses!.find((x) => x.id === b.busIds[0])!;
    const origFirst = origById.get(b.busIds[0])!;
    const dx = firstB.layout!.x! - origFirst.layout!.x!;
    const dy = firstB.layout!.y! - origFirst.layout!.y!;
    for (const bid of b.busIds) {
      const vb = view.buses!.find((x) => x.id === bid)!;
      const ob = origById.get(bid)!;
      expect(vb.layout!.x! - ob.layout!.x!).toBe(dx);
      expect(vb.layout!.y! - ob.layout!.y!).toBe(dy);
    }
  });

  it("keeps equipment attached to an up-pointing arrangement when adding it to a diagram", () => {
    const built = buildArrangement(emptyGrid(), { kind: "single", name: "Up", vnKv: 11, count: 3, baysPoint: "up" }, { x: 100, y: 100 });
    let grid = built.grid;
    for (const bay of grid.buses!.filter((bus) => (bus.name ?? "").startsWith("Up Bay"))) {
      const placed = placeElement(grid, "load", { bus: bay.id });
      if ("error" in placed) throw new Error(placed.error);
      grid = placed.grid;
    }
    const diagram = createDiagram(grid, "Equipment view", { kind: "empty" });
    const added = addToDiagram(diagram.grid, diagram.id, built.busIds, true);
    const view = diagramView(added, diagram.id);
    expect(checkGeometry(view, geom(view)).bad).toEqual([]);
    expect(view.loads).toHaveLength(3);
  });

  it("keeps one to three loads per bay on clear routes before and after Tidy and in extra diagrams", async () => {
    const templates: ArrangementOptions[] = [
      { kind: "single", name: "S", vnKv: 11, count: 3, baysPoint: "down" },
      { kind: "single", name: "SU", vnKv: 11, count: 3, baysPoint: "up" },
      { kind: "double", name: "D", vnKv: 33, count: 4, baysPoint: "down", disconnectors: true },
      { kind: "double", name: "DU", vnKv: 33, count: 4, baysPoint: "up", disconnectors: false },
      { kind: "breaker_and_a_half", name: "B", vnKv: 220, count: 2, baysPoint: "down" },
      { kind: "breaker_and_a_half", name: "BU", vnKv: 220, count: 2, baysPoint: "up", disconnectors: true },
      { kind: "ring", name: "R", vnKv: 132, count: 4 },
      { kind: "ring", name: "RD", vnKv: 132, count: 8, disconnectors: true },
    ];
    for (const options of templates) {
      const built = buildArrangement(emptyGrid(), options, { x: 100, y: 100 });
      let grid = built.grid;
      const bays = grid.buses!.filter((bus) => (bus.name ?? "").startsWith(`${options.name} Bay`));
      for (const bay of bays) {
        for (let i = 0; i < 3; i += 1) {
          const placed = placeElement(grid, "load", { bus: bay.id });
          if ("error" in placed) throw new Error(placed.error);
          grid = placed.grid;
        }
      }
      const check = (model: Grid, label: string) => {
        const geometry = geom(model);
        const crowded = geometry.wires.filter((wire) => wire.crowded);
        expect(crowded.map((wire) => wire.id), `${label} crowded`).toEqual([]);
        const result = checkGeometry(model, geometry);
        expect(result.bad.filter((issue) => !crowded.some((wire) => issue.includes(wire.id))), label).toEqual([]);
        expect(result.unmarkedCrossings.filter((issue) => !crowded.some((wire) => issue.includes(wire.id))), label).toEqual([]);
      };
      check(grid, `${options.kind} ${options.name} before Tidy`);
      const tidied = applyElkLayout(grid, await elkLayoutPositions(grid));
      check(tidied, `${options.kind} ${options.name} after Tidy`);
      const diagram = createDiagram(tidied, "All equipment", { kind: "empty" });
      const added = addToDiagram(diagram.grid, diagram.id, built.busIds, true);
      const extraView = diagramView(added, diagram.id);
      check(extraView, `${options.kind} ${options.name} extra diagram`);
    }
  });

  it("keeps two loads per bay clear on breaker-and-a-half and ring arrangements", async () => {
    const templates: ArrangementOptions[] = [
      { kind: "breaker_and_a_half", name: "B", vnKv: 220, count: 2, baysPoint: "down" },
      { kind: "ring", name: "R", vnKv: 132, count: 8, disconnectors: true },
    ];
    for (const options of templates) {
      const built = buildArrangement(emptyGrid(), options, { x: 100, y: 100 });
      let grid = built.grid;
      for (const bay of grid.buses!.filter((bus) => (bus.name ?? "").startsWith(`${options.name} Bay`))) {
        for (let index = 0; index < 2; index += 1) {
          const placed = placeElement(grid, "load", { bus: bay.id });
          if ("error" in placed) throw new Error(placed.error);
          grid = placed.grid;
        }
      }
      const check = (model: Grid, label: string) => {
        const geometry = geom(model);
        expect(geometry.wires.filter((wire) => wire.crowded).map((wire) => wire.id), `${label} crowded`).toEqual([]);
        const result = checkGeometry(model, geometry);
        expect(result.bad, label).toEqual([]);
        expect(result.unmarkedCrossings, label).toEqual([]);
      };
      check(grid, `${options.kind} before Tidy`);
      const tidied = applyElkLayout(grid, await elkLayoutPositions(grid));
      check(tidied, `${options.kind} after Tidy`);
      const diagram = createDiagram(tidied, "Two loads", { kind: "empty" });
      const added = addToDiagram(diagram.grid, diagram.id, built.busIds, true);
      check(diagramView(added, diagram.id), `${options.kind} extra diagram`);
    }
  });
});

describe("coupler messages, catalogue guard, duty, sorting, and store cleanup", () => {
  it("refuses breaker tool on a coupler and refuses catalogue breaker on a disconnector", () => {
    const built = buildArrangement(emptyGrid(), { kind: "single", name: "A", vnKv: 11, count: 2 });
    const res = placeElement(built.grid, "switch", { element: built.switchIds[0] });
    expect(res).toEqual({ error: "This is a bus switch already." });

    const err = canApplySwitchCatalogue({ id: "cb-1", rated_current_a: 630, rated_breaking_ka: 25, rated_making_ka: 52.5 }, null, "DS");
    expect(err).toMatch(/disconnector/i);
  });

  it("evaluates coupler duty using the worse end and judges fuses on breaking capacity only", () => {
    const built = buildArrangement(emptyGrid(), {
      kind: "single",
      name: "A",
      vnKv: 11,
      count: 2,
      sections: 2,
      sectionBreakerClosed: false,
      ratedBreakingKa: 25,
      ratedMakingKa: 50,
    });
    const secCb = built.grid.switches!.find((s) => s.name === "A Section CB")!;
    const faults = {
      [secCb.bus]: { ikss_ka: 5, ip_ka: 12 },
      [secCb.element]: { ikss_ka: 22, ip_ka: 55 },
    };
    const worst = switchFault(secCb, faults);
    expect(worst).toEqual({ ikss_ka: 22, ip_ka: 55 });

    const gWithSub = createSubstation(built.grid, "Sub", built.busIds);
    const key = modelKey(gWithSub.grid);
    const ann = annotate(gWithSub.grid, {
      short_circuit: {
        key,
        data: { study: "short_circuit", converged: true, solver: "test", solver_version: "1", short_circuit: faults },
      },
    }, "sc", null);
    expect(ann.notes.get(secCb.id)?.short).toBe("110 %");

    const loaded = placeElement(gWithSub.grid, "external_grid", { bus: built.grid.buses![1].id });
    if ("error" in loaded) throw new Error(loaded.error);
    const statuses = allSubstationStatuses(loaded.grid, {
      short_circuit: {
        key: modelKey(loaded.grid),
        data: {
          study: "short_circuit",
          converged: true,
          solver: "test",
          solver_version: "1",
          short_circuit: faults,
        },
      },
    }, "sc");
    expect(statuses.get(gWithSub.id)?.kind).toBe("critical");
    expect(statuses.get(gWithSub.id)?.text).toContain("110 %");

    const fuseDuty = breakerDuty({ kind: "FUSE", rated_breaking_ka: 25, rated_making_ka: 10 }, { ikss_ka: 10, ip_ka: 25 });
    expect(fuseDuty?.limitedByMaking).toBe(false);
    expect(fuseDuty?.making).toBeNull();
    expect(fuseDuty?.used).toBeCloseTo(40, 5);
  });

  it("sorts busbars before connection points and clears pendingArrangement when tools/views change", () => {
    const built = buildArrangement(emptyGrid(), { kind: "single", name: "A", vnKv: 11, count: 2 });
    const sorted = sortBusIdsBarFirst(built.grid.buses);
    const first = built.grid.buses!.find((b) => b.id === sorted[0])!;
    expect(first.kind).toBe("busbar");

    const opts: ArrangementOptions = { kind: "single", name: "A", vnKv: 11, count: 2 };
    useEditor.getState().setPendingArrangement(opts);
    expect(useEditor.getState().pendingArrangement).toEqual(opts);
    useEditor.getState().setTool("bus");
    expect(useEditor.getState().pendingArrangement).toBeNull();

    useEditor.getState().setPendingArrangement(opts);
    useEditor.getState().setTool(null);
    expect(useEditor.getState().pendingArrangement).toBeNull();

    useEditor.getState().setPendingArrangement(opts);
    useEditor.getState().setMode("lf");
    expect(useEditor.getState().pendingArrangement).toBeNull();

    useEditor.getState().setPendingArrangement(opts);
    useEditor.getState().openOverview();
    expect(useEditor.getState().pendingArrangement).toBeNull();
  });
});
