import { describe, expect, it } from "vitest";
import { readLineField } from "./cableEditor";
import {
  applyMapped,
  buildDraft,
  draftAsItem,
  draftPatch,
  formatPreviewValue,
  parseValue,
  previewRows,
} from "./draft";
import { BUS_FIELDS, LINE_FIELDS, LOAD_FIELDS, SWITCH_FIELDS, TRANSFORMER_FIELDS, type FieldDef } from "./fields";
import { readTransformerField } from "./transformer";
import type { Line, Transformer2W } from "./voltgrid";

const numDef: FieldDef = {
  key: "vk_percent",
  label: "Short-circuit voltage",
  unit: "%",
  tab: "Impedance",
  kind: "number",
  help: "",
  usedIn: [],
};

const flagDef: FieldDef = {
  key: "in_service",
  label: "In service",
  tab: "Rating",
  kind: "flag",
  fallback: true,
  help: "",
  usedIn: [],
};

describe("parseValue", () => {
  it("parses blank, numeric, invalid text and flag inputs", () => {
    expect(parseValue(numDef, "")).toBeNull();
    expect(parseValue(numDef, "   ")).toBeNull();
    expect(parseValue(numDef, " 6.25 ")).toBe(6.25);
    expect(parseValue(numDef, "abc")).toBe("abc");
    expect(parseValue(flagDef, true)).toBe(true);
    expect(parseValue(flagDef, false)).toBe(false);
  });

  it("returns null for empty optional choice/text fields and preserves empty string for non-optional text", () => {
    const instrumentDef = SWITCH_FIELDS.find((d) => d.key === "instrument")!;
    const zoneDef = BUS_FIELDS.find((d) => d.key === "zone")!;
    const nameDef = LOAD_FIELDS.find((d) => d.key === "name")!;

    expect(parseValue(instrumentDef, "")).toBeNull();
    expect(parseValue(instrumentDef, "CT")).toBe("CT");
    expect(parseValue(zoneDef, "")).toBeNull();
    expect(parseValue(zoneDef, "   ")).toBeNull();
    expect(parseValue(zoneDef, "Zone A")).toBe("Zone A");
    expect(parseValue(nameDef, "")).toBe("");
  });
});

describe("buildDraft", () => {
  it("preserves transformer fallback behaviour via readTransformerField", () => {
    const tx = {
      id: "tr-1",
      hv_bus: "b1",
      lv_bus: "b2",
      sn_mva: 1,
      vn_hv_kv: 11,
      vn_lv_kv: 0.4,
      vk_percent: 6,
      vkr_percent: 1,
      vector_group: "Dyn5",
      vk0_percent: null,
    } as Transformer2W;

    const draft = buildDraft(tx, TRANSFORMER_FIELDS, readTransformerField);
    expect(draft.values.parallel).toBe("1");
    expect(draft.values.vector_group).toBe("Dyn5");
    expect(draft.values.shift_degree).toBe("150");
    expect(draft.values.tap_side).toBe("hv");
    expect(draft.values.in_service).toBe(true);
    expect(draft.values.vk0_percent).toBe("");
    expect(draft.catalog_ref).toBeNull();
  });

  it("preserves line fallback behaviour and leaves c0 empty", () => {
    const line = {
      id: "line-1",
      from_bus: "b1",
      to_bus: "b2",
      length_km: 0.5,
      r_ohm_per_km: 0.1,
      x_ohm_per_km: 0.08,
      max_i_ka: 0.4,
      c0_nf_per_km: null,
    } as Line;

    const draft = buildDraft(line, LINE_FIELDS, readLineField);
    expect(draft.values.kind).toBe("");
    expect(draft.values.parallel).toBe("1");
    expect(draft.values.in_service).toBe(true);
    expect(draft.values.c_nf_per_km).toBe("0");
    expect(draft.values.c0_nf_per_km).toBe("");
    expect(draft.values.r0_ohm_per_km).toBe("");
  });
});

describe("draftPatch", () => {
  const fields: FieldDef[] = [
    numDef,
    flagDef,
    {
      key: "reliability.repair_time_h",
      label: "Repair time",
      unit: "h",
      tab: "Reliability",
      kind: "number",
      optional: true,
      help: "",
      usedIn: [],
    },
    {
      key: "reliability.failure_rate_per_year",
      label: "Failure rate",
      unit: "failures/year",
      tab: "Reliability",
      kind: "number",
      optional: true,
      help: "",
      usedIn: [],
    },
  ];

  const baseDraft = () => ({
    catalog_ref: "cat-1",
    values: {
      vk_percent: "1",
      in_service: true,
      "reliability.repair_time_h": "8",
      "reliability.failure_rate_per_year": "",
    },
  });

  it("reports changed=false when nothing changed or when 1.0 is typed over 1", () => {
    const initial = baseDraft();
    expect(draftPatch(initial, initial, fields, { repair_time_h: 8 })).toEqual({
      changed: false,
      patch: {},
    });

    const reformatted = {
      ...initial,
      values: { ...initial.values, vk_percent: "1.0" },
    };
    expect(draftPatch(reformatted, initial, fields, { repair_time_h: 8 })).toEqual({
      changed: false,
      patch: {},
    });
  });

  it("nests reliability changes into patch.reliability while keeping other reliability keys", () => {
    const initial = baseDraft();
    const edited = {
      ...initial,
      values: { ...initial.values, "reliability.repair_time_h": "12" },
    };
    const result = draftPatch(edited, initial, fields, {
      repair_time_h: 8,
      switching_time_h: 0.5,
    });
    expect(result).toEqual({
      changed: true,
      patch: {
        reliability: {
          repair_time_h: 12,
          switching_time_h: 0.5,
        },
      },
    });
  });
});

describe("applyMapped and previewRows", () => {
  it("keeps unmapped values when applying catalogue fields", () => {
    const fields = TRANSFORMER_FIELDS;
    const draft = {
      catalog_ref: null,
      values: {
        name: "TR-Custom",
        vk_percent: "5",
        vk0_percent: "4.5",
      },
    };
    const next = applyMapped(
      draft,
      { catalog_ref: "tr-type-1", vk_percent: 6 },
      fields,
    );
    expect(next.catalog_ref).toBe("tr-type-1");
    expect(next.values.vk_percent).toBe("6");
    expect(next.values.name).toBe("TR-Custom");
    expect(next.values.vk0_percent).toBe("4.5");
  });

  it("formats preview rows and skips matching numeric values", () => {
    const fields: FieldDef[] = [numDef, flagDef];
    const draftItem = draftAsItem(
      { catalog_ref: null, values: { vk_percent: "6", in_service: true } },
      fields,
    );
    const rows = previewRows(
      { catalog_ref: "c1", vk_percent: 6.00000000001, in_service: false },
      draftItem,
      fields,
      readLineField,
    );
    expect(rows).toEqual([
      { key: "in_service", label: "In service", now: "Yes", next: "No" },
    ]);
    expect(formatPreviewValue(numDef, 6.5)).toBe("6.5 %");
    expect(formatPreviewValue(numDef, null)).toBe("—");
  });
});
