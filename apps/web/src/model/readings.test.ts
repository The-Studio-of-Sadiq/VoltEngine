import { describe, expect, it } from "vitest";
import { filterReadings, readingMatchesMode } from "./readings";

const readings = [
  { value: "1.02", unit: "pu", tone: "normal" },
  { value: "220", unit: "kV", tone: "normal" },
  { value: "12", unit: "degree", tone: "normal" },
  { value: "85", unit: "%", tone: "warning" },
  { value: "412", unit: "A", tone: "normal" },
  { value: "4.2", unit: "MW", tone: "normal" },
  { value: "1.8", unit: "Mvar", tone: "normal" },
];

describe("label filtering", () => {
  it("shows everything in auto and nothing in none", () => {
    expect(filterReadings(readings, "auto")).toHaveLength(readings.length);
    expect(filterReadings(readings, "none")).toHaveLength(0);
  });

  it("keeps only voltage values for the voltage set", () => {
    const kept = filterReadings(readings, "voltage");
    expect(kept.map((r) => r.unit)).toEqual(["pu", "kV"]);
  });

  it("keeps only loading percentages", () => {
    expect(filterReadings(readings, "loading").map((r) => r.unit)).toEqual(["%"]);
  });

  it("keeps only currents", () => {
    expect(filterReadings(readings, "current").map((r) => r.unit)).toEqual(["A"]);
  });

  it("keeps only power (losses) readings", () => {
    expect(filterReadings(readings, "losses").map((r) => r.unit)).toEqual(["MW", "Mvar"]);
  });

  it("preserves the original order when filtering", () => {
    expect(filterReadings(readings, "current").map((r) => r.value)).toEqual(["412"]);
  });

  it("matches modes by unit", () => {
    expect(readingMatchesMode("%", "loading")).toBe(true);
    expect(readingMatchesMode("%", "voltage")).toBe(false);
    expect(readingMatchesMode("Mvar", "losses")).toBe(true);
    expect(readingMatchesMode("Mvar", "loading")).toBe(false);
  });
});
