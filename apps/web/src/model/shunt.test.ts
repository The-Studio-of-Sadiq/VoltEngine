import { describe, expect, it } from "vitest";
import { checkShunt, readShuntField, shuntCalculated } from "./shunt";
import { SHUNT_FIELDS } from "./fields";
import type { Bus, Shunt } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-11", vn_kv: 11 },
  { id: "bus-04", vn_kv: 0.4 },
];

const makeShunt = (overrides: Partial<Shunt> = {}): Shunt => ({
  id: "sh1",
  name: "Capacitor bank",
  bus: "bus-04",
  q_mvar: -0.5,
  p_mw: 0,
  vn_kv: 0.4,
  in_service: true,
  ...overrides,
});

describe("shunt checks", () => {
  it("accepts a complete shunt with a matching rated voltage", () => {
    const { errors, warnings } = checkShunt(makeShunt(), buses);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("rejects an unknown busbar", () => {
    expect(checkShunt(makeShunt({ bus: "missing" }), buses).errors.bus).toBe("Bus does not exist.");
  });

  it("warns when the rated voltage differs from the busbar", () => {
    const { warnings } = checkShunt(makeShunt({ vn_kv: 0.41 }), buses);
    expect(warnings).toContain(
      "Rated voltage 0.41 kV differs from the connected busbar 0.4 kV.",
    );
  });
});

describe("shunt calculations", () => {
  it("names the reactive direction for capacitors and reactors", () => {
    expect(shuntCalculated(makeShunt({ q_mvar: -0.5 }), buses).direction).toBe("supplies");
    expect(shuntCalculated(makeShunt({ q_mvar: 0.5 }), buses).direction).toBe("absorbs");
    expect(shuntCalculated(makeShunt({ q_mvar: 0 }), buses).direction).toBe("none");
  });

  it("calculates reactive current at the busbar voltage and keeps busVnKv distinct from shunt vn_kv", () => {
    const calc = shuntCalculated(makeShunt({ q_mvar: -0.5, vn_kv: null }), buses);
    expect(calc.busVnKv).toBe(0.4);
    expect(calc.vnKv).toBe(0.4);
    expect(calc.reactiveCurrentA).toBeCloseTo((0.5 * 1000) / (Math.sqrt(3) * 0.4), 6);
    expect(calc.pMw).toBe(0);

    const mismatched = shuntCalculated(makeShunt({ q_mvar: -0.5, vn_kv: 0.415 }), buses);
    expect(mismatched.busVnKv).toBe(0.4);
    expect(mismatched.vnKv).toBe(0.415);
  });

  it("reads fallbacks", () => {
    expect(readShuntField({ p_mw: null }, SHUNT_FIELDS.find((def) => def.key === "p_mw")!)).toBe(0);
  });
});