/** Advanced-study request builders and result summaries for the web UI.
 *
 * Each builder mirrors the FastAPI endpoint contract in
 * core/src/voltengine/api/app.py (Batch 1/2 wiring) so the UI, the REST
 * API and the MCP server all speak the same payload shapes.
 */

import type { Grid } from "./flow";
import { loadPower, motorPower } from "./annotate";
import { busGroup } from "./coordination";

export type FaultType = "3ph" | "1ph" | "2ph";
export type FaultCase = "max" | "min";

export type StudyActionId =
  | "check_model"
  | "run_contingency"
  | "run_time_series"
  | "run_opf"
  | "dc_load_flow"
  | "flow_sensitivities"
  | "voltage_sensitivities"
  | "pv_curve"
  | "qv_curve"
  | "run_dynamics"
  | "harmonic_scan"
  | "motor_starting"
  | "arc_flash"
  | "breaker_duty"
  | "cable_sizing"
  | "areas"
  | "scale_loads"
  | "line_constants"
  | "opendss_lf"
  | "reliability"
  | "unbalanced_lf"
  | "dynamics_andes"
  | "emt_smib"
  | "ieee519"
  | "pypsa_der"
  | "hosting_capacity"
  | "scopf"
  | "explain"
  | "earthing_ieee80"
  | "dc_system";

export type StudyAction = { id: StudyActionId; label: string; description: string };

export const STUDY_ACTIONS: StudyAction[] = [
  { id: "check_model", label: "Model check", description: "Islands, dangling refs, bad parameters (PSS/E CHECK)" },
  { id: "run_contingency", label: "Contingency N-1", description: "Single-element outages vs the base case" },
  { id: "run_time_series", label: "Time series", description: "Load flow at 1.0× / 1.5× / 2.0× load snapshots" },
  { id: "run_opf", label: "OPF dispatch", description: "Cost-minimised generation dispatch" },
  { id: "dc_load_flow", label: "DC load flow", description: "Lossless DC angles + branch flows (slack ref)" },
  { id: "flow_sensitivities", label: "Flow sensitivities (PTDF)", description: "Branch-flow PTDF matrix vs bus injections" },
  { id: "voltage_sensitivities", label: "Voltage sensitivities", description: "dV/dP and dV/dQ at injection buses" },
  { id: "pv_curve", label: "PV curve", description: "Load scaling to voltage collapse (nose point)" },
  { id: "qv_curve", label: "QV curve", description: "Bus voltage vs capacitive injection at the target bus" },
  { id: "run_dynamics", label: "Dynamics", description: "Classical swing-equation transient stability for a fault at the target bus" },
  { id: "harmonic_scan", label: "Harmonic scan", description: "Illustrative 5th/7th injections at the target bus → THD" },
  { id: "motor_starting", label: "Motor starting", description: "Starting voltage dip for a motor at the target bus" },
  { id: "arc_flash", label: "Arc flash", description: "IEEE 1584-2018 incident energy + boundary per bus" },
  { id: "breaker_duty", label: "Breaker duty", description: "Switch fault duty vs breaker ratings" },
  { id: "cable_sizing", label: "Auto-size cables", description: "Next cable size for ampacity, voltage drop + SC withstand" },
  { id: "areas", label: "Area summary", description: "Load/generation totals for the whole grid as one area" },
  { id: "scale_loads", label: "Scale loads ×1.5", description: "Replace the grid with loads and motors scaled by 1.5 (undoable)" },
  { id: "line_constants", label: "Line constants", description: "Per-km R/X/C from overhead geometry or coaxial cable geometry" },
  { id: "opendss_lf", label: "OpenDSS unbalanced LF", description: "Three-phase unbalanced load flow (OpenDSS)" },
  { id: "reliability", label: "Distribution reliability", description: "Load-point FMECA and IEEE 1366 system indices" },
  { id: "unbalanced_lf", label: "Unbalanced load flow", description: "Per-phase voltages, currents and VUF (2% default limit)" },
  { id: "dynamics_andes", label: "ANDES stability", description: "ANDES RMS transient stability for a fault at the target bus" },
  { id: "emt_smib", label: "EMT SMIB", description: "dq-flux EMT single-machine infinite-bus with a terminal fault (waveforms)" },
  { id: "ieee519", label: "IEEE 519 check", description: "Harmonic-current limits at the target bus from Isc/IL (default 5th/7th/11th)" },
  { id: "pypsa_der", label: "DER/BESS dispatch (8760 h)", description: "PyPSA hourly DER + storage dispatch optimisation over a full year (synthesised profiles)" },
  { id: "hosting_capacity", label: "PV hosting capacity", description: "Additional PV (MW) the target bus can host before overload/curtailment (168 h representative week)" },
  { id: "scopf", label: "SCOPF (N-1 secure OPF)", description: "Base OPF + N-1 screening + corrective redispatch until secure (heuristic loop)" },
  { id: "explain", label: "Explain issues", description: "Rule-based explanation of violations and non-convergence (English; Bangla via API)" },
  { id: "earthing_ieee80", label: "IEEE 80 earthing", description: "Mesh/step safety, grid resistance, GPR and conductor sizing" },
  { id: "dc_system", label: "DC system sizing", description: "Battery duty sizing, charger sizing, DC voltage drop and fault current" },
];

export type LineConstantsForm = {
  kind: "overhead" | "cable";
  frequency_hz: number;
  positions: number[][];
  conductor_radius_m: number | null;
  gmr_m: number | null;
  resistance_ohm_per_km: number | null;
  conductor_area_mm2: number | null;
  insulation_thickness_m: number | null;
  relative_permittivity: number;
  resistance_ohm_per_km_at_reference: number | null;
  temperature_c: number;
  reference_temperature_c: number;
  temp_coefficient_per_c: number;
  earth_resistivity_ohm_m: number | null;
};

export const LINE_CONSTANT_PRESETS: Record<"overhead" | "cable", LineConstantsForm> = {
  overhead: {
    kind: "overhead",
    frequency_hz: 50,
    positions: [[-20, 0], [0, 20], [20, 0]],
    conductor_radius_m: 0.014,
    gmr_m: 0.0056,
    resistance_ohm_per_km: 0.19,
    conductor_area_mm2: null,
    insulation_thickness_m: null,
    relative_permittivity: 2.3,
    resistance_ohm_per_km_at_reference: null,
    temperature_c: 20,
    reference_temperature_c: 20,
    temp_coefficient_per_c: 0.00393,
    earth_resistivity_ohm_m: 100,
  },
  cable: {
    kind: "cable",
    frequency_hz: 50,
    positions: [],
    conductor_radius_m: null,
    gmr_m: null,
    resistance_ohm_per_km: null,
    conductor_area_mm2: 95,
    insulation_thickness_m: 0.0034,
    relative_permittivity: 2.3,
    resistance_ohm_per_km_at_reference: 0.25,
    temperature_c: 20,
    reference_temperature_c: 20,
    temp_coefficient_per_c: 0.00393,
    earth_resistivity_ohm_m: null,
  },
};

