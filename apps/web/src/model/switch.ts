import { readField } from "./draft";
import { fieldError, SWITCH_FIELDS, type FieldDef } from "./fields";
import type { Bus, Line, Switch, Transformer2W, Transformer3W } from "./voltgrid";

const FIELD_BY_KEY = new Map(SWITCH_FIELDS.map((def) => [def.key, def]));

export type SwitchGrid = {
  buses?: Bus[] | null;
  lines?: Line[] | null;
  transformers?: Transformer2W[] | null;
  transformers3w?: Transformer3W[] | null;
};

const positiveNumber = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) && value > 0 ? value : null;

const finitePositive = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) && value > 0 ? value : null;

const isGiven = (value: unknown): boolean =>
  value !== undefined && value !== null && !(typeof value === "string" && value.trim() === "");

const numbersMatch = (a: number, b: number): boolean => {
  if (a === b) return true;
  const scale = Math.max(Math.abs(a), Math.abs(b));
  return scale > 0 && Math.abs(a - b) <= 1e-9 * scale;
};

const formatNumber = (value: number): string =>
  Number.isInteger(value) ? String(value) : String(+value.toFixed(2));

/** Read a field's raw value, including nested `reliability.*` keys. */
export function readSwitchField(
  item: Partial<Switch> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function switchTypeLabel(kind?: string | null): string {
  switch (kind) {
    case "LBS":
      return "load-break switch";
    case "DS":
      return "disconnector";
    case "FUSE":
      return "fuse";
    default:
      return "breaker";
  }
}

/** Device class from a catalogue record, falling back to the name. */
export function catalogueClass(record: Record<string, unknown>): string {
  const direct = typeof record.class === "string" ? record.class.trim() : "";
  if (direct) return direct;
  const match = /\b(MCCB|ACB|VCB)\b/.exec(String(record.name ?? ""));
  return match ? match[1] : "breaker";
}

/** A current range such as [160, 250], or null for a fixed-current record. */
export function catalogueRatingRange(record: Record<string, unknown>): [number, number] | null {
  const raw = record.rated_current_range_a;
  if (Array.isArray(raw) && raw.length === 2) {
    const min = Number(raw[0]);
    const max = Number(raw[1]);
    if (Number.isFinite(min) && Number.isFinite(max) && min > 0 && max >= min) return [min, max];
  }
  return null;
}

/** Rebuild a name from the ratings. The type label comes from the catalogue class when known. */
export function buildSwitchName(
  item: Partial<Switch> | Record<string, unknown>,
  typeLabel?: string,
): string {
  const current = positiveNumber(item.rated_current_a);
  const breaking = positiveNumber(item.rated_breaking_ka);
  const type = typeLabel ?? switchTypeLabel(typeof item.kind === "string" ? item.kind : null);
  let name = current != null ? `${formatNumber(current)} A` : "";
  name += name ? ` ${type}` : type;
  if (breaking != null) name += `, ${formatNumber(breaking)} kA`;
  return name;
}

/** A catalogue name that carries a current other than its rated current or range. */
export function switchNameIssue(record: Record<string, unknown>): string | null {
  const name = String(record.name ?? "");
  const currents = [...name.matchAll(/(\d+(?:[.,]\d+)?)\s*A\b/g)]
    .map((match) => Number(match[1].replace(",", ".")))
    .filter((value) => Number.isFinite(value));
  const range = catalogueRatingRange(record);
  const fixed = positiveNumber(record.rated_current_a);
  const allowed = new Set<number>();
  if (range) {
    allowed.add(range[0]);
    allowed.add(range[1]);
  } else if (fixed != null) {
    allowed.add(fixed);
  }
  if (allowed.size === 0) return null;
  const extra = currents.filter((value) => !allowed.has(value));
  if (extra.length === 0) return null;
  const listed = extra.map((value) => `${formatNumber(value)} A`).join(", ");
  const rated = range
    ? `${formatNumber(range[0])}–${formatNumber(range[1])} A`
    : fixed != null
      ? `${formatNumber(fixed)} A`
      : "no rated current";
  return `The catalogue name says ${listed}, but the rated current is ${rated}; the name will be rebuilt from the ratings.`;
}

/** Map a catalogue record to switch settings. The connection stays with the switch. */
export function fromSwitchCatalogue(
  record: Record<string, unknown>,
  rating: number | null,
): Partial<Switch> {
  const mapped: Partial<Switch> = {};
  if (typeof record.id === "string" && record.id) mapped.catalog_ref = record.id;
  mapped.kind = "CB";
  const range = catalogueRatingRange(record);
  const current = range ? positiveNumber(rating) : positiveNumber(record.rated_current_a);
  if (current != null) mapped.rated_current_a = current;
  const breaking = positiveNumber(record.rated_breaking_ka);
  if (breaking != null) mapped.rated_breaking_ka = breaking;
  const making = positiveNumber(record.rated_making_ka);
  if (making != null) mapped.rated_making_ka = making;
  return mapped;
}

/** Why a catalogue record cannot be applied with the chosen rating, or null. */
export function canApplySwitchCatalogue(
  record: Record<string, unknown>,
  rating: number | null,
  currentKind?: string | null,
): string | null {
  if (currentKind === "DS") {
    return "Disconnectors cannot use a breaker type from the catalogue.";
  }
  const range = catalogueRatingRange(record);
  const fixed = positiveNumber(record.rated_current_a);
  if (range) {
    if (rating == null) {
      return `Choose a rated current between ${formatNumber(range[0])} and ${formatNumber(range[1])} A.`;
    }
    if (rating < range[0] || rating > range[1]) {
      return `Rated current must be between ${formatNumber(range[0])} and ${formatNumber(range[1])} A.`;
    }
  } else if (fixed == null) {
    return "This catalogue record has no rated current.";
  }
  if (positiveNumber(record.rated_breaking_ka) == null) {
    return "This catalogue record has no breaking capacity.";
  }
  if (positiveNumber(record.rated_making_ka) == null) {
    return "This catalogue record has no making capacity.";
  }
  return null;
}

export function changedFromSwitchCatalogue(
  item: Partial<Switch> | Record<string, unknown>,
  record: Record<string, unknown>,
  rating: number | null,
): Array<{ key: string; now: unknown; type: unknown }> {
  const mapped = fromSwitchCatalogue(record, rating);
  const diffs: Array<{ key: string; now: unknown; type: unknown }> = [];
  for (const [key, typeVal] of Object.entries(mapped)) {
    if (key === "catalog_ref" || key === "name") continue;
    const def = FIELD_BY_KEY.get(key);
    const now = def ? readSwitchField(item, def) : (item as Record<string, unknown>)[key];
    const equal = typeof now === "number" && typeof typeVal === "number"
      ? numbersMatch(now, typeVal)
      : now === typeVal;
    if (!equal) diffs.push({ key, now, type: typeVal });
  }
  return diffs;
}

function switchElement(
  grid: SwitchGrid,
  elementType: unknown,
  elementId: unknown,
): Line | Transformer2W | Transformer3W | Bus | null {
  if (typeof elementId !== "string" || !elementId) return null;
  switch (elementType) {
    case "line":
      return grid.lines?.find((item) => item.id === elementId) ?? null;
    case "transformer":
      return grid.transformers?.find((item) => item.id === elementId) ?? null;
    case "transformer3w":
      return grid.transformers3w?.find((item) => item.id === elementId) ?? null;
    case "bus":
      return grid.buses?.find((item) => item.id === elementId) ?? null;
    default:
      return null;
  }
}

function isOneEnd(element: Line | Transformer2W | Transformer3W, busId: string): boolean {
  if ("from_bus" in element) return element.from_bus === busId || element.to_bus === busId;
  if ("mv_bus" in element) return [element.hv_bus, element.mv_bus, element.lv_bus].includes(busId);
  return element.hv_bus === busId || element.lv_bus === busId;
}

export function checkSwitch(
  item: Partial<Switch> | Record<string, unknown>,
  buses: Bus[],
  grid: SwitchGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of SWITCH_FIELDS) {
    const val = readSwitchField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  const busId = readSwitchField(item, FIELD_BY_KEY.get("bus")!);
  const elementType = readSwitchField(item, FIELD_BY_KEY.get("element_type")!);
  const elementId = readSwitchField(item, FIELD_BY_KEY.get("element")!);
  const bus = buses.find((candidate) => candidate.id === busId);
  if (typeof busId !== "string" || !busId) errors.bus ??= "Choose a busbar.";
  else if (!bus) errors.bus ??= "Bus does not exist.";

  if (elementType === "bus") {
    const other = buses.find((candidate) => candidate.id === elementId);
    if (typeof elementId !== "string" || !elementId) errors.element ??= "Enter the other busbar.";
    else if (!other) errors.element ??= "Bus does not exist.";
    else if (other.id === bus?.id) errors.element ??= "The other bus must be different from the connected bus.";
  } else {
    const element = switchElement(grid, elementType, elementId);
    if (typeof elementId !== "string" || !elementId) errors.element ??= "Enter the connected equipment.";
    else if (!element) errors.element ??= "Connected equipment of this type does not exist.";
    else if (bus && typeof busId === "string" && !isOneEnd(element as Line | Transformer2W | Transformer3W, busId)) {
      errors.bus ??= "The bus must be one end of the connected equipment.";
    }
  }

  const breaking = readSwitchField(item, FIELD_BY_KEY.get("rated_breaking_ka")!);
  const making = readSwitchField(item, FIELD_BY_KEY.get("rated_making_ka")!);
  const current = readSwitchField(item, FIELD_BY_KEY.get("rated_current_a")!);
  const breakingNum = finitePositive(breaking);
  const makingNum = finitePositive(making);
  if (breakingNum != null && makingNum != null && makingNum < breakingNum) {
    errors.rated_making_ka ??= "Making capacity cannot be below breaking capacity.";
  }
  if (!isGiven(breaking)) warnings.push("Breaking capacity is missing, so the fault duty cannot be calculated.");
  if (!isGiven(making)) warnings.push("Making capacity is missing, so the making duty cannot be calculated.");
  if (!isGiven(current)) warnings.push("Rated current is missing, so the overload check cannot be done.");
  const instrument = readSwitchField(item, FIELD_BY_KEY.get("instrument")!);
  if (instrument === "CT" || instrument === "PT") {
    warnings.push("CT or PT is a drawing label, not used in studies.");
  }

  return { errors, warnings };
}

/** The load-flow results a switch overload needs: bus voltage and branch power. */
export type SwitchLoadFlow = {
  buses?: Record<string, { vm_pu: number }> | null;
  lines?: Record<string, { p_from_mw: number; q_from_mvar: number; p_to_mw: number; q_to_mvar: number }> | null;
  transformers?: Record<string, { p_from_mw: number; q_from_mvar: number; p_to_mw: number; q_to_mvar: number }> | null;
};

function branchCurrentA(
  pMw: number,
  qMvar: number,
  grid: SwitchGrid,
  busId: string,
  lf: SwitchLoadFlow,
): number | null {
  const bus = grid.buses?.find((item) => item.id === busId);
  const vm = lf.buses?.[busId]?.vm_pu;
  if (!bus || !vm || bus.vn_kv <= 0 || vm <= 0) return null;
  return (Math.hypot(pMw, qMvar) / (Math.sqrt(3) * vm * bus.vn_kv)) * 1000;
}

/**
 * Current through a switch on its own side of a line or two-winding transformer,
 * using the branch power at that bus, as the engine's breaker overload check does.
 * Three-winding transformers and bus couplers have no branch result and return null.
 */
export function switchLoadCurrentA(
  sw: Switch,
  grid: SwitchGrid,
  lf: SwitchLoadFlow | null | undefined,
): number | null {
  if (!lf) return null;
  if (sw.element_type === "line") {
    const line = grid.lines?.find((item) => item.id === sw.element);
    const branch = lf.lines?.[sw.element];
    if (!line || !branch) return null;
    const fromSide = sw.bus === line.from_bus;
    const toSide = sw.bus === line.to_bus;
    if (!fromSide && !toSide) return null;
    return branchCurrentA(
      fromSide ? branch.p_from_mw : branch.p_to_mw,
      fromSide ? branch.q_from_mvar : branch.q_to_mvar,
      grid,
      sw.bus,
      lf,
    );
  }
  if (sw.element_type === "transformer") {
    const trafo = grid.transformers?.find((item) => item.id === sw.element);
    const branch = lf.transformers?.[sw.element];
    if (!trafo || !branch) return null;
    const fromSide = sw.bus === trafo.hv_bus;
    const toSide = sw.bus === trafo.lv_bus;
    if (!fromSide && !toSide) return null;
    return branchCurrentA(
      fromSide ? branch.p_from_mw : branch.p_to_mw,
      fromSide ? branch.q_from_mvar : branch.q_to_mvar,
      grid,
      sw.bus,
      lf,
    );
  }
  return null;
}

/** Load current as a percentage of rated current, or null when it cannot be checked. */
export function switchOverloadPercent(sw: Switch, loadA: number | null): number | null {
  if (loadA == null || sw.rated_current_a == null || sw.rated_current_a <= 0) return null;
  return (loadA / sw.rated_current_a) * 100;
}