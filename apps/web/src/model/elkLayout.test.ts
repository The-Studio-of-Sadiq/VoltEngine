import { describe, it, expect } from "vitest";
import { applyElkLayout, buildElkGraph, elkLayoutPositions } from "./elkLayout";
import { gridToFlow } from "./flow";

const fixture = {
  version: "1.0",
  buses: [{ id: "b1", name: "B1", vn_kv: 10 }, { id: "b2", name: "B2", vn_kv: 10 }],
  lines: [{ id: "l1", name: "L1", from_bus: "b1", to_bus: "b2" }],
  loads: [{ id: "load1", name: "Load1", bus: "b1", p_mw: 1 }],
};

describe("buildElkGraph", () => {
  it("creates one node per flow node and edges", () => {
    const graph = buildElkGraph(fixture as any);
    const flow = gridToFlow(fixture as any);
    expect(graph.children.length).toBe(flow.nodes.length);
    expect(graph.edges.length).toBe(flow.edges.length);
    const ids = new Set(graph.children.map((c) => c.id));
    for (const e of graph.edges) {
      for (const s of e.sources) expect(ids.has(s)).toBe(true);
      for (const t of e.targets) expect(ids.has(t)).toBe(true);
    }
  });
});

describe("elkLayoutPositions", () => {
  it("returns a position for every node", async () => {
    const positions = await elkLayoutPositions(fixture as any);
    const flow = gridToFlow(fixture as any);
    for (const n of flow.nodes) expect(positions.has(n.id)).toBe(true);
  });
});

describe("top-down order", () => {
  it("puts the source above its busbar, HV above LV, and loads at the bottom", async () => {
    const grid = {
      buses: [{ id: "hv", vn_kv: 11 }, { id: "lv", vn_kv: 0.4 }],
      external_grids: [{ id: "grid", bus: "hv" }],
      transformers: [{ id: "tr", hv_bus: "hv", lv_bus: "lv" }],
      loads: [{ id: "load", bus: "lv", p_mw: 1 }],
    };
    const at = await elkLayoutPositions(grid as any);
    const order = ["grid", "hv", "tr", "lv", "load"].map((id) => at.get(id)!.y);
    expect(order).toEqual([...order].sort((a, b) => a - b));
    expect(new Set(order).size).toBe(5);
  });
});

describe("applyElkLayout", () => {
  it("updates positions for motors and 3-winding transformers", async () => {
    const gridWithMotorAnd3w = {
      version: "1.1",
      buses: [
        { id: "b-hv", name: "HV", vn_kv: 33 },
        { id: "b-mv", name: "MV", vn_kv: 11 },
        { id: "b-lv", name: "LV", vn_kv: 0.415 },
      ],
      transformers3w: [
        {
          id: "tr3w-1",
          name: "TR3W",
          hv_bus: "b-hv",
          mv_bus: "b-mv",
          lv_bus: "b-lv",
          sn_hv_mva: 10,
          sn_mv_mva: 5,
          sn_lv_mva: 5,
          vn_hv_kv: 33,
          vn_mv_kv: 11,
          vn_lv_kv: 0.415,
          vk_hv_percent: 6,
          vk_mv_percent: 6,
          vk_lv_percent: 6,
          vkr_hv_percent: 1,
          vkr_mv_percent: 1,
          vkr_lv_percent: 1,
          pfe_kw: 0,
          i0_percent: 0,
          layout: { x: 9999, y: 9999 },
        },
      ],
      motors: [
        {
          id: "mot-1",
          name: "Motor 1",
          bus: "b-lv",
          pn_mech_mw: 0.5,
          layout: { x: 8888, y: 8888 },
        },
      ],
    };

    const graph = buildElkGraph(gridWithMotorAnd3w as any);
    const childIds = new Set(graph.children.map((c) => c.id));
    expect(childIds.has("tr3w-1")).toBe(true);
    expect(childIds.has("mot-1")).toBe(true);

    const positions = await elkLayoutPositions(gridWithMotorAnd3w as any);
    const laidOut = applyElkLayout(gridWithMotorAnd3w as any, positions);

    expect(laidOut.transformers3w?.[0].layout?.x).toBe(positions.get("tr3w-1")?.x);
    expect(laidOut.transformers3w?.[0].layout?.y).toBe(positions.get("tr3w-1")?.y);
    expect(laidOut.transformers3w?.[0].layout?.x).not.toBe(9999);

    expect(laidOut.motors?.[0].layout?.x).toBe(positions.get("mot-1")?.x);
    expect(laidOut.motors?.[0].layout?.y).toBe(positions.get("mot-1")?.y);
    expect(laidOut.motors?.[0].layout?.x).not.toBe(8888);
  });
});
