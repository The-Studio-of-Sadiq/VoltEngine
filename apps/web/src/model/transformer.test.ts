import { describe, expect, it } from "vitest";
import { specsFor, updateProperty } from "../app/helpers";
import { fieldError, TRANSFORMER_FIELDS } from "./fields";
import type { Grid } from "./flow";
import {
  changedFromCatalogue,
  checkTransformer,
  clockShift,
  fromCatalogue,
  tapVoltages,
  transformerPatch,
  vectorGroupAssumed,
} from "./transformer";
import type { Bus, Transformer2W } from "./voltgrid";

const byKey = (key: string) => TRANSFORMER_FIELDS.find((def) => def.key === key)!;

const buses: Bus[] = [
  { id: "bus-hv", vn_kv: 11 },
  { id: "bus-lv", vn_kv: 0.4 },
];

const validTx: Transformer2W = {
  id: "tr-1",
  name: "TR-1",
  hv_bus: "bus-hv",
  lv_bus: "bus-lv",
  sn_mva: 1,
  vn_hv_kv: 11,
  vn_lv_kv: 0.415,
  vk_percent: 5,
  vkr_percent: 1.1,
  pfe_kw: 1.7,
  i0_percent: 0.4,
  vector_group: "Dyn11",
  shift_degree: 330,
  tap_side: "hv",
  tap_neutral: 0,
  tap_min: -2,
  tap_max: 2,
  tap_pos: 0,
  tap_step_percent: 2.5,
  parallel: 1,
  in_service: true,
};

describe("fieldError", () => {
  it("checks required, above, min, and integer constraints", () => {
    expect(fieldError(byKey("sn_mva"), 0)).not.toBeNull();
    expect(fieldError(byKey("sn_mva"), -1)).not.toBeNull();
    expect(fieldError(byKey("sn_mva"), 0.1)).toBeNull();
    expect(fieldError(byKey("vkr_percent"), 0)).toBeNull();
    expect(fieldError(byKey("vkr_percent"), -0.01)).not.toBeNull();
    expect(fieldError(byKey("parallel"), 1.5)).not.toBeNull();
    expect(fieldError(byKey("parallel"), 0)).not.toBeNull();
    expect(fieldError(byKey("parallel"), 2)).toBeNull();
    expect(fieldError(byKey("sn_mva"), "abc")).not.toBeNull();
    expect(fieldError(byKey("sn_mva"), "")).not.toBeNull();
    expect(fieldError(byKey("vk0_percent"), null)).toBeNull();
    expect(fieldError(byKey("vk0_percent"), "")).toBeNull();
  });
});

describe("clockShift", () => {
  it("converts trailing clock hour 0-11 to degrees and rejects others", () => {
    expect(clockShift("Dyn11")).toBe(330);
    expect(clockShift("Dyn1")).toBe(30);
    expect(clockShift("Dyn5")).toBe(150);
    expect(clockShift("Yyn0")).toBe(0);
    expect(clockShift("YNyn0")).toBe(0);
    expect(clockShift("Dyn12")).toBeNull();
    expect(clockShift("Dyn")).toBeNull();
    expect(clockShift("Dyn-1")).toBeNull();
    expect(clockShift("")).toBeNull();
  });
});

