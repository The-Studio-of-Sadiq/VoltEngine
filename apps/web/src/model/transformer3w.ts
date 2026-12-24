import { readField } from "./draft";
import { fieldError, TRANSFORMER3W_FIELDS, type FieldDef } from "./fields";
import type { Bus, Transformer3W } from "./voltgrid";

const FIELD_BY_KEY = new Map(TRANSFORMER3W_FIELDS.map((def) => [def.key, def]));

const byKey = (key: string): FieldDef => FIELD_BY_KEY.get(key) ?? TRANSFORMER3W_FIELDS[0];

const isGiven = (value: unknown): boolean => value !== undefined && value !== null && !(typeof value === "string" && value.trim() === "");

const numberOf = (value: unknown): number | null => {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
};

/**
 * Derive the MV and LV clock angles from a three-winding IEC vector group.
 * Each winding may carry its own clock hour, e.g. `YNyn0d5` = MV 0, LV 5*30.
 * Returns null when the notation cannot be parsed so the caller leaves explicit shifts alone.
 */
export function clockShift3W(vectorGroup: string): { mv: number; lv: number } | null {
  const tokens = [...vectorGroup.matchAll(/(YN|yn|ZN|zn|Y|y|Z|z|D|d)(\d{0,2})/g)]
    .slice(0, 3)
    .map((match) => ({ clock: match[2] === "" ? 0 : Number(match[2]) % 12 }));
  if (tokens.length < 3) return null;
  return { mv: tokens[1].clock * 30, lv: tokens[2].clock * 30 };
}

export function readTransformer3WField(item: Transformer3W | Record<string, unknown>, def: FieldDef): unknown {
  return readTransformer3WFieldItem(item as Transformer3W, def);
}

function readTransformer3WFieldItem(item: Transformer3W, def: FieldDef): unknown {
  const raw = readField(item, def);
  if (isGiven(raw)) return raw;
  if ((def.key === "shift_mv_degree" || def.key === "shift_lv_degree") && typeof item.vector_group === "string") {
    const shifts = clockShift3W(item.vector_group);
    if (shifts) return def.key === "shift_mv_degree" ? shifts.mv : shifts.lv;
  }
  return def.fallback !== undefined ? def.fallback : raw;
}

export type Transformer3WPair = {
  id: "hv-mv" | "mv-lv" | "hv-lv";
  label: string;
  vk: number;
  vkr: number;
  x: number;
  xr: number;
};

/** The three winding pairs in the order HV-MV, MV-LV, HV-LV, each with X and X/R derived from Z and R. */
export function transformer3wPairs(item: Transformer3W): Transformer3WPair[] {
  const source = [
    { id: "hv-mv" as const, label: "HV–MV", vk: item.vk_hv_percent, vkr: item.vkr_hv_percent },
    { id: "mv-lv" as const, label: "MV–LV", vk: item.vk_mv_percent, vkr: item.vkr_mv_percent },
    { id: "hv-lv" as const, label: "HV–LV", vk: item.vk_lv_percent, vkr: item.vkr_lv_percent },
  ];
  return source.map((pair) => {
    const vk = numberOf(pair.vk) ?? 0;
    const vkr = numberOf(pair.vkr) ?? 0;
    const x = Math.sqrt(Math.max(vk * vk - vkr * vkr, 0));
    return { ...pair, vk, vkr, x, xr: vkr === 0 ? Number.POSITIVE_INFINITY : x / vkr };
  });
}

export type CheckResult = { errors: Record<string, string>; warnings: string[] };

const busName = (id: string | undefined, buses: Bus[]): string => {
  const bus = buses.find((item) => item.id === id);
  if (bus) return bus.name || id || "—";
  return id ?? "—";
};

const windingLabel = (busKey: "hv_bus" | "mv_bus" | "lv_bus"): string => {
  if (busKey === "hv_bus") return "HV";
  if (busKey === "mv_bus") return "MV";
  return "LV";
};

const checkWindingVoltage = (
  item: Transformer3W,
  busKey: "hv_bus" | "mv_bus" | "lv_bus",
  vnKey: "vn_hv_kv" | "vn_mv_kv" | "vn_lv_kv",
  buses: Bus[],
  warnings: string[],
): void => {
  const busId = item[busKey];
  const bus = buses.find((entry) => entry.id === busId);
  if (!bus) return;
  const rated = numberOf(readTransformer3WField(item, byKey(vnKey))) ?? 0;
  if (rated <= 0) return;
  const mismatch = Math.abs(rated / bus.vn_kv - 1);
  if (mismatch > 0.2) {
    warnings.push(
      `${windingLabel(busKey)} rated voltage ${rated} kV differs by more than 20% from bus ${busName(busId, buses)} (${bus.vn_kv} kV).`,
    );
  }
};

export function checkTransformer3W(item: Transformer3W | Record<string, unknown>, buses: Bus[]): CheckResult {
  return checkTransformer3WItem(item as Transformer3W, buses);
}

