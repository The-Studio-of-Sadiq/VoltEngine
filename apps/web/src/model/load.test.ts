import { describe, expect, it } from "vitest";
import { checkLoad, loadCalculated, readLoadField } from "./load";
import { fieldError, LOAD_FIELDS } from "./fields";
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
  it("accepts a balanced load, zero active power, and negative active power", () => {
    expect(checkLoad(makeLoad(), buses)).toEqual({ errors: {}, warnings: [] });
    expect(checkLoad(makeLoad({ p_mw: 0, q_mvar: 0 }), buses).errors).toEqual({});
    expect(checkLoad(makeLoad({ p_mw: -0.05 }), buses).errors).toEqual({});
    expect(checkLoad(makeLoad({ p_mw: 0, p_a_mw: 0, p_b_mw: 0, p_c_mw: 0, q_mvar: 0 }), buses).errors).toEqual({});
  });

  it("rejects phase sums that do not match the totals", () => {
    const { errors } = checkLoad(makeLoad({ p_a_mw: 0.05, p_b_mw: 0.05, p_c_mw: 0.05 }), buses);
    expect(errors.p_mw).toContain("sum to 0.15 MW");
    expect(errors.p_mw).toContain("0.1 MW");
  });

  it("treats blank per-phase P and Q fields as zero when any per-phase value is present", () => {
    const onlyP = checkLoad(makeLoad({ p_mw: 0.1, q_mvar: 0.03, p_a_mw: 0.1 }), buses);
    expect(onlyP.errors.p_mw).toBeUndefined();
    expect(onlyP.errors.q_mvar).toContain("sum to 0 Mvar");

    const onlyQ = checkLoad(makeLoad({ p_mw: 0.1, q_mvar: 0.03, q_a_mvar: 0.03 }), buses);
    expect(onlyQ.errors.q_mvar).toBeUndefined();
    expect(onlyQ.errors.p_mw).toContain("sum to 0 MW");

    const zeroQ = checkLoad(makeLoad({ p_mw: 0.1, q_mvar: 0, p_a_mw: 0.1 }), buses);
    expect(zeroQ.errors).toEqual({});
  });

  it("accepts phase values that sum to the total", () => {
    const { errors } = checkLoad(
      makeLoad({ p_a_mw: 0.06, p_b_mw: 0.03, p_c_mw: 0.01, q_a_mvar: 0.01, q_b_mvar: 0.01, q_c_mvar: 0.01 }),
      buses,
    );
    expect(errors).toEqual({});
  });

  it("reads fallbacks and validates kind options and non-nullable q_mvar", () => {
    const kindDef = LOAD_FIELDS.find((d) => d.key === "kind")!;
    expect(kindDef.options?.map(([id]) => id)).toEqual(["general", "motor", "lighting", "hvac", "industrial"]);
    expect(kindDef.fallback).toBe("general");
    expect(kindDef.usedIn).toEqual(["Short circuit with an ANSI pack"]);

    const qDef = LOAD_FIELDS.find((d) => d.key === "q_mvar")!;
    expect(qDef.optional).toBeFalsy();
    expect(fieldError(qDef, null)).not.toBeNull();
    expect(readLoadField({ q_mvar: null }, qDef)).toBe(0);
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

  it("calculates wye and delta currents matching solvers/unbalanced_lf.py", () => {
    // 23 kW, 0.4 kV, phase a, wye = 23 / (0.4 / sqrt(3)) = 99.6 A
    const wye1Ph = loadCalculated(makeLoad({ p_mw: 0.023, q_mvar: 0, phases: "a", connection: "wye" }), buses);
    expect(wye1Ph.currentA).toBeCloseTo(99.6, 1);

    // wye two-phase: (S / 2) / (V / sqrt(3)) = 49.8 A
    const wye2Ph = loadCalculated(makeLoad({ p_mw: 0.023, q_mvar: 0, phases: "ab", connection: "wye" }), buses);
    expect(wye2Ph.currentA).toBeCloseTo(49.8, 1);

    // delta single-phase: one branch across line-to-line vn -> S / V = 57.5 A
    const delta1Ph = loadCalculated(makeLoad({ p_mw: 0.023, q_mvar: 0, phases: "a", connection: "delta" }), buses);
    expect(delta1Ph.currentA).toBeCloseTo(23 / 0.4, 2);

    // delta two-phase: two branches (ab and bc) each S/2 -> shared line carries sqrt(3)*(S/2)/V = 49.8 A
    const delta2Ph = loadCalculated(makeLoad({ p_mw: 0.023, q_mvar: 0, phases: "ab", connection: "delta" }), buses);
    expect(delta2Ph.currentA).toBeCloseTo((Math.sqrt(3) * 11.5) / 0.4, 2);

    // delta three-phase: S / (sqrt(3) * V) = 33.2 A
    const delta3Ph = loadCalculated(makeLoad({ p_mw: 0.023, q_mvar: 0, phases: "abc", connection: "delta" }), buses);
    expect(delta3Ph.currentA).toBeCloseTo(23 / (Math.sqrt(3) * 0.4), 2);
  });

  it("flags unbalanced phase values", () => {
    const calc = loadCalculated(makeLoad({ p_a_mw: 0.06, p_b_mw: 0.03, p_c_mw: 0.01 }), buses);
    expect(calc.unbalanced).toBe(true);
    expect(calc.phaseSumPMw).toBeCloseTo(0.1, 6);
  });
});