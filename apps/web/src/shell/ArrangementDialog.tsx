import { useMemo, useRef, useState } from "react";
import { useApp } from "../app/controller";
import {
  ARRANGEMENT_LIMITS,
  arrangementNamePrefix,
  countArrangement,
  defaultArrangementPrefix,
  defaultArrangementVoltage,
  type ArrangementKind,
  type ArrangementOptions,
  type BaysPoint,
} from "../model/busbarTemplates";
import { useEditor } from "../store";
import { DiagramDialog } from "./DiagramDialog";

/** Session-only memory of the user's last arrangement choices. */
let lastSessionOptions: Partial<ArrangementOptions> | null = null;

type ChoiceSpec = {
  kind: ArrangementKind;
  title: string;
  desc: string;
};

const CHOICES: ChoiceSpec[] = [
  {
    kind: "single",
    title: "Single busbar",
    desc: "One bar, or two sections. Lowest cost; a bar fault stops every circuit on that section.",
  },
  {
    kind: "double",
    title: "Double busbar",
    desc: "Two bars with selector switches. Move circuits between bars when both are in service.",
  },
  {
    kind: "breaker_and_a_half",
    title: "Breaker and a half",
    desc: "Three breakers share each pair of circuits. Isolate one while both circuits stay fed.",
  },
  {
    kind: "ring",
    title: "Ring",
    desc: "Closed loop of breakers. Any one breaker can be out with every circuit still fed.",
  },
];

function ArrangementSchematic({ kind }: { kind: ArrangementKind }) {
  if (kind === "single") {
    return (
      <svg className="arrangement-pic" viewBox="0 0 88 44" aria-hidden="true">
        <line x1="10" y1="10" x2="78" y2="10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
        {[24, 44, 64].map((x) => (
          <g key={x}>
            <line x1={x} y1="10" x2={x} y2="38" stroke="currentColor" strokeWidth="1.5" />
            <rect x={x - 3.5} y="19" width="7" height="7" fill="var(--panel)" stroke="currentColor" strokeWidth="1.4" />
            <circle cx={x} cy="38" r="2.2" fill="currentColor" />
          </g>
        ))}
      </svg>
    );
  }
  if (kind === "double") {
    return (
      <svg className="arrangement-pic" viewBox="0 0 88 44" aria-hidden="true">
        <line x1="8" y1="8" x2="80" y2="8" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" />
        <line x1="8" y1="17" x2="80" y2="17" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" />
        <line x1="44" y1="8" x2="44" y2="17" stroke="currentColor" strokeWidth="1.4" />
        <rect x="41" y="10" width="6" height="5" fill="var(--panel)" stroke="currentColor" strokeWidth="1.2" />
        {[22, 66].map((x) => (
          <g key={x}>
            <line x1={x - 6} y1="8" x2={x - 6} y2="27" stroke="currentColor" strokeWidth="1.3" />
            <line x1={x + 6} y1="17" x2={x + 6} y2="27" stroke="currentColor" strokeWidth="1.3" />
            <line x1={x - 6} y1="27" x2={x + 6} y2="27" stroke="currentColor" strokeWidth="1.3" />
            <line x1={x} y1="27" x2={x} y2="39" stroke="currentColor" strokeWidth="1.4" />
            <rect x={x - 3.5} y="29.5" width="7" height="6" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
            <circle cx={x} cy="39" r="2" fill="currentColor" />
          </g>
        ))}
      </svg>
    );
  }
  if (kind === "breaker_and_a_half") {
    return (
      <svg className="arrangement-pic" viewBox="0 0 88 44" aria-hidden="true">
        <line x1="10" y1="8" x2="78" y2="8" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" />
        <line x1="10" y1="17" x2="78" y2="17" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" />
        <line x1="26" y1="8" x2="26" y2="34" stroke="currentColor" strokeWidth="1.4" />
        <line x1="62" y1="17" x2="62" y2="34" stroke="currentColor" strokeWidth="1.4" />
        <line x1="26" y1="34" x2="62" y2="34" stroke="currentColor" strokeWidth="1.4" />
        <rect x="22.5" y="21" width="7" height="6" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
        <rect x="40.5" y="31" width="7" height="6" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
        <rect x="58.5" y="21" width="7" height="6" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
        <circle cx="26" cy="34" r="2.2" fill="currentColor" />
        <circle cx="62" cy="34" r="2.2" fill="currentColor" />
        <line x1="26" y1="34" x2="26" y2="41" stroke="currentColor" strokeWidth="1.3" />
        <line x1="62" y1="34" x2="62" y2="41" stroke="currentColor" strokeWidth="1.3" />
      </svg>
    );
  }
  return (
    <svg className="arrangement-pic" viewBox="0 0 88 44" aria-hidden="true">
      <rect x="20" y="9" width="48" height="26" fill="none" stroke="currentColor" strokeWidth="1.5" />
      {[[20, 9], [68, 9], [68, 35], [20, 35]].map(([cx, cy], i) => (
        <circle key={i} cx={cx} cy={cy} r="2.3" fill="currentColor" />
      ))}
      <rect x="40.5" y="5.5" width="7" height="7" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
      <rect x="40.5" y="31.5" width="7" height="7" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
      <rect x="16.5" y="18.5" width="7" height="7" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
      <rect x="64.5" y="18.5" width="7" height="7" fill="var(--panel)" stroke="currentColor" strokeWidth="1.3" />
    </svg>
  );
}

