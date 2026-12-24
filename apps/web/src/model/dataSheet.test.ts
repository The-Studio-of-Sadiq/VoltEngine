import { describe, expect, it } from "vitest";
import { readField } from "../model/draft";
import { LOAD_FIELDS, STORAGE_FIELDS, TRANSFORMER_FIELDS } from "../model/fields";
import type { Grid } from "../model/flow";
import type { Bus, Load, Transformer2W } from "../model/voltgrid";
import {
  applyBulkEdit,
  columnLabel,
  defaultColumnKeys,
  exactInputValue,
  filterRows,
  sortRows,
  visibleColumns,
} from "../shell/dataSheetLogic";

function makeLoad(id: string, p_mw: number | null, opts?: { name?: string; q_mvar?: number | null; bus?: string }): Load {
  const third = p_mw != null ? p_mw / 3 : null;
  return {
    id,
    name: opts?.name ?? `Load ${id}`,
    bus: opts?.bus ?? "bus-01",
    p_mw: p_mw as number,
    q_mvar: opts?.q_mvar === undefined ? 0 : (opts.q_mvar as number),
    p_a_mw: third as number,
    p_b_mw: third as number,
    p_c_mw: third as number,
    q_a_mvar: 0,
    q_b_mvar: 0,
    q_c_mvar: 0,
    scaling: 1,
    phases: "abc",
    connection: "wye",
    in_service: true,
    reliability: { failure_rate_per_year: 0.0754 },
  } as unknown as Load;
}

function makeTransformer(id: string, tapPos: number, tapMax: number): Transformer2W {
  return {
    id,
    name: `TR-${id}`,
    hv_bus: "bus-01",
    lv_bus: "bus-02",
    sn_mva: 1,
    vn_hv_kv: 11,
    vn_lv_kv: 0.4,
    vk_percent: 6,
    vkr_percent: 1,
    pfe_kw: 1,
    i0_percent: 0.2,
    vector_group: "Dyn11",
    shift_degree: 330,
    tap_side: "hv",
    tap_step_percent: 2.5,
    tap_min: -2,
    tap_max: tapMax,
    tap_neutral: 0,
    tap_pos: tapPos,
    parallel: 1,
    in_service: true,
  } as unknown as Transformer2W;
}

function makeGrid(loads: Load[], transformers: Transformer2W[] = []): Grid {
  const buses: Bus[] = [
    { id: "bus-01", name: "11 kV Busbar", vn_kv: 11, in_service: true } as Bus,
    { id: "bus-02", name: "0.4 kV Main Busbar", vn_kv: 0.4, in_service: true } as Bus,
  ];
  return {
    version: "1.0",
    buses,
    external_grids: [],
    transformers,
    transformers3w: [],
    motors: [],
    lines: [],
    loads,
    static_generators: [],
    generators: [],
    storages: [],
    shunts: [],
    switches: [],
    branches: [],
    measurements: [],
    results: null,
  } as unknown as Grid;
}

const pMwDef = LOAD_FIELDS.find((d) => d.key === "p_mw")!;
const tapPosDef = TRANSFORMER_FIELDS.find((d) => d.key === "tap_pos")!;
const trInServiceDef = TRANSFORMER_FIELDS.find((d) => d.key === "in_service")!;
const trRelFailureDef = TRANSFORMER_FIELDS.find((d) => d.key === "reliability.failure_rate_per_year")!;

describe("data sheet exact values, labels, and columns", () => {
  it("keeps exact stored numeric value without rounding", () => {
    const load = makeLoad("l1", 0.0754);
    expect(exactInputValue(readField(load, pMwDef))).toBe("0.0754");
    expect(exactInputValue(null)).toBe("");
    expect(exactInputValue(undefined)).toBe("");
  });

  it("reads nested reliability.* fields with readField", () => {
    const tr = { ...makeTransformer("t1", 0, 2), reliability: { failure_rate_per_year: 0.025 } };
    expect(readField(tr, trRelFailureDef)).toBe(0.025);
  });

  it("uses legacy short labels for the 8 original kinds and `${label}, ${unit}` for others", () => {
    expect(columnLabel("load", pMwDef)).toBe("Active, MW");
    const qDef = LOAD_FIELDS.find((d) => d.key === "q_mvar")!;
    expect(columnLabel("load", qDef)).toBe("Reactive, Mvar");
    const scalingDef = LOAD_FIELDS.find((d) => d.key === "scaling")!;
    expect(columnLabel("load", scalingDef)).toBe("Scaling");
    const maxEDef = STORAGE_FIELDS.find((d) => d.key === "max_e_mwh")!;
    expect(columnLabel("storage", maxEDef)).toBe("Energy capacity, MWh");
  });

  it("uses legacy default columns for the 8 original kinds and def.quick for others", () => {
    const loadDefaults = defaultColumnKeys("load");
    expect([...loadDefaults]).toEqual(["name", "p_mw", "q_mvar"]);

    const storageDefaults = defaultColumnKeys("storage");
    expect([...storageDefaults]).toEqual(["name", "bus", "p_mw", "max_e_mwh"]);
  });

  it("keeps one editable Name column first and never duplicates it", () => {
    const cols = visibleColumns("load", defaultColumnKeys("load"));
    expect(cols.map((c) => c.key)).toEqual(["name", "p_mw", "q_mvar"]);
  });
});

