import { useCallback } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { EXTERNAL_GRID_FIELDS } from "../model/fields";
import {
  checkExternalGrid,
  externalGridFaultCurrents,
  readExternalGridField,
} from "../model/externalGrid";
import type { ExternalGrid } from "../model/voltgrid";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Zero sequence", "Results"] as const;

export function ExternalGridEditor({ item }: { item: ExternalGrid }) {
  const { grid, updateGrid } = useApp();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        external_grids: patchItem(model.external_grids, item.id, patch as Partial<ExternalGrid>),
      }));
    },
    [item.id, updateGrid],
  );

  const renderResults = ({ draftItem }: EditorContext<ExternalGrid>) => {
    const ext = draftItem as unknown as ExternalGrid;
    const currents = externalGridFaultCurrents(ext, grid.buses ?? []);
    const { errors, warnings } = checkExternalGrid(ext, grid.buses ?? [], grid);
    return (
      <>
        <p className="tr-note">Three-phase fault current at the busbar</p>
        <div className="tr-facts">
          <Fact label="Bus voltage" value={currents.vnKv != null ? `${currents.vnKv} kV` : "Not calculated"} />
          <Fact label="Maximum fault current" value={currents.maxKa != null ? `${currents.maxKa.toFixed(2)} kA` : "Not calculated"} />
          <Fact label="Minimum fault current" value={currents.minKa != null ? `${currents.minKa.toFixed(2)} kA` : "Not calculated"} />
          <Fact label="Maximum base impedance" value={currents.maxBaseOhm != null ? `${currents.maxBaseOhm.toFixed(4)} Ω` : "Not calculated"} />
          <Fact label="Minimum base impedance" value={currents.minBaseOhm != null ? `${currents.minBaseOhm.toFixed(4)} Ω` : "Not calculated"} />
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
          The maximum case uses the maximum short-circuit power and R/X; the minimum case requires the minimum
          short-circuit power and R/X (they are not defaulted from the maximum).
        </p>
        <p className="tr-note">
          X0/X1 and R0/X0 are used for single-phase-to-earth faults; they do not change the three-phase fault
          current shown here.
        </p>
        <p className="tr-note">
          IEC short-circuit studies require R/X (it is not defaulted); ANSI short-circuit studies use X/R = 80 if R/X
          is empty.
        </p>
      </>
    );
  };

  return (
    <EditorDialog<ExternalGrid>
      key={item.id}
      item={item}
      dialogClassName="external-grid-dialog"
      idPrefix="ext"
      tabsLabel="External grid"
      tabs={EDIT_TABS}
      fields={EXTERNAL_GRID_FIELDS}
      readField={readExternalGridField}
      check={checkExternalGrid}
      onSave={handleSave}
      renderResults={renderResults}
    />
  );
}