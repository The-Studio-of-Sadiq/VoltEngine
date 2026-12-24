import { useCallback } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed } from "../model/annotate";
import { STORAGE_FIELDS } from "../model/fields";
import { checkStorage, readStorageField, storageCalculated } from "../model/storage";
import type { Storage } from "../model/voltgrid";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Results"] as const;

const formatHours = (hours: number | null): string =>
  hours == null ? "Not calculated" : hours >= 1 ? `${fixed(hours, 2)} h` : `${fixed(hours * 60, 0)} min`;

export function StorageEditor({ item }: { item: Storage }) {
  const { grid, updateGrid } = useApp();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        storages: patchItem(model.storages, item.id, patch as Partial<Storage>),
      }));
    },
    [item.id, updateGrid],
  );

  const renderResults = ({ draftItem }: EditorContext<Storage>) => {
    const storage = draftItem as unknown as Storage;
    const calc = storageCalculated(storage, grid.buses ?? []);
    const { errors, warnings } = checkStorage(storage, grid.buses ?? []);
    const powerWord = calc.charging == null ? "Not calculated" : calc.charging ? "Charging" : calc.pMw === 0 ? "Idle" : "Discharging";
    return (
      <>
        <p className="tr-note">Calculated values</p>
        <div className="tr-facts">
          <Fact label="Busbar voltage" value={calc.vnKv != null ? `${fixed(calc.vnKv, 3)} kV` : "Not calculated"} />
          <Fact label="Present power" value={calc.pMw != null ? `${fixed(calc.pMw, 6)} MW (${powerWord})` : "Not calculated"} />
          <Fact label="Energy capacity" value={calc.maxEMwh != null ? `${fixed(calc.maxEMwh, 6)} MWh` : "Not calculated"} />
          <Fact label="State of charge" value={`${fixed(calc.socPercent, 3)} %`} />
          <Fact label="Energy at state of charge" value={calc.energyAtSocMwh != null ? `${fixed(calc.energyAtSocMwh, 6)} MWh` : "Not calculated"} />
          <Fact label="Rating" value={calc.snMva != null ? `${fixed(calc.snMva, 6)} MVA` : "Not calculated"} />
          <Fact label="Rated current" value={calc.ratedCurrentA != null ? `${fixed(calc.ratedCurrentA, 0)} A` : "Not calculated"} />
          <Fact label="Hours at present power" value={formatHours(calc.hoursAtPower)} />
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
          Positive power charges the battery (load convention) and negative power discharges it. Hours at present power
          are the energy capacity divided by the absolute present power.
        </p>
        <p className="tr-note">
          Load flow uses the present power; DER/BESS dispatch uses energy capacity and state of charge; short-circuit
          studies use the rating.
        </p>
      </>
    );
  };

  return (
    <EditorDialog<Storage>
      key={item.id}
      item={item}
      dialogClassName="storage-dialog"
      idPrefix="storage"
      tabsLabel="Battery storage"
      tabs={EDIT_TABS}
      fields={STORAGE_FIELDS}
      readField={readStorageField}
      check={checkStorage}
      onSave={handleSave}
      renderResults={renderResults}
    />
  );
}