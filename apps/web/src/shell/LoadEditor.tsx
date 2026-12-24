import { useCallback } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed } from "../model/annotate";
import { LOAD_FIELDS } from "../model/fields";
import { checkLoad, loadCalculated, readLoadField } from "../model/load";
import type { Load } from "../model/voltgrid";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Phases and connection", "Results"] as const;

const formatCurrent = (amps: number | null): string =>
  amps == null ? "Not calculated" : amps >= 1000 ? `${(amps / 1000).toFixed(2)} kA` : `${amps.toFixed(0)} A`;

export function LoadEditor({ item }: { item: Load }) {
  const { grid, updateGrid } = useApp();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        loads: patchItem(model.loads, item.id, patch as Partial<Load>),
      }));
    },
    [item.id, updateGrid],
  );

  const renderTabExtras = (tab: string) => {
    if (tab === "Phases and connection") {
      return (
        <p className="tr-note">
          The solver uses the phase values when any are given. The totals and the phase values must agree.
        </p>
      );
    }
    return null;
  };

  const renderResults = ({ draftItem }: EditorContext<Load>) => {
    const load = draftItem as unknown as Load;
    const calc = loadCalculated(load, grid.buses ?? []);
    const { errors, warnings } = checkLoad(load, grid.buses ?? []);
    const motor = String(draftItem.kind ?? "general") === "motor";
    return (
      <>
        <p className="tr-note">Power and current</p>
        <div className="tr-facts">
          <Fact label="Active power" value={calc.pMw != null ? `${fixed(calc.pMw, 4)} MW` : "Not calculated"} />
          <Fact label="Reactive power" value={calc.qMvar != null ? `${fixed(calc.qMvar, 4)} Mvar` : "Not calculated"} />
          <Fact label="Apparent power" value={calc.sMva != null ? `${fixed(calc.sMva, 4)} MVA` : "Not calculated"} />
          <Fact label="Power factor" value={calc.pf != null ? fixed(calc.pf, 3) : "Not calculated"} />
          <Fact label="Current" value={formatCurrent(calc.currentA)} />
          <Fact
            label="Phase sums"
            value={calc.phaseSumPMw != null ? `${fixed(calc.phaseSumPMw, 4)} / ${fixed(calc.phaseSumQMvar ?? 0, 4)}` : "Not calculated"}
          />
          <Fact label="Unbalanced" value={calc.unbalanced ? "Yes" : "No"} />
        </div>
        {Object.entries(errors).map(([key, message]) => (
          <p key={key} className="tr-note warning">
            {message}
          </p>
        ))}
        {warnings.map((message, index) => (
          <p key={index} className="tr-note warning">
            {message}
          </p>
        ))}
        <p className="tr-note">
          Scaling multiplies the load before the study. The current uses the phase arrangement and the busbar
          voltage.
        </p>
        {motor && (
          <p className="tr-note">
            A load with type motor is counted as a fault source in ANSI short-circuit studies.
          </p>
        )}
      </>
    );
  };

  return (
    <EditorDialog<Load>
      key={item.id}
      item={item}
      dialogClassName="load-dialog"
      idPrefix="load"
      tabsLabel="Load"
      tabs={EDIT_TABS}
      fields={LOAD_FIELDS}
      readField={readLoadField}
      check={checkLoad}
      onSave={handleSave}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}