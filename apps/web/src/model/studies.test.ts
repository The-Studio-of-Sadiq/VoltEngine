import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { Grid } from "./flow";
import {
  andesRuntimeLabel,
  ansiDutyRows,
  buildLineConstantsPayload,
  buildStudyRequest,
  dynamicsSeries,
  extractTable,
  isAnsiScResults,
  LINE_CONSTANT_PRESETS,
  parseAndesRuntimeStatus,
  plotSeries,
  STUDY_ACTIONS,
  summarizeAnalysis,
} from "./studies";

const grid = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../../examples/factory_substation.volt.json", import.meta.url)), "utf8"),
) as Grid;
const opts = { fault: "1ph" as const, faultCase: "min" as const, targetBusId: "bus-mcc", motorKva: 250 };

describe("buildStudyRequest", () => {
  it("targets the Batch 1/2 endpoints with grid+pack bodies", () => {
    expect(buildStudyRequest("check_model", grid, "pack-iec-global", opts).endpoint).toBe("/checks/model");
    const contingency = buildStudyRequest("run_contingency", grid, "pack-iec-global", opts);
    expect(contingency.endpoint).toBe("/studies/contingency");
    expect(contingency.body.pack_id).toBe("pack-iec-global");
  });

  it("propagates fault and case into duty/motor payloads", () => {
    const duty = buildStudyRequest("breaker_duty", grid, "pack-iec-global", opts);
    expect(duty.endpoint).toBe("/report/duty");
    expect(duty.body).toMatchObject({ fault: "1ph", case: "min" });
    const motor = buildStudyRequest("motor_starting", grid, "pack-iec-global", opts);
    expect(motor.body).toMatchObject({ bus_id: "bus-mcc", motor_kva: 250, fault: "1ph", case: "min" });
  });

  it("builds time-series snapshots and harmonic injections", () => {
    const ts = buildStudyRequest("run_time_series", grid, "pack-iec-global", opts);
    expect(ts.body.snapshots).toEqual([
      { label: "Base ×1.0", load_scale: 1.0 },
      { label: "Peak ×1.5", load_scale: 1.5 },
      { label: "Stress ×2.0", load_scale: 2.0 },
    ]);
    const harmonics = buildStudyRequest("harmonic_scan", grid, "pack-iec-global", opts);
    expect(harmonics.body.injections).toEqual({ "bus-mcc": { "5": 50, "7": 30 } });
  });

  it("builds DC load flow and sensitivity requests with grid-only bodies", () => {
    const dc = buildStudyRequest("dc_load_flow", grid, "pack-iec-global", opts);
    expect(dc.endpoint).toBe("/studies/dc-load-flow");
    expect(dc.body).toEqual({ grid });
    const flow = buildStudyRequest("flow_sensitivities", grid, "pack-iec-global", opts);
    expect(flow.endpoint).toBe("/studies/sensitivities/flow");
    expect(flow.body).toEqual({ grid });
    const voltage = buildStudyRequest("voltage_sensitivities", grid, "pack-iec-global", opts);
    expect(voltage.endpoint).toBe("/studies/sensitivities/voltage");
    expect(voltage.body).toEqual({ grid });
    expect(voltage.body.bus_ids).toBeUndefined();
  });

  it("covers every advertised action exactly once", () => {
    const ids = STUDY_ACTIONS.map((a) => a.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids).toContain("arc_flash");
    expect(ids).toContain("dc_load_flow");
    expect(ids).toContain("flow_sensitivities");
    expect(ids).toContain("voltage_sensitivities");
    expect(ids).toContain("scale_loads");
    expect(ids).toContain("line_constants");
    expect(ids).toContain("opendss_lf");
    expect(ids).toContain("dynamics_andes");
    expect(ids).toContain("ieee519");
  });

  it("builds OpenDSS and ANDES requests with grid fault events", () => {
    const opendss = buildStudyRequest("opendss_lf", grid, "pack-iec-global", opts);
    expect(opendss.endpoint).toBe("/studies/opendss");
    expect(opendss.body).toEqual({ grid, phases: "ABC" });

    const andes = buildStudyRequest("dynamics_andes", grid, "pack-iec-global", opts);
    expect(andes.endpoint).toBe("/studies/dynamics-andes");
    expect(andes.body.grid).toBe(grid);
    expect(andes.body.events).toEqual([
      { type: "fault", bus: "bus-mcc", t_on: 1.0, t_off: 1.15, z: 0.05 },
    ]);
    expect(andes.body).toMatchObject({ tf: 10.0, dt: 0.01 });
  });

  it("applies a fault in the classical stability study and names it", () => {
    const fault = { type: "fault" as const, bus: "bus-mcc", t_on: 1.0, t_off: 1.15, z: 0.05 };
    const request = buildStudyRequest("run_dynamics", grid, "pack-iec-global", opts);
    expect(request.body).toEqual({ grid, events: [fault], t_end_s: 5 });
    const late = { ...fault, t_on: 4, t_off: 4.2 };
    expect(buildStudyRequest("run_dynamics", grid, "pack-iec-global", { ...opts, dynamicsEvents: [late] }).body).toMatchObject({ events: [late], t_end_s: 7.2 });
    expect(summarizeAnalysis("run_dynamics", { stable: true, events: [fault] }).join(" ")).toContain("Fault at bus-mcc from 1.00 s to 1.15 s");
    expect(summarizeAnalysis("run_dynamics", { stable: false, t: [0, 1], max_delta_separation_deg: 400 })[0]).toBe("Transient stability: UNSTABLE.");
    expect(summarizeAnalysis("run_dynamics", { stable: false, t: [], messages: ["No machines."] })).toEqual(["Transient stability: no result.", "No machines."]);
  });

  it("passes saved dynamics events through to ANDES when provided", () => {
    const events = [
      { type: "fault" as const, bus: "bus-11kv", t_on: 0.5, t_off: 0.65, z: 0.1 },
      { type: "fault" as const, bus: "bus-mcc", t_on: 2.0, t_off: 2.2, z: 0.02 },
    ];
    const saved = buildStudyRequest("dynamics_andes", grid, "pack-iec-global", { ...opts, dynamicsEvents: events });
    expect(saved.body.events).toEqual(events);
    const empty = buildStudyRequest("dynamics_andes", grid, "pack-iec-global", { ...opts, dynamicsEvents: [] });
    expect(empty.body.events).toEqual([
      { type: "fault", bus: "bus-mcc", t_on: 1.0, t_off: 1.15, z: 0.05 },
    ]);
  });

  it("builds the EMT SMIB request with a terminal fault and no grid", () => {
    const emt = buildStudyRequest("emt_smib", grid, "pack-iec-global", opts);
    expect(emt.endpoint).toBe("/studies/emt-smib");
    expect(emt.body.params).toMatchObject({
      frequency_hz: 50,
      x_prime_pu: 0.3,
      tf: 2.0,
      fault: { t_on_s: 0.3, t_off_s: 0.45, rf_pu: 0.02 },
    });
    expect(emt.body.grid).toBeUndefined();
    expect(STUDY_ACTIONS.map((a) => a.id)).toContain("emt_smib");
  });

  it("refuses IEEE 519 when short-circuit current at the target bus is not known", () => {
    expect(() => buildStudyRequest("ieee519", grid, "pack-iec-global", opts)).toThrow(
      /short circuit/i,
    );
  });

  it("sums IEEE 519 loads across closed bus-switch groups", () => {
    const makeGrid = (closed: boolean) => ({
      buses: [
        { id: "bus-a", vn_kv: 11 },
        { id: "bus-b", vn_kv: 11 },
      ],
      loads: [
        { id: "load-a", bus: "bus-a", p_mw: 2, q_mvar: 0 },
        { id: "load-b", bus: "bus-b", p_mw: 6, q_mvar: 0 },
      ],
      switches: [{ id: "coupler", element_type: "bus", bus: "bus-a", element: "bus-b", closed, kind: "CB" }],
      results: {
        short_circuit: {
          converged: true,
          fault: "3ph",
          short_circuit: { "bus-a": { ikss_ka: 15 }, "bus-b": { ikss_ka: 15 } },
        },
      },
    }) as unknown as Grid;
    const closed = makeGrid(true);
    const atA = buildStudyRequest("ieee519", closed, "pack-iec-global", { ...opts, targetBusId: "bus-a" });
    const atB = buildStudyRequest("ieee519", closed, "pack-iec-global", { ...opts, targetBusId: "bus-b" });
    expect(atA.body.il_ka).toBeCloseTo(8 / (Math.sqrt(3) * 11 * 0.9), 6);
    expect(atB.body.il_ka).toBeCloseTo(atA.body.il_ka as number, 6);

    const open = makeGrid(false);
    expect(buildStudyRequest("ieee519", open, "pack-iec-global", { ...opts, targetBusId: "bus-a" }).body.il_ka).toBeCloseTo(
      2 / (Math.sqrt(3) * 11 * 0.9),
      6,
    );
  });

  it("uses stored short-circuit kA and includes in-service motors in IEEE 519 IL", () => {
    const fakeGrid = {
      buses: [
        { id: "bus-a", vn_kv: 11 },
        { id: "bus-b", vn_kv: 0.4 },
      ],
      loads: [
        { id: "load-a", bus: "bus-a", p_mw: 1.1, q_mvar: 0 },
        { id: "load-b", bus: "bus-b", p_mw: 0.13, q_mvar: 0 },
      ],
      motors: [
        // 0.224732 MW / 0.95 = 0.23656 MW electrical; 0.13 + 0.23656 = 0.36656 MW -> 0.588 kA at 0.4 kV
        { id: "m-b", bus: "bus-b", kind: "induction", pn_mech_mw: 0.224732 },
        { id: "m-zero", bus: "bus-b", kind: "induction", pn_mech_mw: 0.5, loading_percent: 0 },
        { id: "m-off", bus: "bus-b", kind: "induction", pn_mech_mw: 0.5, in_service: false },
      ],
      results: {
        short_circuit: {
          study: "short_circuit",
          converged: true,
          solver: "pandapower",
          solver_version: "test",
          short_circuit: { "bus-a": { ikss_ka: 20 }, "bus-b": { ikss_ka: 34.1 } },
        },
      },
    } as unknown as Grid;

    const atA = buildStudyRequest("ieee519", fakeGrid, "pack-iec-global", { ...opts, targetBusId: "bus-a" });
    expect(atA.body.isc_ka).toBe(20);
    expect(atA.body.il_ka).toBeCloseTo(1.1 / (Math.sqrt(3) * 11 * 0.9), 6);

    const atB = buildStudyRequest("ieee519", fakeGrid, "pack-iec-global", { ...opts, targetBusId: "bus-b" });
    expect(atB.body.isc_ka).toBe(34.1);
    expect(atB.body.il_ka).toBeCloseTo(0.588, 3);

    const noScAtB = {
      ...fakeGrid,
      results: { short_circuit: { converged: true, short_circuit: { "bus-a": { ikss_ka: 20 } } } },
    } as unknown as Grid;
    const earth = { ...fakeGrid, results: { short_circuit: { ...(fakeGrid as never as { results: { short_circuit: object } }).results.short_circuit, fault: "1ph" } } } as never;
    expect(() => buildStudyRequest("ieee519", earth, "pack-iec-global", { ...opts, targetBusId: "bus-a" })).toThrow("three-phase");
    expect(() => buildStudyRequest("ieee519", noScAtB, "pack-iec-global", { ...opts, targetBusId: "bus-b" })).toThrow(
      /short circuit/i,
    );
  });

  it("sends clearing_from_tcc and optional max_exposure_s for arc flash", () => {
    const req = buildStudyRequest("arc_flash", grid, "pack-iec-global", opts);
    expect(req.endpoint).toBe("/checks/arc-flash");
    expect(req.body.clearing_from_tcc).toBe(true);
    expect(req.body.max_exposure_s).toBeUndefined();

    const limited = buildStudyRequest("arc_flash", grid, "pack-iec-global", { ...opts, maxExposureS: 2.0 });
    expect(limited.body.clearing_from_tcc).toBe(true);
    expect(limited.body.max_exposure_s).toBe(2.0);
  });
});

