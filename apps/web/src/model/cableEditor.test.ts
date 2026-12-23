import { describe, expect, it } from "vitest";
import {
  cableCatalogueMaxIk,
  changedFromCableCatalogue,
  checkLine,
  fromCableCatalogue,
  lineTotals,
  normaliseConductor,
} from "./cableEditor";
import type { Bus, Line } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-a", vn_kv: 11 },
  { id: "bus-b", vn_kv: 11 },
];

const makeLine = (overrides: Partial<Line> = {}): Line => ({
  id: "line-1",
  name: "Line 1",
  kind: "cable",
  from_bus: "bus-a",
  to_bus: "bus-b",
  length_km: 0.5,
  r_ohm_per_km: 0.1,
  x_ohm_per_km: 0.08,
  c_nf_per_km: 100,
  max_i_ka: 0.4,
  parallel: 1,
  r0_ohm_per_km: 0.15,
  x0_ohm_per_km: 0.2,
  c0_nf_per_km: 5,
  endtemp_degree: 20,
  in_service: true,
  reliability: {
    failure_rate_per_year: 0.1,
    failure_rate_per_km_year: 0.2,
    repair_time_h: 8,
    switching_time_h: 0.5,
  },
  ...overrides,
});

describe("normaliseConductor", () => {
  it("tidies the pack's Cu/CU and Al/AL spellings", () => {
    expect(normaliseConductor("Cu")).toBe("CU");
    expect(normaliseConductor("CU")).toBe("CU");
    expect(normaliseConductor("Al")).toBe("AL");
    expect(normaliseConductor("AL")).toBe("AL");
    expect(normaliseConductor("Aluminium")).toBe("AL");
    expect(normaliseConductor("other")).toBe("OTHER");
  });
});

describe("fromCableCatalogue", () => {
  it("maps typical cable constants and the catalogue reference", () => {
    const mapped = fromCableCatalogue({
      id: "cbl-test",
      r_ohm_per_km: 0.1,
      x_ohm_per_km: 0.08,
      c_nf_per_km: 100,
      max_i_ka: 0.4,
    });
    expect(mapped).toEqual({
      catalog_ref: "cbl-test",
      r_ohm_per_km: 0.1,
      x_ohm_per_km: 0.08,
      c_nf_per_km: 100,
      max_i_ka: 0.4,
    });
  });

  it("chooses the datasheet ground, air or lower catalogue rating", () => {
    const record = {
      id: "cbl-ds",
      r_ohm_per_km: 0.931,
      x_ohm_per_km: 0.08,
      c_nf_per_km: 200,
      max_i_ka: 0.12,
      ampacity_ground_a: 120,
      ampacity_air_a: 125,
    };
    expect(fromCableCatalogue(record, "ground").max_i_ka).toBe(0.12);
    expect(fromCableCatalogue(record, "air").max_i_ka).toBe(0.125);
    expect(fromCableCatalogue(record, "auto").max_i_ka).toBe(0.12);
  });

  it("leaves zero-sequence and length out of the catalogue mapping", () => {
    const mapped = fromCableCatalogue({
      id: "cbl-ds",
      r_ohm_per_km: 0.931,
      x_ohm_per_km: 0.08,
      c_nf_per_km: 200,
      max_i_ka: 0.12,
      ampacity_ground_a: 120,
      ampacity_air_a: 125,
    });
    expect(mapped).not.toHaveProperty("r0_ohm_per_km");
    expect(mapped).not.toHaveProperty("length_km");
  });
});

