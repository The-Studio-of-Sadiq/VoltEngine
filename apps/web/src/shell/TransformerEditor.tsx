import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed, power } from "../model/annotate";
import { TRANSFORMER_FIELDS, type FieldDef } from "../model/fields";
import { changedFromCatalogue, checkTransformer, clockShift, fromCatalogue, readTransformerField, tapVoltages } from "../model/transformer";
import type { Transformer2W } from "../model/voltgrid";
import { useFresh } from "./Inspector";

const EDIT_TABS = ["Rating", "Impedance and losses", "Tap changer", "Earth faults", "Reliability"] as const;
const FIELD_BY_KEY = new Map(TRANSFORMER_FIELDS.map((def) => [def.key, def]));

type Draft = {
  values: Record<string, string | boolean>;
  catalog_ref: string | null;
};

function buildDraft(transformer: Transformer2W): Draft {
  const values: Record<string, string | boolean> = {};
  for (const def of TRANSFORMER_FIELDS) {
    const val = readTransformerField(transformer, def);
    values[def.key] = def.kind === "flag" ? Boolean(val) : val != null ? String(val) : "";
  }
  return { values, catalog_ref: transformer.catalog_ref ?? null };
}

function parseValue(def: FieldDef, raw: string | boolean): unknown {
  if (def.kind === "flag") return Boolean(raw);
  const text = String(raw);
  if (def.kind === "number" || def.kind === "integer") {
    if (text.trim() === "") return null;
    const num = Number(text.trim());
    return Number.isFinite(num) ? num : text;
  }
  return text;
}

function draftAsItem(draft: Draft): Record<string, unknown> {
  const item: Record<string, unknown> = { catalog_ref: draft.catalog_ref };
  const reliability: Record<string, unknown> = {};
  for (const def of TRANSFORMER_FIELDS) {
    const parsed = parseValue(def, draft.values[def.key]);
    if (def.key.startsWith("reliability.")) {
      reliability[def.key.slice("reliability.".length)] = parsed;
    } else {
      item[def.key] = parsed;
    }
  }
  item.reliability = reliability;
  return item;
}

function formatPreviewValue(def: FieldDef, val: unknown): string {
  if (val == null || val === "") return "—";
  if (def.kind === "flag") return val ? "Yes" : "No";
  if (def.kind === "choice" && def.options) {
    const found = def.options.find(([id]) => id === val);
    if (found) return found[1];
  }
  const text = typeof val === "number" ? String(+val.toFixed(4)) : String(val);
  return def.unit ? `${text} ${def.unit}` : text;
}

function formatRating(snMva: unknown): string {
  if (typeof snMva !== "number" || !Number.isFinite(snMva)) return "—";
  return snMva < 1 ? `${+(snMva * 1000).toFixed(0)} kVA` : `${+snMva.toFixed(3)} MVA`;
}

export function TransformerEditor() {
  const { editorId, grid, setEditorId } = useApp();
  const transformer = useMemo(
    () => (editorId ? (grid.transformers ?? []).find((item) => item.id === editorId) ?? null : null),
    [editorId, grid.transformers],
  );

  useEffect(() => {
    if (editorId && !transformer) setEditorId(null);
  }, [editorId, setEditorId, transformer]);

  if (!editorId || !transformer) return null;
  return <TransformerDialog key={transformer.id} transformer={transformer} />;
}

