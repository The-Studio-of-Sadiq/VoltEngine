import { describe, expect, it } from "vitest";
import sample from "../../../../examples/factory_substation.volt.json";
import type { Grid } from "./flow";
import { checkPair, circuitsAtBusGroup, coordinationKey, gradeRelays, relayTime, relayVoltageScale, relaysFromBreakers, type TccCurrents } from "./coordination";

const grid = sample as Grid;
// Fault currents from POST /checks/tcc for this example.
const currents = { "bus-04kv": 27012.94629541533, "bus-mcc": 18962.948330958345 };
const factoryPairs: TccCurrents["pairs"] = {
  "pair-1": { upstream: 18780.564727122633, downstream: 9390.282363561315, messages: [] },
};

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
    expect(checkPair(made, made.coordination_pairs![0], factoryPairs)?.ok).toBe(false);
    const graded = gradeRelays(made, factoryPairs);
    expect(graded.ok).toBe(true);
    const check = checkPair(graded.grid, graded.grid.coordination_pairs![0], factoryPairs)!;
    expect(check.margin!).toBeGreaterThanOrEqual(0.3);
    expect(check.margin!).toBeLessThan(0.34);
  });

  it("checks transformer pairs at 33/11 kV with per-relay currents", () => {
    const txGrid = {
      id: "tx-pair",
      buses: [{ id: "hv", vn_kv: 33 }, { id: "lv", vn_kv: 11 }],
      relays: [
        { id: "r-hv", bus: "hv", element: "tx1", pickup_a: 200, tms: 0.3, curve: "iec_standard_inverse" },
        { id: "r-lv", bus: "lv", element: "fd1", pickup_a: 400, tms: 0.1, curve: "iec_standard_inverse" },
      ],
      coordination_pairs: [{ id: "p1", upstream_relay: "r-hv", downstream_relay: "r-lv", required_cti_s: 0.3 }],
    } as unknown as Grid;
    const pairCurrents: TccCurrents["pairs"] = {
      p1: { upstream: 2000, downstream: 6000, messages: [] },
    };
    const check = checkPair(txGrid, txGrid.coordination_pairs![0], pairCurrents)!;
    expect(check.known).toBe(true);
    expect(check.upstreamCurrent).toBe(2000);
    expect(check.downstreamCurrent).toBe(6000);
    expect(check.upstreamTime).toBeCloseTo(relayTime(txGrid.relays![0], 2000)!, 6);
    expect(check.downstreamTime).toBeCloseTo(relayTime(txGrid.relays![1], 6000)!, 6);
    expect(check.margin).toBeCloseTo(check.upstreamTime! - check.downstreamTime!, 6);
    expect(check.ok).toBe(true);
  });

  it("uses halved upstream current for parallel supplies", () => {
    const parGrid = {
      id: "par",
      buses: [{ id: "b1", vn_kv: 11 }, { id: "b2", vn_kv: 11 }],
      relays: [
        { id: "r-sup", bus: "b1", element: "tx1", pickup_a: 400, tms: 0.25 },
        { id: "r-fd", bus: "b2", element: "fd1", pickup_a: 400, tms: 0.1 },
      ],
      coordination_pairs: [{ id: "p1", upstream_relay: "r-sup", downstream_relay: "r-fd", required_cti_s: 0.3 }],
    } as unknown as Grid;
    const pairCurrents: TccCurrents["pairs"] = {
      p1: { upstream: 5000, downstream: 10000, messages: ["Upstream carries half of the fault."] },
    };
    const check = checkPair(parGrid, parGrid.coordination_pairs![0], pairCurrents)!;
    expect(check.known).toBe(true);
    expect(check.upstreamTime).toBeCloseTo(relayTime(parGrid.relays![0], 5000)!, 6);
    expect(check.downstreamTime).toBeCloseTo(relayTime(parGrid.relays![1], 10000)!, 6);
    expect(check.messages).toEqual(["Upstream carries half of the fault."]);
  });

  it("treats 0 A upstream as known and never ok, and missing pairs as not known", () => {
    const g = {
      id: "zero",
      buses: [{ id: "b1", vn_kv: 11 }],
      relays: [
        { id: "r1", bus: "b1", pickup_a: 200, tms: 0.2 },
        { id: "r2", bus: "b1", pickup_a: 100, tms: 0.1 },
      ],
      coordination_pairs: [{ id: "p1", upstream_relay: "r1", downstream_relay: "r2", required_cti_s: 0.3 }],
    } as unknown as Grid;
    const zeroCheck = checkPair(g, g.coordination_pairs![0], { p1: { upstream: 0, downstream: 5000, messages: [] } })!;
    expect(zeroCheck.known).toBe(true);
    expect(zeroCheck.upstreamCurrent).toBe(0);
    expect(zeroCheck.upstreamTime).toBeNull();
    expect(zeroCheck.margin).toBeNull();
    expect(zeroCheck.ok).toBe(false);

    const missingCheck = checkPair(g, g.coordination_pairs![0], {})!;
    expect(missingCheck.known).toBe(false);
    expect(missingCheck.upstreamCurrent).toBeNull();
    expect(missingCheck.downstreamCurrent).toBeNull();
    expect(missingCheck.ok).toBe(false);

    const partialCheck = checkPair(g, g.coordination_pairs![0], { p1: { upstream: null, downstream: 5000, messages: [] } })!;
    expect(partialCheck.known).toBe(false);
    expect(partialCheck.ok).toBe(false);
  });

  it("coordinationKey changes with element, bus or pair but not relay settings", () => {
    const base = {
      id: "k",
      buses: [{ id: "b1", vn_kv: 11 }, { id: "b2", vn_kv: 11 }],
      relays: [
        { id: "r1", bus: "b1", element: "l1", pickup_a: 200, tms: 0.2, curve: "iec_standard_inverse" },
        { id: "r2", bus: "b2", element: "l2", pickup_a: 100, tms: 0.1, curve: "iec_standard_inverse" },
      ],
      coordination_pairs: [{ id: "p1", upstream_relay: "r1", downstream_relay: "r2", required_cti_s: 0.3 }],
    } as unknown as Grid;
    const k0 = coordinationKey(base);
    const settingsChanged = {
      ...base,
      relays: [
        { ...base.relays![0], pickup_a: 350, tms: 0.45, curve: "iec_very_inverse" },
        { ...base.relays![1], pickup_a: 150, tms: 0.15 },
      ],
    } as unknown as Grid;
    expect(coordinationKey(settingsChanged)).toBe(k0);

    const elementChanged = { ...base, relays: [{ ...base.relays![0], element: "l3" }, base.relays![1]] } as unknown as Grid;
    expect(coordinationKey(elementChanged)).not.toBe(k0);

    const busChanged = { ...base, relays: [{ ...base.relays![0], bus: "b2" }, base.relays![1]] } as unknown as Grid;
    expect(coordinationKey(busChanged)).not.toBe(k0);

    const pairChanged = { ...base, coordination_pairs: [{ id: "p1", upstream_relay: "r2", downstream_relay: "r1", required_cti_s: 0.3 }] } as unknown as Grid;
    expect(coordinationKey(pairChanged)).not.toBe(k0);
  });

  it("computes common voltage base and scaling factors for relays", () => {
    const g = {
      id: "scale",
      buses: [{ id: "hv", vn_kv: 33 }, { id: "mv", vn_kv: 11 }],
      relays: [
        { id: "r-hv", bus: "hv" },
        { id: "r-mv", bus: "mv" },
        { id: "r-missing", bus: "missing" },
      ],
    } as unknown as Grid;
    const mixed = relayVoltageScale(g, g.relays!);
    expect(mixed.baseKv).toBe(11);
    expect(mixed.mixed).toBe(true);
    expect(mixed.factor(g.relays![0])).toBeCloseTo(3, 6);
    expect(mixed.factor(g.relays![1])).toBeCloseTo(1, 6);
    expect(mixed.factor(g.relays![2])).toBe(1);

    const single = relayVoltageScale(g, [g.relays![1]]);
    expect(single.baseKv).toBe(11);
    expect(single.mixed).toBe(false);
    expect(single.factor(g.relays![1])).toBe(1);
  });

  it("grades relays when upstream and downstream currents differ", () => {
    const txGrid = {
      id: "grade-diff",
      buses: [{ id: "hv", vn_kv: 33 }, { id: "lv", vn_kv: 11 }],
      relays: [
        { id: "r-hv", bus: "hv", pickup_a: 200, tms: 0.1, curve: "iec_standard_inverse" },
        { id: "r-lv", bus: "lv", pickup_a: 400, tms: 0.1, curve: "iec_standard_inverse" },
      ],
      coordination_pairs: [{ id: "p1", upstream_relay: "r-hv", downstream_relay: "r-lv", required_cti_s: 0.3 }],
    } as unknown as Grid;
    const pairCurrents: TccCurrents["pairs"] = {
      p1: { upstream: 2000, downstream: 6000, messages: [] },
    };
    expect(checkPair(txGrid, txGrid.coordination_pairs![0], pairCurrents)?.ok).toBe(false);
    const graded = gradeRelays(txGrid, pairCurrents);
    expect(graded.ok).toBe(true);
    const check = checkPair(graded.grid, graded.grid.coordination_pairs![0], pairCurrents)!;
    expect(check.margin!).toBeGreaterThanOrEqual(0.3);
  });
});
