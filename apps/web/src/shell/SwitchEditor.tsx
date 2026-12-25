import { useCallback, useMemo, useState } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { breakerDuty, fixed, switchFault } from "../model/annotate";
import { SWITCH_FIELDS } from "../model/fields";
import {
  buildSwitchName,
  canApplySwitchCatalogue,
  catalogueClass,
  catalogueRatingRange,
  changedFromSwitchCatalogue,
  checkSwitch,
  fromSwitchCatalogue,
  readSwitchField,
  switchLoadCurrentA,
  switchNameIssue,
  switchOverloadPercent,
} from "../model/switch";
import type { Switch } from "../model/voltgrid";
import { useFresh } from "./Inspector";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { CatalogueConfig, EditorContext } from "./editor/types";

const EDIT_TABS = ["General", "Ratings", "Reliability"] as const;

const formatCurrent = (amps: number): string =>
  amps >= 1000
    ? `${(amps / 1000).toFixed(2)} kA`
    : amps >= 100
      ? `${amps.toFixed(0)} A`
      : `${amps.toFixed(1)} A`;

const num = (value: unknown): string =>
  typeof value === "number" && Number.isFinite(value) ? String(value) : "—";

const currentOf = (record: Record<string, unknown>): number => {
  const range = catalogueRatingRange(record);
  if (range) return range[0];
  const fixed = typeof record.rated_current_a === "number" ? record.rated_current_a : Number(record.rated_current_a);
  return Number.isFinite(fixed) ? fixed : 0;
};

const voltageOf = (record: Record<string, unknown>): number => {
  const value = Number(record.voltage_kv);
  return Number.isFinite(value) ? value : 0;
};

