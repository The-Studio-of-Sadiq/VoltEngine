import { describe, expect, it } from "vitest";
import sample from "../../../../examples/factory_substation.volt.json";
import type { Grid } from "../model/flow";
import { addDcBus, addDcItem, deleteDcItem, parseOptionalNumber, patchDcItem, withDcSchema } from "./dcEarthingData";

const base = sample as Grid;
describe("DC and earthing data helpers", () => {
  it("treats blank optional numeric input as undefined", () => {
    expect(parseOptionalNumber("")).toBeUndefined();
    expect(parseOptionalNumber("  ")).toBeUndefined();
    expect(parseOptionalNumber("12.5")).toBe(12.5);
    expect(parseOptionalNumber("NaN")).toBeUndefined();
  });
  it("removes optional properties when an empty value is patched", () => {
    const grid = addDcItem({ ...base, dc_buses: [{ id: "dc-x", vn_v: 110 }], batteries: [{ id: "battery-x", dc_bus: "dc-x", chemistry: "lead_acid_vla", cells: 55, capacity_ah: 200, v_cell_float: 2.23, v_cell_end: 1.75, internal_r_mohm: 1 }] }, "batteries");
    const battery = grid.batteries!.find((item) => item.id === "battery-x")!;
    expect(patchDcItem(grid, "batteries", battery.id, { internal_r_mohm: undefined }).batteries!.find((item) => item.id === battery.id)).not.toHaveProperty("internal_r_mohm");
  });
  it("promotes legacy schema versions when adding v1.1 data", () => {
    expect(withDcSchema({ ...base, schema_version: "1.0" }).schema_version).toBe("1.1");
    expect(withDcSchema({ ...base, schema_version: "1.1" }).schema_version).toBe("1.1");
  });
  it("creates a unique 110 V DC bus and updates/deletes it immutably", () => {
    const legacy = { ...base, schema_version: "1.0" as const, dc_buses: [] };
    const added = addDcBus(legacy);
    expect(added.schema_version).toBe("1.1");
    expect(added.dc_buses?.[0]).toMatchObject({ vn_v: 110 });
    const id = added.dc_buses![0].id;
    const patched = patchDcItem(added, "dc_buses", id, { vn_v: 48 });
    expect(patched.dc_buses?.[0].vn_v).toBe(48);
    expect(deleteDcItem(patched, "dc_buses", id).dc_buses).toEqual([]);
  });
  it("creates a DC bus before dependent additions and initializes v1.1 fields", () => {
    const emptyDc = { ...base, schema_version: "1.0" as const, dc_buses: [], batteries: [], chargers: [], dc_loads: [], dc_lines: [], earthing_grids: [] };
    const withBattery = addDcItem(emptyDc, "batteries");
    expect(withBattery.dc_buses).toHaveLength(1);
    expect(withBattery.batteries?.[0]).toMatchObject({ chemistry: "lead_acid_vla", cells: 55, capacity_ah: 200, capacity_rate_h: 8, v_cell_float: 2.23, v_cell_end: 1.75 });
    expect(withBattery.schema_version).toBe("1.1");
    expect(addDcItem(withBattery, "batteries").batteries).toHaveLength(2);
  });
});
