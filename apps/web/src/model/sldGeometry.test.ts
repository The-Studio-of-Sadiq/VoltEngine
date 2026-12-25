import { describe, expect, it } from "vitest";
import sample from "../../../../examples/factory_substation.volt.json";
import industrialPlant from "../../../../examples/industrial_plant.volt.json";
import overloadedFeeder from "../../../../examples/overloaded_feeder.volt.json";
import { buildArrangement } from "./busbarTemplates";
import { gridToFlow, type Grid } from "./flow";
import { placeElement } from "./place";
import { modelKey } from "./modelKey";
import { sldGeometry } from "./sldGeometry";

const grid = sample as Grid;
const geometry = (model: Grid) => sldGeometry(model, gridToFlow(model).nodes.map((node) => ({
  id: node.id, kind: node.data.elementKind, x: node.position.x, y: node.position.y, w: node.width ?? 116, h: node.height ?? 86, dot: node.data.subtype === "node",
})));

describe("sldGeometry", () => {
  it("draws every connection with only horizontal and vertical runs that end on the busbar", () => {
    const { wires, bars } = geometry(grid);
    expect(wires).toHaveLength(7);
    for (const wire of wires) {
      for (let i = 1; i < wire.points.length; i += 1) {
        const [a, b] = [wire.points[i - 1], wire.points[i]];
        expect(Math.min(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]))).toBeLessThan(0.5);
      }
      const bar = bars.get(wire.bus)!;
      expect(wire.points[0][1]).toBe(bar.y);
      expect(wire.points[0][0]).toBeGreaterThanOrEqual(bar.x1);
      expect(wire.points[0][0]).toBeLessThanOrEqual(bar.x2);
    }
  });

  it("puts each breaker once, on the branch and at the busbar it belongs to", () => {
    const { wires } = geometry(grid);
    const at = Object.fromEntries(wires.flatMap((wire) => wire.switches.map((sw) => [sw.id, wire.id])));
    expect(at).toEqual({ "cb-tr1-lv": "connection-tr-1-lv", "cb-mcc": "cbl-mcc" });
  });

  it("survives a model where a branch points at a missing busbar", () => {
    const broken = { ...grid, buses: grid.buses?.filter((bus) => bus.id !== "bus-mcc") };
    expect(() => geometry(broken)).not.toThrow();
  });

  it("keeps a 1000-bus drag-step geometry pass bounded with 300 loop cables", () => {
    const buses = Array.from({ length: 1000 }, (_, index) => ({
      id: `perf-bus-${index}`,
      vn_kv: 11,
    }));
    const lines = [
      ...Array.from({ length: 999 }, (_, index) => ({
        id: `radial-${index}`, from_bus: buses[index].id, to_bus: buses[index + 1].id,
      })),
      ...Array.from({ length: 300 }, (_, index) => {
        const from = (index * 97 + 13) % 1000;
        const to = (from + 17 + (index * 61) % 800) % 1000;
        return { id: `loop-${index}`, from_bus: buses[from].id, to_bus: buses[to].id };
      }),
    ];
    const model = { id: "geometry-performance", buses, lines } as Grid;
    const nodes = buses.map((bus, index) => ({
      id: bus.id, kind: "bus", x: index * 50, y: 0, w: 180, h: 64, dot: false,
    }));
    const moved = nodes.map((node, index) => index === 500 ? { ...node, x: node.x + 60, y: node.y + 40 } : node);
    const start = performance.now();
    const result = sldGeometry(model, moved);
    expect(result.wires).toHaveLength(lines.length);
    expect(performance.now() - start).toBeLessThan(75);
  });
});

