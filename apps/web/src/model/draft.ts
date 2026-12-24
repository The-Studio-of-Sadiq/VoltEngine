import type { FieldDef } from "./fields";

export type Draft = {
  values: Record<string, string | boolean>;
  catalog_ref: string | null;
};

export type PreviewRow = {
  key: string;
  label: string;
  now: string;
  next: string;
};

/** Read a field's raw value from an element or draft record, including nested `reliability.*` keys. */
export function readField(item: object, def: FieldDef): unknown {
  const rec = item as Record<string, unknown>;
  if (def.key.startsWith("reliability.")) {
    const sub = def.key.slice("reliability.".length);
    const rel = rec.reliability;
    return rec[def.key] !== undefined
      ? rec[def.key]
      : rel && typeof rel === "object"
        ? (rel as Record<string, unknown>)[sub]
        : undefined;
  }
  return rec[def.key];
}

export function buildDraft<T extends object>(
  item: T,
  fields: FieldDef[],
  read: (item: T, def: FieldDef) => unknown,
): Draft {
  const values: Record<string, string | boolean> = {};
  for (const def of fields) {
    const val = read(item, def);
    if (def.kind === "flag") {
      values[def.key] = val == null ? def.fallback === true : Boolean(val);
    } else if (val != null) {
      values[def.key] = String(val);
    } else if ((def.kind === "number" || def.kind === "integer") && def.fallback != null) {
      values[def.key] = String(def.fallback);
    } else {
      values[def.key] = "";
    }
  }
  const ref = (item as { catalog_ref?: unknown }).catalog_ref;
  return { values, catalog_ref: typeof ref === "string" ? ref : null };
}

export function parseValue(def: FieldDef, raw: string | boolean): unknown {
  if (def.kind === "flag") return Boolean(raw);
  const text = raw == null ? "" : String(raw);
  if (def.kind === "number" || def.kind === "integer") {
    if (text.trim() === "") return null;
    const num = Number(text.trim());
    return Number.isFinite(num) ? num : text;
  }
  if (def.optional && text.trim() === "") {
    return null;
  }
  return text;
}

export function draftAsItem(draft: Draft, fields: FieldDef[]): Record<string, unknown> {
  const item: Record<string, unknown> = { catalog_ref: draft.catalog_ref };
  const reliability: Record<string, unknown> = {};
  for (const def of fields) {
    const parsed = parseValue(def, draft.values[def.key]);
    if (def.key.startsWith("reliability.")) {
      reliability[def.key.slice("reliability.".length)] = parsed;
    } else {
      item[def.key] = parsed;
    }
  }
  item.reliability = reliability;
  return item;
}

export function draftPatch(
  draft: Draft,
  initial: Draft,
  fields: FieldDef[],
  currentReliability?: unknown,
): { changed: boolean; patch: Record<string, unknown> } {
  const patch: Record<string, unknown> = {};
  const relPatch: Record<string, unknown> = {};
  let changed = false;
  if (draft.catalog_ref !== initial.catalog_ref) {
    patch.catalog_ref = draft.catalog_ref;
    changed = true;
  }
  for (const def of fields) {
    const nowRaw = draft.values[def.key];
    const initRaw = initial.values[def.key];
    if (nowRaw === initRaw) continue;
    const nowVal = parseValue(def, nowRaw);
    const initVal = parseValue(def, initRaw);
    if (Object.is(nowVal, initVal)) continue;
    changed = true;
    if (def.key.startsWith("reliability.")) {
      relPatch[def.key.slice("reliability.".length)] = nowVal;
    } else {
      patch[def.key] = nowVal;
    }
  }
  if (Object.keys(relPatch).length > 0) {
    const existing = currentReliability && typeof currentReliability === "object"
      ? currentReliability as Record<string, unknown>
      : {};
    patch.reliability = { ...existing, ...relPatch };
  }
  return { changed, patch };
}

export function formatPreviewValue(def: FieldDef, value: unknown): string {
  if (value == null || value === "") return "—";
  if (def.kind === "flag") return value ? "Yes" : "No";
  if (def.kind === "choice" && def.options) {
    const found = def.options.find(([id]) => id === value);
    if (found) return found[1];
  }
  const text = typeof value === "number" ? String(+value.toFixed(4)) : String(value);
  return def.unit ? `${text} ${def.unit}` : text;
}

export function previewRows(
  mapped: Record<string, unknown>,
  draftItem: Record<string, unknown>,
  fields: FieldDef[],
  read: (item: Record<string, unknown>, def: FieldDef) => unknown,
): PreviewRow[] {
  const fieldByKey = new Map(fields.map((def) => [def.key, def]));
  const rows: PreviewRow[] = [];
  for (const [key, nextVal] of Object.entries(mapped)) {
    if (key === "catalog_ref") continue;
    const def = fieldByKey.get(key);
    if (!def) continue;
    const nowVal = read(draftItem, def);
    const same = typeof nowVal === "number" && typeof nextVal === "number"
      ? Math.abs(nowVal - nextVal) <= 1e-9 * Math.max(Math.abs(nowVal), Math.abs(nextVal), 1e-30)
      : nowVal === nextVal;
    if (!same) {
      rows.push({
        key,
        label: def.label,
        now: formatPreviewValue(def, nowVal),
        next: formatPreviewValue(def, nextVal),
      });
    }
  }
  return rows;
}

export function applyMapped(
  draft: Draft,
  mapped: Record<string, unknown>,
  fields: FieldDef[],
): Draft {
  const fieldByKey = new Map(fields.map((def) => [def.key, def]));
  const nextValues = { ...draft.values };
  for (const [key, val] of Object.entries(mapped)) {
    if (key === "catalog_ref") continue;
    const def = fieldByKey.get(key);
    if (!def) continue;
    nextValues[key] = def.kind === "flag" ? Boolean(val) : String(val);
  }
  const nextRef = typeof mapped.catalog_ref === "string" ? mapped.catalog_ref : null;
  return {
    values: nextValues,
    catalog_ref: nextRef ?? draft.catalog_ref,
  };
}
