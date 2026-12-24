import { describe, expect, it } from "vitest";
import { LOAD_FIELDS } from "../model/fields";
import type { Grid } from "../model/flow";
import type { Load } from "../model/voltgrid";
import { parseNumberInput, buildPasteCells, applyPasteChanges } from "../shell/dataSheetLogic";

function makeLoad(id: string, p_mw: number, q_mvar: number, scaling: number): Load {
  return {
    id,
    name: `Load ${id}`,
    bus: "bus-01",
    p_mw,
    q_mvar,
    p_a_mw: p_mw,
    p_b_mw: 0,
    p_c_mw: 0,
    q_a_mvar: q_mvar,
    q_b_mvar: 0,
    q_c_mvar: 0,
    scaling,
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
const qMvarDef = LOAD_FIELDS.find((d) => d.key === "q_mvar")!;
const scalingDef = LOAD_FIELDS.find((d) => d.key === "scaling")!;
const dataCols = [pMwDef, qMvarDef];

describe("data sheet paste", () => {
  it("parses a number from plain text", () => {
    expect(parseNumberInput("1.5")).toBe(1.5);
    expect(parseNumberInput("1,500.25")).toBe(1500.25);
    expect(parseNumberInput("")).toBe(null);
    expect(parseNumberInput("abc")).toBe(null);
  });

  it("builds a 3x4 paste preview with old and new values", () => {
    const loads = [makeLoad("l1", 0.1, 0.03, 1), makeLoad("l2", 0.2, 0.04, 1), makeLoad("l3", 0.3, 0.05, 1)];
    const grid = makeGrid(loads);
    const rows = grid.loads! as unknown as Record<string, unknown>[];
    const lines = [
      ["p_mw", "q_mvar"],
      ["1.0", "0.1"],
      ["2.0", "0.2"],
      ["3.0", "0.3"],
    ];
    const preview = buildPasteCells(lines, dataCols, 0, rows);
    expect(preview.length).toBe(3);
    expect(preview[0].index).toBe(0);
    expect(preview[0].cells[0]).toMatchObject({ key: "p_mw", now: 0.1, next: 1.0, error: undefined });
    expect(preview[0].cells[1]).toMatchObject({ key: "q_mvar", now: 0.03, next: 0.1, error: undefined });
    expect(preview[2].cells[0]).toMatchObject({ key: "p_mw", now: 0.3, next: 3.0, error: undefined });
    expect(preview[2].cells[1]).toMatchObject({ key: "q_mvar", now: 0.05, next: 0.3, error: undefined });
  });

  it("applies a 3x4 paste using the scaling field", () => {
    const loads = [makeLoad("l1", 0.1, 0.03, 1), makeLoad("l2", 0.2, 0.04, 1), makeLoad("l3", 0.3, 0.05, 1)];
    const grid = makeGrid(loads);
    const rows = grid.loads! as unknown as Record<string, unknown>[];
    const lines = [["scaling"], ["2"], ["3"], ["4"]];
    const preview = buildPasteCells(lines, [scalingDef], 0, rows);
    expect(preview.length).toBe(3);
    expect(preview.every((r) => r.cells.every((c) => c.error === undefined))).toBe(true);
    const next = applyPasteChanges(grid, "load", preview, rows);
    const final = next.loads! as Load[];
    expect(final[0].scaling).toBe(2);
    expect(final[1].scaling).toBe(3);
    expect(final[2].scaling).toBe(4);
  });

  it("a bad cell writes nothing for that cell but applies valid ones", () => {
    const loads = [makeLoad("l1", 0.1, 0.03, 1), makeLoad("l2", 0.2, 0.04, 1)];
    const grid = makeGrid(loads);
    const rows = grid.loads! as unknown as Record<string, unknown>[];
    const lines = [["scaling"], ["abc"], ["3"]];
    const preview = buildPasteCells(lines, [scalingDef], 0, rows);
    expect(preview[0].cells[0].error).toBe("Not a number");
    expect(preview[1].cells[0].error).toBeUndefined();
    const next = applyPasteChanges(grid, "load", preview, rows);
    const final = next.loads! as Load[];
    expect(final[0].scaling).toBe(1);
    expect(final[1].scaling).toBe(3);
  });

  it("p_mw out of range (above: 0) writes nothing and returns the same grid", () => {
    const loads = [makeLoad("l1", 0.1, 0.03, 1)];
    const grid = makeGrid(loads);
    const rows = grid.loads! as unknown as Record<string, unknown>[];
    const lines = [["p_mw"], ["-5"]];
    const preview = buildPasteCells(lines, [pMwDef], 0, rows);
    expect(preview[0].cells[0].error).toBe("Invalid value");
    const next = applyPasteChanges(grid, "load", preview, rows);
    expect(next).toBe(grid);
  });

  it("empty cell clears an optional number field to null", () => {
    const loads = [makeLoad("l1", 0.1, 0.03, 1)];
    const grid = makeGrid(loads);
    const rows = grid.loads! as unknown as Record<string, unknown>[];
    const lines = [["q_mvar"], [""]];
    const preview = buildPasteCells(lines, [qMvarDef], 0, rows);
    expect(preview[0].cells[0].next).toBe(null);
    expect(preview[0].cells[0].error).toBeUndefined();
    const next = applyPasteChanges(grid, "load", preview, rows);
    const final = next.loads! as Load[];
    expect(final[0].q_mvar).toBe(null);
  });
});
