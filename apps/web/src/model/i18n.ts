import { useSyncExternalStore } from "react";

import en from "../locales/en.json";

/** Texts of the app: one file per language in src/locales, named by its language tag.
 *  A new file is picked up by itself and appears in the settings menu under its
 *  "language.name". A text that is missing falls back to English. */

export type Lang = string;
export type I18nKey = keyof typeof en;

export const DEFAULT_LANG: Lang = "en";
export const LANG_KEY = "voltengine-lang";

const files = import.meta.glob<Partial<Record<I18nKey, string>>>("../locales/*.json", { eager: true, import: "default" });

export const dicts: Record<Lang, Partial<Record<I18nKey, string>>> = Object.fromEntries(
  Object.entries(files).map(([path, texts]) => [path.replace(/^.*\/|\.json$/g, ""), texts]),
);

/** Every available language, English first, with its own name for the menu. */
export const LANGUAGES: { id: Lang; name: string }[] = Object.keys(dicts)
  .sort((a, b) => Number(b === DEFAULT_LANG) - Number(a === DEFAULT_LANG) || a.localeCompare(b))
  .map((id) => ({ id, name: dicts[id]["language.name"] ?? id }));

function initialLang(): Lang {
  try {
    const saved = window.localStorage.getItem(LANG_KEY);
    return saved && saved in dicts ? saved : DEFAULT_LANG;
  } catch {
    return DEFAULT_LANG;
  }
}

/** Tells the browser the language: it picks fonts, hyphenation and the screen reader voice by it. */
function markDocument(lang: Lang): void {
  if (typeof document !== "undefined") document.documentElement.lang = lang;
}

let current: Lang = initialLang();
markDocument(current);
const listeners = new Set<() => void>();

export function getLang(): Lang {
  return current;
}

export function setLang(lang: Lang): void {
  current = lang;
  markDocument(lang);
  try {
    window.localStorage.setItem(LANG_KEY, lang);
  } catch {
    // storage unavailable — keep in-memory choice
  }
  listeners.forEach((notify) => notify());
}

export function subscribeLang(notify: () => void): () => void {
  listeners.add(notify);
  return () => {
    listeners.delete(notify);
  };
}

export function t(key: string, fallback?: string, lang: Lang = current): string {
  return dicts[lang]?.[key as I18nKey] ?? en[key as I18nKey] ?? fallback ?? key;
}

export function studyLabel(id: string, fallbackLabel: string, lang: Lang = current): string {
  return t(`study.${id}`, fallbackLabel, lang);
}

export function useLang(): { lang: Lang; t: (key: string, fallback?: string) => string; setLang: (lang: Lang) => void } {
  const lang = useSyncExternalStore(subscribeLang, getLang, () => DEFAULT_LANG);
  return {
    lang,
    setLang,
    t: (key, fallback) => t(key, fallback, lang),
  };
}
