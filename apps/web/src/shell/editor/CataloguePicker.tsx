import { useMemo } from "react";
import { previewRows, type Draft } from "../../model/draft";
import type { FieldDef } from "../../model/fields";
import type { CatalogueConfig } from "./types";

export function CataloguePicker({
  config,
  catState,
  catRecords,
  catMatchingBase,
  catFiltered,
  pickedId,
  pickedRecord,
  catQuery,
  fitVoltages,
  draft,
  draftItem,
  fields,
  readField,
  onQueryChange,
  onFitVoltagesChange,
  onPick,
  onRetry,
  applyError,
}: {
  config: CatalogueConfig;
  catState: "loading" | "ready" | "failed";
  catRecords: Record<string, unknown>[];
  catMatchingBase: Record<string, unknown>[];
  catFiltered: Record<string, unknown>[];
  pickedId: string | null;
  pickedRecord: Record<string, unknown> | null;
  catQuery: string;
  fitVoltages: boolean;
  draft: Draft;
  draftItem: Record<string, unknown>;
  fields: FieldDef[];
  readField: (item: Record<string, unknown>, def: FieldDef) => unknown;
  onQueryChange: (query: string) => void;
  onFitVoltagesChange: (fit: boolean) => void;
  onPick: (record: Record<string, unknown>) => void;
  onRetry: () => void;
  applyError: string | null;
}) {
  const mapped = useMemo(
    () => (pickedRecord ? config.fromCatalogue(pickedRecord, config.previewRating ?? null) : null),
    [config, pickedRecord],
  );
  const ratingRange = pickedRecord ? (config.ratingRange?.(pickedRecord) ?? null) : null;

  const previewDiffs = useMemo(() => {
    if (!mapped) return [];
    return previewRows(mapped, draftItem, fields, readField);
  }, [draftItem, fields, mapped, readField]);

  return (
    <div className="tr-catalogue">
      {catState === "loading" && <p className="tr-note">Loading catalogue…</p>}
      {catState === "failed" && (
        <div className="tr-cat-empty">
          <p>The catalogue could not be loaded. Check that the solver is running.</p>
          <button type="button" className="toolbar-btn" onClick={onRetry}>
            Try again
          </button>
        </div>
      )}
      {catState === "ready" && catRecords.length === 0 && (
        <p className="tr-note">{config.emptyPackText}</p>
      )}
      {catState === "ready" && catRecords.length > 0 && (
        <>
          <div className="tr-cat-filters">
            <input
              type="search"
              aria-label={config.searchLabel}
              placeholder="Search name or id…"
              value={catQuery}
              onChange={(event) => onQueryChange(event.target.value)}
            />
            {config.renderFilters?.(catRecords)}
            <label className="tr-cat-check">
              <input
                type="checkbox"
                checked={fitVoltages}
                onChange={(event) => onFitVoltagesChange(event.target.checked)}
              />
              <span>{config.fitVoltagesLabel}</span>
            </label>
          </div>

          {catFiltered.length === 0 ? (
            <div className="tr-cat-empty">
              {fitVoltages && catMatchingBase.length > 0 ? (
                <>
                  <p>{config.noVoltageMatchText}</p>
                  <button type="button" className="toolbar-btn" onClick={() => onFitVoltagesChange(false)}>
                    Show all types
                  </button>
                </>
              ) : (
                <p>{config.noMatchText}</p>
              )}
            </div>
          ) : (
            <div className="tr-cat-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th />
                    {config.columns.map((col) => (
                      <th key={col.header} className={col.align === "right" ? "r" : undefined}>{col.header}</th>
                    ))}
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
                        onClick={() => onPick(rec)}
                      >
                        <td>
                          <input
                            type="radio"
                            name={config.radioName}
                            aria-label={String(rec.name ?? id)}
                            checked={selected}
                            onChange={() => onPick(rec)}
                          />
                        </td>
                        {config.columns.map((col) => (
                          <td key={col.header} className={col.align === "right" ? "r" : undefined}>
                            {col.cell(rec)}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {pickedRecord && (
            <div className="tr-cat-preview">
              {ratingRange && (
                <div className="tr-cat-filters">
                  <label className="tr-cat-check">
                    <span>Rated current (A)</span>
                    <input
                      type="number"
                      min={ratingRange[0]}
                      max={ratingRange[1]}
                      step="1"
                      value={config.previewRating ?? ""}
                      aria-label="Rated current in amperes"
                      onChange={(event) =>
                        config.onPreviewRatingChange?.(event.target.value === "" ? null : Number(event.target.value))
                      }
                    />
                  </label>
                  <span className="tr-note">Range {ratingRange[0]}–{ratingRange[1]} A</span>
                </div>
              )}
              {applyError && <p className="warning">{applyError}</p>}
              {config.renderPreviewNotes?.(pickedRecord, mapped ?? {}, draft)}
              {config.renderPreviewControls?.(pickedRecord)}
              {applyError == null && previewDiffs.length > 0 ? (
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
              ) : applyError == null ? (
                <p className="tr-note">All mapped values already match this type.</p>
              ) : (
                <p className="tr-note">Choose a rating inside the range to see the change.</p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
