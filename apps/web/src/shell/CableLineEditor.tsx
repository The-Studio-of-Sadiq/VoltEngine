import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed, power } from "../model/annotate";
import { LINE_FIELDS, type FieldDef } from "../model/fields";
import {
  buildLineDraft,
  cableCatalogueMaxIk,
  changedFromCableCatalogue,
  checkLine,
  fromCableCatalogue,
  lineDraftAsItem,
  lineTotals,
  normaliseConductor,
  catalogueCores,
  catalogueVoltage,
  readLineField,
  type CatalogueBasis,
  type LineDraft,
} from "../model/cableEditor";
import type { Line } from "../model/voltgrid";
import { useFresh } from "./Inspector";

const EDIT_TABS = ["General", "Electrical", "Short circuit", "Reliability", "Results"] as const;
const FIELD_BY_KEY = new Map(LINE_FIELDS.map((def) => [def.key, def]));

function formatLinePreviewValue(def: FieldDef, val: unknown): string {
  if (val == null || val === "") return "—";
  if (def.kind === "flag") return val ? "Yes" : "No";
  if (def.kind === "choice" && def.options) {
    const found = def.options.find(([id]) => id === val);
    if (found) return found[1];
  }
  const text = typeof val === "number" ? String(+val.toFixed(4)) : String(val);
  return def.unit ? `${text} ${def.unit}` : text;
}

function formatAmpacity(record: Record<string, unknown>): string {
  const ground = typeof record.ampacity_ground_a === "number" ? record.ampacity_ground_a : null;
  const air = typeof record.ampacity_air_a === "number" ? record.ampacity_air_a : null;
  if (ground == null && air == null) {
    const maxIk = cableCatalogueMaxIk(record, "auto");
    return maxIk === null ? "—" : `${maxIk.toFixed(3)} kA`;
  }
  const parts: string[] = [];
  if (ground != null) parts.push(`G ${ground} A`);
  if (air != null) parts.push(`A ${air} A`);
  return parts.join(" / ");
}

export function CableLineEditor() {
  const { lineEditorId, grid, setLineEditorId } = useApp();
  const line = useMemo(
    () => (lineEditorId ? (grid.lines ?? []).find((item) => item.id === lineEditorId) ?? null : null),
    [lineEditorId, grid.lines],
  );

  useEffect(() => {
    if (lineEditorId && !line) setLineEditorId(null);
  }, [lineEditorId, setLineEditorId, line]);

  if (!lineEditorId || !line) return null;
  return <CableLineDialog key={line.id} line={line} />;
}