describe("fromCatalogue", () => {
  it("maps standard transformer fields and -5..+5 % in 2.5 % steps", () => {
    const mapped = fromCatalogue({
      id: "tx-1000",
      sn_mva: 1,
      vn_hv_kv: 11,
      vn_lv_kv: 0.415,
      vk_percent: 5,
      vkr_percent: 1.1,
      pfe_kw: 1.7,
      i0_percent: 0.4,
      vector_group: "Dyn11",
      tap_range: { min_percent: -5, max_percent: 5, step_percent: 2.5 },
    });
    expect(mapped).toEqual({
      catalog_ref: "tx-1000",
      sn_mva: 1,
      vn_hv_kv: 11,
      vn_lv_kv: 0.415,
      vk_percent: 5,
      vkr_percent: 1.1,
      pfe_kw: 1.7,
      i0_percent: 0.4,
      vector_group: "Dyn11",
      shift_degree: 330,
      tap_side: "hv",
      tap_step_percent: 2.5,
      tap_neutral: 0,
      tap_min: -2,
      tap_max: 2,
      tap_pos: 0,
    });
  });

  it("maps -10..+10 % in 1.25 % steps to -8..+8", () => {
    const mapped = fromCatalogue({
      id: "tx-reg",
      sn_mva: 10,
      vn_hv_kv: 33,
      vn_lv_kv: 11,
      vk_percent: 8,
      vkr_percent: 0.8,
      pfe_kw: 0,
      i0_percent: 0,
      vector_group: "YNd1",
      shift_degree: 30,
      tap_range: { min_percent: -10, max_percent: 10, step_percent: 1.25 },
    });
    expect(mapped.tap_min).toBe(-8);
    expect(mapped.tap_max).toBe(8);
    expect(mapped.tap_neutral).toBe(0);
    expect(mapped.tap_pos).toBe(0);
    expect(mapped.tap_step_percent).toBe(1.25);
  });

  it("omits all tap keys when tap_range is missing or step is not positive", () => {
    const noRange = fromCatalogue({ id: "tx-no-tap", sn_mva: 0.5, vn_hv_kv: 12.47, vn_lv_kv: 0.48, vk_percent: 5, vkr_percent: 0.9 });
    expect("tap_side" in noRange).toBe(false);
    expect("tap_min" in noRange).toBe(false);
    expect("tap_step_percent" in noRange).toBe(false);

    const zeroStep = fromCatalogue({ id: "tx-zero", tap_range: { min_percent: -5, max_percent: 5, step_percent: 0 } });
    expect(Object.keys(zeroStep)).toEqual(["catalog_ref"]);
  });

  it("skips invalid signs, NaN, and undefined values", () => {
    const mapped = fromCatalogue({
      id: "tx-bad",
      sn_mva: 0,
      vn_hv_kv: -11,
      vn_lv_kv: Number.NaN,
      vk_percent: Number.POSITIVE_INFINITY,
      vkr_percent: -0.1,
      pfe_kw: 0,
      i0_percent: undefined,
      shift_degree: Number.NaN,
    });
    expect(mapped).toEqual({ catalog_ref: "tx-bad", pfe_kw: 0 });
    expect(Object.values(mapped).some((v) => v === undefined || Number.isNaN(v))).toBe(false);
  });
});

describe("changedFromCatalogue", () => {
  const rec = {
    id: "tx-1000",
    sn_mva: 1,
    vn_hv_kv: 11,
    vn_lv_kv: 0.415,
    vk_percent: 5,
    vkr_percent: 1.1,
    pfe_kw: 0,
    i0_percent: 0,
    vector_group: "Dyn11",
    shift_degree: 330,
    tap_range: { min_percent: -5, max_percent: 5, step_percent: 2.5 },
  };

  it("ignores catalog_ref and tap_pos, uses fallbacks, and honours 1e-9 relative tolerance", () => {
    const minimal: Partial<Transformer2W> = {
      id: "tr-1",
      hv_bus: "bus-hv",
      lv_bus: "bus-lv",
      sn_mva: 1 + 5e-10,
      vn_hv_kv: 11,
      vn_lv_kv: 0.415,
      vk_percent: 5,
      vkr_percent: 1.1,
      tap_min: -2,
      tap_max: 2,
      tap_step_percent: 2.5,
      tap_pos: 2,
      catalog_ref: "other-id",
    };
    expect(changedFromCatalogue(minimal, rec)).toEqual([]);

    const edited = { ...minimal, vk_percent: 5.5 };
    expect(changedFromCatalogue(edited, rec)).toEqual([{ key: "vk_percent", now: 5.5, type: 5 }]);
  });
});

