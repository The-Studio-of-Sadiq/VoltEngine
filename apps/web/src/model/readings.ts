/** Which readings the drawing shows beside each element. Pure, testable. */
import type { LabelMode } from "../store";

export const POWER_UNITS = new Set(["MW", "kW", "Mvar", "kvar"]);
export const CURRENT_UNITS = new Set(["A", "kA"]);
export const VOLTAGE_UNITS = new Set(["pu", "kV", "V"]);

/** Does a reading's unit belong to a label mode? */
export function readingMatchesMode(unit: string, mode: LabelMode): boolean {
  const normalized = unit.trim();
  switch (mode) {
    case "auto": return true;
    case "none": return false;
    case "voltage": return VOLTAGE_UNITS.has(normalized);
    case "loading": return normalized === "%";
    case "current": return CURRENT_UNITS.has(normalized);
    case "losses": return POWER_UNITS.has(normalized);
  }
}

/** Keep only the readings the chosen label set asks for, in the original order. */
export function filterReadings<T extends { unit: string }>(readings: T[], mode: LabelMode): T[] {
  return readings.filter((reading) => readingMatchesMode(reading.unit, mode));
}
