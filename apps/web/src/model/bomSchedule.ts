import type { Grid } from "./flow";

export type BomItem = { element_id: string; catalog_ref?: string | null; description?: string | null; unit: string; quantity: number; material_total: number; installation_total: number; line_total: number };
export type BomPayload = { currency: string; items: BomItem[]; totals: { material: number; installation: number; grand_total: number } };
export type Listed = { id: string; kind: string; label: string; name: string };
export type ScheduleRow = { key: string; label: string; quantity: string; description: string; cost: { material: number; installation: number; total: number } | null };

const UNITS: Record<string, string> = { meter: "m", each: "" };

export function scheduleEquipment(grid: Grid, equipment: Listed[]): Listed[] {
  const buses = new Map((grid.buses ?? []).map((bus) => [bus.id, bus]));
  const switches = new Map((grid.switches ?? []).map((item) => [item.id, item]));
  return equipment.flatMap((element) => {
    if (element.kind === "bus") {
      const bus = buses.get(element.id);
      return bus?.kind === "node" ? [] : [{ ...element, label: "Busbar" }];
    }
    if (element.kind !== "switch") return [element];
    const kind = switches.get(element.id)?.kind ?? "CB";
    return [{
      ...element,
      kind: kind === "CB" ? "breaker" : kind === "DS" ? "disconnector" : "other-switch",
      label: kind === "CB" ? "Circuit breaker" : kind === "DS" ? "Disconnector" : "Other switch",
    }];
  });
}

/** One row per catalogue item, then one per kind of equipment that has no rate. Nothing on the drawing is left out. */
export function bomSchedule(equipment: Listed[], items: BomItem[], busVoltages: string): ScheduleRow[] {
  const byId = new Map(items.map((item) => [item.element_id, item]));
  const rows = new Map<string, { label: string; count: number; unit: string; description: string; names: string[]; cost: ScheduleRow["cost"] }>();
  for (const element of equipment) {
    const item = byId.get(element.id);
    const key = item ? `${element.kind}:${item.catalog_ref ?? element.id}` : `${element.kind}:unpriced`;
    const row = rows.get(key) ?? { label: element.label, count: 0, unit: item ? UNITS[item.unit] ?? item.unit : "", description: item?.description ?? "", names: [], cost: item ? { material: 0, installation: 0, total: 0 } : null };
    row.count += item ? item.quantity : 1;
    row.names.push(element.name);
    if (item && row.cost) { row.cost.material += item.material_total; row.cost.installation += item.installation_total; row.cost.total += item.line_total; }
    rows.set(key, row);
  }
  return [...rows].map(([key, row]) => ({
    key, label: row.label, cost: row.cost,
    quantity: `${+row.count.toFixed(2)}${row.unit ? ` ${row.unit}` : ""}`,
    description: row.description || (key === "bus:unpriced" ? busVoltages : row.names.slice(0, 4).join(", ") + (row.names.length > 4 ? ` and ${row.names.length - 4} more` : "")),
  }));
}
