/** Single-line-diagram export: standalone SVG and PNG built from the same
 *  symbols, geometry, and annotations as SldCanvas. Self-contained colours and
 *  fonts (no CSS variables or external font URLs). */

import { annotate, voltageClass, type Note, type VoltageClass } from "./annotate";
import { intermediateJointIds } from "./busbarTemplates";
import { gridToFlow, type Grid } from "./flow";
import { modelKey } from "./modelKey";
import { boxNodes, pathOf, sldGeometry } from "./sldGeometry";
import { symbolMarkup } from "./symbols";
import type { StudyResults } from "./voltgrid";

const PAPER = "#FFFFFF";
const INK = "#15211C";
const MUTED = "#5D6C65";
const FONT_FAMILY = "Bahnschrift, 'DIN Alternate', Barlow, 'Segoe UI', sans-serif";

const VOLT_COLOR: Record<VoltageClass, string> = {
  ehv: "#7A3E9D",
  hv: "#1E5B9E",
  lv: "#15211C",
};

const TONE_COLOR = {
  normal: INK,
  warning: "#8A5A00",
  critical: "#B3261E",
} as const;

function esc(value: string): string {
  return value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function textWidth(text: string): number {
  return text.length * 7.5 + 8;
}

function readingsText(note: Note | undefined): string {
  if (!note?.readings.length) return "";
  return note.readings.map((r) => `${r.value} ${r.unit}`).join("   ");
}

function renderReadings(note: Note, x: number, y: number, anchor: "start" | "end" = "start"): string {
  const tspans = note.readings
    .map(
      (r, index) =>
        `<tspan fill="${TONE_COLOR[r.tone]}"${index ? ' dx="12"' : ""}>${esc(r.value)}<tspan fill="${MUTED}" font-size="11" font-weight="400" dx="3">${esc(r.unit)}</tspan></tspan>`,
    )
    .join("");
  return `<text x="${x}" y="${y}" text-anchor="${anchor}" font-size="12" font-weight="600" fill="${INK}">${tspans}</text>`;
}

export type SldExport = { svg: string; width: number; height: number };

/** Build a standalone SLD SVG from the grid layout (same positions as the canvas). */
export function buildSldSvg(grid: Grid, loadFlowResult?: StudyResults): SldExport {
  const { nodes } = gridToFlow(grid);
  const geometry = sldGeometry(grid, boxNodes(grid));
  const hiddenNames = intermediateJointIds(grid);

  const lf = loadFlowResult ?? grid.results?.load_flow;
  const { notes } = annotate(
    grid,
    lf ? { load_flow: { data: lf, key: modelKey(grid) } } : {},
    lf ? "lf" : "build",
    null,
  );

  const volt = new Map<string, VoltageClass>();
  for (const bus of grid.buses ?? []) {
    volt.set(bus.id, voltageClass(bus.vn_kv));
  }
  const singleBusItems = [
    ...(grid.external_grids ?? []),
    ...(grid.loads ?? []),
    ...(grid.motors ?? []),
    ...(grid.static_generators ?? []),
    ...(grid.generators ?? []),
    ...(grid.storages ?? []),
    ...(grid.shunts ?? []),
  ];
  const busOf = new Map<string, string>();
  for (const item of singleBusItems) {
    busOf.set(item.id, item.bus);
    const cls = volt.get(item.bus);
    if (cls) volt.set(item.id, cls);
  }
  const lineNames = new Map((grid.lines ?? []).map((line) => [line.id, line.name || line.id]));
  const itemNames = new Map([...lineNames, ...(grid.switches ?? []).map((sw) => [sw.id, sw.name || sw.id] as const), ...nodes.map((node) => [node.id, String(node.data.label ?? node.id)] as const)]);

  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  const include = (x1: number, y1: number, x2 = x1, y2 = y1) => {
    if (x1 < minX) minX = x1;
    if (y1 < minY) minY = y1;
    if (x2 > maxX) maxX = x2;
    if (y2 > maxY) maxY = y2;
  };

  const wireParts: string[] = [];
  const switchParts: string[] = [];

  for (const wire of geometry.wires) {
    const color = VOLT_COLOR[volt.get(wire.bus) ?? "lv"];
    const d = pathOf(wire.points, wire.crossings);
    for (const [px, py] of wire.points) include(px, py);
    const line = `d="${d}" fill="none" stroke="${color}" stroke-width="1.75"${wire.open ? ' stroke-dasharray="6 4"' : ""}`;
    wireParts.push(wire.crowded
      ? `<path ${line} opacity="0.6"><title>${esc(itemNames.get(wire.elementId) ?? wire.elementId)} — Drawn close to other items: no free path</title></path>`
      : `<path ${line}/>`);

    if (wire.role === "line") {
      const note = notes.get(wire.elementId);
      const name = lineNames.get(wire.elementId) ?? wire.elementId;
      const { label } = wire;
      const hasReadings = !!note?.readings.length;
      const offX = label.vertical ? 16 : label.below ? -12 : -40;
      const offY = label.vertical ? 0 : label.below ? (hasReadings ? 26 : 16) : -12;
      const tx = label.x + offX;
      const ty = label.y + offY;
      const tick = label.vertical ? `<path d="M-7 1L7-6M-7 7L7 0" fill="none" stroke="${color}" stroke-width="1.75"/>` : "";
      const subEl = note?.sub ? `<text y="${hasReadings ? 3 : 13}" font-size="11.5" fill="${MUTED}">${esc(note.sub)}</text>` : "";
      const readEl = hasReadings ? renderReadings(note!, 0, 20) : "";
      wireParts.push(
        `<g transform="translate(${label.x},${label.y})">${tick}<g transform="translate(${offX},${offY})">` +
          `<text y="${hasReadings ? -13 : -3}" font-size="12.5" font-weight="600" fill="${INK}">${esc(name)}</text>${subEl}${readEl}</g></g>`,
      );
      if (label.vertical) include(label.x - 8, label.y - 7, label.x + 8, label.y + 8);
      const lw = Math.max(textWidth(name), textWidth(note?.sub ?? ""), textWidth(readingsText(note)));
      include(tx, ty - 26, tx + lw, ty + 26);
    }

    for (const sw of wire.switches) {
      const note = notes.get(sw.id);
      const readings = note?.readings.length ? note : undefined;
      const markup = symbolMarkup("switch", { style: "iec", subtype: sw.subtype, closed: sw.closed, paper: PAPER });
      const subOrReading = readings
        ? renderReadings(readings, 0, 14)
        : note?.sub
          ? `<text y="13" font-size="11.5" fill="${MUTED}">${esc(note.sub)}</text>`
          : "";
      switchParts.push(
        `<g transform="translate(${sw.x},${sw.y})">` +
          `<g${sw.vertical ? "" : ' transform="rotate(90)"'}>` +
          `<rect x="-3" y="-9" width="6" height="18" fill="${PAPER}" stroke="none"/>` +
          `<g fill="none" stroke="currentColor" stroke-width="1.75" color="${color}">${markup}</g>` +
          "</g>" +
          `<g transform="${sw.vertical ? "translate(24,0)" : "translate(-20,34)"}">` +
          `<text y="-3" font-size="12.5" font-weight="600" fill="${INK}">${esc(sw.name)}</text>${subOrReading}</g></g>`,
      );
      include(sw.x - 26, sw.y - 26, sw.x + 26, sw.y + 26);
      const lx = sw.vertical ? sw.x + 24 : sw.x - 20;
      const ly = sw.vertical ? sw.y : sw.y + 34;
      const lw = Math.max(textWidth(sw.name), textWidth(readings ? readingsText(readings) : (note?.sub ?? "")));
      include(lx, ly - 16, lx + lw, ly + 20);
    }
  }

  const busParts: string[] = [];
  const equipParts: string[] = [];
  const noteParts: string[] = [];

  for (const node of nodes) {
    const kind = String(node.data.elementKind);
    if (kind === "annotation") {
      const x = node.position.x;
      const y = node.position.y;
      const w = Number(node.width ?? 190);
      const raw = String(node.data.text ?? node.data.label ?? "");
      const lines = raw.split(/\r?\n/);
      const h = Math.max(Number(node.height ?? 64), 22 + lines.length * 16);
      const tspans = lines.map((line, i) => `<tspan x="${x + 10}"${i ? ' dy="16"' : ""}>${esc(line)}</tspan>`).join("");
      noteParts.push(
        `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="#FFF8E6" stroke="${MUTED}" stroke-width="1.25" stroke-dasharray="5 3"/>` +
          `<text x="${x + 10}" y="${y + 20}" font-size="12" fill="${INK}">${tspans}</text>`,
      );
      include(x, y, x + w, y + h);
      continue;
    }

    const bar = geometry.bars.get(node.id);
    if (bar) {
      const color = VOLT_COLOR[volt.get(node.id) ?? "lv"];
      const name = String(node.data.label ?? node.id);
      const note = notes.get(node.id);
      const hideName = bar.dot && hiddenNames.has(bar.id);
      const reading = !hideName && note?.readings.length ? note : undefined;
      const beside = !!reading && name.length * 7.6 + 86 > bar.x2 - bar.x1;
      const barShape = bar.dot
        ? `<circle cx="${(bar.x1 + bar.x2) / 2}" cy="${bar.y}" r="5" fill="${color}"/>`
        : `<rect x="${bar.x1}" y="${bar.y - 3}" width="${bar.x2 - bar.x1}" height="6" fill="${color}"/>`;
      const nameX = bar.dot ? bar.x1 + 9 : bar.x1;
      const nameEl = hideName
        ? `<title>${esc(name)}</title>`
        : `<text x="${nameX}" y="${bar.y - 11}" font-size="12.5" font-weight="650" fill="${INK}">${esc(name)}</text>`;
      const readY = beside ? (bar.dot ? bar.y + 17 : bar.y + 5) : bar.y - 10;
      const readEl = reading ? renderReadings(reading, beside ? bar.x2 + 9 : bar.x2, readY, beside ? "start" : "end") : "";
      busParts.push((hideName ? `<g>${barShape}${nameEl}</g>` : barShape + nameEl) + readEl);

      include(bar.dot ? (bar.x1 + bar.x2) / 2 - 5 : bar.x1, bar.y - (hideName ? 6 : 24), bar.dot ? (bar.x1 + bar.x2) / 2 + 5 : bar.x2, bar.y + 6);
      if (!hideName) include(nameX, bar.y - 24, nameX + textWidth(name), bar.y);
      if (reading) {
        const rw = textWidth(readingsText(reading));
        if (beside) include(bar.x2 + 9, bar.dot ? bar.y + 4 : bar.y - 10, bar.x2 + 9 + rw, bar.dot ? bar.y + 20 : bar.y + 10);
        else include(bar.x2 - rw, bar.y - 24, bar.x2, bar.y);
      }
      continue;
    }

    const centre = geometry.centres.get(node.id);
    if (!centre) continue;
    const color = VOLT_COLOR[volt.get(node.id) ?? "lv"];
    const transformer = kind === "transformer" || kind === "transformer3w";
    const note = notes.get(node.id);
    const readings = note?.readings.length ? note : undefined;
    const labelX = transformer ? 30 : 24;
    const lineCount = 1 + (note?.sub ? 1 : 0) + (readings ? 1 : 0);
    const top = lineCount === 3 ? -13 : lineCount === 2 ? -3 : 5;
    const home =
      !transformer && kind !== "external_grid" && kind !== "generator" && kind !== "motor" && kind !== "pv"
        ? geometry.bars.get(busOf.get(node.id) ?? "")
        : undefined;
    const flip = !!home && centre.cy < home.y;
    const symTransform = node.data.rotation ? `rotate(${node.data.rotation})` : flip ? "rotate(180)" : undefined;
    const symKind = kind === "load" && node.data.subtype === "motor" ? "motor" : kind;
    const markup = symbolMarkup(symKind, { style: "iec", subtype: node.data.subtype, paper: PAPER });
    const label = String(node.data.label ?? node.id);
    const subEl = note?.sub ? `<text x="${labelX}" y="${top + 16}" font-size="11.5" fill="${MUTED}">${esc(note.sub)}</text>` : "";
    const readEl = readings ? renderReadings(readings, labelX, top + (note?.sub ? 33 : 17)) : "";

    equipParts.push(
      `<g transform="translate(${centre.cx},${centre.cy})">` +
        `<g${symTransform ? ` transform="${symTransform}"` : ""} fill="none" stroke="currentColor" stroke-width="1.75" color="${color}">${markup}</g>` +
        `<text x="${labelX}" y="${top}" font-size="12.5" font-weight="600" fill="${INK}">${esc(label)}</text>${subEl}${readEl}</g>`,
    );

    const half = transformer ? 26 : 16;
    include(centre.cx - half, centre.cy - half, centre.cx + half, centre.cy + half);
    const lw = Math.max(textWidth(label), textWidth(note?.sub ?? ""), textWidth(readingsText(readings)));
    const bottom = top + (note?.sub ? 16 : 0) + (readings ? 17 : 0);
    include(centre.cx + labelX, centre.cy + top - 14, centre.cx + labelX + lw, centre.cy + bottom + 6);
  }

  if (minX === Infinity) {
    minX = 0;
    minY = 0;
    maxX = 400;
    maxY = 160;
  }

  const pad = 36;
  const headerH = 52;
  const title = grid.name || grid.id;
  const titleText = `${title} — Single-line diagram`;
  const subText = `VoltEngine export · ${nodes.length} nodes · ${geometry.wires.length} connections`;
  const vx = Math.floor(minX - pad);
  const vy = Math.floor(minY - pad - headerH);
  const contentMaxX = Math.max(maxX + pad, vx + textWidth(titleText) + 32, vx + textWidth(subText) + 32);
  const width = Math.ceil(contentMaxX - vx);
  const height = Math.ceil(maxY + pad - vy);

  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="${vx} ${vy} ${width} ${height}" font-family="${FONT_FAMILY}">` +
    `<rect x="${vx}" y="${vy}" width="${width}" height="${height}" fill="${PAPER}"/>` +
    `<text x="${vx + 20}" y="${vy + 28}" font-size="15" font-weight="700" fill="${INK}">${esc(titleText)}</text>` +
    `<text x="${vx + 20}" y="${vy + 46}" font-size="11.5" fill="${MUTED}">${esc(subText)}</text>` +
    busParts.join("") +
    wireParts.join("") +
    switchParts.join("") +
    equipParts.join("") +
    noteParts.join("") +
    "</svg>";

  return { svg, width, height };
}

/** Rasterise an SVG string to a PNG blob (2x by default). */
export function svgToPngBlob(svg: string, width: number, height: number, scale = 2): Promise<Blob> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml;charset=utf-8" }));
    const image = new Image();
    image.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
      const context = canvas.getContext("2d");
      if (!context) {
        URL.revokeObjectURL(url);
        reject(new Error("Canvas 2D context unavailable"));
        return;
      }
      context.fillStyle = PAPER;
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("PNG encoding failed"))), "image/png");
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("SVG rasterisation failed"));
    };
    image.src = url;
  });
}
