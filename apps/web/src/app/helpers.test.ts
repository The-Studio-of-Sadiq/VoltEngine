import { describe, expect, it } from "vitest";
import type { Grid } from "../model/flow";
import { errorDetail, updateProperty } from "./helpers";

describe("errorDetail", () => {
  it("shows the engine's reasons as plain text", () => {
    expect(errorDetail({ detail: "No supply." }, "x")).toBe("No supply.");
    expect(errorDetail({ detail: { errors: ["Fault level missing: g1.", "Add a source."] } }, "x")).toBe("Fault level missing: g1. Add a source.");
    expect(errorDetail({ detail: { errors: [{ msg: "Unknown format" }] } }, "x")).toBe("Unknown format");
    expect(errorDetail({ detail: [{ loc: ["body", "t_end_s"], msg: "must be above 0" }] }, "x")).toBe("t_end_s: must be above 0");
    expect(errorDetail({ detail: { code: 5 } }, "x")).toBe('{"code":5}');
    expect(errorDetail(null, "HTTP 500")).toBe("HTTP 500");
  });
});

describe("updateProperty", () => {
  it("drops the assumed mark when the vector group is edited and keeps other tags", () => {
    const grid = {
      buses: [{ id: "h", vn_kv: 110 }, { id: "l", vn_kv: 20 }],
      transformers: [{
        id: "t", hv_bus: "h", lv_bus: "l", sn_mva: 40, vn_hv_kv: 110, vn_lv_kv: 20, vk_percent: 10, vkr_percent: 0.5,
        vector_group: "Yy0", shift_degree: 0, tags: { vector_group_assumed: "Yy0", oltc: "true" },
      }],
    } as unknown as Grid;
    const unit = updateProperty(grid, "transformer", "t", "vector_group", "Dyn11").transformers![0] as unknown as Record<string, unknown>;
    expect(unit).toMatchObject({ vector_group: "Dyn11", shift_degree: 330 });
    expect(unit.tags).toEqual({ oltc: "true" });
  });
});
