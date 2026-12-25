import { describe, expect, it } from "vitest";
import { bomSchedule, scheduleEquipment } from "./bomSchedule";
import type { Grid } from "./flow";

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

  it("excludes connection points and separates breakers, disconnectors, and other switches", () => {
    const grid: Grid = {
      id: "test",
      name: "Test",
      schema_version: "1.2",
      frequency_hz: 50,
      buses: [
        { id: "bar", name: "Bar", kind: "busbar", vn_kv: 11 },
        { id: "joint", name: "Joint", kind: "node", vn_kv: 11 },
      ],
      switches: [
        { id: "cb", name: "CB", kind: "CB", bus: "bar", element_type: "bus", element: "joint" },
        { id: "ds", name: "DS", kind: "DS", bus: "bar", element_type: "bus", element: "joint" },
        { id: "fuse", name: "Fuse", kind: "FUSE", bus: "bar", element_type: "line", element: "line-1" },
      ],
    };
    const entries = scheduleEquipment(grid, [
      on("bar", "bus"),
      on("joint", "bus"),
      on("cb", "switch"),
      on("ds", "switch"),
      on("fuse", "switch"),
    ]);
    expect(entries.map(({ kind, label }) => [kind, label])).toEqual([
      ["bus", "Busbar"],
      ["breaker", "Circuit breaker"],
      ["disconnector", "Disconnector"],
      ["other-switch", "Other switch"],
    ]);
    expect(bomSchedule(entries, [], "11 kV").map(({ label, quantity }) => [label, quantity])).toEqual([
      ["Busbar", "1"],
      ["Circuit breaker", "1"],
      ["Disconnector", "1"],
      ["Other switch", "1"],
    ]);
  });
});
