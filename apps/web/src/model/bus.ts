import { readField } from "./draft";
import { fieldError, BUS_FIELDS, type FieldDef } from "./fields";
import type { Bus, Motor, Shunt, Transformer2W } from "./voltgrid";

const FIELD_BY_KEY = new Map(BUS_FIELDS.map((def) => [def.key, def]));

export type BusGrid = {
  buses?: Bus[] | null;
  transformers?: Transformer2W[] | null;
  motors?: Motor[] | null;
  shunts?: Shunt[] | null;
};

function readNumber(item: Partial<Bus> | Record<string, unknown>, key: string): number | null {
  const def = FIELD_BY_KEY.get(key);
  const val = def ? readBusField(item, def) : undefined;
  return typeof val === "number" && Number.isFinite(val) ? val : null;
}

const formatNumber = (value: number): string => String(Number(value.toFixed(6)));

/** Read a field's raw value, including nested reliability values and field fallbacks. */
export function readBusField(
  item: Partial<Bus> | Record<string, unknown>,
  def: FieldDef,
): unknown {
  const raw = readField(item, def);
  if (raw === undefined || (raw === null && !def.optional)) {
    return def.fallback !== undefined ? def.fallback : raw;
  }
  return raw;
}

export function checkBus(
  item: Partial<Bus> | Record<string, unknown>,
  _buses: Bus[],
  grid?: BusGrid,
): { errors: Record<string, string>; warnings: string[] } {
  const errors: Record<string, string> = {};
  const warnings: string[] = [];

  for (const def of BUS_FIELDS) {
    const val = readBusField(item, def);
    const err = fieldError(def, val);
    if (err) errors[def.key] = err;
  }

  if (!grid) return { errors, warnings };

  const vnKv = readNumber(item, "vn_kv");
  if (vnKv == null || vnKv <= 0) return { errors, warnings };

  const voltageWarning = (element: string, rated: number | null | undefined, position: string) => {
    if (rated == null) return;
    if (Math.abs(rated - vnKv) > 1e-9) {
      warnings.push(
        `${element} ${position} rating ${formatNumber(rated)} kV differs from this busbar's ${formatNumber(vnKv)} kV.`,
      );
    }
  };

  for (const transformer of grid.transformers ?? []) {
    if (transformer.hv_bus === item.id) voltageWarning(transformer.name || transformer.id, transformer.vn_hv_kv, "HV");
    if (transformer.lv_bus === item.id) voltageWarning(transformer.name || transformer.id, transformer.vn_lv_kv, "LV");
  }
  for (const motor of grid.motors ?? []) {
    if (motor.bus === item.id) voltageWarning(motor.name || motor.id, motor.vn_kv, "motor");
  }
  for (const shunt of grid.shunts ?? []) {
    if (shunt.bus === item.id) voltageWarning(shunt.name || shunt.id, shunt.vn_kv, "shunt");
  }

  return { errors, warnings };
}