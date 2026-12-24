export type FieldDef = {
  key: string;
  label: string;
  unit?: string;
  tab: string;
  kind: "number" | "integer" | "text" | "bus" | "choice" | "flag";
  options?: string[][];
  /** Other values are allowed too, such as a rarer vector group from an imported file. */
  open?: boolean;
  min?: number;
  above?: number;
  max?: number;
  optional?: boolean;
  fallback?: unknown;
  help: string;
  usedIn: string[];
  quick?: boolean;
};

const VECTOR_GROUPS = [
  "Dyn11", "Dyn1", "Dyn5", "Yyn0", "YNyn0",
  "YNd11", "YNd1", "YNd5", "Yd11", "Yd1", "Yd5",
  "Dd0", "Yzn11", "Yzn1", "Yzn5",
].map((group) => [group, group]);

export const TRANSFORMER_FIELDS: FieldDef[] = [
  {
    key: "name",
    label: "Name",
    tab: "Rating",
    kind: "text",
    help: "Label shown on the drawing and in study tables.",
    usedIn: [],
    quick: true,
  },
  {
    key: "hv_bus",
    label: "HV bus",
    tab: "Rating",
    kind: "bus",
    help: "Busbar connected to the high-voltage winding.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "lv_bus",
    label: "LV bus",
    tab: "Rating",
    kind: "bus",
    help: "Busbar connected to the low-voltage winding.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "vn_hv_kv",
    label: "HV rated voltage",
    unit: "kV",
    tab: "Rating",
    kind: "number",
    above: 0,
    help: "Rated line-to-line voltage of the high-voltage winding.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "vn_lv_kv",
    label: "LV rated voltage",
    unit: "kV",
    tab: "Rating",
    kind: "number",
    above: 0,
    help: "Rated line-to-line voltage of the low-voltage winding.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "sn_mva",
    label: "Rated power",
    unit: "MVA",
    tab: "Rating",
    kind: "number",
    above: 0,
    help: "Nameplate apparent power rating of one transformer unit.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "parallel",
    label: "Units in parallel",
    tab: "Rating",
    kind: "integer",
    min: 1,
    fallback: 1,
    help: "Number of identical transformer units operating in parallel.",
    usedIn: ["Load flow", "Short circuit"],
  },
  {
    key: "vector_group",
    label: "Vector group",
    tab: "Rating",
    kind: "choice",
    options: VECTOR_GROUPS,
    open: true,
    fallback: "Dyn11",
    help: "Winding connection and earthing configuration (IEC notation).",
    usedIn: ["Earth faults"],
  },
  {
    key: "shift_degree",
    label: "Phase shift",
    unit: "°",
    tab: "Rating",
    kind: "number",
    fallback: 330,
    help: "HV to LV phase angle shift in degrees (e.g. Dyn11 = 330°).",
    usedIn: ["Load flow"],
  },
  {
    key: "in_service",
    label: "In service",
    tab: "Rating",
    kind: "flag",
    fallback: true,
    help: "Whether the transformer is energised and included in studies.",
    usedIn: ["Load flow", "Short circuit"],
  },
  {
    key: "vk_percent",
    label: "Short-circuit voltage",
    unit: "%",
    tab: "Impedance and losses",
    kind: "number",
    above: 0,
    help: "Positive-sequence impedance voltage uk from the short-circuit test.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "vkr_percent",
    label: "Resistive part",
    unit: "%",
    tab: "Impedance and losses",
    kind: "number",
    min: 0,
    help: "Real (copper-loss) component ukr of the short-circuit voltage.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "pfe_kw",
    label: "No-load losses",
    unit: "kW",
    tab: "Impedance and losses",
    kind: "number",
    min: 0,
    fallback: 0,
    help: "Core (iron) losses at rated voltage and frequency.",
    usedIn: ["Load flow"],
  },
  {
    key: "i0_percent",
    label: "No-load current",
    unit: "%",
    tab: "Impedance and losses",
    kind: "number",
    min: 0,
    fallback: 0,
    help: "Magnetising (open-circuit) current as a percentage of rated current.",
    usedIn: ["Load flow"],
  },
  {
    key: "tap_side",
    label: "Tap side",
    tab: "Tap changer",
    kind: "choice",
    options: [["hv", "HV"], ["lv", "LV"]],
    fallback: "hv",
    help: "Winding fitted with the tap changer.",
    usedIn: ["Load flow", "Short circuit with an ANSI pack"],
  },
  {
    key: "tap_step_percent",
    label: "Tap step",
    unit: "%",
    tab: "Tap changer",
    kind: "number",
    min: 0,
    fallback: 0,
    help: "Voltage change per tap step as a percentage of rated voltage.",
    usedIn: ["Load flow", "Short circuit with an ANSI pack"],
  },
  {
    key: "tap_min",
    label: "Minimum tap",
    tab: "Tap changer",
    kind: "integer",
    fallback: 0,
    help: "Lowest position allowed.",
    usedIn: [],
  },
  {
    key: "tap_max",
    label: "Maximum tap",
    tab: "Tap changer",
    kind: "integer",
    fallback: 0,
    help: "Highest position allowed.",
    usedIn: [],
  },
  {
    key: "tap_neutral",
    label: "Neutral tap",
    tab: "Tap changer",
    kind: "integer",
    fallback: 0,
    help: "Position that gives the rated voltage.",
    usedIn: ["Load flow", "Short circuit with an ANSI pack"],
  },
  {
    key: "tap_pos",
    label: "Tap position",
    tab: "Tap changer",
    kind: "integer",
    fallback: 0,
    help: "Position the tap changer is set to.",
    usedIn: ["Load flow", "Short circuit with an ANSI pack"],
    quick: true,
  },
  {
    key: "vk0_percent",
    label: "Zero-sequence voltage",
    unit: "%",
    tab: "Earth faults",
    kind: "number",
    min: 0,
    optional: true,
    help: "Zero-sequence short-circuit voltage uk0 from the test certificate.",
    usedIn: ["Earth faults"],
  },
  {
    key: "vkr0_percent",
    label: "Zero-sequence resistive part",
    unit: "%",
    tab: "Earth faults",
    kind: "number",
    min: 0,
    optional: true,
    help: "Resistive part ukr0 of the zero-sequence short-circuit voltage.",
    usedIn: ["Earth faults"],
  },
  {
    key: "reliability.failure_rate_per_year",
    label: "Failure rate",
    unit: "failures/year",
    tab: "Reliability",
    kind: "number",
    min: 0,
    optional: true,
    help: "Expected forced outages per year.",
    usedIn: ["Reliability"],
  },
  {
    key: "reliability.repair_time_h",
    label: "Repair time",
    unit: "h",
    tab: "Reliability",
    kind: "number",
    min: 0,
    optional: true,
    help: "Mean time to repair or replace after a fault.",
    usedIn: ["Reliability"],
  },
  {
    key: "reliability.switching_time_h",
    label: "Switching time",
    unit: "h",
    tab: "Reliability",
    kind: "number",
    min: 0,
    optional: true,
    help: "Time to isolate the transformer and restore unaffected feeders.",
    usedIn: ["Reliability"],
  },
];

