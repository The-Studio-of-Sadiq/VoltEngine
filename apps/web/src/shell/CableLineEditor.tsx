import { useCallback, useMemo, useRef, useState } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed, power } from "../model/annotate";
import {
  cableCatalogueMaxIk,
  catalogueCores,
  catalogueVoltage,
  changedFromCableCatalogue,
  checkLine,
  fromCableCatalogue,
  lineTotals,
  normaliseConductor,
  readLineField,
  type CatalogueBasis,
} from "../model/cableEditor";
import { LINE_FIELDS } from "../model/fields";
import type { Line } from "../model/voltgrid";
import { useFresh } from "./Inspector";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { CatalogueConfig, EditorContext } from "./editor/types";

const EDIT_TABS = ["General", "Electrical", "Short circuit", "Reliability", "Results"] as const;

function formatAmpacity(record: Record<string, unknown>): string {
  const ground = typeof record.ampacity_ground_a === "number" ? record.ampacity_ground_a : null;
  const air = typeof record.ampacity_air_a === "number" ? record.ampacity_air_a : null;
  if (ground == null && air == null) {
    const maxIk = cableCatalogueMaxIk(record, "auto");
    return maxIk === null ? "—" : `${maxIk.toFixed(3)} kA`;
  }
  const parts: string[] = [];
  if (ground != null) parts.push(`G ${ground} A`);
  if (air != null) parts.push(`A ${air} A`);
  return parts.join(" / ");
}

const size = (rec: Record<string, unknown>, key: string) => Number(rec[key]) || 0;

