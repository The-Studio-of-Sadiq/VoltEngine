import { describe, expect, it } from "vitest";
import { checkStorage, readStorageField, storageCalculated } from "./storage";
import { STORAGE_FIELDS } from "./fields";
import type { Bus, Storage } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-11", vn_kv: 11 },
  { id: "bus-04", vn_kv: 0.4 },
];

const makeStorage = (overrides: Partial<Storage> = {}): Storage => ({
  id: "st1",
  name: "Battery storage",
  bus: "bus-04",
  p_mw: 0.05,
  max_e_mwh: 0.4,
  soc_percent: 50,
  sn_mva: 0.2,
  in_service: true,
  ...overrides,
});

describe("storage checks", () => {
  it("accepts a complete storage", () => {
    const { errors, warnings } = checkStorage(makeStorage(), buses);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("rejects zero energy capacity", () => {
    expect(checkStorage(makeStorage({ max_e_mwh: 0 }), buses).errors.max_e_mwh).toBeDefined();
  });

  it("rejects an unknown busbar", () => {
    expect(checkStorage(makeStorage({ bus: "missing" }), buses).errors.bus).toBe("Bus does not exist.");
  });

  it("warns when present power is above the rating", () => {
    const { warnings } = checkStorage(makeStorage({ p_mw: 0.3, sn_mva: 0.2 }), buses);
    expect(warnings).toContain(
      "Present power 0.3 MW is above the storage rating of 0.2 MVA.",
    );
  });
});

describe("storage calculations", () => {
  it("calculates energy at state of charge, rated current and hours at present power", () => {
    const calc = storageCalculated(makeStorage(), buses);
    expect(calc.vnKv).toBe(0.4);
    expect(calc.pMw).toBe(0.05);
    expect(calc.maxEMwh).toBe(0.4);
    expect(calc.socPercent).toBe(50);
    expect(calc.energyAtSocMwh).toBeCloseTo(0.2, 12);
    expect(calc.snMva).toBe(0.2);
    expect(calc.ratedCurrentA).toBeCloseTo((0.2 / (Math.sqrt(3) * 0.4)) * 1000, 6);
    expect(calc.hoursAtPower).toBeCloseTo(8, 12);
    expect(calc.charging).toBe(true);
  });

  it("treats negative power as discharging and zero power as not calculated", () => {
    const discharging = storageCalculated(makeStorage({ p_mw: -0.1 }), buses);
    expect(discharging.charging).toBe(false);
    expect(discharging.hoursAtPower).toBeCloseTo(4, 12);
    expect(storageCalculated(makeStorage({ p_mw: 0 }), buses).hoursAtPower).toBeNull();
  });

  it("reads fallbacks", () => {
    expect(readStorageField({ soc_percent: null }, STORAGE_FIELDS.find((def) => def.key === "soc_percent")!)).toBe(50);
  });
});