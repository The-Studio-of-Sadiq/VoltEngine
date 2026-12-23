import { describe, expect, it } from "vitest";
import sample from "../../../../examples/factory_substation.volt.json";
import { gridToFlow, type Grid } from "./flow";
import { placeElement } from "./place";
import { modelKey } from "./modelKey";
import { sldGeometry } from "./sldGeometry";

const grid = sample as Grid;
const geometry = (model: Grid) => sldGeometry(model, gridToFlow(model).nodes.map((node) => ({
  id: node.id, kind: node.data.elementKind, x: node.position.x, y: node.position.y, w: node.width ?? 116, h: node.height ?? 86,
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
