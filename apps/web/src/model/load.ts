import { readField } from "./draft";
import { fieldError, LOAD_FIELDS, type FieldDef } from "./fields";
import type { Bus, Load } from "./voltgrid";

const FIELD_BY_KEY = new Map(LOAD_FIELDS.map((def) => [def.key, def]));

const PHASE_KEYS = {
  p: ["p_a_mw", "p_b_mw", "p_c_mw"] as const,
  q: ["q_a_mvar", "q_b_mvar", "q_c_mvar"] as const,
};

const readNumber = (item: Partial<Load> | Record<string, unknown>, key: string): number | null => {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readLoadField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
};

const readText = (item: Partial<Load> | Record<string, unknown>, key: string): string | null => {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readLoadField(item, def) : undefined;
  return typeof val === "string" && val !== "" ? val : null;
};

const sumPhases = (item: Partial<Load> | Record<string, unknown>, base: "p" | "q"): number | null => {
  const keys = base === "p" ? ["p_a_mw", "p_b_mw", "p_c_mw"] : ["q_a_mvar", "q_b_mvar", "q_c_mvar"];
  let found = false;
  let total = 0;
  for (const key of keys) {
    const value = readNumber(item, key);
    if (value != null) {
      found = true;
      total += value;
    }
  }
  return found ? total : null;
};

const tolerance = (a: number, b: number): boolean => Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b));

const formatPower = (value: number): string => String(Number(value.toFixed(6)));

/** Read a field's raw value, including nested reliability values and field fallbacks. */
export function readLoadField(
  item: Partial<Load> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkLoad(
  item: Partial<Load> | Record<string, unknown>,
  buses: Bus[],
  grid?: { buses?: Bus[] | null },
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of LOAD_FIELDS) {
    const val = readLoadField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readLoadField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  const totalP = readNumber(item, "p_mw");
  const totalQ = readNumber(item, "q_mvar");
  const phaseP = sumPhases(item, "p");
  const phaseQ = sumPhases(item, "q");
  const hasPhases =
    PHASE_KEYS.p.some((key) => readNumber(item, key) != null) ||
    PHASE_KEYS.q.some((key) => readNumber(item, key) != null);
  if (hasPhases) {
    if (totalP != null && phaseP != null && !tolerance(totalP, phaseP)) {
      errors.p_mw ??= `Phase active powers sum to ${formatPower(phaseP)} MW, but the total is ${formatPower(totalP)} MW.`;
    }
    if (totalQ != null && phaseQ != null && !tolerance(totalQ, phaseQ)) {
      errors.q_mvar ??= `Phase reactive powers sum to ${formatPower(phaseQ)} Mvar, but the total is ${formatPower(totalQ)} Mvar.`;
    }
  }

  void grid;
  return { errors, warnings };
}

export type LoadCalculated = {
  vnKv: number | null;
  pMw: number | null;
  qMvar: number | null;
  sMva: number | null;
  pf: number | null;
  currentA: number | null;
  phaseSumPMw: number | null;
  phaseSumQMvar: number | null;
  unbalanced: boolean;
};

/** Apparent power, power factor, current and phase-sum consistency for a load. */
export function loadCalculated(
  item: Partial<Load> | Record<string, unknown>,
  buses: Bus[],
): LoadCalculated {
  const busId = readLoadField(item, FIELD_BY_KEY.get("bus")!);
  const vn = buses.find((candidate) => candidate.id === busId)?.vn_kv ?? null;
  const scaling = readNumber(item, "scaling") ?? 1;
  const totalP = readNumber(item, "p_mw") ?? sumPhases(item, "p");
  const totalQ = readNumber(item, "q_mvar") ?? sumPhases(item, "q");
  const pMw = totalP != null ? totalP * scaling : null;
  const qMvar = totalQ != null ? totalQ * scaling : null;
  const sMva = pMw != null && qMvar != null ? Math.hypot(pMw, qMvar) : null;
  const pf = sMva != null && sMva > 0 ? pMw! / sMva : null;
  const phases = readText(item, "phases") ?? "abc";
  const divisor = phases === "abc" ? Math.sqrt(3) : phases === "a" || phases === "b" || phases === "c" ? 1 : Math.sqrt(2);
  const currentA = sMva != null && vn != null && vn > 0 ? (sMva * 1000) / (divisor * vn) : null;
  const phaseP = sumPhases(item, "p");
  const phaseQ = sumPhases(item, "q");
  const hasPhases =
    PHASE_KEYS.p.some((key) => readNumber(item, key) != null) ||
    PHASE_KEYS.q.some((key) => readNumber(item, key) != null);
  const phasePValues = PHASE_KEYS.p.map((key) => readNumber(item, key));
  const phaseQValues = PHASE_KEYS.q.map((key) => readNumber(item, key));
  const balanced = (values: Array<number | null>) =>
    values.every((value) => value != null) && new Set(values).size === 1;
  const unbalanced =
    hasPhases &&
    ((phaseP != null && totalP != null && !tolerance(phaseP * scaling, pMw ?? phaseP * scaling)) ||
      (phaseQ != null && totalQ != null && !tolerance(phaseQ * scaling, qMvar ?? phaseQ * scaling)) ||
      (phases === "abc" && (!balanced(phasePValues) || !balanced(phaseQValues))));
  return {
    vnKv: vn,
    pMw,
    qMvar,
    sMva,
    pf,
    currentA,
    phaseSumPMw: phaseP != null ? phaseP * scaling : null,
    phaseSumQMvar: phaseQ != null ? phaseQ * scaling : null,
    unbalanced,
  };
}