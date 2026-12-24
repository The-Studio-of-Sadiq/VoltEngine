import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  buildSwitchName,
  canApplySwitchCatalogue,
  catalogueRatingRange,
  changedFromSwitchCatalogue,
  checkSwitch,
  fromSwitchCatalogue,
  switchLoadCurrentA,
  switchNameIssue,
  switchOverloadPercent,
} from "./switch";
import type { Bus, Switch, Transformer2W } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-a", vn_kv: 0.4 },
  { id: "bus-b", vn_kv: 0.4 },
  { id: "bus-11", vn_kv: 11 },
];

const transformers: Transformer2W[] = [
  {
    id: "tr-1",
    hv_bus: "bus-11",
    lv_bus: "bus-a",
    vn_hv_kv: 11,
    vn_lv_kv: 0.415,
    sn_mva: 0.25,
    vk_percent: 4,
    vkr_percent: 0.4,
  },
];

const lines = [
  {
    id: "line-1",
    from_bus: "bus-a",
    to_bus: "bus-b",
    length_km: 1,
    r_ohm_per_km: 0.1,
    x_ohm_per_km: 0.3,
    max_i_ka: 0.5,
  },
];

const grid = { buses, lines, transformers, transformers3w: [] };

const makeSwitch = (overrides: Partial<Switch> = {}): Switch => ({
  id: "cb-1",
  name: "CB 1",
  kind: "CB",
  bus: "bus-a",
  element_type: "line",
  element: "line-1",
  closed: true,
  rated_current_a: 630,
  rated_breaking_ka: 36,
  rated_making_ka: 75.6,
  ...overrides,
});

const fixed = {
  id: "cb-mccb-630",
  name: "630 A MCCB, 36 kA",
  rated_current_a: 630,
  rated_breaking_ka: 36,
  rated_making_ka: 75.6,
  voltage_kv: 0.415,
  data_quality: "typical",
};

const range = {
  id: "cb-range",
  name: "160-250 A MCCB Test",
  rated_current_range_a: [160, 250],
  rated_breaking_ka: 36,
  rated_making_ka: 75.6,
  voltage_kv: 0.69,
  data_quality: "datasheet",
};

const badName = {
  id: "cb-bad",
  name: "2000 A kV VCB 1250 A, 25 kA",
  rated_current_a: 2000,
  rated_breaking_ka: 25,
  rated_making_ka: 52.5,
  voltage_kv: 11,
  data_quality: "typical",
};

