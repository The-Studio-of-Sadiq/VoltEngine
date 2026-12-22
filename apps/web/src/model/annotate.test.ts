import { describe, expect, it } from "vitest";
import { updateProperty } from "../app/helpers";
import { annotate, breakerDuty, faultPath, loadPower } from "./annotate";
import { needsLayout, withLayout } from "./elkLayout";
import type { Grid } from "./flow";
import { modelKey } from "./modelKey";

const grid = {
  id: "g",
  buses: [{ id: "hv", vn_kv: 11 }, { id: "lv", vn_kv: 0.4 }],
  external_grids: [{ id: "net", bus: "hv" }],
  lines: [{ id: "ln", from_bus: "hv", to_bus: "lv", length_km: 1, in_service: false }],
  loads: [
    { id: "off", bus: "lv", p_mw: 1, in_service: false },
    { id: "phases", bus: "lv", p_mw: 9, q_mvar: 0, p_a_mw: 0.1, p_b_mw: 0.2, p_c_mw: 0.3, scaling: 0.5 },
  ],
} as unknown as Grid;

describe("numbers on the drawing", () => {
  it("does not draw power or fault current through equipment that is out of service", () => {
    const lf = { study: "load_flow", converged: true, solver: "x", solver_version: "1", buses: {}, lines: { ln: { loading_percent: 0, p_from_mw: 1 } } };
    const { notes, flow } = annotate(grid, { load_flow: { data: lf as never, key: modelKey(grid) } }, "lf", null);
    expect(notes.get("off")).toMatchObject({ sub: "Out of service", readings: [] });
    expect(flow.has("connection-off")).toBe(false);
    expect(flow.has("ln")).toBe(false);
    expect(faultPath(grid, "lv").size).toBe(0);
  });

  it("shows the load the solver uses: the phases, scaled", () => {
    expect(loadPower(grid.loads![1])).toBeCloseTo(0.3);
  });

  it("keeps the total and the phases of a load in step when either is edited", () => {
    const total = updateProperty(grid, "load", "phases", "p_mw", "1.2").loads![1];
    expect([total.p_a_mw, total.p_b_mw, total.p_c_mw].map((v) => +v!.toFixed(3))).toEqual([0.2, 0.4, 0.6]);
    expect(updateProperty(grid, "load", "phases", "p_a_mw", "0.5").loads![1].p_mw).toBeCloseTo(1.0);
  });

  it("flags a breaker that can break the fault but not close onto its peak", () => {
    expect(breakerDuty({ rated_breaking_ka: 50, rated_making_ka: 60 }, { ikss_ka: 30, ip_ka: 66 })).toMatchObject({ limitedByMaking: true, tone: "critical" });
    expect(breakerDuty({ rated_breaking_ka: 50, rated_making_ka: 105 }, { ikss_ka: 27, ip_ka: 58 })).toMatchObject({ tone: "normal" });
  });
});

describe("networks without usable positions", () => {
  it("are laid out so that no two busbars share a spot", async () => {
    const stacked = { ...grid, buses: grid.buses!.map((bus, i) => ({ ...bus, layout: { x: i, y: 0 } })) } as Grid;
    expect(needsLayout(stacked)).toBe(true);
    const placed = await withLayout(stacked);
    expect(new Set(placed.buses!.map((bus) => `${bus.layout?.x},${bus.layout?.y}`)).size).toBe(2);
    expect(needsLayout(placed)).toBe(false);
    expect(await withLayout(placed)).toBe(placed);
  });
});