export function buildLineConstantsPayload(form: LineConstantsForm): Record<string, unknown> {
  if (form.kind === "overhead") {
    const body: Record<string, unknown> = {
      kind: "overhead",
      frequency_hz: form.frequency_hz,
      positions: form.positions,
      conductor_radius_m: form.conductor_radius_m,
      resistance_ohm_per_km: form.resistance_ohm_per_km,
      temperature_c: form.temperature_c,
      reference_temperature_c: form.reference_temperature_c,
      temp_coefficient_per_c: form.temp_coefficient_per_c,
    };
    if (form.gmr_m != null) body.gmr_m = form.gmr_m;
    if (form.earth_resistivity_ohm_m != null) body.earth_resistivity_ohm_m = form.earth_resistivity_ohm_m;
    return body;
  }
  return {
    kind: "cable",
    frequency_hz: form.frequency_hz,
    conductor_area_mm2: form.conductor_area_mm2,
    insulation_thickness_m: form.insulation_thickness_m,
    relative_permittivity: form.relative_permittivity,
    resistance_ohm_per_km_at_reference: form.resistance_ohm_per_km_at_reference,
    temperature_c: form.temperature_c,
    reference_temperature_c: form.reference_temperature_c,
    temp_coefficient_per_c: form.temp_coefficient_per_c,
  };
}

export type LoadFlowAlgorithm = "nr" | "bfsw" | "fdxr";

export type StudyOptions = {
  fault: FaultType;
  faultCase: FaultCase;
  targetBusId?: string;
  motorKva?: number;
  loadFactor?: number;
  lineConstants?: LineConstantsForm;
  dynamicsEvents?: DynamicsEvent[];
  /** Load flow: pandapower runpp algorithm. "nr" matches today's behaviour. */
  algorithm?: LoadFlowAlgorithm;
  /** Load flow: enforce generator reactive limits. Off matches today's behaviour. */
  enforceQlims?: boolean;
  /** Short circuit (ANSI): breaker contact parting time in cycles. 3 matches today's behaviour. */
  contactPartingCycles?: number;
  /** Short circuit (ANSI): thermal equivalent time in seconds. 1 matches today's behaviour. */
  thermalTimeS?: number;
  /** Arc flash: optional maximum exposure time in seconds (empty = none). */
  maxExposureS?: number | null;
};

export const LF_OPTIONS_DEFAULTS: Required<Pick<StudyOptions, "algorithm" | "enforceQlims">> = {
  algorithm: "nr",
  enforceQlims: false,
};

export const SC_OPTIONS_DEFAULTS: Required<Pick<StudyOptions, "contactPartingCycles" | "thermalTimeS">> = {
  contactPartingCycles: 3,
  thermalTimeS: 1,
};

/** Load-flow options body sent to POST /studies/load-flow. */
export function lfOptionsBody(options: StudyOptions): { algorithm: LoadFlowAlgorithm; enforce_q_lims: boolean } {
  return {
    algorithm: options.algorithm ?? LF_OPTIONS_DEFAULTS.algorithm,
    enforce_q_lims: options.enforceQlims ?? LF_OPTIONS_DEFAULTS.enforceQlims,
  };
}

/** Short-circuit options sent to POST /studies/short-circuit (top level). */
export function scOptionsBody(options: StudyOptions): { contact_parting_cycles: number; thermal_time_s: number } {
  return {
    contact_parting_cycles: options.contactPartingCycles ?? SC_OPTIONS_DEFAULTS.contactPartingCycles,
    thermal_time_s: options.thermalTimeS ?? SC_OPTIONS_DEFAULTS.thermalTimeS,
  };
}

/** True when the pinned pack uses the ANSI C37.010 short-circuit standard. */
export function isAnsiPack(packId?: string | null): boolean {
  return typeof packId === "string" && /ansi/i.test(packId);
}

/** Options that differ from today's defaults, keyed by study kind. */
export function studyOptionsDiffs(options: StudyOptions): Record<string, { label: string; current: unknown; default: unknown }> {
  const diffs: Record<string, { label: string; current: unknown; default: unknown }> = {};
  if (options.algorithm != null && options.algorithm !== LF_OPTIONS_DEFAULTS.algorithm) {
    diffs.algorithm = { label: "Solution method", current: options.algorithm, default: LF_OPTIONS_DEFAULTS.algorithm };
  }
  if (options.enforceQlims != null && options.enforceQlims !== LF_OPTIONS_DEFAULTS.enforceQlims) {
    diffs.enforceQlims = { label: "Generator reactive limits", current: options.enforceQlims, default: LF_OPTIONS_DEFAULTS.enforceQlims };
  }
  if (options.contactPartingCycles != null && options.contactPartingCycles !== SC_OPTIONS_DEFAULTS.contactPartingCycles) {
    diffs.contactPartingCycles = {
      label: "Contact parting time (cycles)",
      current: options.contactPartingCycles,
      default: SC_OPTIONS_DEFAULTS.contactPartingCycles,
    };
  }
  if (options.thermalTimeS != null && options.thermalTimeS !== SC_OPTIONS_DEFAULTS.thermalTimeS) {
    diffs.thermalTimeS = {
      label: "Thermal time (s)",
      current: options.thermalTimeS,
      default: SC_OPTIONS_DEFAULTS.thermalTimeS,
    };
  }
  return diffs;
}

export type DynamicsEvent = { type: "fault"; bus: string; t_on: number; t_off: number; z: number };

/** The saved scenario, or a 150 ms fault at the chosen busbar. */
function faultEvents(options: StudyOptions, bus: string): DynamicsEvent[] {
  return options.dynamicsEvents?.length ? options.dynamicsEvents : [{ type: "fault", bus, t_on: 1.0, t_off: 1.15, z: 0.05 }];
}

export type DynScenario = { name: string; events: DynamicsEvent[] };

export const DYN_SCENARIOS_KEY = "voltengine-dyn-scenarios";

export function loadDynScenarios(): DynScenario[] {
  try {
    const raw = window.localStorage.getItem(DYN_SCENARIOS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (s): s is DynScenario =>
        typeof s === "object" && s !== null && typeof (s as DynScenario).name === "string" && Array.isArray((s as DynScenario).events),
    );
  } catch {
    return [];
  }
}

export function saveDynScenarios(scenarios: DynScenario[]): void {
  try {
    window.localStorage.setItem(DYN_SCENARIOS_KEY, JSON.stringify(scenarios));
  } catch {
    // storage unavailable (private mode / tests without DOM) — scenarios stay in memory
  }
}

export type StudyRequest = { endpoint: string; body: Record<string, unknown> };

