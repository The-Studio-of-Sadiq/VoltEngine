import type { ElementKind } from "../../model/flow";

const EDITOR_KINDS = new Set<ElementKind>(["transformer", "line", "switch"]);

export function hasEditor(kind: ElementKind): boolean {
  return EDITOR_KINDS.has(kind);
}
