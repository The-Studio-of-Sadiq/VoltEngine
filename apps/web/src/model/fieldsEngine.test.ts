import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  BUS_FIELDS,
  EXTERNAL_GRID_FIELDS,
  GENERATOR_FIELDS,
  LINE_FIELDS,
  LOAD_FIELDS,
  MOTOR_FIELDS,
  PV_FIELDS,
  SHUNT_FIELDS,
  STORAGE_FIELDS,
  SWITCH_FIELDS,
  TRANSFORMER3W_FIELDS,
  TRANSFORMER_FIELDS,
  type FieldDef,
} from "./fields";

type JsonSchemaProp = {
  type?: string;
  enum?: string[];
  minimum?: number;
  exclusiveMinimum?: number;
  maximum?: number;
  anyOf?: JsonSchemaProp[];
};

type SchemaDoc = {
  $defs: Record<string, { properties: Record<string, JsonSchemaProp> }>;
};

const schema = JSON.parse(
  readFileSync(new URL("../../../../standards/schemas/voltgrid.v1.schema.json", import.meta.url), "utf8"),
) as SchemaDoc;

const MODEL_FIELD_LISTS: Array<[string, FieldDef[]]> = [
  ["Transformer2W", TRANSFORMER_FIELDS],
  ["Transformer3W", TRANSFORMER3W_FIELDS],
  ["Line", LINE_FIELDS],
  ["ExternalGrid", EXTERNAL_GRID_FIELDS],
  ["Motor", MOTOR_FIELDS],
  ["Load", LOAD_FIELDS],
  ["StaticGenerator", PV_FIELDS],
  ["Storage", STORAGE_FIELDS],
  ["Shunt", SHUNT_FIELDS],
  ["Bus", BUS_FIELDS],
  ["Switch", SWITCH_FIELDS],
  ["Generator", GENERATOR_FIELDS],
];

/**
 * Explicit justified exceptions where the editor UI constraints differ from voltgrid.v1.schema.json.
 * Keys are `${modelName}.${fieldKey}`.
 */
const NULLABILITY_EXCEPTIONS: Record<string, string> = {
  "Transformer2W.tap_side": "Schema allows null when no tap changer is fitted, but the editor keeps a valid winding choice with fallback 'hv'.",
  "Transformer3W.tap_side": "Schema allows null when no tap changer is fitted, but the editor keeps a valid winding choice with fallback 'hv'.",
};

const LIMIT_EXCEPTIONS: Record<string, { min?: number; above?: number; max?: number; reason: string }> = {
  "ExternalGrid.va_degree": {
    min: -180,
    max: 180,
    reason: "Schema uses plain float; editor enforces physical phase-angle bounds [-180, 180] degrees.",
  },
  "Line.endtemp_degree": {
    above: 0,
    max: 300,
    reason: "Schema enforces gt=0; editor adds a 300 °C physical upper bound for conductor temperature.",
  },
};

function unwrapSchemaProp(prop: JsonSchemaProp): { nullable: boolean; base: JsonSchemaProp } {
  if (!prop.anyOf) return { nullable: false, base: prop };
  const nullable = prop.anyOf.some((branch) => branch.type === "null");
  const base = prop.anyOf.find((branch) => branch.type !== "null") ?? prop;
  return { nullable, base };
}

describe("field lists match voltgrid.v1.schema.json", () => {
  it("matches nullability, enum options, and numeric bounds for every field list", () => {
    const usedNullabilityExceptions = new Set<string>();
    const usedLimitExceptions = new Set<string>();

    for (const [modelName, fields] of MODEL_FIELD_LISTS) {
      const modelProps = schema.$defs[modelName]?.properties;
      expect(modelProps, `missing schema def ${modelName}`).toBeDefined();
      const relProps = schema.$defs.ReliabilityData.properties;

      for (const def of fields) {
        const id = `${modelName}.${def.key}`;
        const rawProp = def.key.startsWith("reliability.")
          ? relProps[def.key.slice("reliability.".length)]
          : modelProps[def.key];
        expect(rawProp, `missing schema property ${id}`).toBeDefined();

        const { nullable, base } = unwrapSchemaProp(rawProp);

        if (NULLABILITY_EXCEPTIONS[id]) {
          usedNullabilityExceptions.add(id);
          expect(Boolean(def.optional), `${id} exception no longer applies`).toBe(false);
          expect(nullable, `${id} exception no longer applies`).toBe(true);
        } else {
          expect(Boolean(def.optional), `${id} optional vs schema nullable`).toBe(nullable);
        }

        if (base.enum) {
          const optionIds = (def.options ?? []).map(([optId]) => optId).filter((optId) => optId !== "");
          expect([...optionIds].sort(), `${id} enum options`).toEqual([...base.enum].sort());
          if ((def.options ?? []).some(([optId]) => optId === "")) {
            expect(nullable, `${id} has '' option so schema must be nullable`).toBe(true);
          }
        }

        const limitException = LIMIT_EXCEPTIONS[id];
        if (limitException) {
          usedLimitExceptions.add(id);
          expect(def.min, `${id} min`).toBe(limitException.min);
          expect(def.above, `${id} above`).toBe(limitException.above);
          expect(def.max, `${id} max`).toBe(limitException.max);
        } else {
          expect(def.above, `${id} above vs schema exclusiveMinimum`).toBe(base.exclusiveMinimum);
          expect(def.min, `${id} min vs schema minimum`).toBe(base.minimum);
          expect(def.max, `${id} max vs schema maximum`).toBe(base.maximum);
        }
      }
    }

    expect([...usedNullabilityExceptions].sort()).toEqual(Object.keys(NULLABILITY_EXCEPTIONS).sort());
    expect([...usedLimitExceptions].sort()).toEqual(Object.keys(LIMIT_EXCEPTIONS).sort());
  });
});
