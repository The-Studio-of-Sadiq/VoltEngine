import { describe, expect, it } from "vitest";
import { LOAD_FIELDS, SWITCH_FIELDS, TRANSFORMER_FIELDS } from "../model/fields";
import type { Grid } from "../model/flow";
import type { Bus, Load, Switch, Transformer2W } from "../model/voltgrid";
import {
  AMBIGUOUS_NUMBER_ERROR,
  applyPastePreview,
  buildPastePreview,
  isTabularPaste,
  parseNumberInput,
} from "../shell/dataSheetLogic";

function makeLoad(
  id: string,
  p_mw: number,
  q_mvar: number | null,
  scaling: number,
  opts?: { name?: string; bus?: string; phases?: string },
): Load {
  const third = p_mw / 3;
  return {
    id,
    name: opts?.name ?? `Load ${id}`,
    bus: opts?.bus ?? "bus-01",
    p_mw,
    q_mvar: q_mvar as number,
    p_a_mw: third,
    p_b_mw: third,
    p_c_mw: third,
    q_a_mvar: (q_mvar ?? 0) / 3,
    q_b_mvar: (q_mvar ?? 0) / 3,
    q_c_mvar: (q_mvar ?? 0) / 3,
    scaling,
    phases: (opts?.phases ?? "abc") as Load["phases"],
    connection: "wye",
    in_service: true,
  } as unknown as Load;
}

function makeGrid(
  loads: Load[],
  opts?: { switches?: Switch[]; transformers?: Transformer2W[] },
): Grid {
  const buses: Bus[] = [
    { id: "bus-01", name: "Main Bus", vn_kv: 0.4, in_service: true } as Bus,
    { id: "bus-02", name: "MCC Bus", vn_kv: 0.4, in_service: true } as Bus,
  ];
  return {
    version: "1.0",
    buses,
    external_grids: [],
    transformers: opts?.transformers ?? [],
    transformers3w: [],
    motors: [],
    lines: [],
    loads,
    static_generators: [],
    generators: [],
    storages: [],
    shunts: [],
    switches: opts?.switches ?? [],
    branches: [],
    measurements: [],
    results: null,
  } as unknown as Grid;
}

const nameDef = LOAD_FIELDS.find((d) => d.key === "name")!;
const busDef = LOAD_FIELDS.find((d) => d.key === "bus")!;
const pMwDef = LOAD_FIELDS.find((d) => d.key === "p_mw")!;
const qMvarDef = LOAD_FIELDS.find((d) => d.key === "q_mvar")!;
const scalingDef = LOAD_FIELDS.find((d) => d.key === "scaling")!;
const phasesDef = LOAD_FIELDS.find((d) => d.key === "phases")!;
const inServiceDef = LOAD_FIELDS.find((d) => d.key === "in_service")!;

describe("number parsing for paste", () => {
  it("accepts US thousands with decimal dot and rejects ambiguous comma numbers", () => {
    expect(parseNumberInput("1,234.5")).toEqual({ ok: true, value: 1234.5 });
    expect(parseNumberInput("0.0754")).toEqual({ ok: true, value: 0.0754 });
    expect(parseNumberInput("1,234")).toEqual({ ok: false, error: AMBIGUOUS_NUMBER_ERROR });
    expect(parseNumberInput("1.234,5")).toEqual({ ok: false, error: AMBIGUOUS_NUMBER_ERROR });
    expect(parseNumberInput("")).toEqual({ ok: true, value: null });
    expect(parseNumberInput("abc")).toEqual({ ok: false, error: "Not a number" });
  });

  it("distinguishes single value from tabular clipboard text", () => {
    expect(isTabularPaste("1.5")).toBe(false);
    expect(isTabularPaste("1.5\r\n")).toBe(false);
    expect(isTabularPaste("1.5\t0.2")).toBe(true);
    expect(isTabularPaste("1.5\n2.5")).toBe(true);
    expect(isTabularPaste("1.5\r\n2.5\r\n")).toBe(true);
  });
});

