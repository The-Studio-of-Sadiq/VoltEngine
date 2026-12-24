import { useCallback } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed } from "../model/annotate";
import { BUS_FIELDS } from "../model/fields";
import { checkBus, readBusField } from "../model/bus";
import type { Bus } from "../model/voltgrid";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Reliability", "Results"] as const;

export function BusEditor({ item }: { item: Bus }) {
  const { grid, updateGrid } = useApp();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        buses: patchItem(model.buses, item.id, patch as Partial<Bus>),
      }));
    },
    [item.id, updateGrid],
  );

  const renderTabExtras = (tab: string) => {
    if (tab === "Reliability") {
      return (
        <p className="tr-note">
          Reliability data is stored on the busbar, but is not used in studies yet. Failure rate, repair time and
          switching time are optional.
        </p>
      );
    }
    if (tab === "Results") {
      return (
        <p className="tr-note">
          Warnings list connected transformers, motors and shunts whose rated voltage differs from this busbar.
        </p>
      );
    }
    return null;
  };

  const renderResults = ({ draftItem }: EditorContext<Bus>) => {
    const bus = { ...(draftItem as unknown as Bus), id: item.id };
    const { errors, warnings } = checkBus(bus, grid.buses ?? [], grid);
    const read = (key: string): unknown => readBusField(bus, BUS_FIELDS.find((def) => def.key === `reliability.${key}`)!);
    return (
      <>
        <p className="tr-note">Busbar data</p>
        <div className="tr-facts">
          <Fact label="Nominal voltage" value={bus.vn_kv != null ? `${fixed(bus.vn_kv, 3)} kV` : "Not calculated"} />
          <Fact label="Type" value={bus.kind === "node" ? "Node" : "Busbar"} />
          <Fact label="Area" value={String(bus.zone ?? "").trim() !== "" ? String(bus.zone) : "Not set"} />
          <Fact label="In service" value={bus.in_service === false ? "No" : "Yes"} />
          <Fact label="Failure rate" value={read("failure_rate_per_year") != null ? `${fixed(Number(read("failure_rate_per_year")), 6)} /year` : "Not set"} />
          <Fact label="Repair time" value={read("repair_time_h") != null ? `${fixed(Number(read("repair_time_h")), 6)} h` : "Not set"} />
          <Fact label="Switching time" value={read("switching_time_h") != null ? `${fixed(Number(read("switching_time_h")), 6)} h` : "Not set"} />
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
      </>
    );
  };

  return (
    <EditorDialog<Bus>
      key={item.id}
      item={item}
      dialogClassName="bus-dialog"
      idPrefix="bus"
      tabsLabel="Busbar"
      tabs={EDIT_TABS}
      fields={BUS_FIELDS}
      readField={readBusField}
      check={(draft, buses) => checkBus({ ...draft, id: item.id }, buses, grid)}
      onSave={handleSave}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}