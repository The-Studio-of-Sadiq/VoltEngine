import { describe, expect, it } from "vitest";
import sample from "../../../../examples/factory_substation.volt.json";
import type { Grid } from "./flow";
import { checkPair, gradeRelays, relayTime, relaysFromBreakers } from "./coordination";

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

  it("builds devices from breakers and pairs them source to load", () => {
    const made = relaysFromBreakers(grid);
    expect(made.relays?.map((relay) => [relay.name, relay.bus])).toEqual([["ACB 1600A", "bus-04kv"], ["MCCB 630A", "bus-mcc"]]);
    expect(made.coordination_pairs).toHaveLength(1);
    expect(made.coordination_pairs?.[0]).toMatchObject({ upstream_relay: "relay-1", downstream_relay: "relay-2" });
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
