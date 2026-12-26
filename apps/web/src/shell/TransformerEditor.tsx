import { useCallback, useMemo, useState } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed, power } from "../model/annotate";
import { TRANSFORMER_FIELDS } from "../model/fields";
import {
  changedFromCatalogue,
  checkTransformer,
  clockShift,
  CONFIRM_VECTOR_GROUP,
  fromCatalogue,
  readTransformerField,
  tapVoltages,
  transformerPatch,
  vectorGroupAssumed,
} from "../model/transformer";
import type { Transformer2W } from "../model/voltgrid";
import { useFresh } from "./Inspector";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { CatalogueConfig, EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Impedance and losses", "Tap changer", "Earth faults", "Reliability"] as const;

function formatRating(snMva: unknown): string {
  if (typeof snMva !== "number" || !Number.isFinite(snMva)) return "—";
  return snMva < 1 ? `${+(snMva * 1000).toFixed(0)} kVA` : `${+snMva.toFixed(3)} MVA`;
}

const size = (rec: Record<string, unknown>, key: string) => Number(rec[key]) || 0;

export function TransformerEditor({ transformer }: { transformer: Transformer2W }) {
  const { updateGrid } = useApp();
  const { lf, faults } = useFresh();
  const [minMva, setMinMva] = useState("");

  const hasResults = Boolean(lf || faults);
  const assumed = vectorGroupAssumed(transformer);
  const fields = useMemo(() => {
    if (!assumed) return TRANSFORMER_FIELDS;
    const idx = TRANSFORMER_FIELDS.findIndex((def) => def.key === "shift_degree");
    return [
      ...TRANSFORMER_FIELDS.slice(0, idx + 1),
      CONFIRM_VECTOR_GROUP,
      ...TRANSFORMER_FIELDS.slice(idx + 1),
    ];
  }, [assumed]);
  const tabs = useMemo(
    () => (hasResults ? [...EDIT_TABS, "Results"] : [...EDIT_TABS]),
    [hasResults],
  );

  const handleFieldChange = useCallback(
    (values: Record<string, string | boolean>, key: string, value: string | boolean) => {
      if (key === "vector_group" && typeof value === "string") {
        const shift = clockShift(value);
        if (shift !== null) return { ...values, shift_degree: String(shift) };
      }
      return values;
    },
    [],
  );

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => {
        const current = model.transformers?.find((t) => t.id === transformer.id) ?? transformer;
        return {
          ...model,
          transformers: patchItem(
            model.transformers,
            transformer.id,
            transformerPatch(current, patch) as Partial<Transformer2W>,
          ),
        };
      });
    },
    [transformer, updateGrid],
  );

  const catalogue: CatalogueConfig = useMemo(() => ({
    kind: "transformers",
    radioName: "tr-catalogue-choice",
    searchLabel: "Filter transformer types",
    fitVoltagesLabel: "Only types that fit the busbar voltages",
    emptyPackText: "No transformer types found in this standards pack.",
    noVoltageMatchText: "No types match the connected busbar voltages.",
    noMatchText: "No transformer types match your filters.",
    sort: (a, b) => size(a, "vn_hv_kv") - size(b, "vn_hv_kv") || size(a, "sn_mva") - size(b, "sn_mva"),
    fromCatalogue: (rec) => fromCatalogue(rec) as Record<string, unknown>,
    changedFromCatalogue,
    matchesFilters: (rec) => {
      const min = minMva ? Number(minMva) : null;
      return min === null || (typeof rec.sn_mva === "number" && rec.sn_mva >= min);
    },
    fitsVoltage: (rec, draft, buses) => {
      const hvBus = buses.find((bus) => bus.id === draft.values.hv_bus);
      const lvBus = buses.find((bus) => bus.id === draft.values.lv_bus);
      const rHv = typeof rec.vn_hv_kv === "number" ? rec.vn_hv_kv : null;
      const rLv = typeof rec.vn_lv_kv === "number" ? rec.vn_lv_kv : null;
      if (hvBus && hvBus.vn_kv > 0 && (rHv === null || Math.abs(rHv - hvBus.vn_kv) / hvBus.vn_kv > 0.2)) return false;
      if (lvBus && lvBus.vn_kv > 0 && (rLv === null || Math.abs(rLv - lvBus.vn_kv) / lvBus.vn_kv > 0.2)) return false;
      return true;
    },
    renderFilters: (records) => {
      const vals = new Set<number>();
      for (const rec of records) {
        if (typeof rec.sn_mva === "number" && Number.isFinite(rec.sn_mva) && rec.sn_mva > 0) vals.add(rec.sn_mva);
      }
      const ratingOptions = [...vals].sort((a, b) => a - b);
      return (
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
      );
    },
    columns: [
      { header: "Name", cell: (rec) => String(rec.name ?? rec.id ?? "") },
      { header: "Rating", align: "right", cell: (rec) => formatRating(rec.sn_mva) },
      {
        header: "Voltages",
        cell: (rec) => (typeof rec.vn_hv_kv === "number" && typeof rec.vn_lv_kv === "number"
          ? `${rec.vn_hv_kv} / ${rec.vn_lv_kv} kV`
          : "—"),
      },
      { header: "Uk %", align: "right", cell: (rec) => (typeof rec.vk_percent === "number" ? `${rec.vk_percent}%` : "—") },
      { header: "Vector group", cell: (rec) => (typeof rec.vector_group === "string" ? rec.vector_group : "—") },
      {
        header: "Data quality",
        cell: (rec) => (rec.data_quality === "typical" ? "Typical" : rec.data_quality != null ? String(rec.data_quality) : "—"),
      },
    ],
    renderPreviewNotes: (_picked, mapped, draft) => (
      <>
        <p className="tr-note">
          {String(draft.values.vk0_percent ?? "").trim() !== "" || String(draft.values.vkr0_percent ?? "").trim() !== ""
            ? "Earth-fault data is not in the catalogue. The current values stay; check them."
            : "Earth-fault data is not in the catalogue. Add it before running earth faults."}
        </p>
        {mapped.tap_step_percent === undefined && (
          <p className="tr-note">This type has no tap data. The current tap settings stay.</p>
        )}
      </>
    ),
  }), [minMva]);

  const renderTabExtras = (tab: string, { draft, draftItem, setField }: EditorContext<Transformer2W>) => {
    if (tab === "Rating" && assumed && !draft.values.vector_group_confirmed && vectorGroupAssumed({ ...transformer, ...draftItem })) {
      return (
        <p className="tr-note">
          The imported file gives no vector group. {String(draft.values.vector_group)} was assumed from the phase shift. Choose the real one, or confirm it.
        </p>
      );
    }

    if (tab === "Impedance and losses") {
      const vkNum = typeof draftItem.vk_percent === "number" ? draftItem.vk_percent : null;
      const vkrNum = typeof draftItem.vkr_percent === "number" ? draftItem.vkr_percent : null;
      const snNum = typeof draftItem.sn_mva === "number" ? draftItem.sn_mva : null;
      const reactivePart = vkNum !== null && vkrNum !== null && vkNum >= vkrNum && vkNum > 0
        ? Math.sqrt(vkNum * vkNum - vkrNum * vkrNum)
        : null;
      const xrRatio = reactivePart !== null && vkrNum !== null && vkrNum > 0 ? reactivePart / vkrNum : null;
      const copperKw = vkrNum !== null && snNum !== null && snNum > 0 ? (vkrNum / 100) * snNum * 1000 : null;
      return (
        <div className="tr-facts">
          <Fact label="Reactive part" value={reactivePart !== null ? reactivePart.toFixed(3) : "—"} unit="%" />
          <Fact label="X/R ratio" value={xrRatio !== null ? xrRatio.toFixed(2) : "—"} />
          <Fact label="Copper losses at rated power" value={copperKw !== null ? copperKw.toFixed(2) : "—"} unit="kW" />
        </div>
      );
    }

    if (tab === "Tap changer") {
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
      return (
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
          <Fact
            label="Voltage ratio at this position"
            value={tapRatio ? `${+tapRatio.hv.toFixed(3)} / ${+tapRatio.lv.toFixed(3)}` : "—"}
            unit={tapRatio ? "kV" : undefined}
          />
          <Fact
            label="Change"
            value={tapChangePct !== null ? `${tapChangePct > 0 ? "+" : ""}${+tapChangePct.toFixed(2)}` : "—"}
            unit={tapChangePct !== null ? "%" : undefined}
          />
        </div>
      );
    }

    if (
      tab === "Earth faults" &&
      String(draft.values.vk0_percent ?? "").trim() === "" &&
      String(draft.values.vkr0_percent ?? "").trim() === ""
    ) {
      return (
        <p className="tr-note">
          Earth-fault studies need these two values. They are on the test certificate; the catalogue does not have them.
        </p>
      );
    }

    return null;
  };

  const renderResults = () => {
    const lfRow = lf?.transformers?.[transformer.id];
    const hvFault = faults?.[transformer.hv_bus];
    const lvFault = faults?.[transformer.lv_bus];
    return (
      <>
        {lfRow ? (
          <div className="tr-facts">
            <Fact label="Loading" value={fixed(lfRow.loading_percent, 1)} unit="%" />
            <Fact label="HV current" value={fixed(lfRow.i_ka * 1000, lfRow.i_ka < 0.01 ? 1 : 0)} unit="A" />
            <Fact label="Active power" value={power(lfRow.p_from_mw, "W").value} unit={power(lfRow.p_from_mw, "W").unit} />
            <Fact label="Reactive power" value={power(lfRow.q_from_mvar, "var").value} unit={power(lfRow.q_from_mvar, "var").unit} />
            {lfRow.pl_mw != null && Number.isFinite(lfRow.pl_mw) && (
              <Fact label="Losses" value={power(lfRow.pl_mw, "W").value} unit={power(lfRow.pl_mw, "W").unit} />
            )}
          </div>
        ) : (
          <p className="tr-note">Load flow has not been run for this model.</p>
        )}
        {(hvFault || lvFault) && (
          <div className="tr-facts">
            {hvFault?.ikss_ka != null && (
              <Fact label="HV busbar I″k" value={fixed(hvFault.ikss_ka, 2)} unit="kA" />
            )}
            {lvFault?.ikss_ka != null && (
              <Fact label="LV busbar I″k" value={fixed(lvFault.ikss_ka, 2)} unit="kA" />
            )}
          </div>
        )}
      </>
    );
  };

  return (
    <EditorDialog
      key={transformer.id}
      item={transformer}
      dialogClassName="transformer-dialog"
      idPrefix="tr"
      tabsLabel="Transformer sections"
      tabs={tabs}
      fields={fields}
      readField={readTransformerField}
      check={checkTransformer}
      onFieldChange={handleFieldChange}
      onSave={handleSave}
      catalogue={catalogue}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}
