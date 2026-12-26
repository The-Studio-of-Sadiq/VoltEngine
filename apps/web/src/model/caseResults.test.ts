import { describe, expect, it } from "vitest";
import type { Grid } from "./flow";
import { arcFlashKey, modelKey } from "./modelKey";
import {
  caseResultFreshness,
  caseResultKey,
  compareCases,
  makeCaseResult,
  storeCaseResult,
  type CaseResult,
} from "./caseResults";

const grid: Grid = {
  id: "g",
  buses: [{ id: "b1", vn_kv: 11 }, { id: "b2", vn_kv: 11 }],
  lines: [{ id: "l1", from_bus: "b1", to_bus: "b2", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.2, max_i_ka: 1 }],
} as Grid;

const resultA: any = {
  study: "load_flow",
  converged: true,
  solver: "pandapower",
  solver_version: "1",
  buses: { b1: { vm_pu: 1.0 }, b2: { vm_pu: 0.98 } },
  lines: { l1: { loading_percent: 50, i_ka: 0.1 } },
  transformers: {},
  short_circuit: {},
  violations: [{ rule: "x", element: "b1", severity: "warning", value: 1, limit: 0.95, message: "m" }],
  messages: [],
};
const resultB: any = {
  ...resultA,
  buses: { b1: { vm_pu: 1.02 }, b2: { vm_pu: 0.95 } },
  lines: { l1: { loading_percent: 80, i_ka: 0.1 } },
  short_circuit: { b1: { ikss_ka: 10 } },
  violations: [{ rule: "y", element: "b2", severity: "critical", value: 2, limit: 0.9, message: "n" }],
};