describe("summarizeAnalysis / extractTable", () => {
  it("summarises model-check violations", () => {
    const lines = summarizeAnalysis("check_model", {
      violations: [{ severity: "critical", element: "load-mcc", message: "Overloaded" }],
    });
    expect(lines[0]).toContain("1 violation");
    expect(lines[1]).toContain("load-mcc");
  });

  it("summarises duty rows and extracts them as a table", () => {
    const payload = {
      solver: "pandapower",
      rows: [{ switch_id: "cb-mcc", ikss_ka: 27.0, status: "ok" }],
    };
    expect(summarizeAnalysis("breaker_duty", payload)[1]).toContain("All within");
    const table = extractTable(payload);
    expect(table?.columns).toEqual(["switch_id", "ikss_ka", "status"]);
    expect(table?.rows[0].switch_id).toBe("cb-mcc");
  });

  it("never calls duty rows within rating unless every one is", () => {
    const say = (...statuses: string[]) => summarizeAnalysis("breaker_duty", {
      rows: statuses.map((status, i) => ({ switch_id: `cb-${i}`, status, message: `message ${i}` })),
    }).join("\n");
    expect(say("ok", "ok")).toContain("All within");
    expect(say("ok", "critical")).toContain("1 over the rating. 1 within rating.");
    expect(say("ok", "critical")).toContain("cb-1: message 1");
    for (const status of ["critical", "warning", "making-not-checked", "no-rating", "no-duty", "something-new"]) {
      expect(say("ok", status)).not.toContain("All within");
    }
    expect(say()).toContain("No breakers or fuses");
  });

  it("extracts bus-map payloads (harmonics) as id rows", () => {
    const table = extractTable({ buses: { "bus-mcc": { thd_voltage_percent: 2.5 } } });
    expect(table?.rows).toEqual([{ id: "bus-mcc", thd_voltage_percent: 2.5 }]);
  });

  it("summarises DC load flow and sensitivity payloads", () => {
    const dc = summarizeAnalysis("dc_load_flow", {
      study: "dc_load_flow",
      slack_bus: "bus-11kv",
      branch_flows: [
        { id: "cbl-mcc", kind: "line", from_bus: "bus-04kv", to_bus: "bus-mcc", flow_mw: 1.2 },
        { id: "tr-1", kind: "transformer", from_bus: "bus-11kv", to_bus: "bus-04kv", flow_mw: 3.4 },
      ],
      notes: [],
    });
    expect(dc[0]).toBe("DC load flow converged · slack bus-11kv · 2 branches");
    const dcTable = extractTable({
      branch_flows: [{ id: "cbl-mcc", kind: "line", from_bus: "bus-04kv", to_bus: "bus-mcc", flow_mw: 1.2 }],
    });
    expect(dcTable?.rows[0].id).toBe("cbl-mcc");

    const ptdf = summarizeAnalysis("flow_sensitivities", {
      ptdf: { "cbl-mcc": { "bus-mcc": 0.5 }, "tr-1": { "bus-mcc": -0.25 } },
      slack_bus: "bus-11kv",
      notes: [],
    });
    expect(ptdf[0]).toBe("PTDF computed for 2 branches (slack ref bus-11kv)");

    const voltage = summarizeAnalysis("voltage_sensitivities", {
      dv_dp_pu_per_pu: { "bus-mcc": { "bus-mcc": 0.01 } },
      dv_dq_pu_per_pu: { "bus-mcc": { "bus-mcc": 0.1234 } },
      base_voltages_pu: { "bus-mcc": 0.98 },
      injection_buses: ["bus-mcc"],
      notes: [],
    });
    expect(voltage[0]).toContain("dV/dQ at injection buses:");
    expect(voltage[0]).toContain("bus-mcc/bus-mcc 0.1234");
  });

  it("summarises OpenDSS voltages per phase and guards empty payloads", () => {
    const lines = summarizeAnalysis("opendss_lf", {
      converged: true,
      losses_kw: 12.34,
      slack_bus: "bus-11kv",
      solver: "opendssdirect",
      iterations: 5,
      bus_voltages: {
        "bus-a": { vm_pu: { A: 1.0, B: 0.99, C: 1.01 }, va_degree: { A: 0, B: -1, C: 1 } },
        "bus-b": { vm_pu: { A: 0.95, B: 0.94, C: 0.96 } },
      },
    });
    expect(lines[0]).toContain("converged");
    expect(lines[0]).toContain("slack bus-11kv");
    expect(lines[1]).toContain("12.34 kW");
    expect(lines.join("\n")).toContain("Phase A V min 0.950 · max 1.000 p.u.");
    expect(lines.join("\n")).toContain("Phase C V min 0.960 · max 1.010 p.u.");

    const empty = summarizeAnalysis("opendss_lf", {});
    expect(empty.join("\n")).toContain("No per-phase bus voltages returned.");
  });

  it("summarises ANDES stability from the solver dict keys", () => {
    const stable = summarizeAnalysis("dynamics_andes", {
      converged: true,
      pflow_converged: true,
      tds_converged: true,
      stable: true,
      max_angle_separation_deg: 42.5,
      loss_of_synchronism: [],
      messages: [],
      solver: "andes-2.0.0",
    });
    expect(stable[0]).toContain("STABLE");
    expect(stable[1]).toContain("42.5");
    expect(stable.join("\n")).toContain("No loss of synchronism");

    const unstable = summarizeAnalysis("dynamics_andes", {
      converged: false,
      stable: false,
      max_angle_separation_deg: 260,
      loss_of_synchronism: ["gen-1"],
      messages: ["No in-service synchronous generators."],
    });
    expect(unstable[0]).toContain("UNSTABLE");
    expect(unstable.join("\n")).toContain("Loss of synchronism: gen-1");
    expect(unstable.join("\n")).toContain("No in-service synchronous generators.");

    expect(summarizeAnalysis("dynamics_andes", {})[0]).toContain("see table / JSON");
  });

  it("summarises EMT SMIB from initial conditions and delta range", () => {
    const lines = summarizeAnalysis("emt_smib", {
      converged: true,
      solver: "emt-dq-flux-rk4",
      delta_deg: [29, 47, 25],
      initial: { delta0_deg: 29.2, e_prime_pu: 1.14, efd_pu: 1.697 },
    });
    expect(lines[0]).toContain("converged");
    expect(lines[1]).toContain("29.2");
    expect(lines[1]).toContain("47.0");
  });

  it("summarises IEEE 519 pass/fail and extracts per-order rows", () => {
    const payload = {
      isc_il_ratio: 62.3,
      tdd_actual_pct: 8.0,
      tdd_limit_pct: 12.0,
      overall_pass: true,
      per_order: {
        "11": { limit_pct: 3.5, actual_pct: 1.5, pass: true },
        "5": { limit_pct: 7.0, actual_pct: 4.0, pass: true },
        "7": { limit_pct: 7.0, actual_pct: 2.5, pass: true },
      },
    };
    const lines = summarizeAnalysis("ieee519", payload);
    expect(lines[0]).toContain("PASS");
    expect(lines[0]).toContain("Isc/IL 62.3");
    expect(lines[0]).toContain("TDD 8.00% (limit 12.00%)");
    expect(lines[1]).toContain("Order 5:");
    expect(lines[1]).toContain("4.00% (limit 7.00%) — PASS");

    const failing = summarizeAnalysis("ieee519", {
      isc_il_ratio: 10,
      tdd_actual_pct: 20,
      tdd_limit_pct: 5,
      overall_pass: false,
      per_order: { "5": { limit_pct: 4.0, actual_pct: 9.0, pass: false } },
    });
    expect(failing[0]).toContain("FAIL");
    expect(failing[1]).toContain("FAIL");

    const table = extractTable(payload);
    expect(table?.rows).toHaveLength(3);
    expect(table?.rows.find((row) => row.id === "5")?.actual_pct).toBe(4.0);
  });

  it("returns no table for scalar payloads", () => {
    expect(extractTable({ optimal: true })).toBeNull();
  });

  it("builds and summarises PyPSA DER + hosting-capacity requests", () => {
    const der = buildStudyRequest("pypsa_der", grid, "pack-iec-global", opts);
    expect(der.endpoint).toBe("/studies/pypsa-der");
    expect(der.body.hours).toBe(8760);

    const host = buildStudyRequest("hosting_capacity", grid, "pack-iec-global", {
      ...opts,
      targetBusId: "bus-04kv",
    });
    expect(host.endpoint).toBe("/studies/hosting-capacity");
    expect(host.body.bus_id).toBe("bus-04kv");

    const derLines = summarizeAnalysis("pypsa_der", {
      optimal: true,
      hours: 8760,
      objective_currency: 12345,
      load_mwh: 100,
      renewable_mwh: 40,
      curtailed_mwh: 2,
      peak_line_loading_percent: 55,
      storage: { bess1: { charge_mwh: 10, discharge_mwh: 9 } },
    });
    expect(derLines[0]).toContain("optimal");
    expect(derLines[1]).toContain("curtailed 2.0 MWh");
    expect(derLines.join(" ")).toContain("bess1");

    const hostLines = summarizeAnalysis("hosting_capacity", {
      bus_id: "bus-b",
      hosting_mw: 1.545,
      hosting_mw_motors_off: 0.42,
      existing_pv_mw: 0.12,
      hours: 168,
      binding_element: null,
      notes: ["n1", "n2", "n3", "Motors note at index 4"],
    });
    expect(hostLines[0]).toContain("1.545 MW additional PV");
    expect(hostLines[0]).toContain("0.420 MW with motors out of service");
    expect(hostLines[0]).toContain("bus-b");
    expect(hostLines.join("\n")).toContain("Motors note at index 4");

    const dashLines = summarizeAnalysis("dashboard", {
      overall: "warning",
      summary: ["Compliance dashboard (pack-bd-bnbc): WARNING — 5 pass, 0 fail, 1 warning, 4 not evaluated."],
    });
    expect(dashLines[0]).toContain("WARNING");
    const dashTable = extractTable({
      checks: [{ id: "model.topology", status: "pass", label: "Topology" }],
    });
    expect(dashTable?.rows[0]?.status).toBe("pass");
  });
});