describe("changedFromCableCatalogue", () => {
  const record = {
    id: "cbl-ds",
    r_ohm_per_km: 0.931,
    x_ohm_per_km: 0.08,
    c_nf_per_km: 200,
    max_i_ka: 0.12,
    ampacity_ground_a: 120,
    ampacity_air_a: 125,
  };

  it("reports no differences for an unchanged catalogue type", () => {
    const item = {
      ...makeLine(),
      catalog_ref: "cbl-ds",
      r_ohm_per_km: 0.931,
      x_ohm_per_km: 0.08,
      c_nf_per_km: 200,
      max_i_ka: 0.12,
    };
    expect(changedFromCableCatalogue(item, record, "ground")).toEqual([]);
  });

  it("reports a changed current and ignores fields the catalogue does not carry", () => {
    const item = {
      ...makeLine(),
      catalog_ref: "cbl-ds",
      r_ohm_per_km: 0.931,
      x_ohm_per_km: 0.08,
      c_nf_per_km: 200,
      max_i_ka: 0.2,
    };
    const diffs = changedFromCableCatalogue(item, record, "ground");
    expect(diffs.map((diff) => diff.key)).toEqual(["max_i_ka"]);
  });
});

describe("checkLine", () => {
  it("accepts a complete line with earth-fault and reliability data", () => {
    const result = checkLine(makeLine(), buses);
    expect(result.errors).toEqual({});
    expect(result.warnings).toEqual([]);
  });

  it("warns when zero-sequence data is missing or partial", () => {
    const missing = checkLine({ ...makeLine(), r0_ohm_per_km: null, x0_ohm_per_km: null, c0_nf_per_km: null }, buses);
    expect(missing.warnings.some((warning) => warning.includes("Earth-fault data is incomplete"))).toBe(true);

    const partial = checkLine({ ...makeLine(), x0_ohm_per_km: null }, buses);
    expect(partial.warnings.some((warning) => warning.includes("Earth-fault data is incomplete"))).toBe(true);
  });

  it("rejects the same bus, an unknown bus and invalid constants", () => {
    const sameBus = checkLine({ ...makeLine(), to_bus: "bus-a" }, buses);
    expect(sameBus.errors.to_bus).toContain("different from");

    const unknownBus = checkLine({ ...makeLine(), from_bus: "missing" }, buses);
    expect(unknownBus.errors.from_bus).toBe("From bus does not exist.");

    const zeroLength = checkLine({ ...makeLine(), length_km: 0 }, buses);
    expect(zeroLength.errors.length_km).toBe("Must be greater than 0.");

    const zeroParallel = checkLine({ ...makeLine(), parallel: 0 }, buses);
    expect(zeroParallel.errors.parallel).toBe("Must be at least 1.");
  });
});

describe("lineTotals", () => {
  it("computes impedance, charging MVAr/current and combined rating", () => {
    const totals = lineTotals(
      makeLine({
        length_km: 10,
        r_ohm_per_km: 0.1,
        x_ohm_per_km: 0.08,
        c_nf_per_km: 100,
        max_i_ka: 0.4,
        parallel: 2,
      }),
      [{ id: "bus-a", vn_kv: 0.4 }, { id: "bus-b", vn_kv: 0.4 }],
      50,
    );

    expect(totals.vn_kv).toBe(0.4);
    expect(totals.impedance_ohm).toBeCloseTo(10 * Math.hypot(0.1, 0.08), 10);
    expect(totals.charging_mvar).toBeCloseTo(
      10 * 100e-9 * 2 * Math.PI * 50 * Math.pow(0.4 / Math.sqrt(3), 2),
      12,
    );
    expect(totals.charging_current_a).toBeCloseTo(
      totals.charging_mvar * 1e6 / (Math.sqrt(3) * 0.4),
      10,
    );
    expect(totals.combined_current_ka).toBe(0.8);
  });
});

describe("cableCatalogueMaxIk", () => {
  it("falls back to the lower catalogue rating for auto", () => {
    expect(cableCatalogueMaxIk({ max_i_ka: 0.12, ampacity_ground_a: 120, ampacity_air_a: 125 }, "auto")).toBe(0.12);
    expect(cableCatalogueMaxIk({ max_i_ka: 0.4 }, "air")).toBe(0.4);
  });
});