describe("checkTransformer", () => {
  it("accepts a valid transformer with no errors or warnings", () => {
    expect(checkTransformer(validTx, buses)).toEqual({ errors: {}, warnings: [] });
  });

  it("detects cross-field errors", () => {
    expect(checkTransformer({ ...validTx, lv_bus: "bus-hv" }, buses).errors.lv_bus).toBeDefined();
    expect(checkTransformer({ ...validTx, vkr_percent: 6 }, buses).errors.vkr_percent).toBeDefined();
    expect(checkTransformer({ ...validTx, vk0_percent: 5, vkr0_percent: null }, buses).errors.vkr0_percent).toBeDefined();
    expect(checkTransformer({ ...validTx, vk0_percent: null, vkr0_percent: 1 }, buses).errors.vk0_percent).toBeDefined();
    expect(checkTransformer({ ...validTx, vk0_percent: 4, vkr0_percent: 5 }, buses).errors.vkr0_percent).toBeDefined();
    expect(checkTransformer({ ...validTx, tap_min: 3, tap_max: 2 }, buses).errors.tap_max).toBeDefined();
    expect(checkTransformer({ ...validTx, tap_neutral: 4 }, buses).errors.tap_neutral).toBeDefined();
    expect(checkTransformer({ ...validTx, tap_pos: -3 }, buses).errors.tap_pos).toBeDefined();
  });

  it("warns on >20% voltage mismatch naming the side, and shift modulo 360", () => {
    const hvMismatch = checkTransformer({ ...validTx, vn_hv_kv: 13.5 }, buses);
    expect(hvMismatch.errors).toEqual({});
    expect(hvMismatch.warnings).toHaveLength(1);
    expect(hvMismatch.warnings[0]).toMatch(/\bHV\b/);

    const lvMismatch = checkTransformer({ ...validTx, vn_lv_kv: 0.6 }, buses);
    expect(lvMismatch.warnings).toHaveLength(1);
    expect(lvMismatch.warnings[0]).toMatch(/\bLV\b/);

    // Exactly 20% (11 * 1.2 = 13.2) is within 20%, not more than 20% away
    expect(checkTransformer({ ...validTx, vn_hv_kv: 13.2 }, buses).warnings).toEqual([]);

    // -30 deg === 330 deg mod 360 -> no warning
    expect(checkTransformer({ ...validTx, shift_degree: -30 }, buses).warnings).toEqual([]);
    // 360 deg === 0 deg mod 360 for Yyn0 -> no warning
    expect(checkTransformer({ ...validTx, vector_group: "Yyn0", shift_degree: 360 }, buses).warnings).toEqual([]);
    // Mismatched shift -> warning
    const shiftMismatch = checkTransformer({ ...validTx, shift_degree: 30 }, buses);
    expect(shiftMismatch.warnings).toHaveLength(1);
  });
});

describe("tapVoltages", () => {
  it("applies tap factor on the configured tap side", () => {
    const hvTap = tapVoltages({ vn_hv_kv: 11, vn_lv_kv: 0.415, tap_side: "hv", tap_pos: 1, tap_neutral: 0, tap_step_percent: 2.5 });
    expect(hvTap.hv).toBeCloseTo(11.275, 9);
    expect(hvTap.lv).toBe(0.415);
    const lvTap = tapVoltages({ vn_hv_kv: 11, vn_lv_kv: 0.4, tap_side: "lv", tap_pos: -2, tap_neutral: 0, tap_step_percent: 2.5 });
    expect(lvTap.hv).toBe(11);
    expect(lvTap.lv).toBeCloseTo(0.38, 9);
  });
});

