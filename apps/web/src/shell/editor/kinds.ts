import type { ElementKind } from "../../model/flow";

const EDITOR_KINDS = new Set<ElementKind>([
  "transformer",
  "transformer3w",
  "line",
  "external_grid",
  "motor",
  "load",
  "bus",
  "pv",
  "storage",
  "shunt",
]);

export function hasEditor(kind: ElementKind): boolean {
  return EDITOR_KINDS.has(kind);
}
