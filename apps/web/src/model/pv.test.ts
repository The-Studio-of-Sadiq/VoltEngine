import { describe, expect, it } from "vitest";
import { changedFromInverter, checkPv, fromInverter, inverterRatingToMva, pvCalculated, readPvField } from "./pv";
import { PV_FIELDS } from "./fields";
import type { Bus, StaticGenerator } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-11", vn_kv: 11 },
  { id: "bus-04", vn_kv: 0.4 },
];

const makePv = (overrides: Partial<StaticGenerator> = {}): StaticGenerator => ({
  id: "pv1",
  name: "Rooftop PV",
  bus: "bus-04",
  kind: "pv",
  p_mw: 0.12,
  q_mvar: 0,
  sn_mva: 0.15,
  k_sc: 1.2,
  scaling: 1,
  in_service: true,
  ...overrides,
});

describe("PV checks", () => {
  it("accepts a complete PV", () => {
    const { errors, warnings } = checkPv(makePv(), buses);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("rejects an unknown busbar", () => {
    expect(checkPv(makePv({ bus: "missing" }), buses).errors.bus).toBe("Bus does not exist.");
  });

  it("accepts zero active power and optional sn_mva, and rejects negative active power", () => {
    expect(checkPv(makePv({ p_mw: 0 }), buses).errors).toEqual({});
    expect(checkPv(makePv({ sn_mva: null }), buses).errors).toEqual({});
    expect(checkPv(makePv({ p_mw: -0.01 }), buses).errors.p_mw).toBeDefined();
  });

  it("warns when active power is above the rating", () => {
    const { warnings } = checkPv(makePv({ p_mw: 0.2, sn_mva: 0.15 }), buses);
    expect(warnings).toContain("Active power 0.2 MW is above the PV rating of 0.15 MVA.");
  });

  it("warns when active and reactive power exceed the rating", () => {
    const { warnings } = checkPv(makePv({ p_mw: 0.12, q_mvar: 0.12, sn_mva: 0.15 }), buses);
    expect(warnings).toHaveLength(1);
    expect(warnings[0]).toContain("Active and reactive power");
    expect(warnings[0]).toContain("exceed the PV rating of 0.15 MVA.");
  });
});

describe("PV calculations", () => {
  it("calculates rating current and fault-current contribution", () => {
    const calc = pvCalculated(makePv(), buses);
    expect(calc.vnKv).toBe(0.4);
    expect(calc.snMva).toBe(0.15);
    expect(calc.baseIkA).toBeCloseTo((0.15 / (Math.sqrt(3) * 0.4)) * 1000, 12);
    expect(calc.faultIkA).toBeCloseTo(((0.15 / (Math.sqrt(3) * 0.4)) * 1000) * 1.2, 12);
  });

  it("changes the fault-current contribution when the fault contribution changes", () => {
    const low = pvCalculated(makePv({ k_sc: 1.2 }), buses).faultIkA!;
    const high = pvCalculated(makePv({ k_sc: 2.0 }), buses).faultIkA!;
    expect(high).toBeCloseTo(low * (2.0 / 1.2), 12);
    expect(high).toBeGreaterThan(low);
  });

  it("applies scaling to P, Q, S but not to the fault contribution", () => {
    const unscaled = pvCalculated(makePv({ p_mw: 0.12, q_mvar: 0.05, scaling: 1 }), buses);
    const scaled = pvCalculated(makePv({ p_mw: 0.12, q_mvar: 0.05, scaling: 0.5 }), buses);
    expect(scaled.pMw).toBeCloseTo(0.06, 12);
    expect(scaled.qMvar).toBeCloseTo(0.025, 12);
    expect(scaled.sMva).toBeCloseTo(Math.hypot(0.06, 0.025), 12);
    expect(scaled.baseIkA).toBeCloseTo(unscaled.baseIkA!, 12);
    expect(scaled.faultIkA).toBeCloseTo(unscaled.faultIkA!, 12);
  });

  it("reads fallbacks", () => {
    expect(readPvField({ k_sc: null }, PV_FIELDS.find((def) => def.key === "k_sc")!)).toBe(1.2);
    expect(readPvField({ scaling: null }, PV_FIELDS.find((def) => def.key === "scaling")!)).toBe(1);
    expect(readPvField({ q_mvar: null }, PV_FIELDS.find((def) => def.key === "q_mvar")!)).toBe(0);
  });
});

describe("inverter catalogue mapping", () => {
  it("converts a kW rating to MVA once", () => {
    expect(inverterRatingToMva({ rated_power_kw: 150 })).toBe(0.15);
    expect(inverterRatingToMva({ rated_power_kw: "150" })).toBe(0.15);
  });

  it("calculates MVA from maximum output current and voltage", () => {
    const mva = inverterRatingToMva({
      rated_voltage_v: "400",
      max_output_rated_current_a: "158.8",
    });
    expect(mva).toBeCloseTo((Math.sqrt(3) * 0.4 * 158.8) / 1000, 12);
    expect(mva).toBeCloseTo(0.1100198, 6);
  });

  it("maps a catalogue record onto PV fields", () => {
    const mapped = fromInverter({
      id: "fuse-pv-inverter-huawei-sun2000-100ktl-m1-400v",
      name: "Huawei SUN2000-100KTL-M1 (400V) PV Inverter",
      rated_voltage_v: "400",
      max_output_rated_current_a: "160.4",
    });
    expect(mapped.catalog_ref).toBe("fuse-pv-inverter-huawei-sun2000-100ktl-m1-400v");
    expect(mapped.name).toBe("Huawei SUN2000-100KTL-M1 (400V) PV Inverter");
    expect(mapped.kind).toBe("pv");
    expect(mapped.sn_mva).toBe(
      Number(((Math.sqrt(3) * 400 * 160.4) / 1_000_000).toFixed(6)),
    );
    expect(mapped.p_mw).toBe(mapped.sn_mva);
  });

  it("reports the changes a catalogue record would apply", () => {
    const diffs = changedFromInverter(makePv(), {
      id: "inv-pv-150kw",
      name: "Rooftop PV",
      rated_power_kw: 150,
    });
    expect(diffs).toContainEqual(expect.objectContaining({ key: "p_mw", type: 0.15 }));
    expect(diffs.some((diff) => diff.key === "sn_mva")).toBe(false);
  });
});