import { describe, expect, it } from "vitest";
import { updateProperty } from "../app/helpers";
import { annotate, arcClearingInfo, breakerDuty, faultPath, loadPower, motorPower, overlayState } from "./annotate";
import { needsLayout, withLayout } from "./elkLayout";
import type { Grid } from "./flow";
import { arcFlashKey, modelKey } from "./modelKey";
import { placeElement } from "./place";

const grid = {
  id: "g",
  buses: [{ id: "hv", vn_kv: 11 }, { id: "lv", vn_kv: 0.4 }],
  external_grids: [{ id: "net", bus: "hv" }],
  lines: [{ id: "ln", from_bus: "hv", to_bus: "lv", length_km: 1, in_service: false }],
  loads: [
    { id: "off", bus: "lv", p_mw: 1, in_service: false },
    { id: "phases", bus: "lv", p_mw: 9, q_mvar: 0, p_a_mw: 0.1, p_b_mw: 0.2, p_c_mw: 0.3, scaling: 0.5 },
  ],
} as unknown as Grid;

describe("numbers on the drawing", () => {
  it("does not draw power or fault current through equipment that is out of service", () => {
    const lf = { study: "load_flow", converged: true, solver: "x", solver_version: "1", buses: {}, lines: { ln: { loading_percent: 0, p_from_mw: 1 } } };
    const { notes, flow } = annotate(grid, { load_flow: { data: lf as never, key: modelKey(grid) } }, "lf", null);
    expect(notes.get("off")).toMatchObject({ sub: "Out of service", readings: [] });
    expect(flow.has("connection-off")).toBe(false);
    expect(flow.has("ln")).toBe(false);
    expect(faultPath(grid, "lv").size).toBe(0);
  });

  it("shows the load the solver uses: the phases, scaled", () => {
    expect(loadPower(grid.loads![1])).toBeCloseTo(0.3);
  });

  it("computes motor electrical power with 95 % default efficiency and keeps 0 % loading at 0", () => {
    expect(motorPower({ pn_mech_mw: 0.06 })).toBeCloseTo(0.06 / 0.95, 6);
    expect(motorPower({ pn_mech_mw: 0.224732 })).toBeCloseTo(0.23656, 5);
    expect(motorPower({ pn_mech_mw: 0.1, loading_percent: 0 })).toBe(0);
    expect(motorPower({ pn_mech_mw: 0.1, loading_percent: 50, efficiency_percent: 80 })).toBeCloseTo(0.0625, 6);
    const withMotor = { ...grid, motors: [{ id: "m1", bus: "lv", kind: "induction", pn_mech_mw: 0.095 }] } as unknown as Grid;
    const { notes } = annotate(withMotor, {}, "build", null);
    expect(notes.get("m1")?.sub).toBe("100 kW");
  });

  it("formats governing arc-flash clearing time and plain-English source", () => {
    expect(arcClearingInfo({ bus_id: "b1", incident_energy_cal_cm2: 10, clearing_time_s: 0.837, clearing_time_min_s: 1.08, clearing_source: "tcc", clearing_source_min: "tcc", governing_case: "reduced" })).toMatchObject({
      timeS: 1.08,
      source: "tcc",
      text: "1.080 s (from relay settings)",
    });
    expect(arcClearingInfo({ bus_id: "b1", incident_energy_cal_cm2: 10, clearing_time_s: 2.0, clearing_source: "assumed", exposure_limited: true }).text).toBe(
      "2.000 s (assumed, limited to the exposure time)",
    );
    expect(arcClearingInfo({ bus_id: "b1", incident_energy_cal_cm2: 10, clearing_time_s: 0.2, clearing_source: "default" }).text).toBe(
      "0.200 s (default)",
    );
    expect(arcClearingInfo({ bus_id: "b1", incident_energy_cal_cm2: 10, clearing_time_s: 0.5, clearing_source: "entered" }).text).toBe(
      "0.500 s (entered)",
    );
  });

  it("keeps the total and the phases of a load in step when either is edited", () => {
    const total = updateProperty(grid, "load", "phases", "p_mw", "1.2").loads![1];
    expect([total.p_a_mw, total.p_b_mw, total.p_c_mw].map((v) => +v!.toFixed(3))).toEqual([0.2, 0.4, 0.6]);
    expect(updateProperty(grid, "load", "phases", "p_a_mw", "0.5").loads![1].p_mw).toBeCloseTo(1.0);
  });

  it("flags a breaker that can break the fault but not close onto its peak", () => {
    expect(breakerDuty({ rated_breaking_ka: 50, rated_making_ka: 60 }, { ikss_ka: 30, ip_ka: 66 })).toMatchObject({ limitedByMaking: true, tone: "critical" });
    expect(breakerDuty({ rated_breaking_ka: 50, rated_making_ka: 105 }, { ikss_ka: 27, ip_ka: 58 })).toMatchObject({ tone: "normal", makingUnchecked: false });
  });

  it("says when the making duty could not be checked", () => {
    const rated = { rated_breaking_ka: 50, rated_making_ka: 105 };
    for (const ip_ka of [null, undefined, NaN]) expect(breakerDuty(rated, { ikss_ka: 27, ip_ka })).toMatchObject({ making: null, makingUnchecked: true, used: 54 });
    expect(breakerDuty({ rated_breaking_ka: 50 }, { ikss_ka: 27, ip_ka: null })).toMatchObject({ makingUnchecked: false });
    expect(breakerDuty(rated, { ikss_ka: 60, ip_ka: null })).toMatchObject({ tone: "critical", makingUnchecked: true });
  });

  it("106: judges CB (or missing kind) and FUSE (breaking only), ignoring DS and LBS in breakerDuty and annotate", () => {
    for (const kind of ["DS", "LBS"] as const) {
      expect(breakerDuty({ kind, rated_breaking_ka: 0.63 }, { ikss_ka: 10 })).toBeNull();
    }
    expect(breakerDuty({ kind: "CB", rated_breaking_ka: 25 }, { ikss_ka: 10 })).toMatchObject({ used: 40 });
    expect(breakerDuty({ rated_breaking_ka: 25 }, { ikss_ka: 10 })).toMatchObject({ used: 40 });
    // FUSE checks breaking capacity only (no making check, makingUnchecked false); 5 kA fuse at 9.4 kA is critical
    expect(
      breakerDuty({ kind: "FUSE", rated_breaking_ka: 5, rated_making_ka: 1 }, { ikss_ka: 9.4, ip_ka: null }),
    ).toMatchObject({ used: 188, limitedByMaking: false, makingUnchecked: false, tone: "critical" });

    const swGrid = {
      ...grid,
      switches: [
        { id: "sw-cb", name: "CB", bus: "hv", element_type: "line", element: "ln", kind: "CB", rated_breaking_ka: 25 },
        { id: "sw-fuse", name: "Fuse", bus: "hv", element_type: "line", element: "ln", kind: "FUSE", rated_breaking_ka: 5 },
        { id: "sw-lbs", name: "LBS", bus: "hv", element_type: "line", element: "ln", kind: "LBS", rated_breaking_ka: 0.63 },
        { id: "sw-ds", name: "DS", bus: "hv", element_type: "line", element: "ln", kind: "DS" },
      ],
    } as unknown as Grid;
    const sc = { study: "short_circuit", converged: true, solver: "x", solver_version: "1", short_circuit: { hv: { ikss_ka: 9.4, ip_ka: 20 } } };
    const { notes } = annotate(swGrid, { short_circuit: { data: sc as never, key: modelKey(swGrid) } }, "sc", null);
    expect(notes.get("sw-cb")?.readings).toHaveLength(1);
    expect(notes.get("sw-fuse")).toMatchObject({ tone: "critical", readings: [{ value: "188", unit: "% of Icu", tone: "critical" }] });
    expect(notes.get("sw-lbs")?.readings).toEqual([]);
    expect(notes.get("sw-ds")?.readings).toEqual([]);
  });
});