function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

export function ArrangementDialog() {
  const { arrangementOpen, setArrangementOpen } = useApp();
  if (!arrangementOpen) return null;
  return <ArrangementForm onClose={() => {
    setArrangementOpen(false);
    requestAnimationFrame(() => document.getElementById("arrangement-button")?.focus());
  }} />;
}

function ArrangementForm({ onClose }: { onClose: () => void }) {
  const grid = useEditor((state) => state.grid);
  const selectedId = useEditor((state) => state.selectedId);
  const activeDiagram = useEditor((state) => state.activeDiagram);
  const setPendingArrangement = useEditor((state) => state.setPendingArrangement);

  const ownerSubstation = useMemo(
    () => (activeDiagram ? (grid.substations ?? []).find((s) => s.diagram_id === activeDiagram) ?? null : null),
    [activeDiagram, grid.substations],
  );

  const initialKind: ArrangementKind = lastSessionOptions?.kind ?? "single";
  const initialCount = lastSessionOptions?.count != null
    ? Math.max(ARRANGEMENT_LIMITS[initialKind].min, Math.min(ARRANGEMENT_LIMITS[initialKind].max, lastSessionOptions.count))
    : ARRANGEMENT_LIMITS[initialKind].defaultCount;

  const defaultKv = defaultArrangementVoltage(grid, selectedId);
  const initialKv = defaultKv;

  const [kind, setKind] = useState<ArrangementKind>(initialKind);
  const [name, setName] = useState(() => defaultArrangementPrefix(grid));
  const [vnKvText, setVnKvText] = useState(() => String(initialKv));
  const [countText, setCountText] = useState(() => String(initialCount));
  const [sections, setSections] = useState<1 | 2>(lastSessionOptions?.sections ?? 1);
  const [sectionBreakerClosed, setSectionBreakerClosed] = useState(lastSessionOptions?.sectionBreakerClosed ?? false);
  const [couplerClosed, setCouplerClosed] = useState(lastSessionOptions?.couplerClosed ?? true);
  const [bayBars, setBayBars] = useState<Array<1 | 2>>(() =>
    Array.from({ length: 20 }, (_, i) => lastSessionOptions?.bayBars?.[i] ?? (i % 2 === 0 ? 1 : 2)),
  );
  const [disconnectors, setDisconnectors] = useState(lastSessionOptions?.disconnectors ?? false);
  const [baysPoint, setBaysPoint] = useState<BaysPoint>(lastSessionOptions?.baysPoint ?? "down");
  const [ratedCurrentText, setRatedCurrentText] = useState("");
  const [ratedBreakingText, setRatedBreakingText] = useState("");
  const [ratedMakingText, setRatedMakingText] = useState("");
  const [makeSubstation, setMakeSubstation] = useState(() =>
    ownerSubstation ? true : (lastSessionOptions?.makeSubstation ?? false),
  );
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [submitted, setSubmitted] = useState(false);

  const nameRef = useRef<HTMLInputElement>(null);
  const kvRef = useRef<HTMLInputElement>(null);
  const countRef = useRef<HTMLInputElement>(null);
  const currentRef = useRef<HTMLInputElement>(null);
  const breakingRef = useRef<HTMLInputElement>(null);
  const makingRef = useRef<HTMLInputElement>(null);

  const limit = ARRANGEMENT_LIMITS[kind];

  const handleKindChange = (nextKind: ArrangementKind) => {
    setKind(nextKind);
    const nextLimit = ARRANGEMENT_LIMITS[nextKind];
    const parsed = Number(countText);
    if (!Number.isInteger(parsed) || parsed < nextLimit.min || parsed > nextLimit.max) {
      setCountText(String(nextLimit.defaultCount));
    }
  };

  const parseOptionalPos = (raw: string): { value: number | null; valid: boolean } => {
    const trimmed = raw.trim();
    if (!trimmed) return { value: null, valid: true };
    const num = Number(trimmed);
    return Number.isFinite(num) && num > 0 ? { value: num, valid: true } : { value: null, valid: false };
  };

  const trimmedName = name.trim();
  const parsedKv = Number(vnKvText.trim());
  const parsedCount = Number(countText.trim());
  const optCurrent = parseOptionalPos(ratedCurrentText);
  const optBreaking = parseOptionalPos(ratedBreakingText);
  const optMaking = parseOptionalPos(ratedMakingText);

  const errors: Record<string, string> = {};
  if (!trimmedName) errors.name = "Enter a name.";
  if (!vnKvText.trim() || !Number.isFinite(parsedKv) || parsedKv <= 0) {
    errors.vnKv = "Enter a positive voltage in kV.";
  }
  if (!countText.trim() || !Number.isInteger(parsedCount) || parsedCount < limit.min || parsedCount > limit.max) {
    errors.count = `Enter a whole number from ${limit.min} to ${limit.max}.`;
  }
  if (!optCurrent.valid) errors.ratedCurrent = "Enter a positive current in A.";
  if (!optBreaking.valid) errors.ratedBreaking = "Enter a positive breaking capacity in kA.";
  if (!optMaking.valid) errors.ratedMaking = "Enter a positive making capacity in kA.";
  else if (optBreaking.value != null && optMaking.value != null && optMaking.value < optBreaking.value) {
    errors.ratedMaking = "Making capacity cannot be below breaking capacity.";
  }

  const showErr = (field: string) => (submitted || touched[field]) && errors[field];

  const previewCount = Number.isInteger(parsedCount)
    ? Math.max(limit.min, Math.min(limit.max, parsedCount))
    : limit.defaultCount;

  const previewOptions: ArrangementOptions = useMemo(
    () => ({
      kind,
      name: trimmedName || "A",
      vnKv: Number.isFinite(parsedKv) && parsedKv > 0 ? parsedKv : 11,
      count: previewCount,
      sections: kind === "single" ? sections : undefined,
      sectionBreakerClosed: kind === "single" && sections === 2 ? sectionBreakerClosed : undefined,
      couplerClosed: kind === "double" ? couplerClosed : undefined,
      bayBars: kind === "double" ? bayBars.slice(0, previewCount) : undefined,
      disconnectors,
      baysPoint: kind === "ring" ? undefined : baysPoint,
      ratedCurrentA: optCurrent.value,
      ratedBreakingKa: optBreaking.value,
      ratedMakingKa: optMaking.value,
      makeSubstation,
    }),
    [
      bayBars,
      baysPoint,
      couplerClosed,
      disconnectors,
      kind,
      makeSubstation,
      optBreaking.value,
      optCurrent.value,
      optMaking.value,
      parsedKv,
      previewCount,
      sectionBreakerClosed,
      sections,
      trimmedName,
    ],
  );

  const counts = useMemo(() => countArrangement(previewOptions), [previewOptions]);
  const finalNamePrefix = useMemo(() => arrangementNamePrefix(grid, previewOptions), [grid, previewOptions]);
  const liveLine = [
    plural(counts.busbars, "busbar"),
    plural(counts.connectionPoints, "connection point"),
    plural(counts.breakers, "breaker"),
    plural(counts.disconnectors, "disconnector"),
  ].filter((_, index) => [counts.busbars, counts.connectionPoints, counts.breakers, counts.disconnectors][index] > 0).join(", ");

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    setSubmitted(true);
    if (Object.keys(errors).length > 0) {
      if (errors.name) nameRef.current?.focus();
      else if (errors.vnKv) kvRef.current?.focus();
      else if (errors.count) countRef.current?.focus();
      else if (errors.ratedCurrent) currentRef.current?.focus();
      else if (errors.ratedBreaking) breakingRef.current?.focus();
      else if (errors.ratedMaking) makingRef.current?.focus();
      return;
    }

    const finalOptions: ArrangementOptions = {
      ...previewOptions,
      name: trimmedName,
      vnKv: parsedKv,
      count: parsedCount,
    };
    if (ownerSubstation) {
      const remembered: Partial<ArrangementOptions> = { ...finalOptions };
      delete remembered.makeSubstation;
      lastSessionOptions = remembered;
    } else {
      const remembered: Partial<ArrangementOptions> = { ...finalOptions };
      delete remembered.vnKv;
      delete remembered.ratedCurrentA;
      delete remembered.ratedBreakingKa;
      delete remembered.ratedMakingKa;
      lastSessionOptions = remembered;
    }
    setPendingArrangement(finalOptions);
    onClose();
    requestAnimationFrame(() => {
      document.querySelector<HTMLElement>(".canvas-wrap")?.focus();
    });
  };

  return (
    <DiagramDialog
      title="Place a busbar arrangement"
      className="diagram-dialog arrangement-dialog"
      onClose={onClose}
      onSubmit={handleSubmit}
      footer={
        <>
          <span className="arrangement-counts" role="status">{liveLine}</span>
          {finalNamePrefix !== trimmedName && <span className="arrangement-counts" role="status">Items will use “{finalNamePrefix}”.</span>}
          <button type="button" className="toolbar-btn" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="primary-button">
            Place
          </button>
        </>
      }
    >
      <fieldset className="arrangement-choices">
        <legend>Arrangement</legend>
        {CHOICES.map((choice) => (
          <label
            key={choice.kind}
            className={`arrangement-choice${kind === choice.kind ? " active" : ""}`}
          >
            <input
              type="radio"
              name="arrangement-kind"
              value={choice.kind}
              checked={kind === choice.kind}
              onChange={() => handleKindChange(choice.kind)}
            />
            <ArrangementSchematic kind={choice.kind} />
            <span className="arrangement-choice-text">
              <strong>{choice.title}</strong>
              <small>{choice.desc}</small>
            </span>
          </label>
        ))}
      </fieldset>

      <div className="arrangement-row-3">
        <div className="tr-field">
          <label htmlFor="arr-name">Name prefix</label>
          <div className={`tr-input-wrap${showErr("name") ? " invalid" : ""}`}>
            <input
              ref={nameRef}
              id="arr-name"
              type="text"
              maxLength={64}
              value={name}
              aria-invalid={showErr("name") ? true : undefined}
              aria-describedby={showErr("name") ? "arr-name-err" : undefined}
              onChange={(e) => setName(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, name: true }))}
            />
          </div>
          {showErr("name") && <div id="arr-name-err" className="tr-field-error">{errors.name}</div>}
        </div>

        <div className="tr-field">
          <label htmlFor="arr-kv">Voltage</label>
          <div className={`tr-input-wrap${showErr("vnKv") ? " invalid" : ""}`}>
            <input
              ref={kvRef}
              id="arr-kv"
              type="text"
              inputMode="decimal"
              value={vnKvText}
              aria-invalid={showErr("vnKv") ? true : undefined}
              aria-describedby={showErr("vnKv") ? "arr-kv-err" : undefined}
              onChange={(e) => setVnKvText(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, vnKv: true }))}
            />
            <small>kV</small>
          </div>
          {showErr("vnKv") && <div id="arr-kv-err" className="tr-field-error">{errors.vnKv}</div>}
        </div>

        <div className="tr-field">
          <label htmlFor="arr-count">{limit.unit}</label>
          <div className={`tr-input-wrap${showErr("count") ? " invalid" : ""}`}>
            <input
              ref={countRef}
              id="arr-count"
              type="number"
              min={limit.min}
              max={limit.max}
              step="1"
              value={countText}
              aria-invalid={showErr("count") ? true : undefined}
              aria-describedby={showErr("count") ? "arr-count-err" : undefined}
              onChange={(e) => setCountText(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, count: true }))}
            />
          </div>
          {showErr("count") && <div id="arr-count-err" className="tr-field-error">{errors.count}</div>}
        </div>
      </div>

      {kind === "single" && (
        <div className={sections === 2 ? "arrangement-row-3" : "arrangement-row-2"}>
          <div className="tr-field">
            <label htmlFor="arr-sections">Sections</label>
            <select
              id="arr-sections"
              value={sections}
              onChange={(e) => setSections(Number(e.target.value) === 2 ? 2 : 1)}
            >
              <option value={1}>1 section</option>
              <option value={2}>2 sections</option>
            </select>
          </div>
          {sections === 2 && (
            <div className="tr-field">
              <label htmlFor="arr-section-cb">Section breaker</label>
              <select
                id="arr-section-cb"
                value={sectionBreakerClosed ? "closed" : "open"}
                onChange={(e) => setSectionBreakerClosed(e.target.value === "closed")}
              >
                <option value="open">Open</option>
                <option value="closed">Closed</option>
              </select>
            </div>
          )}
          <div className="tr-field">
            <label htmlFor="arr-bays-point">Bays point</label>
            <select
              id="arr-bays-point"
              value={baysPoint}
              onChange={(e) => setBaysPoint(e.target.value === "up" ? "up" : "down")}
            >
              <option value="down">Down</option>
              <option value="up">Up</option>
            </select>
          </div>
        </div>
      )}

      {kind === "double" && (
        <>
          <div className="arrangement-row-2">
            <div className="tr-field">
              <label htmlFor="arr-coupler">Coupler</label>
              <select
                id="arr-coupler"
                value={couplerClosed ? "closed" : "open"}
                onChange={(e) => setCouplerClosed(e.target.value === "closed")}
              >
                <option value="closed">Closed</option>
                <option value="open">Open</option>
              </select>
            </div>
            <div className="tr-field">
              <label htmlFor="arr-bays-point">Bays point</label>
              <select
                id="arr-bays-point"
                value={baysPoint}
                onChange={(e) => setBaysPoint(e.target.value === "up" ? "up" : "down")}
              >
                <option value="down">Down</option>
                <option value="up">Up</option>
              </select>
            </div>
          </div>
          <div className="tr-field">
            <span>Bay selectors (click to switch bar)</span>
            <div className="arrangement-bay-bars" role="group" aria-label="Bay selectors">
              {Array.from({ length: previewCount }, (_, i) => {
                const bar = bayBars[i] ?? (i % 2 === 0 ? 1 : 2);
                return (
                  <button
                    key={i}
                    type="button"
                    className={`arrangement-bay-pill${bar === 2 ? " bar2" : ""}`}
                    onClick={() =>
                      setBayBars((prev) => prev.map((v, idx) => (idx === i ? (v === 1 ? 2 : 1) : v)))
                    }
                  >
                    Bay {i + 1}: Bar {bar}
                  </button>
                );
              })}
            </div>
          </div>
        </>
      )}

      {kind === "breaker_and_a_half" && (
        <div className="arrangement-row-2">
          <div className="tr-field">
            <label htmlFor="arr-bays-point">Bays point</label>
            <select
              id="arr-bays-point"
              value={baysPoint}
              onChange={(e) => setBaysPoint(e.target.value === "up" ? "up" : "down")}
            >
              <option value="down">Down</option>
              <option value="up">Up</option>
            </select>
          </div>
        </div>
      )}

      <div className="arrangement-checks">
        <label className="diagram-radio">
          <input
            type="checkbox"
            checked={disconnectors}
            onChange={(e) => setDisconnectors(e.target.checked)}
          />
          <span>Disconnectors on both sides of every breaker</span>
        </label>
        <label className="diagram-radio">
          <input
            type="checkbox"
            checked={makeSubstation}
            onChange={(e) => setMakeSubstation(e.target.checked)}
          />
          <span>{ownerSubstation ? `Add to ${ownerSubstation.name}` : "Make it a substation"}</span>
        </label>
      </div>

      <fieldset className="diagram-start-group">
        <legend>Breaker ratings (optional)</legend>
        <div className="arrangement-row-3">
          <div className="tr-field">
            <label htmlFor="arr-ir">Rated current</label>
            <div className={`tr-input-wrap${showErr("ratedCurrent") ? " invalid" : ""}`}>
              <input
                ref={currentRef}
                id="arr-ir"
                type="text"
                inputMode="decimal"
                value={ratedCurrentText}
                aria-invalid={showErr("ratedCurrent") ? true : undefined}
                aria-describedby={showErr("ratedCurrent") ? "arr-ir-err" : undefined}
                onChange={(e) => setRatedCurrentText(e.target.value)}
                onBlur={() => setTouched((t) => ({ ...t, ratedCurrent: true }))}
              />
              <small>A</small>
            </div>
            {showErr("ratedCurrent") && <div id="arr-ir-err" className="tr-field-error">{errors.ratedCurrent}</div>}
          </div>

          <div className="tr-field">
            <label htmlFor="arr-icu">Breaking (Icu)</label>
            <div className={`tr-input-wrap${showErr("ratedBreaking") ? " invalid" : ""}`}>
              <input
                ref={breakingRef}
                id="arr-icu"
                type="text"
                inputMode="decimal"
                value={ratedBreakingText}
                aria-invalid={showErr("ratedBreaking") ? true : undefined}
                aria-describedby={showErr("ratedBreaking") ? "arr-icu-err" : undefined}
                onChange={(e) => setRatedBreakingText(e.target.value)}
                onBlur={() => setTouched((t) => ({ ...t, ratedBreaking: true }))}
              />
              <small>kA</small>
            </div>
            {showErr("ratedBreaking") && <div id="arr-icu-err" className="tr-field-error">{errors.ratedBreaking}</div>}
          </div>

          <div className="tr-field">
            <label htmlFor="arr-icm">Making (Icm)</label>
            <div className={`tr-input-wrap${showErr("ratedMaking") ? " invalid" : ""}`}>
              <input
                ref={makingRef}
                id="arr-icm"
                type="text"
                inputMode="decimal"
                value={ratedMakingText}
                aria-invalid={showErr("ratedMaking") ? true : undefined}
                aria-describedby={showErr("ratedMaking") ? "arr-icm-err" : undefined}
                onChange={(e) => setRatedMakingText(e.target.value)}
                onBlur={() => setTouched((t) => ({ ...t, ratedMaking: true }))}
              />
              <small>kA</small>
            </div>
            {showErr("ratedMaking") && <div id="arr-icm-err" className="tr-field-error">{errors.ratedMaking}</div>}
          </div>
        </div>
        <p className="arrangement-hint">Ratings stay empty if left blank. Disconnectors receive only the rated current.</p>
      </fieldset>
    </DiagramDialog>
  );
}
