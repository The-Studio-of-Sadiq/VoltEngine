import { useState } from "react";
import type { Grid } from "../model/flow";
import type { Battery, DcLoad, EarthingGrid } from "../model/voltgrid";
import type { DcListKey } from "./dcEarthingData";
import { addDcBus, addDcItem, deleteDcItem, parseOptionalNumber, patchDcItem } from "./dcEarthingData";

type Item = { id: string; name?: string };
type Props = { grid: Grid; updateGrid: (updater: (grid: Grid) => Grid) => void };
const configs: Array<{ key: DcListKey; title: string; items: (grid: Grid) => Item[] }> = [
  { key: "dc_buses", title: "DC buses", items: (g) => g.dc_buses ?? [] },
  { key: "batteries", title: "Batteries", items: (g) => g.batteries ?? [] },
  { key: "chargers", title: "Chargers", items: (g) => g.chargers ?? [] },
  { key: "dc_loads", title: "DC loads", items: (g) => g.dc_loads ?? [] },
  { key: "dc_lines", title: "DC lines", items: (g) => g.dc_lines ?? [] },
  { key: "earthing_grids", title: "Earthing grids", items: (g) => g.earthing_grids ?? [] },
];
const chemistries = ["lead_acid_vla", "lead_acid_vrla", "nicd", "li_ion"];
const ktTableOptions: Array<[string, string]> = [
  ["", "Auto — recommended published table"],
  ["eskom-fcp-160", "Eskom FCP lead-acid 1.60 V/cell (C10)"],
  ["eskom-fcp-165", "Eskom FCP lead-acid 1.65 V/cell (C10)"],
  ["eskom-fcp-170", "Eskom FCP lead-acid 1.70 V/cell (C10)"],
  ["eskom-fcp-175", "Eskom FCP lead-acid 1.75 V/cell (C10)"],
  ["eskom-fcp-180", "Eskom FCP lead-acid 1.80 V/cell (C10)"],
  ["eskom-fcp-185", "Eskom FCP lead-acid 1.85 V/cell (C10)"],
  ["eskom-vantage-nicd-100", "Eskom Vantage NiCd 1.00 V/cell (C5)"],
  ["eskom-vantage-nicd-105", "Eskom Vantage NiCd 1.05 V/cell (C5)"],
  ["eskom-vantage-nicd-110", "Eskom Vantage NiCd 1.10 V/cell (C5)"],
  ["eskom-vantage-nicd-114", "Eskom Vantage NiCd 1.14 V/cell (C5)"],
  ["eskom-lrange-nicd-100", "Eskom L-range NiCd 1.00 V/cell (C5)"],
  ["eskom-lrange-nicd-102", "Eskom L-range NiCd 1.02 V/cell (C5)"],
  ["eskom-lrange-nicd-105", "Eskom L-range NiCd 1.05 V/cell (C5)"],
  ["eskom-lrange-nicd-110", "Eskom L-range NiCd 1.10 V/cell (C5)"],
  ["eskom-lrange-nicd-114", "Eskom L-range NiCd 1.14 V/cell (C5)"],
  ["ieee485-annex-a-175", "IEEE 485 Annex A example cell 1.75 V/cell"],
  ["typical-lead-acid-175", "Typical lead-acid 1.75 V/cell (C8, Tiza)"],
];
const materials = ["copper_annealed", "copper_hard", "copper_clad_steel_40", "copper_clad_steel_30", "aluminum", "steel_1020", "stainless_clad_steel", "zinc_coated_steel"];

