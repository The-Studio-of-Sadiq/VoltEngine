/** Per-study-case results, kept outside the grid file.
 *
 * A result is matched on network + study + options + pack version, so two
 * cases that differ only in options never share one answer. Results are
 * stored here, never embedded in the grid, so project files stay small and
 * Git differences stay readable.
 */

import type { ArcRow } from "../store";
import type { Grid } from "./flow";
import type { StudyOptions } from "./studies";
import type { StudyResults } from "./voltgrid";
import { arcFlashKey, modelKey } from "./modelKey";

export type CaseResult = {
  caseId: string;
  caseName: string | null;
  study: string;
  options: StudyOptions;
  packId: string | null;
  packVersion: string | null;
  /** Fingerprint of the network this result was solved for. */
  networkKey: string;
  result: StudyResults;
  arc?: ArcRow[];
  runAt: string | null;
  /** Why the result is stale for the current model, or null when fresh. */
  staleReason: string | null;
};

function studyNetworkKey(grid: Grid, study: string): string {
  return study === "arc_flash" ? arcFlashKey(grid) : modelKey(grid);
}

function optionKey(options: StudyOptions): string {
  return JSON.stringify(options);
}

/** Fingerprint a result is fresh for: network, study, options, pack version. */
export function caseResultKey(
  grid: Grid,
  study: string,
  options: StudyOptions,
  packId: string | null,
  packVersion: string | null,
): string {
  return JSON.stringify({
    network: studyNetworkKey(grid, study),
    study,
    options: optionKey(options),
    pack_id: packId,
    pack_version: packVersion,
  });
}

export function makeCaseResult(
  caseId: string,
  caseName: string | null,
  study: string,
  options: StudyOptions,
  packId: string | null,
  packVersion: string | null,
  grid: Grid,
  result: StudyResults,
  runAt: string | null = null,
  arc?: ArcRow[],
): CaseResult {
  return {
    caseId,
    caseName,
    study,
    options,
    packId,
    packVersion,
    networkKey: studyNetworkKey(grid, study),
    result,
    ...(arc ? { arc } : {}),
    runAt: runAt ?? new Date().toISOString(),
    staleReason: null,
  };
}

/** Compare a stored result against the current model/options/pack.
 *  Returns whether it is still fresh and, if not, what changed. */
export function caseResultFreshness(
  stored: CaseResult | null,
  grid: Grid,
  study: string,
  options: StudyOptions,
  packId: string | null,
  packVersion: string | null,
): { fresh: boolean; reason: string | null } {
  if (!stored) return { fresh: false, reason: "no result for this case yet" };
  if (study !== stored.study) {
    return { fresh: false, reason: `study changed (was ${stored.study})` };
  }
  if (studyNetworkKey(grid, study) !== stored.networkKey) {
    return { fresh: false, reason: "the network changed since this case was last run" };
  }
  if (optionKey(options) !== optionKey(stored.options)) {
    return { fresh: false, reason: "study options changed since this case was last run" };
  }
  if (packId !== stored.packId || packVersion !== stored.packVersion) {
    return {
      fresh: false,
      reason: `standards pack changed (was ${stored.packId ?? "none"}${stored.packVersion ? ` v${stored.packVersion}` : ""})`,
    };
  }
  return { fresh: true, reason: null };
}

/** Apply a freshly solved result to the registry, replacing any earlier one for the case. */
export function storeCaseResult(
  results: Record<string, CaseResult>,
  caseResult: CaseResult,
): Record<string, CaseResult> {
  return { ...results, [caseResult.caseId]: caseResult };
}

export function diffOptions(a: StudyOptions, b: StudyOptions): string[] {
  const changed: string[] = [];
  const keys = new Set([...Object.keys(a as Record<string, unknown>), ...Object.keys(b as Record<string, unknown>)]);
  for (const key of keys) {
    const av = (a as Record<string, unknown>)[key];
    const bv = (b as Record<string, unknown>)[key];
    if (JSON.stringify(av) !== JSON.stringify(bv)) changed.push(key);
  }
  return changed.sort();
}

