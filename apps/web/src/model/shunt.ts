import { readField } from "./draft";
import { fieldError, SHUNT_FIELDS, type FieldDef } from "./fields";
import type { Bus, Shunt } from "./voltgrid";

const FIELD_BY_KEY = new Map(SHUNT_FIELDS.map((def) => [def.key, def]));

export type ShuntGrid = { buses?: Bus[] | null };

function readNumber(item: Partial<Shunt> | Record<string, unknown>, key: string): number | null {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readShuntField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
}

const formatPower = (value: number): string => String(Number(value.toFixed(6)));

/** Read a field's raw value, including nested reliability values and field fallbacks. */
export function readShuntField(
  item: Partial<Shunt> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkShunt(
  item: Partial<Shunt> | Record<string, unknown>,
  buses: Bus[],
  _grid?: ShuntGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of SHUNT_FIELDS) {
    const val = readShuntField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readShuntField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  const vnKv = readNumber(item, "vn_kv");
  if (vnKv != null && bus && Math.abs(vnKv - bus.vn_kv) > 1e-9) {
    warnings.push(`Rated voltage ${formatPower(vnKv)} kV differs from the connected busbar ${formatPower(bus.vn_kv)} kV.`);
  }

  return { errors, warnings };
}

export type ShuntCalculated = {
  busVnKv: number | null;
  vnKv: number | null;
  qMvar: number | null;
  pMw: number | null;
  direction: "absorbs" | "supplies" | "none";
  reactiveCurrentA: number | null;
};

/** Reactive direction and the corresponding three-phase current at the rated or busbar voltage. */
export function shuntCalculated(
  item: Partial<Shunt> | Record<string, unknown>,
  buses: Bus[],
): ShuntCalculated {
  const busId = readShuntField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  const busVnKv = bus?.vn_kv ?? null;
  const vnKv = readNumber(item, "vn_kv") ?? busVnKv;
  const qMvar = readNumber(item, "q_mvar");
  const pMw = readNumber(item, "p_mw") ?? 0;
  const direction = qMvar == null ? "none" : qMvar > 0 ? "absorbs" : qMvar < 0 ? "supplies" : "none";
  const reactiveCurrentA =
    qMvar != null && vnKv != null && vnKv > 0 ? (Math.abs(qMvar) * 1000) / (Math.sqrt(3) * vnKv) : null;
  return { busVnKv, vnKv, qMvar, pMw, direction, reactiveCurrentA };
}