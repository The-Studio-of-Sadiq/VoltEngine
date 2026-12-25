import { describe, expect, it } from "vitest";
import sample from "../../../../examples/factory_substation.volt.json";
import type { Grid } from "./flow";
import { checkPair, circuitsAtBusGroup, gradeRelays, relayTime, relaysFromBreakers } from "./coordination";

const grid = sample as Grid;
// Fault currents from POST /checks/tcc for this example.
const currents = { "bus-04kv": 27012.94629541533, "bus-mcc": 18962.948330958345 };

describe("coordination maths", () => {
  it("matches the solver's operating times (POST /checks/tcc)", () => {
    expect(relayTime({ id: "r1", bus: "bus-mcc", pickup_a: 630, tms: 0.1 }, currents["bus-mcc"])).toBeCloseTo(0.198688, 5);
    expect(relayTime({ id: "r2", bus: "bus-04kv", pickup_a: 1600, tms: 0.2 }, currents["bus-04kv"])).toBeCloseTo(0.481477, 5);
    expect(relayTime({ id: "r2", bus: "bus-04kv", pickup_a: 1600, tms: 0.2 }, currents["bus-mcc"])).toBeCloseTo(0.552348, 5);
  });

  it("does not trip at or below pickup", () => {
    expect(relayTime({ id: "r", bus: "b", pickup_a: 100, tms: 1 }, 100)).toBeNull();
  });

  it("builds devices from breakers with element and pairs them source to load", () => {
    const made = relaysFromBreakers(grid);
    expect(made.relays?.map((relay) => [relay.name, relay.bus, relay.element])).toEqual([
      ["ACB 1600A", "bus-04kv", "tr-1"],
      ["MCCB 630A", "bus-mcc", "cbl-mcc"],
    ]);
    expect(made.coordination_pairs).toHaveLength(1);
    expect(made.coordination_pairs?.[0]).toMatchObject({ upstream_relay: "relay-1", downstream_relay: "relay-2" });
  });

  it("sets element on bus-switch breakers only when one circuit or supply hangs on the bay side", () => {
    const bayGrid = {
      id: "bay-test",
      buses: [
        { id: "bar1", vn_kv: 11 },
        { id: "bar2", vn_kv: 11 },
        { id: "bay1", vn_kv: 11, kind: "node" },
        { id: "j1", vn_kv: 11, kind: "node" },
        { id: "j2", vn_kv: 11, kind: "node" },
        { id: "bay2", vn_kv: 11, kind: "node" },
        { id: "bay3", vn_kv: 11, kind: "node" },
        { id: "bay4", vn_kv: 11, kind: "node" },
        { id: "far", vn_kv: 11 },
      ],
      external_grids: [{ id: "eg1", bus: "bar1" }],
      lines: [
        { id: "l1", from_bus: "bay1", to_bus: "far", length_km: 1 },
        { id: "l2", from_bus: "bay2", to_bus: "far", length_km: 1 },
        { id: "l3a", from_bus: "bay3", to_bus: "far", length_km: 1 },
        { id: "l3b", from_bus: "bay3", to_bus: "far", length_km: 1 },
        { id: "l4", from_bus: "bay4", to_bus: "far", length_km: 1 },
      ],
      switches: [
        // Direct bay CB with 1 line -> element = l1
        { id: "cb1", kind: "CB", bus: "bar1", element_type: "bus", element: "bay1", rated_current_a: 400 },
        // Bay CB through disconnector DS -> element = l2
        { id: "ds2a", kind: "DS", bus: "bar1", element_type: "bus", element: "j1", closed: true },
        { id: "cb2", kind: "CB", bus: "j1", element_type: "bus", element: "j2", rated_current_a: 400 },
        { id: "ds2b", kind: "DS", bus: "j2", element_type: "bus", element: "bay2", closed: true },
        // Bay CB with 2 lines on bay3 -> element omitted
        { id: "cb3", kind: "CB", bus: "bar1", element_type: "bus", element: "bay3", rated_current_a: 400 },
        // Coupler between bar1 and bar2 (bar2 also has cb4) -> element omitted
        { id: "cpl", kind: "CB", bus: "bar1", element_type: "bus", element: "bar2", rated_current_a: 800 },
        { id: "cb4", kind: "CB", bus: "bar2", element_type: "bus", element: "bay4", rated_current_a: 400 },
      ],
    } as unknown as Grid;

    const made = relaysFromBreakers(bayGrid);
    const byName = new Map(made.relays?.map((r) => [r.name, r]));
    expect(byName.get("cb1")?.element).toBe("l1");
    expect(byName.get("cb2")?.element).toBe("l2");
    expect(byName.get("cb3")?.element).toBeUndefined();
    expect(byName.get("cpl")?.element).toBeUndefined();
    expect(byName.get("cb4")?.element).toBe("l4");

    // Closed bus switches join bar1, bay1, j1, j2, bay2, bay3, bar2, bay4 into one group
    const groupCircuits = circuitsAtBusGroup(bayGrid, "bar1").map((c) => c.id);
    expect(groupCircuits).toEqual(["l1", "l2", "l3a", "l3b", "l4", "eg1"]);
  });

  it("does not assign a bus-coupler relay to a transformer circuit", () => {
    const couplerGrid = {
      id: "coupler",
      buses: [
        { id: "a", vn_kv: 33 },
        { id: "b", vn_kv: 33 },
      ],
      transformers: [{ id: "t2", hv_bus: "source", lv_bus: "b" }],
      external_grids: [{ id: "source", bus: "a" }],
      switches: [
        { id: "cpl", kind: "CB", bus: "a", element_type: "bus", element: "b", rated_current_a: 400 },
      ],
    } as unknown as Grid;
    const made = relaysFromBreakers(couplerGrid);
    expect(made.relays?.find((relay) => relay.name === "cpl")?.element).toBeUndefined();
  });

  it("uses the transformer circuit for incomer breakers drawn from either direction", () => {
    const makeGrid = (bayToMain: boolean) => ({
      id: "incomer",
      buses: [
        { id: "bay", vn_kv: 11, kind: "node" },
        { id: "main", vn_kv: 11 },
        { id: "far", vn_kv: 11 },
      ],
      transformers: [{ id: "tx", hv_bus: "source", lv_bus: "bay" }],
      external_grids: [{ id: "source", bus: "source" }],
      lines: [{ id: "fd", from_bus: "main", to_bus: "far", length_km: 1 }],
      switches: [
        bayToMain
          ? { id: "cb", kind: "CB", bus: "bay", element_type: "bus", element: "main", rated_current_a: 1200 }
          : { id: "cb", kind: "CB", bus: "main", element_type: "bus", element: "bay", rated_current_a: 1200 },
        { id: "fd-cb", kind: "CB", bus: "main", element_type: "line", element: "fd", rated_current_a: 400 },
      ],
    } as unknown as Grid);
    for (const bayToMain of [true, false]) {
      const made = relaysFromBreakers(makeGrid(bayToMain));
      expect(made.relays?.find((relay) => relay.name === "cb")?.element).toBe("tx");
      expect(made.relays?.find((relay) => relay.name === "cb")?.bus).toBe(bayToMain ? "main" : "bay");
      expect(made.coordination_pairs).toHaveLength(bayToMain ? 1 : 0);
    }
  });

  it("finds settings that give every pair its margin", () => {
    const made = relaysFromBreakers(grid);
    expect(checkPair(made, made.coordination_pairs![0], currents)?.ok).toBe(false);
    const graded = gradeRelays(made, currents);
    expect(graded.ok).toBe(true);
    const check = checkPair(graded.grid, graded.grid.coordination_pairs![0], currents)!;
    expect(check.margin!).toBeGreaterThanOrEqual(0.3);
    expect(check.margin!).toBeLessThan(0.34);
  });
});
