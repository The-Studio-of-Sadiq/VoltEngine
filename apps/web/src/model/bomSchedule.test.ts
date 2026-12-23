import { describe, expect, it } from "vitest";
import { bomSchedule } from "./bomSchedule";

const item = (element_id: string, catalog_ref: string, quantity: number, total: number, unit = "each") => ({ element_id, catalog_ref, description: `Item ${catalog_ref}`, unit, quantity, material_total: total - 1, installation_total: 1, line_total: total });
const on = (id: string, kind: string) => ({ id, kind, label: kind.toUpperCase(), name: `Name ${id}` });

describe("bomSchedule", () => {
  it("adds up elements that share a catalogue item", () => {
    const rows = bomSchedule([on("a", "line"), on("b", "line"), on("c", "line")], [item("a", "x", 80, 10, "meter"), item("b", "x", 40.5, 5, "meter"), item("c", "y", 1, 7, "meter")], "");
    expect(rows.map((row) => [row.quantity, row.description, row.cost?.total])).toEqual([["120.5 m", "Item x", 15], ["1 m", "Item y", 7]]);
  });

  it("keeps equipment without a rate, apart from priced equipment of the same kind", () => {
    const rows = bomSchedule([on("s1", "switch"), on("s2", "switch"), on("b1", "bus"), on("b2", "bus")], [item("s1", "cb", 1, 9)], "11 kV, 400 V");
    expect(rows.map((row) => [row.label, row.quantity, row.description, row.cost?.total ?? null])).toEqual([["SWITCH", "1", "Item cb", 9], ["SWITCH", "1", "Name s2", null], ["BUS", "2", "11 kV, 400 V", null]]);
  });
});