function TransformerDialog({ transformer }: { transformer: Transformer2W }) {
  const { grid, loadCatalogue, setEditorId, updateGrid } = useApp();
  const { lf, faults } = useFresh();
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const opener = useRef(document.activeElement as HTMLElement | null);

  const initial = useMemo(() => buildDraft(transformer), [transformer]);
  const [draft, setDraft] = useState<Draft>(initial);
  const [activeTab, setActiveTab] = useState<string>("Rating");
  const [focusedKey, setFocusedKey] = useState<string>("name");
  const [view, setView] = useState<"tabs" | "catalogue">("tabs");

  const [catState, setCatState] = useState<"loading" | "ready" | "failed">("loading");
  const [catRecords, setCatRecords] = useState<Record<string, unknown>[]>([]);
  const [catLoadTick, setCatLoadTick] = useState(0);
  const [catQuery, setCatQuery] = useState("");
  const [minMva, setMinMva] = useState("");
  const [fitVoltages, setFitVoltages] = useState(true);
  const [pickedId, setPickedId] = useState<string | null>(transformer.catalog_ref ?? null);

  const close = useCallback(() => {
    setEditorId(null);
    opener.current?.focus?.();
  }, [setEditorId]);

  useEffect(() => {
    dialogRef.current?.querySelector<HTMLElement>(".tr-body input")?.focus();
  }, []);

  // The button that switched views is gone. Without focus in here, keys such as Delete would reach the drawing.
  const showView = (next: "tabs" | "catalogue") => { setView(next); dialogRef.current?.focus(); };

  useEffect(() => {
    let cancelled = false;
    setCatState("loading");
    void loadCatalogue("transformers").then(
      (hits) => {
        if (cancelled) return;
        const size = (rec: Record<string, unknown>, key: string) => Number(rec[key]) || 0;
        setCatRecords([...hits].sort((a, b) => size(a, "vn_hv_kv") - size(b, "vn_hv_kv") || size(a, "sn_mva") - size(b, "sn_mva")));
        setCatState("ready");
      },
      () => {
        if (cancelled) return;
        setCatState("failed");
      },
    );
    return () => { cancelled = true; };
  }, [catLoadTick, loadCatalogue]);

  const buses = grid.buses ?? [];
  const hasResults = Boolean(lf || faults);
  const tabs = useMemo(
    () => (hasResults ? [...EDIT_TABS, "Results"] : [...EDIT_TABS]),
    [hasResults],
  );
  const shownTab = tabs.includes(activeTab) ? activeTab : "Rating";

  const draftItem = useMemo(() => draftAsItem(draft), [draft]);
  const { errors, warnings } = useMemo(() => checkTransformer(draftItem, buses), [buses, draftItem]);
  const hasErrors = Object.keys(errors).length > 0;

  const changedPatch = useMemo(() => {
    const patch: Record<string, unknown> = {};
    const relPatch: Record<string, unknown> = {};
    let changed = false;
    if (draft.catalog_ref !== initial.catalog_ref) {
      patch.catalog_ref = draft.catalog_ref;
      changed = true;
    }
    for (const def of TRANSFORMER_FIELDS) {
      const nowRaw = draft.values[def.key];
      const initRaw = initial.values[def.key];
      if (nowRaw === initRaw) continue;
      const nowVal = parseValue(def, nowRaw);
      const initVal = parseValue(def, initRaw);
      if (Object.is(nowVal, initVal)) continue;
      changed = true;
      if (def.key.startsWith("reliability.")) {
        relPatch[def.key.slice("reliability.".length)] = nowVal;
      } else {
        patch[def.key] = nowVal;
      }
    }
    if (Object.keys(relPatch).length > 0) {
      const existing = transformer.reliability && typeof transformer.reliability === "object" ? transformer.reliability : {};
      patch.reliability = { ...existing, ...relPatch };
    }
    return { changed, patch };
  }, [draft, initial, transformer.reliability]);

  const activeRecord = useMemo(
    () => (draft.catalog_ref ? catRecords.find((item) => item.id === draft.catalog_ref) ?? null : null),
    [catRecords, draft.catalog_ref],
  );
  const activeDiffs = useMemo(
    () => (activeRecord ? changedFromCatalogue(draftItem, activeRecord) : []),
    [activeRecord, draftItem],
  );
  const diffByKey = useMemo(
    () => new Map(activeDiffs.map((diff) => [diff.key, diff])),
    [activeDiffs],
  );

  const setField = (key: string, value: string | boolean) => {
    setDraft((prev) => {
      const nextValues = { ...prev.values, [key]: value };
      if (key === "vector_group" && typeof value === "string") {
        const shift = clockShift(value);
        if (shift !== null) nextValues.shift_degree = String(shift);
      }
      return { ...prev, values: nextValues };
    });
  };

  const handleSave = () => {
    if (hasErrors || !changedPatch.changed) return;
    updateGrid((model) => ({
      ...model,
      transformers: patchItem(model.transformers, transformer.id, changedPatch.patch as Partial<Transformer2W>),
    }));
    close();
  };

  const handleKeyDown = (event: React.KeyboardEvent) => {
    event.stopPropagation();
    if (event.key === "F5" || ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s")) {
      event.preventDefault();
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      if (view === "catalogue") showView("tabs"); else close();
      return;
    }
    if (event.key === "Tab" && dialogRef.current) {
      const focusables = [
        ...dialogRef.current.querySelectorAll<HTMLElement>(
          'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ].filter((el) => el.offsetParent !== null || el === document.activeElement);
      if (!focusables.length) { event.preventDefault(); return; }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey) {
        if (document.activeElement === first || !dialogRef.current.contains(document.activeElement)) {
          event.preventDefault();
          last.focus();
        }
      } else if (document.activeElement === last || !dialogRef.current.contains(document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
    }
  };

  const tabFields = useMemo(
    () => TRANSFORMER_FIELDS.filter((def) => def.tab === shownTab),
    [shownTab],
  );
  const focusedDef = useMemo(() => {
    const found = FIELD_BY_KEY.get(focusedKey);
    return found && found.tab === shownTab ? found : tabFields[0];
  }, [focusedKey, shownTab, tabFields]);

  const tabErrors = useMemo(() => {
    const set = new Set<string>();
    for (const key of Object.keys(errors)) {
      const def = FIELD_BY_KEY.get(key);
      if (def) set.add(def.tab);
    }
    return set;
  }, [errors]);

  const ratingOptions = useMemo(() => {
    const vals = new Set<number>();
    for (const rec of catRecords) {
      if (typeof rec.sn_mva === "number" && Number.isFinite(rec.sn_mva) && rec.sn_mva > 0) vals.add(rec.sn_mva);
    }
    return [...vals].sort((a, b) => a - b);
  }, [catRecords]);

  const hvBus = buses.find((bus) => bus.id === draft.values.hv_bus);
  const lvBus = buses.find((bus) => bus.id === draft.values.lv_bus);

  const catMatchingBase = useMemo(() => {
    const needle = catQuery.trim().toLowerCase();
    const min = minMva ? Number(minMva) : null;
    return catRecords.filter((rec) => {
      if (needle) {
        const hay = `${String(rec.name ?? "")} ${String(rec.id ?? "")}`.toLowerCase();
        if (!hay.includes(needle)) return false;
      }
      if (min !== null && (typeof rec.sn_mva !== "number" || rec.sn_mva < min)) return false;
      return true;
    });
  }, [catQuery, catRecords, minMva]);

  const catFiltered = useMemo(() => {
    if (!fitVoltages) return catMatchingBase;
    return catMatchingBase.filter((rec) => {
      const rHv = typeof rec.vn_hv_kv === "number" ? rec.vn_hv_kv : null;
      const rLv = typeof rec.vn_lv_kv === "number" ? rec.vn_lv_kv : null;
      if (hvBus && hvBus.vn_kv > 0 && (rHv === null || Math.abs(rHv - hvBus.vn_kv) / hvBus.vn_kv > 0.2)) return false;
      if (lvBus && lvBus.vn_kv > 0 && (rLv === null || Math.abs(rLv - lvBus.vn_kv) / lvBus.vn_kv > 0.2)) return false;
      return true;
    });
  }, [catMatchingBase, fitVoltages, hvBus, lvBus]);

  const pickedRecord = useMemo(
    () => (pickedId ? catFiltered.find((rec) => rec.id === pickedId) ?? null : null),
    [catFiltered, pickedId],
  );

  const previewDiffs = useMemo(() => {
    if (!pickedRecord) return [];
    const mapped = fromCatalogue(pickedRecord);
    const rows: Array<{ key: string; label: string; now: string; next: string }> = [];
    for (const [key, nextVal] of Object.entries(mapped)) {
      if (key === "catalog_ref") continue;
      const def = FIELD_BY_KEY.get(key);
      if (!def) continue;
      const nowVal = readTransformerField(draftItem, def);
      const same = typeof nowVal === "number" && typeof nextVal === "number"
        ? Math.abs(nowVal - nextVal) <= 1e-9 * Math.max(Math.abs(nowVal), Math.abs(nextVal), 1e-30)
        : nowVal === nextVal;
      if (!same) {
        rows.push({
          key,
          label: def.label,
          now: formatPreviewValue(def, nowVal),
          next: formatPreviewValue(def, nextVal),
        });
      }
    }
    return rows;
  }, [draftItem, pickedRecord]);

  const applyPickedType = () => {
    if (!pickedRecord) return;
    const mapped = fromCatalogue(pickedRecord);
    setDraft((prev) => {
      const nextValues = { ...prev.values };
      for (const [key, val] of Object.entries(mapped)) {
        if (key === "catalog_ref") continue;
        const def = FIELD_BY_KEY.get(key);
        if (!def) continue;
        nextValues[key] = def.kind === "flag" ? Boolean(val) : String(val);
      }
      return {
        values: nextValues,
        catalog_ref: mapped.catalog_ref ?? prev.catalog_ref,
      };
    });
    showView("tabs");
  };

  const titleName = String(draft.values.name || "").trim() || transformer.id;

  const renderField = (def: FieldDef) => {
    const inputId = `tr-f-${def.key}`;
    const errorId = `tr-e-${def.key}`;
    const val = draft.values[def.key];
    const error = errors[def.key];
    const diff = diffByKey.get(def.key);

    return (
      <div className={`tr-field${def.key === "name" ? " wide" : ""}`} key={def.key}>
        <label htmlFor={inputId}>{def.label}</label>
        {def.kind === "bus" ? (
          <select
            id={inputId}
            value={String(val ?? "")}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? errorId : undefined}
            onFocus={() => setFocusedKey(def.key)}
            onChange={(event) => setField(def.key, event.target.value)}
          >
            {!buses.some((bus) => bus.id === val) && String(val ?? "") !== "" && (
              <option value={String(val)}>{String(val)}</option>
            )}
            {buses.map((bus) => (
              <option key={bus.id} value={bus.id}>
                {bus.name ? `${bus.name} (${bus.id})` : bus.id}
              </option>
            ))}
          </select>
        ) : def.kind === "choice" ? (
          <select
            id={inputId}
            value={String(val ?? "")}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? errorId : undefined}
            onFocus={() => setFocusedKey(def.key)}
            onChange={(event) => setField(def.key, event.target.value)}
          >
            {def.options && !def.options.some(([id]) => id === val) && String(val ?? "") !== "" && (
              <option value={String(val)}>{String(val)}</option>
            )}
            {(def.options ?? []).map(([id, text]) => (
              <option key={id} value={id}>{text}</option>
            ))}
          </select>
        ) : def.kind === "flag" ? (
          <label className="tr-flag">
            <input
              id={inputId}
              type="checkbox"
              checked={Boolean(val)}
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? errorId : undefined}
              onFocus={() => setFocusedKey(def.key)}
              onChange={(event) => setField(def.key, event.target.checked)}
            />
            <span>{val ? "In service" : "Out of service"}</span>
          </label>
        ) : (
          <div className={`tr-input-wrap${error ? " invalid" : ""}`}>
            <input
              id={inputId}
              type="text"
              inputMode={def.kind === "number" || def.kind === "integer" ? "decimal" : undefined}
              value={String(val ?? "")}
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? errorId : undefined}
              onFocus={() => setFocusedKey(def.key)}
              onChange={(event) => setField(def.key, event.target.value)}
            />
            {def.unit && <small>{def.unit}</small>}
          </div>
        )}
        {error && <div id={errorId} className="tr-field-error">{error}</div>}
        {diff && <div className="tr-field-type">Type: {formatPreviewValue(def, diff.type)}</div>}
      </div>
    );
  };

  // Derived read-only numbers for Impedance and Tap tabs
  const vkNum = typeof draftItem.vk_percent === "number" ? draftItem.vk_percent : null;
  const vkrNum = typeof draftItem.vkr_percent === "number" ? draftItem.vkr_percent : null;
  const snNum = typeof draftItem.sn_mva === "number" ? draftItem.sn_mva : null;
  const reactivePart = vkNum !== null && vkrNum !== null && vkNum >= vkrNum && vkNum > 0
    ? Math.sqrt(vkNum * vkNum - vkrNum * vkrNum)
    : null;
  const xrRatio = reactivePart !== null && vkrNum !== null && vkrNum > 0 ? reactivePart / vkrNum : null;
  const copperKw = vkrNum !== null && snNum !== null && snNum > 0 ? (vkrNum / 100) * snNum * 1000 : null;

  const tapStep = typeof draftItem.tap_step_percent === "number" ? draftItem.tap_step_percent : null;
  const tapMin = typeof draftItem.tap_min === "number" && Number.isInteger(draftItem.tap_min) ? draftItem.tap_min : null;
  const tapMax = typeof draftItem.tap_max === "number" && Number.isInteger(draftItem.tap_max) ? draftItem.tap_max : null;
  const tapNeutral = typeof draftItem.tap_neutral === "number" && Number.isInteger(draftItem.tap_neutral) ? draftItem.tap_neutral : null;
  const tapPos = typeof draftItem.tap_pos === "number" && Number.isInteger(draftItem.tap_pos) ? draftItem.tap_pos : null;
  const vnHv = typeof draftItem.vn_hv_kv === "number" ? draftItem.vn_hv_kv : null;
  const vnLv = typeof draftItem.vn_lv_kv === "number" ? draftItem.vn_lv_kv : null;
  const tapSide = draftItem.tap_side === "lv" ? "lv" : "hv";
  const tapRatio = vnHv !== null && vnLv !== null && tapPos !== null && tapNeutral !== null && tapStep !== null
    ? tapVoltages({ vn_hv_kv: vnHv, vn_lv_kv: vnLv, tap_side: tapSide, tap_pos: tapPos, tap_neutral: tapNeutral, tap_step_percent: tapStep })
    : null;
  const tapChangePct = tapPos !== null && tapNeutral !== null && tapStep !== null
    ? (tapPos - tapNeutral) * tapStep
    : null;

  const lfRow = lf?.transformers?.[transformer.id];
  const hvFault = faults?.[transformer.hv_bus];
  const lvFault = faults?.[transformer.lv_bus];

  return (
    <div
      className="modal-backdrop tr-backdrop"
      onMouseDown={(event) => {
        if (event.target !== event.currentTarget) return;
        event.preventDefault(); // keep the focus in the dialog
        if (!changedPatch.changed) close();
      }}
      onKeyDown={handleKeyDown}
    >
      <div
        ref={dialogRef}
        className="transformer-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
      >
        <header className="tr-head">
          <div className="tr-title-row">
            <h2 id={titleId}>{titleName}</h2>
            <button type="button" className="icon-button tr-close" aria-label="Close" onClick={close}>
              <svg width="14" height="14" viewBox="0 0 14 14" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="M2 2l10 10M12 2L2 12" /></svg>
            </button>
          </div>
          <div className="tr-type-line">
            <span>
              {!draft.catalog_ref
                ? "No catalogue type"
                : activeRecord
                  ? String(activeRecord.name || activeRecord.id)
                  : draft.catalog_ref}
            </span>
            {activeRecord?.data_quality != null && (
              <span className="chip blue">
                {activeRecord.data_quality === "typical" ? "Typical data" : String(activeRecord.data_quality)}
              </span>
            )}
            {activeDiffs.length > 0 && <span className="chip amber">Changed from catalogue</span>}
            {view === "tabs" && (
              <button type="button" className="toolbar-btn tr-cat-btn" onClick={() => showView("catalogue")}>
                Choose from catalogue
              </button>
            )}
          </div>
          {view === "tabs" && (
            <div className="tr-tabs" role="tablist" aria-label="Transformer sections">
              {tabs.map((tab, index) => {
                const selected = shownTab === tab;
                const hasTabError = tabErrors.has(tab);
                return (
                  <button
                    key={tab}
                    ref={(el) => { tabRefs.current[index] = el; }}
                    type="button"
                    role="tab"
                    id={`tr-tab-${tab}`}
                    className="view-tab"
                    aria-selected={selected}
                    aria-current={selected ? "page" : undefined}
                    aria-controls={`tr-panel-${tab}`}
                    tabIndex={selected ? 0 : -1}
                    onClick={() => setActiveTab(tab)}
                    onKeyDown={(event) => {
                      let nextIndex = -1;
                      if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
                      else if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
                      else if (event.key === "Home") nextIndex = 0;
                      else if (event.key === "End") nextIndex = tabs.length - 1;
                      if (nextIndex >= 0) {
                        event.preventDefault();
                        setActiveTab(tabs[nextIndex]);
                        tabRefs.current[nextIndex]?.focus();
                      }
                    }}
                  >
                    {tab}
                    {hasTabError && (
                      <>
                        <span className="tr-tab-dot" aria-hidden="true" />
                        <span className="sr-only"> (has errors)</span>
                      </>
                    )}
                  </button>
                );
              })}
            </div>
          )}
        </header>

        <div className="tr-body">
          {view === "tabs" ? (
            <div role="tabpanel" id={`tr-panel-${shownTab}`} aria-labelledby={`tr-tab-${shownTab}`}>
              {shownTab !== "Results" ? (
                <>
                  <div className="tr-field-grid">
                    {tabFields.map(renderField)}
                  </div>

                  {shownTab === "Impedance and losses" && (
                    <div className="tr-facts">
                      <div className="fact">
                        <span>Reactive part</span>
                        <span>{reactivePart !== null ? reactivePart.toFixed(3) : "—"}<small>%</small></span>
                      </div>
                      <div className="fact">
                        <span>X/R ratio</span>
                        <span>{xrRatio !== null ? xrRatio.toFixed(2) : "—"}</span>
                      </div>
                      <div className="fact">
                        <span>Copper losses at rated power</span>
                        <span>{copperKw !== null ? copperKw.toFixed(2) : "—"}<small>kW</small></span>
                      </div>
                    </div>
                  )}

                  {shownTab === "Tap changer" && (
                    <div className="tr-facts">
                      {tapStep === 0 && (
                        <p className="tr-note">No tap changer. Give it a step and a range to add one.</p>
                      )}
                      {tapMin !== null && tapMax !== null && tapMin <= tapMax && (
                        <div className="tr-tap-slider">
                          <label htmlFor="tr-tap-range">Position</label>
                          <input
                            id="tr-tap-range"
                            type="range"
                            min={tapMin}
                            max={tapMax}
                            step={1}
                            value={tapPos !== null ? Math.min(tapMax, Math.max(tapMin, tapPos)) : tapMin}
                            disabled={tapMin === tapMax}
                            onChange={(event) => setField("tap_pos", event.target.value)}
                          />
                          <span className="tr-tap-pos">{tapPos !== null ? tapPos : "—"}</span>
                        </div>
                      )}
                      <div className="fact">
                        <span>Voltage ratio at this position</span>
                        <span>
                          {tapRatio ? `${+tapRatio.hv.toFixed(3)} / ${+tapRatio.lv.toFixed(3)}` : "—"}
                          {tapRatio && <small>kV</small>}
                        </span>
                      </div>
                      <div className="fact">
                        <span>Change</span>
                        <span>
                          {tapChangePct !== null ? `${tapChangePct > 0 ? "+" : ""}${+tapChangePct.toFixed(2)}` : "—"}
                          {tapChangePct !== null && <small>%</small>}
                        </span>
                      </div>
                    </div>
                  )}

                  {shownTab === "Earth faults" &&
                    String(draft.values.vk0_percent ?? "").trim() === "" &&
                    String(draft.values.vkr0_percent ?? "").trim() === "" && (
                      <p className="tr-note">
                        Earth-fault studies need these two values. They are on the test certificate; the catalogue does not have them.
                      </p>
                    )}

                  {focusedDef && (
                    <p className="tr-help">
                      {focusedDef.help}{" "}
                      {focusedDef.usedIn.length > 0
                        ? `Used in: ${focusedDef.usedIn.join(", ")}.`
                        : "Not used in studies."}
                    </p>
                  )}
                </>
              ) : (
                <div className="tr-results">
                  {changedPatch.changed && <p className="tr-note">These results are for the saved model, without the changes made here.</p>}
                  {lfRow ? (
                    <div className="tr-facts">
                      <div className="fact">
                        <span>Loading</span>
                        <span>{fixed(lfRow.loading_percent, 1)}<small>%</small></span>
                      </div>
                      <div className="fact">
                        <span>HV current</span>
                        <span>{fixed(lfRow.i_ka * 1000, lfRow.i_ka < 0.01 ? 1 : 0)}<small>A</small></span>
                      </div>
                      <div className="fact">
                        <span>Active power</span>
                        <span>{power(lfRow.p_from_mw, "W").value}<small>{power(lfRow.p_from_mw, "W").unit}</small></span>
                      </div>
                      <div className="fact">
                        <span>Reactive power</span>
                        <span>{power(lfRow.q_from_mvar, "var").value}<small>{power(lfRow.q_from_mvar, "var").unit}</small></span>
                      </div>
                      {lfRow.pl_mw != null && Number.isFinite(lfRow.pl_mw) && (
                        <div className="fact">
                          <span>Losses</span>
                          <span>{power(lfRow.pl_mw, "W").value}<small>{power(lfRow.pl_mw, "W").unit}</small></span>
                        </div>
                      )}
                    </div>
                  ) : (
                    <p className="tr-note">Load flow has not been run for this model.</p>
                  )}
                  {(hvFault || lvFault) && (
                    <div className="tr-facts">
                      {hvFault?.ikss_ka != null && (
                        <div className="fact">
                          <span>HV busbar I″k</span>
                          <span>{fixed(hvFault.ikss_ka, 2)}<small>kA</small></span>
                        </div>
                      )}
                      {lvFault?.ikss_ka != null && (
                        <div className="fact">
                          <span>LV busbar I″k</span>
                          <span>{fixed(lvFault.ikss_ka, 2)}<small>kA</small></span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : (
            <div className="tr-catalogue">
              {catState === "loading" && <p className="tr-note">Loading catalogue…</p>}
              {catState === "failed" && (
                <div className="tr-cat-empty">
                  <p>The catalogue could not be loaded. Check that the solver is running.</p>
                  <button type="button" className="toolbar-btn" onClick={() => setCatLoadTick((n) => n + 1)}>
                    Try again
                  </button>
                </div>
              )}
              {catState === "ready" && catRecords.length === 0 && (
                <p className="tr-note">No transformer types found in this standards pack.</p>
              )}
              {catState === "ready" && catRecords.length > 0 && (
                <>
                  <div className="tr-cat-filters">
                    <input
                      type="search"
                      aria-label="Filter transformer types"
                      placeholder="Search name or id…"
                      value={catQuery}
                      onChange={(event) => setCatQuery(event.target.value)}
                    />
                    <select
                      aria-label="Minimum rating"
                      value={minMva}
                      onChange={(event) => setMinMva(event.target.value)}
                    >
                      <option value="">Any rating</option>
                      {ratingOptions.map((mva) => (
                        <option key={mva} value={String(mva)}>≥ {formatRating(mva)}</option>
                      ))}
                    </select>
                    <label className="tr-cat-check">
                      <input
                        type="checkbox"
                        checked={fitVoltages}
                        onChange={(event) => setFitVoltages(event.target.checked)}
                      />
                      <span>Only types that fit the busbar voltages</span>
                    </label>
                  </div>

                  {catFiltered.length === 0 ? (
                    <div className="tr-cat-empty">
                      {fitVoltages && catMatchingBase.length > 0 ? (
                        <>
                          <p>No types match the connected busbar voltages.</p>
                          <button type="button" className="toolbar-btn" onClick={() => setFitVoltages(false)}>
                            Show all types
                          </button>
                        </>
                      ) : (
                        <p>No transformer types match your filters.</p>
                      )}
                    </div>
                  ) : (
                    <div className="tr-cat-table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th />
                            <th>Name</th>
                            <th className="r">Rating</th>
                            <th>Voltages</th>
                            <th className="r">Uk %</th>
                            <th>Vector group</th>
                            <th>Data quality</th>
                          </tr>
                        </thead>
                        <tbody>
                          {catFiltered.map((rec) => {
                            const id = String(rec.id ?? "");
                            const selected = id === pickedId;
                            return (
                              <tr
                                key={id}
                                className={selected ? "on" : undefined}
                                onClick={() => setPickedId(id)}
                              >
                                <td>
                                  <input
                                    type="radio"
                                    name="tr-catalogue-choice"
                                    aria-label={String(rec.name ?? id)}
                                    checked={selected}
                                    onChange={() => setPickedId(id)}
                                  />
                                </td>
                                <td>{String(rec.name ?? id)}</td>
                                <td className="r">{formatRating(rec.sn_mva)}</td>
                                <td>{typeof rec.vn_hv_kv === "number" && typeof rec.vn_lv_kv === "number" ? `${rec.vn_hv_kv} / ${rec.vn_lv_kv} kV` : "—"}</td>
                                <td className="r">{typeof rec.vk_percent === "number" ? `${rec.vk_percent}%` : "—"}</td>
                                <td>{typeof rec.vector_group === "string" ? rec.vector_group : "—"}</td>
                                <td>{rec.data_quality === "typical" ? "Typical" : rec.data_quality != null ? String(rec.data_quality) : "—"}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {pickedRecord && (
                    <div className="tr-cat-preview">
                      <p className="tr-note">
                        {String(draft.values.vk0_percent ?? "").trim() !== "" || String(draft.values.vkr0_percent ?? "").trim() !== ""
                          ? "Earth-fault data is not in the catalogue. The current values stay; check them."
                          : "Earth-fault data is not in the catalogue. Add it before running earth faults."}
                      </p>
                      {fromCatalogue(pickedRecord).tap_step_percent === undefined && (
                        <p className="tr-note">This type has no tap data. The current tap settings stay.</p>
                      )}
                      {previewDiffs.length > 0 ? (
                        <table>
                          <thead>
                            <tr>
                              <th>Parameter</th>
                              <th>Now</th>
                              <th>New</th>
                            </tr>
                          </thead>
                          <tbody>
                            {previewDiffs.map((row) => (
                              <tr key={row.key}>
                                <td>{row.label}</td>
                                <td>{row.now}</td>
                                <td>{row.next}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      ) : (
                        <p className="tr-note">All mapped values already match this type.</p>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          )}
        </div>

        {view === "tabs" && warnings.length > 0 && (
          <div className="tr-warnings">
            {warnings.map((warning, index) => (
              <p key={index} className="warning">{warning}</p>
            ))}
          </div>
        )}

        <footer className="tr-foot">
          {view === "tabs" ? (
            <>
              <button type="button" className="toolbar-btn" onClick={close}>Cancel</button>
              <button
                type="button"
                className="primary-button"
                disabled={hasErrors || !changedPatch.changed}
                onClick={handleSave}
              >
                Save changes
              </button>
            </>
          ) : (
            <>
              <button type="button" className="toolbar-btn" onClick={() => showView("tabs")}>Back</button>
              <button
                type="button"
                className="primary-button"
                disabled={!pickedRecord}
                onClick={applyPickedType}
              >
                Use this type
              </button>
            </>
          )}
        </footer>
      </div>
    </div>
  );
}
