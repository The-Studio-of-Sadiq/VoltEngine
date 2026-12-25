import { describe, expect, it } from "vitest";
import { errorDetail } from "./helpers";

describe("errorDetail", () => {
  it("shows the engine's reasons as plain text", () => {
    expect(errorDetail({ detail: "No supply." }, "x")).toBe("No supply.");
    expect(errorDetail({ detail: { errors: ["Fault level missing: g1.", "Add a source."] } }, "x")).toBe("Fault level missing: g1. Add a source.");
    expect(errorDetail({ detail: { errors: [{ msg: "Unknown format" }] } }, "x")).toBe("Unknown format");
    expect(errorDetail({ detail: [{ loc: ["body", "t_end_s"], msg: "must be above 0" }] }, "x")).toBe("t_end_s: must be above 0");
    expect(errorDetail({ detail: { code: 5 } }, "x")).toBe('{"code":5}');
    expect(errorDetail(null, "HTTP 500")).toBe("HTTP 500");
  });
});