describe("line constants", () => {
  it("builds the overhead payload with gmr and earth resistivity", () => {
    const body = buildLineConstantsPayload(LINE_CONSTANT_PRESETS.overhead);
    expect(body).toEqual({
      kind: "overhead",
      frequency_hz: 50,
      positions: [[-20, 0], [0, 20], [20, 0]],
      conductor_radius_m: 0.014,
      gmr_m: 0.0056,
      resistance_ohm_per_km: 0.19,
      temperature_c: 20,
      reference_temperature_c: 20,
      temp_coefficient_per_c: 0.00393,
      earth_resistivity_ohm_m: 100,
    });
  });

  it("omits optional gmr_m and earth_resistivity_ohm_m when null", () => {
    const form = { ...LINE_CONSTANT_PRESETS.overhead, gmr_m: null, earth_resistivity_ohm_m: null };
    const body = buildLineConstantsPayload(form);
    expect(body).not.toHaveProperty("gmr_m");
    expect(body).not.toHaveProperty("earth_resistivity_ohm_m");
  });

  it("builds the cable payload without overhead fields", () => {
    const body = buildLineConstantsPayload(LINE_CONSTANT_PRESETS.cable);
    expect(body).toEqual({
      kind: "cable",
      frequency_hz: 50,
      conductor_area_mm2: 95,
      insulation_thickness_m: 0.0034,
      relative_permittivity: 2.3,
      resistance_ohm_per_km_at_reference: 0.25,
      temperature_c: 20,
      reference_temperature_c: 20,
      temp_coefficient_per_c: 0.00393,
    });
  });

  it("routes line_constants through buildStudyRequest", () => {
    const request = buildStudyRequest("line_constants", grid, "pack-iec-global", { ...opts, lineConstants: LINE_CONSTANT_PRESETS.overhead });
    expect(request.endpoint).toBe("/studies/line-constants");
    expect(request.body).toMatchObject({ kind: "overhead", positions: [[-20, 0], [0, 20], [20, 0]] });
  });

  it("summarises overhead results including zero sequence and notes", () => {
    const lines = summarizeAnalysis("line_constants", {
      kind: "overhead",
      r_ohm_per_km: 0.19,
      x1_ohm_per_km: 0.41,
      c1_nf_per_km: 123.4,
      r0_ohm_per_km: 0.32,
      x0_ohm_per_km: 0.55,
      c0_nf_per_km: 98.7,
      notes: ["Zero sequence uses a simplified Carson earth return."],
    });
    expect(lines[0]).toContain("R1 0.19");
    expect(lines[0]).toContain("X1 0.41");
    expect(lines[0]).toContain("C1 123.4");
    expect(lines[0]).toContain("Z0 R0 0.32");
    expect(lines[1]).toContain("Carson earth return");
  });

  it("summarises cable results without zero sequence", () => {
    const lines = summarizeAnalysis("line_constants", {
      kind: "cable",
      r_ohm_per_km: 0.25,
      x1_ohm_per_km: 0.12,
      c1_nf_per_km: 500.5,
      r0_ohm_per_km: null,
      x0_ohm_per_km: null,
      c0_nf_per_km: null,
      notes: [],
    });
    expect(lines[0]).toContain("Cable line constants");
    expect(lines[0]).toContain("Z0 not modelled");
  });

  it("extracts line-constants flat payloads as a table", () => {
    const table = extractTable({
      kind: "overhead",
      r_ohm_per_km: 0.19,
      x1_ohm_per_km: 0.41,
      c1_nf_per_km: 123.4,
      r0_ohm_per_km: 0.32,
      x0_ohm_per_km: 0.55,
      c0_nf_per_km: 98.7,
    });
    expect(table?.columns).toEqual(["kind", "r_ohm_per_km", "x1_ohm_per_km", "c1_nf_per_km", "r0_ohm_per_km", "x0_ohm_per_km", "c0_nf_per_km"]);
    expect(table?.rows[0].kind).toBe("overhead");
    expect(table?.rows[0].c1_nf_per_km).toBe(123.4);
  });
});

