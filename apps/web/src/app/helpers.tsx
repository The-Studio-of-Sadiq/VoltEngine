import type { ElementKind, Grid } from "../model/flow";
import { fieldError, TRANSFORMER_FIELDS } from "../model/fields";
import { checkTransformer, clockShift } from "../model/transformer";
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
  const fields: Record<Exclude<ElementKind, "transformer">, Array<[string, string, string?]>> = {
    bus: [["name", "Name"], ["vn_kv", "Nominal voltage", "kV"]],
    external_grid: [["name", "Name"], ["bus", "Connected bus"], ["vm_pu", "Voltage", "p.u."], ["s_sc_max_mva", "Short-circuit power", "MVA"], ["rx_max", "R/X ratio"]],
    transformer3w: [["name", "Name"], ["hv_bus", "HV bus"], ["mv_bus", "MV bus"], ["lv_bus", "LV bus"], ["sn_hv_mva", "HV rating", "MVA"], ["sn_mv_mva", "MV rating", "MVA"], ["sn_lv_mva", "LV rating", "MVA"], ["vn_hv_kv", "HV rated voltage", "kV"], ["vn_mv_kv", "MV rated voltage", "kV"], ["vn_lv_kv", "LV rated voltage", "kV"], ["vk_hv_percent", "HV-MV impedance", "%"], ["vk_mv_percent", "MV-LV impedance", "%"], ["vk_lv_percent", "HV-LV impedance", "%"], ["vkr_hv_percent", "HV-MV resistance", "%"], ["vkr_mv_percent", "MV-LV resistance", "%"], ["vkr_lv_percent", "HV-LV resistance", "%"], ["shift_mv_degree", "MV phase shift", "°"], ["shift_lv_degree", "LV phase shift", "°"]],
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
  return [...fields[kind], ...relFields].map(([key, label, unit]) => ({
    key,
    label,
    value: key.startsWith("reliability_") ? reliability[key.slice("reliability_".length)] ?? "" : value[key] ?? "",
    unit,
  }));
}

export function patchItem<T extends { id: string }>(items: T[] | undefined, id: string, patch: Partial<T>): T[] {
  return (items ?? []).map((item) => item.id === id ? { ...item, ...patch } : item);
}

