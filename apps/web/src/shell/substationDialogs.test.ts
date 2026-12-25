import { describe, expect, it } from "vitest";
import { buildArrangement } from "../model/busbarTemplates";
import type { Grid } from "../model/flow";
import { busSelectionSummary, toggledWithPoints } from "./SubstationDialogs";

const board = buildArrangement({ schema_version: "1.2", id: "t", name: "T", buses: [] } as unknown as Grid,
  { kind: "double", name: "A", vnKv: 33, count: 4, disconnectors: true }).grid;
const [bar1, bar2] = board.buses!.filter((bus) => bus.kind === "busbar").map((bus) => bus.id);

describe("counting a selection", () => {
  it("names connection points as such, also when there is no busbar", () => {
    const ring = buildArrangement({ schema_version: "1.2", id: "r", name: "R", buses: [] } as unknown as Grid,
      { kind: "ring", name: "R", vnKv: 33, count: 4 }).grid;
    const ids = ring.buses!.map((bus) => bus.id);
    expect(busSelectionSummary(ring, ids)).toBe("4 connection points");
    expect(busSelectionSummary(ring, [])).toBe("0 busbars");
    expect(busSelectionSummary(board, [bar1])).toBe("1 busbar");
  });
});

describe("ticking busbars in the substation dialogs", () => {
  it("takes the connection points along and gives them back", () => {
    const one = toggledWithPoints(board, new Set(), bar1);
    expect(one.size).toBe(15);
    expect(toggledWithPoints(board, one, bar1).size).toBe(0);
  });

  it("keeps the points another ticked busbar still needs", () => {
    const both = toggledWithPoints(board, toggledWithPoints(board, new Set(), bar1), bar2);
    const left = toggledWithPoints(board, both, bar1);
    expect(left.has(bar1)).toBe(false);
    expect(left.size).toBe(15);
  });

  it("unticks a single connection point alone", () => {
    const one = toggledWithPoints(board, new Set(), bar1);
    const point = [...one].find((id) => id !== bar1)!;
    expect(toggledWithPoints(board, one, point).size).toBe(14);
  });
});
