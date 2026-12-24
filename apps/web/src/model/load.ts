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
    const pSum = phaseP ?? 0;
    const qSum = phaseQ ?? 0;
    if (totalP != null && !tolerance(totalP, pSum)) {
      errors.p_mw ??= `Phase active powers sum to ${formatPower(pSum)} MW, but the total is ${formatPower(totalP)} MW.`;
    }
    if (totalQ != null && !tolerance(totalQ, qSum)) {
      errors.q_mvar ??= `Phase reactive powers sum to ${formatPower(qSum)} Mvar, but the total is ${formatPower(totalQ)} Mvar.`;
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
  const phaseP = sumPhases(item, "p");
  const phaseQ = sumPhases(item, "q");
  const phasePValues = PHASE_KEYS.p.map((key) => readNumber(item, key));
  const phaseQValues = PHASE_KEYS.q.map((key) => readNumber(item, key));
  const hasPhases =
    phasePValues.some((value) => value != null) ||
    phaseQValues.some((value) => value != null);
  const totalP = readNumber(item, "p_mw") ?? (hasPhases ? (phaseP ?? 0) : null);
  const totalQ = readNumber(item, "q_mvar") ?? (hasPhases ? (phaseQ ?? 0) : null);
  const pMw = totalP != null ? totalP * scaling : null;
  const qMvar = totalQ != null ? totalQ * scaling : null;
  const sMva = pMw != null && qMvar != null ? Math.hypot(pMw, qMvar) : null;
  const pf = sMva != null && sMva > 0 ? pMw! / sMva : null;
  const phases = readText(item, "phases") ?? "abc";
  const connection = readText(item, "connection") ?? "wye";
  const phaseList = (["a", "b", "c"] as const).filter((phase) => phases.includes(phase));

  let currentA: number | null = null;
  if (vn != null && vn > 0) {
    let ps: [number, number, number] | null = null;
    let qs: [number, number, number] | null = null;
    if (hasPhases) {
      ps = [
        (phasePValues[0] ?? 0) * scaling,
        (phasePValues[1] ?? 0) * scaling,
        (phasePValues[2] ?? 0) * scaling,
      ];
      qs = [
        (phaseQValues[0] ?? 0) * scaling,
        (phaseQValues[1] ?? 0) * scaling,
        (phaseQValues[2] ?? 0) * scaling,
      ];
    } else if (pMw != null && qMvar != null && phaseList.length > 0) {
      const count = phaseList.length;
      ps = [
        phaseList.includes("a") ? pMw / count : 0,
        phaseList.includes("b") ? pMw / count : 0,
        phaseList.includes("c") ? pMw / count : 0,
      ];
      qs = [
        phaseList.includes("a") ? qMvar / count : 0,
        phaseList.includes("b") ? qMvar / count : 0,
        phaseList.includes("c") ? qMvar / count : 0,
      ];
    }
    if (ps && qs) {
      if (connection === "delta") {
        // Matches solvers/unbalanced_lf.py: pandapower delta a/b/c are ab/bc/ca branches across line-to-line vn.
        const angles = [Math.PI / 6, -Math.PI / 2, (5 * Math.PI) / 6];
        const brRe = [0, 0, 0];
        const brIm = [0, 0, 0];
        for (let i = 0; i < 3; i += 1) {
          const ux = Math.cos(angles[i]);
          const uy = Math.sin(angles[i]);
          const p = ps[i];
          const q = qs[i];
          brRe[i] = ((p * ux + q * uy) * 1000) / vn;
          brIm[i] = ((p * uy - q * ux) * 1000) / vn;
        }
        const iA = Math.hypot(brRe[0] - brRe[2], brIm[0] - brIm[2]);
        const iB = Math.hypot(brRe[1] - brRe[0], brIm[1] - brIm[0]);
        const iC = Math.hypot(brRe[2] - brRe[1], brIm[2] - brIm[1]);
        currentA = Math.max(iA, iB, iC);
      } else {
        const vLn = vn / Math.sqrt(3);
        currentA = Math.max(
          (Math.hypot(ps[0], qs[0]) * 1000) / vLn,
          (Math.hypot(ps[1], qs[1]) * 1000) / vLn,
          (Math.hypot(ps[2], qs[2]) * 1000) / vLn,
        );
      }
    }
  }

  const pSum = hasPhases ? (phaseP ?? 0) : null;
  const qSum = hasPhases ? (phaseQ ?? 0) : null;
  const balanced = (values: Array<number | null>) =>
    values.every((value) => value != null) && new Set(values).size === 1;
  const unbalanced =
    hasPhases &&
    ((pSum != null && totalP != null && !tolerance(pSum * scaling, pMw ?? pSum * scaling)) ||
      (qSum != null && totalQ != null && !tolerance(qSum * scaling, qMvar ?? qSum * scaling)) ||
      (phases === "abc" && (!balanced(phasePValues) || !balanced(phaseQValues))));
  return {
    vnKv: vn,
    pMw,
    qMvar,
    sMva,
    pf,
    currentA,
    phaseSumPMw: pSum != null ? pSum * scaling : null,
    phaseSumQMvar: qSum != null ? qSum * scaling : null,
    unbalanced,
  };
}