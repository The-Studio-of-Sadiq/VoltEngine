import { describe, expect, it } from "vitest";
import { checkLoad, loadCalculated, readLoadField } from "./load";
import { LOAD_FIELDS } from "./fields";
import type { Bus, Load } from "./voltgrid";

const buses: Bus[] = [{ id: "bus-04", vn_kv: 0.4 }];

const makeLoad = (overrides: Partial<Load> = {}): Load => ({
  id: "l1",
  name: "Load",
  bus: "bus-04",
  p_mw: 0.1,
  q_mvar: 0.03,
  scaling: 1,
  phases: "abc",
  connection: "wye",
  in_service: true,
  ...overrides,
});

describe("load checks", () => {
  it("accepts a balanced load", () => {
    const { errors, warnings } = checkLoad(makeLoad(), buses);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("rejects phase sums that do not match the totals", () => {
    const { errors } = checkLoad(makeLoad({ p_a_mw: 0.05, p_b_mw: 0.05, p_c_mw: 0.05 }), buses);
    expect(errors.p_mw).toContain("sum to 0.15 MW");
    expect(errors.p_mw).toContain("0.1 MW");
  });

  it("accepts phase values that sum to the total", () => {
    const { errors } = checkLoad(makeLoad({ p_a_mw: 0.06, p_b_mw: 0.03, p_c_mw: 0.01 }), buses);
    expect(errors).toEqual({});
  });

  it("reads fallbacks", () => {
    expect(readLoadField({ phases: null }, LOAD_FIELDS.find((d) => d.key === "phases")!)).toBe("abc");
    expect(readLoadField({ scaling: null }, LOAD_FIELDS.find((d) => d.key === "scaling")!)).toBe(1);
  });
});

describe("load calculated values", () => {
  it("calculates apparent power, power factor, current and scaling", () => {
    const calc = loadCalculated(makeLoad(), buses);
    expect(calc.sMva).toBeCloseTo(Math.hypot(0.1, 0.03), 6);
    expect(calc.pf).toBeCloseTo(0.1 / Math.hypot(0.1, 0.03), 6);
    expect(calc.currentA).toBeCloseTo((calc.sMva as number) * 1000 / (Math.sqrt(3) * 0.4), 1);
    const scaled = loadCalculated(makeLoad({ scaling: 2 }), buses);
    expect(scaled.sMva).toBeCloseTo(2 * (calc.sMva as number), 6);
    expect(scaled.currentA).toBeCloseTo(2 * (calc.currentA as number), 1);
  });

  it("flags unbalanced phase values", () => {
    const calc = loadCalculated(makeLoad({ p_a_mw: 0.06, p_b_mw: 0.03, p_c_mw: 0.01 }), buses);
    expect(calc.unbalanced).toBe(true);
    expect(calc.phaseSumPMw).toBeCloseTo(0.1, 6);
  });
});