export function SwitchEditor({ item }: { item: Switch }) {
  const { grid, updateGrid } = useApp();
  const { lf, faults } = useFresh();
  const [rating, setRating] = useState<number | null>(null);

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        switches: patchItem(model.switches, item.id, patch as Partial<Switch>),
      }));
    },
    [item.id, updateGrid],
  );

  const catalogue: CatalogueConfig = useMemo(() => ({
    kind: "breakers",
    radioName: "switch-catalogue-choice",
    searchLabel: "Filter breaker types",
    fitVoltagesLabel: "Only types that fit the busbar voltage",
    emptyPackText: "No breaker types found in this standards pack.",
    noVoltageMatchText: "No breaker types match the busbar voltage.",
    noMatchText: "No breakers match your filters.",
    sort: (a, b) => voltageOf(a) - voltageOf(b) || currentOf(a) - currentOf(b),
    fromCatalogue: (record, chosen) => fromSwitchCatalogue(record, chosen),
    changedFromCatalogue: (item_, record) => changedFromSwitchCatalogue(item_ as unknown as Switch, record, rating),
    ratingRange: (record) => catalogueRatingRange(record),
    previewRating: rating,
    onPreviewRatingChange: setRating,
    canApply: (record, chosen, draftItem) =>
      canApplySwitchCatalogue(
        record,
        chosen,
        typeof draftItem?.kind === "string" ? draftItem.kind : item.kind,
      ),
    fitsVoltage: (record, draft, buses) => {
      const bus = buses.find((candidate) => candidate.id === String(draft.values.bus ?? ""));
      const vn = bus?.vn_kv ?? 0;
      const kV = Number(record.voltage_kv);
      if (!(kV > 0) || vn <= 0) return true;
      return Math.abs(kV - vn) / vn <= 0.2;
    },
    columns: [
      { header: "Name", cell: (record) => String(record.name ?? record.id ?? "") },
      { header: "Type", cell: (record) => catalogueClass(record) },
      {
        header: "Rated current",
        align: "right",
        cell: (record) => {
          const range = catalogueRatingRange(record);
          if (range) return `${range[0]}–${range[1]} A`;
          return typeof record.rated_current_a === "number" ? `${record.rated_current_a} A` : "—";
        },
      },
      {
        header: "Icu / Icm",
        align: "right",
        cell: (record) => `${num(record.rated_breaking_ka)} / ${num(record.rated_making_ka)} kA`,
      },
      { header: "Voltage", align: "right", cell: (record) => `${num(record.voltage_kv)} kV` },
      {
        header: "Data quality",
        cell: (record) => (record.data_quality === "typical" ? "Typical" : record.data_quality != null ? String(record.data_quality) : "—"),
      },
    ],
    renderPreviewNotes: (pickedRecord, mapped) => {
      const issue = switchNameIssue(pickedRecord);
      const range = catalogueRatingRange(pickedRecord);
      const current = typeof mapped.rated_current_a === "number" ? mapped.rated_current_a : null;
      return (
        <>
          {issue && <p className="warning">{issue}</p>}
          {range && current == null && (
            <p className="tr-note">Choose a rated current inside {range[0]}–{range[1]} A to apply this type.</p>
          )}
          {range && current != null && (current < range[0] || current > range[1]) && (
            <p className="warning">Rated current is outside the catalogue range.</p>
          )}
          <p className="tr-note">
            Type rating: {buildSwitchName(mapped, catalogueClass(pickedRecord))}. Applying the type keeps
            the switch's current name.
          </p>
        </>
      );
    },
  }), [rating]);

  const renderTabExtras = (tab: string, { draft }: EditorContext<Switch>) => {
    if (tab === "General") {
      const instrument = String(draft.values.instrument ?? "");
      return (
        <>
          {(instrument === "CT" || instrument === "PT") && (
            <p className="tr-note">{instrument} is a drawing label, not used in studies.</p>
          )}
          <p className="tr-note">
            The overload check covers circuit breakers (CB) only; load-break switches, disconnectors and
            fuses are not checked for overload.
          </p>
        </>
      );
    }
    return null;
  };

  const renderResults = ({ draftItem }: EditorContext<Switch>) => {
    const sw = draftItem as unknown as Switch;
    const loadA = switchLoadCurrentA(sw, grid, lf);
    const fault = switchFault(sw, faults);
    const duty = breakerDuty(sw, fault);
    const overloadApplicable = sw.kind === "CB" && (sw.element_type === "line" || sw.element_type === "transformer");
    const overloadPct = overloadApplicable ? switchOverloadPercent(sw, loadA) : null;
    const overloadText = !overloadApplicable
      ? sw.kind === "CB"
        ? "Not calculated — no branch current"
        : "Not calculated — overload check covers breakers only"
      : overloadPct != null
        ? `${fixed(overloadPct, 0)}%`
        : "Not calculated";
    const makingUnchecked = duty?.makingUnchecked ?? false;
    const dutyExceeded = duty != null && duty.used > 100;
    const overloadExceeded = overloadPct != null && overloadPct > 100;
    const dutyMissing = duty == null;
    const overloadMissing = overloadApplicable && (loadA == null || sw.rated_current_a == null);
    const status = dutyExceeded
      ? "Duty exceeded"
      : overloadExceeded
        ? "Overload"
        : makingUnchecked
          ? "Making not checked"
          : dutyMissing && overloadMissing
            ? "Not calculated"
            : dutyMissing
              ? "Breaking duty not calculated"
              : overloadMissing
                ? "Overload not calculated"
                : "Within rating";

    return (
      <>
        <p className={`tr-note ${dutyExceeded || overloadExceeded ? "warning" : ""}`}>{status}</p>
        <div className="tr-facts">
          <Fact
            label="Load current"
            value={loadA != null ? formatCurrent(loadA) : sw.element_type === "bus" ? "Not calculated — bus coupler" : sw.element_type === "transformer3w" ? "Not calculated — three-winding transformer" : "Not calculated"}
          />
          <Fact label="Rated current" value={sw.rated_current_a != null ? formatCurrent(sw.rated_current_a) : "Not calculated"} />
          <Fact label="Overload" value={overloadText} />
          <Fact label="Breaking duty" value={duty ? `${fixed(duty.breaking, 0)}% of Icu` : "Not calculated"} />
          <Fact
            label="Making duty"
            value={duty ? (duty.making == null ? "Not calculated — no peak current" : `${fixed(duty.making, 0)}% of Icm`) : "Not calculated"}
          />
          <Fact label="Breaking capacity" value={sw.rated_breaking_ka != null ? `${fixed(sw.rated_breaking_ka, 1)} kA` : "Not calculated"} />
          <Fact label="Making capacity" value={sw.rated_making_ka != null ? `${fixed(sw.rated_making_ka, 1)} kA` : "Not calculated"} />
        </div>
        {makingUnchecked && <p className="tr-note">Making capacity is set, but this fault type gave no peak current to test it.</p>}
        {sw.element_type === "bus" && <p className="tr-note">A bus coupler is not a load-flow branch, so its load current is not calculated.</p>}
        {sw.element_type === "transformer3w" && <p className="tr-note">A three-winding transformer has no single branch current, so its load current is not calculated.</p>}
        {overloadApplicable && sw.rated_current_a == null && <p className="tr-note">Add a rated current to check the load current against rating.</p>}
        {dutyMissing && sw.rated_breaking_ka == null && <p className="tr-note">Add a breaking capacity and run a short circuit to check the fault duty.</p>}
        <p className="tr-note">The overload check covers circuit breakers (CB) only; load-break switches, disconnectors and fuses are not checked for overload.</p>
        <p className="tr-note">CT or PT is a drawing label, not used in studies.</p>
      </>
    );
  };

  const tabs = lf || faults ? [...EDIT_TABS, "Results"] : [...EDIT_TABS];

  return (
    <EditorDialog
      key={item.id}
      item={item}
      idPrefix="sw"
      tabsLabel="Breaker and switch"
      tabs={tabs}
      fields={SWITCH_FIELDS}
      readField={readSwitchField}
      check={checkSwitch}
      onSave={handleSave}
      catalogue={catalogue}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}