import { readField } from "./draft";
import { fieldError, TRANSFORMER_FIELDS, type FieldDef } from "./fields";
import type { Bus, Transformer2W } from "./voltgrid";

const FIELD_BY_KEY = new Map(TRANSFORMER_FIELDS.map((def) => [def.key, def]));

export const CONFIRM_VECTOR_GROUP: FieldDef = {
  key: "vector_group_confirmed",
  label: "Vector group check",
  tab: "Rating",
  kind: "flag",
  fallback: false,
  flagLabels: ["Confirmed", "Assumed on import"],
  help: "Confirm that the assumed vector group matches the real transformer, or change it above.",
  usedIn: FIELD_BY_KEY.get("vector_group")?.usedIn ?? ["Earth faults"],
};

export function vectorGroupAssumed(item: Partial<Transformer2W> | Record<string, unknown>): boolean {
  const rec = item as { tags?: Record<string, string>; vector_group?: unknown };
  const assumed = rec.tags?.vector_group_assumed;
  if (!assumed) return false;
  const group = typeof rec.vector_group === "string"
    ? rec.vector_group
    : String(FIELD_BY_KEY.get("vector_group")?.fallback ?? "Dyn11");
  return assumed === group;
}

export function transformerPatch(
  item: Partial<Transformer2W> | Record<string, unknown>,
  patch: Record<string, unknown>,
): Record<string, unknown> {
  const { vector_group_confirmed: confirmed, ...rest } = patch;
  const next: Record<string, unknown> = { ...rest };
  const tags = (item as { tags?: Record<string, string> }).tags;
  if ((confirmed === true || "vector_group" in next) && tags && "vector_group_assumed" in tags) {
    const { vector_group_assumed: _, ...kept } = tags;
    next.tags = kept;
  }
  return next;
}

/** Trailing clock hour (0-11) * 30 degrees, or null when unrecognised. */
export function clockShift(vectorGroup: string): number | null {
  const match = /[A-Za-z]\s*(\d+)\s*$/.exec(vectorGroup);
  if (!match) return null;
  const hour = Number(match[1]);
  return Number.isInteger(hour) && hour >= 0 && hour <= 11 ? hour * 30 : null;
}

const finitePositive = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value) && value > 0;

const finiteNonNegative = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value) && value >= 0;

const normZero = (value: number): number => (value === 0 ? 0 : value);

export function fromCatalogue(record: Record<string, unknown>): Partial<Transformer2W> {
  const mapped: Partial<Transformer2W> = {};
  if (typeof record.id === "string" && record.id) mapped.catalog_ref = record.id;
  if (finitePositive(record.sn_mva)) mapped.sn_mva = record.sn_mva;
  if (finitePositive(record.vn_hv_kv)) mapped.vn_hv_kv = record.vn_hv_kv;
  if (finitePositive(record.vn_lv_kv)) mapped.vn_lv_kv = record.vn_lv_kv;
  if (finitePositive(record.vk_percent)) mapped.vk_percent = record.vk_percent;
  if (finiteNonNegative(record.vkr_percent)) mapped.vkr_percent = record.vkr_percent;
  if (finiteNonNegative(record.pfe_kw)) mapped.pfe_kw = record.pfe_kw;
  if (finiteNonNegative(record.i0_percent)) mapped.i0_percent = record.i0_percent;

  if (typeof record.vector_group === "string" && record.vector_group.trim()) {
    mapped.vector_group = record.vector_group;
  }
  if (typeof record.shift_degree === "number" && Number.isFinite(record.shift_degree)) {
    mapped.shift_degree = normZero(record.shift_degree);
  } else if (mapped.vector_group) {
    const derived = clockShift(mapped.vector_group);
    if (derived !== null) mapped.shift_degree = derived;
  }

  const tapRange = record.tap_range;
  if (tapRange && typeof tapRange === "object") {
    const { min_percent, max_percent, step_percent } = tapRange as Record<string, unknown>;
    if (
      typeof min_percent === "number" && Number.isFinite(min_percent) &&
      typeof max_percent === "number" && Number.isFinite(max_percent) &&
      finitePositive(step_percent) &&
      min_percent <= max_percent
    ) {
      mapped.tap_side = "hv";
      mapped.tap_step_percent = step_percent;
      mapped.tap_neutral = 0;
      mapped.tap_min = normZero(Math.round(min_percent / step_percent));
      mapped.tap_max = normZero(Math.round(max_percent / step_percent));
      mapped.tap_pos = 0;
    }
  }
  return mapped;
}

function numbersMatch(a: number, b: number): boolean {
  if (a === b) return true;
  const scale = Math.max(Math.abs(a), Math.abs(b));
  return scale > 0 && Math.abs(a - b) <= 1e-9 * scale;
}

export function readTransformerField(item: Partial<Transformer2W> | Record<string, unknown>, def: FieldDef): unknown {
  const rec = item as Record<string, unknown>;
  const raw = readField(rec, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    // The solver works a missing shift out from the vector group.
    if (def.key === "shift_degree" && typeof rec.vector_group === "string") return clockShift(rec.vector_group) ?? def.fallback;
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function changedFromCatalogue(
  item: Partial<Transformer2W> | Record<string, unknown>,
  record: Record<string, unknown>,
): Array<{ key: string; now: unknown; type: unknown }> {
  const mapped = fromCatalogue(record);
  const diffs: Array<{ key: string; now: unknown; type: unknown }> = [];
  for (const [key, typeVal] of Object.entries(mapped)) {
    if (key === "catalog_ref" || key === "tap_pos") continue;
    const def = FIELD_BY_KEY.get(key);
    const now = def ? readTransformerField(item, def) : (item as Record<string, unknown>)[key];
    const equal = typeof now === "number" && typeof typeVal === "number"
      ? numbersMatch(now, typeVal)
      : now === typeVal;
    if (!equal) diffs.push({ key, now, type: typeVal });
  }
  return diffs;
}

function parseFinite(value: unknown): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim() !== "") {
    const num = Number(value.trim());
    return Number.isFinite(num) ? num : null;
  }
  return null;
}

