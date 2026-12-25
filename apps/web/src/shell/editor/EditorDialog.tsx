import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useApp } from "../../app/controller";
import { applyMapped, buildDraft, draftAsItem, draftPatch, type Draft } from "../../model/draft";
import { CataloguePicker } from "./CataloguePicker";
import { FieldInput } from "./FieldInput";
import type { EditorContext, EditorDialogProps } from "./types";

export function EditorDialog<T extends { id: string; catalog_ref?: string | null; reliability?: unknown }>({
  item,
  dialogClassName,
  idPrefix,
  tabsLabel,
  tabs,
  fields,
  readField,
  check,
  onSave,
  onFieldChange,
  catalogue,
  renderTabExtras,
  renderResults,
}: EditorDialogProps<T>) {
  const { closeEditor, grid, loadCatalogue } = useApp();
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const opener = useRef(document.activeElement as HTMLElement | null);

  const fieldByKey = useMemo(() => new Map(fields.map((def) => [def.key, def])), [fields]);
  const initial = useMemo(() => buildDraft(item, fields, readField), [fields, item, readField]);
  const [draft, setDraft] = useState<Draft>(initial);
  const [activeTab, setActiveTab] = useState<string>(tabs[0] ?? "");
  const [focusedKey, setFocusedKey] = useState<string>("name");
  const [view, setView] = useState<"tabs" | "catalogue">("tabs");

  const [catState, setCatState] = useState<"loading" | "ready" | "failed">("loading");
  const [catRecords, setCatRecords] = useState<Record<string, unknown>[]>([]);
  const [catLoadTick, setCatLoadTick] = useState(0);
  const [catQuery, setCatQuery] = useState("");
  const [fitVoltages, setFitVoltages] = useState(true);
  const [pickedId, setPickedId] = useState<string | null>(item.catalog_ref ?? null);

  const catalogueRef = useRef(catalogue);
  catalogueRef.current = catalogue;

  const close = useCallback(() => {
    closeEditor();
    opener.current?.focus?.();
  }, [closeEditor]);

  useEffect(() => {
    dialogRef.current?.querySelector<HTMLElement>(".tr-body input")?.focus();
  }, []);

  // The button that switched views is gone. Without focus in here, keys such as Delete would reach the drawing.
  const showView = (next: "tabs" | "catalogue") => { setView(next); dialogRef.current?.focus(); };

  const catalogueKind = catalogue?.kind;
  useEffect(() => {
    if (!catalogueKind) return;
    let cancelled = false;
    setCatState("loading");
    void loadCatalogue(catalogueKind).then(
      (hits) => {
        if (cancelled) return;
        const current = catalogueRef.current;
        const sorted = current ? [...hits].sort(current.sort) : [...hits];
        setCatRecords(sorted);
        setCatState("ready");
        current?.onRecordsLoaded?.(sorted);
      },
      () => {
        if (cancelled) return;
        setCatState("failed");
      },
    );
    return () => { cancelled = true; };
  }, [catLoadTick, catalogueKind, loadCatalogue]);

  const buses = grid.buses ?? [];
  const shownTab = tabs.includes(activeTab) ? activeTab : (tabs[0] ?? "");

  const draftItem = useMemo(() => draftAsItem(draft, fields), [draft, fields]);
  const { errors, warnings } = useMemo(() => check(draftItem, buses, grid), [buses, check, draftItem, grid]);
  const hasErrors = Object.keys(errors).length > 0;

  const changedPatch = useMemo(
    () => draftPatch(draft, initial, fields, item.reliability),
    [draft, fields, initial, item.reliability],
  );

  const activeRecord = useMemo(
    () => (draft.catalog_ref ? catRecords.find((entry) => entry.id === draft.catalog_ref) ?? null : null),
    [catRecords, draft.catalog_ref],
  );
  const activeDiffs = useMemo(
    () => (catalogue && activeRecord ? catalogue.changedFromCatalogue(draftItem, activeRecord) : []),
    [activeRecord, catalogue, draftItem],
  );
  const diffByKey = useMemo(
    () => new Map(activeDiffs.map((diff) => [diff.key, diff])),
    [activeDiffs],
  );

  const setField = useCallback((key: string, value: string | boolean) => {
    setDraft((prev) => {
      const base = { ...prev.values, [key]: value };
      const nextValues = onFieldChange ? onFieldChange(base, key, value) : base;
      return { ...prev, values: nextValues };
    });
  }, [onFieldChange]);

  const handleSave = () => {
    if (hasErrors || !changedPatch.changed) return;
    onSave(changedPatch.patch);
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
    () => fields.filter((def) => def.tab === shownTab),
    [fields, shownTab],
  );
  const focusedDef = useMemo(() => {
    const found = fieldByKey.get(focusedKey);
    return found && found.tab === shownTab ? found : tabFields[0];
  }, [fieldByKey, focusedKey, shownTab, tabFields]);

  const tabErrors = useMemo(() => {
    const set = new Set<string>();
    for (const key of Object.keys(errors)) {
      const def = fieldByKey.get(key);
      if (def) set.add(def.tab);
    }
    return set;
  }, [errors, fieldByKey]);

  const catMatchingBase = useMemo(() => {
    if (!catalogue) return [];
    const needle = catQuery.trim().toLowerCase();
    return catRecords.filter((rec) => {
      if (needle) {
        const hay = `${String(rec.name ?? "")} ${String(rec.id ?? "")}`.toLowerCase();
        if (!hay.includes(needle)) return false;
      }
      return catalogue.matchesFilters ? catalogue.matchesFilters(rec) : true;
    });
  }, [catQuery, catRecords, catalogue]);

  const catFiltered = useMemo(() => {
    if (!catalogue) return [];
    if (!fitVoltages || !catalogue.fitsVoltage) return catMatchingBase;
    return catMatchingBase.filter((rec) => catalogue.fitsVoltage!(rec, draft, buses));
  }, [buses, catMatchingBase, catalogue, draft, fitVoltages]);

  const pickedRecord = useMemo(
    () => (pickedId ? catFiltered.find((rec) => rec.id === pickedId) ?? null : null),
    [catFiltered, pickedId],
  );
  const applyError = useMemo(
    () => (pickedRecord && catalogue?.canApply ? catalogue.canApply(pickedRecord, catalogue.previewRating ?? null, draftItem) : null),
    [catalogue, draftItem, pickedRecord],
  );

  const handlePickRecord = (rec: Record<string, unknown>) => {
    const id = String(rec.id ?? "");
    setPickedId(id);
    catalogue?.onPickRecord?.(rec);
  };

  const applyPickedType = () => {
    if (!pickedRecord || !catalogue || applyError) return;
    const mapped = catalogue.fromCatalogue(pickedRecord, catalogue.previewRating ?? null);
    setDraft((prev) => applyMapped(prev, mapped, fields));
    showView("tabs");
  };

  const titleName = String(draft.values.name || "").trim() || item.id;
  const ctx: EditorContext<T> = {
    item,
    draft,
    draftItem,
    buses,
    changed: changedPatch.changed,
    setField,
  };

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
        className={`equipment-dialog${dialogClassName ? ` ${dialogClassName}` : ""}`}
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
          {catalogue && (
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
          )}
          {view === "tabs" && (
            <div className="tr-tabs" role="tablist" aria-label={tabsLabel}>
              {tabs.map((tab, index) => {
                const selected = shownTab === tab;
                const hasTabError = tabErrors.has(tab);
                return (
                  <button
                    key={tab}
                    ref={(el) => { tabRefs.current[index] = el; }}
                    type="button"
                    role="tab"
                    id={`${idPrefix}-tab-${tab}`}
                    className="view-tab"
                    aria-selected={selected}
                    aria-current={selected ? "page" : undefined}
                    aria-controls={`${idPrefix}-panel-${tab}`}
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
            <div role="tabpanel" id={`${idPrefix}-panel-${shownTab}`} aria-labelledby={`${idPrefix}-tab-${shownTab}`}>
              {shownTab !== "Results" ? (
                <>
                  <div className="tr-field-grid">
                    {tabFields.map((def) => (
                      <FieldInput
                        key={def.key}
                        def={def}
                        idPrefix={idPrefix}
                        value={draft.values[def.key]}
                        error={errors[def.key]}
                        diff={diffByKey.get(def.key)}
                        buses={buses}
                        onFocus={setFocusedKey}
                        onChange={setField}
                      />
                    ))}
                  </div>

                  {renderTabExtras?.(shownTab, ctx)}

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
                  {renderResults?.(ctx)}
                </div>
              )}
            </div>
          ) : (
            catalogue && (
              <CataloguePicker
                config={catalogue}
                catState={catState}
                catRecords={catRecords}
                catMatchingBase={catMatchingBase}
                catFiltered={catFiltered}
                pickedId={pickedId}
                pickedRecord={pickedRecord}
                catQuery={catQuery}
                fitVoltages={fitVoltages}
                draft={draft}
                draftItem={draftItem}
                fields={fields}
                readField={readField}
                onQueryChange={setCatQuery}
                onFitVoltagesChange={setFitVoltages}
                onPick={handlePickRecord}
                onRetry={() => setCatLoadTick((n) => n + 1)}
                applyError={applyError}
              />
            )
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
                disabled={!pickedRecord || applyError != null}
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