describe("data sheet paste preview and apply", () => {
  it("pastes 3x4 at an offset cell (row 1, col 1) with trailing newline and CRLF", () => {
    const loads = [
      makeLoad("l1", 0.1, 0.01, 1),
      makeLoad("l2", 0.2, 0.02, 1),
      makeLoad("l3", 0.3, 0.03, 1),
      makeLoad("l4", 0.4, 0.04, 1),
    ];
    const grid = makeGrid(loads);
    const cols = [nameDef, pMwDef, qMvarDef, scalingDef, phasesDef];
    const text = "1,234.5\t0.5\t2\tSingle A\r\n2.5\t0.6\t3\tbc\r\n3.5\t0.7\t4\tThree-phase\r\n";

    const preview = buildPastePreview(grid, "load", text, loads, cols, 1, 1);
    expect(preview.skippedHeader).toBe(false);
    expect(preview.badCount).toBe(0);
    expect(preview.extraRows).toBe(0);
    expect(preview.rows).toHaveLength(3);
    expect(preview.rows[0].rowIndex).toBe(1);
    expect(preview.rows[0].rowName).toBe("Load l2");
    expect(preview.rows[0].cells.map((c) => c.key)).toEqual(["p_mw", "q_mvar", "scaling", "phases"]);

    const next = applyPastePreview(grid, "load", preview, false);
    const updated = next.loads! as Load[];
    // Row 0 untouched
    expect(updated[0].p_mw).toBe(0.1);
    // Rows 1..3 updated
    expect(updated[1].p_mw).toBeCloseTo(1234.5);
    expect(updated[1]).toMatchObject({ q_mvar: 0.5, scaling: 2, phases: "a" });
    expect(updated[2].p_mw).toBeCloseTo(2.5);
    expect(updated[2].q_mvar).toBeCloseTo(0.6);
    expect(updated[2]).toMatchObject({ scaling: 3, phases: "bc" });
    expect(updated[3].p_mw).toBeCloseTo(3.5);
    expect(updated[3]).toMatchObject({ scaling: 4 });
    expect(updated[3].q_mvar).toBeCloseTo(0.7);
  });

  it("includes the Name column when focused at col 0", () => {
    const loads = [makeLoad("l1", 0.1, 0.01, 1), makeLoad("l2", 0.2, 0.02, 1)];
    const grid = makeGrid(loads);
    const cols = [nameDef, pMwDef];
    const preview = buildPastePreview(grid, "load", "Pump A\t1.1\nPump B\t2.2\n", loads, cols, 0, 0);
    expect(preview.badCount).toBe(0);
    const next = applyPastePreview(grid, "load", preview, false);
    expect(next.loads![0].name).toBe("Pump A");
    expect(next.loads![0].p_mw).toBeCloseTo(1.1);
    expect(next.loads![1].name).toBe("Pump B");
    expect(next.loads![1].p_mw).toBeCloseTo(2.2);
  });

  it("skips a first line only when at least half of non-empty cells match headers", () => {
    const loads = [makeLoad("l1", 0.1, 0.01, 1), makeLoad("l2", 0.2, 0.02, 1)];
    const grid = makeGrid(loads);
    const cols = [nameDef, pMwDef, qMvarDef];

    const withHeader = buildPastePreview(
      grid,
      "load",
      "Active, MW\tReactive, Mvar\n0.5\t0.1\n",
      loads,
      cols,
      0,
      1,
    );
    expect(withHeader.skippedHeader).toBe(true);
    expect(withHeader.rows).toHaveLength(1);
    expect(withHeader.rows[0].cells[0].newDisplay).toBe("0.5");

    const withoutHeader = buildPastePreview(
      grid,
      "load",
      "0.5\t0.1\n0.8\t0.2\n",
      loads,
      cols,
      0,
      1,
    );
    expect(withoutHeader.skippedHeader).toBe(false);
    expect(withoutHeader.rows).toHaveLength(2);
  });

  it("parses flags (Yes/No/true/false/1/0), choices (id/label), and buses (id/name)", () => {
    const loads = [
      makeLoad("l1", 0.1, 0.01, 1),
      makeLoad("l2", 0.2, 0.02, 1),
      makeLoad("l3", 0.3, 0.03, 1),
    ];
    const switches: Switch[] = [
      { id: "sw-1", name: "CB-1", kind: "CB", bus: "bus-01", element_type: "line", element: "line-1", closed: true } as Switch,
      { id: "sw-2", name: "CB-2", kind: "CB", bus: "bus-01", element_type: "line", element: "line-1", closed: false } as Switch,
    ];
    const grid = makeGrid(loads, { switches });

    // Bus by name and by id, choice by label and by id
    const loadPreview = buildPastePreview(
      grid,
      "load",
      "MCC Bus\tSingle B\nbus-02\tCA\n",
      loads,
      [busDef, phasesDef],
      0,
      0,
    );
    expect(loadPreview.badCount).toBe(0);
    const afterLoad = applyPastePreview(grid, "load", loadPreview, false);
    expect(afterLoad.loads![0].bus).toBe("bus-02");
    expect(afterLoad.loads![0].phases).toBe("b");
    expect(afterLoad.loads![1].bus).toBe("bus-02");
    expect(afterLoad.loads![1].phases).toBe("ca");

    // Flags case-insensitive + unknown flag error
    const closedDef = SWITCH_FIELDS.find((d) => d.key === "closed")!;
    const swPreview = buildPastePreview(grid, "switch", "no\nYES\n", switches, [closedDef], 0, 0);
    expect(swPreview.badCount).toBe(0);
    const afterSw = applyPastePreview(grid, "switch", swPreview, false);
    expect(afterSw.switches![0].closed).toBe(false);
    expect(afterSw.switches![1].closed).toBe(true);

    const badFlag = buildPastePreview(grid, "load", "maybe\n0\n", loads, [inServiceDef], 0, 0);
    expect(badFlag.badCount).toBe(1);
    expect(badFlag.rows[0].cells[0].error).toBeDefined();
  });

  it("reports ambiguous numbers and errors on empty required fields", () => {
    const loads = [makeLoad("l1", 0.1, 0.01, 1), makeLoad("l2", 0.2, 0.02, 1)];
    const grid = makeGrid(loads);
    const preview = buildPastePreview(grid, "load", "1,234\n\n", loads, [pMwDef], 0, 0);
    expect(preview.badCount).toBe(2);
    expect(preview.rows[0].cells[0].error).toBe(AMBIGUOUS_NUMBER_ERROR);
    expect(preview.rows[1].cells[0].error).toBeDefined();
  });

  it("treats unchanged cells as non-errors and continues the rest of the row", () => {
    const loads = [makeLoad("l1", 0.5, 0.01, 1)];
    const grid = makeGrid(loads);
    const preview = buildPastePreview(grid, "load", "0.5\t0.25\n", loads, [pMwDef, qMvarDef], 0, 0);
    expect(preview.badCount).toBe(0);
    expect(preview.rows[0].cells[0].unchanged).toBe(true);
    expect(preview.rows[0].cells[1].unchanged).toBe(false);
    const next = applyPastePreview(grid, "load", preview, false);
    expect(next.loads![0].q_mvar).toBe(0.25);
  });

  it("blocks apply when one cell is bad unless skipBad is true", () => {
    const loads = [makeLoad("l1", 0.1, 0.01, 1), makeLoad("l2", 0.2, 0.02, 1)];
    const grid = makeGrid(loads);
    const preview = buildPastePreview(grid, "load", "n/a\n0.9\n", loads, [pMwDef], 0, 0);
    expect(preview.badCount).toBe(1);

    expect(applyPastePreview(grid, "load", preview, false)).toBe(grid);

    const skipped = applyPastePreview(grid, "load", preview, true);
    expect(skipped.loads![0].p_mw).toBe(0.1);
    expect(skipped.loads![1].p_mw).toBeCloseTo(0.9);
  });

  it("reports extra rows beyond the table and catches updateProperty refusals in preview", () => {
    const transformers: Transformer2W[] = [
      {
        id: "tr-1",
        name: "TR-1",
        hv_bus: "bus-01",
        lv_bus: "bus-02",
        sn_mva: 1,
        vn_hv_kv: 11,
        vn_lv_kv: 0.4,
        vk_percent: 6,
        vkr_percent: 1,
        tap_min: -2,
        tap_max: 2,
        tap_neutral: 0,
        tap_pos: 0,
        parallel: 1,
        in_service: true,
      } as Transformer2W,
    ];
    const grid = makeGrid([], { transformers });
    const tapPosDef = TRANSFORMER_FIELDS.find((d) => d.key === "tap_pos")!;
    const preview = buildPastePreview(grid, "transformer", "9\n1\n2\n", transformers, [tapPosDef], 0, 0);
    expect(preview.extraRows).toBe(2);
    expect(preview.badCount).toBe(1);
    expect(preview.rows[0].cells[0].error).toContain("Conflicts");
  });
});