describe("networks without an arrangement", () => {
  // Coordinates of the drawing before arrangements existed. They must not change.
  const two = (gap: number) => ({
    id: "p", name: "P", schema_version: "1.2",
    buses: [
      { id: "top", name: "Top", vn_kv: 11, layout: { x: 100, y: 100, width: 300 } },
      { id: "low", name: "Low", vn_kv: 0.4, layout: { x: 100, y: 100 + gap, width: 300 } },
    ],
  }) as Grid;
  const add = (model: Grid, kind: Parameters<typeof placeElement>[1], at: Parameters<typeof placeElement>[2]): Grid => {
    const placed = placeElement(model, kind, at);
    if ("error" in placed) throw new Error(placed.error);
    return placed.grid;
  };
  const drawn = (model: Grid) => geometry(model).wires.map((wire) => [wire.id, wire.points, wire.switches.map((sw) => [sw.x, sw.y])]);

  it("keeps a load and an infeed beside a transformer in a wide gap", () => {
    const model = add(add(add(two(400), "transformer", { bus: "top", bus2: "low" }), "load", { bus: "top" }), "external_grid", { bus: "low" });
    expect(model.transformers![0].layout).toMatchObject({ x: 192, y: 289 });
    expect(drawn(model)).toEqual([
      ["connection-grid-1", [[400, 532], [400, 471]], []],
      ["connection-load-1", [[400, 132], [400, 207]], []],
      ["connection-transformer-1-hv", [[250, 132], [250, 308]], []],
      ["connection-transformer-1-lv", [[250, 532], [250, 356]], []],
    ]);
  });

  it("keeps a bus coupler beside the load under the upper busbar", () => {
    const model = { ...add(two(160), "load", { bus: "top" }), switches: [{ id: "tie", name: "Tie", element_type: "bus", bus: "top", element: "low", closed: true }] } as Grid;
    expect(drawn(model)).toEqual([
      ["connection-load-1", [[250, 132], [250, 207]], []],
      ["tie", [[298, 132], [298, 292]], [[298, 212]]],
    ]);
  });

  it("keeps a second load beside one that was dragged down", () => {
    const first = add(two(400), "load", { bus: "top" });
    const dragged = { ...first, loads: first.loads!.map((load) => ({ ...load, layout: { ...load.layout, y: load.layout!.y! + 110 } })) } as Grid;
    expect(drawn(add(dragged, "load", { bus: "top" }))).toEqual([
      ["connection-load-1", [[250, 132], [250, 317]], []],
      ["connection-load-2", [[400, 132], [400, 207]], []],
    ]);
  });

  it("keeps every wire, switch and label of the example projects, in the same order", () => {
    const sum = (model: Grid) => {
      const text = JSON.stringify(geometry(model).wires.map((wire) => [wire.id, wire.points, wire.switches.map((sw) => [sw.id, sw.x, sw.y]), wire.label]));
      let hash = 5381;
      for (let i = 0; i < text.length; i += 1) hash = ((hash * 33) ^ text.charCodeAt(i)) >>> 0;
      return hash;
    };
    expect([sample, industrialPlant, overloadedFeeder].map((model) => sum(model as Grid))).toEqual([1094937540, 1922478166, 2759798305]);
  });

  it("keeps far wires and the speed of a large network when one arrangement is added", () => {
    const buses = Array.from({ length: 1000 }, (_, i) => ({ id: `n${i}`, name: `n${i}`, vn_kv: 11, layout: { x: (i % 32) * 280, y: Math.floor(i / 32) * 280 + 1500, width: 180 } }));
    const lines = buses.slice(1).map((bus, i) => ({ id: `l${i}`, from_bus: buses[i + 1 >= 32 ? i + 1 - 32 : i].id, to_bus: bus.id }));
    const plain = { id: "large", buses, lines, switches: [] } as unknown as Grid;
    const both = buildArrangement(plain, { kind: "single", name: "A", vnKv: 11, count: 4 }, { x: 1000, y: 300 }).grid;
    const before = new Map(geometry(plain).wires.map((wire) => [wire.id, wire.points]));
    for (const wire of geometry(both).wires) if (wire.role === "line") expect(wire.points, wire.id).toEqual(before.get(wire.id));
    const time = (model: Grid) => {
      const nodes = gridToFlow(model).nodes.map((node) => ({ id: node.id, kind: String(node.data.elementKind), x: node.position.x, y: node.position.y, w: Number(node.width ?? 116), h: Number(node.height ?? 86), dot: node.data.subtype === "node" }));
      const runs = Array.from({ length: 15 }, () => { const start = performance.now(); sldGeometry(model, nodes); return performance.now() - start; });
      return runs.sort((a, b) => a - b)[7];
    };
    time(both);
    expect(time(both)).toBeLessThan(5 * time(plain) + 5);
  });
});

describe("placeElement", () => {
  it("connects to the chosen busbar and keeps clear of its neighbours", () => {
    const placed = placeElement(grid, "load", { bus: "bus-04kv" });
    if ("error" in placed) throw new Error(placed.error);
    const load = placed.grid.loads!.find((item) => item.id === placed.id)!;
    expect(load.bus).toBe("bus-04kv");
    const others = [...grid.loads!, ...grid.static_generators!].filter((item) => item.bus === "bus-04kv");
    others.forEach((item) => expect(Math.abs((item.layout?.x ?? 0) - load.layout!.x!)).toBeGreaterThanOrEqual(100));
  });

  it("explains what is missing instead of adding a broken element", () => {
    expect(placeElement({ id: "empty" } as Grid, "load")).toHaveProperty("error");
    expect(placeElement({ id: "one", buses: [{ id: "b", vn_kv: 11 }] } as Grid, "transformer")).toHaveProperty("error");
  });

  it("puts the higher voltage on the transformer's HV side whichever busbar is clicked first", () => {
    const placed = placeElement(grid, "transformer", { bus: "bus-04kv", bus2: "bus-11kv" });
    if ("error" in placed) throw new Error(placed.error);
    expect(placed.grid.transformers!.at(-1)).toMatchObject({ hv_bus: "bus-11kv", lv_bus: "bus-04kv", vn_hv_kv: 11 });
  });
});

describe("modelKey", () => {
  it("ignores moves and renames but not electrical edits", () => {
    const moved = { ...grid, buses: grid.buses!.map((bus) => ({ ...bus, name: "x", layout: { x: 1, y: 2 } })) };
    expect(modelKey(moved)).toBe(modelKey(grid));
    const edited = { ...grid, loads: grid.loads!.map((load) => ({ ...load, p_mw: load.p_mw + 0.1 })) };
    expect(modelKey(edited)).not.toBe(modelKey(grid));
  });
});
