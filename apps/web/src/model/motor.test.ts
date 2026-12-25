import { describe, expect, it } from "vitest";
import { checkMotor, motorCalculated, readMotorField } from "./motor";
import { MOTOR_FIELDS } from "./fields";
import type { Bus, Motor } from "./voltgrid";

const buses: Bus[] = [
  { id: "bus-11", vn_kv: 11 },
  { id: "bus-04", vn_kv: 0.4 },
];

const makeMotor = (overrides: Partial<Motor> = {}): Motor => ({
  id: "m1",
  name: "Motor",
  bus: "bus-11",
  kind: "induction",
  pn_mech_mw: 0.1,
  vn_kv: 11,
  cos_phi: 0.85,
  efficiency_percent: 95,
  loading_percent: 100,
  poles: 4,
  lrc_pu: 6,
  rx: 0.1,
  in_service: true,
  ...overrides,
});

describe("motor checks", () => {
  it("accepts a complete induction motor", () => {
    const { errors, warnings } = checkMotor(makeMotor(), buses);
    expect(errors).toEqual({});
    expect(warnings).toEqual([]);
  });

  it("warns when a synchronous motor has no xdss", () => {
    const { warnings } = checkMotor(makeMotor({ kind: "synchronous", xdss_pu: null }), buses);
    expect(warnings).toContain(
      "Synchronous motor has no X''d: the IEC maximum fault study will not run, and the ANSI study leaves the motor out.",
    );
  });

  it("rejects out-of-order synchronous reactances", () => {
    const { errors } = checkMotor(
      makeMotor({ kind: "synchronous", xdss_pu: 0.4, xdp_pu: 0.3, xd_pu: 1.5 }),
      buses,
    );
    expect(errors.xdss_pu).toBe("Subtransient reactance cannot exceed the transient reactance.");
    const ordered = checkMotor(
      makeMotor({ kind: "synchronous", xdss_pu: 0.2, xdp_pu: 0.4, xd_pu: 0.35 }),
      buses,
    );
    expect(ordered.errors.xdp_pu).toBe("Transient reactance cannot exceed the synchronous reactance.");
  });

  it("rejects poles below two", () => {
    expect(checkMotor(makeMotor({ poles: 1 }), buses).errors.poles).toBe("Must be at least 2.");
  });

  it("reads fallbacks", () => {
    expect(readMotorField({ cos_phi: null }, MOTOR_FIELDS.find((d) => d.key === "cos_phi")!)).toBe(0.85);
    expect(readMotorField({ in_service: null }, MOTOR_FIELDS.find((d) => d.key === "in_service")!)).toBe(true);
  });
});

describe("motor calculated values", () => {
  it("calculates rated/starting current and base impedance", () => {
    const calc = motorCalculated(makeMotor({ bus: "bus-04", vn_kv: 0.4 }), buses);
    const sMva = (0.1 * 1000 / 0.95 / 0.85) / 1000;
    expect(calc.sRatedMva).toBeCloseTo(sMva, 6);
    expect(calc.ratedA).toBeCloseTo((sMva * 1000) / (Math.sqrt(3) * 0.4), 1);
    expect(calc.startingA).toBeCloseTo(6 * (calc.ratedA as number), 1);
    expect(calc.baseOhm).toBeCloseTo((0.4 * 0.4) / sMva, 1);
    expect(calc.xdssOhm).toBeNull();
  });

  it("calculates synchronous reactances in ohms", () => {
    const calc = motorCalculated(
      makeMotor({ bus: "bus-04", vn_kv: 0.4, kind: "synchronous", xdss_pu: 0.2, xdp_pu: 0.3, xd_pu: 1.5 }),
      buses,
    );
    expect(calc.xdssOhm).toBeCloseTo(0.2 * (calc.baseOhm as number), 1);
    expect(calc.xdpOhm).toBeCloseTo(0.3 * (calc.baseOhm as number), 1);
    expect(calc.xdPohm).toBeCloseTo(1.5 * (calc.baseOhm as number), 1);
  });

  it("uses the connected busbar voltage when rated voltage is empty", () => {
    const calc = motorCalculated(makeMotor({ vn_kv: null, bus: "bus-04" }), buses);
    expect(calc.vnKv).toBe(0.4);
    expect(calc.ratedA).toBeCloseTo((calc.sRatedMva as number) * 1000 / (Math.sqrt(3) * 0.4), 1);
  });
});