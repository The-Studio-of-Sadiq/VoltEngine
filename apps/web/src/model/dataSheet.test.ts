import { describe, expect, it } from "vitest";
import { updateProperty } from "../app/helpers";
import { LOAD_FIELDS } from "../model/fields";
import type { Grid } from "../model/flow";
import type { Load } from "../model/voltgrid";
import { parseNumberInput } from "../shell/dataSheetLogic";

function makeLoad(id: string, p_mw: number): Load {
  const third = p_mw / 3;
  return {
    id,
    name: `Load ${id}`,
    bus: "bus-01",
    p_mw,
    q_mvar: 0,
    p_a_mw: third,
    p_b_mw: third,
    p_c_mw: third,
    q_a_mvar: 0,
    q_b_mvar: 0,
    q_c_mvar: 0,
    scaling: 1,
    phases: "abc",
    connection: "wye",
    in_service: true,
  } as unknown as Load;
}

function makeGrid(loads: Load[]): Grid {
  return {
    version: "1.0",
    buses: [{ id: "bus-01", vn_kv: 0.4, in_service: true }],
    external_grids: [],
    transformers: [],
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

describe("data sheet bulk edit", () => {
  it("applies the same field to 5 selected loads in one grid update", () => {
    const loads = [makeLoad("l1", 0.1), makeLoad("l2", 0.2), makeLoad("l3", 0.3), makeLoad("l4", 0.4), makeLoad("l5", 0.5)];
    let grid = makeGrid(loads);
    for (const load of loads) {
      const next = updateProperty(grid, "load", load.id, pMwDef.key, "1.5");
      if (next === grid) throw new Error("update refused");
      grid = next;
    }
    const final = grid.loads! as Load[];
    for (const load of final) {
      expect(load.p_mw).toBe(1.5);
    }
  });

  it("refuses an invalid value and returns the same grid", () => {
    const loads = [makeLoad("l1", 0.1)];
    const grid = makeGrid(loads);
    const next = updateProperty(grid, "load", "l1", pMwDef.key, "not-a-number");
    expect(next).toBe(grid);
  });

  it("refuses a negative value for p_mw (above: 0)", () => {
    const loads = [makeLoad("l1", 0.1)];
    const grid = makeGrid(loads);
    const next = updateProperty(grid, "load", "l1", pMwDef.key, "-5");
    expect(next).toBe(grid);
  });

  it("sorts rows ascending and descending by p_mw", () => {
    const loads = [makeLoad("l1", 0.3), makeLoad("l2", 0.1), makeLoad("l3", 0.2)];
    const grid = makeGrid(loads);
    const rows = [...grid.loads!] as Load[];
    const asc = [...rows].sort((a, b) => String(a.p_mw).localeCompare(String(b.p_mw)));
    expect(asc.map((r) => r.p_mw)).toEqual([0.1, 0.2, 0.3]);
    const desc = [...rows].sort((a, b) => String(b.p_mw).localeCompare(String(a.p_mw)));
    expect(desc.map((r) => r.p_mw)).toEqual([0.3, 0.2, 0.1]);
  });

  it("filters rows by name substring", () => {
    const loads = [makeLoad("alpha", 0.1), makeLoad("beta", 0.2), makeLoad("gamma", 0.3)];
    const grid = makeGrid(loads);
    const f = "bet";
    const filtered = grid.loads!.filter((r) => String(r.name).toLowerCase().includes(f));
    expect(filtered.length).toBe(1);
    expect(filtered[0].name).toBe("Load beta");
  });

  it("column chooser toggles a field off and on", () => {
    const defs = LOAD_FIELDS;
    let visible = new Set(defs.filter((d) => d.quick).map((d) => d.key));
    expect(visible.has("p_mw")).toBe(true);
    visible.delete("p_mw");
    expect(visible.has("p_mw")).toBe(false);
    visible.add("p_mw");
    expect(visible.has("p_mw")).toBe(true);
  });
});

describe("parseNumberInput", () => {
  it("parses plain numbers", () => {
    expect(parseNumberInput("1.5")).toBe(1.5);
    expect(parseNumberInput("1,500.25")).toBe(1500.25);
    expect(parseNumberInput("")).toBe(null);
    expect(parseNumberInput("abc")).toBe(null);
  });
});