describe("arc-flash relay fingerprint", () => {
  it("changes for relay settings and circuit, while load-flow and short-circuit fingerprints stay current", () => {
    const base = { ...grid, relays: [{ id: "r1", bus: "lv", element: "ln", curve: "iec_standard_inverse", pickup_a: 100, tms: 0.1 }] } as Grid;
    const changed = { ...base, relays: [{ ...base.relays![0], tms: 0.8 }] } as Grid;
    const lfKey = modelKey(base);
    expect(modelKey(changed)).toBe(lfKey);
    expect(arcFlashKey(changed)).not.toBe(arcFlashKey(base));

    const overlay = { arc_flash: { data: [], key: arcFlashKey(base), messages: [] } };
    expect(overlayState(changed, overlay as never, "arc")).toEqual({ solved: true, stale: true });
    expect(overlayState(base, overlay as never, "arc")).toEqual({ solved: true, stale: false });

    changed.relays![0].tms = 0.1;
    expect(arcFlashKey(changed)).toBe(arcFlashKey(base));
  });
});

describe("generators", () => {
  it("are placed with what a short circuit needs, and refuse an impossible power factor", () => {
    const placed = placeElement(grid, "generator", { bus: "lv" });
    if ("error" in placed) throw new Error(placed.error);
    expect(placed.grid.generators![0]).toMatchObject({ xdss_pu: 0.15, cos_phi: 0.8 });
    const edit = (value: string) => updateProperty(placed.grid, "generator", placed.id, "cos_phi", value).generators![0].cos_phi;
    expect([edit("0.9"), edit("1"), edit("1.2"), edit("0"), edit("x")]).toEqual([0.9, 1, 0.8, 0.8, 0.8]);
  });
});

describe("networks without usable positions", () => {
  it("are laid out so that no two busbars share a spot", async () => {
    const stacked = { ...grid, buses: grid.buses!.map((bus, i) => ({ ...bus, layout: { x: i, y: 0 } })) } as Grid;
    expect(needsLayout(stacked)).toBe(true);
    const placed = await withLayout(stacked);
    expect(new Set(placed.buses!.map((bus) => `${bus.layout?.x},${bus.layout?.y}`)).size).toBe(2);
    expect(needsLayout(placed)).toBe(false);
    expect(await withLayout(placed)).toBe(placed);
  });
});
