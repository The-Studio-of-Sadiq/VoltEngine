import { describe, expect, it } from "vitest";
import { BUS_FIELDS } from "./fields";
import { checkBus, readBusField } from "./bus";
import type { Bus, Motor, Shunt, Transformer2W } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-11", vn_kv: 11 },
  { id: "bus-04", vn_kv: 0.4 },
];

const makeBus = (overrides: Partial<Bus> = {}): Bus => ({
  id: "bus-04",
  name: "0.4 kV Main Busbar",
  vn_kv: 0.4,
  kind: "busbar",
  zone: "Main",
  in_service: true,
  ...overrides,
});

const makeTransformer = (vn_lv_kv: number): Transformer2W =>
  ({
    id: "tr-1",
    name: "TR-1",
    hv_bus: "bus-11",
    lv_bus: "bus-04",
    sn_mva: 1,
    vn_hv_kv: 11,
    vn_lv_kv,
  }) as unknown as Transformer2W;

const makeMotor = (vn_kv: number): Motor =>
  ({ id: "m1", name: "M-100", bus: "bus-04", vn_kv }) as unknown as Motor;

const makeShunt = (vn_kv: number): Shunt =>
  ({ id: "sh1", name: "Cap-1", bus: "bus-04", vn_kv }) as unknown as Shunt;

describe("bus checks", () => {
  it("accepts a busbar with matching equipment", () => {
    const grid = {
      buses,
      transformers: [makeTransformer(0.4)],
      motors: [makeMotor(0.4)],
      shunts: [makeShunt(0.4)],
    };
    const { errors, warnings } = checkBus(makeBus(), buses, grid);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("warns when a transformer winding voltage differs", () => {
    const { warnings } = checkBus(makeBus(), buses, {
      buses,
      transformers: [makeTransformer(0.415)],
    });
    expect(warnings).toContain(
      "TR-1 LV rating 0.415 kV differs from this busbar's 0.4 kV.",
    );
  });

  it("warns when a motor or shunt rated voltage differs", () => {
    const { warnings } = checkBus(makeBus(), buses, {
      buses,
      motors: [makeMotor(0.41)],
      shunts: [makeShunt(0.41)],
    });
    expect(warnings).toContain("M-100 motor rating 0.41 kV differs from this busbar's 0.4 kV.");
    expect(warnings).toContain("Cap-1 shunt rating 0.41 kV differs from this busbar's 0.4 kV.");
  });

  it("checks the draft voltage, not the saved bus", () => {
    const { warnings } = checkBus(makeBus({ vn_kv: 0.415 }), buses, {
      buses,
      transformers: [makeTransformer(0.415)],
    });
    expect(warnings).toEqual([]);
  });

  it("rejects zero nominal voltage", () => {
    expect(checkBus(makeBus({ vn_kv: 0 }), buses, { buses }).errors.vn_kv).toBeDefined();
  });

  it("reads fallbacks", () => {
    expect(readBusField({ kind: null }, BUS_FIELDS.find((def) => def.key === "kind")!)).toBe("busbar");
    expect(readBusField({ zone: null }, BUS_FIELDS.find((def) => def.key === "zone")!)).toBeNull();
  });
});