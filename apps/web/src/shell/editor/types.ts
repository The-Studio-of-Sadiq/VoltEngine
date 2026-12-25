import type { ReactNode } from "react";
import type { Draft } from "../../model/draft";
import type { FieldDef } from "../../model/fields";
import type { Bus } from "../../model/voltgrid";
import type { Grid } from "../../model/flow";

export type CatalogueColumn = {
  header: string;
  align?: "left" | "right";
  cell: (record: Record<string, unknown>) => ReactNode;
};

export type CatalogueConfig = {
  kind: string;
  radioName: string;
  searchLabel: string;
  fitVoltagesLabel: string;
  emptyPackText: string;
  noVoltageMatchText: string;
  noMatchText: string;
  columns: CatalogueColumn[];
  sort: (a: Record<string, unknown>, b: Record<string, unknown>) => number;
  fromCatalogue: (record: Record<string, unknown>, rating: number | null) => Record<string, unknown>;
  changedFromCatalogue: (
    item: Record<string, unknown>,
    record: Record<string, unknown>,
  ) => Array<{ key: string; now: unknown; type: unknown }>;
  matchesFilters?: (record: Record<string, unknown>) => boolean;
  fitsVoltage?: (record: Record<string, unknown>, draft: Draft, buses: Bus[]) => boolean;
  /** Current range of a record that needs a user-chosen rating, or null for a fixed rating. */
  ratingRange?: (record: Record<string, unknown>) => [number, number] | null;
  /** Rating chosen in the picker for a range record; null until the user enters one. */
  previewRating?: number | null;
  onPreviewRatingChange?: (rating: number | null) => void;
  /** Why the picked record cannot be applied with the chosen rating, or null. */
  canApply?: (record: Record<string, unknown>, rating: number | null, draftItem?: Record<string, unknown>) => string | null;
  renderFilters?: (records: Record<string, unknown>[]) => ReactNode;
  renderPreviewNotes?: (
    pickedRecord: Record<string, unknown>,
    mapped: Record<string, unknown>,
    draft: Draft,
  ) => ReactNode;
  renderPreviewControls?: (pickedRecord: Record<string, unknown>) => ReactNode;
  onRecordsLoaded?: (records: Record<string, unknown>[]) => void;
  onPickRecord?: (record: Record<string, unknown>) => void;
};

export type EditorContext<T> = {
  item: T;
  draft: Draft;
  draftItem: Record<string, unknown>;
  buses: Bus[];
  changed: boolean;
  setField: (key: string, value: string | boolean) => void;
};

export type EditorDialogProps<T extends { id: string; catalog_ref?: string | null; reliability?: unknown }> = {
  item: T;
  dialogClassName?: string;
  idPrefix: string;
  tabsLabel: string;
  tabs: readonly string[];
  fields: FieldDef[];
  readField: (item: T | Record<string, unknown>, def: FieldDef) => unknown;
  check: (item: Record<string, unknown>, buses: Bus[], grid: Grid) => { errors: Record<string, string>; warnings: string[] };
  onSave: (patch: Record<string, unknown>) => void;
  onFieldChange?: (
    values: Record<string, string | boolean>,
    key: string,
    value: string | boolean,
  ) => Record<string, string | boolean>;
  catalogue?: CatalogueConfig;
  renderTabExtras?: (tab: string, ctx: EditorContext<T>) => ReactNode;
  renderResults?: (ctx: EditorContext<T>) => ReactNode;
};
