import type { ElementKind } from "../model/flow";
import { symbolMarkup } from "../model/symbols";
import { useEditor } from "../store";

/** Drawing symbol at icon size, in the current text colour. */
export function SymbolIcon({ kind, size = 18, subtype }: { kind: ElementKind; size?: number; subtype?: string }) {
  const style = useEditor((state) => state.symbolStyle);
  const reach = kind === "transformer" || kind === "transformer3w" ? 26 : 18;
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox={`${-reach} ${-reach} ${reach * 2} ${reach * 2}`}
      fill="none"
      stroke="currentColor"
      strokeWidth={(1.4 * reach * 2) / size}
      strokeLinejoin="round"
      strokeLinecap="round"
      dangerouslySetInnerHTML={{ __html: symbolMarkup(kind, { style, subtype }) }}
    />
  );
}
