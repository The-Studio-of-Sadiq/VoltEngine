import { describe, expect, it } from "vitest";
import { checkGenerator, generatorCalculated, generatorTypicalPatch, readGeneratorField } from "./generator";
import { GENERATOR_FIELDS } from "./fields";
import type { Bus, Generator } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-11", vn_kv: 11 },
  { id: "bus-04", vn_kv: 0.4 },
];

const grid = { buses };

const makeGenerator = (overrides: Partial<Generator> = {}): Generator => ({
  id: "gen-1",
  name: "Gen",
  bus: "bus-11",
  p_mw: 10,
  sn_mva: 15,
  vn_kv: 11,
  cos_phi: 0.85,
  xdss_pu: 0.15,
  xdp_pu: 0.25,
  xd_pu: 1.2,
  min_q_mvar: -5,
  max_q_mvar: 10,
  neutral_earthing: "isolated",
  ...overrides,
});

describe("generator checks", () => {
  it("accepts a complete generator", () => {
    const { errors, warnings } = checkGenerator(makeGenerator(), buses, grid);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("rejects reactances that are out of order", () => {
    const { errors } = checkGenerator(makeGenerator({ xdss_pu: 0.3 }), buses, grid);
    expect(errors.xdss_pu).toBe("Subtransient reactance cannot exceed the transient reactance.");
    const ordered = checkGenerator(makeGenerator({ xdp_pu: 1.5 }), buses, grid);
    expect(ordered.errors.xdp_pu).toBe("Transient reactance cannot exceed the synchronous reactance.");
  });

  it("warns when the reactive limits are reversed", () => {
    const { warnings } = checkGenerator(makeGenerator({ min_q_mvar: 10, max_q_mvar: 5 }), buses, grid);
    expect(warnings).toContain("Minimum reactive power must be below the maximum reactive power.");
  });

  it("warns when active power is above the rating", () => {
    const { warnings } = checkGenerator(makeGenerator({ p_mw: 20 }), buses, grid);
    expect(warnings.some((warning) => warning.includes("above the generator rating"))).toBe(true);
  });

  it("checks maximum active power against rating and active power", () => {
    expect(checkGenerator(makeGenerator({ p_mw: 0, max_p_mw: 0 }), buses, grid)).toEqual({
      errors: {},
      warnings: [],
    });
    expect(checkGenerator(makeGenerator({ max_p_mw: -1 }), buses, grid).errors.max_p_mw).toBeDefined();
    const aboveSn = checkGenerator(makeGenerator({ max_p_mw: 18 }), buses, grid);
    expect(aboveSn.warnings).toContain("Maximum active power 18 MW is above the rated power of 15 MVA.");
    const aboveMaxP = checkGenerator(makeGenerator({ p_mw: 12, max_p_mw: 10 }), buses, grid);
    expect(aboveMaxP.warnings).toContain("Active power 12 MW is above the maximum active power of 10 MW.");
  });

  it("warns about missing short-circuit data", () => {
    const { warnings } = checkGenerator(
      makeGenerator({ xdss_pu: undefined, cos_phi: undefined }),
      buses,
      grid,
    );
    expect(warnings.some((warning) => warning.includes("Subtransient reactance is missing"))).toBe(true);
    expect(warnings.some((warning) => warning.includes("Rated power factor is missing"))).toBe(true);
  });

  it("warns that a neutral earthing type is not used in studies", () => {
    const { warnings } = checkGenerator(makeGenerator({ neutral_earthing: "solid" }), buses, grid);
    expect(warnings).toContain("Neutral earthing is stored, but not used in studies yet.");
  });

  it("accepts zero active power and rejects negative active power or non-positive vm_pu", () => {
    expect(checkGenerator(makeGenerator({ p_mw: 0 }), buses, grid).errors).toEqual({});
    expect(checkGenerator(makeGenerator({ p_mw: -0.1 }), buses, grid).errors.p_mw).toBeDefined();
    expect(checkGenerator(makeGenerator({ vm_pu: 0 }), buses, grid).errors.vm_pu).toBeDefined();
  });

  it("reads nested reliability fields and fallbacks", () => {
    const failure = readGeneratorField(
      { reliability: { failure_rate_per_year: 0.1 } },
      GENERATOR_FIELDS.find((def) => def.key === "reliability.failure_rate_per_year")!,
    );
    expect(failure).toBe(0.1);
    expect(readGeneratorField({ in_service: null }, GENERATOR_FIELDS.find((def) => def.key === "in_service")!)).toBe(true);
    expect(readGeneratorField({ vm_pu: null }, GENERATOR_FIELDS.find((def) => def.key === "vm_pu")!)).toBe(1);
  });
});

describe("generator calculated values", () => {
  it("calculates rated current, base impedance and reactances in ohms", () => {
    const calc = generatorCalculated(makeGenerator(), buses);
    expect(calc.vnKv).toBe(11);
    expect(calc.baseIkA).toBeCloseTo(15 / (Math.sqrt(3) * 11), 6);
    expect(calc.baseOhm).toBeCloseTo((11 * 11) / 15, 6);
    expect(calc.xdssOhm).toBeCloseTo(0.15 * ((11 * 11) / 15), 6);
    expect(calc.xdpOhm).toBeCloseTo(0.25 * ((11 * 11) / 15), 6);
    expect(calc.xdPohm).toBeCloseTo(1.2 * ((11 * 11) / 15), 6);
    expect(calc.rdssOhm).toBeNull();
    expect(calc.assumedRdssOhm).toBeCloseTo(0.07 * 0.15 * ((11 * 11) / 15), 6);
  });

  it("uses IEC R''d ratios by voltage and rating (0.4 kV, 0.2 MVA, 0.15 pu = 0.018 ohm)", () => {
    const lv = generatorCalculated(makeGenerator({ bus: "bus-04", vn_kv: 0.4, sn_mva: 0.2, xdss_pu: 0.15 }), buses);
    expect(lv.assumedRdssOhm).toBeCloseTo(0.018, 9);
    const large = generatorCalculated(makeGenerator({ vn_kv: 11, sn_mva: 120, xdss_pu: 0.15 }), buses);
    expect(large.assumedRdssOhm).toBeCloseTo(0.05 * 0.15 * ((11 * 11) / 120), 9);
  });

  it("uses the connected busbar voltage when rated voltage is empty", () => {
    const calc = generatorCalculated(makeGenerator({ vn_kv: null, bus: "bus-04" }), buses);
    expect(calc.vnKv).toBe(0.4);
    expect(calc.baseIkA).toBeCloseTo(15 / (Math.sqrt(3) * 0.4), 6);
    expect(calc.baseOhm).toBeCloseTo((0.4 * 0.4) / 15, 6);
  });

  it("uses the stored subtransient resistance when it is present", () => {
    const calc = generatorCalculated(makeGenerator({ rdss_ohm: 0.02 }), buses);
    expect(calc.rdssOhm).toBe(0.02);
    expect(calc.assumedRdssOhm).toBeNull();
  });
});

describe("generator defaults", () => {
  it("matches the values used when a generator is placed", () => {
    expect(generatorTypicalPatch()).toEqual({ p_mw: 0.1, sn_mva: 0.2, xdss_pu: 0.15, cos_phi: 0.8 });
  });
});