describe("ansiDutyRows / isAnsiScResults", () => {
  const ansiResults = {
    study: "short_circuit",
    converged: true,
    solver: "ANSI/IEEE C37.010 E/X",
    short_circuit: {
      "bus-a": { ikss_ka: 20, ip_ka: 45, interrupting_ka: 21, momentary_sym_ka: 22, delayed_sym_ka: 18 },
      "bus-b": { ikss_ka: 8, ip_ka: 12, interrupting_ka: 8.4, momentary_sym_ka: 8.6, delayed_sym_ka: null },
    },
  };
  const ansiGrid = {
    buses: [
      { id: "bus-a", vn_kv: 11 },
      { id: "bus-b", vn_kv: 0.4 },
    ],
    switches: [
      { id: "cb-a", kind: "CB", bus: "bus-a", element_type: "bus", element: "bus-b", rated_breaking_ka: 20, rated_making_ka: 50 },
      { id: "cb-b", kind: "CB", bus: "bus-b", element_type: "bus", element: "bus-a", rated_breaking_ka: 10 },
      { id: "ds-a", kind: "DS", bus: "bus-a", element_type: "bus", element: "bus-b", rated_breaking_ka: 1 },
    ],
  } as unknown as Grid;

  it("detects ANSI results by solver name or interrupting duty", () => {
    expect(isAnsiScResults(ansiResults)).toBe(true);
    expect(isAnsiScResults({ solver: "pandapower IEC 60909", short_circuit: { "bus-a": { ikss_ka: 20 } } })).toBe(false);
    expect(isAnsiScResults({ short_circuit: { "bus-a": { interrupting_ka: 21 } } })).toBe(true);
    expect(isAnsiScResults(null)).toBe(false);
  });

  it("maps first-cycle, interrupting and 30-cycle duties per bus", () => {
    const rows = ansiDutyRows(ansiGrid, ansiResults);
    expect(rows.map((r) => r.bus_id)).toEqual(["bus-a", "bus-b"]);
    expect(rows[0]).toMatchObject({
      momentary_sym_ka: 22,
      ip_ka: 45,
      interrupting_sym_ka: 20,
      interrupting_asym_ka: 21,
      delayed_sym_ka: 18,
    });
    expect(rows[1].delayed_sym_ka).toBeNull();
  });

  it("fails the breaker check when asym duty exceeds the CB rating (DS ignored)", () => {
    const rows = ansiDutyRows(ansiGrid, ansiResults);
    // bus-a: asym 21 kA > cb-a Icu 20 kA -> FAIL; peak 45 <= making 50 -> PASS.
    expect(rows[0].breaker_id).toBe("cb-a");
    expect(rows[0].breaker_rating_ka).toBe(20);
    expect(rows[0].breaker_ok).toBe(false);
    expect(rows[0].making_ok).toBe(true);
    // bus-b: asym 8.4 <= 10 kA -> PASS; no making rating -> null.
    expect(rows[1].breaker_ok).toBe(true);
    expect(rows[1].making_ok).toBeNull();
  });

  it("returns null breaker verdicts when no rated CB sits at the bus", () => {
    const bare = { buses: ansiGrid.buses, switches: [] } as unknown as Grid;
    const rows = ansiDutyRows(bare, ansiResults);
    expect(rows[0].breaker_id).toBeNull();
    expect(rows[0].breaker_ok).toBeNull();
    expect(rows[0].making_ok).toBeNull();
  });
});

