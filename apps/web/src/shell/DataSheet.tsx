import { useState } from "react";
import { useApp } from "../app/controller";
import { elementName, objectRecord, records, updateProperty } from "../app/helpers";
import { DcEarthingEditor } from "../components/DcEarthingEditor";
import type { ElementKind } from "../model/flow";

const SHEETS: Array<{ kind: ElementKind; title: string; columns: Array<[string, string]> }> = [
  { kind: "bus", title: "Busbars", columns: [["vn_kv", "Voltage, kV"]] },
  { kind: "transformer", title: "Transformers", columns: [["sn_mva", "Rating, MVA"], ["vn_hv_kv", "HV, kV"], ["vn_lv_kv", "LV, kV"], ["vk_percent", "Impedance, %"], ["vkr_percent", "Resistance, %"], ["tap_pos", "Tap position"]] },
  { kind: "line", title: "Cables and lines", columns: [["length_km", "Length, km"], ["r_ohm_per_km", "R, Ω/km"], ["x_ohm_per_km", "X, Ω/km"], ["max_i_ka", "Rated current, kA"]] },
  { kind: "load", title: "Loads", columns: [["p_mw", "Active, MW"], ["q_mvar", "Reactive, Mvar"]] },
  { kind: "motor", title: "Motors", columns: [["pn_mech_mw", "Mechanical, MW"], ["cos_phi", "Power factor"], ["efficiency_percent", "Efficiency, %"]] },
  { kind: "pv", title: "Solar PV", columns: [["p_mw", "Active, MW"], ["q_mvar", "Reactive, Mvar"], ["sn_mva", "Rating, MVA"]] },
  { kind: "generator", title: "Generators", columns: [["p_mw", "Active, MW"], ["sn_mva", "Rating, MVA"], ["vm_pu", "Voltage, pu"], ["cos_phi", "Power factor"], ["xdss_pu", "X″d, pu"]] },
  { kind: "switch", title: "Breakers", columns: [["rated_current_a", "Rated current, A"], ["rated_breaking_ka", "Breaking, kA"], ["rated_making_ka", "Making, kA"]] },
];

/** Type numbers straight into the model, one equipment kind at a time. */
export function DataSheet() {
  const { grid, select, selectedId, updateGrid } = useApp();
  const [sheet, setSheet] = useState<ElementKind | "dc">("load");
  const current = SHEETS.find((item) => item.kind === sheet);
  return (
    <div className="data-wrap">
      <div className="sheet-tabs" role="group" aria-label="Equipment kind">
        {SHEETS.map((item) => <button key={item.kind} type="button" aria-pressed={sheet === item.kind} onClick={() => setSheet(item.kind)}>{item.title} <span>{records(grid, item.kind).length}</span></button>)}
        <button type="button" aria-pressed={sheet === "dc"} onClick={() => setSheet("dc")}>DC and earthing</button>
      </div>
      {current ? <table>
        <thead><tr><th>Name</th><th>ID</th>{current.columns.map(([, label]) => <th className="r" key={label}>{label}</th>)}</tr></thead>
        <tbody>
          {records(grid, current.kind).map((element) => (
            <tr key={element.id} className={selectedId === element.id ? "on" : ""} onClick={() => select(element.id)}>
              <td>{elementName(element)}</td><td className="dim">{element.id}</td>
              {current.columns.map(([key, label]) => {
                const value = String(objectRecord(element)[key] ?? "");
                return <td className="r" key={key}><input key={value} className="sheet-input" type="number" step="any" aria-label={`${label}, ${elementName(element)}`} defaultValue={value}
                  onKeyDown={(event) => { if (event.key === "Enter") event.currentTarget.blur(); }}
                  onBlur={(event) => { const next = event.target.value; if (next !== value && next !== "") updateGrid((model) => updateProperty(model, current.kind, element.id, key, next)); event.target.value = value; }} /></td>;
              })}
            </tr>
          ))}
          {!records(grid, current.kind).length && <tr className="plain"><td className="empty" colSpan={current.columns.length + 2}>None on this drawing yet.</td></tr>}
        </tbody>
      </table> : <DcEarthingEditor grid={grid} updateGrid={updateGrid} />}
    </div>
  );
}
