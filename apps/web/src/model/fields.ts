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
