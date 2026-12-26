import type { ElementKind, Grid } from "../model/flow";
import { fieldError, type FieldDef, BUS_FIELDS, EXTERNAL_GRID_FIELDS, GENERATOR_FIELDS, LINE_FIELDS, LOAD_FIELDS, MOTOR_FIELDS, PV_FIELDS, SHUNT_FIELDS, STORAGE_FIELDS, SWITCH_FIELDS, TRANSFORMER_FIELDS, TRANSFORMER3W_FIELDS } from "../model/fields";
import { checkTransformer, clockShift, transformerPatch } from "../model/transformer";
import { checkTransformer3W, clockShift3W } from "../model/transformer3w";
import { parseValue } from "../model/draft";
import type {
  Bus,
  ExternalGrid,
  Generator,
  Line,
  Load,
  Motor,
  Shunt,
  StaticGenerator,
  Storage,
  Switch,
  Transformer2W,
  Transformer3W,
} from "../model/voltgrid";

export type GitStatus = {
  is_repo?: boolean;
  path?: string;
  branch?: string;
  commit_count?: number;
  dirty_files?: string[];
};

export function formatDiffValue(value: unknown): string {
  const text = JSON.stringify(value) ?? String(value);
  return text.length > 60 ? `${text.slice(0, 60)}…` : text;
}

export function downloadTextFile(fileName: string, text: string, mime: string) {
  downloadBlob(new Blob([text], { type: mime }), fileName);
}

export function downloadBlob(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName;
  anchor.click();
  URL.revokeObjectURL(url);
}

export const palette: Array<{ kind: ElementKind; label: string }> = [
  { kind: "bus", label: "Busbar" },
  { kind: "external_grid", label: "External Grid" },
  { kind: "transformer", label: "Transformer" },
  { kind: "transformer3w", label: "Three-winding transformer" },
  { kind: "line", label: "Cable / Line" },
  { kind: "load", label: "Load" },
  { kind: "motor", label: "Motor" },
  { kind: "pv", label: "Solar PV" },
  { kind: "generator", label: "Generator" },
  { kind: "storage", label: "Battery BESS" },
  { kind: "shunt", label: "Capacitor bank" },
  { kind: "switch", label: "Circuit breaker" },
];
export const benchmarks = ["ieee9", "ieee14", "ieee30", "ieee33bw"] as const;

export type Element =
  | Bus
  | ExternalGrid
  | Transformer2W
  | Transformer3W
  | Motor
  | Line
  | Load
  | StaticGenerator
  | Generator
  | Storage
  | Shunt
  | Switch;
export type PropertySpec = { key: string; label: string; value: unknown; unit?: string };
export type AnalysisResult = { title: string; action: string; payload: unknown; summary: string[] };

export function formatCell(value: unknown): string {
  if (value == null) return "—";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(3);
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}