export function fieldError(def: FieldDef, value: unknown): string | null {
  if (def.kind === "text") {
    if (value == null || typeof value === "string") return null;
    return "Enter text.";
  }

  if (def.kind === "flag") {
    if (typeof value === "boolean") return null;
    if (def.optional && value == null) return null;
    return "Choose yes or no.";
  }

  if (def.kind === "bus" || def.kind === "choice") {
    const empty = value == null || (typeof value === "string" && value.trim() === "");
    if (empty) return def.optional ? null : "Choose an option.";
    if (typeof value !== "string") return "Choose an option.";
    if (def.kind === "choice" && !def.open && def.options && !def.options.some(([id]) => id === value)) {
      return "Choose a listed option.";
    }
    return null;
  }

  // number or integer
  const empty = value == null || (typeof value === "string" && value.trim() === "");
  if (empty) return def.optional ? null : "Enter a value.";
  if (typeof value !== "number" && typeof value !== "string") return "Enter a valid number.";

  const num = typeof value === "number" ? value : Number(value.trim());
  if (!Number.isFinite(num)) return "Enter a valid number.";
  if (def.kind === "integer" && !Number.isInteger(num)) return "Enter a whole number.";
  if (def.above !== undefined && !(num > def.above)) return `Must be greater than ${def.above}.`;
  if (def.min !== undefined && num < def.min) return `Must be at least ${def.min}.`;
  if (def.max !== undefined && num > def.max) return `Must be at most ${def.max}.`;
  return null;
}

