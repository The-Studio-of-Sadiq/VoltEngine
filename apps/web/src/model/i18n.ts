import { useSyncExternalStore } from "react";

/** Tiny EN/BN chrome dictionary. Default stays English so existing UI
 *  text assertions keep passing; Bangla covers major chrome only. */

export type Lang = "en" | "bn";

export const LANG_KEY = "voltengine-lang";

const en = {
  "tab.sld": "SLD",
  "tab.data": "Data",
  "tab.tcc": "TCC",
  "tab.terminal": "Terminal",
  "tab.projects": "Projects",
  "panel.studies": "Studies",
  "panel.results": "Results",
  "panel.data": "Data",
  "panel.outputs": "Outputs",
  "panel.project": "Project",
  "panel.settings": "Settings",
  "chrome.run": "Run",
  "chrome.import": "Import",
  "chrome.export": "Export",
  "chrome.save": "Save",
  "chrome.undo": "Undo",
  "chrome.redo": "Redo",
  "chrome.language": "Language",
  "study.check_model": "Model check",
  "study.run_contingency": "Contingency N-1",
  "study.run_time_series": "Time series",
  "study.run_opf": "OPF dispatch",
  "study.dc_load_flow": "DC load flow",
  "study.flow_sensitivities": "Flow sensitivities (PTDF)",
  "study.voltage_sensitivities": "Voltage sensitivities",
  "study.pv_curve": "PV curve",
  "study.qv_curve": "QV curve",
  "study.run_dynamics": "Dynamics",
  "study.harmonic_scan": "Harmonic scan",
  "study.motor_starting": "Motor starting",
  "study.arc_flash": "Arc flash",
  "study.breaker_duty": "Breaker duty",
  "study.cable_sizing": "Auto-size cables",
  "study.areas": "Area summary",
  "study.scale_loads": "Scale loads ×1.5",
  "study.line_constants": "Line constants",
  "study.opendss_lf": "OpenDSS unbalanced LF",
  "study.reliability": "Distribution reliability",
  "study.unbalanced_lf": "Unbalanced load flow",
  "study.dynamics_andes": "ANDES stability",
  "study.emt_smib": "EMT SMIB",
  "study.ieee519": "IEEE 519 check",
  "study.pypsa_der": "DER/BESS dispatch (8760 h)",
  "study.hosting_capacity": "PV hosting capacity",
  "study.scopf": "SCOPF (N-1 secure OPF)",
  "study.explain": "Explain issues",
  "study.earthing_ieee80": "IEEE 80 earthing",
  "study.dc_system": "DC system sizing",
} as const;

export type I18nKey = keyof typeof en;

const bn: Record<I18nKey, string> = {
  "tab.sld": "একক রেখা চিত্র",
  "tab.data": "ডেটা",
  "tab.tcc": "টিসিসি",
  "tab.terminal": "টার্মিনাল",
  "tab.projects": "প্রজেক্ট",
  "panel.studies": "স্টাডি",
  "panel.results": "ফলাফল",
  "panel.data": "ডেটা",
  "panel.outputs": "আউটপুট",
  "panel.project": "প্রজেক্ট",
  "panel.settings": "সেটিংস",
  "chrome.run": "চালান",
  "chrome.import": "আমদানি",
  "chrome.export": "রপ্তানি",
  "chrome.save": "সংরক্ষণ",
  "chrome.undo": "পূর্বাবস্থায়",
  "chrome.redo": "পুনরায়",
  "chrome.language": "ভাষা",
  "study.check_model": "মডেল পরীক্ষা",
  "study.run_contingency": "কন্টিনজেন্সি N-1",
  "study.run_time_series": "সময় সিরিজ",
  "study.run_opf": "OPF ডিসপ্যাচ",
  "study.dc_load_flow": "DC লোড ফ্লো",
  "study.flow_sensitivities": "ফ্লো সংবেদনশীলতা (PTDF)",
  "study.voltage_sensitivities": "ভোল্টেজ সংবেদনশীলতা",
  "study.pv_curve": "PV কার্ভ",
  "study.qv_curve": "QV কার্ভ",
  "study.run_dynamics": "ডাইনামিক্স",
  "study.harmonic_scan": "হারমোনিক স্ক্যান",
  "study.motor_starting": "মোটর স্টার্টিং",
  "study.arc_flash": "আর্ক ফ্ল্যাশ",
  "study.breaker_duty": "ব্রেকার ডিউটি",
  "study.cable_sizing": "কেবল অটো-সাইজ",
  "study.areas": "এরিয়া সারাংশ",
  "study.scale_loads": "লোড স্কেল ×1.5",
  "study.line_constants": "লাইন ধ্রুবক",
  "study.opendss_lf": "OpenDSS আনব্যালান্সড LF",
  "study.reliability": "বিতরণ নির্ভরযোগ্যতা",
  "study.unbalanced_lf": "আনব্যালান্সড লোড ফ্লো",
  "study.dynamics_andes": "ANDES স্থিতিশীলতা",
  "study.emt_smib": "EMT SMIB",
  "study.ieee519": "IEEE 519 পরীক্ষা",
  "study.pypsa_der": "DER/BESS ডিসপ্যাচ (8760 ঘণ্টা)",
  "study.hosting_capacity": "PV হোস্টিং সক্ষমতা",
  "study.scopf": "SCOPF (N-1 সুরক্ষিত OPF)",
  "study.explain": "সমস্যা ব্যাখ্যা",
  "study.earthing_ieee80": "IEEE 80 আর্থিং",
  "study.dc_system": "DC সিস্টেম সাইজিং",
};

export const dicts: Record<Lang, Record<I18nKey, string>> = { en, bn };

function initialLang(): Lang {
  try {
    return window.localStorage.getItem(LANG_KEY) === "bn" ? "bn" : "en";
  } catch {
    return "en";
  }
}

let current: Lang = initialLang();
const listeners = new Set<() => void>();

export function getLang(): Lang {
  return current;
}

export function setLang(lang: Lang): void {
  current = lang;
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
  const table = dicts[lang] as Record<string, string>;
  return table[key] ?? (dicts.en as Record<string, string>)[key] ?? fallback ?? key;
}

export function studyLabel(id: string, fallbackLabel: string, lang: Lang = current): string {
  return t(`study.${id}`, fallbackLabel, lang);
}

export function useLang(): { lang: Lang; t: (key: string, fallback?: string) => string; setLang: (lang: Lang) => void } {
  const lang = useSyncExternalStore(subscribeLang, getLang, () => "en" as Lang);
  return {
    lang,
    setLang,
    t: (key, fallback) => t(key, fallback, lang),
  };
}