export function errorDetail(payload: unknown, fallback: string): string {
  const detail = (payload as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  // The engine sends {errors: [...]}, request checks send a list; an item is a text or {msg, loc}.
  const list = Array.isArray(detail) ? detail : (detail as { errors?: unknown } | null | undefined)?.errors;
  if (Array.isArray(list) && list.length) {
    return list.map((item) => {
      if (typeof item === "string") return item;
      const { msg, loc } = (item ?? {}) as { msg?: unknown; loc?: unknown };
      if (typeof msg !== "string") return JSON.stringify(item);
      const place = Array.isArray(loc) ? loc.filter((part) => part !== "body").join(" › ") : "";
      return place ? `${place}: ${msg}` : msg;
    }).join(" ");
  }
  if (detail != null) return JSON.stringify(detail);
  return fallback;
}

export function lineConstantNumberField(label: string, value: number | null, onChange: (next: number | null) => void) {
  return (
    <label className="study-field">
      <span>{label}</span>
      <input type="number" step="any" value={value ?? ""} onChange={(event) => {
        const raw = event.target.value;
        onChange(raw === "" ? null : Number(raw));
      }} />
    </label>
  );
}

export function records(grid: Grid, kind: ElementKind): Element[] {
  switch (kind) {
    case "bus": return grid.buses ?? [];
    case "external_grid": return grid.external_grids ?? [];
    case "transformer": return grid.transformers ?? [];
    case "transformer3w": return grid.transformers3w ?? [];
    case "motor": return grid.motors ?? [];
    case "line": return grid.lines ?? [];
    case "load": return grid.loads ?? [];
    case "pv": return grid.static_generators ?? [];
    case "generator": return grid.generators ?? [];
    case "storage": return grid.storages ?? [];
    case "shunt": return grid.shunts ?? [];
    case "switch": return grid.switches ?? [];
  }
}

export function elementName(element: Element): string {
  return ("name" in element && element.name) || element.id;
}

export function objectRecord(element: Element): Record<string, unknown> {
  return element as unknown as Record<string, unknown>;
}

export function specsFor(kind: ElementKind, element: Element): PropertySpec[] {
  const value = objectRecord(element);
  const reliability = (value.reliability && typeof value.reliability === "object" ? value.reliability : {}) as Record<string, unknown>;
  if (kind === "transformer") {
    return TRANSFORMER_FIELDS
      .filter((def) => def.quick || def.key.startsWith("reliability."))
      .map((def) => {
        if (def.key.startsWith("reliability.")) {
          const sub = def.key.slice("reliability.".length);
          return { key: `reliability_${sub}`, label: def.label, value: reliability[sub] ?? def.fallback ?? "", unit: def.unit };
        }
        return { key: def.key, label: def.label, value: value[def.key] ?? def.fallback ?? "", unit: def.unit };
      });
  }
  if (kind === "transformer3w") {
    return TRANSFORMER3W_FIELDS.filter((def) => def.quick || def.key.startsWith("reliability."))
      .map((def) => {
        if (def.key.startsWith("reliability.")) {
          const sub = def.key.slice("reliability.".length);
          return { key: `reliability_${sub}`, label: def.label, value: reliability[sub] ?? def.fallback ?? "", unit: def.unit };
        }
        return { key: def.key, label: def.label, value: value[def.key] ?? def.fallback ?? "", unit: def.unit };
      });
  }
  const fields: Partial<Record<Exclude<ElementKind, "transformer">, Array<[string, string, string?]>>> = {
    bus: [["name", "Name"], ["vn_kv", "Nominal voltage", "kV"]],
    external_grid: [["name", "Name"], ["bus", "Connected bus"], ["vm_pu", "Voltage", "p.u."], ["s_sc_max_mva", "Short-circuit power", "MVA"], ["rx_max", "R/X ratio"]],
    motor: [["name", "Name"], ["bus", "Connected bus"], ["kind", "Machine type"], ["pn_mech_mw", "Mechanical power", "MW"], ["cos_phi", "Power factor"], ["efficiency_percent", "Efficiency", "%"], ["loading_percent", "Loading", "%"], ["lrc_pu", "Locked-rotor current", "× In"], ["rx", "R/X ratio"], ["xdss_pu", "Subtransient reactance (synchronous)", "p.u."]],
    line: [["name", "Name"], ["from_bus", "From bus"], ["to_bus", "To bus"], ["length_km", "Length", "km"], ["r_ohm_per_km", "Resistance", "Ω/km"], ["x_ohm_per_km", "Reactance", "Ω/km"], ["max_i_ka", "Rated current", "kA"]],
    load: [["name", "Name"], ["bus", "Connected bus"], ["p_mw", "Active power", "MW"], ["q_mvar", "Reactive power", "Mvar"], ["customers", "Customers"], ["phases", "Phases"], ["p_a_mw", "Phase A active power", "MW"], ["p_b_mw", "Phase B active power", "MW"], ["p_c_mw", "Phase C active power", "MW"], ["q_a_mvar", "Phase A reactive power", "Mvar"], ["q_b_mvar", "Phase B reactive power", "Mvar"], ["q_c_mvar", "Phase C reactive power", "Mvar"]],
    pv: [["name", "Name"], ["bus", "Connected bus"], ["p_mw", "Active power", "MW"], ["q_mvar", "Reactive power", "Mvar"], ["sn_mva", "Rated power", "MVA"]],
    generator: [["name", "Name"], ["bus", "Connected bus"], ["p_mw", "Active power", "MW"], ["sn_mva", "Rated power", "MVA"], ["vm_pu", "Voltage setpoint", "p.u."], ["cos_phi", "Rated power factor"], ["xdss_pu", "Subtransient reactance X''d", "p.u."], ["xdp_pu", "Transient reactance X'd", "p.u."], ["h_s", "Inertia constant H", "s"]],
    storage: [["name", "Name"], ["bus", "Connected bus"], ["p_mw", "Active power", "MW"], ["max_e_mwh", "Energy capacity", "MWh"], ["soc_percent", "State of charge", "%"]],
    shunt: [["name", "Name"], ["bus", "Connected bus"], ["q_mvar", "Reactive power", "Mvar"], ["p_mw", "Active power", "MW"]],
    switch: [["name", "Name"], ["kind", "Switch type"], ["instrument", "Instrument transformer"], ["bus", "Connected bus"], ["element", "Element"], ["closed", "Closed"], ["rated_breaking_ka", "Breaking rating", "kA"], ["rated_making_ka", "Making rating", "kA"], ["rated_current_a", "Rated current", "A"]],
  };
  const relFields: Array<[string, string, string?]> = [
    ["reliability_failure_rate_per_year", "Failure rate", "failures/year"],
    ...(kind === "line" ? [["reliability_failure_rate_per_km_year", "Failure rate", "failures/km-year"] as [string, string, string]] : []),
    ["reliability_repair_time_h", "Repair time", "h"],
    ["reliability_switching_time_h", "Switching time", "h"],
  ];
  return [...(fields[kind] ?? []), ...relFields].map(([key, label, unit]) => ({
    key,
    label,
    value: key.startsWith("reliability_") ? reliability[key.slice("reliability_".length)] ?? "" : value[key] ?? "",
    unit,
  }));
}

export function patchItem<T extends { id: string }>(items: T[] | undefined, id: string, patch: Partial<T>): T[] {
  return (items ?? []).map((item) => item.id === id ? { ...item, ...patch } : item);
}

const FIELDS_BY_KIND: Record<ElementKind, FieldDef[]> = {
  bus: BUS_FIELDS,
  external_grid: EXTERNAL_GRID_FIELDS,
  transformer: TRANSFORMER_FIELDS,
  transformer3w: TRANSFORMER3W_FIELDS,
  motor: MOTOR_FIELDS,
  line: LINE_FIELDS,
  load: LOAD_FIELDS,
  pv: PV_FIELDS,
  generator: GENERATOR_FIELDS,
  storage: STORAGE_FIELDS,
  shunt: SHUNT_FIELDS,
  switch: SWITCH_FIELDS,
};

const COLLECTION_BY_KIND: Record<ElementKind, string> = {
  bus: "buses",
  external_grid: "external_grids",
  transformer: "transformers",
  transformer3w: "transformers3w",
  motor: "motors",
  line: "lines",
  load: "loads",
  pv: "static_generators",
  generator: "generators",
  storage: "storages",
  shunt: "shunts",
  switch: "switches",
};

/** Keep a load's total and its phase values in step. Loads without phase values keep only the total. */
function loadPowerPatch(load: Record<string, unknown>, field: string, value: number | null): Record<string, unknown> {
  const match = /^(p|q)(_[abc])?_(mw|mvar)$/.exec(field);
  if (!match) return { [field]: value };
  const [, base, phase, unit] = match;
  const keys = ["a", "b", "c"].map((name) => `${base}_${name}_${unit}`);
  const num = (item: unknown) => (typeof item === "number" ? item : 0);
  if (phase) {
    const next: Record<string, unknown> = { ...load, [field]: value };
    // The first phase value given makes the load a per-phase one: the engine then sums both P and Q.
    const patch: Record<string, unknown> = { [field]: value };
    const all = ["p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"];
    if (all.every((key) => next[key] == null)) return patch;
    patch[`${base}_${unit}`] = keys.reduce((sum, key) => sum + num(next[key]), 0);
    const [other, otherUnit] = base === "p" ? ["q", "mvar"] : ["p", "mw"];
    const otherKeys = ["a", "b", "c"].map((name) => `${other}_${name}_${otherUnit}`);
    const total = num(load[`${other}_${otherUnit}`]);
    if (otherKeys.every((key) => next[key] == null) && total !== 0) for (const key of otherKeys) patch[key] = total / 3;
    return patch;
  }
  const split = ["p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"].some((key) => load[key] != null);
  if (!split || value == null) return { [field]: value };
  const before = keys.reduce((sum, key) => sum + num(load[key]), 0);
  return { [field]: value, ...Object.fromEntries(keys.map((key) => [key, before ? (num(load[key]) * value) / before : value / 3])) };
}

/** Set one field from its typed text. Returns the same grid when the value is refused. */
export function updateProperty(grid: Grid, kind: ElementKind, id: string, field: string, rawValue: string): Grid {
  const key = field.startsWith("reliability_") ? `reliability.${field.slice("reliability_".length)}` : field;
  const def = FIELDS_BY_KIND[kind].find((item) => item.key === key);
  if (!def) return grid;
  const collection = COLLECTION_BY_KIND[kind];
  const rows = ((grid as unknown as Record<string, unknown>)[collection] ?? []) as Array<Record<string, unknown>>;
  const before = rows.find((item) => item.id === id);
  if (!before) return grid;
  let parsed: unknown;
  if (def.kind === "flag") {
    parsed = rawValue === "true" ? true : rawValue === "false" ? false : rawValue === "" && def.optional ? null : rawValue;
  } else {
    parsed = parseValue(def, rawValue);
    if ((def.kind === "choice" || def.kind === "bus") && def.optional && parsed === "") parsed = null;
  }
  if (fieldError(def, parsed) !== null) return grid;
  let patch: Record<string, unknown>;
  if (key.startsWith("reliability.")) {
    const existing = before.reliability && typeof before.reliability === "object" ? (before.reliability as Record<string, unknown>) : {};
    patch = { reliability: { ...existing, [key.slice("reliability.".length)]: parsed } };
  } else if (kind === "load") {
    patch = loadPowerPatch(before, key, parsed as number | null);
  } else {
    patch = { [key]: parsed };
  }
  if (kind === "transformer") {
    const shift = key === "vector_group" ? clockShift(String(parsed)) : null;
    if (shift !== null) patch.shift_degree = shift;
    patch = transformerPatch(before, patch);
    // Refuse an edit that breaks a rule between fields, such as a tap position outside its range.
    const known = checkTransformer(before as unknown as Transformer2W, grid.buses ?? []).errors;
    if (Object.keys(checkTransformer({ ...before, ...patch } as unknown as Transformer2W, grid.buses ?? []).errors).some((name) => !known[name])) return grid;
  }
  if (kind === "transformer3w") {
    const shifts = key === "vector_group" ? clockShift3W(String(parsed)) : null;
    if (shifts) {
      patch.shift_mv_degree = shifts.mv;
      patch.shift_lv_degree = shifts.lv;
    }
    patch = transformerPatch(before, patch);
    const known = checkTransformer3W(before as unknown as Transformer3W, grid.buses ?? []).errors;
    if (Object.keys(checkTransformer3W({ ...before, ...patch } as unknown as Transformer3W, grid.buses ?? []).errors).some((name) => !known[name])) return grid;
  }
  return { ...grid, [collection]: rows.map((item) => (item.id === id ? { ...item, ...patch } : item)) } as Grid;
}

export type AutofixSuggestion = {
  element_id?: string;
  element_kind?: string;
  issue?: string;
  proposed_change?: unknown;
  rationale?: string;
  field?: string;
  value?: unknown;
};

/** Machine-usable patch from an autofix suggestion, or null for prose-only
 *  suggestions (the core autofix shape uses a string ``proposed_change``). */
export function autofixPatch(suggestion: AutofixSuggestion): { elementId: string; patch: Record<string, unknown> } | null {
  const elementId = suggestion.element_id ?? "";
  if (!elementId) return null;
  if (typeof suggestion.field === "string" && suggestion.field && "value" in suggestion) {
    return { elementId, patch: { [suggestion.field]: suggestion.value } };
  }
  const change = suggestion.proposed_change;
  if (change && typeof change === "object" && !Array.isArray(change)) {
    return { elementId, patch: change as Record<string, unknown> };
  }
  return null;
}

export function applyAutofixPatch(grid: Grid, suggestion: AutofixSuggestion): Grid {
  const parsed = autofixPatch(suggestion);
  if (!parsed) return grid;
  const collections = [
    "buses", "external_grids", "lines", "transformers", "transformers3w", "loads", "motors",
    "static_generators", "generators", "storages", "shunts", "switches", "relays", "coordination_pairs",
  ] as const;
  const next = { ...grid } as Record<string, unknown>;
  for (const key of collections) {
    const rows = next[key] as Array<Record<string, unknown>> | undefined;
    if (rows?.some((row) => row.id === parsed.elementId)) {
      next[key] = rows.map((row) => (row.id === parsed.elementId ? { ...row, ...parsed.patch } : row));
      break;
    }
  }
  return { ...next, results: {} } as Grid;
}
