import { describe, expect, it } from "vitest";
import { STUDY_ACTIONS } from "../model/studies";
import { CATALOGUED } from "./StudyCatalogue";

describe("All studies", () => {
  it("lists every study the app can run, once", () => {
    const listed = [...CATALOGUED];
    expect(new Set(listed).size).toBe(listed.length);
    expect(STUDY_ACTIONS.map((study) => study.id).filter((id) => !listed.includes(id))).toEqual([]);
  });
});