export function DcEarthingEditor({ grid, updateGrid }: Props) {
  const [selected, setSelected] = useState<Record<DcListKey, string>>({ dc_buses: "", batteries: "", chargers: "", dc_loads: "", dc_lines: "", earthing_grids: "" });
  const buses = grid.dc_buses ?? [];
  const acBuses = grid.buses ?? [];
  const patch = (kind: DcListKey, id: string, values: Record<string, unknown>) => updateGrid((g) => patchDcItem(g, kind, id, values as never));
  const field = (kind: DcListKey, item: Item, key: string, label: string, unit = "", optional = false) => {
    const value = (item as unknown as Record<string, unknown>)[key];
    return <label className="property-field" key={key}><span>{label}{unit && <small>{unit}</small>}</span><div className="input-unit"><input type="number" step="any" value={value == null ? "" : String(value)} onChange={(e) => { const parsed = parseOptionalNumber(e.target.value); if (parsed === undefined && !optional) return; patch(kind, item.id, { [key]: parsed }); }} /><small>{unit}</small></div></label>;
  };
  const text = (kind: DcListKey, item: Item, key: string, label: string) => <label className="property-field" key={key}><span>{label}</span><input value={String((item as unknown as Record<string, unknown>)[key] ?? "")} onChange={(e) => patch(kind, item.id, { [key]: e.target.value })} /></label>;
  const select = (kind: DcListKey, item: Item, key: string, label: string, options: Array<[string, string]>) => <label className="property-field" key={key}><span>{label}</span><select value={String((item as unknown as Record<string, unknown>)[key] ?? options[0]?.[0] ?? "")} onChange={(e) => patch(kind, item.id, { [key]: e.target.value })}>{options.map(([v, title]) => <option key={v} value={v}>{title}</option>)}</select></label>;
  const busOptions = (list: Array<{ id: string; name?: string }>) => list.map((b) => [b.id, b.name ? `${b.name} (${b.id})` : b.id] as [string, string]);
  const renderFields = (kind: DcListKey, item: Item) => {
    switch (kind) {
      case "dc_buses": return <>{text(kind, item, "name", "Name")}{field(kind, item, "vn_v", "Nominal voltage", "V")}</>;
      case "batteries": {
        const b = item as Battery;
        return <>{text(kind,item,"name","Name")}{select(kind,item,"dc_bus","DC bus",busOptions(buses))}{select(kind,item,"chemistry","Chemistry",chemistries.map(x=>[x,x]))}{field(kind,item,"cells","Cells")}{field(kind,item,"capacity_ah","Capacity","Ah")}{field(kind,item,"capacity_rate_h","Capacity rate","h")}{field(kind,item,"v_cell_float","Float voltage","V/cell")}{field(kind,item,"v_cell_end","End voltage","V/cell")}{field(kind,item,"internal_r_mohm","Internal resistance","mΩ/cell",true)}{field(kind,item,"temperature_c","Temperature","°C",true)}{field(kind,item,"aging_factor","Aging factor")}{field(kind,item,"design_margin","Design margin")}{select(kind,item,"kt_table","Kt table (built-in)",ktTableOptions)}
          <div className="dc-subtable"><b>Kt curve [minutes, Kt]</b>{(b.kt_curve ?? []).map(([minute, kt], i) => <div className="dc-row" key={i}><input aria-label="Kt minutes" type="number" value={String(minute)} onChange={e=>{const next=[...(b.kt_curve??[])];next[i]=[Number(e.target.value),next[i][1]];patch(kind,item.id,{kt_curve:next});}}/><input aria-label="Kt value" type="number" step="any" value={String(kt)} onChange={e=>{const next=[...(b.kt_curve??[])];next[i]=[next[i][0],Number(e.target.value)];patch(kind,item.id,{kt_curve:next});}}/><button className="mini-button" onClick={()=>patch(kind,item.id,{kt_curve:(b.kt_curve??[]).filter((_,n)=>n!==i)})}>Remove</button></div>)}<button className="toolbar-btn" onClick={()=>patch(kind,item.id,{kt_curve:[...(b.kt_curve??[]),[0,1]]})}>Add Kt row</button></div></>;
      }
      case "chargers": return <>{text(kind,item,"name","Name")}{select(kind,item,"ac_bus","AC bus",busOptions(acBuses))}{select(kind,item,"dc_bus","DC bus",busOptions(buses))}{field(kind,item,"rated_a","Rated current","A")}{field(kind,item,"efficiency_percent","Efficiency","%")}</>;
      case "dc_loads": {
        const l=item as DcLoad;
        return <>{text(kind,item,"name","Name")}{select(kind,item,"dc_bus","DC bus",busOptions(buses))}{select(kind,item,"kind","Kind",["continuous","momentary","noncontinuous"].map(x=>[x,x]))}<div className="dc-subtable"><b>Duty cycle</b>{(l.duty_cycle??[]).map((step,i)=><div className="dc-row" key={i}>{(["start_min","duration_min","current_a"] as const).map(k=><input aria-label={k} key={k} type="number" step="any" value={String(step[k]??"")} onChange={e=>{const next=[...(l.duty_cycle??[])];next[i]={...next[i],[k]:parseOptionalNumber(e.target.value)};patch(kind,item.id,{duty_cycle:next});}}/>)}<button className="mini-button" onClick={()=>patch(kind,item.id,{duty_cycle:(l.duty_cycle??[]).filter((_,n)=>n!==i)})}>Remove</button></div>)}<button className="toolbar-btn" onClick={()=>patch(kind,item.id,{duty_cycle:[...(l.duty_cycle??[]),{start_min:0,duration_min:1,current_a:1}]})}>Add duty step</button></div></>;
      }
      case "dc_lines": return <>{text(kind,item,"name","Name")}{select(kind,item,"from_dc_bus","From DC bus",busOptions(buses))}{select(kind,item,"to_dc_bus","To DC bus",busOptions(buses))}{field(kind,item,"length_m","Length","m")}{field(kind,item,"r_ohm_per_km","Resistance","Ω/km")}{field(kind,item,"max_i_a","Maximum current","A")}</>;
      case "earthing_grids": return <>{text(kind,item,"name","Name")}{select(kind,item,"bus","AC bus",busOptions(acBuses))}{field(kind,item,"length_m","Length","m")}{field(kind,item,"width_m","Width","m")}{field(kind,item,"spacing_m","Spacing","m")}{field(kind,item,"burial_depth_m","Burial depth","m")}{field(kind,item,"conductor_mm2","Conductor area","mm²")}{field(kind,item,"conductor_diameter_m","Conductor diameter","m",true)}{select(kind,item,"conductor_material","Conductor material",materials.map(x=>[x,x]))}{field(kind,item,"rods","Rods")}{field(kind,item,"rod_length_m","Rod length","m")}{<label className="property-field" key="rods_on_perimeter"><span>Rods on perimeter</span><input type="checkbox" checked={Boolean((item as EarthingGrid).rods_on_perimeter)} onChange={e=>patch(kind,item.id,{rods_on_perimeter:e.target.checked})}/></label>}{field(kind,item,"soil_resistivity_ohm_m","Soil resistivity (layer 1)","Ω·m")}{field(kind,item,"soil_resistivity2_ohm_m","Soil resistivity (layer 2)","Ω·m",true)}{field(kind,item,"soil_layer_depth_m","Upper layer depth","m",true)}{field(kind,item,"surface_layer_ohm_m","Surface layer resistivity","Ω·m",true)}{field(kind,item,"surface_layer_m","Surface layer thickness","m",true)}{field(kind,item,"fault_duration_s","Fault duration","s")}{select(kind,item,"body_weight_kg","Body weight",[["50","50 kg"],["70","70 kg"]])}{field(kind,item,"split_factor","Split factor")}{field(kind,item,"x_r_ratio","X/R ratio","",true)}{field(kind,item,"ambient_temp_c","Ambient temperature","°C")}</>;
    }
  };
  return <section className="dc-editor"><div className="data-note">DC equipment and IEEE 80 earthing data. Changes are undoable and saved with the grid.</div>{configs.map(({key,title,items})=>{const list=items(grid);const id=selected[key] && list.some(x=>x.id===selected[key])?selected[key]:list[0]?.id;const item=list.find(x=>x.id===id);return <section className="dc-section" key={key}><header><b>{title} <small>{list.length}</small></b><div><button className="toolbar-btn" onClick={()=>{updateGrid(g=>key==="dc_buses"?addDcBus(g):addDcItem(g,key));}}>Add</button><button className="toolbar-btn" disabled={!item} onClick={()=>{if(item)updateGrid(g=>deleteDcItem(g,key,item.id));setSelected(s=>({...s,[key]:""}));}}>Delete</button></div></header>{list.length>0&&<label className="property-field"><span>Item</span><select value={id??""} onChange={e=>setSelected(s=>({...s,[key]:e.target.value}))}>{list.map(x=><option key={x.id} value={x.id}>{x.name||x.id} ({x.id})</option>)}</select></label>}{item?<div className="dc-fields">{renderFields(key,item)}</div>:<p className="drawer-empty">No {title.toLowerCase()} yet.</p>}</section>;})}</section>;
}