describe("parseAndesRuntimeStatus / andesRuntimeLabel", () => {
  it("parses an installed external runtime and labels it with the version", () => {
    const status = parseAndesRuntimeStatus({
      runtime_python: "C:\\andes\\Scripts\\python.exe",
      in_process: false,
      frozen: true,
      andes_version: "2.1.0",
      default_dir: "C:\\Users\\x\\.voltengine\\andes-runtime",
      base_python: "C:\\Python312\\python.exe",
      install: { state: "done", message: "installed", target: "C:\\Users\\x\\.voltengine\\andes-runtime" },
      messages: [],
    });
    expect(status.runtime_python).toContain("python.exe");
    expect(status.install.state).toBe("done");
    expect(andesRuntimeLabel(status)).toBe("ANDES 2.1.0 · external runtime");
  });

  it("labels in-process development installs", () => {
    const status = parseAndesRuntimeStatus({ runtime_python: null, in_process: true, install: { state: "idle" } });
    expect(andesRuntimeLabel(status)).toContain("in-process");
  });

  it("running install takes precedence; error state is labelled", () => {
    const running = parseAndesRuntimeStatus({
      runtime_python: "C:\\andes\\python.exe",
      install: { state: "running", message: "…" },
    });
    expect(andesRuntimeLabel(running)).toBe("Installing ANDES runtime…");
    const failed = parseAndesRuntimeStatus({ install: { state: "error", message: "boom" } });
    expect(andesRuntimeLabel(failed)).toBe("ANDES runtime install failed");
  });

  it("defaults garbage payloads to not-installed", () => {
    const status = parseAndesRuntimeStatus(null);
    expect(status).toMatchObject({ runtime_python: null, in_process: false, andes_version: null });
    expect(status.install.state).toBe("idle");
    expect(andesRuntimeLabel(status)).toBe("ANDES runtime not installed");
    expect(parseAndesRuntimeStatus({ install: { state: "bogus" } }).install.state).toBe("idle");
  });
});

