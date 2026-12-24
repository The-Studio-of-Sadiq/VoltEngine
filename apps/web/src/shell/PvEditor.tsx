import { useCallback, useMemo } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed } from "../model/annotate";
import { PV_FIELDS } from "../model/fields";
import {
  changedFromInverter,
  checkPv,
  fromInverter,
  inverterRatingToMva,
  inverterUsesMaxCurrent,
  inverterVoltageKv,
  inverterMaxCurrentA,
  inverterRatedPowerKw,
  pvCalculated,
  readPvField,
} from "../model/pv";
import type { StaticGenerator } from "../model/voltgrid";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { CatalogueConfig, EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Short circuit", "Results"] as const;

const formatCurrent = (amps: number | null): string =>
  amps == null ? "Not calculated" : amps >= 1000 ? `${(amps / 1000).toFixed(2)} kA` : `${amps.toFixed(0)} A`;

export function PvEditor({ item }: { item: StaticGenerator }) {
  const { grid, updateGrid } = useApp();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        static_generators: patchItem(model.static_generators, item.id, patch as Partial<StaticGenerator>),
      }));
    },
    [item.id, updateGrid],
  );

  const catalogue: CatalogueConfig = useMemo(
    () => ({
      kind: "inverters",
      radioName: "pv-inverter-catalogue-choice",
      searchLabel: "Filter inverter types",
      fitVoltagesLabel: "Only types that fit the busbar voltage",
      emptyPackText: "No inverter types found in this standards pack.",
      noVoltageMatchText: "No inverter types match the connected busbar voltage.",
      noMatchText: "No inverter types match your filters.",
      columns: [
        { header: "Name", cell: (record) => String(record.name ?? record.id ?? "") },
        { header: "Type", cell: (record) => String(record.kind ?? record.type ?? "Inverter") },
        {
          header: "Rating",
          align: "right",
          cell: (record) => {
            const mva = inverterRatingToMva(record);
            return mva == null ? "—" : `${fixed(mva, 4)} MVA`;
          },
        },
        {
          header: "Max output current",
          align: "right",
          cell: (record) => {
            const amps = inverterMaxCurrentA(record);
            return amps == null ? "—" : `${fixed(amps, 1)} A`;
          },
        },
        {
          header: "Rated power",
          align: "right",
          cell: (record) => {
            const kw = inverterRatedPowerKw(record);
            return kw == null ? "—" : `${fixed(kw, 0)} kW`;
          },
        },
        {
          header: "Rated voltage",
          align: "right",
          cell: (record) => {
            const kv = inverterVoltageKv(record);
            return kv == null ? "—" : `${fixed(kv, 3)} kV`;
          },
        },
        { header: "Data quality", cell: (record) => String(record.data_quality ?? "—") },
      ],
      sort: (a, b) => {
        const ra = inverterRatingToMva(a) ?? 0;
        const rb = inverterRatingToMva(b) ?? 0;
        return rb - ra || String(a.name ?? a.id).localeCompare(String(b.name ?? b.id));
      },
      fromCatalogue: (record) => fromInverter(record) as Record<string, unknown>,
      changedFromCatalogue: changedFromInverter,
      fitsVoltage: (record, draft, buses) => {
        const kv = inverterVoltageKv(record);
        if (kv == null) return true;
        const bus = buses.find((candidate) => candidate.id === draft.values.bus);
        return bus ? Math.abs(kv - bus.vn_kv) <= 0.01 : true;
      },
      renderPreviewNotes: (pickedRecord, mapped, draft) => {
        const snMva = typeof mapped.sn_mva === "number" ? mapped.sn_mva : null;
        return (
          <>
            {inverterUsesMaxCurrent(pickedRecord) ? (
              <p className="tr-note">
                This inverter gives a maximum output current, not a nameplate power. The{" "}
                {snMva != null ? fixed(snMva, 6) : "not calculated"} MVA rating is calculated from voltage and
                current; active power is set equal to it at unity power factor.
              </p>
            ) : (
              <p className="tr-note">
                The kW rating is converted once to MVA for the model. Active power is set equal to the rating at
                unity power factor.
              </p>
            )}
            {String(draft.values.bus ?? "").trim() === "" && (
              <p className="tr-note">Choose a busbar before applying a type.</p>
            )}
          </>
        );
      },
    }),
    [],
  );

  const renderTabExtras = (tab: string) => {
    if (tab === "Short circuit") {
      return (
        <p className="tr-note">
          Fault contribution is the IEC 60909 ratio of short-circuit current to rated current. Changing it changes the
          fault current the inverter contributes.
        </p>
      );
    }
    if (tab === "Results") {
      return (
        <p className="tr-note">
          The fault current contribution is the rating current times the fault-contribution ratio. It is shown at the
          connected busbar voltage.
        </p>
      );
    }
    return null;
  };

  const renderResults = ({ draftItem }: EditorContext<StaticGenerator>) => {
    const pv = draftItem as unknown as StaticGenerator;
    const calc = pvCalculated(pv, grid.buses ?? []);
    const { errors, warnings } = checkPv(pv, grid.buses ?? []);
    return (
      <>
        <p className="tr-note">Calculated values</p>
        <div className="tr-facts">
          <Fact label="Busbar voltage" value={calc.vnKv != null ? `${fixed(calc.vnKv, 3)} kV` : "Not calculated"} />
          <Fact label="Active power" value={calc.pMw != null ? `${fixed(calc.pMw, 6)} MW` : "Not calculated"} />
          <Fact label="Reactive power" value={`${fixed(calc.qMvar, 6)} Mvar`} />
          <Fact label="Apparent power" value={calc.sMva != null ? `${fixed(calc.sMva, 6)} MVA` : "Not calculated"} />
          <Fact label="Rating" value={calc.snMva != null ? fixed(calc.snMva, 6) : "Not calculated"} />
          <Fact label="Rated current" value={formatCurrent(calc.baseIkA)} />
          <Fact label="Fault contribution ratio" value={calc.kSc != null ? fixed(calc.kSc, 3) : "Not calculated"} />
          <Fact label="Fault current contribution" value={formatCurrent(calc.faultIkA)} />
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
    <EditorDialog<StaticGenerator>
      key={item.id}
      item={item}
      dialogClassName="pv-dialog"
      idPrefix="pv"
      tabsLabel="Solar PV"
      tabs={EDIT_TABS}
      fields={PV_FIELDS}
      readField={readPvField}
      check={checkPv}
      onSave={handleSave}
      catalogue={catalogue}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}