import { describe, expect, it } from "vitest";
import { updateProperty } from "../app/helpers";
import { TRANSFORMER3W_FIELDS } from "./fields";
import {
  checkTransformer3W,
  clockShift3W,
  readTransformer3WField,
  tapVoltages3W,
  transformer3wPairs,
} from "./transformer3w";
import type { Bus, Transformer3W } from "./voltgrid";
import type { Grid } from "./flow";

const byKey = (key: string) => TRANSFORMER3W_FIELDS.find((def) => def.key === key)!;

const buses: Bus[] = [
  { id: "bus-hv", vn_kv: 11 },
  { id: "bus-mv", vn_kv: 0.415 },
  { id: "bus-lv", vn_kv: 0.415 },
];

const validTx: Transformer3W = {
  id: "t3",
  name: "T3",
  hv_bus: "bus-hv",
  mv_bus: "bus-mv",
  lv_bus: "bus-lv",
  sn_hv_mva: 10,
  sn_mv_mva: 10,
  sn_lv_mva: 5,
  vn_hv_kv: 11,
  vn_mv_kv: 0.415,
  vn_lv_kv: 0.415,
  vk_hv_percent: 10,
  vkr_hv_percent: 0.5,
  vk_mv_percent: 8,
  vkr_mv_percent: 0.4,
  vk_lv_percent: 12,
  vkr_lv_percent: 0.6,
  vector_group: "YNyn0d5",
  shift_mv_degree: 0,
  shift_lv_degree: 150,
  tap_side: "lv",
  tap_neutral: 0,
  tap_min: -2,
  tap_max: 2,
  tap_pos: 0,
  tap_step_percent: 2.5,
  pfe_kw: 2,
  i0_percent: 0.5,
  in_service: true,
};

const grid = { buses, transformers3w: [validTx] } as unknown as Grid;

describe("clockShift3W", () => {
  it("derives both clock angles from the three winding notations", () => {
    expect(clockShift3W("YNyn0d5")).toEqual({ mv: 0, lv: 150 });
    expect(clockShift3W("YNyn0d11")).toEqual({ mv: 0, lv: 330 });
    expect(clockShift3W("YNyd11")).toEqual({ mv: 0, lv: 330 });
    expect(clockShift3W("YNynyn0")).toEqual({ mv: 0, lv: 0 });
    expect(clockShift3W("YNyn1d0")).toEqual({ mv: 30, lv: 0 });
  });

  it("returns null when the notation has fewer than three windings", () => {
    expect(clockShift3W("Dyn11")).toBeNull();
    expect(clockShift3W("Dyn")).toBeNull();
    expect(clockShift3W("")).toBeNull();
  });
});

describe("readTransformer3WField", () => {
  it("works out a missing phase shift from the vector group", () => {
    const noShifts = { ...validTx, shift_mv_degree: undefined, shift_lv_degree: undefined };
    expect(readTransformer3WField(noShifts, byKey("shift_mv_degree"))).toBe(0);
    expect(readTransformer3WField(noShifts, byKey("shift_lv_degree"))).toBe(150);
  });
});

describe("transformer3wPairs", () => {
  it("lists the three pairs with X and X/R derived from Z and R", () => {
    const pairs = transformer3wPairs(validTx);
    expect(pairs.map((pair) => pair.label)).toEqual(["HV–MV", "MV–LV", "HV–LV"]);
    expect(pairs[0].vk).toBe(10);
    expect(pairs[0].vkr).toBe(0.5);
    expect(pairs[0].x).toBeCloseTo(Math.sqrt(100 - 0.25), 9);
    expect(pairs[0].xr).toBeCloseTo(Math.sqrt(100 - 0.25) / 0.5, 9);
    expect(pairs[2].vk).toBe(12);
  });
});

describe("tapVoltages3W", () => {
  const base = {
    vn_hv_kv: 11,
    vn_mv_kv: 0.415,
    vn_lv_kv: 0.415,
    tap_neutral: 0,
    tap_step_percent: 2.5,
  };

  it("applies the tap on the configured side only", () => {
    const lvTap = tapVoltages3W({ ...base, tap_side: "lv", tap_pos: -2 });
    expect(lvTap.hv).toBe(11);
    expect(lvTap.mv).toBe(0.415);
    expect(lvTap.lv).toBeCloseTo(0.415 * 0.95, 9);

    const mvTap = tapVoltages3W({ ...base, tap_side: "mv", tap_pos: 1 });
    expect(mvTap.hv).toBe(11);
    expect(mvTap.mv).toBeCloseTo(0.415 * 1.025, 9);
    expect(mvTap.lv).toBe(0.415);

    const hvTap = tapVoltages3W({ ...base, tap_side: "hv", tap_pos: 1 });
    expect(hvTap.hv).toBeCloseTo(11.275, 9);
    expect(hvTap.mv).toBe(0.415);
    expect(hvTap.lv).toBe(0.415);
  });
});

