import { readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it } from "vitest";
import type { Grid } from "./flow";
import { dicts, LANGUAGES, setLang, studyLabel, t } from "./i18n";
import { buildStudyRequest, summarizeAnalysis } from "./studies";

const placeholders = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort();

describe("language files", () => {
  afterEach(() => setLang("en"));

  it("offers every file, English first, under its own name", () => {
    expect(LANGUAGES[0]).toEqual({ id: "en", name: "English" });
    expect(LANGUAGES).toContainEqual({ id: "bn", name: "বাংলা" });
  });

  it.each(LANGUAGES.map(({ id }) => id))("%s has the keys and placeholders of English", (id) => {
    expect(Object.keys(dicts[id]).sort()).toEqual(Object.keys(dicts.en).sort());
    for (const [key, text] of Object.entries(dicts[id])) {
      expect(text.trim(), key).not.toBe("");
      expect(placeholders(text), key).toEqual(placeholders((dicts.en as Record<string, string>)[key]));
    }
  });

  it("has the same languages as the engine, which writes the explanations", () => {
    const folder = fileURLToPath(new URL("../../../../core/src/voltengine/locales", import.meta.url));
    const engine = readdirSync(folder).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -5));
    expect(engine.sort()).toEqual(Object.keys(dicts).sort());
  });

  it("falls back to English, then to the given text", () => {
    expect(t("chrome.save", "x", "not-a-language")).toBe("Save");
    expect(t("no.such.key", "Given")).toBe("Given");
  });

  it("asks for explanations in the language of the app", () => {
    setLang("bn");
    const request = buildStudyRequest("explain", { buses: [] } as unknown as Grid, "pack", { fault: "3ph", faultCase: "max", targetBusId: "", motorKva: 1 });
    expect(request.body.lang).toBe("bn");
    expect(studyLabel("explain", "Explain issues")).toBe("সমস্যা ব্যাখ্যা করুন");
    expect(summarizeAnalysis("explain", { headline: "H", explanations: [{ severity: "critical", title: "T", element: "E" }] })).toEqual(["H", "গুরুতর · T (E)"]);
  });
});
