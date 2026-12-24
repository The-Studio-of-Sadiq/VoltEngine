import { readField } from "./draft";
import { fieldError, PV_FIELDS, type FieldDef } from "./fields";
import type { Bus, StaticGenerator } from "./voltgrid";

const FIELD_BY_KEY = new Map(PV_FIELDS.map((def) => [def.key, def]));

export type PvGrid = { buses?: Bus[] | null };

function parseFinite(value: unknown): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim() !== "") {
    const num = Number(value.trim());
    return Number.isFinite(num) ? num : null;
  }
  return null;
}

function readNumber(item: Partial<StaticGenerator> | Record<string, unknown>, key: string): number | null {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readPvField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
}

const formatPower = (value: number): string => String(Number(value.toFixed(6)));

/** Read a field's raw value, including nested reliability values and field fallbacks. */
export function readPvField(
  item: Partial<StaticGenerator> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkPv(
  item: Partial<StaticGenerator> | Record<string, unknown>,
  buses: Bus[],
  _grid?: PvGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of PV_FIELDS) {
    const val = readPvField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readPvField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  const pMw = readNumber(item, "p_mw");
  const qMvar = readNumber(item, "q_mvar");
  const snMva = readNumber(item, "sn_mva");
  if (pMw != null && snMva != null && snMva > 0) {
    if (pMw > snMva) {
      warnings.push(`Active power ${formatPower(pMw)} MW is above the PV rating of ${formatPower(snMva)} MVA.`);
    }
    const apparent = Math.hypot(pMw, qMvar ?? 0);
    if (apparent > snMva * 1.000001) {
      warnings.push(
        `Active and reactive power ${formatPower(apparent)} MVA exceed the PV rating of ${formatPower(snMva)} MVA.`,
      );
    }
  }

  return { errors, warnings };
}

export type PvCalculated = {
  vnKv: number | null;
  pMw: number | null;
  qMvar: number;
  sMva: number | null;
  snMva: number | null;
  kSc: number | null;
  baseIkA: number | null;
  faultIkA: number | null;
};

/** Rating current and the IEC 60909 fault-current contribution at the connected busbar. */
export function pvCalculated(
  item: Partial<StaticGenerator> | Record<string, unknown>,
  buses: Bus[],
): PvCalculated {
  const busId = readPvField(item, FIELD_BY_KEY.get("bus")!);
  const vn = buses.find((candidate) => candidate.id === busId)?.vn_kv ?? null;
  const snMva = readNumber(item, "sn_mva");
  const kSc = readNumber(item, "k_sc") ?? 1.2;
  const scaling = readNumber(item, "scaling") ?? 1;
  const rawP = readNumber(item, "p_mw");
  const rawQ = readNumber(item, "q_mvar") ?? 0;
  const pMw = rawP != null ? rawP * scaling : null;
  const qMvar = rawQ * scaling;
  const sMva = pMw != null ? Math.hypot(pMw, qMvar) : null;
  const baseIkA =
    vn != null && snMva != null && vn > 0 && snMva > 0 ? (snMva / (Math.sqrt(3) * vn)) * 1000 : null;
  return {
    vnKv: vn,
    pMw,
    qMvar,
    sMva,
    snMva,
    kSc,
    baseIkA,
    faultIkA: baseIkA != null ? baseIkA * kSc : null,
  };
}

/** Convert a catalogue inverter record to an apparent-power rating in MVA. */
export function inverterRatingToMva(record: Record<string, unknown>): number | null {
  const kw = parseFinite(record.rated_power_kw);
  if (kw != null && kw > 0) return kw / 1000;
  const currentA = parseFinite(record.max_output_rated_current_a);
  const voltageV = parseFinite(record.rated_voltage_v);
  if (currentA != null && voltageV != null && currentA > 0 && voltageV > 0) {
    return (Math.sqrt(3) * voltageV * currentA) / 1_000_000;
  }
  return null;
}

export function inverterUsesMaxCurrent(record: Record<string, unknown>): boolean {
  return parseFinite(record.max_output_rated_current_a) != null && parseFinite(record.rated_power_kw) == null;
}

export function inverterVoltageKv(record: Record<string, unknown>): number | null {
  const voltageV = parseFinite(record.rated_voltage_v);
  return voltageV != null && voltageV > 0 ? voltageV / 1000 : null;
}

export function inverterMaxCurrentA(record: Record<string, unknown>): number | null {
  return parseFinite(record.max_output_rated_current_a);
}

export function inverterRatedPowerKw(record: Record<string, unknown>): number | null {
  return parseFinite(record.rated_power_kw);
}

/** Map an inverter catalogue record onto PV fields, converting kW or maximum current to MVA. */
export function fromInverter(record: Record<string, unknown>): Partial<StaticGenerator> {
  const mapped: Partial<StaticGenerator> = {};
  if (typeof record.id === "string" && record.id) mapped.catalog_ref = record.id;
  if (typeof record.name === "string" && record.name.trim()) mapped.name = record.name;
  mapped.kind = "pv";
  const snMva = inverterRatingToMva(record);
  if (snMva != null) {
    const rounded = Number(snMva.toFixed(6));
    mapped.sn_mva = rounded;
    mapped.p_mw = rounded;
  }
  return mapped;
}

function numbersMatch(a: number, b: number): boolean {
  if (a === b) return true;
  const scale = Math.max(Math.abs(a), Math.abs(b));
  return scale > 0 && Math.abs(a - b) <= 1e-9 * scale;
}

export function changedFromInverter(
  item: Partial<StaticGenerator> | Record<string, unknown>,
  record: Record<string, unknown>,
): Array<{ key: string; now: unknown; type: unknown }> {
  const mapped = fromInverter(record);
  const diffs: Array<{ key: string; now: unknown; type: unknown }> = [];
  for (const [key, typeVal] of Object.entries(mapped)) {
    if (key === "catalog_ref") continue;
    const def = FIELD_BY_KEY.get(key);
    const now = def ? readPvField(item, def) : (item as Record<string, unknown>)[key];
    const equal = typeof now === "number" && typeof typeVal === "number"
      ? numbersMatch(now, typeVal)
      : now === typeVal;
    if (!equal) diffs.push({ key, now, type: typeVal });
  }
  return diffs;
}