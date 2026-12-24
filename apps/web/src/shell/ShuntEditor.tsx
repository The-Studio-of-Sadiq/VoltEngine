import { useCallback } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed } from "../model/annotate";
import { SHUNT_FIELDS } from "../model/fields";
import { checkShunt, readShuntField, shuntCalculated } from "../model/shunt";
import type { Shunt } from "../model/voltgrid";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Results"] as const;

const formatAmps = (amps: number | null): string =>
  amps == null ? "Not calculated" : amps >= 1000 ? `${(amps / 1000).toFixed(2)} kA` : `${fixed(amps, 0)} A`;

export function ShuntEditor({ item }: { item: Shunt }) {
  const { grid, updateGrid } = useApp();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        shunts: patchItem(model.shunts, item.id, patch as Partial<Shunt>),
      }));
    },
    [item.id, updateGrid],
  );

  const renderResults = ({ draftItem }: EditorContext<Shunt>) => {
    const shunt = draftItem as unknown as Shunt;
    const calc = shuntCalculated(shunt, grid.buses ?? []);
    const { errors, warnings } = checkShunt(shunt, grid.buses ?? []);
    const reactiveWord =
      calc.direction === "absorbs"
        ? `Absorbs ${fixed(calc.qMvar ?? 0, 6)} Mvar`
        : calc.direction === "supplies"
          ? `Supplies ${fixed(Math.abs(calc.qMvar ?? 0), 6)} Mvar`
          : "Zero reactive power";
    return (
      <>
        <p className="tr-note">Calculated values</p>
        <div className="tr-facts">
          <Fact label="Busbar voltage" value={calc.busVnKv != null ? `${fixed(calc.busVnKv, 3)} kV` : "Not calculated"} />
          <Fact label="Reactive power" value={reactiveWord} />
          <Fact label="Active power" value={calc.pMw != null ? `${fixed(calc.pMw, 6)} MW` : "Not calculated"} />
          <Fact label="Reactive direction" value={calc.direction === "absorbs" ? "Absorbs (reactor)" : calc.direction === "supplies" ? "Supplies (capacitor)" : "None"} />
          <Fact label="Rated voltage" value={calc.vnKv != null ? `${fixed(calc.vnKv, 3)} kV` : "Not calculated"} />
          <Fact label="Reactive current" value={formatAmps(calc.reactiveCurrentA)} />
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
          Positive reactive power absorbs (reactor); negative reactive power supplies (capacitor). The words and
          direction update as you type.
        </p>
      </>
    );
  };

  return (
    <EditorDialog<Shunt>
      key={item.id}
      item={item}
      dialogClassName="shunt-dialog"
      idPrefix="shunt"
      tabsLabel="Shunt bank"
      tabs={EDIT_TABS}
      fields={SHUNT_FIELDS}
      readField={readShuntField}
      check={checkShunt}
      onSave={handleSave}
      renderResults={renderResults}
    />
  );
}