export const LINE_FIELDS: FieldDef[] = [
  {
    key: "name",
    label: "Name",
    tab: "General",
    kind: "text",
    help: "Label shown on the drawing and in study tables.",
    usedIn: [],
    quick: true,
  },
  {
    key: "kind",
    label: "Line type",
    tab: "General",
    kind: "choice",
    options: [["cable", "Cable"], ["overhead", "Overhead line"]],
    fallback: "cable",
    help: "Whether the run is modelled as a cable or an overhead line.",
    usedIn: ["Load flow", "Short circuit"],
  },
  {
    key: "from_bus",
    label: "From bus",
    tab: "General",
    kind: "bus",
    help: "Busbar at the start of the line.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "to_bus",
    label: "To bus",
    tab: "General",
    kind: "bus",
    help: "Busbar at the end of the line.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "length_km",
    label: "Length",
    unit: "km",
    tab: "General",
    kind: "number",
    above: 0,
    help: "Conductor length of the line.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "parallel",
    label: "Circuits in parallel",
    tab: "General",
    kind: "integer",
    min: 1,
    fallback: 1,
    help: "Number of identical circuits in the parallel group.",
    usedIn: ["Load flow", "Short circuit"],
  },
  {
    key: "in_service",
    label: "In service",
    tab: "General",
    kind: "flag",
    fallback: true,
    help: "Whether the line is energised and included in studies.",
    usedIn: ["Load flow", "Short circuit"],
  },
  {
    key: "r_ohm_per_km",
    label: "Resistance",
    unit: "Ω/km",
    tab: "Electrical",
    kind: "number",
    min: 0,
    help: "Series resistance per kilometre, at the conductor end temperature.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "x_ohm_per_km",
    label: "Reactance",
    unit: "Ω/km",
    tab: "Electrical",
    kind: "number",
    min: 0,
    help: "Series reactance per kilometre.",
    usedIn: ["Load flow", "Short circuit"],
    quick: true,
  },
  {
    key: "c_nf_per_km",
    label: "Shunt capacitance",
    unit: "nF/km",
    tab: "Electrical",
    kind: "number",
    min: 0,
    fallback: 0,
    help: "Line-to-neutral shunt capacitance per kilometre.",
    usedIn: ["Load flow"],
    quick: true,
  },
  {
    key: "max_i_ka",
    label: "Rated current",
    unit: "kA",
    tab: "Electrical",
    kind: "number",
    above: 0,
    help: "Continuous current rating of the line or circuit. It does not change the fault current.",
    usedIn: ["Load flow"],
    quick: true,
  },
  {
    key: "r0_ohm_per_km",
    label: "Zero-sequence resistance",
    unit: "Ω/km",
    tab: "Short circuit",
    kind: "number",
    min: 0,
    optional: true,
    help: "Zero-sequence series resistance per kilometre, from the test or project data.",
    usedIn: ["Earth faults"],
  },
  {
    key: "x0_ohm_per_km",
    label: "Zero-sequence reactance",
    unit: "Ω/km",
    tab: "Short circuit",
    kind: "number",
    min: 0,
    optional: true,
    help: "Zero-sequence series reactance per kilometre.",
    usedIn: ["Earth faults"],
  },
  {
    key: "c0_nf_per_km",
    label: "Zero-sequence capacitance",
    unit: "nF/km",
    tab: "Short circuit",
    kind: "number",
    min: 0,
    optional: true,
    help: "Zero-sequence shunt capacitance per kilometre. Leave empty when it is not known.",
    usedIn: ["Short circuit"],
  },
  {
    key: "endtemp_degree",
    label: "Conductor end temperature",
    unit: "°C",
    tab: "Short circuit",
    kind: "number",
    min: -50,
    max: 300,
    optional: true,
    help: "Conductor temperature used for the resistance and short-circuit data.",
    usedIn: ["Short circuit", "Earth faults"],
  },
  {
    key: "reliability.failure_rate_per_year",
    label: "Failure rate",
    unit: "failures/year",
    tab: "Reliability",
    kind: "number",
    min: 0,
    optional: true,
    help: "Expected forced outages per year for the line.",
    usedIn: ["Reliability"],
  },
  {
    key: "reliability.failure_rate_per_km_year",
    label: "Failure rate",
    unit: "failures/km-year",
    tab: "Reliability",
    kind: "number",
    min: 0,
    optional: true,
    help: "Expected forced outages per kilometre per year.",
    usedIn: ["Reliability"],
  },
  {
    key: "reliability.repair_time_h",
    label: "Repair time",
    unit: "h",
    tab: "Reliability",
    kind: "number",
    min: 0,
    optional: true,
    help: "Mean time to repair or replace after a fault.",
    usedIn: ["Reliability"],
  },
  {
    key: "reliability.switching_time_h",
    label: "Switching time",
    unit: "h",
    tab: "Reliability",
    kind: "number",
    min: 0,
    optional: true,
    help: "Time to isolate the line and restore unaffected feeders.",
    usedIn: ["Reliability"],
  },
];