function CableLineDialog({ line }: { line: Line }) {
  const { grid, loadCatalogue, setLineEditorId, updateGrid, activePack } = useApp();
  const { lf, faults } = useFresh();
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const opener = useRef(document.activeElement as HTMLElement | null);

  const initial = useMemo(() => buildLineDraft(line), [line]);
  const [draft, setDraft] = useState<LineDraft>(initial);
  const [activeTab, setActiveTab] = useState<(typeof EDIT_TABS)[number]>("General");
  const [focusedKey, setFocusedKey] = useState<string>("name");
  const [view, setView] = useState<"tabs" | "catalogue">("tabs");

  const [catState, setCatState] = useState<"loading" | "ready" | "failed">("loading");
  const [catRecords, setCatRecords] = useState<Record<string, unknown>[]>([]);
  const [catLoadTick, setCatLoadTick] = useState(0);
  const [catQuery, setCatQuery] = useState("");
  const [conductorFilter, setConductorFilter] = useState("any");
  const [coresFilter, setCoresFilter] = useState("any");
  const [minCurrentFilter, setMinCurrentFilter] = useState("any");
  const [voltageFilter, setVoltageFilter] = useState("any");
  const [fitVoltages, setFitVoltages] = useState(true);
  const [pickedId, setPickedId] = useState<string | null>(line.catalog_ref ?? null);
  const [basis, setBasis] = useState<CatalogueBasis>("auto");
  const basisTouched = useRef(false);

  const close = useCallback(() => {
    setLineEditorId(null);
    opener.current?.focus?.();
  }, [setLineEditorId]);

  useEffect(() => {
    dialogRef.current?.querySelector<HTMLElement>(".tr-body input")?.focus();
  }, []);

  const showView = (next: "tabs" | "catalogue") => {
    setView(next);
    dialogRef.current?.focus();
  };

  useEffect(() => {
    let cancelled = false;
    setCatState("loading");
    void loadCatalogue("cables").then(
      (hits) => {
        if (cancelled) return;
        const size = (rec: Record<string, unknown>, key: string) => Number(rec[key]) || 0;
        setCatRecords([...hits].sort(
          (a, b) => size(a, "rated_kv") - size(b, "rated_kv") || size(a, "size_mm2") - size(b, "size_mm2"),
        ));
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
  const tabs = EDIT_TABS;
  const shownTab = tabs.includes(activeTab) ? activeTab : "General";

  const draftItem = useMemo(() => lineDraftAsItem(draft), [draft]);
  const { errors, warnings } = useMemo(() => checkLine(draftItem, buses), [buses, draftItem]);
  const hasErrors = Object.keys(errors).length > 0;

  const changedPatch = useMemo(() => {
    const patch: Record<string, unknown> = {};
    const relPatch: Record<string, unknown> = {};
    let changed = false;
    if (draft.catalog_ref !== initial.catalog_ref) {
      patch.catalog_ref = draft.catalog_ref;
      changed = true;
    }
    for (const def of LINE_FIELDS) {
      const nowRaw = draft.values[def.key];
      const initRaw = initial.values[def.key];
      if (nowRaw === initRaw) continue;
      const nowVal = parseLineValue(def, nowRaw);
      const initVal = parseLineValue(def, initRaw);
      if (Object.is(nowVal, initVal)) continue;
      changed = true;
      if (def.key.startsWith("reliability.")) {
        relPatch[def.key.slice("reliability.".length)] = nowVal;
      } else {
        patch[def.key] = nowVal;
      }
    }
    if (Object.keys(relPatch).length > 0) {
      const existing = line.reliability && typeof line.reliability === "object" ? line.reliability : {};
      patch.reliability = { ...existing, ...relPatch };
    }
    return { changed, patch };
  }, [draft, initial, line.reliability]);

  const activeRecord = useMemo(
    () => (draft.catalog_ref ? catRecords.find((item) => item.id === draft.catalog_ref) ?? null : null),
    [catRecords, draft.catalog_ref],
  );
  const activeDiffs = useMemo(
    () => (activeRecord ? changedFromCableCatalogue(draftItem, activeRecord, basis) : []),
    [activeRecord, draftItem, basis],
  );
  const diffByKey = useMemo(
    () => new Map(activeDiffs.map((diff) => [diff.key, diff])),
    [activeDiffs],
  );

  const fromBus = buses.find((bus) => bus.id === String(draft.values.from_bus ?? ""));
  const toBus = buses.find((bus) => bus.id === String(draft.values.to_bus ?? ""));
  const lineVoltage = fromBus?.vn_kv || toBus?.vn_kv || 0;

  const catMatchingBase = useMemo(() => {
    const needle = catQuery.trim().toLowerCase();
    const min = minCurrentFilter === "any" ? null : Number(minCurrentFilter);
    return catRecords.filter((rec) => {
      if (needle) {
        const hay = `${String(rec.name ?? "")} ${String(rec.id ?? "")}`.toLowerCase();
        if (!hay.includes(needle)) return false;
      }
      if (conductorFilter !== "any" && normaliseConductor(rec.conductor) !== conductorFilter) return false;
      if (coresFilter !== "any" && catalogueCores(rec.cores) !== Number(coresFilter)) return false;
      if (min !== null && (cableCatalogueMaxIk(rec, "auto") ?? 0) < min) return false;
      const rated = catalogueVoltage(rec.rated_kv);
      if (voltageFilter !== "any") {
        const selected = Number(voltageFilter);
        if (rated === null || Math.abs(rated - selected) / selected > 0.2) return false;
      }
      return true;
    });
  }, [catQuery, catRecords, conductorFilter, coresFilter, minCurrentFilter, voltageFilter]);

  const catFiltered = useMemo(() => {
    if (!fitVoltages || lineVoltage <= 0) return catMatchingBase;
    return catMatchingBase.filter((rec) => {
      const rated = catalogueVoltage(rec.rated_kv);
      return rated !== null && Math.abs(rated - lineVoltage) / lineVoltage <= 0.2;
    });
  }, [catMatchingBase, fitVoltages, lineVoltage]);

  const pickedRecord = useMemo(
    () => (pickedId ? catFiltered.find((rec) => rec.id === pickedId) ?? null : null),
    [catFiltered, pickedId],
  );

  const choosePicked = (id: string) => {
    basisTouched.current = true;
    setPickedId(id);
    const rec = catRecords.find((item) => item.id === id);
    setBasis(rec && (rec.ampacity_ground_a != null || rec.ampacity_air_a != null) ? "ground" : "auto");
  };

  useEffect(() => {
    if (catState !== "ready" || basis !== "auto" || basisTouched.current) return;
    if (pickedId !== line.catalog_ref) return;
    const record = catRecords.find((item) => item.id === pickedId);
    if (!record) return;
    const groundAmp = typeof record.ampacity_ground_a === "number" ? record.ampacity_ground_a / 1000 : null;
    const airAmp = typeof record.ampacity_air_a === "number" ? record.ampacity_air_a / 1000 : null;
    const ground = groundAmp !== null && Number.isFinite(groundAmp) ? groundAmp : null;
    const air = airAmp !== null && Number.isFinite(airAmp) ? airAmp : null;
    const maxIk = typeof line.max_i_ka === "number" ? line.max_i_ka : null;
    if (maxIk === null) return;
    if (air !== null && Math.abs(maxIk - air) < 1e-9) setBasis("air");
    else if (ground !== null && Math.abs(maxIk - ground) < 1e-9) setBasis("ground");
  }, [catState, pickedId, basis, basisTouched, line.catalog_ref, line.max_i_ka]);

  const previewDiffs = useMemo(() => {
    if (!pickedRecord) return [];
    const mapped = fromCableCatalogue(pickedRecord, basis);
    const rows: Array<{ key: string; label: string; now: string; next: string }> = [];
    for (const [key, nextVal] of Object.entries(mapped)) {
      if (key === "catalog_ref") continue;
      const def = FIELD_BY_KEY.get(key);
      if (!def) continue;
      const nowVal = readLineField(draftItem, def);
      const same = typeof nowVal === "number" && typeof nextVal === "number"
        ? Math.abs(nowVal - nextVal) <= 1e-9 * Math.max(Math.abs(nowVal), Math.abs(nextVal), 1e-30)
        : nowVal === nextVal;
      if (!same) {
        rows.push({
          key,
          label: def.label,
          now: formatLinePreviewValue(def, nowVal),
          next: formatLinePreviewValue(def, nextVal),
        });
      }
    }
    return rows;
  }, [draftItem, pickedRecord, basis]);

  const applyPickedType = () => {
    if (!pickedRecord) return;
    const mapped = fromCableCatalogue(pickedRecord, basis);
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

  const titleName = String(draft.values.name || "").trim() || line.id;

  const handleSave = () => {
    if (hasErrors || !changedPatch.changed) return;
    updateGrid((model) => ({
      ...model,
      lines: patchItem(model.lines, line.id, changedPatch.patch as Partial<Line>),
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
    () => LINE_FIELDS.filter((def) => def.tab === shownTab),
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

  const coreOptions = useMemo(() => {
    const values = new Set<number>();
    for (const rec of catRecords) {
      const cores = catalogueCores(rec.cores);
      if (cores !== null) values.add(cores);
    }
    return [...values].sort((a, b) => a - b);
  }, [catRecords]);

  const currentOptions = useMemo(() => {
    const values = new Set<number>();
    for (const rec of catRecords) {
      const maxIk = cableCatalogueMaxIk(rec, "auto");
      if (maxIk !== null) values.add(maxIk);
    }
    return [...values].sort((a, b) => a - b);
  }, [catRecords]);

  const voltageOptions = useMemo(() => {
    const values = new Set<number>();
    for (const rec of catRecords) {
      const rated = catalogueVoltage(rec.rated_kv);
      if (rated !== null) values.add(rated);
    }
    return [...values].sort((a, b) => a - b);
  }, [catRecords]);

  const hasTwoRatings = Boolean(
    pickedRecord
      && (pickedRecord.ampacity_ground_a != null || pickedRecord.ampacity_air_a != null),
  );
  const pickedMaxIk = pickedRecord ? cableCatalogueMaxIk(pickedRecord, basis) : null;

  const totals = useMemo(
    () => lineTotals(draftItem as unknown as Line, buses, grid.frequency_hz ?? activePack?.frequency_hz ?? 50),
    [draftItem, buses, grid.frequency_hz, activePack?.frequency_hz],
  );

  const lfRow = lf?.lines?.[line.id];
  const fromFault = faults?.[line.from_bus];
  const toFault = faults?.[line.to_bus];
  const zeroSequenceEmpty = ["r0_ohm_per_km", "x0_ohm_per_km", "c0_nf_per_km"]
    .every((key) => String(draft.values[key] ?? "").trim() === "");

  const renderField = (def: FieldDef) => {
    const inputId = `cl-f-${def.key}`;
    const errorId = `cl-e-${def.key}`;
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
            onChange={(event) => setDraft((prev) => ({ ...prev, values: { ...prev.values, [def.key]: event.target.value } }))}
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
            onChange={(event) => setDraft((prev) => ({ ...prev, values: { ...prev.values, [def.key]: event.target.value } }))}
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
              onChange={(event) => setDraft((prev) => ({ ...prev, values: { ...prev.values, [def.key]: event.target.checked } }))}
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
              onChange={(event) => setDraft((prev) => ({ ...prev, values: { ...prev.values, [def.key]: event.target.value } }))}
            />
            {def.unit && <small>{def.unit}</small>}
          </div>
        )}
        {error && <div id={errorId} className="tr-field-error">{error}</div>}
        {diff && <div className="tr-field-type">Type: {formatLinePreviewValue(def, diff.type)}</div>}
      </div>
    );
  };

  return (
    <div
      className="modal-backdrop tr-backdrop"
      onMouseDown={(event) => {
        if (event.target !== event.currentTarget) return;
        event.preventDefault();
        if (!changedPatch.changed) close();
      }}
      onKeyDown={handleKeyDown}
    >
      <div
        ref={dialogRef}
        className="cable-dialog"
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
            <div className="tr-tabs" role="tablist" aria-label="Cable and line sections">
              {tabs.map((tab, index) => {
                const selected = shownTab === tab;
                const hasTabError = tabErrors.has(tab);
                return (
                  <button
                    key={tab}
                    ref={(el) => { tabRefs.current[index] = el; }}
                    type="button"
                    role="tab"
                    id={`cl-tab-${tab}`}
                    className="view-tab"
                    aria-selected={selected}
                    aria-current={selected ? "page" : undefined}
                    aria-controls={`cl-panel-${tab}`}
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
            <div role="tabpanel" id={`cl-panel-${shownTab}`} aria-labelledby={`cl-tab-${shownTab}`}>
              {shownTab !== "Results" ? (
                <>
                  <div className="tr-field-grid">
                    {tabFields.map(renderField)}
                  </div>

                  {shownTab === "Electrical" && (
                    <div className="tr-facts">
                      <div className="fact">
                        <span>Line impedance</span>
                        <span>{totals.impedance_ohm.toFixed(3)}<small> Ω</small></span>
                      </div>
                      <div className="fact">
                        <span>Charging MVAr</span>
                        <span>{totals.charging_mvar.toFixed(2)}<small> MVAr</small></span>
                      </div>
                      <div className="fact">
                        <span>Charging current</span>
                        <span>{totals.charging_current_a < 1 ? totals.charging_current_a.toFixed(3) : totals.charging_current_a.toFixed(1)}<small> A</small></span>
                      </div>
                      <div className="fact">
                        <span>Combined rating</span>
                        <span>{totals.combined_current_ka.toFixed(3)}<small> kA</small></span>
                      </div>
                    </div>
                  )}

                  {shownTab === "Short circuit" && (
                    zeroSequenceEmpty
                      ? <p className="tr-note">Earth-fault data is not in the catalogue. Add r0, x0 and c0 from the test or project data before running earth faults.</p>
                      : <p className="tr-note">Check the zero-sequence values against the test certificate. The catalogue does not contain them.</p>
                  )}

                  {shownTab === "Reliability" && (
                    <p className="tr-note">Reliability values are optional. They are used by reliability studies; leave them empty if the project has no data.</p>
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
                        <span>Current</span>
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
                  {(fromFault || toFault) && (
                    <div className="tr-facts">
                      {fromFault?.ikss_ka != null && (
                        <div className="fact">
                          <span>From bus I″k</span>
                          <span>{fixed(fromFault.ikss_ka, 2)}<small>kA</small></span>
                        </div>
                      )}
                      {toFault?.ikss_ka != null && (
                        <div className="fact">
                          <span>To bus I″k</span>
                          <span>{fixed(toFault.ikss_ka, 2)}<small>kA</small></span>
                        </div>
                      )}
                    </div>
                  )}
                  <div className="tr-facts">
                    <div className="fact">
                      <span>Line impedance</span>
                      <span>{totals.impedance_ohm.toFixed(3)}<small> Ω</small></span>
                    </div>
                    <div className="fact">
                      <span>Charging MVAr</span>
                      <span>{totals.charging_mvar.toFixed(2)}<small> MVAr</small></span>
                    </div>
                    <div className="fact">
                      <span>Combined rating</span>
                      <span>{totals.combined_current_ka.toFixed(3)}<small> kA</small></span>
                    </div>
                  </div>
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
                <p className="tr-note">No cable types found in this standards pack.</p>
              )}
              {catState === "ready" && catRecords.length > 0 && (
                <>
                  <div className="tr-cat-filters">
                    <input
                      type="search"
                      aria-label="Filter cable types"
                      placeholder="Search name or id…"
                      value={catQuery}
                      onChange={(event) => setCatQuery(event.target.value)}
                    />
                    <select
                      aria-label="Conductor"
                      value={conductorFilter}
                      onChange={(event) => setConductorFilter(event.target.value)}
                    >
                      <option value="any">Any conductor</option>
                      <option value="CU">Copper</option>
                      <option value="AL">Aluminium</option>
                    </select>
                    <select
                      aria-label="Cores"
                      value={coresFilter}
                      onChange={(event) => setCoresFilter(event.target.value)}
                    >
                      <option value="any">Any cores</option>
                      {coreOptions.map((cores) => (
                        <option key={cores} value={String(cores)}>{cores} core{cores === 1 ? "" : "s"}</option>
                      ))}
                    </select>
                    <select
                      aria-label="Minimum current"
                      value={minCurrentFilter}
                      onChange={(event) => setMinCurrentFilter(event.target.value)}
                    >
                      <option value="any">Any current</option>
                      {currentOptions.map((current) => (
                        <option key={current} value={String(current)}>≥ {current.toFixed(3)} kA</option>
                      ))}
                    </select>
                    <select
                      aria-label="Rated voltage"
                      value={voltageFilter}
                      onChange={(event) => setVoltageFilter(event.target.value)}
                    >
                      <option value="any">Any voltage</option>
                      {voltageOptions.map((voltage) => (
                        <option key={voltage} value={String(voltage)}>{voltage} kV</option>
                      ))}
                    </select>
                    <label className="tr-cat-check">
                      <input
                        type="checkbox"
                        checked={fitVoltages}
                        onChange={(event) => setFitVoltages(event.target.checked)}
                      />
                      <span>Only types that fit the line voltage</span>
                    </label>
                  </div>

                  {catFiltered.length === 0 ? (
                    <div className="tr-cat-empty">
                      {fitVoltages && catMatchingBase.length > 0 ? (
                        <>
                          <p>No types match the line voltage.</p>
                          <button type="button" className="toolbar-btn" onClick={() => setFitVoltages(false)}>
                            Show all types
                          </button>
                        </>
                      ) : (
                        <p>No cables match your filters.</p>
                      )}
                    </div>
                  ) : (
                    <div className="tr-cat-table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th />
                            <th>Name</th>
                            <th>Size / cores</th>
                            <th>R / X / C</th>
                            <th>Rating</th>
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
                                onClick={() => choosePicked(id)}
                              >
                                <td>
                                  <input
                                    type="radio"
                                    name="line-catalogue-choice"
                                    aria-label={String(rec.name ?? id)}
                                    checked={selected}
                                    onChange={() => choosePicked(id)}
                                  />
                                </td>
                                <td>{String(rec.name ?? id)}</td>
                                <td>
                                  {rec.size_mm2 != null ? `${rec.size_mm2} mm²` : "—"}
          {" "}
          {rec.cores != null ? `${rec.cores} C` : ""}
                                </td>
                                <td>
                                  {rec.r_ohm_per_km != null && rec.x_ohm_per_km != null && rec.c_nf_per_km != null
                                    ? `${rec.r_ohm_per_km} / ${rec.x_ohm_per_km} / ${rec.c_nf_per_km}`
                                    : "—"}
                                </td>
                                <td>{formatAmpacity(rec)}</td>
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
                        Earth-fault data is not in the catalogue. The current values stay; check them.
                      </p>
                      {hasTwoRatings && (
                        <div className="tr-cat-filters">
                          <label className="tr-cat-check">
                            <span>Rating basis</span>
                            <select
                              aria-label="Cable rating basis"
                              value={basis}
                              onChange={(event) => {
                                basisTouched.current = true;
                                setBasis(event.target.value as CatalogueBasis);
                              }}
                            >
                              <option value="ground">Ground</option>
                              <option value="air">Air</option>
                              <option value="auto">Catalogue (lower)</option>
                            </select>
                          </label>
                          <span className="tr-note">
                            {pickedRecord.ampacity_ground_a != null && pickedRecord.ampacity_air_a != null
                              ? `Ground ${pickedRecord.ampacity_ground_a} A / air ${pickedRecord.ampacity_air_a} A`
                              : "Datasheet ratings"}{" "}
                            · chosen {pickedMaxIk === null ? "—" : `${pickedMaxIk.toFixed(3)} kA`}
                          </span>
                        </div>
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

/** The draft item is a plain record; this reads a field without pulling in the transformer helper. */
function parseLineValue(def: FieldDef, raw: string | boolean): unknown {
  if (def.kind === "flag") return Boolean(raw);
  const text = String(raw);
  if (def.kind === "number" || def.kind === "integer") {
    if (text.trim() === "") return null;
    const num = Number(text.trim());
    return Number.isFinite(num) ? num : text;
  }
  return text;
}