describe("checkTransformer3W", () => {
  it("accepts a valid transformer with no errors or warnings", () => {
    expect(checkTransformer3W(validTx, buses)).toEqual({ errors: {}, warnings: [] });
  });

  it("requires three distinct buses", () => {
    expect(checkTransformer3W({ ...validTx, mv_bus: "bus-hv" }, buses).errors.mv_bus).toBeDefined();
    expect(checkTransformer3W({ ...validTx, lv_bus: "bus-mv" }, buses).errors.lv_bus).toBeDefined();
  });

  it("rejects a resistive part above its short-circuit voltage", () => {
    expect(checkTransformer3W({ ...validTx, vkr_hv_percent: 11 }, buses).errors.vkr_hv_percent).toBeDefined();
    expect(checkTransformer3W({ ...validTx, vkr_lv_percent: 13 }, buses).errors.vkr_lv_percent).toBeDefined();
  });

  it("checks the tap range, neutral and position", () => {
    expect(checkTransformer3W({ ...validTx, tap_min: 3 }, buses).errors.tap_max).toBeDefined();
    expect(checkTransformer3W({ ...validTx, tap_neutral: 4 }, buses).errors.tap_neutral).toBeDefined();
    expect(checkTransformer3W({ ...validTx, tap_pos: -3 }, buses).errors.tap_pos).toBeDefined();
  });

  it("keeps zero-sequence pairs together and within their voltage", () => {
    expect(checkTransformer3W({ ...validTx, vk0_hv_percent: 9 }, buses).errors.vkr0_hv_percent).toBeDefined();
    expect(checkTransformer3W({ ...validTx, vk0_lv_percent: 11, vkr0_lv_percent: 12 }, buses).errors.vkr0_lv_percent).toBeDefined();
  });

  it("warns on mismatched shifts and voltage ratios", () => {
    const shifted = checkTransformer3W({ ...validTx, shift_lv_degree: 30 }, buses);
    expect(shifted.errors).toEqual({});
    expect(shifted.warnings.join(" ")).toMatch(/do not match the vector group/);

    const hvMismatch = checkTransformer3W({ ...validTx, vn_hv_kv: 13.5 }, buses);
    expect(hvMismatch.warnings.join(" ")).toMatch(/\bHV\b/);
  });

  it("notes a tap changer with a zero step but a position", () => {
    const checked = checkTransformer3W({ ...validTx, tap_step_percent: 0, tap_pos: 3 }, buses);
    expect(checked.errors).toEqual({});
    expect(checked.warnings.join(" ")).toMatch(/No tap changer/);
  });
});

describe("updateProperty for a three-winding transformer", () => {
  it("derives both phase shifts when the vector group changes", () => {
    const updated = updateProperty(grid, "transformer3w", "t3", "vector_group", "YNyn0d11");
    expect(updated.transformers3w![0].vector_group).toBe("YNyn0d11");
    expect(updated.transformers3w![0].shift_mv_degree).toBe(0);
    expect(updated.transformers3w![0].shift_lv_degree).toBe(330);
  });

  it("drops the assumed mark when the vector group is edited and keeps other tags", () => {
    const imported = {
      ...grid,
      transformers3w: [{ ...grid.transformers3w![0], vector_group: "Yy0d5", tags: { vector_group_assumed: "Yy0d5", source: "raw" } }],
    } as typeof grid;
    const unit = updateProperty(imported, "transformer3w", "t3", "vector_group", "YNyn0d11").transformers3w![0];
    expect((unit as { tags?: unknown }).tags).toEqual({ source: "raw" });
    const other = updateProperty(imported, "transformer3w", "t3", "tap_pos", "1").transformers3w![0];
    expect((other as { tags?: unknown }).tags).toEqual({ vector_group_assumed: "Yy0d5", source: "raw" });
  });

  it("accepts an in-range tap position and refuses one outside it", () => {
    expect(updateProperty(grid, "transformer3w", "t3", "tap_pos", "1").transformers3w![0].tap_pos).toBe(1);
    expect(updateProperty(grid, "transformer3w", "t3", "tap_pos", "3")).toBe(grid);
  });

  it("refuses an impedance edit that breaks the resistive-part rule", () => {
    expect(updateProperty(grid, "transformer3w", "t3", "vk_hv_percent", "0.1")).toBe(grid);
  });

  it("clears an optional earth-fault value to null", () => {
    const cleared = updateProperty(grid, "transformer3w", "t3", "vk0_hv_percent", "");
    expect(cleared.transformers3w![0].vk0_hv_percent).toBeNull();
  });
});