function isGiven(value: unknown): boolean {
  return value !== undefined && value !== null && !(typeof value === "string" && value.trim() === "");
}

export function checkTransformer(
  item: Partial<Transformer2W> | Record<string, unknown>,
  buses: Bus[],
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of TRANSFORMER_FIELDS) {
    const val = readTransformerField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const hvBusId = readTransformerField(item, FIELD_BY_KEY.get("hv_bus")!);
  const lvBusId = readTransformerField(item, FIELD_BY_KEY.get("lv_bus")!);
  if (typeof hvBusId === "string" && typeof lvBusId === "string" && hvBusId && hvBusId === lvBusId) {
    errors.lv_bus ??= "LV bus must be different from HV bus.";
  }

  const vk = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("vk_percent")!));
  const vkr = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("vkr_percent")!));
  if (vk !== null && vkr !== null && vkr > vk) {
    errors.vkr_percent ??= "Resistive part cannot exceed short-circuit voltage.";
  }

  const vk0Raw = readTransformerField(item, FIELD_BY_KEY.get("vk0_percent")!);
  const vkr0Raw = readTransformerField(item, FIELD_BY_KEY.get("vkr0_percent")!);
  const hasVk0 = isGiven(vk0Raw);
  const hasVkr0 = isGiven(vkr0Raw);
  if (hasVk0 !== hasVkr0) {
    if (hasVk0) errors.vkr0_percent ??= "Enter the zero-sequence resistive part too, or clear both.";
    else errors.vk0_percent ??= "Enter the zero-sequence voltage too, or clear both.";
  } else if (hasVk0 && hasVkr0) {
    const vk0 = parseFinite(vk0Raw);
    const vkr0 = parseFinite(vkr0Raw);
    if (vk0 !== null && vkr0 !== null && vkr0 > vk0) {
      errors.vkr0_percent ??= "Zero-sequence resistive part cannot exceed zero-sequence voltage.";
    }
  }

  const tapMin = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("tap_min")!));
  const tapMax = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("tap_max")!));
  const tapNeutral = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("tap_neutral")!));
  const tapPos = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("tap_pos")!));
  if (tapMin !== null && tapMax !== null) {
    if (tapMin > tapMax) {
      errors.tap_max ??= "Maximum tap cannot be less than minimum tap.";
    } else {
      if (tapNeutral !== null && (tapNeutral < tapMin || tapNeutral > tapMax)) {
        errors.tap_neutral ??= "Neutral tap must be between minimum and maximum tap.";
      }
      if (tapPos !== null && (tapPos < tapMin || tapPos > tapMax)) {
        errors.tap_pos ??= "Tap position must be between minimum and maximum tap.";
      }
    }
  }

  const vnHv = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("vn_hv_kv")!));
  const vnLv = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("vn_lv_kv")!));
  const hvBus = typeof hvBusId === "string" ? buses.find((bus) => bus.id === hvBusId) : undefined;
  const lvBus = typeof lvBusId === "string" ? buses.find((bus) => bus.id === lvBusId) : undefined;
  if (hvBus && hvBus.vn_kv > 0 && vnHv !== null && vnHv > 0 && Math.abs(vnHv - hvBus.vn_kv) / hvBus.vn_kv > 0.2) {
    warnings.push(`HV rated voltage (${vnHv} kV) is more than 20% away from the HV busbar (${hvBus.vn_kv} kV).`);
  }
  if (lvBus && lvBus.vn_kv > 0 && vnLv !== null && vnLv > 0 && Math.abs(vnLv - lvBus.vn_kv) / lvBus.vn_kv > 0.2) {
    warnings.push(`LV rated voltage (${vnLv} kV) is more than 20% away from the LV busbar (${lvBus.vn_kv} kV).`);
  }

  const vectorGroup = readTransformerField(item, FIELD_BY_KEY.get("vector_group")!);
  const shift = parseFinite(readTransformerField(item, FIELD_BY_KEY.get("shift_degree")!));
  if (typeof vectorGroup === "string" && shift !== null) {
    const expected = clockShift(vectorGroup);
    if (expected !== null) {
      const diff = Math.abs(((shift - expected) % 360 + 540) % 360 - 180);
      if (diff > 1e-6) {
        warnings.push(`Phase shift (${shift}°) does not match vector group ${vectorGroup} (${expected}°).`);
      }
    }
  }

  return { errors, warnings };
}

export function tapVoltages(item: {
  vn_hv_kv: number;
  vn_lv_kv: number;
  tap_side?: "hv" | "lv" | null;
  tap_pos?: number;
  tap_neutral?: number;
  tap_step_percent?: number;
}): { hv: number; lv: number } {
  const side = item.tap_side ?? "hv";
  const pos = item.tap_pos ?? 0;
  const neutral = item.tap_neutral ?? 0;
  const step = item.tap_step_percent ?? 0;
  const factor = 1 + ((pos - neutral) * step) / 100;
  return side === "lv"
    ? { hv: item.vn_hv_kv, lv: item.vn_lv_kv * factor }
    : { hv: item.vn_hv_kv * factor, lv: item.vn_lv_kv };
}