export function buildStudyRequest(
  action: StudyActionId,
  grid: Grid,
  packId: string,
  options: StudyOptions,
): StudyRequest {
  const targetBusId = options.targetBusId ?? grid.buses?.[grid.buses.length - 1]?.id ?? "";
  const motorKva = options.motorKva ?? 100;
  switch (action) {
    case "check_model":
      return { endpoint: "/checks/model", body: { grid } };
    case "run_contingency":
      return { endpoint: "/studies/contingency", body: { grid, pack_id: packId } };
    case "run_time_series":
      return {
        endpoint: "/studies/time-series",
        body: {
          grid,
          pack_id: packId,
          snapshots: [
            { label: "Base ×1.0", load_scale: 1.0 },
            { label: "Peak ×1.5", load_scale: 1.5 },
            { label: "Stress ×2.0", load_scale: 2.0 },
          ],
        },
      };
    case "run_opf":
      return { endpoint: "/studies/opf", body: { grid } };
    case "dc_load_flow":
      return { endpoint: "/studies/dc-load-flow", body: { grid } };
    case "flow_sensitivities":
      return { endpoint: "/studies/sensitivities/flow", body: { grid } };
    case "voltage_sensitivities":
      return { endpoint: "/studies/sensitivities/voltage", body: { grid } };
    case "pv_curve":
      return { endpoint: "/studies/pv-curve", body: { grid, pack_id: packId, step: 0.25, max_factor: 2.5 } };
    case "qv_curve":
      return {
        endpoint: "/studies/qv-curve",
        body: { grid, bus_id: targetBusId, q_mvar_points: [0, 0.1, 0.2, 0.3] },
      };
    case "run_dynamics":
      // Without a fault nothing disturbs the machines, and every network would look stable.
      return {
        endpoint: "/studies/dynamics",
        body: { grid, events: faultEvents(options, targetBusId), t_end_s: Math.max(5, ...faultEvents(options, targetBusId).map((event) => event.t_off + 3)) },
      };
    case "harmonic_scan":
      return {
        endpoint: "/checks/harmonics",
        body: { grid, injections: { [targetBusId]: { "5": 50, "7": 30 } } },
      };
    case "motor_starting":
      return {
        endpoint: "/checks/motor-start",
        body: {
          grid,
          bus_id: targetBusId,
          motor_kva: motorKva,
          fault: options.fault,
          case: options.faultCase,
        },
      };
    case "arc_flash":
      return {
        endpoint: "/checks/arc-flash",
        body: {
          grid,
          case: options.faultCase,
          edition: "2018",
          electrode_configuration: "VCB",
          clearing_from_tcc: true,
          ...(options.maxExposureS != null && options.maxExposureS > 0 ? { max_exposure_s: options.maxExposureS } : {}),
        },
      };
    case "breaker_duty":
      return {
        endpoint: "/report/duty",
        body: { grid, fault: options.fault, case: options.faultCase },
      };
    case "cable_sizing":
      return {
        endpoint: "/checks/cable-sizing",
        body: { grid, pack_id: packId, max_drop_percent: 2.5, fault_clearing_s: 1.0 },
      };
    case "areas":
      return {
        endpoint: "/grid/areas",
        body: { grid, pack_id: packId, areas: { "All buses": (grid.buses ?? []).map((bus) => bus.id) } },
      };
    case "scale_loads":
      return {
        endpoint: "/grid/scale",
        body: { grid, load_factor: options.loadFactor ?? 1.5 },
      };
    case "line_constants":
      return {
        endpoint: "/studies/line-constants",
        body: buildLineConstantsPayload(options.lineConstants ?? LINE_CONSTANT_PRESETS.overhead),
      };
    case "opendss_lf":
      return { endpoint: "/studies/opendss", body: { grid, phases: "ABC" } };
    case "reliability":
      return { endpoint: "/studies/reliability", body: { grid } };
    case "unbalanced_lf":
      return { endpoint: "/studies/unbalanced-lf", body: { grid, vuf_limit_percent: 2.0 } };
    case "dynamics_andes":
      return {
        endpoint: "/studies/dynamics-andes",
        body: {
          grid,
          events: faultEvents(options, targetBusId),
          tf: 10.0,
          dt: 0.01,
        },
      };
    case "emt_smib":
      return {
        endpoint: "/studies/emt-smib",
        body: {
          params: {
            frequency_hz: 50,
            H: 5,
            D: 1,
            xd: 1.8,
            x_prime_pu: 0.3,
            tdp0_s: 8,
            x_pu: 0.4,
            v_inf_pu: 1.0,
            p0_pu: 0.8,
            v_term_pu: 1.05,
            tf: 2.0,
            dt: 0.00025,
            fault: { t_on_s: 0.3, t_off_s: 0.45, rf_pu: 0.02 },
          },
        },
      };
    case "ieee519": {
      const results = rec(grid.results);
      const scStudy = rec(results.short_circuit);
      const scMap = rec(scStudy.short_circuit);
      const ikss = num(rec(scMap[targetBusId]).ikss_ka) ?? num(rec(scStudy[targetBusId]).ikss_ka);
      // The limits use the three-phase fault level; an earth-fault current would pick the wrong row.
      if (ikss == null || !(ikss > 0) || (scStudy.fault ?? "3ph") !== "3ph") {
        throw new Error("Run a three-phase short circuit first so the fault current at this busbar is known.");
      }
      const iscKa = ikss;
      const busById = new Map((grid.buses ?? []).map((bus) => [bus.id, bus]));
      const targetBus = busById.get(targetBusId);
      const group = busGroup(grid, targetBusId);
      const loadMwAt = (busId: string) =>
        (grid.loads ?? [])
          .filter((load) => busId === targetBusId ? group.has(load.bus) : load.bus === busId)
          .filter((load) => (load as { in_service?: boolean }).in_service !== false)
          .reduce((sum, load) => sum + loadPower(load), 0)
        + (grid.motors ?? [])
          .filter((motor) => busId === targetBusId ? group.has(motor.bus) : motor.bus === busId)
          .filter((motor) => (motor as { in_service?: boolean }).in_service !== false)
          .reduce((sum, motor) => sum + motorPower(motor), 0);
      const targetLoadMw = loadMwAt(targetBusId);
      const totalLoadMw =
        (grid.loads ?? [])
          .filter((load) => (load as { in_service?: boolean }).in_service !== false)
          .reduce((sum, load) => sum + loadPower(load), 0)
        + (grid.motors ?? [])
          .filter((motor) => (motor as { in_service?: boolean }).in_service !== false)
          .reduce((sum, motor) => sum + motorPower(motor), 0);
      const vnKv = num(targetBus?.vn_kv) ?? num((grid.buses ?? [])[0]?.vn_kv);
      const ilSourceMw = targetLoadMw > 0 ? targetLoadMw : totalLoadMw;
      const ilKa =
        vnKv != null && vnKv > 0 && ilSourceMw > 0
          ? Math.max(ilSourceMw / (Math.sqrt(3) * vnKv * 0.9), 0.05)
          : 0.05;
      return {
        endpoint: "/studies/ieee519",
        body: {
          isc_ka: iscKa,
          il_ka: ilKa,
          harmonic_currents_pct: { "5": 4.0, "7": 2.5, "11": 1.5 },
        },
      };
    }
    case "pypsa_der":
      return { endpoint: "/studies/pypsa-der", body: { grid, hours: 8760 } };
    case "hosting_capacity":
      return { endpoint: "/studies/hosting-capacity", body: { grid, bus_id: targetBusId, hours: 168 } };
    case "scopf":
      return { endpoint: "/studies/scop-f", body: { grid, pack_id: packId } };
    case "explain":
      return { endpoint: "/checks/explain", body: { grid, pack_id: packId, lang: "en" } };
    case "earthing_ieee80":
      return { endpoint: "/studies/earthing-ieee80", body: { grid } };
    case "dc_system":
      return { endpoint: "/studies/dc-system", body: { grid, recharge_hours: 8 } };
  }
}