function checkTransformer3WItem(item: Transformer3W, buses: Bus[]): CheckResult {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of TRANSFORMER3W_FIELDS) {
    const error = fieldError(def, readTransformer3WField(item, def));
    if (error) errors[def.key] = error;
  }

  if (item.hv_bus && item.mv_bus && item.hv_bus === item.mv_bus) {
    errors.mv_bus = "The MV bus must be different from the HV bus.";
  }
  if (item.hv_bus && item.lv_bus && item.hv_bus === item.lv_bus) {
    errors.lv_bus = "The LV bus must be different from the HV bus.";
  }
  if (item.mv_bus && item.lv_bus && item.mv_bus === item.lv_bus) {
    errors.lv_bus = "The LV bus must be different from the MV bus.";
  }

  const pairKey: Record<Transformer3WPair["id"], keyof Transformer3W> = {
    "hv-mv": "vkr_hv_percent",
    "mv-lv": "vkr_mv_percent",
    "hv-lv": "vkr_lv_percent",
  };
  for (const pair of transformer3wPairs(item)) {
    if (pair.vkr > pair.vk) {
      errors[pairKey[pair.id]] = `The resistive part must not exceed the short-circuit voltage for the ${pair.label} pair.`;
    }
  }

  if (item.tap_step_percent && item.tap_step_percent > 0) {
    if (item.tap_min !== undefined && item.tap_max !== undefined && item.tap_min > item.tap_max) {
      errors.tap_max = "Minimum tap must not be above maximum tap.";
    }
    if (item.tap_neutral !== undefined && item.tap_min !== undefined && item.tap_neutral < item.tap_min) {
      errors.tap_neutral = "Neutral tap must not be below minimum tap.";
    }
    if (item.tap_neutral !== undefined && item.tap_max !== undefined && item.tap_neutral > item.tap_max) {
      errors.tap_neutral = "Neutral tap must not be above maximum tap.";
    }
    if (item.tap_pos !== undefined && item.tap_min !== undefined && item.tap_pos < item.tap_min) {
      errors.tap_pos = "Tap position must not be below minimum tap.";
    }
    if (item.tap_pos !== undefined && item.tap_max !== undefined && item.tap_pos > item.tap_max) {
      errors.tap_pos = "Tap position must not be above maximum tap.";
    }
  } else if ([item.tap_min, item.tap_max, item.tap_neutral, item.tap_pos].some((value) => value !== undefined && value !== 0)) {
    warnings.push("No tap changer: the tap step is 0 but a tap position is set.");
  }

  const zeroPairs = [
  { pair: "HV–MV", vk0: item.vk0_hv_percent, vkr0: item.vkr0_hv_percent, vk0Key: "vk0_hv_percent", vkr0Key: "vkr0_hv_percent" },
  { pair: "MV–LV", vk0: item.vk0_mv_percent, vkr0: item.vkr0_mv_percent, vk0Key: "vk0_mv_percent", vkr0Key: "vkr0_mv_percent" },
  { pair: "HV–LV", vk0: item.vk0_lv_percent, vkr0: item.vkr0_lv_percent, vk0Key: "vk0_lv_percent", vkr0Key: "vkr0_lv_percent" },
];
  for (const entry of zeroPairs) {
    if (isGiven(entry.vk0) !== isGiven(entry.vkr0)) {
      if (isGiven(entry.vk0)) errors[entry.vkr0Key] = "Enter the resistive part together with the zero-sequence voltage.";
      else errors[entry.vk0Key] = "Enter the zero-sequence voltage together with the resistive part.";
    } else if (isGiven(entry.vk0) && numberOf(entry.vk0) !== null && numberOf(entry.vkr0) !== null && numberOf(entry.vkr0)! > numberOf(entry.vk0)!) {
      errors[entry.vkr0Key] = `The zero-sequence resistive part must not exceed the zero-sequence voltage for the ${entry.pair} pair.`;
    }
  }
  checkWindingVoltage(item, "hv_bus", "vn_hv_kv", buses, warnings);
  checkWindingVoltage(item, "mv_bus", "vn_mv_kv", buses, warnings);
  checkWindingVoltage(item, "lv_bus", "vn_lv_kv", buses, warnings);

  const derived = typeof item.vector_group === "string" ? clockShift3W(item.vector_group) : null;
  if (derived) {
    const mv = numberOf(readTransformer3WField(item, byKey("shift_mv_degree")));
    const lv = numberOf(readTransformer3WField(item, byKey("shift_lv_degree")));
    if (mv !== null && lv !== null) {
      const same = (a: number, b: number) => ((a % 360) + 360) % 360 === ((b % 360) + 360) % 360;
      if (!same(mv, derived.mv) || !same(lv, derived.lv)) {
        warnings.push("Phase shifts do not match the vector group; set them or re-derive them from the vector group.");
      }
    }
  }

  return { errors, warnings };
}

export function tapVoltages3W(item: {
  vn_hv_kv: number;
  vn_mv_kv: number;
  vn_lv_kv: number;
  tap_side?: string | null;
  tap_pos?: number | null;
  tap_neutral?: number | null;
  tap_step_percent?: number | null;
}): { hv: number; mv: number; lv: number } {
  const step = numberOf(item.tap_step_percent) ?? 0;
  const neutral = numberOf(item.tap_neutral) ?? 0;
  const pos = numberOf(item.tap_pos) ?? 0;
  const factor = 1 + ((pos - neutral) * step) / 100;
  switch (item.tap_side ?? "hv") {
    case "mv":
      return { hv: item.vn_hv_kv, mv: item.vn_mv_kv * factor, lv: item.vn_lv_kv };
    case "lv":
      return { hv: item.vn_hv_kv, mv: item.vn_mv_kv, lv: item.vn_lv_kv * factor };
    default:
      return { hv: item.vn_hv_kv * factor, mv: item.vn_mv_kv, lv: item.vn_lv_kv };
  }
}