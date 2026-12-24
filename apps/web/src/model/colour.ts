/** Colour by voltage level, loading or voltage deviation. Pure, testable. */
import type { ColorMode } from "../store";
import type { Grid } from "./flow";
import type { StudyResults } from "./voltgrid";

export type ColourLevel = "low" | "mid" | "high" | null;

export function loadLevel(loading: number | null | undefined): ColourLevel {
  if (loading == null || !Number.isFinite(loading)) return null;
  if (loading >= 100) return "high";
  if (loading >= 80) return "mid";
  return "low";
}

export function deviationLevel(vm_pu: number | null | undefined): ColourLevel {
  if (vm_pu == null || !Number.isFinite(vm_pu)) return null;
  const deviation = Math.abs(vm_pu - 1);
  if (deviation > 0.07 + 1e-9) return "high";
  if (deviation > 0.05 + 1e-9) return "mid";
  return "low";
}

/** Voltage level bucket: 33 kV and above high, 1 kV and above mid, else low. */
export function voltageLevel(vn_kv: number | null | undefined): ColourLevel {
  if (vn_kv == null || !Number.isFinite(vn_kv)) return null;
  if (vn_kv >= 33) return "high";
  if (vn_kv >= 1) return "mid";
  return "low";
}

type Point = { id: string; bus: string };

const singleBus = (grid: Grid): Point[] => [
  ...(grid.external_grids ?? []), ...(grid.loads ?? []), ...(grid.motors ?? []), ...(grid.static_generators ?? []),
  ...(grid.generators ?? []), ...(grid.storages ?? []), ...(grid.shunts ?? []),
];

function busOf(grid: Grid, id: string): string | undefined {
  for (const bus of grid.buses ?? []) if (bus.id === id) return bus.id;
  for (const item of singleBus(grid)) if (item.id === id) return item.bus;
  for (const line of grid.lines ?? []) if (line.id === id) return line.from_bus;
  for (const t of grid.transformers ?? []) if (t.id === id) return t.hv_bus;
  for (const t of grid.transformers3w ?? []) if (t.id === id) return t.hv_bus;
  return undefined;
}

function loadingOf(results: StudyResults | null, id: string): number | null {
  const line = results?.lines?.[id];
  if (line && typeof line.loading_percent === "number") return line.loading_percent;
  const tr = results?.transformers?.[id];
  if (tr && typeof tr.loading_percent === "number") return tr.loading_percent;
  const tr3w = results?.transformers3w?.[id];
  if (tr3w && typeof tr3w.loading_percent === "number") return tr3w.loading_percent;
  return null;
}

function vmOf(results: StudyResults | null, bus: string): number | null {
  const vm = results?.buses?.[bus]?.vm_pu;
  return typeof vm === "number" ? vm : null;
}

/** Colour level per element (bus, line, transformer, source) for a colour mode. */
export function elementColours(mode: ColorMode, grid: Grid, results: StudyResults | null): Map<string, ColourLevel> {
  const colours = new Map<string, ColourLevel>();
  if (mode === "none") return colours;
  const ids = new Set<string>();
  for (const bus of grid.buses ?? []) ids.add(bus.id);
  for (const line of grid.lines ?? []) ids.add(line.id);
  for (const t of grid.transformers ?? []) ids.add(t.id);
  for (const t of grid.transformers3w ?? []) ids.add(t.id);
  for (const item of singleBus(grid)) ids.add(item.id);
  for (const id of ids) {
    const bus = busOf(grid, id);
    const vn_kv = bus ? grid.buses?.find((item) => item.id === bus)?.vn_kv : undefined;
    const loading = loadingOf(results, id);
    const vm = bus ? vmOf(results, bus) : null;
    let level: ColourLevel = null;
    if (mode === "voltage") level = voltageLevel(vn_kv);
    else if (mode === "loading") level = loadLevel(loading);
    else if (mode === "deviation") level = deviationLevel(vm);
    if (level) colours.set(id, level);
  }
  return colours;
}