describe("switch checks", () => {
  it("accepts a switch on one end of a line", () => {
    const { errors, warnings } = checkSwitch(makeSwitch(), buses, grid);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("accepts a switch on either transformer winding", () => {
    expect(checkSwitch(makeSwitch({ element_type: "transformer", element: "tr-1", bus: "bus-11" }), buses, grid).errors).toEqual({});
    expect(checkSwitch(makeSwitch({ element_type: "transformer", element: "tr-1", bus: "bus-a" }), buses, grid).errors).toEqual({});
  });

  it("rejects a bus that is not one end of the connected equipment", () => {
    const { errors } = checkSwitch(makeSwitch({ bus: "bus-11" }), buses, grid);
    expect(errors.bus).toBe("The bus must be one end of the connected equipment.");
  });

  it("checks a bus coupler between two different buses", () => {
    const coupler = makeSwitch({ element_type: "bus", element: "bus-b" });
    expect(checkSwitch(coupler, buses, grid).errors).toEqual({});
    expect(checkSwitch(makeSwitch({ element_type: "bus", element: "bus-a" }), buses, grid).errors.element)
      .toBe("The other bus must be different from the connected bus.");
    expect(checkSwitch(makeSwitch({ element_type: "bus", element: "missing" }), buses, grid).errors.element)
      .toBe("Bus does not exist.");
  });

  it("rejects a making capacity below the breaking capacity", () => {
    const { errors } = checkSwitch(makeSwitch({ rated_making_ka: 20 }), buses, grid);
    expect(errors.rated_making_ka).toBe("Making capacity cannot be below breaking capacity.");
  });

  it("warns about missing ratings instead of accepting them as ok", () => {
    const { errors, warnings } = checkSwitch(
      makeSwitch({ rated_current_a: undefined, rated_breaking_ka: undefined, rated_making_ka: undefined }),
      buses,
      grid,
    );
    expect(errors).toEqual({});
    expect(warnings.some((warning) => warning.includes("Rated current is missing"))).toBe(true);
    expect(warnings.some((warning) => warning.includes("Breaking capacity is missing"))).toBe(true);
    expect(warnings.some((warning) => warning.includes("Making capacity is missing"))).toBe(true);
  });

  it("says a CT or PT is not used in studies", () => {
    const { warnings } = checkSwitch(makeSwitch({ instrument: "CT" }), buses, grid);
    expect(warnings).toContain("CT or PT is a drawing label, not used in studies.");
  });
});

describe("switch catalogue mapping", () => {
  it("maps a fixed-current record and leaves the name to the switch", () => {
    const mapped = fromSwitchCatalogue(fixed, null);
    expect(mapped.catalog_ref).toBe("cb-mccb-630");
    expect(mapped.kind).toBe("CB");
    expect(mapped.rated_current_a).toBe(630);
    expect(mapped.rated_breaking_ka).toBe(36);
    expect(mapped.rated_making_ka).toBe(75.6);
    expect(mapped.name).toBeUndefined();
    expect(mapped.bus).toBeUndefined();
    expect(mapped.element).toBeUndefined();
  });

  it("blocks a range record without a rating inside its range", () => {
    expect(catalogueRatingRange(range)).toEqual([160, 250]);
    expect(canApplySwitchCatalogue(range, null)).toContain("between 160 and 250 A");
    expect(canApplySwitchCatalogue(range, 150)).toContain("between 160 and 250 A");
    expect(canApplySwitchCatalogue(range, 300)).toContain("between 160 and 250 A");
    expect(canApplySwitchCatalogue(range, 200)).toBeNull();
    expect(fromSwitchCatalogue(range, 200).rated_current_a).toBe(200);
    expect(fromSwitchCatalogue(range, 200).name).toBeUndefined();
  });

  it("maps a fixed record without asking for a rating", () => {
    expect(canApplySwitchCatalogue(fixed, null)).toBeNull();
    expect(fromSwitchCatalogue(fixed, null).rated_current_a).toBe(630);
  });

  it("reports a catalogue name that contradicts its own ratings", () => {
    const issue = switchNameIssue(badName);
    expect(issue).toContain("1250 A");
    expect(issue).toContain("2000 A");
    expect(switchNameIssue(fixed)).toBeNull();
    expect(switchNameIssue(range)).toBeNull();
  });

  it("rebuilds a name from the fields and reports the record contradiction", () => {
    expect(buildSwitchName({ rated_current_a: 2000, rated_breaking_ka: 25, kind: "CB" }, "VCB")).toBe("2000 A VCB, 25 kA");
    const mapped = fromSwitchCatalogue(badName, null);
    expect(mapped.name).toBeUndefined();
    expect(switchNameIssue(badName)).not.toBeNull();
  });

  it("keeps the user's name and does not list it as a change", () => {
    const matching = makeSwitch({ name: "630 A MCCB, 36 kA", rated_current_a: 630, rated_breaking_ka: 36, rated_making_ka: 75.6 });
    expect(changedFromSwitchCatalogue(matching, fixed, null)).toEqual([]);
    const renamed = makeSwitch({ name: "Old name" });
    expect(changedFromSwitchCatalogue(renamed, fixed, null).map((diff) => diff.key)).not.toContain("name");
  });
});

const lf = {
  buses: { "bus-11": { vm_pu: 1.0 }, "bus-a": { vm_pu: 1.0 }, "bus-b": { vm_pu: 1.0 } },
  lines: {
    "line-1": { p_from_mw: 0.418, q_from_mvar: 0.05, p_to_mw: -0.418, q_to_mvar: -0.05 },
  },
  transformers: {
    "tr-1": { p_from_mw: 0.55, q_from_mvar: 0.1, p_to_mw: -0.55, q_to_mvar: -0.1 },
  },
};

describe("switch load current and overload", () => {
  it("uses the current on the breaker's own side of a transformer", () => {
    const hv = makeSwitch({ element_type: "transformer", element: "tr-1", bus: "bus-11" });
    const lv = makeSwitch({ element_type: "transformer", element: "tr-1", bus: "bus-a" });
    const hvA = switchLoadCurrentA(hv, grid, lf);
    const lvA = switchLoadCurrentA(lv, grid, lf);
    const trafoMva = Math.hypot(0.55, 0.1);
    expect(hvA).toBeCloseTo(trafoMva * 1e6 / (Math.sqrt(3) * 11e3), 1);
    expect(lvA).toBeCloseTo(trafoMva * 1e6 / (Math.sqrt(3) * 400), 1);
    expect(lvA!).toBeGreaterThan(hvA! * 10);
  });

  it("computes the overload in amperes, not kA", () => {
    const lineSwitch = makeSwitch({ element_type: "line", element: "line-1", bus: "bus-a", rated_current_a: 100 });
    const loadA = switchLoadCurrentA(lineSwitch, grid, lf);
    const lineMva = Math.hypot(0.418, 0.05);
    const expectedLoadA = lineMva * 1e6 / (Math.sqrt(3) * 400);
    expect(loadA).toBeCloseTo(expectedLoadA, 1);
    expect(switchOverloadPercent(lineSwitch, loadA)).toBeCloseTo(expectedLoadA, 1);
    expect(switchOverloadPercent(lineSwitch, 418)).toBeCloseTo(418, 5);
  });

  it("returns no load current for three-winding transformers and bus couplers", () => {
    expect(switchLoadCurrentA(makeSwitch({ element_type: "transformer3w", element: "x", bus: "bus-11" }), grid, lf)).toBeNull();
    expect(switchLoadCurrentA(makeSwitch({ element_type: "bus", element: "bus-a", bus: "bus-11" }), grid, lf)).toBeNull();
  });
});

describe("breaker catalogue names", () => {
  it("has no name that contradicts its own ratings", () => {
    const catalog = JSON.parse(
      readFileSync(new URL("../../../../standards/packs/pack-iec-global/catalog/breakers.json", import.meta.url), "utf8"),
    ) as Array<Record<string, unknown>>;
    for (const record of catalog) {
      expect(switchNameIssue(record), `${String(record.id)}: ${switchNameIssue(record)}`).toBeNull();
    }
  });
});