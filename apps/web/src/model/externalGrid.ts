import { readField } from "./draft";
import { fieldError, EXTERNAL_GRID_FIELDS, type FieldDef } from "./fields";
import type { Bus, ExternalGrid } from "./voltgrid";

const FIELD_BY_KEY = new Map(EXTERNAL_GRID_FIELDS.map((def) => [def.key, def]));

export type ExternalGridGrid = { buses?: Bus[] | null };

const readNumber = (item: Partial<ExternalGrid> | Record<string, unknown>, key: string): number | null => {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readExternalGridField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
};

/** Read a field's raw value, including nested reliability values and field fallbacks. */
export function readExternalGridField(
  item: Partial<ExternalGrid> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkExternalGrid(
  item: Partial<ExternalGrid> | Record<string, unknown>,
  buses: Bus[],
  grid?: ExternalGridGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of EXTERNAL_GRID_FIELDS) {
    const val = readExternalGridField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readExternalGridField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  const maxSc = readNumber(item, "s_sc_max_mva");
  const minSc = readNumber(item, "s_sc_min_mva");
  const maxRx = readNumber(item, "rx_max");
  const minRx = readNumber(item, "rx_min");
  if (maxSc == null) {
    warnings.push("Maximum short-circuit power is missing: maximum short-circuit studies require it.");
  }
  if (minSc == null) {
    warnings.push("Minimum short-circuit power is missing: minimum short-circuit studies require it (not defaulted from the maximum).");
  }
  if (maxRx == null) {
    warnings.push("R/X at maximum is missing: IEC short-circuit studies require it (ANSI uses X/R = 80 if empty).");
  }
  if (minRx == null) {
    warnings.push("R/X at minimum is missing: IEC minimum short-circuit studies require it (ANSI uses X/R = 80 if empty).");
  }
  if (maxSc != null && minSc != null && minSc > maxSc) {
    warnings.push("Minimum short-circuit power is above the maximum short-circuit power.");
  }
  if (maxRx != null && minRx != null && minRx > maxRx) {
    warnings.push("Minimum R/X is above the maximum R/X.");
  }

  const x0x = readNumber(item, "x0x_max");
  const r0x0 = readNumber(item, "r0x0_max");
  if (x0x == null || r0x0 == null) {
    warnings.push("Earth-fault data is missing: provide X0/X1 and R0/X0 for single-phase-to-earth faults.");
  }

  void grid;
  return { errors, warnings };
}

export type ExternalGridFaultCurrents = {
  vnKv: number | null;
  maxKa: number | null;
  minKa: number | null;
  maxBaseOhm: number | null;
  minBaseOhm: number | null;
};

/** Three-phase fault current at the bus for the maximum and minimum grid strength. */
export function externalGridFaultCurrents(
  item: Partial<ExternalGrid> | Record<string, unknown>,
  buses: Bus[],
): ExternalGridFaultCurrents {
  const busId = readExternalGridField(item, FIELD_BY_KEY.get("bus")!);
  const vn = buses.find((candidate) => candidate.id === busId)?.vn_kv ?? null;
  const maxSc = readNumber(item, "s_sc_max_mva");
  const minSc = readNumber(item, "s_sc_min_mva");
  const maxKa = vn != null && maxSc != null && vn > 0 && maxSc > 0 ? maxSc / (Math.sqrt(3) * vn) : null;
  const minKa = vn != null && minSc != null && vn > 0 && minSc > 0 ? minSc / (Math.sqrt(3) * vn) : null;
  return {
    vnKv: vn,
    maxKa,
    minKa,
    maxBaseOhm: vn != null && maxSc != null && vn > 0 && maxSc > 0 ? (vn * vn) / maxSc : null,
    minBaseOhm: vn != null && minSc != null && vn > 0 && minSc > 0 ? (vn * vn) / minSc : null,
  };
}