function rec(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function fmt(value: unknown, digits = 2): string {
  const n = num(value);
  return n == null ? "—" : n.toFixed(digits);
}

export interface AnsiDutyRow {
  bus_id: string;
  momentary_sym_ka: number | null;
  ip_ka: number | null;
  interrupting_sym_ka: number | null;
  interrupting_asym_ka: number | null;
  delayed_sym_ka: number | null;
  breaker_id: string | null;
  breaker_rating_ka: number | null;
  breaker_ok: boolean | null;
  making_ok: boolean | null;
}

/** True when a StudyResults payload came from the ANSI C37.010 solver. */
export function isAnsiScResults(results: unknown): boolean {
  const body = rec(results);
  if (typeof body.solver === "string" && body.solver.startsWith("ANSI")) return true;
  return Object.values(rec(body.short_circuit)).some((v) => num(rec(v).interrupting_ka) != null);
}

/**
 * Per-bus ANSI C37.010 duty rows (first-cycle, interrupting, 30-cycle) with a
 * breaker check: interrupting asymmetrical duty vs the smallest rated breaking
 * capacity (Icu) of any CB at the bus, and peak vs the smallest making rating.
 * `breaker_ok`/`making_ok` are null when no rated CB sits at the bus.
 */
export function ansiDutyRows(grid: Grid, results: unknown): AnsiDutyRow[] {
  const sc = rec(rec(results).short_circuit);
  const switches = (grid.switches ?? []).map(rec);
  return Object.keys(sc)
    .sort()
    .map((bus_id) => {
      const duty = rec(sc[bus_id]);
      const asym = num(duty.interrupting_ka);
      const ip = num(duty.ip_ka);
      let breaker: Record<string, unknown> | null = null;
      let rating: number | null = null;
      let making: number | null = null;
      for (const sw of switches) {
        if (sw.kind !== "CB" || sw.bus !== bus_id) continue;
        const breaking = num(sw.rated_breaking_ka);
        if (breaking != null && (rating == null || breaking < rating)) {
          rating = breaking;
          breaker = sw;
        }
        const makingKa = num(sw.rated_making_ka);
        if (makingKa != null && (making == null || makingKa < making)) making = makingKa;
      }
      return {
        bus_id,
        momentary_sym_ka: num(duty.momentary_sym_ka),
        ip_ka: ip,
        interrupting_sym_ka: num(duty.ikss_ka),
        interrupting_asym_ka: asym,
        delayed_sym_ka: num(duty.delayed_sym_ka),
        breaker_id: breaker ? String(breaker.id ?? "") : null,
        breaker_rating_ka: rating,
        breaker_ok: rating == null || asym == null ? null : asym <= rating,
        making_ok: making == null || ip == null ? null : ip <= making,
      };
    });
}

export interface AndesInstallState {
  state: "idle" | "running" | "done" | "error";
  message: string;
  target: string;
}

export interface AndesRuntimeStatus {
  runtime_python: string | null;
  in_process: boolean;
  frozen: boolean;
  andes_version: string | null;
  default_dir: string | null;
  base_python: string | null;
  install: AndesInstallState;
  messages: string[];
}

/** Normalise the GET /studies/dynamics-andes/status payload (defensive). */
export function parseAndesRuntimeStatus(payload: unknown): AndesRuntimeStatus {
  const body = rec(payload);
  const install = rec(body.install);
  const state = install.state;
  return {
    runtime_python: typeof body.runtime_python === "string" ? body.runtime_python : null,
    in_process: body.in_process === true,
    frozen: body.frozen === true,
    andes_version: typeof body.andes_version === "string" ? body.andes_version : null,
    default_dir: typeof body.default_dir === "string" ? body.default_dir : null,
    base_python: typeof body.base_python === "string" ? body.base_python : null,
    install: {
      state: state === "running" || state === "done" || state === "error" ? state : "idle",
      message: typeof install.message === "string" ? install.message : "",
      target: typeof install.target === "string" ? install.target : "",
    },
    messages: Array.isArray(body.messages) ? body.messages.map(String) : [],
  };
}

/** One-line ANDES availability label for the runtime panel. */
export function andesRuntimeLabel(status: AndesRuntimeStatus): string {
  if (status.install.state === "running") return "Installing ANDES runtime…";
  if (status.runtime_python) {
    return status.andes_version
      ? `ANDES ${status.andes_version} · external runtime`
      : "External ANDES runtime found (version check failed — see messages)";
  }
  if (status.in_process) return "ANDES available in-process (development install)";
  if (status.install.state === "error") return "ANDES runtime install failed";
  return "ANDES runtime not installed";
}

export interface DynamicsSeries {
  t: number[];
  angle: Record<string, number[]>;
  speed: Record<string, number[]>;
  voltage: Record<string, number[]>;
  speedLabel: string;
  va?: number[];
  ia?: number[];
}

function numArray(value: unknown): number[] {
  return Array.isArray(value) ? value.map((v) => num(v) ?? Number.NaN) : [];
}

function seriesRecord(value: unknown): Record<string, number[]> {
  const out: Record<string, number[]> = {};
  for (const [id, series] of Object.entries(rec(value))) {
    const arr = numArray(series);
    if (arr.length >= 2) out[id] = arr;
  }
  return out;
}

/**
 * Normalise a transient-stability payload into time-aligned series. Handles
 * both engines: classical (`machines[id].delta_deg` / `speed_deviation_pu`,
 * no voltages) and ANDES (`gen_angle_deg` / `gen_speed_pu` / `bus_vm_pu`).
 * EMT SMIB payloads (`delta_deg` / `omega_pu` / `v_term_pu` / `va_pu` / `ia_pu`
 * flat arrays) map onto the same figures plus instantaneous waveforms.
 */
export function dynamicsSeries(payload: unknown): DynamicsSeries | null {
  const body = rec(payload);
  const t = numArray(body.t).filter((v) => Number.isFinite(v));
  if (t.length < 2) return null;

  const andesAngle = seriesRecord(body.gen_angle_deg);
  if (Object.keys(andesAngle).length) {
    return {
      t,
      angle: andesAngle,
      speed: seriesRecord(body.gen_speed_pu),
      voltage: seriesRecord(body.bus_vm_pu),
      speedLabel: "Speed (p.u.)",
    };
  }

  const emtDelta = numArray(body.delta_deg);
  if (emtDelta.length >= 2 && numArray(body.va_pu).length >= 2) {
    return {
      t,
      angle: { SMIB: emtDelta },
      speed: { SMIB: numArray(body.omega_pu) },
      voltage: { terminal: numArray(body.v_term_pu) },
      speedLabel: "Speed (p.u.)",
      va: numArray(body.va_pu),
      ia: numArray(body.ia_pu),
    };
  }

  const machines = rec(body.machines);
  const angle: Record<string, number[]> = {};
  const speed: Record<string, number[]> = {};
  for (const id of Object.keys(machines).sort()) {
    const machine = rec(machines[id]);
    const delta = numArray(machine.delta_deg);
    if (delta.length >= 2) angle[id] = delta;
    const dev = numArray(machine.speed_deviation_pu);
    if (dev.length >= 2) speed[id] = dev;
  }
  if (!Object.keys(angle).length) return null;
  return { t, angle, speed, voltage: {}, speedLabel: "Speed deviation (p.u.)" };
}

export interface SeriesPlot {
  points: Record<string, string>;
  xMin: number;
  xMax: number;
  yMin: number;
  yMax: number;
}

export const DYN_PLOT_WIDTH = 640;
export const DYN_PLOT_HEIGHT = 220;
const DYN_PAD = { left: 56, right: 12, top: 12, bottom: 28 };

/**
 * Map time series onto SVG polyline points with shared x/y domains across
 * series. Strides long series to at most ~400 points; pairs are matched
 * index-wise against ``t`` and non-finite samples are skipped.
 */
export function plotSeries(
  t: number[],
  byId: Record<string, number[]>,
  width = DYN_PLOT_WIDTH,
  height = DYN_PLOT_HEIGHT,
): SeriesPlot | null {
  const paired: Record<string, Array<[number, number]>> = {};
  let xMin = Number.POSITIVE_INFINITY;
  let xMax = Number.NEGATIVE_INFINITY;
  let yMin = Number.POSITIVE_INFINITY;
  let yMax = Number.NEGATIVE_INFINITY;
  for (const [id, values] of Object.entries(byId)) {
    const n = Math.min(t.length, values.length);
    const stride = Math.max(1, Math.ceil(n / 400));
    const pairs: Array<[number, number]> = [];
    for (let i = 0; i < n; i += stride) {
      const tv = t[i];
      const vv = values[i];
      if (!Number.isFinite(tv) || !Number.isFinite(vv)) continue;
      pairs.push([tv, vv]);
      xMin = Math.min(xMin, tv);
      xMax = Math.max(xMax, tv);
      yMin = Math.min(yMin, vv);
      yMax = Math.max(yMax, vv);
    }
    if (pairs.length >= 2) paired[id] = pairs;
  }
  if (!Object.keys(paired).length) return null;
  if (xMax <= xMin) {
    xMin -= 0.5;
    xMax += 0.5;
  }
  if (yMax <= yMin) {
    const pad = Math.max(Math.abs(yMin) * 0.05, 1);
    yMin -= pad;
    yMax += pad;
  }
  const innerW = width - DYN_PAD.left - DYN_PAD.right;
  const innerH = height - DYN_PAD.top - DYN_PAD.bottom;
  const points: Record<string, string> = {};
  for (const [id, pairs] of Object.entries(paired)) {
    points[id] = pairs
      .map(([tv, vv]) => {
        const x = DYN_PAD.left + ((tv - xMin) / (xMax - xMin)) * innerW;
        const y = DYN_PAD.top + (1 - (vv - yMin) / (yMax - yMin)) * innerH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }
  return { points, xMin, xMax, yMin, yMax };
}

function strList(value: unknown): string[] {
  return Array.isArray(value)
    ? value.map(String).map((message) =>
      message
        .replace(/xdss_pu/g, "subtransient reactance X''d")
        .replace(/cos_phi/g, "rated power factor"),
    ).filter((s) => s.length > 0)
    : [];
}

function contingencySummaryLines(body: Record<string, unknown>): {
  baseLine: string | null;
  worstLine: string | null;
  lowestVoltageLine: string | null;
  failedLine: string | null;
  violationLine: string | null;
  caseCount: number;
  isolated: number;
} {
  const base = rec(body.base);
  let baseLine: string | null = null;
  if (base.converged === false) {
    baseLine = "Base case: did not converge.";
  } else if (num(base.max_loading_percent) != null) {
    const elem = typeof base.max_loading_element === "string" && base.max_loading_element ? ` on ${base.max_loading_element}` : "";
    const minV = num(base.min_vm_pu);
    baseLine = `Base case: ${fmt(base.max_loading_percent, 1)} %${elem}${minV != null ? `, min V ${fmt(minV, 3)} pu` : ""}.`;
  }
  const cases = Array.isArray(body.contingencies) ? body.contingencies.map(rec) : [];
  let worstCase: Record<string, unknown> | null = null;
  let worstLoading = -Infinity;
  let lowestVoltageCase: Record<string, unknown> | null = null;
  let lowestVoltage = Infinity;
  let failed = 0;
  let violationCases = 0;
  let isolated = 0;
  for (const item of cases) {
    if (item.converged === false) {
      failed += 1;
    } else {
      const loading = num(item.max_loading_percent);
      if (loading != null && loading > worstLoading) {
        worstLoading = loading;
        worstCase = item;
      }
      const voltage = num(item.min_vm_pu);
      if (voltage != null && voltage > 0 && voltage < lowestVoltage) {
        lowestVoltage = voltage;
        lowestVoltageCase = item;
      }
      if (num(item.violation_count) != null && num(item.violation_count)! > 0) violationCases += 1;
    }
    if (Array.isArray(item.isolated_buses)) isolated += item.isolated_buses.length;
  }
  let worstLine: string | null = null;
  if (worstCase) {
    const elem = typeof worstCase.max_loading_element === "string" && worstCase.max_loading_element ? worstCase.max_loading_element : null;
    const outage = String(worstCase.element_id ?? "?");
    worstLine = elem
      ? `Worst loading after an outage: ${worstLoading.toFixed(1)} % on ${elem} (outage of ${outage}).`
      : `Worst post-contingency loading: ${worstLoading.toFixed(1)}% (${outage}).`;
  }
  let lowestVoltageLine: string | null = null;
  if (lowestVoltageCase) {
    lowestVoltageLine = `Lowest voltage after an outage: ${lowestVoltage.toFixed(3)} pu (outage of ${String(lowestVoltageCase.element_id ?? "?")}).`;
  }
  let failedLine: string | null = null;
  if (failed > 0) failedLine = `${failed} of ${cases.length} outages have no load flow result.`;
  const violationLine = violationCases > 0
    ? `${violationCases} outage(s) break a voltage or loading limit.`
    : null;
  return { baseLine, worstLine, lowestVoltageLine, failedLine, violationLine, caseCount: cases.length, isolated };
}

export function summarizeAnalysis(action: string, payload: unknown): string[] {
  const body = rec(payload);
  switch (action) {
    case "reliability": {
      const points = rec(body.load_points);
      return [
        `IEEE 1366: SAIFI ${fmt(body.saifi, 4)} interruptions/customer-year · SAIDI ${fmt(body.saidi, 3)} h/customer-year · CAIDI ${fmt(body.caidi, 2)} h.`,
        `ASAI ${fmt(num(body.asai) != null ? num(body.asai)! * 100 : null, 5)}% · ENS ${fmt(body.ens_mwh, 4)} MWh/year · AENS ${fmt(body.aens_mwh, 5)} MWh/customer-year.`,
        `${Object.keys(points).length} load point(s); ${Array.isArray(body.defaulted_elements) ? body.defaulted_elements.length : 0} defaulted reliability field(s).`,
        String(body.method ?? ""),
        ...strList(body.messages),
      ].filter((line) => line.length > 0);
    }
    case "unbalanced_lf": {
      const buses = Object.values(rec(body.buses)).map(rec);
      const worst = buses.reduce((m, b) => Math.max(m, num(b.vuf_percent) ?? 0), 0);
      return [`Three-phase load flow ${body.converged ? "converged" : "did not converge"} using ${String(body.solver ?? "pandapower runpp_3ph")} · ${buses.length} bus(es).`, `Worst VUF ${fmt(worst, 3)}% (limit ${fmt(body.vuf_limit_percent ?? 2)}%); ${buses.filter((b) => b.vuf_exceeds_limit).length} bus(es) over limit.`, String(body.messages instanceof Array ? body.messages.join(" ") : "")];
    }
    case "check_model": {
      const violations = Array.isArray(body.violations) ? body.violations : [];
      const lines = [`Model check: ${violations.length} violation(s).`];
      for (const v of violations.slice(0, 8)) {
        const item = rec(v);
        lines.push(`${String(item.severity ?? "info")} · ${String(item.element ?? "")} — ${String(item.message ?? "")}`);
      }
      return lines;
    }
    case "earthing_ieee80": {
      const grids = rec(body.grids); const entries = Object.entries(grids);
      const failures = entries.filter(([, v]) => rec(v).passed === false).length;
      return [`IEEE 80: ${entries.length} grid(s), ${failures} failing safety/design check(s).`, ...entries.slice(0,5).map(([id,v]) => `${id}: mesh ${fmt(rec(v).em_v)} / touch ${fmt(rec(v).e_touch_tolerable_v)} V; step ${fmt(rec(v).es_v)} / limit ${fmt(rec(v).e_step_tolerable_v)} V.`)];
    }
    case "dc_system": {
      const batteries = Object.entries(rec(body.batteries)); const chargers = Object.entries(rec(body.chargers));
      return [`DC system: ${batteries.length} battery bank(s), ${chargers.length} charger(s).`, ...batteries.slice(0,4).map(([id,v]) => `${id}: required ${fmt(rec(v).required_ah)} Ah; installed ${fmt(rec(v).installed_ah)} Ah (${rec(v).passed ? "PASS" : "FAIL"}).`), ...chargers.slice(0,4).map(([id,v]) => `${id}: charger ${fmt(rec(v).required_a)} A required / ${fmt(rec(v).rated_a)} A rated.`)];
    }
    case "run_contingency": {
      const { baseLine, worstLine, lowestVoltageLine, failedLine, violationLine, caseCount, isolated } = contingencySummaryLines(body);
      const lines = [`${caseCount} outage case(s) evaluated.`];
      if (baseLine) lines.push(baseLine);
      lines.push(...strList(body.messages));
      if (failedLine) lines.push(failedLine);
      if (worstLine) lines.push(worstLine);
      if (lowestVoltageLine) lines.push(lowestVoltageLine);
      if (violationLine) lines.push(violationLine);
      lines.push(`${isolated} isolated-bus instance(s) across cases.`);
      return lines;
    }
    case "run_time_series": {
      const steps = Array.isArray(body.steps) ? body.steps : [];
      return [
        `${steps.length} snapshot(s) solved; worst step index ${String(body.worst_step ?? "—")}.`,
        ...steps.map((s) => {
          const step = rec(s);
          return `${String(step.label ?? `step-${String(step.index ?? "?")}`)}: max loading ${fmt(step.max_loading_percent, 1)}%, min V ${fmt(step.min_vm_pu, 3)} p.u., ${String(step.violation_count ?? 0)} violation(s)`;
        }),
      ];
    }
    case "run_opf": {
      const dispatch = rec(body.dispatch_mw);
      const entries = Object.entries(dispatch).map(([id, mw]) => `${id} ${fmt(mw)} MW`);
      return [
        `OPF ${body.optimal ? "optimal" : "not optimal"} (converged: ${String(body.converged ?? "—")}).`,
        entries.length ? `Dispatch — ${entries.join(" · ")}` : "No dispatch returned.",
      ];
    }
    case "dc_load_flow": {
      const flows = Array.isArray(body.branch_flows) ? body.branch_flows : [];
      return [
        `DC load flow ${body.converged === false ? "did not converge" : "converged"} · slack ${String(body.slack_bus ?? "—")} · ${flows.length} branches`,
        ...strList(body.notes),
        ...strList(body.messages),
      ];
    }
    case "flow_sensitivities": {
      const ptdf = rec(body.ptdf);
      return [
        `PTDF computed for ${Object.keys(ptdf).length} branches (slack ref ${String(body.slack_bus ?? "—")})`,
        ...strList(body.notes),
        ...strList(body.messages),
      ];
    }
    case "voltage_sensitivities": {
      const dq = rec(body.dv_dq_pu_per_pu);
      const entries: string[] = [];
      for (const [bus, value] of Object.entries(dq)) {
        const inner = rec(value);
        const innerEntries = Object.entries(inner);
        if (innerEntries.length) {
          for (const [inj, v] of innerEntries.slice(0, 2)) entries.push(`${bus}/${inj} ${fmt(v, 4)}`);
        } else {
          entries.push(`${bus} ${fmt(value, 4)}`);
        }
        if (entries.length >= 3) break;
      }
      const injBuses = Array.isArray(body.injection_buses) ? body.injection_buses.map(String) : [];
      return [
        entries.length
          ? `dV/dQ at injection buses: ${entries.slice(0, 3).join(" · ")}${injBuses.length ? ` (injection buses: ${injBuses.join(", ")})` : ""}`
          : "dV/dQ at injection buses: no sensitivities returned.",
        ...strList(body.notes),
        ...strList(body.messages),
      ];
    }
    case "pv_curve": {
      const points = Array.isArray(body.points) ? body.points.map(rec) : [];
      const converged = points.filter((p) => p.converged);
      const last = converged[converged.length - 1];
      return [
        `${points.length} point(s); last converged factor ${last ? fmt(last.factor) : "—"}.`,
        last ? `At nose approach: min V ${fmt(last.min_vm_pu, 3)} p.u., max loading ${fmt(last.max_loading_percent, 1)}%.` : "No converged points.",
        ...strList(body.messages),
      ];
    }
    case "qv_curve": {
      const points = Array.isArray(body.points) ? body.points.map(rec) : [];
      const first = points[0];
      const last = points[points.length - 1];
      return [
        `QV at ${String(body.bus ?? "target bus")}: ${points.length} point(s).`,
        first && last ? `V ${fmt(first.vm_pu, 3)} → ${fmt(last.vm_pu, 3)} p.u. as capacitive injection rises.` : "No points returned.",
        ...strList(body.messages),
      ];
    }
    case "run_dynamics": {
      return [
        `Transient stability: ${body.stable ? "STABLE" : Array.isArray(body.t) && !body.t.length ? "no result" : "UNSTABLE"}.`,
        ...(Array.isArray(body.events) ? body.events.map(rec) : []).map((event) =>
          `Fault at ${String(event.bus)} from ${fmt(event.t_on)} s to ${fmt(event.t_off)} s, impedance ${fmt(event.z)} p.u.`),
        ...(Array.isArray(body.t) && !body.t.length ? [] : [`Max rotor separation ${fmt(body.max_delta_separation_deg, 1)}°.`]),
        ...strList(body.messages),
      ];
    }
    case "harmonic_scan": {
      const buses = rec(body.buses);
      const entries = Object.entries(buses)
        .map(([id, v]) => ({ id, thd: num(rec(v).thd_voltage_percent) ?? -1 }))
        .sort((a, b) => b.thd - a.thd);
      const worst = entries[0];
      return [
        `${entries.length} bus(es) scanned for orders ${Array.isArray(body.orders) ? body.orders.join(", ") : "?"}.`,
        worst ? `Worst THD: ${worst.id} at ${fmt(worst.thd)}%.` : "No harmonic results.",
        ...strList(body.messages),
      ];
    }
    case "motor_starting":
      return [
        `Motor start dip ${fmt(body.dip_percent)}% at the target bus.`,
        `Voltage during start ${fmt(body.voltage_during_start_pu, 3)} p.u. · starting current ${fmt(body.motor_start_current_a, 0)} A.`,
      ];
    case "arc_flash": {
      const rows = Array.isArray(body.rows) ? body.rows.map(rec) : [];
      const calculated = rows.filter((row) => num(row.incident_energy_cal_cm2) !== null);
      const skipped = rows.length - calculated.length;
      const worst = calculated.reduce<Record<string, unknown> | null>((best, row) => {
        const energy = num(row.incident_energy_cal_cm2)!;
        const bestEnergy = best ? num(best.incident_energy_cal_cm2)! : -Infinity;
        return energy > bestEnergy ? row : best;
      }, null);
      const is2018 = body.edition === "2018";
      const countLine =
        (is2018
          ? `${calculated.length} bus(es) estimated (IEEE 1584-2018 model, VCB electrodes, Table 8 geometry defaults; average + reduced arcing-current cases).`
          : `${calculated.length} bus(es) estimated (IEEE 1584-2002 screening model).`) +
        (skipped > 0
          ? ` ${skipped} bus(es) not calculated: no fault current or outside the range of the model.`
          : "");
      return [
        ...strList(body.messages),
        countLine,
        worst
          ? `Highest incident energy: ${String(worst.bus_id ?? "?")} ${fmt(worst.incident_energy_cal_cm2)} cal/cm²${is2018 ? ` · boundary ${fmt(worst.arc_flash_boundary_mm, 0)} mm · PPE category ${String(worst.ppe_category ?? "—")} (governing: ${String(worst.governing_case ?? "average")})` : ""}.`
          : rows.length > 0
            ? "No busbar has an arc energy."
            : "No arc-flash rows.",
      ];
    }
    case "breaker_duty": {
      const rows = Array.isArray(body.rows) ? body.rows.map(rec) : [];
      const having = (status: string) => rows.filter((r) => r.status === status);
      const over = having("critical");
      const near = having("warning");
      const within = having("ok");
      const verdicts = [
        over.length ? `${over.length} over the rating` : "",
        near.length ? `${near.length} inside the safety margin` : "",
        having("making-not-checked").length ? `${having("making-not-checked").length} with making duty not checked` : "",
        having("no-rating").length ? `${having("no-rating").length} without a breaking rating` : "",
        having("no-duty").length ? `${having("no-duty").length} without a fault current` : "",
      ].filter(Boolean);
      const other = rows.length - within.length;
      return [
        `${rows.length} breaker(s) and fuse(s) listed (solver: ${String(body.solver ?? "—")}).`,
        !rows.length
          ? "No breakers or fuses to check."
          : !other
            ? "All within their ratings, safety margin included."
            : `${verdicts.join(", ") || `${other} not judged`}. ${within.length} within rating.`,
        ...[...over, ...near].slice(0, 6).map((r) => `${String(r.switch_id ?? "?")}: ${String(r.message ?? r.status)}`),
      ];
    }
    case "cable_sizing": {
      const rows = Array.isArray(body.rows) ? body.rows.map(rec) : [];
      const undersized = rows.filter((r) => r.status === "undersized");
      const lines = [
        `Cable sizing: ${rows.length} line(s) checked against ampacity, ${fmt(body.max_drop_percent)}% voltage drop and SC withstand (${fmt(body.clearing_s)} s clearing).`,
        undersized.length
          ? `${undersized.length} undersized — review proposals below and Apply (undo with Ctrl Z).`
          : "All lines satisfy ampacity, voltage-drop and SC-withstand criteria.",
      ];
      for (const row of undersized.slice(0, 6)) {
        const proposed = rec(row.proposed_cable);
        lines.push(
          `${String(row.line_id ?? "?")}: ${fmt(rec(row.current_cable).size_mm2, 0)} mm² → ${fmt(proposed.size_mm2, 0)} mm² (${String(proposed.catalog_ref ?? "custom")}) — ${(Array.isArray(row.reasons) ? row.reasons : []).join(" ")}`,
        );
      }
      return lines;
    }
    case "areas": {
      return Object.entries(body).map(([name, v]) => {
        const area = rec(v);
        return `${name}: load ${fmt(area.load_mw)} MW · generation ${fmt(area.generation_mw)} MW`;
      });
    }
    case "compare": {
      const summary = rec(body.summary);
      return [
        `Compare complete: ${fmt(summary.total_changed, 0)} changed element(s).`,
        `Added ${fmt(summary.total_added, 0)} · removed ${fmt(summary.total_removed, 0)} · modified ${fmt(summary.total_modified, 0)} (other vs current).`,
      ];
    }
    case "line_constants": {
      const kind = String(body.kind ?? "overhead");
      const lines: string[] = [];
      if (kind === "overhead") {
        lines.push(`Overhead line constants: R1 ${fmt(body.r_ohm_per_km)} Ω/km · X1 ${fmt(body.x1_ohm_per_km)} Ω/km · C1 ${fmt(body.c1_nf_per_km)} nF/km · Z0 R0 ${fmt(body.r0_ohm_per_km)} Ω/km · X0 ${fmt(body.x0_ohm_per_km)} Ω/km · C0 ${fmt(body.c0_nf_per_km)} nF/km`);
      } else {
        lines.push(`Cable line constants: R1 ${fmt(body.r_ohm_per_km)} Ω/km · X1 ${fmt(body.x1_ohm_per_km)} Ω/km · C1 ${fmt(body.c1_nf_per_km)} nF/km · Z0 not modelled (coaxial cable)`);
      }
      const notes = Array.isArray(body.notes) ? body.notes.map(String) : [];
      return [...lines, ...notes.slice(0, 3)];
    }
    case "opendss_lf": {
      const busVoltages = rec(body.bus_voltages);
      const busEntries = Object.entries(busVoltages);
      const phaseRanges: string[] = [];
      for (const phase of ["A", "B", "C"]) {
        const values = busEntries
          .map(([, v]) => num(rec(rec(v).vm_pu)[phase]))
          .filter((v): v is number => v != null);
        if (values.length) {
          phaseRanges.push(
            `Phase ${phase} V min ${fmt(Math.min(...values), 3)} · max ${fmt(Math.max(...values), 3)} p.u.`,
          );
        }
      }
      const iterations = num(body.iterations);
      return [
        `OpenDSS unbalanced LF ${body.converged ? "converged" : "did not converge"} · slack ${String(body.slack_bus ?? "—")} · solver ${String(body.solver ?? "opendss")}${iterations != null ? ` · ${iterations} iteration(s)` : ""}.`,
        `Losses ${fmt(body.losses_kw)} kW · ${busEntries.length} bus(es) reported.`,
        ...(phaseRanges.length ? phaseRanges : ["No per-phase bus voltages returned."]),
        ...strList(body.messages),
      ];
    }
    case "dynamics_andes": {
      const known =
        body.stable != null || body.converged != null || body.max_angle_separation_deg != null;
      const messages = strList(body.messages);
      const loss = Array.isArray(body.loss_of_synchronism) ? body.loss_of_synchronism.map(String) : [];
      if (!known) {
        return [
          "ANDES stability completed — see table / JSON below.",
          ...messages,
        ];
      }
      return [
        `ANDES stability: ${body.stable ? "STABLE" : "UNSTABLE"} (converged: ${String(body.converged ?? "—")} · TDS: ${String(body.tds_converged ?? "—")} · solver ${String(body.solver ?? "andes")}).`,
        `Max angle separation ${fmt(body.max_angle_separation_deg, 1)}°.`,
        loss.length ? `Loss of synchronism: ${loss.join(", ")}.` : "No loss of synchronism.",
        ...messages,
      ];
    }
    case "emt_smib": {
      const initial = rec(body.initial);
      const deltas = numArray(body.delta_deg).filter((v) => Number.isFinite(v));
      const deltaMax = deltas.length ? Math.max(...deltas) : null;
      return [
        `EMT SMIB: ${body.converged ? "converged" : "did not converge"} · solver ${String(body.solver ?? "emt-dq-flux-rk4")}.`,
        `Initial δ₀ ${fmt(initial.delta0_deg, 1)}°, E′ ${fmt(initial.e_prime_pu, 3)} p.u., Efd ${fmt(initial.efd_pu, 3)} p.u. · max δ ${fmt(deltaMax, 1)}°.`,
        "Balanced terminal fault 0.30–0.45 s (rf 0.02 p.u.); va/ia are instantaneous waveforms — see plots.",
        ...strList(body.messages),
      ];
    }
    case "ieee519": {
      const perOrder = rec(body.per_order);
      const orderLines = Object.entries(perOrder)
        .sort(([a], [b]) => Number(a) - Number(b))
        .slice(0, 5)
        .map(([order, v]) => {
          const entry = rec(v);
          return `Order ${order}: ${fmt(entry.actual_pct)}% (limit ${fmt(entry.limit_pct)}%) — ${entry.pass === false ? "FAIL" : "PASS"}`;
        });
      return [
        `IEEE 519: ${body.overall_pass ? "PASS" : "FAIL"} · Isc/IL ${fmt(body.isc_il_ratio, 1)} · TDD ${fmt(body.tdd_actual_pct)}% (limit ${fmt(body.tdd_limit_pct)}%).`,
        ...(orderLines.length ? orderLines : ["No per-order harmonic results returned."]),
      ];
    }
    case "pypsa_der": {
      const storage = rec(body.storage);
      const storageLines = Object.entries(storage).slice(0, 4).map(([id, v]) => {
        const entry = rec(v);
        return `${id}: charge ${fmt(entry.charge_mwh, 1)} MWh · discharge ${fmt(entry.discharge_mwh, 1)} MWh`;
      });
      return [
        `PyPSA DER dispatch ${body.optimal ? "optimal" : "not optimal"} over ${fmt(body.hours, 0)} h · objective ${fmt(body.objective_currency, 0)}.`,
        `Load ${fmt(body.load_mwh, 1)} MWh · renewable ${fmt(body.renewable_mwh, 1)} MWh · curtailed ${fmt(body.curtailed_mwh, 1)} MWh · peak loading ${fmt(body.peak_line_loading_percent, 1)}%.`,
        ...storageLines,
        ...strList(body.messages),
        ...strList(body.notes),
      ];
    }
    case "hosting_capacity": {
      const motorsOff = num(body.hosting_mw_motors_off);
      const motorsOffText = motorsOff != null ? `${fmt(motorsOff, 3)} MW with motors out of service; ` : "";
      return [
        `Hosting capacity at ${String(body.bus_id ?? "target bus")}: ${fmt(body.hosting_mw, 3)} MW additional PV (${motorsOffText}existing ${fmt(body.existing_pv_mw, 3)} MW · ${fmt(body.hours, 0)} h horizon).`,
        body.binding_element ? `Binding element: ${String(body.binding_element)}.` : "No element at its limit in the final feasible solve.",
        ...strList(body.notes),
        ...strList(body.messages),
      ];
    }
    case "scopf": {
      const dispatch = rec(body.dispatch_mw);
      const dispatchEntries = Object.entries(dispatch).map(([id, mw]) => `${id} ${fmt(mw)} MW`);
      const iterations = Array.isArray(body.iterations) ? body.iterations : [];
      const messages = strList(body.messages);
      const n11 = rec(body.n_minus_1_1);
      const n11Notes = strList(n11.notes).filter((note) => !messages.includes(note));
      const screening = rec(body.screening_after);
      const lines = [`SCOPF: ${body.secure === true ? "Secure" : "Not secure"} after ${iterations.length} corrective iteration(s).`];
      if (Object.keys(screening).length > 0) {
        const { baseLine, worstLine, lowestVoltageLine, failedLine, violationLine } = contingencySummaryLines(screening);
        if (baseLine) lines.push(baseLine);
        lines.push(...messages, ...n11Notes);
        if (failedLine) lines.push(failedLine);
        if (worstLine) lines.push(worstLine);
        if (lowestVoltageLine) lines.push(lowestVoltageLine);
        if (violationLine) lines.push(violationLine);
      }
      lines.push(dispatchEntries.length ? `Dispatch — ${dispatchEntries.join(" · ")}` : "No dispatch returned.");
      if (Object.keys(screening).length === 0) lines.push(...messages, ...n11Notes);
      return lines;
    }
    case "explain": {
      const explanations = Array.isArray(body.explanations) ? body.explanations.map(rec) : [];
      const lines = explanations.slice(0, 6).map((entry) =>
        `${String(entry.severity ?? "info").toUpperCase()} · ${String(entry.title ?? entry.kind ?? "issue")}${entry.element ? ` (${String(entry.element)})` : ""}`);
      return [
        String(body.headline ?? "Explanation complete."),
        ...(lines.length ? lines : ["No issues found — the grid looks healthy."]),
      ];
    }
    case "dashboard": {
      const summary = Array.isArray(body.summary) ? body.summary.map(String) : [];
      if (summary.length) return summary;
      const counts = rec(body.counts);
      return [
        `Compliance dashboard: ${String(body.overall ?? "—").toUpperCase()} — ${fmt(counts.pass, 0)} pass · ${fmt(counts.fail, 0)} fail · ${fmt(counts.warning, 0)} warning · ${fmt(counts.not_evaluated, 0)} not evaluated.`,
      ];
    }
    default:
      return ["Completed — see table / JSON below."];
  }
}

export type AnalysisTable = { columns: string[]; rows: Record<string, unknown>[] };

function toRows(value: unknown): Record<string, unknown>[] | null {
  if (Array.isArray(value) && value.length > 0 && value.every((v) => rec(v) && typeof v === "object")) {
    return value.map(rec);
  }
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length > 0 && entries.every(([, v]) => v && typeof v === "object")) {
      return entries.map(([id, v]) => ({ id, ...rec(v) }));
    }
  }
  return null;
}

/** Pick the first tabular array in a study payload for display. */
export function extractTable(payload: unknown): AnalysisTable | null {
  const body = rec(payload);
  const candidates: unknown[] = [
    ...["explanations", "checks", "rows", "contingencies", "steps", "points", "violations", "buses", "branch_flows", "ptdf", "dv_dq_pu_per_pu", "dv_dp_pu_per_pu", "per_order"].map((key) => body[key]),
    rec(body.screening_after).contingencies,
  ];
  for (const candidate of candidates) {
    const rows = toRows(candidate);
    if (!rows) continue;
    const columns: string[] = [];
    for (const row of rows.slice(0, 10)) {
      for (const col of Object.keys(row)) {
        if (!columns.includes(col) && columns.length < 8) columns.push(col);
      }
    }
    if (columns.length) return { columns, rows };
  }
  if (body.r_ohm_per_km != null || body.x1_ohm_per_km != null || body.c1_nf_per_km != null) {
    return {
      columns: ["kind", "r_ohm_per_km", "x1_ohm_per_km", "c1_nf_per_km", "r0_ohm_per_km", "x0_ohm_per_km", "c0_nf_per_km"],
      rows: [{
        kind: String(body.kind ?? ""),
        r_ohm_per_km: body.r_ohm_per_km,
        x1_ohm_per_km: body.x1_ohm_per_km,
        c1_nf_per_km: body.c1_nf_per_km,
        r0_ohm_per_km: body.r0_ohm_per_km,
        x0_ohm_per_km: body.x0_ohm_per_km,
        c0_nf_per_km: body.c0_nf_per_km,
      }],
    };
  }
  return null;
}
