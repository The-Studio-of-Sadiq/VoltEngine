import { useCallback, useMemo } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed, power } from "../model/annotate";
import { TRANSFORMER3W_FIELDS } from "../model/fields";
import { CONFIRM_VECTOR_GROUP, transformerPatch, vectorGroupAssumed } from "../model/transformer";
import {
  checkTransformer3W,
  clockShift3W,
  readTransformer3WField,
  tapVoltages3W,
  transformer3wPairs,
} from "../model/transformer3w";
import type { Transformer3W } from "../model/voltgrid";
import { useFresh } from "./Inspector";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Impedance and losses", "Tap changer", "Earth faults", "Reliability"] as const;

const numberValue = (value: unknown): number | null => (typeof value === "number" && Number.isFinite(value) ? value : null);

const earthFaultMissing = (item: Transformer3W): boolean =>
  [item.vk0_hv_percent, item.vkr0_hv_percent, item.vk0_mv_percent, item.vkr0_mv_percent, item.vk0_lv_percent, item.vkr0_lv_percent]
    .some((value) => value == null);

export function Transformer3WEditor({ transformer }: { transformer: Transformer3W }) {
  const { updateGrid } = useApp();
  const { lf, faults } = useFresh();

  const hasResults = Boolean(lf || faults);
  const assumed = vectorGroupAssumed(transformer);
  const fields = useMemo(() => {
    if (!assumed) return TRANSFORMER3W_FIELDS;
    const idx = TRANSFORMER3W_FIELDS.findIndex((def) => def.key === "shift_lv_degree");
    return [...TRANSFORMER3W_FIELDS.slice(0, idx + 1), CONFIRM_VECTOR_GROUP, ...TRANSFORMER3W_FIELDS.slice(idx + 1)];
  }, [assumed]);
  const tabs = useMemo(() => (hasResults ? [...EDIT_TABS, "Results"] : [...EDIT_TABS]), [hasResults]);

  const handleFieldChange = useCallback(
    (values: Record<string, string | boolean>, key: string, value: string | boolean) => {
      if (key === "vector_group" && typeof value === "string") {
        const shifts = clockShift3W(value);
        if (shifts) return { ...values, shift_mv_degree: String(shifts.mv), shift_lv_degree: String(shifts.lv) };
      }
      return values;
    },
    [],
  );

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => {
        const current = model.transformers3w?.find((unit) => unit.id === transformer.id) ?? transformer;
        return {
          ...model,
          transformers3w: patchItem(model.transformers3w, transformer.id, transformerPatch(current, patch) as Partial<Transformer3W>),
        };
      });
    },
    [transformer, updateGrid],
  );

  const renderTabExtras = (tab: string, { draft: form, draftItem, setField }: EditorContext<Transformer3W>) => {
    if (tab === "Rating" && assumed && !form.values.vector_group_confirmed && vectorGroupAssumed({ ...transformer, ...draftItem })) {
      return (
        <p className="tr-note">
          The imported file gives no vector group. {String(form.values.vector_group)} was assumed from the phase shifts. Choose the real one, or confirm it.
        </p>
      );
    }

  const draft = draftItem as unknown as Transformer3W;
    if (tab === "Impedance and losses") {
      const pairs = transformer3wPairs(draft);
      return (
        <>
          <table className="tr-pair-table">
            <thead>
              <tr>
                <th scope="col">Winding pair</th>
                <th scope="col">Z (%)</th>
                <th scope="col">R (%)</th>
                <th scope="col">X (%)</th>
                <th scope="col">X/R</th>
              </tr>
            </thead>
            <tbody>
              {pairs.map((pair) => (
                <tr key={pair.id} className={pair.vkr > pair.vk ? "is-bad" : undefined}>
                  <td>{pair.label}</td>
                  <td>{pair.vk.toFixed(3)}</td>
                  <td>{pair.vkr.toFixed(3)}</td>
                  <td>{pair.x.toFixed(3)}</td>
                  <td>{pair.vkr === 0 ? "—" : pair.xr.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="tr-facts">
            <Fact
              label="No-load losses"
              value={numberValue(draft.pfe_kw) !== null ? draft.pfe_kw!.toFixed(2) : "—"}
              unit="kW"
            />
            <Fact
              label="No-load current"
              value={numberValue(draft.i0_percent) !== null ? draft.i0_percent!.toFixed(3) : "—"}
              unit="%"
            />
          </div>
          {pairs.some((pair) => pair.vkr > pair.vk) && (
            <p className="tr-note">
              A resistive part above the short-circuit voltage is not physical. The pair is flagged in red.
            </p>
          )}
        </>
      );
    }

    if (tab === "Tap changer") {
      const step = numberValue(draft.tap_step_percent);
      const min = numberValue(draft.tap_min);
      const max = numberValue(draft.tap_max);
      const neutral = numberValue(draft.tap_neutral);
      const pos = numberValue(draft.tap_pos);
      const vnHv = numberValue(draft.vn_hv_kv);
      const vnMv = numberValue(draft.vn_mv_kv);
      const vnLv = numberValue(draft.vn_lv_kv);
      const voltages = vnHv !== null && vnMv !== null && vnLv !== null
        ? tapVoltages3W({
            vn_hv_kv: vnHv,
            vn_mv_kv: vnMv,
            vn_lv_kv: vnLv,
            tap_side: draft.tap_side,
            tap_pos: pos,
            tap_neutral: neutral,
            tap_step_percent: step,
          })
        : null;
      const change = pos !== null && neutral !== null && step !== null ? (pos - neutral) * step : null;
      const hasTap = step !== null && step > 0 && min !== null && max !== null && min <= max;
      return (
        <>
          {step !== null && step === 0 && (
            <p className="tr-note">No tap changer. Give it a step and a range to add one.</p>
          )}
          {hasTap && (
            <div className="tr-tap-slider">
              <label htmlFor="tr3w-tap-range">Position</label>
              <input
                id="tr3w-tap-range"
                type="range"
                min={min}
                max={max}
                step={1}
                value={pos !== null ? Math.min(max, Math.max(min, pos)) : min}
                disabled={min === max}
                onChange={(event) => setField("tap_pos", event.target.value)}
              />
              <span className="tr-tap-pos">{pos !== null ? pos : "—"}</span>
            </div>
          )}
          <div className="tr-facts">
            <Fact
              label="HV winding voltage"
              value={voltages ? voltages.hv.toFixed(3) : "—"}
              unit={voltages ? "kV" : undefined}
            />
            <Fact
              label="MV winding voltage"
              value={voltages ? voltages.mv.toFixed(3) : "—"}
              unit={voltages ? "kV" : undefined}
            />
            <Fact
              label="LV winding voltage"
              value={voltages ? voltages.lv.toFixed(3) : "—"}
              unit={voltages ? "kV" : undefined}
            />
            <Fact
              label="Tap change"
              value={change !== null ? `${change > 0 ? "+" : ""}${change.toFixed(2)}` : "—"}
              unit={change !== null ? "%" : undefined}
            />
          </div>
        </>
      );
    }

    if (tab === "Earth faults") {
      return earthFaultMissing(draft) ? (
        <p className="tr-note">
          Earth-fault studies need all six zero-sequence values, on the test certificate. The catalogue does not have them.
        </p>
      ) : (
        <p className="tr-note">
          The three pairs are HV–MV, MV–LV and HV–LV. Check each resistive part against its voltage.
        </p>
      );
    }

    return null;
  };

  const renderResults = () => {
    const lfRow = lf?.transformers3w?.[transformer.id];
    const hvFault = faults?.[transformer.hv_bus];
    const mvFault = faults?.[transformer.mv_bus];
    const lvFault = faults?.[transformer.lv_bus];
    return (
      <>
        {lfRow ? (
          <div className="tr-facts">
            <Fact label="Loading" value={fixed(lfRow.loading_percent, 1)} unit="%" />
            <Fact label="HV current" value={fixed(lfRow.i_hv_ka * 1000, lfRow.i_hv_ka < 0.01 ? 1 : 0)} unit="A" />
            <Fact label="LV current" value={fixed(lfRow.i_lv_ka * 1000, lfRow.i_lv_ka < 0.01 ? 1 : 0)} unit="A" />
            <Fact label="HV power" value={power(lfRow.p_hv_mw, "W").value} unit={power(lfRow.p_hv_mw, "W").unit} />
            <Fact label="LV power" value={power(lfRow.p_lv_mw, "W").value} unit={power(lfRow.p_lv_mw, "W").unit} />
            {lfRow.pl_mw != null && Number.isFinite(lfRow.pl_mw) && (
              <Fact label="Losses" value={power(lfRow.pl_mw, "W").value} unit={power(lfRow.pl_mw, "W").unit} />
            )}
            {lf.buses?.[transformer.mv_bus] && (
              <Fact
                label="MV busbar voltage"
                value={fixed(lf.buses[transformer.mv_bus].vm_pu, 4)}
                unit="p.u."
              />
            )}
          </div>
        ) : (
          <p className="tr-note">Load flow has not been run for this model.</p>
        )}
        {(hvFault || mvFault || lvFault) && (
          <div className="tr-facts">
            {hvFault?.ikss_ka != null && <Fact label="HV busbar I″k" value={fixed(hvFault.ikss_ka, 2)} unit="kA" />}
            {mvFault?.ikss_ka != null && <Fact label="MV busbar I″k" value={fixed(mvFault.ikss_ka, 2)} unit="kA" />}
            {lvFault?.ikss_ka != null && <Fact label="LV busbar I″k" value={fixed(lvFault.ikss_ka, 2)} unit="kA" />}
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
      idPrefix="tr3w"
      tabsLabel="Three-winding transformer sections"
      tabs={tabs}
      fields={fields}
      readField={readTransformer3WField}
      check={checkTransformer3W}
      onFieldChange={handleFieldChange}
      onSave={handleSave}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}