export function updateProperty(grid: Grid, kind: ElementKind, id: string, field: string, rawValue: string): Grid {
  if (kind === "transformer") {
    const key = field.startsWith("reliability_") ? `reliability.${field.slice("reliability_".length)}` : field;
    const def = TRANSFORMER_FIELDS.find((item) => item.key === key);
    if (!def) return grid;
    let parsed: unknown;
    if (def.kind === "number" || def.kind === "integer") {
      if (rawValue.trim() === "") {
        parsed = null;
      } else {
        if (fieldError(def, rawValue) !== null) return grid;
        parsed = Number(rawValue.trim());
      }
    } else if (def.kind === "flag") {
      parsed = rawValue === "true" ? true : rawValue === "false" ? false : rawValue;
    } else {
      parsed = rawValue;
    }
    if (fieldError(def, parsed) !== null) return grid;
    if (def.key.startsWith("reliability.")) {
      const sub = def.key.slice("reliability.".length);
      const existing = grid.transformers?.find((item) => item.id === id)?.reliability;
      const reliability = existing && typeof existing === "object" ? existing : {};
      return { ...grid, transformers: patchItem(grid.transformers, id, { reliability: { ...reliability, [sub]: parsed as number | null } }) };
    }
    const patch: Record<string, unknown> = { [def.key]: parsed };
    if (def.key === "vector_group") {
      const shift = clockShift(String(parsed));
      if (shift !== null) patch.shift_degree = shift;
    }
    // Refuse an edit that breaks a rule between fields, such as a tap position outside its range.
    const before = grid.transformers?.find((item) => item.id === id);
    if (!before) return grid;
    const known = checkTransformer(before, grid.buses ?? []).errors;
    if (Object.keys(checkTransformer({ ...before, ...patch }, grid.buses ?? []).errors).some((name) => !known[name])) return grid;
    return { ...grid, transformers: patchItem(grid.transformers, id, patch as Partial<Transformer2W>) };
  }
  const numberValue = rawValue === "" ? undefined : Number(rawValue);
  if (field.startsWith("reliability_")) {
    const collections: Record<ElementKind, string> = { bus: "buses", external_grid: "external_grids", transformer: "transformers", transformer3w: "transformers3w", motor: "motors", line: "lines", load: "loads", pv: "static_generators", generator: "generators", storage: "storages", shunt: "shunts", switch: "switches" };
    const collection = collections[kind];
    const rows = ((grid as unknown as Record<string, unknown>)[collection] ?? []) as Array<Record<string, unknown>>;
    const reliability = (rows.find((item) => item.id === id)?.reliability && typeof rows.find((item) => item.id === id)?.reliability === "object" ? rows.find((item) => item.id === id)?.reliability : {}) as Record<string, unknown>;
    const key = field.slice("reliability_".length);
    return { ...grid, [collection]: rows.map((item) => item.id === id ? { ...item, reliability: { ...reliability, [key]: numberValue } } : item) } as Grid;
  }
  if (kind === "load") {
    // The solver uses the phases when any are given, so the total and the phases must agree.
    const load = grid.loads?.find((item) => item.id === id) as unknown as Record<string, number | null | undefined> | undefined;
    const [, base, phase] = /^(p|q)_(?:([abc])_)?(?:mw|mvar)$/.exec(field) ?? [];
    if (load && base && numberValue !== undefined && Number.isFinite(numberValue)) {
      const unit = base === "p" ? "mw" : "mvar";
      const keys = ["a", "b", "c"].map((name) => `${base}_${name}_${unit}`);
      const split = ["p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"].some((key) => load[key] != null);
      if (phase) {
        const total = keys.reduce((sum, key) => sum + (key === field ? numberValue : load[key] ?? 0), 0);
        return { ...grid, loads: patchItem(grid.loads, id, { [field]: numberValue, [`${base}_${unit}`]: total }) };
      }
      if (split) {
        const before = keys.reduce((sum, key) => sum + (load[key] ?? 0), 0);
        const phases = Object.fromEntries(keys.map((key) => [key, before ? ((load[key] ?? 0) * numberValue) / before : numberValue / 3]));
        return { ...grid, loads: patchItem(grid.loads, id, { [field]: numberValue, ...phases }) };
      }
    }
  }
  switch (kind) {
    case "transformer3w": {
      if (["name", "hv_bus", "mv_bus", "lv_bus"].includes(field)) return { ...grid, transformers3w: patchItem(grid.transformers3w, id, { [field]: rawValue }) };
      if (numberValue !== undefined && Number.isFinite(numberValue)) return { ...grid, transformers3w: patchItem(grid.transformers3w, id, { [field]: numberValue }) };
      break;
    }
    case "motor": {
      if (field === "kind") return { ...grid, motors: patchItem(grid.motors, id, { kind: rawValue === "synchronous" ? "synchronous" : "induction" }) };
      if (["name", "bus"].includes(field)) return { ...grid, motors: patchItem(grid.motors, id, { [field]: rawValue }) };
      if (field === "xdss_pu" || field === "rx") return { ...grid, motors: patchItem(grid.motors, id, { [field]: numberValue }) };
      if (numberValue !== undefined && Number.isFinite(numberValue)) return { ...grid, motors: patchItem(grid.motors, id, { [field]: numberValue }) };
      break;
    }
    case "bus":
      if (field === "name") return { ...grid, buses: patchItem(grid.buses, id, { name: rawValue }) };
      if (field === "vn_kv" && numberValue !== undefined) return { ...grid, buses: patchItem(grid.buses, id, { vn_kv: numberValue }) };
      break;
    case "external_grid":
      if (field === "name") return { ...grid, external_grids: patchItem(grid.external_grids, id, { name: rawValue }) };
      if (field === "bus") return { ...grid, external_grids: patchItem(grid.external_grids, id, { bus: rawValue }) };
      if (field === "vm_pu" && numberValue !== undefined) return { ...grid, external_grids: patchItem(grid.external_grids, id, { vm_pu: numberValue }) };
      if (field === "s_sc_max_mva" && numberValue !== undefined) return { ...grid, external_grids: patchItem(grid.external_grids, id, { s_sc_max_mva: numberValue }) };
      if (field === "rx_max" && numberValue !== undefined) return { ...grid, external_grids: patchItem(grid.external_grids, id, { rx_max: numberValue }) };
      break;
    case "line":
      if (field === "name") return { ...grid, lines: patchItem(grid.lines, id, { name: rawValue }) };
      if (field === "from_bus") return { ...grid, lines: patchItem(grid.lines, id, { from_bus: rawValue }) };
      if (field === "to_bus") return { ...grid, lines: patchItem(grid.lines, id, { to_bus: rawValue }) };
      if (numberValue !== undefined) {
        if (field === "length_km") return { ...grid, lines: patchItem(grid.lines, id, { length_km: numberValue }) };
        if (field === "r_ohm_per_km") return { ...grid, lines: patchItem(grid.lines, id, { r_ohm_per_km: numberValue }) };
        if (field === "x_ohm_per_km") return { ...grid, lines: patchItem(grid.lines, id, { x_ohm_per_km: numberValue }) };
        if (field === "max_i_ka") return { ...grid, lines: patchItem(grid.lines, id, { max_i_ka: numberValue }) };
      }
      break;
    case "load":
      if (field === "name") return { ...grid, loads: patchItem(grid.loads, id, { name: rawValue }) };
      if (field === "bus") return { ...grid, loads: patchItem(grid.loads, id, { bus: rawValue }) };
      if (field === "phases") return { ...grid, loads: patchItem(grid.loads, id, { phases: rawValue as "abc" | "a" | "b" | "c" | "ab" | "bc" | "ca" }) };
      if (numberValue !== undefined) {
        if (field === "customers") return { ...grid, loads: patchItem(grid.loads, id, { customers: numberValue }) };
        const load = grid.loads?.find((item) => item.id === id);
        if (load && ["p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"].includes(field)) {
          const updated = { ...load, [field]: numberValue };
          updated.p_mw = (updated.p_a_mw ?? 0) + (updated.p_b_mw ?? 0) + (updated.p_c_mw ?? 0);
          updated.q_mvar = (updated.q_a_mvar ?? 0) + (updated.q_b_mvar ?? 0) + (updated.q_c_mvar ?? 0);
          return { ...grid, loads: patchItem(grid.loads, id, updated) };
        }
        if (field === "p_mw") return { ...grid, loads: patchItem(grid.loads, id, { p_mw: numberValue }) };
        if (field === "q_mvar") return { ...grid, loads: patchItem(grid.loads, id, { q_mvar: numberValue }) };
      }
      break;
    case "pv":
      if (field === "name") return { ...grid, static_generators: patchItem(grid.static_generators, id, { name: rawValue }) };
      if (field === "bus") return { ...grid, static_generators: patchItem(grid.static_generators, id, { bus: rawValue }) };
      if (numberValue !== undefined) {
        if (field === "p_mw") return { ...grid, static_generators: patchItem(grid.static_generators, id, { p_mw: numberValue }) };
        if (field === "q_mvar") return { ...grid, static_generators: patchItem(grid.static_generators, id, { q_mvar: numberValue }) };
        if (field === "sn_mva") return { ...grid, static_generators: patchItem(grid.static_generators, id, { sn_mva: numberValue }) };
      }
      break;
    case "generator":
      if (field === "name") return { ...grid, generators: patchItem(grid.generators, id, { name: rawValue }) };
      if (field === "bus") return { ...grid, generators: patchItem(grid.generators, id, { bus: rawValue }) };
      if (numberValue !== undefined) {
        if (field === "p_mw") return { ...grid, generators: patchItem(grid.generators, id, { p_mw: numberValue }) };
        if (field === "sn_mva") return { ...grid, generators: patchItem(grid.generators, id, { sn_mva: numberValue }) };
        if (field === "vm_pu") return { ...grid, generators: patchItem(grid.generators, id, { vm_pu: numberValue }) };
      }
      if (field === "cos_phi" && numberValue !== undefined && numberValue > 0 && numberValue <= 1) return { ...grid, generators: patchItem(grid.generators, id, { cos_phi: numberValue }) };
      if (field === "xdss_pu" || field === "xdp_pu" || field === "h_s") return { ...grid, generators: patchItem(grid.generators, id, { [field]: numberValue }) };
      break;
    case "storage":
      if (field === "name") return { ...grid, storages: patchItem(grid.storages, id, { name: rawValue }) };
      if (field === "bus") return { ...grid, storages: patchItem(grid.storages, id, { bus: rawValue }) };
      if (numberValue !== undefined) {
        if (field === "p_mw") return { ...grid, storages: patchItem(grid.storages, id, { p_mw: numberValue }) };
        if (field === "max_e_mwh") return { ...grid, storages: patchItem(grid.storages, id, { max_e_mwh: numberValue }) };
        if (field === "soc_percent") return { ...grid, storages: patchItem(grid.storages, id, { soc_percent: numberValue }) };
      }
      break;
    case "shunt":
      if (field === "name") return { ...grid, shunts: patchItem(grid.shunts, id, { name: rawValue }) };
      if (field === "bus") return { ...grid, shunts: patchItem(grid.shunts, id, { bus: rawValue }) };
      if (numberValue !== undefined) {
        if (field === "q_mvar") return { ...grid, shunts: patchItem(grid.shunts, id, { q_mvar: numberValue }) };
        if (field === "p_mw") return { ...grid, shunts: patchItem(grid.shunts, id, { p_mw: numberValue }) };
      }
      break;
    case "switch":
      if (field === "name") return { ...grid, switches: patchItem(grid.switches, id, { name: rawValue }) };
      if (field === "kind") return { ...grid, switches: patchItem(grid.switches, id, { kind: (["CB", "LBS", "DS", "FUSE"].includes(rawValue) ? rawValue : "CB") as Switch["kind"] }) };
      if (field === "instrument") return { ...grid, switches: patchItem(grid.switches, id, { instrument: (rawValue === "CT" || rawValue === "PT" ? rawValue : null) as Switch["instrument"] }) };
      if (field === "bus") return { ...grid, switches: patchItem(grid.switches, id, { bus: rawValue }) };
      if (field === "element") return { ...grid, switches: patchItem(grid.switches, id, { element: rawValue }) };
      if (field === "closed") return { ...grid, switches: patchItem(grid.switches, id, { closed: rawValue === "true" }) };
      if (numberValue !== undefined) {
        if (field === "rated_breaking_ka") return { ...grid, switches: patchItem(grid.switches, id, { rated_breaking_ka: numberValue }) };
        if (field === "rated_making_ka") return { ...grid, switches: patchItem(grid.switches, id, { rated_making_ka: numberValue }) };
        if (field === "rated_current_a") return { ...grid, switches: patchItem(grid.switches, id, { rated_current_a: numberValue }) };
      }
      break;
  }
  return grid;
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