describe("data sheet sorting and filtering", () => {
  it("sorts number columns numerically with empty values always last", () => {
    const loads = [
      makeLoad("l1", 10),
      makeLoad("l2", null),
      makeLoad("l3", 2),
      makeLoad("l4", 1.5),
    ];
    const asc = sortRows(loads, "p_mw", "asc", LOAD_FIELDS, []);
    expect(asc.map((r) => r.id)).toEqual(["l4", "l3", "l1", "l2"]);

    const desc = sortRows(loads, "p_mw", "desc", LOAD_FIELDS, []);
    expect(desc.map((r) => r.id)).toEqual(["l1", "l3", "l4", "l2"]);
  });

  it("filters rows by name, id, or bus display name", () => {
    const loads = [
      makeLoad("alpha", 0.1, { name: "Crusher", bus: "bus-01" }),
      makeLoad("beta", 0.2, { name: "Conveyor", bus: "bus-02" }),
    ];
    const grid = makeGrid(loads);
    const cols = visibleColumns("load", new Set(["name", "bus", "p_mw"]));
    expect(filterRows(loads, "0.4 kv", cols, grid.buses!).map((r) => r.id)).toEqual(["beta"]);
    expect(filterRows(loads, "alpha", cols, grid.buses!).map((r) => r.id)).toEqual(["alpha"]);
  });
});

describe("data sheet bulk edit", () => {
  it("bulk-sets five rows including one that already has the value in one grid update", () => {
    const loads = [
      makeLoad("l1", 0.1),
      makeLoad("l2", 1.5), // already equal
      makeLoad("l3", 0.3),
      makeLoad("l4", 0.4),
      makeLoad("l5", 0.5),
    ];
    const grid = makeGrid(loads);
    const ids = new Set(loads.map((l) => l.id));
    const result = applyBulkEdit(grid, "load", ids, pMwDef, "1.5");
    expect(result.error).toBeNull();
    expect(result.grid).not.toBe(grid);
    for (const load of result.grid.loads!) {
      expect(load.p_mw).toBe(1.5);
    }
  });

  it("refuses invalid field value, names the row, and changes nothing", () => {
    const loads = [makeLoad("l1", 0.1, { name: "Pump 1" }), makeLoad("l2", 0.2, { name: "Fan 2" })];
    const grid = makeGrid(loads);
    const result = applyBulkEdit(grid, "load", new Set(["l1", "l2"]), pMwDef, "abc");
    expect(result.grid).toBe(grid);
    expect(result.error).toContain("Pump 1");
    expect(result.error).toContain("Not a number");
  });

  it("refuses cross-field conflict on one row, names that row, and leaves earlier rows unchanged", () => {
    const transformers = [
      makeTransformer("1", 0, 10), // allows tap_pos = 5
      makeTransformer("2", 0, 2),  // tap_max = 2, refuses tap_pos = 5
    ];
    const grid = makeGrid([], transformers);
    const result = applyBulkEdit(grid, "transformer", new Set(["1", "2"]), tapPosDef, "5");
    expect(result.grid).toBe(grid);
    expect(result.error).toContain("TR-2");
    expect(result.error).toContain("conflicts with this equipment's other settings");
    expect(grid.transformers![0].tap_pos).toBe(0);
  });

  it("bulk-sets flag and reliability.* fields", () => {
    const transformers = [makeTransformer("1", 0, 2), makeTransformer("2", 1, 2)];
    const grid = makeGrid([], transformers);
    const flagRes = applyBulkEdit(grid, "transformer", new Set(["1", "2"]), trInServiceDef, "false");
    expect(flagRes.error).toBeNull();
    expect(flagRes.grid.transformers!.every((t) => t.in_service === false)).toBe(true);

    const relRes = applyBulkEdit(flagRes.grid, "transformer", new Set(["1", "2"]), trRelFailureDef, "0.12");
    expect(relRes.error).toBeNull();
    expect(relRes.grid.transformers!.every((t) => t.reliability?.failure_rate_per_year === 0.12)).toBe(true);
  });
});