describe("dynamicsSeries / plotSeries", () => {
  it("normalises the classical dynamics payload (machines)", () => {
    const series = dynamicsSeries({
      t: [0, 0.5, 1],
      machines: {
        "gen-2": { delta_deg: [40, 55, 42], speed_deviation_pu: [0, 0.01, -0.002] },
        "gen-1": { delta_deg: [35, 38, 36], speed_deviation_pu: [0, 0.001, 0] },
      },
    });
    expect(series).not.toBeNull();
    expect(Object.keys(series!.angle)).toEqual(["gen-1", "gen-2"]);
    expect(series!.angle["gen-2"]).toEqual([40, 55, 42]);
    expect(series!.speedLabel).toContain("deviation");
    expect(series!.voltage).toEqual({});
  });

  it("normalises the ANDES payload (gen_angle_deg / bus_vm_pu)", () => {
    const series = dynamicsSeries({
      t: [0, 1, 2],
      gen_angle_deg: { "gen-1": [30, -20, 33] },
      gen_speed_pu: { "gen-1": [1, 0.98, 1.001] },
      bus_vm_pu: { "bus-1": [1, 0.2, 0.99], "bus-2": [1.02, 0.9, 1.01] },
    });
    expect(series!.angle["gen-1"]).toEqual([30, -20, 33]);
    expect(series!.speed["gen-1"]).toEqual([1, 0.98, 1.001]);
    expect(Object.keys(series!.voltage)).toEqual(["bus-1", "bus-2"]);
    expect(series!.speedLabel).toBe("Speed (p.u.)");
  });

  it("normalises the EMT SMIB payload (flat arrays + waveforms)", () => {
    const series = dynamicsSeries({
      t: [0, 0.5, 1],
      delta_deg: [29, 45, 25],
      omega_pu: [1, 1.01, 0.998],
      v_term_pu: [1.05, 0.14, 1.0],
      va_pu: [0, 1.4, -0.7],
      ia_pu: [0, -2.1, 1.0],
    });
    expect(series!.angle.SMIB).toEqual([29, 45, 25]);
    expect(series!.speed.SMIB).toEqual([1, 1.01, 0.998]);
    expect(series!.voltage.terminal).toEqual([1.05, 0.14, 1.0]);
    expect(series!.va).toEqual([0, 1.4, -0.7]);
    expect(series!.ia).toEqual([0, -2.1, 1.0]);
  });

  it("returns null without usable series", () => {
    expect(dynamicsSeries(null)).toBeNull();
    expect(dynamicsSeries({ t: [0, 1] })).toBeNull();
    expect(dynamicsSeries({ t: [0], machines: { g: { delta_deg: [1] } } })).toBeNull();
    expect(dynamicsSeries({ t: [0, 1], machines: { g: { delta_deg: [1] } } })).toBeNull();
  });

  it("maps series to shared-domain polyline points inside the plot box", () => {
    const plot = plotSeries([0, 1, 2], { a: [0, 10, 0], b: [5, 5, 5] }, 640, 220);
    expect(plot).not.toBeNull();
    expect(plot!.yMin).toBe(0);
    expect(plot!.yMax).toBe(10);
    expect(plot!.xMin).toBe(0);
    expect(plot!.xMax).toBe(2);
    const ptsA = plot!.points.a.split(" ").map((p) => p.split(",").map(Number));
    const ptsB = plot!.points.b.split(" ").map((p) => p.split(",").map(Number));
    // a peaks at the middle (smallest y); b is flat in between.
    expect(ptsA[1][1]).toBeLessThan(ptsA[0][1]);
    expect(ptsB[0][1]).toBeGreaterThan(ptsA[1][1]);
    expect(ptsB[0][1]).toBeLessThan(ptsA[0][1]);
    for (const [x, y] of [...ptsA, ...ptsB]) {
      expect(x).toBeGreaterThanOrEqual(56);
      expect(x).toBeLessThanOrEqual(640 - 12);
      expect(y).toBeGreaterThanOrEqual(12);
      expect(y).toBeLessThanOrEqual(220 - 28);
    }
  });

  it("expands a flat series domain and skips non-finite samples", () => {
    const plot = plotSeries([0, 1, 2], { flat: [3, 3, 3], sparse: [1, Number.NaN, 2] });
    expect(plot).not.toBeNull();
    expect(plot!.yMax).toBeGreaterThan(plot!.yMin);
    expect(plot!.points.sparse.split(" ")).toHaveLength(2);
    expect(plotSeries([0, 1], { only: [1] })).toBeNull();
  });
});