describe("transformer quick view helpers", () => {
  const grid = {
    id: "g",
    buses,
    lines: [{ id: "ln-1", from_bus: "bus-hv", to_bus: "bus-lv", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 }],
    transformers: [{ id: "tr-1", hv_bus: "bus-hv", lv_bus: "bus-lv", sn_mva: 1, vn_hv_kv: 11, vn_lv_kv: 0.4, vk_percent: 5, vkr_percent: 1 }],
  } as unknown as Grid;

  it("exposes quick transformer fields in order with fallbacks and hides per-km reliability off lines", () => {
    const trSpecs = specsFor("transformer", grid.transformers![0]);
    expect(trSpecs.map((s) => s.key)).toEqual([
      "name", "hv_bus", "lv_bus", "vn_hv_kv", "vn_lv_kv", "sn_mva", "vk_percent", "vkr_percent", "tap_pos",
      "reliability_failure_rate_per_year", "reliability_repair_time_h", "reliability_switching_time_h",
    ]);
    expect(trSpecs.find((s) => s.key === "tap_pos")?.value).toBe(0);
    expect(specsFor("line", grid.lines![0]).some((s) => s.key === "reliability_failure_rate_per_km_year")).toBe(true);
    expect(specsFor("bus", grid.buses![0]).some((s) => s.key === "reliability_failure_rate_per_km_year")).toBe(false);
  });

  it("refuses invalid edits and derives shift_degree when vector_group changes", () => {
    expect(updateProperty(grid, "transformer", "tr-1", "sn_mva", "0")).toBe(grid);
    expect(updateProperty(grid, "transformer", "tr-1", "tap_pos", "1.5")).toBe(grid);
    expect(updateProperty(grid, "transformer", "tr-1", "reliability_repair_time_h", "-2")).toBe(grid);

    const updated = updateProperty(grid, "transformer", "tr-1", "vector_group", "Dyn5");
    expect(updated.transformers![0].vector_group).toBe("Dyn5");
    expect(updated.transformers![0].shift_degree).toBe(150);

    const clearedRel = updateProperty(grid, "transformer", "tr-1", "reliability_repair_time_h", "");
    expect(clearedRel.transformers![0].reliability?.repair_time_h).toBeNull();
  });

  it("refuses a value that breaks a rule between fields, but not over a fault the file already had", () => {
    expect(updateProperty(grid, "transformer", "tr-1", "tap_pos", "1")).toBe(grid); // no tap range
    expect(updateProperty(grid, "transformer", "tr-1", "vk_percent", "0.5")).toBe(grid); // below the resistive part
    const old = { ...grid, transformers: [{ ...grid.transformers![0], tap_pos: 3 }] } as Grid;
    expect(updateProperty(old, "transformer", "tr-1", "sn_mva", "2").transformers![0].sn_mva).toBe(2);
  });

  it("accepts a rarer vector group, and works out a missing phase shift as the solver does", () => {
    expect(checkTransformer({ ...validTx, vector_group: "Dyn7", shift_degree: 210 }, buses).errors).toEqual({});
    const noShift = { ...validTx, vector_group: "Yyn0" };
    delete noShift.shift_degree;
    expect(checkTransformer(noShift, buses).warnings).toEqual([]);
    expect(clockShift("YNd 1")).toBe(30);
  });
});

describe("vectorGroupAssumed", () => {
  it("reports true only when vector_group_assumed tag matches vector_group", () => {
    expect(vectorGroupAssumed(validTx)).toBe(false);
    expect(vectorGroupAssumed({ ...validTx, tags: {} })).toBe(false);
    expect(vectorGroupAssumed({ ...validTx, tags: { vector_group_assumed: "Dyn11" } })).toBe(true);
    expect(vectorGroupAssumed({ ...validTx, tags: { vector_group_assumed: "Yy0" } })).toBe(false);
    expect(vectorGroupAssumed({ tags: { vector_group_assumed: "Dyn11" } })).toBe(true);
  });
});

describe("transformerPatch", () => {
  it("strips vector_group_confirmed and clears vector_group_assumed when confirmed or vector_group changes", () => {
    const assumedTx: Transformer2W = {
      ...validTx,
      tags: { vector_group_assumed: "Dyn11", source: "raw" },
    };

    const confirmedPatch = { vector_group_confirmed: true };
    expect(transformerPatch(assumedTx, confirmedPatch)).toEqual({ tags: { source: "raw" } });
    expect(confirmedPatch).toEqual({ vector_group_confirmed: true });
    expect(assumedTx.tags).toEqual({ vector_group_assumed: "Dyn11", source: "raw" });

    expect(transformerPatch(assumedTx, { vector_group: "Yyn0", shift_degree: 0 })).toEqual({
      vector_group: "Yyn0",
      shift_degree: 0,
      tags: { source: "raw" },
    });

    expect(transformerPatch(assumedTx, { vector_group_confirmed: false, sn_mva: 2 })).toEqual({
      sn_mva: 2,
    });

    expect(transformerPatch({ ...validTx, tags: { source: "raw" } }, { vector_group_confirmed: true })).toEqual({});
    expect(transformerPatch(validTx, { vector_group: "Yyn0" })).toEqual({ vector_group: "Yyn0" });
  });
});
