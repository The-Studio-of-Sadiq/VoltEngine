import type { Battery, Charger, DcBus, DcLine, DcLoad, EarthingGrid } from "../model/voltgrid";
import type { Grid } from "../model/flow";

export type DcListKey = "dc_buses" | "batteries" | "chargers" | "dc_loads" | "dc_lines" | "earthing_grids";
export function parseOptionalNumber(value: string): number | undefined {
  if (value.trim() === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}
export function nextDcId(grid: Grid, prefix: string): string {
  const ids = [
    ...(grid.dc_buses ?? []), ...(grid.batteries ?? []), ...(grid.chargers ?? []),
    ...(grid.dc_loads ?? []), ...(grid.dc_lines ?? []), ...(grid.earthing_grids ?? []),
  ].map((item) => item.id);
  let index = 1;
  while (ids.includes(`${prefix}-${index}`)) index++;
  return `${prefix}-${index}`;
}
export function withDcSchema(grid: Grid): Grid {
  return grid.schema_version === "1.0" ? { ...grid, schema_version: "1.1" } : grid;
}
export function addDcBus(grid: Grid): Grid {
  const id = nextDcId(grid, "dc-bus");
  const item: DcBus = { id, name: `DC Bus ${id.slice(7)}`, vn_v: 110 };
  return { ...withDcSchema(grid), dc_buses: [...(grid.dc_buses ?? []), item] };
}
export function addDcItem(grid: Grid, kind: Exclude<DcListKey, "dc_buses">): Grid {
  let model = grid;
  if (!(grid.dc_buses ?? []).length) model = addDcBus(grid);
  const dcBus = model.dc_buses![0].id;
  const id = nextDcId(model, kind.replace("dc_", "").replace("earthing_grids", "earth"));
  const additions: Record<Exclude<DcListKey, "dc_buses">, Battery | Charger | DcLoad | DcLine | EarthingGrid> = {
    batteries: { id, name: `Battery ${id}`, dc_bus: dcBus, chemistry: "lead_acid_vla", cells: 55, capacity_ah: 200, capacity_rate_h: 8, v_cell_float: 2.23, v_cell_end: 1.75, temperature_c: 25, aging_factor: 1.25, design_margin: 1.1 },
    chargers: { id, name: `Charger ${id}`, ac_bus: model.buses?.[0]?.id ?? "", dc_bus: dcBus, rated_a: 20, efficiency_percent: 90 },
    dc_loads: { id, name: `DC Load ${id}`, dc_bus: dcBus, kind: "continuous", duty_cycle: [{ start_min: 0, duration_min: 60, current_a: 1 }] },
    dc_lines: { id, name: `DC Cable ${id}`, from_dc_bus: dcBus, to_dc_bus: model.dc_buses![1]?.id ?? dcBus, length_m: 10, r_ohm_per_km: 0.1, max_i_a: 100 },
    earthing_grids: { id, name: `Earthing Grid ${id}`, bus: model.buses?.[0]?.id ?? "", length_m: 40, width_m: 40, spacing_m: 5, burial_depth_m: 0.5, conductor_mm2: 95, conductor_material: "copper_annealed", rods: 0, rod_length_m: 3, rods_on_perimeter: false, soil_resistivity_ohm_m: 100, fault_duration_s: 0.5, body_weight_kg: 70, split_factor: 1, ambient_temp_c: 40 },
  };
  return { ...withDcSchema(model), [kind]: [...(model[kind] ?? []), additions[kind]] } as Grid;
}
export function patchDcItem<K extends DcListKey>(grid: Grid, kind: K, id: string, patch: Partial<NonNullable<Grid[K]>[number]>): Grid {
  return { ...grid, [kind]: (grid[kind] ?? []).map((item) => {
    if (item.id !== id) return item;
    const next = { ...item, ...patch } as Record<string, unknown>;
    for (const [key, value] of Object.entries(patch)) if (value === undefined) delete next[key];
    return next;
  }) } as Grid;
}
export function deleteDcItem<K extends DcListKey>(grid: Grid, kind: K, id: string): Grid {
  return { ...grid, [kind]: (grid[kind] ?? []).filter((item) => item.id !== id) } as Grid;
}