export function CableLineEditor({ line }: { line: Line }) {
  const { activePack, grid, updateGrid } = useApp();
  const { lf, faults } = useFresh();

  const [conductorFilter, setConductorFilter] = useState("any");
  const [coresFilter, setCoresFilter] = useState("any");
  const [minCurrentFilter, setMinCurrentFilter] = useState("any");
  const [voltageFilter, setVoltageFilter] = useState("any");
  const [basis, setBasis] = useState<CatalogueBasis>("auto");
  const basisTouched = useRef(false);

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        lines: patchItem(model.lines, line.id, patch as Partial<Line>),
      }));
    },
    [line.id, updateGrid],
  );

  const catalogue: CatalogueConfig = useMemo(() => ({
    kind: "cables",
    radioName: "line-catalogue-choice",
    searchLabel: "Filter cable types",
    fitVoltagesLabel: "Only types that fit the line voltage",
    emptyPackText: "No cable types found in this standards pack.",
    noVoltageMatchText: "No types match the line voltage.",
    noMatchText: "No cables match your filters.",
    sort: (a, b) => size(a, "rated_kv") - size(b, "rated_kv") || size(a, "size_mm2") - size(b, "size_mm2"),
    fromCatalogue: (rec) => fromCableCatalogue(rec, basis) as Record<string, unknown>,
    changedFromCatalogue: (item, rec) => changedFromCableCatalogue(item, rec, basis),
    onRecordsLoaded: (records) => {
      if (basis !== "auto" || basisTouched.current || !line.catalog_ref) return;
      const record = records.find((item) => item.id === line.catalog_ref);
      if (!record) return;
      const groundAmp = typeof record.ampacity_ground_a === "number" ? record.ampacity_ground_a / 1000 : null;
      const airAmp = typeof record.ampacity_air_a === "number" ? record.ampacity_air_a / 1000 : null;
      const ground = groundAmp !== null && Number.isFinite(groundAmp) ? groundAmp : null;
      const air = airAmp !== null && Number.isFinite(airAmp) ? airAmp : null;
      const maxIk = typeof line.max_i_ka === "number" ? line.max_i_ka : null;
      if (maxIk === null) return;
      if (air !== null && Math.abs(maxIk - air) < 1e-9) setBasis("air");
      else if (ground !== null && Math.abs(maxIk - ground) < 1e-9) setBasis("ground");
    },
    onPickRecord: (rec) => {
      basisTouched.current = true;
      setBasis(rec.ampacity_ground_a != null || rec.ampacity_air_a != null ? "ground" : "auto");
    },
    matchesFilters: (rec) => {
      const min = minCurrentFilter === "any" ? null : Number(minCurrentFilter);
      if (conductorFilter !== "any" && normaliseConductor(rec.conductor) !== conductorFilter) return false;
      if (coresFilter !== "any" && catalogueCores(rec.cores) !== Number(coresFilter)) return false;
      if (min !== null && (cableCatalogueMaxIk(rec, "auto") ?? 0) < min) return false;
      const rated = catalogueVoltage(rec.rated_kv);
      if (voltageFilter !== "any") {
        const selected = Number(voltageFilter);
        if (rated === null || Math.abs(rated - selected) / selected > 0.2) return false;
      }
      return true;
    },
    fitsVoltage: (rec, draft, buses) => {
      const fromBus = buses.find((bus) => bus.id === String(draft.values.from_bus ?? ""));
      const toBus = buses.find((bus) => bus.id === String(draft.values.to_bus ?? ""));
      const lineVoltage = fromBus?.vn_kv || toBus?.vn_kv || 0;
      if (lineVoltage <= 0) return true;
      const rated = catalogueVoltage(rec.rated_kv);
      return rated !== null && Math.abs(rated - lineVoltage) / lineVoltage <= 0.2;
    },
    renderFilters: (records) => {
      const coreSet = new Set<number>();
      const currentSet = new Set<number>();
      const voltageSet = new Set<number>();
      for (const rec of records) {
        const cores = catalogueCores(rec.cores);
        if (cores !== null) coreSet.add(cores);
        const maxIk = cableCatalogueMaxIk(rec, "auto");
        if (maxIk !== null) currentSet.add(maxIk);
        const rated = catalogueVoltage(rec.rated_kv);
        if (rated !== null) voltageSet.add(rated);
      }
      const coreOptions = [...coreSet].sort((a, b) => a - b);
      const currentOptions = [...currentSet].sort((a, b) => a - b);
      const voltageOptions = [...voltageSet].sort((a, b) => a - b);
      return (
        <>
          <select aria-label="Conductor" value={conductorFilter} onChange={(event) => setConductorFilter(event.target.value)}>
            <option value="any">Any conductor</option>
            <option value="CU">Copper</option>
            <option value="AL">Aluminium</option>
          </select>
          <select aria-label="Cores" value={coresFilter} onChange={(event) => setCoresFilter(event.target.value)}>
            <option value="any">Any cores</option>
            {coreOptions.map((cores) => (
              <option key={cores} value={String(cores)}>{cores} core{cores === 1 ? "" : "s"}</option>
            ))}
          </select>
          <select aria-label="Minimum current" value={minCurrentFilter} onChange={(event) => setMinCurrentFilter(event.target.value)}>
            <option value="any">Any current</option>
            {currentOptions.map((current) => (
              <option key={current} value={String(current)}>≥ {current.toFixed(3)} kA</option>
            ))}
          </select>
          <select aria-label="Rated voltage" value={voltageFilter} onChange={(event) => setVoltageFilter(event.target.value)}>
            <option value="any">Any voltage</option>
            {voltageOptions.map((voltage) => (
              <option key={voltage} value={String(voltage)}>{voltage} kV</option>
            ))}
          </select>
        </>
      );
    },
    columns: [
      { header: "Name", cell: (rec) => String(rec.name ?? rec.id ?? "") },
      {
        header: "Size / cores",
        cell: (rec) => (
          <>
            {rec.size_mm2 != null ? `${rec.size_mm2} mm²` : "—"}
            {" "}
            {rec.cores != null ? `${rec.cores} C` : ""}
          </>
        ),
      },
      {
        header: "R / X / C",
        cell: (rec) => (rec.r_ohm_per_km != null && rec.x_ohm_per_km != null && rec.c_nf_per_km != null
          ? `${rec.r_ohm_per_km} / ${rec.x_ohm_per_km} / ${rec.c_nf_per_km}`
          : "—"),
      },
      { header: "Rating", cell: (rec) => formatAmpacity(rec) },
      {
        header: "Data quality",
        cell: (rec) => (rec.data_quality === "typical" ? "Typical" : rec.data_quality != null ? String(rec.data_quality) : "—"),
      },
    ],
    renderPreviewNotes: () => (
      <p className="tr-note">
        Earth-fault data is not in the catalogue. The current values stay; check them.
      </p>
    ),
    renderPreviewControls: (pickedRecord) => {
      const hasTwoRatings = pickedRecord.ampacity_ground_a != null || pickedRecord.ampacity_air_a != null;
      if (!hasTwoRatings) return null;
      const pickedMaxIk = cableCatalogueMaxIk(pickedRecord, basis);
      return (
        <div className="tr-cat-filters">
          <label className="tr-cat-check">
            <span>Rating basis</span>
            <select
              aria-label="Cable rating basis"
              value={basis}
              onChange={(event) => {
                basisTouched.current = true;
                setBasis(event.target.value as CatalogueBasis);
              }}
            >
              <option value="ground">Ground</option>
              <option value="air">Air</option>
              <option value="auto">Catalogue (lower)</option>
            </select>
          </label>
          <span className="tr-note">
            {pickedRecord.ampacity_ground_a != null && pickedRecord.ampacity_air_a != null
              ? `Ground ${pickedRecord.ampacity_ground_a} A / air ${pickedRecord.ampacity_air_a} A`
              : "Datasheet ratings"}{" "}
            · chosen {pickedMaxIk === null ? "—" : `${pickedMaxIk.toFixed(3)} kA`}
          </span>
        </div>
      );
    },
  }), [basis, conductorFilter, coresFilter, line.catalog_ref, line.max_i_ka, minCurrentFilter, voltageFilter]);

  const frequencyHz = grid.frequency_hz ?? activePack?.frequency_hz ?? 50;

  const renderTabExtras = (tab: string, { draft, draftItem, buses }: EditorContext<Line>) => {
    if (tab === "Electrical") {
      const totals = lineTotals(draftItem as unknown as Line, buses, frequencyHz);
      return (
        <div className="tr-facts">
          <Fact label="Line impedance" value={totals.impedance_ohm.toFixed(3)} unit=" Ω" />
          <Fact label="Charging MVAr" value={totals.charging_mvar.toFixed(2)} unit=" MVAr" />
          <Fact
            label="Charging current"
            value={totals.charging_current_a < 1 ? totals.charging_current_a.toFixed(3) : totals.charging_current_a.toFixed(1)}
            unit=" A"
          />
          <Fact label="Combined rating" value={totals.combined_current_ka.toFixed(3)} unit=" kA" />
        </div>
      );
    }

    if (tab === "Short circuit") {
      const zeroSequenceEmpty = ["r0_ohm_per_km", "x0_ohm_per_km", "c0_nf_per_km"]
        .every((key) => String(draft.values[key] ?? "").trim() === "");
      return zeroSequenceEmpty
        ? <p className="tr-note">Earth-fault data is not in the catalogue. Add r0, x0 and c0 from the test or project data before running earth faults.</p>
        : <p className="tr-note">Check the zero-sequence values against the test certificate. The catalogue does not contain them.</p>;
    }

    if (tab === "Reliability") {
      return (
        <p className="tr-note">Reliability values are optional. They are used by reliability studies; leave them empty if the project has no data.</p>
      );
    }

    return null;
  };

  const renderResults = ({ draftItem, buses }: EditorContext<Line>) => {
    const totals = lineTotals(draftItem as unknown as Line, buses, frequencyHz);
    const lfRow = lf?.lines?.[line.id];
    const fromFault = faults?.[line.from_bus];
    const toFault = faults?.[line.to_bus];
    return (
      <>
        {lfRow ? (
          <div className="tr-facts">
            <Fact label="Loading" value={fixed(lfRow.loading_percent, 1)} unit="%" />
            <Fact label="Current" value={fixed(lfRow.i_ka * 1000, lfRow.i_ka < 0.01 ? 1 : 0)} unit="A" />
            <Fact label="Active power" value={power(lfRow.p_from_mw, "W").value} unit={power(lfRow.p_from_mw, "W").unit} />
            <Fact label="Reactive power" value={power(lfRow.q_from_mvar, "var").value} unit={power(lfRow.q_from_mvar, "var").unit} />
            {lfRow.pl_mw != null && Number.isFinite(lfRow.pl_mw) && (
              <Fact label="Losses" value={power(lfRow.pl_mw, "W").value} unit={power(lfRow.pl_mw, "W").unit} />
            )}
          </div>
        ) : (
          <p className="tr-note">Load flow has not been run for this model.</p>
        )}
        {(fromFault || toFault) && (
          <div className="tr-facts">
            {fromFault?.ikss_ka != null && (
              <Fact label="From bus I″k" value={fixed(fromFault.ikss_ka, 2)} unit="kA" />
            )}
            {toFault?.ikss_ka != null && (
              <Fact label="To bus I″k" value={fixed(toFault.ikss_ka, 2)} unit="kA" />
            )}
          </div>
        )}
        <div className="tr-facts">
          <Fact label="Line impedance" value={totals.impedance_ohm.toFixed(3)} unit=" Ω" />
          <Fact label="Charging MVAr" value={totals.charging_mvar.toFixed(2)} unit=" MVAr" />
          <Fact label="Combined rating" value={totals.combined_current_ka.toFixed(3)} unit=" kA" />
        </div>
      </>
    );
  };

  return (
    <EditorDialog
      key={line.id}
      item={line}
      dialogClassName="cable-dialog"
      idPrefix="cl"
      tabsLabel="Cable and line sections"
      tabs={EDIT_TABS}
      fields={LINE_FIELDS}
      readField={readLineField}
      check={checkLine}
      onSave={handleSave}
      catalogue={catalogue}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}
