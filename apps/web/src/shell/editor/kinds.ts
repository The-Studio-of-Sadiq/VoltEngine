import type { ElementKind } from "../../model/flow";

const EDITOR_KINDS = new Set<ElementKind>(["transformer", "line", "switch", "generator"]);

export function hasEditor(kind: ElementKind): boolean {
  return EDITOR_KINDS.has(kind);
}
