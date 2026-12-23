/** Single-line-diagram symbols, centred on 0,0 and drawn for a vertical wire.
 *
 *  One source for the canvas, the palette and the SVG/PNG export, so a printed
 *  drawing always matches the screen. Strokes inherit `currentColor` from the
 *  parent group; `paper` fills closed shapes so wires never show through.
 */

export type SymbolStyle = "iec" | "ieee";
export type SymbolOptions = { style?: SymbolStyle; subtype?: string; closed?: boolean; paper?: string };

/** Half height of the symbol: where the wire meets it above and below. */
export function symbolHalf(kind: string): number {
  if (kind === "transformer") return 24;
  if (kind === "transformer3w") return 25;
  if (kind === "switch") return 16;
  return 14;
}

const SOLID = 'fill="currentColor" stroke="none"';

function switchSymbol(options: SymbolOptions): string {
  const [base = "CB", instrument = ""] = (options.subtype ?? "CB").toUpperCase().split("+");
  const open = options.closed === false;
  const blade = open ? '<path d="M0 9L-13-5"/>' : '<path d="M0 9L-8-8"/>';
  const leads = '<path d="M0-16V-9M0 16V9"/>';
  let body: string;
  if (base === "FUSE") body = `<rect x="-6" y="-12" width="12" height="24" fill="${options.paper ?? "none"}"/><path d="M0-16V16"/>`;
  else if (options.style === "ieee" && base === "CB") body = `<path d="M0-16V-9M0 16V9"/><rect x="-9" y="-9" width="18" height="18" fill="${open ? options.paper ?? "none" : "currentColor"}"/>`;
  else if (base === "DS") body = `${leads}<path d="M-6-9H6"/>${blade}`;
  else if (base === "LBS") body = `${leads}<path d="M-6-9H6"/><circle cy="-5.5" r="2.6" fill="${options.paper ?? "none"}"/>${blade}`;
  else body = `${leads}<path d="M-4-13L4-5M4-13L-4-5"/>${blade}`;
  if (instrument === "CT") body += '<circle cy="21" r="5"/>';
  if (instrument === "PT") body += '<path d="M0 20H9"/><circle cx="14" cy="20" r="5"/><circle cx="21" cy="20" r="5"/>';
  return body;
}

/** Inner SVG markup. Wrap in a group with fill="none" stroke="currentColor". */
export function symbolMarkup(kind: string, options: SymbolOptions = {}): string {
  const paper = options.paper ?? "none";
  switch (kind) {
    case "bus":
      return `<rect x="-14" y="-2.5" width="28" height="5" ${SOLID}/>`;
    case "external_grid":
      return `<rect x="-14" y="-14" width="28" height="28" fill="${paper}"/><path d="M-14 0L0-14M-14 14L14-14M0 14L14 0"/>`;
    case "transformer":
      return options.style === "ieee"
        ? '<path d="M0-24V-13M0 24V13M-15-13a5 5 0 0 0 10 0a5 5 0 0 0 10 0a5 5 0 0 0 10 0M-15 13a5 5 0 0 1 10 0a5 5 0 0 1 10 0a5 5 0 0 1 10 0"/>'
        : '<circle cy="-9" r="15"/><circle cy="9" r="15"/>';
    case "transformer3w":
      return '<circle cy="-11" r="14"/><circle cx="-10" cy="7" r="14"/><circle cx="10" cy="7" r="14"/><path d="M-10 21V25M10 21V25"/>';
    case "line":
      return '<path d="M0-14V14M-7 0L7-7M-7 6L7-1"/>';
    case "load":
      return `<path d="M0-14V4"/><path d="M-7 2H7L0 14Z" ${SOLID}/>`;
    case "motor":
      return `<circle r="14" fill="${paper}"/><path d="M-5 5V-5L0 2 5-5V5"/>`;
    case "generator":
      return `<circle r="14" fill="${paper}"/><path d="M5-3A6 6 0 1 0 5 4V0H1"/>`;
    case "pv":
      return `<rect x="-14" y="-14" width="28" height="28" fill="${paper}"/><path d="M-14 14L14-14M-10-8H-2M-10-4H-2M2 8q2.5-5 5 0t5 0"/>`;
    case "storage":
      return '<path d="M0-14V-5M-12-5H12M-6 1H6M0 1V12"/>';
    case "shunt":
      return '<path d="M0-14V-3M-11-3H11M-11 3H11M0 3V9M-7 9H7M-4 13H4"/>';
    case "switch":
      return switchSymbol(options);
    default:
      return `<rect x="-14" y="-10" width="28" height="20" fill="${paper}"/>`;
  }
}
