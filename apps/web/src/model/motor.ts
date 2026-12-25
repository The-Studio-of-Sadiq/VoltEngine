import { readField } from "./draft";
import { fieldError, MOTOR_FIELDS, type FieldDef } from "./fields";
import type { Bus, Motor } from "./voltgrid";

const FIELD_BY_KEY = new Map(MOTOR_FIELDS.map((def) => [def.key, def]));

export type MotorGrid = { buses?: Bus[] | null };

const readNumber = (item: Partial<Motor> | Record<string, unknown>, key: string): number | null => {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readMotorField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
};

/** Read a field's raw value, including nested reliability values and field fallbacks. */
export function readMotorField(
  item: Partial<Motor> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkMotor(
  item: Partial<Motor> | Record<string, unknown>,
  buses: Bus[],
  grid?: MotorGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of MOTOR_FIELDS) {
    const val = readMotorField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readMotorField(item, FIELD_BY_KEY.get("bus")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  const kind = readMotorField(item, FIELD_BY_KEY.get("kind")!);
  const poles = readNumber(item, "poles");
  const lrc = readNumber(item, "lrc_pu");
  const xdss = readNumber(item, "xdss_pu");
  const xdp = readNumber(item, "xdp_pu");
  const xd = readNumber(item, "xd_pu");

  if (poles != null && poles < 2) errors.poles ??= "Must be at least 2.";

  if (kind === "synchronous") {
    if (xdss == null) {
      warnings.push(
        "Synchronous motor has no X''d: the IEC maximum fault study will not run, and the ANSI study leaves the motor out.",
      );
    }
    if (xdss != null && xdp != null && xdss > xdp) {
      errors.xdss_pu ??= "Subtransient reactance cannot exceed the transient reactance.";
    }
    if (xdp != null && xd != null && xdp > xd) {
      errors.xdp_pu ??= "Transient reactance cannot exceed the synchronous reactance.";
    }
  } else if (lrc == null) {
    warnings.push("Locked-rotor current is missing, so the starting current cannot be calculated.");
  }

  void grid;
  return { errors, warnings };
}

export type MotorCalculated = {
  vnKv: number | null;
  sRatedMva: number | null;
  ratedA: number | null;
  startingA: number | null;
  baseOhm: number | null;
  lrcPu: number | null;
  rx: number | null;
  xdssOhm: number | null;
  xdpOhm: number | null;
  xdPohm: number | null;
};

/** Rated and starting current, motor base impedance and synchronous reactances in ohms. */
export function motorCalculated(
  item: Partial<Motor> | Record<string, unknown>,
  buses: Bus[],
): MotorCalculated {
  const busId = readMotorField(item, FIELD_BY_KEY.get("bus")!);
  const vn = readNumber(item, "vn_kv") ?? buses.find((candidate) => candidate.id === busId)?.vn_kv ?? null;
  const pn = readNumber(item, "pn_mech_mw");
  const efficiency = readNumber(item, "efficiency_percent") ?? 95;
  const cosPhi = readNumber(item, "cos_phi") ?? 0.85;
  const lrc = readNumber(item, "lrc_pu") ?? 6;
  const sRatedMva =
    pn != null && vn != null && vn > 0 && efficiency > 0 && cosPhi > 0
      ? ((pn * 1000) / (efficiency / 100) / cosPhi) / 1000
      : null;
  const ratedA = sRatedMva != null && vn != null && vn > 0 ? (sRatedMva * 1000) / (Math.sqrt(3) * vn) : null;
  const startingA = lrc != null && ratedA != null ? lrc * ratedA : null;
  const baseOhm = vn != null && sRatedMva != null && sRatedMva > 0 ? (vn * vn) / sRatedMva : null;
  const ohm = (pu: number | null) => (pu != null && baseOhm != null ? pu * baseOhm : null);
  return {
    vnKv: vn,
    sRatedMva,
    ratedA,
    startingA,
    baseOhm,
    lrcPu: lrc,
    rx: readNumber(item, "rx"),
    xdssOhm: ohm(readNumber(item, "xdss_pu")),
    xdpOhm: ohm(readNumber(item, "xdp_pu")),
    xdPohm: ohm(readNumber(item, "xd_pu")),
  };
}