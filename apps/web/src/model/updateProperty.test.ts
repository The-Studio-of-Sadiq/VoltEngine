import { describe, expect, it } from "vitest";
import { updateProperty } from "../app/helpers";
import type { Overlays } from "../store";
import type { Grid } from "./flow";
import { modelKey } from "./modelKey";
import { withResults } from "./withResults";

const grid = (load: Record<string, unknown>) => ({
  id: "g", name: "g", buses: [{ id: "b1", name: "b1", vn_kv: 0.4 }], loads: [{ id: "l1", name: "l1", bus: "b1", ...load }],
  switches: [{ id: "s1", name: "s1", bus: "b1", element: "l1", element_type: "load", closed: true, instrument: "CT" }],
  lines: [{ id: "c1", name: "c1", from_bus: "b1", to_bus: "b1", length_km: 1, reliability: { failure_rate_per_yr: 0.1 } }],
} as unknown as Grid);
const edited = (load: Record<string, unknown>, field: string, value: string) => updateProperty(grid(load), "load", "l1", field, value).loads![0] as unknown as Record<string, number | null>;

describe("updateProperty", () => {
  it("keeps the power of a load without phase values", () => {
    expect(edited({ p_mw: 0.1, q_mvar: 0.03 }, "p_mw", "0.25")).toMatchObject({ p_mw: 0.25, q_mvar: 0.03 });
    expect(edited({ p_mw: 0.1, q_mvar: 0.03 }, "q_mvar", "0.05")).toMatchObject({ p_mw: 0.1, q_mvar: 0.05 });
    expect(edited({ p_mw: 0.1, q_mvar: 0.03 }, "p_mw", "0.25").p_a_mw).toBeUndefined();
  });

  it("keeps totals equal to the phase sums, as the engine requires", () => {
    const sum = (load: Record<string, number | null>, base: string, unit: string) => ["a", "b", "c"].reduce((total, phase) => total + (load[`${base}_${phase}_${unit}`] ?? 0), 0);
    for (const [start, field, value] of [
      [{ p_mw: 0.1, q_mvar: 0.03 }, "p_a_mw", "0.04"],
      [{ p_mw: 0.3, q_mvar: 0.03, p_a_mw: 0.1, p_b_mw: 0.2, q_a_mvar: 0.03 }, "p_mw", "0.6"],
      [{ p_mw: 0.3, q_mvar: 0, p_a_mw: 0.3 }, "q_mvar", "0.06"],
    ] as Array<[Record<string, unknown>, string, string]>) {
      const load = edited(start, field, value);
      expect(load.p_mw).toBeCloseTo(sum(load, "p", "mw"));
      expect(load.q_mvar).toBeCloseTo(sum(load, "q", "mvar"));
    }
  });

  it("sets flags, clears an optional choice and refuses bad reliability values", () => {
    const start = grid({ p_mw: 0.1, q_mvar: 0 });
    expect(updateProperty(start, "switch", "s1", "closed", "false").switches![0].closed).toBe(false);
    expect(updateProperty(start, "switch", "s1", "instrument", "").switches![0].instrument).toBeNull();
    expect(updateProperty(start, "line", "c1", "reliability.failure_rate_per_yr", "-1")).toBe(start);
    expect(updateProperty(start, "line", "missing", "length_km", "2")).toBe(start);
  });
});

describe("withResults", () => {
  const start = grid({ p_mw: 0.1, q_mvar: 0 });
  const overlays = (key: string) => ({ load_flow: { key, data: { study: "load_flow", converged: true, buses: { b1: { vm_pu: 1, va_degree: 0 }, dead: { vm_pu: null, va_degree: null } } } } }) as unknown as Overlays;

  it("adds results of this network, without equipment that has no supply", () => {
    expect(Object.keys(withResults(start, overlays(modelKey(start))).results!.load_flow.buses!)).toEqual(["b1"]);
  });
  it("leaves out results of an older network", () => {
    expect(withResults(start, overlays("older")).results).toEqual({});
  });
});
