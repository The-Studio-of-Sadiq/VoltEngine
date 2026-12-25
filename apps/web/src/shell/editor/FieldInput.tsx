import { formatPreviewValue } from "../../model/draft";
import { sortBusIdsBarFirst } from "../../model/busbarTemplates";
import type { FieldDef } from "../../model/fields";
import type { Bus } from "../../model/voltgrid";

export function FieldInput({
  def,
  idPrefix,
  value,
  error,
  diff,
  buses,
  onFocus,
  onChange,
}: {
  def: FieldDef;
  idPrefix: string;
  value: string | boolean | undefined;
  error?: string;
  diff?: { type: unknown };
  buses: Bus[];
  onFocus: (key: string) => void;
  onChange: (key: string, value: string | boolean) => void;
}) {
  const inputId = `${idPrefix}-f-${def.key}`;
  const errorId = `${idPrefix}-e-${def.key}`;

  return (
    <div className={`tr-field${def.key === "name" ? " wide" : ""}`}>
      <label htmlFor={inputId}>{def.label}</label>
      {def.kind === "bus" ? (
        <select
          id={inputId}
          value={String(value ?? "")}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          onFocus={() => onFocus(def.key)}
          onChange={(event) => onChange(def.key, event.target.value)}
        >
          {!buses.some((bus) => bus.id === value) && String(value ?? "") !== "" && (
            <option value={String(value)}>{String(value)}</option>
          )}
          {(() => {
            const byId = new Map(buses.map((b) => [b.id, b]));
            return sortBusIdsBarFirst(buses).map((id) => {
              const bus = byId.get(id)!;
              return (
                <option key={bus.id} value={bus.id}>
                  {bus.name ? `${bus.name} (${bus.id})` : bus.id}
                </option>
              );
            });
          })()}
        </select>
      ) : def.kind === "choice" ? (
        <select
          id={inputId}
          value={String(value ?? "")}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          onFocus={() => onFocus(def.key)}
          onChange={(event) => onChange(def.key, event.target.value)}
        >
          {def.options && !def.options.some(([id]) => id === value) && String(value ?? "") !== "" && (
            <option value={String(value)}>{String(value)}</option>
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
            checked={Boolean(value)}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? errorId : undefined}
            onFocus={() => onFocus(def.key)}
            onChange={(event) => onChange(def.key, event.target.checked)}
          />
          <span>{value ? (def.flagLabels?.[0] ?? "In service") : (def.flagLabels?.[1] ?? "Out of service")}</span>
        </label>
      ) : (
        <div className={`tr-input-wrap${error ? " invalid" : ""}`}>
          <input
            id={inputId}
            type="text"
            inputMode={def.kind === "number" || def.kind === "integer" ? "decimal" : undefined}
            value={String(value ?? "")}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? errorId : undefined}
            onFocus={() => onFocus(def.key)}
            onChange={(event) => onChange(def.key, event.target.value)}
          />
          {def.unit && <small>{def.unit}</small>}
        </div>
      )}
      {error && <div id={errorId} className="tr-field-error">{error}</div>}
      {diff && <div className="tr-field-type">Type: {formatPreviewValue(def, diff.type)}</div>}
    </div>
  );
}
