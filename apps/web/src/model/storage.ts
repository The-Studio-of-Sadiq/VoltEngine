import { readField } from "./draft";
import { fieldError, STORAGE_FIELDS, type FieldDef } from "./fields";
import type { Bus, Storage } from "./voltgrid";

const FIELD_BY_KEY = new Map(STORAGE_FIELDS.map((def) => [def.key, def]));

export type StorageGrid = { buses?: Bus[] | null };

function readNumber(item: Partial<Storage> | Record<string, unknown>, key: string): number | null {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readStorageField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
}

const formatPower = (value: number): string => String(Number(value.toFixed(6)));

/** Read a field's raw value, including nested reliability values and field fallbacks. */
export function readStorageField(
  item: Partial<Storage> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkStorage(
  item: Partial<Storage> | Record<string, unknown>,
  buses: Bus[],
  _grid?: StorageGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of STORAGE_FIELDS) {
    const val = readStorageField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readStorageField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  const pMw = readNumber(item, "p_mw");
  const snMva = readNumber(item, "sn_mva");
  if (pMw != null && snMva != null && snMva > 0 && Math.abs(pMw) > snMva) {
    warnings.push(
      `Present power ${formatPower(pMw)} MW is above the storage rating of ${formatPower(snMva)} MVA.`,
    );
  }

  return { errors, warnings };
}

export type StorageCalculated = {
  vnKv: number | null;
  pMw: number | null;
  maxEMwh: number | null;
  socPercent: number;
  snMva: number | null;
  energyAtSocMwh: number | null;
  ratedCurrentA: number | null;
  hoursAtPower: number | null;
  charging: boolean | null;
};

/** Energy at the present state of charge, rating current and hours at the present power. */
export function storageCalculated(
  item: Partial<Storage> | Record<string, unknown>,
  buses: Bus[],
): StorageCalculated {
  const busId = readStorageField(item, FIELD_BY_KEY.get("bus")!);
  const vn = buses.find((candidate) => candidate.id === busId)?.vn_kv ?? null;
  const pMw = readNumber(item, "p_mw");
  const maxEMwh = readNumber(item, "max_e_mwh");
  const socPercent = readNumber(item, "soc_percent") ?? 50;
  const snMva = readNumber(item, "sn_mva");
  const energyAtSocMwh = maxEMwh != null ? maxEMwh * socPercent / 100 : null;
  const ratedCurrentA =
    vn != null && snMva != null && vn > 0 && snMva > 0 ? (snMva / (Math.sqrt(3) * vn)) * 1000 : null;
  const hoursAtPower =
    pMw != null && maxEMwh != null && pMw !== 0 ? maxEMwh / Math.abs(pMw) : null;
  return {
    vnKv: vn,
    pMw,
    maxEMwh,
    socPercent,
    snMva,
    energyAtSocMwh,
    ratedCurrentA,
    hoursAtPower,
    charging: pMw != null ? pMw > 0 : null,
  };
}