describe("contingency summary", () => {
  it("does not show filler loading or voltage for failed outages", () => {
    const allFailed = summarizeAnalysis("run_contingency", {
      base: { converged: true, max_loading_percent: 32.7, min_vm_pu: 0.826 },
      contingencies: [
        { element_id: "L1", converged: false, max_loading_percent: 0, min_vm_pu: 0 },
        { element_id: "L2", converged: false, max_loading_percent: 0, min_vm_pu: 0 },
      ],
      messages: [],
    });
    expect(allFailed).toContain("2 of 2 outages have no load flow result.");
    expect(allFailed.join("\n")).not.toContain("0.0%");
    expect(allFailed.join("\n")).not.toContain("Lowest voltage");

    const partial = summarizeAnalysis("run_contingency", {
      contingencies: [
        { element_id: "L1", converged: false, max_loading_percent: 0, min_vm_pu: 0 },
        { element_id: "L2", converged: true, max_loading_percent: 42.6, max_loading_element: "L2", min_vm_pu: 0.780, violation_count: 1 },
      ],
      messages: [],
    });
    expect(partial).toContain("1 of 2 outages have no load flow result.");
    expect(partial).toContain("Lowest voltage after an outage: 0.780 pu (outage of L2).");
    expect(partial).toContain("1 outage(s) break a voltage or loading limit.");
  });

  it("names the worst outage, not the first one", () => {
    const summary = summarizeAnalysis("run_contingency", {
      contingencies: [
        { element_id: "cbl-mcc", max_loading_percent: 29.27, isolated_buses: ["bus-mcc"] },
        { element_id: "tr-1", max_loading_percent: 0, isolated_buses: ["bus-04kv", "bus-mcc"] },
        { element_id: "pv-1", max_loading_percent: 70.2, isolated_buses: [] },
      ],
    });
    expect(summary[1]).toBe("Worst post-contingency loading: 70.2% (pv-1).");
    expect(summary[2]).toContain("3 isolated-bus");
  });

  it("shows base case, worst element with outage, all messages, and table columns for N-1 and SCOPF", () => {
    const n1Payload = {
      base: { converged: true, max_loading_percent: 62.7, max_loading_element: "t1", min_vm_pu: 0.985 },
      contingencies: [
        { element_id: "t1", kind: "transformer3w", converged: true, isolated_buses: [], max_loading_percent: 126.5, max_loading_element: "t2", min_vm_pu: 0.94, max_vm_pu: 1.0 },
      ],
      cases_left_out: 2,
      messages: ["2 outage(s) were not studied because of the limit on cases."],
    };
    const n1 = summarizeAnalysis("run_contingency", n1Payload);
    expect(n1).toContain("Base case: 62.7 % on t1, min V 0.985 pu.");
    expect(n1).toContain("Worst loading after an outage: 126.5 % on t2 (outage of t1).");
    expect(n1).toContain("2 outage(s) were not studied because of the limit on cases.");
    expect(extractTable(n1Payload)?.columns).toContain("max_loading_element");

    const scopfInsecure = summarizeAnalysis("scopf", {
      secure: false,
      iterations: [],
      dispatch_mw: { g1: 20 },
      screening_after: n1Payload,
      messages: ["m1", "m2", "m3", "Reason 4: t2 overloaded"],
      n_minus_1_1: { notes: ["10 pair(s) were not studied because of the limit on pairs."] },
    });
    expect(scopfInsecure[0]).toContain("Not secure");
    expect(scopfInsecure[0]).not.toContain("Secure");
    expect(scopfInsecure).toContain("Base case: 62.7 % on t1, min V 0.985 pu.");
    expect(scopfInsecure).toContain("Worst loading after an outage: 126.5 % on t2 (outage of t1).");
    expect(scopfInsecure).toContain("Reason 4: t2 overloaded");
    expect(scopfInsecure).toContain("10 pair(s) were not studied because of the limit on pairs.");
    expect(extractTable({ screening_after: n1Payload })?.columns).toContain("max_loading_element");

    const scopfSecure = summarizeAnalysis("scopf", { secure: true, iterations: [{}], dispatch_mw: {}, messages: [] });
    expect(scopfSecure[0]).toContain("Secure");
  });

  it("puts arc-flash server messages first and surfaces messages for reliability, stability, DC LF and harmonics", () => {
    const arc = summarizeAnalysis("arc_flash", {
      edition: "2018",
      rows: [{ bus_id: "b1", incident_energy_cal_cm2: 12.3, ppe_category: "3", arc_flash_boundary_mm: 900 }],
      messages: ["b1: relay R1 does not say which circuit it is on."],
    });
    expect(arc[0]).toBe("b1: relay R1 does not say which circuit it is on.");
    expect(arc[1]).toContain("1 bus(es) estimated");

    expect(summarizeAnalysis("reliability", { saifi: 0.1, saidi: 0.5, ens_mwh: 1.0, messages: ["Motors count in ENS."] })).toContain("Motors count in ENS.");
    expect(summarizeAnalysis("run_dynamics", { stable: true, max_delta_separation_deg: 5, messages: ["m1", "m2", "m3", "m4", "m5"] })).toContain("m5");
    const dcFail = summarizeAnalysis("dc_load_flow", { converged: false, branch_flows: [], notes: ["No supply reaches any busbar."] });
    expect(dcFail[0]).toContain("did not converge");
    expect(dcFail).toContain("No supply reaches any busbar.");
    expect(summarizeAnalysis("harmonic_scan", { orders: [5], buses: { b1: { thd_voltage_percent: 1.2 } }, messages: ["Motors are not modelled at harmonic frequencies: m1."] })).toContain(
      "Motors are not modelled at harmonic frequencies: m1.",
    );
    const missingMotor = summarizeAnalysis("arc_flash", {
      rows: [],
      messages: ["Short-circuit calculation needs data that is not specified: synchronous motor m: xdss_pu, cos_phi."],
    });
    expect(missingMotor.join("\n")).toContain("subtransient reactance X''d");
    expect(missingMotor.join("\n")).toContain("rated power factor");
    expect(missingMotor[missingMotor.length - 1]).toBe("No arc-flash rows.");

    const mixedArc = summarizeAnalysis("arc_flash", {
      edition: "2018",
      rows: [
        { bus_id: "b1", incident_energy_cal_cm2: 12.3, ppe_category: "3", arc_flash_boundary_mm: 900 },
        { bus_id: "b2", error: "Busbar b2: outside range" },
        { bus_id: "b3", error: "no bus voltage or fault current" },
      ],
      messages: ["Busbar b2: outside range"],
    });
    expect(mixedArc).toHaveLength(3);
    expect(mixedArc[1]).toBe(
      "1 bus(es) estimated (IEEE 1584-2018 model, VCB electrodes, Table 8 geometry defaults; average + reduced arcing-current cases). 2 bus(es) not calculated: no fault current or outside the range of the model.",
    );
    expect(mixedArc[2]).toContain("Highest incident energy: b1 12.30 cal/cm²");

    const allErrorArc = summarizeAnalysis("arc_flash", {
      edition: "2002",
      rows: [{ bus_id: "b1", error: "no bus voltage or fault current" }],
    });
    expect(allErrorArc).toHaveLength(2);
    expect(allErrorArc[0]).toBe(
      "0 bus(es) estimated (IEEE 1584-2002 screening model). 1 bus(es) not calculated: no fault current or outside the range of the model.",
    );
    expect(allErrorArc[1]).toBe("No busbar has an arc energy.");
  });
});
