import { describe, expect, it } from "vitest";
import {
  checkExternalGrid,
  externalGridFaultCurrents,
  readExternalGridField,
} from "./externalGrid";
import { EXTERNAL_GRID_FIELDS } from "./fields";
import type { Bus, ExternalGrid } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-11", vn_kv: 11 },
  { id: "bus-04", vn_kv: 0.4 },
];

const makeGrid = (overrides: Partial<ExternalGrid> = {}): ExternalGrid => ({
  id: "grid",
  name: "Grid",
  bus: "bus-11",
  vm_pu: 1,
  s_sc_max_mva: 250,
  s_sc_min_mva: 150,
  rx_max: 0.1,
  rx_min: 0.1,
  x0x_max: 1,
  r0x0_max: 0.1,
  ...overrides,
});

describe("external grid checks", () => {
  it("accepts a complete grid", () => {
    const { errors, warnings } = checkExternalGrid(makeGrid(), buses);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("warns when the minimum is above the maximum", () => {
    const sc = checkExternalGrid(makeGrid({ s_sc_min_mva: 300 }), buses);
    expect(sc.warnings).toContain("Minimum short-circuit power is above the maximum short-circuit power.");
    const rx = checkExternalGrid(makeGrid({ rx_min: 0.5 }), buses);
    expect(rx.warnings).toContain("Minimum R/X is above the maximum R/X.");
  });

  it("warns when earth-fault data is missing", () => {
    const { warnings } = checkExternalGrid(makeGrid({ x0x_max: null, r0x0_max: null }), buses);
    expect(warnings).toContain(
      "Earth-fault data is missing: provide X0/X1 and R0/X0 for single-phase-to-earth faults.",
    );
  });

  it("rejects an unknown bus", () => {
    expect(checkExternalGrid(makeGrid({ bus: "missing" }), buses).errors.bus).toBe("Bus does not exist.");
  });

  it("warns when short-circuit power or R/X is missing", () => {
    const { warnings } = checkExternalGrid(
      makeGrid({ s_sc_max_mva: null, s_sc_min_mva: null, rx_max: null, rx_min: null }),
      buses,
    );
    expect(warnings.some((w) => w.includes("Maximum short-circuit power is missing"))).toBe(true);
    expect(warnings.some((w) => w.includes("Minimum short-circuit power is missing"))).toBe(true);
    expect(warnings.some((w) => w.includes("R/X at maximum is missing"))).toBe(true);
    expect(warnings.some((w) => w.includes("R/X at minimum is missing"))).toBe(true);
  });

  it("reads fallbacks", () => {
    expect(readExternalGridField({ vm_pu: null }, EXTERNAL_GRID_FIELDS.find((d) => d.key === "vm_pu")!)).toBe(1);
    expect(readExternalGridField({ va_degree: null }, EXTERNAL_GRID_FIELDS.find((d) => d.key === "va_degree")!)).toBe(0);
    expect(readExternalGridField({ in_service: null }, EXTERNAL_GRID_FIELDS.find((d) => d.key === "in_service")!)).toBe(true);
  });
});

describe("external grid fault currents", () => {
  it("calculates max/min current and base impedance", () => {
    const currents = externalGridFaultCurrents(makeGrid(), buses);
    expect(currents.vnKv).toBe(11);
    expect(currents.maxKa).toBeCloseTo(250 / (Math.sqrt(3) * 11), 6);
    expect(currents.minKa).toBeCloseTo(150 / (Math.sqrt(3) * 11), 6);
    expect(currents.maxBaseOhm).toBeCloseTo((11 * 11) / 250, 6);
    expect(currents.minBaseOhm).toBeCloseTo((11 * 11) / 150, 6);
  });

  it("leaves minimum current and base impedance null when the minimum fault level is empty", () => {
    const currents = externalGridFaultCurrents(makeGrid({ s_sc_min_mva: null }), buses);
    expect(currents.maxKa).not.toBeNull();
    expect(currents.minKa).toBeNull();
    expect(currents.minBaseOhm).toBeNull();
  });
});