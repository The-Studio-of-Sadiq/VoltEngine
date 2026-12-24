import { buildDraft, draftAsItem, parseValue, readField, type Draft } from "./draft";
import { fieldError, LINE_FIELDS, type FieldDef } from "./fields";
import type { Bus, Line } from "./voltgrid";

const FIELD_BY_KEY = new Map(LINE_FIELDS.map((def) => [def.key, def]));

const nonNegative = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : null;

const numbersMatch = (a: number, b: number): boolean => {
  if (a === b) return true;
  const scale = Math.max(Math.abs(a), Math.abs(b));
  return scale > 0 && Math.abs(a - b) <= 1e-9 * scale;
};

export type CatalogueBasis = "ground" | "air" | "auto";

export type LineDraft = Draft;

export function readLineField(
  item: Partial<Line> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  return readField(item, def);
}

export function buildLineDraft(line: Line): LineDraft {
  return buildDraft(line, LINE_FIELDS, readLineField);
}

export const parseLineValue = parseValue;

export function lineDraftAsItem(draft: LineDraft): Record<string, unknown> {
  return draftAsItem(draft, LINE_FIELDS);
}

export function normaliseConductor(value: unknown): string {
  const text = String(value ?? "").trim().toUpperCase();
  if (text === "CU" || text === "COPPER") return "CU";
  if (text === "AL" || text === "ALUMINIUM") return "AL";
  return text;
}

export function catalogueCores(value: unknown): number | null {
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

export function catalogueVoltage(value: unknown): number | null {
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

/** The current the catalogue record applies, or null when it carries no usable rating. */
export function cableCatalogueMaxIk(
  record: Record<string, unknown>,
  basis: CatalogueBasis = "auto",
): number | null {
  if (basis === "ground") {
    const ground = nonNegative(record.ampacity_ground_a);
    if (ground !== null) return ground / 1000;
  }
  if (basis === "air") {
    const air = nonNegative(record.ampacity_air_a);
    if (air !== null) return air / 1000;
  }
  return nonNegative(record.max_i_ka);
}

export function fromCableCatalogue(
  record: Record<string, unknown>,
  basis: CatalogueBasis = "auto",
): Partial<Line> {
  const mapped: Partial<Line> = {};
  if (typeof record.id === "string" && record.id) mapped.catalog_ref = record.id;

  const r = nonNegative(record.r_ohm_per_km);
  if (r !== null) mapped.r_ohm_per_km = r;
  const x = nonNegative(record.x_ohm_per_km);
  if (x !== null) mapped.x_ohm_per_km = x;
  const c = nonNegative(record.c_nf_per_km);
  if (c !== null) mapped.c_nf_per_km = c;

  const maxIk = cableCatalogueMaxIk(record, basis);
  if (maxIk !== null) mapped.max_i_ka = maxIk;

  return mapped;
}

export function changedFromCableCatalogue(
  item: Partial<Line> | Record<string, unknown>,
  record: Record<string, unknown>,
  basis: CatalogueBasis = "auto",
): Array<{ key: string; now: unknown; type: unknown }> {
  const mapped = fromCableCatalogue(record, basis);
  const diffs: Array<{ key: string; now: unknown; type: unknown }> = [];
  for (const [key, typeVal] of Object.entries(mapped)) {
    if (key === "catalog_ref") continue;
    const def = FIELD_BY_KEY.get(key);
    if (!def) continue;
    const now = readLineField(item, def);
    const equal = typeof now === "number" && typeof typeVal === "number"
      ? numbersMatch(now, typeVal)
      : now === typeVal;
    if (!equal) diffs.push({ key, now, type: typeVal });
  }
  return diffs;
}

export function checkLine(
  item: Partial<Line> | Record<string, unknown>,
  buses: Bus[],
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of LINE_FIELDS) {
    const val = readLineField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const from = readLineField(item, FIELD_BY_KEY.get("from_bus")!);
  const to = readLineField(item, FIELD_BY_KEY.get("to_bus")!);
  const fromBus = buses.find((bus) => bus.id === from);
  const toBus = buses.find((bus) => bus.id === to);

  if (typeof from === "string" && from && !fromBus) errors.from_bus ??= "From bus does not exist.";
  if (typeof to === "string" && to && !toBus) errors.to_bus ??= "To bus does not exist.";
  if (typeof from === "string" && typeof to === "string" && from && to && from === to) {
    errors.to_bus ??= "To bus must be different from From bus.";
  }

  if (fromBus && toBus && fromBus.vn_kv && toBus.vn_kv && fromBus.vn_kv !== toBus.vn_kv) {
    warnings.push("The two ends are at different nominal voltages (" + fromBus.vn_kv + " kV and " + toBus.vn_kv + " kV).");
  }

  const zeroSequence = ["r0_ohm_per_km", "x0_ohm_per_km", "c0_nf_per_km"].map((key) =>
    readLineField(item, FIELD_BY_KEY.get(key)!),
  );
  if (zeroSequence.some((value) => value == null || (typeof value === "string" && value.trim() === ""))) {
    warnings.push("Earth-fault data is incomplete. Provide zero-sequence resistance, reactance and capacitance for earth-fault studies.");
  }

  return { errors, warnings };
}

export function lineTotals(
  line: Line,
  buses: Bus[],
  frequencyHz: number,
): {
  vn_kv: number;
  impedance_ohm: number;
  charging_mvar: number;
  charging_current_a: number;
  combined_current_ka: number;
} {
  const fromBus = buses.find((bus) => bus.id === line.from_bus);
  const toBus = buses.find((bus) => bus.id === line.to_bus);
  const vn = fromBus?.vn_kv || toBus?.vn_kv || 0;
  const circuits = Math.max(1, line.parallel ?? 1);
  const impedance = (line.length_km * Math.hypot(line.r_ohm_per_km, line.x_ohm_per_km)) / circuits;
  const capacitance = line.length_km * (line.c_nf_per_km ?? 0) * 1e-9 * circuits;
  const omega = 2 * Math.PI * frequencyHz;
  const charging_mvar = vn > 0 && capacitance > 0
    ? omega * capacitance * vn * vn
    : 0;
  const charging_current_a = vn > 0 ? charging_mvar * 1e6 / (Math.sqrt(3) * vn) : 0;
  const combined_current_ka = (line.max_i_ka ?? 0) * circuits;

  return {
    vn_kv: vn,
    impedance_ohm: impedance,
    charging_mvar,
    charging_current_a,
    combined_current_ka,
  };
}