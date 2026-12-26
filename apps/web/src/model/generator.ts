import { readField } from "./draft";
import { fieldError, GENERATOR_FIELDS, type FieldDef } from "./fields";
import type { Bus, Generator } from "./voltgrid";

const FIELD_BY_KEY = new Map(GENERATOR_FIELDS.map((def) => [def.key, def]));

export type GeneratorGrid = { buses?: Bus[] | null };

const isGiven = (value: unknown): boolean =>
  value !== undefined && value !== null && !(typeof value === "string" && value.trim() === "");

const readNumber = (item: Partial<Generator> | Record<string, unknown>, key: string): number | null => {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readGeneratorField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
};

/** Read a field's raw value, including nested `reliability.*` keys and field fallbacks. */
export function readGeneratorField(
  item: Partial<Generator> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkGenerator(
  item: Partial<Generator> | Record<string, unknown>,
  buses: Bus[],
  grid: GeneratorGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of GENERATOR_FIELDS) {
    const val = readGeneratorField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readGeneratorField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  const xdss = readNumber(item, "xdss_pu");
  const xdp = readNumber(item, "xdp_pu");
  const xd = readNumber(item, "xd_pu");
  if (xdss != null && xdp != null && xdss > xdp) {
    errors.xdss_pu ??= "Subtransient reactance cannot exceed the transient reactance.";
  }
  if (xdp != null && xd != null && xdp > xd) {
    errors.xdp_pu ??= "Transient reactance cannot exceed the synchronous reactance.";
  }
  if (!isGiven(xdss)) {
    warnings.push("Subtransient reactance is missing, so the short-circuit current cannot be calculated.");
  }
  if (!isGiven(readNumber(item, "cos_phi"))) {
    warnings.push("Rated power factor is missing, so the short-circuit current cannot be calculated.");
  }

  const minQ = readNumber(item, "min_q_mvar");
  const maxQ = readNumber(item, "max_q_mvar");
  if (minQ != null && maxQ != null && minQ >= maxQ) {
    warnings.push("Minimum reactive power must be below the maximum reactive power.");
  }

  const p = readNumber(item, "p_mw");
  const sn = readNumber(item, "sn_mva");
  const maxP = readNumber(item, "max_p_mw");
  const cosPhi = readNumber(item, "cos_phi");
  if (maxP != null && sn != null && maxP > sn) {
    warnings.push(`Maximum active power ${maxP} MW is above the rated power of ${sn} MVA.`);
  }
  if (p != null && maxP != null && p > maxP) {
    warnings.push(`Active power ${p} MW is above the maximum active power of ${maxP} MW.`);
  }
  if (p != null && sn != null && sn > 0) {
    const rating = cosPhi != null ? sn * cosPhi : sn;
    if (Math.abs(p) > rating) {
      warnings.push(`Active power ${p} MW is above the generator rating of ${rating} MW.`);
    }
  }

  const earthing = readGeneratorField(item, FIELD_BY_KEY.get("neutral_earthing")!);
  if (earthing !== "isolated") {
    warnings.push("Neutral earthing is stored, but not used in studies yet.");
  }

  void grid;
  return { errors, warnings };
}

export type GeneratorCalculated = {
  vnKv: number | null;
  baseIkA: number | null;
  baseOhm: number | null;
  xdssOhm: number | null;
  xdpOhm: number | null;
  xdPohm: number | null;
  x2Ohm: number | null;
  x0Ohm: number | null;
  rdssOhm: number | null;
  assumedRdssOhm: number | null;
};

/** Rated current, base impedance and machine reactances in ohms, plus the IEC 60909 assumed subtransient resistance (0.15 X''d for vn <= 1 kV, 0.07 for Sn < 100 MVA, else 0.05). */
export function generatorCalculated(
  item: Partial<Generator> | Record<string, unknown>,
  buses: Bus[],
): GeneratorCalculated {
  const busId = readGeneratorField(item, FIELD_BY_KEY.get("bus")!);
  const vn =
    readNumber(item, "vn_kv") ??
    buses.find((candidate) => candidate.id === busId)?.vn_kv ??
    null;
  const sn = readNumber(item, "sn_mva");
  const baseOhm = vn != null && sn != null && vn > 0 && sn > 0 ? (vn * vn) / sn : null;
  const baseIkA = vn != null && sn != null && vn > 0 && sn > 0 ? sn / (Math.sqrt(3) * vn) : null;
  const ohm = (pu: number | null) => (pu != null && baseOhm != null ? pu * baseOhm : null);
  const rdss = readNumber(item, "rdss_ohm");
  const xdss = readNumber(item, "xdss_pu");
  const iecK = vn != null && vn <= 1 ? 0.15 : sn != null && sn < 100 ? 0.07 : 0.05;
  return {
    vnKv: vn,
    baseIkA,
    baseOhm,
    xdssOhm: ohm(xdss),
    xdpOhm: ohm(readNumber(item, "xdp_pu")),
    xdPohm: ohm(readNumber(item, "xd_pu")),
    x2Ohm: ohm(readNumber(item, "x2_pu")),
    x0Ohm: ohm(readNumber(item, "x0_pu")),
    rdssOhm: rdss,
    assumedRdssOhm: rdss == null && xdss != null && baseOhm != null ? iecK * xdss * baseOhm : null,
  };
}

/** The numeric defaults used when a generator is placed in the app. */
export function generatorTypicalPatch(): Record<string, number> {
  return { p_mw: 0.1, sn_mva: 0.2, xdss_pu: 0.15, cos_phi: 0.8 };
}