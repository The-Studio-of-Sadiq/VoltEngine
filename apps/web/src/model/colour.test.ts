import { describe, expect, it } from "vitest";
import { deviationLevel, elementColours, loadLevel, voltageLevel } from "./colour";
import type { Grid } from "./flow";
import type { StudyResults } from "./voltgrid";

const grid = {
  buses: [{ id: "b1", vn_kv: 220 }, { id: "b2", vn_kv: 11 }],
  lines: [{ id: "l1", from_bus: "b1", to_bus: "b2" }],
  transformers: [],
  transformers3w: [],
  external_grids: [],
  loads: [],
  motors: [],
  static_generators: [],
  generators: [],
  storages: [],
  shunts: [],
} as unknown as Grid;

const results = {
  study: "load_flow",
  converged: true,
  solver: "pandapower",
  solver_version: "3.5.6",
  buses: { b1: { vm_pu: 1.15, va_degree: 0 }, b2: { vm_pu: 0.97, va_degree: 0 } },
  lines: { l1: { loading_percent: 120, i_ka: 1, p_from_mw: 0, q_from_mvar: 0, p_to_mw: 0, q_to_mvar: 0 } },
  transformers: {},
  transformers3w: {},
  violations: [],
  messages: [],
} as unknown as StudyResults;

describe("colour buckets", () => {
  it("buckets loading", () => {
    expect(loadLevel(40)).toBe("low");
    expect(loadLevel(85)).toBe("mid");
    expect(loadLevel(120)).toBe("high");
    expect(loadLevel(null)).toBeNull();
  });

  it("buckets voltage deviation", () => {
    expect(deviationLevel(1.02)).toBe("low");
    expect(deviationLevel(1.07)).toBe("mid");
    expect(deviationLevel(0.92)).toBe("high");
    expect(deviationLevel(0.85)).toBe("high");
    expect(deviationLevel(undefined)).toBeNull();
  });

  it("buckets voltage level", () => {
    expect(voltageLevel(220)).toBe("high");
    expect(voltageLevel(11)).toBe("mid");
    expect(voltageLevel(0.4)).toBe("low");
    expect(voltageLevel(undefined)).toBeNull();
  });
});

describe("element colours", () => {
  it("colours nothing when the mode is off", () => {
    expect(elementColours("none", grid, results).size).toBe(0);
  });

  it("colours by voltage level", () => {
    const colours = elementColours("voltage", grid, results);
    expect(colours.get("b1")).toBe("high");
    expect(colours.get("b2")).toBe("mid");
    expect(colours.get("l1")).toBe("high");
  });

  it("colours lines by loading and buses by their loading", () => {
    const colours = elementColours("loading", grid, results);
    expect(colours.get("l1")).toBe("high");
    // A bus with no measured loading stays uncoloured rather than guessing.
    expect(colours.has("b1")).toBe(false);
  });

  it("colours buses by voltage deviation", () => {
    const colours = elementColours("deviation", grid, results);
    expect(colours.get("b1")).toBe("high");
    expect(colours.get("b2")).toBe("low");
  });
});