export type ComparedValue = { a: number | null; b: number | null; difference: number | null; changed: boolean };

function numOrNull(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** Compare two case results: bus voltages, branch loading and fault currents.
 *  Returns rows keyed by element id plus new/cleared violation lists. */
export function compareCases(a: CaseResult, b: CaseResult): {
  title: string;
  voltages: Record<string, ComparedValue>;
  loadings: Record<string, ComparedValue>;
  faultCurrents: Record<string, ComparedValue>;
  incidentEnergy: Record<string, ComparedValue>;
  violationsAdded: string[];
  violationsCleared: string[];
} {
  const aBus = rec(rec(a.result).buses);
  const bBus = rec(rec(b.result).buses);
  const voltages: Record<string, ComparedValue> = {};
  for (const busId of new Set([...Object.keys(aBus), ...Object.keys(bBus)])) {
    const av = numOrNull(rec(aBus[busId]).vm_pu);
    const bv = numOrNull(rec(bBus[busId]).vm_pu);
    voltages[busId] = compareValue(av, bv);
  }

  const aLines = rec(rec(a.result).lines);
  const bLines = rec(rec(b.result).lines);
  const aTrafos = { ...rec(rec(a.result).transformers), ...rec(rec(a.result).transformers3w) };
  const bTrafos = { ...rec(rec(b.result).transformers), ...rec(rec(b.result).transformers3w) };
  const loadings: Record<string, ComparedValue> = {};
  for (const id of new Set([...Object.keys(aLines), ...Object.keys(bLines), ...Object.keys(aTrafos), ...Object.keys(bTrafos)])) {
    const av = numOrNull(rec(aLines[id] ?? aTrafos[id]).loading_percent);
    const bv = numOrNull(rec(bLines[id] ?? bTrafos[id]).loading_percent);
    loadings[id] = compareValue(av, bv);
  }

  const aSc = rec(rec(a.result).short_circuit);
  const bSc = rec(rec(b.result).short_circuit);
  const faultCurrents: Record<string, ComparedValue> = {};
  for (const busId of new Set([...Object.keys(aSc), ...Object.keys(bSc)])) {
    const av = numOrNull(rec(aSc[busId]).ikss_ka);
    const bv = numOrNull(rec(bSc[busId]).ikss_ka);
    faultCurrents[busId] = compareValue(av, bv);
  }

  const aArc = new Map((a.arc ?? []).map((row) => [row.bus_id, row.incident_energy_cal_cm2]));
  const bArc = new Map((b.arc ?? []).map((row) => [row.bus_id, row.incident_energy_cal_cm2]));
  const incidentEnergy: Record<string, ComparedValue> = {};
  for (const busId of new Set([...aArc.keys(), ...bArc.keys()])) {
    const av = numOrNull(aArc.get(busId));
    const bv = numOrNull(bArc.get(busId));
    incidentEnergy[busId] = compareValue(av, bv);
  }

  const aViolations = new Set(listOf(rec(a.result).violations).map((v) => violationKey(rec(v))));
  const bViolations = new Set(listOf(rec(b.result).violations).map((v) => violationKey(rec(v))));
  const violationsAdded = [...bViolations].filter((k) => !aViolations.has(k)).sort();
  const violationsCleared = [...aViolations].filter((k) => !bViolations.has(k)).sort();

  return {
    title: `${a.caseName ?? a.caseId} vs ${b.caseName ?? b.caseId}`,
    voltages,
    loadings,
    faultCurrents,
    incidentEnergy,
    violationsAdded,
    violationsCleared,
  };
}

function compareValue(a: number | null, b: number | null): ComparedValue {
  if (a == null && b == null) return { a: null, b: null, difference: null, changed: false };
  if (a == null) return { a: null, b, difference: null, changed: true };
  if (b == null) return { a, b: null, difference: null, changed: true };
  const difference = b - a;
  return { a, b, difference, changed: Math.abs(difference) > 1e-9 };
}

const listOf = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);

function violationKey(v: Record<string, unknown>): string {
  return `${String(v.rule)}|${String(v.element)}|${String(v.severity)}`;
}

function rec(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}