function aCase(): CaseResult {
  return makeCaseResult("case-1", "Case one", "load_flow", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0", grid, resultA, "2026-01-01T00:00:00Z");
}

describe("caseResults", () => {
  it("caseResultKey includes network, study, options and pack", () => {
    const key = caseResultKey(grid, "load_flow", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0");
    const parsed = JSON.parse(key) as { network: string; study: string; options: string; pack_id: string | null; pack_version: string | null };
    expect(parsed.network).toBe(modelKey(grid));
    expect(parsed.study).toBe("load_flow");
    expect(parsed.options).toContain('"fault":"3ph"');
    expect(parsed.pack_id).toBe("pack-1");
    expect(parsed.pack_version).toBe("1.0.0");
    expect(caseResultKey(grid, "load_flow", { fault: "3ph", faultCase: "min" }, "pack-1", "1.0.0")).not.toBe(key);
  });

  it("makeCaseResult and storeCaseResult keep results out of the grid", () => {
    const stored = storeCaseResult({}, aCase());
    expect(Object.keys(stored)).toEqual(["case-1"]);
    expect(stored["case-1"].networkKey).toBe(modelKey(grid));
    expect(stored["case-1"].staleReason).toBeNull();
  });

  it("freshness is fresh when nothing changed", () => {
    const { fresh, reason } = caseResultFreshness(aCase(), grid, "load_flow", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0");
    expect(fresh).toBe(true);
    expect(reason).toBeNull();
  });

  it("freshness flags network, options and pack changes", () => {
    const stored = aCase();
    const otherGrid: Grid = { ...grid, buses: [{ ...grid.buses![0], vn_kv: 33 }] };
    expect(caseResultFreshness(stored, otherGrid, "load_flow", stored.options, "pack-1", "1.0.0").fresh).toBe(false);
    expect(caseResultFreshness(stored, grid, "load_flow", { ...stored.options, faultCase: "min" }, "pack-1", "1.0.0").fresh).toBe(false);
    expect(caseResultFreshness(stored, grid, "short_circuit", stored.options, "pack-1", "1.0.0").fresh).toBe(false);
    expect(caseResultFreshness(stored, grid, "load_flow", stored.options, "pack-2", "1.0.0").fresh).toBe(false);
    expect(caseResultFreshness(null, grid, "load_flow", stored.options, "pack-1", "1.0.0").fresh).toBe(false);
  });

  it("compareCases reports differences and new/cleared violations", () => {
    const a = aCase();
    const b = makeCaseResult("case-2", "Case two", "load_flow", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0", grid, resultB, "2026-01-02T00:00:00Z");
    const c = compareCases(a, b);
    expect(c.title).toBe("Case one vs Case two");
    expect(c.voltages.b1.difference).toBeCloseTo(0.02);
    expect(c.voltages.b1.changed).toBe(true);
    expect(c.voltages.b2.changed).toBe(true);
    expect(c.loadings.l1.difference).toBeCloseTo(30);
    // Only the second case solved the fault: there is nothing to subtract from.
    expect(c.faultCurrents.b1).toMatchObject({ a: null, b: 10, difference: null, changed: true });
    expect(c.violationsAdded).toContain("y|b2|critical");
    expect(c.violationsCleared).toContain("x|b1|warning");
  });

  it("compareCases reports no change when identical", () => {
    const a = aCase();
    const b = makeCaseResult("case-2", "Case two", "load_flow", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0", grid, resultA, "2026-01-02T00:00:00Z");
    const c = compareCases(a, b);
    expect(Object.values(c.voltages).every((v) => !v.changed)).toBe(true);
    expect(Object.values(c.loadings).every((v) => !v.changed)).toBe(true);
    expect(c.violationsAdded).toEqual([]);
    expect(c.violationsCleared).toEqual([]);
  });

  it("arc_flash freshness tracks relay settings and maxExposureS", () => {
    const arcGrid = {
      ...grid,
      relays: [{ id: "r1", bus: "b1", element: "l1", pickup_a: 200, tms: 0.2, curve: "iec_standard_inverse" }],
    } as unknown as Grid;
    const arcRes: any = { study: "short_circuit", converged: true, solver: "arc_flash", solver_version: "2018", violations: [], messages: [] };
    const stored = makeCaseResult(
      "arc-1",
      "Arc one",
      "arc_flash",
      { fault: "3ph", faultCase: "max", maxExposureS: 0.5 },
      "pack-1",
      "1.0.0",
      arcGrid,
      arcRes,
      "2026-01-01T00:00:00Z",
      [{ bus_id: "b1", incident_energy_cal_cm2: 4.2 }],
    );
    expect(stored.networkKey).toBe(arcFlashKey(arcGrid));
    expect(caseResultFreshness(stored, arcGrid, "arc_flash", { fault: "3ph", faultCase: "max", maxExposureS: 0.5 }, "pack-1", "1.0.0").fresh).toBe(true);

    const relayChanged = {
      ...arcGrid,
      relays: [{ id: "r1", bus: "b1", element: "l1", pickup_a: 200, tms: 0.4, curve: "iec_standard_inverse" }],
    } as unknown as Grid;
    expect(caseResultFreshness(stored, relayChanged, "arc_flash", stored.options, "pack-1", "1.0.0").fresh).toBe(false);
    expect(caseResultFreshness(stored, arcGrid, "arc_flash", { fault: "3ph", faultCase: "max", maxExposureS: 1.0 }, "pack-1", "1.0.0").fresh).toBe(false);
    expect(caseResultFreshness(stored, arcGrid, "arc_flash", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0").fresh).toBe(false);
  });

  it("compareCases includes incidentEnergy from arc rows", () => {
    const arcRes: any = { study: "short_circuit", converged: true, solver: "arc_flash", solver_version: "2018", violations: [], messages: [] };
    const a = makeCaseResult("arc-1", "Arc one", "arc_flash", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0", grid, arcRes, "2026-01-01T00:00:00Z", [
      { bus_id: "b1", incident_energy_cal_cm2: 4.0 },
      { bus_id: "b2", incident_energy_cal_cm2: 12.5 },
    ]);
    const b = makeCaseResult("arc-2", "Arc two", "arc_flash", { fault: "3ph", faultCase: "max" }, "pack-1", "1.0.0", grid, arcRes, "2026-01-02T00:00:00Z", [
      { bus_id: "b1", incident_energy_cal_cm2: 6.5 },
      { bus_id: "b2", incident_energy_cal_cm2: 12.5 },
      { bus_id: "b3", incident_energy_cal_cm2: 2.1 },
    ]);
    const c = compareCases(a, b);
    expect(c.incidentEnergy.b1).toMatchObject({ a: 4.0, b: 6.5, changed: true });
    expect(c.incidentEnergy.b1.difference).toBeCloseTo(2.5);
    expect(c.incidentEnergy.b2).toMatchObject({ a: 12.5, b: 12.5, difference: 0, changed: false });
    expect(c.incidentEnergy.b3).toMatchObject({ a: null, b: 2.1, difference: null, changed: true });
  });
});
