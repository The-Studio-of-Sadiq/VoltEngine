import {
  Background,
  BackgroundVariant,
  Handle,
  MiniMap,
  Position,
  ReactFlow,
  ViewportPortal,
  useReactFlow,
  useStore,
  type Connection,
  type NodeChange,
  type NodeProps,
} from "@xyflow/react";
import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { annotate, voltageClass, volts, type Annotations, type Note, type VoltageClass } from "../model/annotate";
import { arrangementBounds, intermediateJointIds, type ArrangementOptions } from "../model/busbarTemplates";
import { elementColours, type ColourLevel } from "../model/colour";
import { filterReadings } from "../model/readings";
import { addLine, gridToFlow, setAnnotationText, type ElementKind, type FlowNode, type Grid } from "../model/flow";
import { addToDiagram, diagramView, isOnDiagram, missingFrom, setDiagramAnnotationText } from "../model/diagrams";
import type { ColorMode, LabelMode } from "../store";
import { SINGLE_BUS, TWO_BUS, spotOnBus, type Placement } from "../model/place";
import { pathOf, sldGeometry, type BoxNode, type GeoWire } from "../model/sldGeometry";
import { symbolMarkup } from "../model/symbols";
import { useEditor } from "../store";
import { hasEditor } from "../shell/editor/kinds";
import { Icon } from "../shell/icons";
import { useZoom } from "./zoom";

export type DrawData = FlowNode["data"] & {
  note?: Note;
  volt?: VoltageClass;
  /** D3 colour level for this element, when a colour mode is on. */
  colour?: ColourLevel;
  /** Drawn busbar extent, relative to the node. */
  bar?: { x1: number; x2: number };
  hideName?: boolean;
  faulted?: boolean;
  target?: boolean;
};
export type DrawNode = Omit<FlowNode, "data"> & { data: DrawData };

const cut = (text: string, max: number) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);

  /** Values, then a quieter unit: "60 %  488 kW". */
function Readings({ note, x, y, anchor = "start" }: { note: Note; x: number; y: number; anchor?: "start" | "end" }) {
  const labelMode = useEditor((state) => state.workspace.labelMode);
  const readings = filterReadings(note.readings, labelMode);
  if (!readings.length) return null;
  return (
    <text className="sld-value" x={x} y={y} textAnchor={anchor}>
      {readings.map((reading, index) => (
        <tspan key={index} className={reading.tone} dx={index ? 12 : 0}>{reading.value}<tspan className="sld-unit" dx="3">{reading.unit}</tspan></tspan>
      ))}
    </text>
  );
}

const Sheet = ({ children }: { children: React.ReactNode }) => <svg className="sld-node-svg" width="1" height="1" overflow="visible">{children}</svg>;

export const BusNode = memo(function BusNode({ data, selected, width = 180, height = 64 }: NodeProps<DrawNode>) {
  const y = height / 2;
  const x1 = data.bar?.x1 ?? 0;
  const x2 = data.bar?.x2 ?? width;
  const dot = data.subtype === "node";
  const note = data.note;
  const name = data.label;
  const reading = !(dot && data.hideName) && note?.readings.length ? note : undefined;
  // Name on the left end, reading on the right end; past the end when both do not fit.
  const beside = !!reading && name.length * 7.6 + 86 > x2 - x1;
  return (
    <div className={`sld-node sld-bus ${data.volt ?? "lv"} ${note?.tone ?? "normal"}${data.colour ? ` c-${data.colour}` : ""}${selected ? " selected" : ""}${data.faulted ? " faulted" : ""}${data.target ? " target" : ""}`}>
      <Handle type="target" position={Position.Top} id="bus-top" style={{ top: y - 3, left: (x1 + x2) / 2 }} />
      <Handle type="source" position={Position.Bottom} id="bus-bottom" style={{ top: y + 3, bottom: "auto", left: (x1 + x2) / 2 }} />
      <Sheet>
        {dot && data.hideName && <title>{name}</title>}
        <rect className="sld-hit" x={dot ? x1 - 12 : x1 - 8} y={dot ? y - 12 : y - 28} width={dot ? 24 : x2 - x1 + 16} height={dot ? 24 : 42} />
        {dot ? <circle className="sld-bar" cx={(x1 + x2) / 2} cy={y} r={5} /> : <rect className="sld-bar" x={x1} y={y - 3} width={x2 - x1} height={6} />}
        {!(dot && data.hideName) && <text className="sld-name" x={dot ? x1 + 9 : x1} y={y - 11}>{name}</text>}
        {reading && <Readings note={reading} x={beside ? x2 + 9 : x2} y={beside ? (dot ? y + 17 : y + 5) : y - 10} anchor={beside ? "start" : "end"} />}
        {data.faulted && <path className="sld-bolt" transform={`translate(${x1 + 22},${y + 5})`} d="M8 0L-6 20H2L-3 38 14 14H5L12 0Z" />}
      </Sheet>
    </div>
  );
});

export const EquipmentNode = memo(function EquipmentNode({ data, selected, width = 116, height = 86 }: NodeProps<DrawNode>) {
  const style = useEditor((state) => state.symbolStyle);
  const kind = data.elementKind;
  const transformer = kind === "transformer" || kind === "transformer3w";
  const note = data.note;
  const x = transformer ? 30 : 24;
  const readings = note?.readings.length ? note : undefined;
  const lines = 1 + (note?.sub ? 1 : 0) + (readings ? 1 : 0);
  const top = lines === 3 ? -13 : lines === 2 ? -3 : 5;
  const half = transformer ? 30 : 22;
  const markup = useMemo(() => symbolMarkup(kind === "load" && data.subtype === "motor" ? "motor" : kind, { style, subtype: data.subtype, paper: "var(--sheet)" }), [data.subtype, kind, style]);
  return (
    <div className={`sld-node sld-equipment kind-${kind} ${data.volt ?? "lv"} ${note?.tone ?? "normal"}${data.colour ? ` c-${data.colour}` : ""}${selected ? " selected" : ""}`}>
      <Handle type="target" position={Position.Top} id={transformer ? "hv" : "equipment"} style={{ top: height / 2 - half + 6 }} />
      {transformer && <Handle type="target" position={Position.Bottom} id="lv" style={{ top: height / 2 + half - 6, bottom: "auto" }} />}
      <Sheet>
        <g transform={`translate(${width / 2},${height / 2})`}>
          <rect className="sld-hit" x={-half} y={-half} width={half + 150} height={half * 2} />
          <g className="sld-symbol" transform={data.rotation ? `rotate(${data.rotation})` : data.flip ? "rotate(180)" : undefined} dangerouslySetInnerHTML={{ __html: markup }} />
          <text className="sld-name" x={x} y={top}>{cut(data.label, 24)}<title>{data.label}</title></text>
          {note?.sub && <text className="sld-sub" x={x} y={top + 16}>{note.sub}</text>}
          {readings && <Readings note={readings} x={x} y={top + (note?.sub ? 33 : 17)} />}
        </g>
      </Sheet>
    </div>
  );
});

function AnnotationNode({ id, data, selected }: NodeProps<DrawNode>) {
  const activeDiagram = useEditor((state) => state.activeDiagram);
  const updateGrid = useEditor((state) => state.updateGrid);
  const [editing, setEditing] = useState(false);
  const text = data.text ?? data.label ?? "";
  const commit = (value: string) => {
    setEditing(false);
    if (value !== text) {
      updateGrid((model) =>
        activeDiagram ? setDiagramAnnotationText(model, activeDiagram, id, value) : setAnnotationText(model, id, value),
      );
    }
  };
  return (
    <div className={`annotation-node${selected ? " selected" : ""}`} title="Double-click to edit, drag to move" onDoubleClick={(event) => { event.stopPropagation(); setEditing(true); }}>
      {editing ? (
        <textarea
          className="nodrag nopan"
          autoFocus
          defaultValue={text}
          aria-label="Note text"
          onBlur={(event) => commit(event.target.value)}
          onKeyDown={(event) => {
            event.stopPropagation();
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              commit((event.target as HTMLTextAreaElement).value);
            }
            if (event.key === "Escape") setEditing(false);
          }}
        />
      ) : (text || "Note")}
    </div>
  );
}

const nodeTypes = { bus: BusNode, equipment: EquipmentNode, annotation: AnnotationNode };

export function colourLegend(colorMode: ColorMode): string | null {
  if (colorMode === "none") return null;
  if (colorMode === "voltage") return "Colour: voltage level (high ≥33 kV, mid 1–33 kV, low <1 kV)";
  if (colorMode === "loading") return "Colour: loading (low <80%, mid 80–100%, high ≥100%)";
  return "Colour: voltage deviation (low ≤5%, mid 5–7%, high >7%)";
}

/** Shorten the hit path ends slightly so clicks on a dot or busbar are not stolen by its wires. */
function hitPath(points: Array<[number, number]>, trim = 12): string {
  if (points.length < 2) return pathOf(points);
  const copy = points.map((p): [number, number] => [p[0], p[1]]);
  const move = (a: [number, number], b: [number, number], dist: number): [number, number] => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len <= dist * 2) return a;
    const t = dist / len;
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  };
  copy[0] = move(copy[0], copy[1], trim);
  const last = copy.length - 1;
  copy[last] = move(copy[last], copy[last - 1], trim);
  return pathOf(copy);
}

/** Wires, switches and branch labels: one layer under the equipment. */
export const WireLayer = memo(function WireLayer({ wires, notes, volt, colours, selectedId, names, flow, faultPath, halo, ghost, onPick, onOpenEditor }: {
  halo: { x: number; y: number; w: number; h: number } | null;
  ghost?: { x: number; y: number; width: number; height: number } | null;
  wires: GeoWire[];
  notes: Annotations["notes"];
  volt: Map<string, VoltageClass>;
  colours: Map<string, ColourLevel>;
  names: Map<string, string>;
  selectedId: string | null;
  flow: Annotations["flow"];
  faultPath: Set<string>;
  onPick: (id: string, clientX?: number, clientY?: number) => void;
  onOpenEditor?: (kind: ElementKind, id: string) => void;
}) {
  const style = useEditor((state) => state.symbolStyle);
  const pick = (id: string) => (event: React.MouseEvent) => { event.stopPropagation(); onPick(id, event.clientX, event.clientY); };
  return (
    <svg className="sld-wires" width="1" height="1" overflow="visible">
      {halo && <rect className="sld-halo" x={halo.x} y={halo.y} width={halo.w} height={halo.h} rx={6} />}
      {ghost && <rect className="sld-arrangement-ghost" x={ghost.x} y={ghost.y} width={ghost.width} height={ghost.height} rx={6} />}
      {wires.map((wire) => {
        const d = pathOf(wire.points, wire.crossings);
        const own = wire.role !== "lead";
        const note = own ? notes.get(wire.elementId) : undefined;
        const live = flow.get(wire.id);
        const { label } = wire;
        const colour = colours.get(wire.elementId);
        const hideLabel = Boolean((wire as { hideLabel?: boolean }).hideLabel);
        const wireName = names.get(wire.elementId) ?? wire.elementId;
        return (
          <g key={wire.id} className={`sld-wire ${volt.get(wire.bus) ?? "lv"} ${note?.tone ?? "normal"}${colour ? ` c-${colour}` : ""}${wire.open ? " open" : ""}${wire.crowded ? " crowded" : ""}${own && selectedId === wire.elementId ? " selected" : ""}`}>
            {(own || wire.crowded) && <title>{wire.crowded ? `${wireName} — Drawn close to other items: no free path` : wireName}</title>}
            {own && <path className="sld-wire-halo" d={d} />}
            <path className="sld-line" d={d} />
            {faultPath.has(wire.id) && !wire.open && <path className="sld-fault" d={d} />}
            {live && !wire.open && wires.length < 150 && <path className={`sld-flow ${live}`} d={d} />}
            {own && (wire.role === "line" || wire.role === "coupler") && (
              <path
                className="sld-wire-hit"
                d={hitPath(wire.points)}
                onClick={pick(wire.elementId)}
                onDoubleClick={(event) => {
                  event.stopPropagation();
                  onOpenEditor?.(wire.role === "line" ? "line" : "switch", wire.elementId);
                }}
                data-element={wire.elementId}
              />
            )}
            {wire.role === "line" && !hideLabel && (
              <g transform={`translate(${label.x},${label.y})`} onClick={pick(wire.elementId)} onDoubleClick={(event) => { event.stopPropagation(); onOpenEditor?.("line", wire.elementId); }} className="sld-click">
                {label.vertical && <path className="sld-line" d="M-7 1L7-6M-7 7L7 0" />}
                <g transform={label.vertical ? "translate(16,0)" : label.below ? `translate(-12,${note?.readings.length ? 26 : 16})` : "translate(-40,-12)"}>
                  <text className="sld-name" y={note?.readings.length ? -13 : -3}>{cut(wireName, 24)}</text>
                  {note?.sub && <text className="sld-sub" y={note.readings.length ? 3 : 13}>{note.sub}</text>}
                  {!!note?.readings.length && <Readings note={note} x={0} y={20} />}
                </g>
              </g>
            )}
          </g>
        );
      })}
      {wires.flatMap((wire) => wire.switches.map((sw) => {
        const note = notes.get(sw.id);
        const readings = note?.readings.length ? note : undefined;
        const colour = colours.get(wire.elementId);
        return (
          <g key={sw.id} data-element={sw.id} transform={`translate(${sw.x},${sw.y})`} onClick={pick(sw.id)}
            onDoubleClick={(event) => { event.stopPropagation(); onOpenEditor?.("switch", sw.id); }}
            className={`sld-switch sld-click ${volt.get(wire.bus) ?? "lv"} ${note?.tone ?? "normal"}${colour ? ` c-${colour}` : ""}${sw.closed ? "" : " open"}${selectedId === sw.id ? " selected" : ""}`}>
            {sw.hideLabel && <title>{sw.name}</title>}
            <rect className="sld-hit" x={-20} y={-19} width={sw.vertical && !sw.hideLabel ? 170 : 40} height={38} />
            <g transform={sw.vertical ? undefined : "rotate(90)"}>
              <rect className="sld-gap" x={-3} y={-9} width={6} height={18} />
              <g className="sld-symbol" dangerouslySetInnerHTML={{ __html: symbolMarkup("switch", { style, subtype: sw.subtype, closed: sw.closed, paper: "var(--sheet)" }) }} />
            </g>
            {!sw.hideLabel && <g transform={sw.vertical ? "translate(24,0)" : "translate(-20,34)"}>
              <text className="sld-name" y={-3}>{cut(sw.name, 20)}</text>
              {readings ? <Readings note={readings} x={0} y={14} /> : note?.sub && <text className="sld-sub" y={13}>{note.sub}</text>}
            </g>}
          </g>
        );
      }))}
    </svg>
  );
});

const toolHint = (tool: ElementKind, from: string | null, label: string): string => {
  if (tool === "bus") return "Click where the busbar should go. Esc to cancel.";
  if (tool === "switch") return "Click a cable or transformer to fit the breaker to it. Esc to cancel.";
  if (tool === "transformer3w") return "Click the high-voltage busbar. Esc to cancel.";
  if (TWO_BUS.includes(tool)) return from ? "Now click the second busbar. Esc to cancel." : `Click the first busbar for the ${label.toLowerCase()}. Esc to cancel.`;
  return `Click a busbar to connect the ${label.toLowerCase()}. Esc to cancel.`;
};

export function SldCanvas({ onPlace, onPlaceArrangement, toolLabel, panning, problems, onEdit, onOpenEditor, onAddToDiagram }: { onPlace: (kind: ElementKind, at: Placement) => void; onPlaceArrangement?: (options: ArrangementOptions, at: { x: number; y: number }) => void; toolLabel: string; panning: boolean; problems: string; onEdit: () => void; onOpenEditor?: (kind: ElementKind, id: string) => void; onAddToDiagram?: (id: string) => void }) {
  const grid = useEditor((state) => state.grid);
  const activeDiagram = useEditor((state) => state.activeDiagram);
  const setActiveDiagram = useEditor((state) => state.setActiveDiagram);
  const openOverview = useEditor((state) => state.openOverview);
  const mode = useEditor((state) => state.mode);
  const overlays = useEditor((state) => state.overlays);
  const faultBus = useEditor((state) => state.faultBus);
  const selectedId = useEditor((state) => state.selectedId);
  const select = useEditor((state) => state.select);
  const tool = useEditor((state) => state.tool);
  const setTool = useEditor((state) => state.setTool);
  const pendingArrangement = useEditor((state) => state.pendingArrangement);
  const setPendingArrangement = useEditor((state) => state.setPendingArrangement);
  const revision = useEditor((state) => state.revision);
  const updateGrid = useEditor((state) => state.updateGrid);
  const applyNodeChanges = useEditor((state) => state.applyNodeChanges);
  const view = useReactFlow<DrawNode>();
  const wrapRef = useRef<HTMLDivElement>(null);
  const far = useStore((state) => state.transform[2] < 0.42);
  // The results table takes part of the height, so studies use tighter margins.
  const FIT = mode === "build" ? FIT_EDIT : FIT_STUDY;
  const zoom = useStore((state) => state.transform[2]);
  useEffect(() => { useZoom.setState({ zoom }); }, [zoom]);
  const paneWidth = useStore((state) => state.width);
  const paneHeight = useStore((state) => state.height);
  /** Set once the user pans or zooms; until then the drawing keeps fitting its pane. */
  const framed = useRef(false);
  /** Revision made by placing an arrangement. It is shown at 100 % at most, also when a panel
      opens and resizes the drawing; every other fit may enlarge a small drawing. */
  const placedRevision = useRef(-1);
  /** Live positions while dragging; the model only changes when the drag ends. */
  const [moving, setMoving] = useState<Map<string, { x: number; y: number }>>(new Map());
  const [firstBus, setFirstBus] = useState<string | null>(null);
  const [pointerFlow, setPointerFlow] = useState<{ x: number; y: number } | null>(null);

  const shownGrid = useMemo(() => diagramView(grid, activeDiagram), [grid, activeDiagram]);
  const diagramName = activeDiagram ? grid.diagrams?.find((item) => item.id === activeDiagram)?.name ?? null : null;
  const ownerSubstation = activeDiagram
    ? (grid.substations ?? []).find((sub) => sub.diagram_id === activeDiagram) ?? null
    : null;
  const { nodes: modelNodes } = useMemo(() => gridToFlow(shownGrid), [shownGrid]);
  const placed = useMemo(() => (moving.size ? modelNodes.map((node) => (moving.has(node.id) ? { ...node, position: moving.get(node.id)! } : node)) : modelNodes), [modelNodes, moving]);
  const geometry = useMemo(() => sldGeometry(shownGrid, placed.map((node): BoxNode => ({
    id: node.id, kind: node.data.elementKind, x: node.position.x, y: node.position.y, w: node.width ?? 116, h: node.height ?? 86, dot: node.data.subtype === "node",
  }))), [shownGrid, placed]);
  const hiddenNames = useMemo(() => intermediateJointIds(shownGrid), [shownGrid]);
  const shownFault = (faultBus && (shownGrid.buses ?? []).some((bus) => bus.id === faultBus))
    ? faultBus
    : shownGrid.buses?.[0]?.id ?? null;
  const notes = useMemo(() => annotate(grid, overlays, mode, shownFault), [grid, mode, overlays, shownFault]);
  const { volt, names, levels } = useMemo(() => describe(shownGrid), [shownGrid]);
  const colorMode = useEditor((state) => state.workspace.colorMode);
  const setColorMode = useEditor((state) => state.setColorMode);
  const labelMode = useEditor((state) => state.workspace.labelMode);
  const setLabelMode = useEditor((state) => state.setLabelMode);
  const results = useEditor((state) => state.results);
  const colours = useMemo(() => elementColours(colorMode, grid, results), [colorMode, grid, results]);
  const missing = useMemo(() => (activeDiagram ? missingFrom(grid, activeDiagram) : null), [activeDiagram, grid]);
  const missingName = useMemo(() => {
    if (!activeDiagram || !selectedId || isOnDiagram(grid, activeDiagram, selectedId)) return null;
    return findNetworkElementName(grid, selectedId);
  }, [activeDiagram, grid, selectedId]);

  const counts = useMemo(() => ([
    ["Busbars", (shownGrid.buses ?? []).filter((bus) => bus.kind !== "node").length, ""],
    ["Connection points", (shownGrid.buses ?? []).filter((bus) => bus.kind === "node").length, ""],
    ["Transformers", (shownGrid.transformers?.length ?? 0) + (shownGrid.transformers3w?.length ?? 0), "blue"],
    ["Sources", (shownGrid.external_grids?.length ?? 0) + (shownGrid.generators?.length ?? 0) + (shownGrid.storages?.length ?? 0), "purple"],
    ["Solar PV", shownGrid.static_generators?.length ?? 0, ""],
    ["Loads", (shownGrid.loads?.length ?? 0) + (shownGrid.motors?.length ?? 0), "teal"],
    ["Breakers", (shownGrid.switches ?? []).filter((item) => !item.kind || item.kind === "CB").length, "red"],
    ["Disconnectors", (shownGrid.switches ?? []).filter((item) => item.kind === "DS").length, ""],
    ["Other switches", (shownGrid.switches ?? []).filter((item) => item.kind && item.kind !== "CB" && item.kind !== "DS").length, ""],
  ] as Array<[string, number, string]>).filter(([, count]) => count > 0), [shownGrid]);

  const nodes = useMemo(() => placed.map((node): DrawNode => {
    const kind = node.data.elementKind;
    if (kind === "annotation") return { ...node, selected: node.id === selectedId } as DrawNode;
    const bar = geometry.bars.get(node.id);
    const centre = geometry.centres.get(node.id);
    const home = centre && kind !== "transformer" && kind !== "transformer3w" && kind !== "external_grid" && kind !== "generator" && kind !== "motor" && kind !== "pv"
      ? geometry.bars.get(busOf(shownGrid, node.id) ?? "") : undefined;
    return {
      ...node,
      type: bar ? "bus" : "equipment",
      selected: node.id === selectedId,
      zIndex: bar ? 0 : 1,
      data: {
        ...node.data,
        note: notes.notes.get(node.id),
        volt: volt.get(node.id),
        colour: colours.get(node.id),
        bar: bar && { x1: bar.x1 - node.position.x, x2: bar.x2 - node.position.x },
        hideName: !!bar && bar.dot && hiddenNames.has(node.id),
        flip: !!home && !!centre && centre.cy < home.y,
        faulted: mode === "sc" && notes.solved && node.id === shownFault,
        target: !!tool && !!bar && tool !== "bus" && tool !== "switch",
      },
    };
  }), [geometry, hiddenNames, shownGrid, mode, notes, placed, selectedId, shownFault, tool, volt, colours]);

  /** Selection highlight, drawn under everything so it never covers a wire or a label. */
  const halo = useMemo(() => {
    const id = tool ? firstBus : selectedId;
    if (!id) return null;
    const bar = geometry.bars.get(id);
    if (bar) return { x: bar.x1 - 8, y: bar.y - 25, w: bar.x2 - bar.x1 + 16, h: 35 };
    const sw = geometry.wires.flatMap((wire) => wire.switches).find((item) => item.id === id);
    if (sw) return { x: sw.x - 20, y: sw.y - 19, w: sw.vertical ? 160 : 40, h: 38 };
    const centre = geometry.centres.get(id);
    const kind = placed.find((node) => node.id === id)?.data.elementKind;
    if (!centre || kind === "annotation") return null;
    const half = kind === "transformer" || kind === "transformer3w" ? 30 : 24;
    return { x: centre.cx - half, y: centre.cy - half, w: half + 170, h: half * 2 };
  }, [firstBus, geometry, placed, selectedId, tool]);

  useEffect(() => { setFirstBus(null); }, [tool]);
  useEffect(() => {
    if (!revision) return;
    framed.current = false;
    const fit = placedRevision.current === revision ? { ...FIT, maxZoom: 1 } : FIT;
    const frame = window.setTimeout(() => void view.fitView(fit), 60);
    return () => window.clearTimeout(frame);
  }, [revision, view]);
  useEffect(() => {
    if (framed.current || !paneWidth || !paneHeight) return;
    const fit = placedRevision.current === useEditor.getState().revision ? { ...FIT, maxZoom: 1 } : FIT;
    const frame = window.setTimeout(() => void view.fitView(fit), 30);
    return () => window.clearTimeout(frame);
  }, [paneHeight, paneWidth, view]);
  useEffect(() => {
    if (!tool) return;
    const cancel = (event: KeyboardEvent) => { if (event.key === "Escape") setTool(null); };
    window.addEventListener("keydown", cancel);
    return () => window.removeEventListener("keydown", cancel);
  }, [setTool, tool]);

  const arrangementBox = useMemo(
    () => (pendingArrangement ? arrangementBounds(pendingArrangement) : null),
    [pendingArrangement],
  );

  const viewCenterFlow = useCallback(() => {
    const rect = wrapRef.current?.getBoundingClientRect();
    if (rect && rect.width > 0 && rect.height > 0) {
      return view.screenToFlowPosition({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 });
    }
    return { x: 200, y: 200 };
  }, [view]);

  const placePendingAt = useCallback((flowPoint: { x: number; y: number }) => {
    if (!pendingArrangement || !arrangementBox) return;
    const origin = {
      x: Math.round((flowPoint.x - arrangementBox.width / 2) / 2) * 2,
      y: Math.round((flowPoint.y - arrangementBox.height / 2) / 2) * 2,
    };
    // A fit asked for while the drawing was empty is still waiting and runs as soon as equipment
    // appears. Give it the same limit, or the view jumps to 150 % and back.
    if (!nodes.length) void view.fitView({ ...FIT, maxZoom: 1 });
    onPlaceArrangement?.(pendingArrangement, origin);
    placedRevision.current = useEditor.getState().revision;
    setPendingArrangement(null);
    setPointerFlow(null);
  }, [FIT, arrangementBox, nodes.length, onPlaceArrangement, pendingArrangement, setPendingArrangement, view]);

  useEffect(() => {
    if (!pendingArrangement) {
      setPointerFlow(null);
      return;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setPendingArrangement(null);
        requestAnimationFrame(() => document.getElementById("arrangement-button")?.focus());
        return;
      }
      if (event.key === "Enter") {
        const target = event.target as HTMLElement | null;
        if (target && ["INPUT", "SELECT", "TEXTAREA", "BUTTON", "A"].includes(target.tagName)) {
          return;
        }
        event.preventDefault();
        placePendingAt(pointerFlow ?? viewCenterFlow());
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pendingArrangement, placePendingAt, pointerFlow, setPendingArrangement, viewCenterFlow]);

  const ghost = useMemo(() => {
    if (!pendingArrangement || !arrangementBox) return null;
    const at = pointerFlow ?? viewCenterFlow();
    return {
      x: Math.round((at.x - arrangementBox.width / 2) / 2) * 2,
      y: Math.round((at.y - arrangementBox.height / 2) / 2) * 2,
      width: arrangementBox.width,
      height: arrangementBox.height,
    };
  }, [arrangementBox, pendingArrangement, pointerFlow, viewCenterFlow]);

  const finish = useCallback((kind: ElementKind, at: Placement) => { onPlace(kind, at); setTool(null); }, [onPlace, setTool]);

  const pickElement = useCallback((id: string, clientX?: number, clientY?: number) => {
    if (pendingArrangement) {
      if (clientX !== undefined && clientY !== undefined) {
        placePendingAt(view.screenToFlowPosition({ x: clientX, y: clientY }));
      } else {
        placePendingAt(viewCenterFlow());
      }
      return;
    }
    if (!tool || tool === "bus") { select(id); return; }
    const isBus = (shownGrid.buses ?? []).some((bus) => bus.id === id);
    if (tool === "switch") {
      if (!isBus) finish(tool, { element: id });
      return;
    }
    if (!isBus) return;
    if (tool === "transformer3w") finish(tool, { bus: id });
    else if (TWO_BUS.includes(tool)) {
      if (!firstBus) setFirstBus(id);
      else if (firstBus !== id) finish(tool, { bus: firstBus, bus2: id });
    } else if (SINGLE_BUS.includes(tool)) {
      const x = clientX === undefined ? undefined : view.screenToFlowPosition({ x: clientX, y: 0 }).x;
      finish(tool, { bus: id, position: spotOnBus(shownGrid, id, x, tool === "external_grid") });
    }
  }, [finish, firstBus, pendingArrangement, placePendingAt, select, shownGrid, tool, view, viewCenterFlow]);
  const pickWire = useCallback((id: string, clientX?: number, clientY?: number) => pickElement(id, clientX, clientY), [pickElement]);

  const onNodesChange = useCallback((changes: NodeChange<DrawNode>[]) => {
    // React Flow also reports positions while measuring; only real drags count,
    // and they are saved from the drag-stop handlers. Feeding every position
    // back into the model starts a render loop (React error #185).
    const live = changes.flatMap((change) => (change.type === "position" && change.dragging && change.position ? [[change.id, change.position] as const] : []));
    if (live.length) setMoving((before) => new Map([...before, ...live]));
  }, []);
  const settle = useCallback((moved: DrawNode[]) => {
    applyNodeChanges(moved.map((node) => ({ id: node.id, type: "position" as const, position: node.position, dragging: false })));
    setMoving(new Map());
  }, [applyNodeChanges]);

  const onConnect = useCallback(({ source, target, targetHandle, sourceHandle }: Connection) => {
    const isBus = (id: string) => (shownGrid.buses ?? []).some((bus) => bus.id === id);
    if (isBus(source) && isBus(target)) { updateGrid((model) => addLine(model, source, target)); return; }
    const bus = isBus(source) ? source : isBus(target) ? target : null;
    const item = bus === source ? target : source;
    if (bus) updateGrid((model) => reconnect(model, item, bus, targetHandle === "hv" || sourceHandle === "hv"));
  }, [shownGrid, updateGrid]);

  const onDrop = useCallback((event: React.DragEvent) => {
    event.preventDefault();
    const kind = event.dataTransfer.getData("application/voltengine-element") as ElementKind;
    if (!kind) return;
    const at = view.screenToFlowPosition({ x: event.clientX, y: event.clientY });
    if (!SINGLE_BUS.includes(kind)) { onPlace(kind, { position: { x: at.x - 58, y: at.y - (kind === "bus" ? 32 : 43) } }); return; }
    // Connect to the busbar nearest to where it was dropped.
    const nearest = [...geometry.bars.values()].sort((a, b) => distance(a, at) - distance(b, at))[0];
    onPlace(kind, { bus: nearest?.id, position: { x: at.x - 58, y: at.y - 43 } });
  }, [geometry, onPlace, view]);

  const placing = !!tool || !!pendingArrangement;
  return (
    <div
      ref={wrapRef}
      tabIndex={-1}
      className={`canvas-wrap${notes.stale ? " stale" : ""}${pendingArrangement ? " placing past-wires placing-arrangement" : tool ? (tool === "switch" ? " placing" : tool === "bus" ? " placing past-wires" : " placing past-wires connect-bus") : ""}${far ? " far" : ""}${mode === "build" ? " editing" : ""}${panning && !placing ? " panning" : ""}`}
      role="application"
      aria-label="Single-line diagram"
      onMouseMove={pendingArrangement ? (event) => setPointerFlow(view.screenToFlowPosition({ x: event.clientX, y: event.clientY })) : undefined}
      onDragOver={(event) => { event.preventDefault(); event.dataTransfer.dropEffect = "move"; }}
      onDrop={onDrop}
    >
      <ReactFlow<DrawNode>
        nodes={nodes}
        edges={NO_EDGES}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onMoveStart={(event) => { if (event) framed.current = true; }}
        onNodeDragStart={() => { framed.current = true; }}
        onNodeDragStop={(_, node, group) => settle(group.length ? group : [node])}
        onSelectionDragStop={(_, group) => settle(group)}
        onNodeClick={(event, node) => pickElement(node.id, event.clientX, event.clientY)}
        onNodeDoubleClick={(_, node) => {
          if (!placing && node.data.elementKind !== "annotation" && hasEditor(node.data.elementKind)) {
            onOpenEditor?.(node.data.elementKind, node.id);
          }
        }}
        onConnect={onConnect}
        onPaneClick={(event) => {
          if (pendingArrangement) {
            placePendingAt(view.screenToFlowPosition({ x: event.clientX, y: event.clientY }));
          } else if (tool === "bus") {
            const at = view.screenToFlowPosition({ x: event.clientX, y: event.clientY });
            finish("bus", { position: { x: Math.round(at.x - 90), y: Math.round(at.y - 32) } });
          } else if (!tool) select(null);
        }}
        nodesDraggable={mode === "build" && !placing && !panning}
        nodesConnectable={mode === "build" && !placing && !panning}
        deleteKeyCode={null}
        zoomOnDoubleClick={false}
        fitView
        fitViewOptions={FIT}
        minZoom={0.05}
        maxZoom={3}
        onlyRenderVisibleElements
        snapToGrid
        snapGrid={SNAP}
        connectionRadius={24}
        proOptions={PRO}
      >
        <Background variant={BackgroundVariant.Dots} gap={20} size={1.3} color="var(--grid)" bgColor="transparent" />
        <ViewportPortal>
          <WireLayer wires={geometry.wires} notes={notes.notes} volt={volt} colours={colours} names={names} selectedId={selectedId} flow={notes.flow} faultPath={notes.faultPath} halo={halo} ghost={ghost} onPick={pickWire} onOpenEditor={onOpenEditor} />
        </ViewportPortal>
        {nodes.length > 40 && <MiniMap position="top-right" pannable zoomable nodeColor="var(--ink2)" maskColor="var(--hover)" />}
      </ReactFlow>
      <div className="canvas-tags">
        {ownerSubstation ? (
          <nav className="canvas-title canvas-path" aria-label="Path">
            <button type="button" className="canvas-path-link" onClick={openOverview}>Substations</button>
            <span aria-hidden="true"> / </span>
            <span>{ownerSubstation.name}</span>
          </nav>
        ) : (
          <span className="canvas-title">SLD canvas / {grid.name || grid.id}{diagramName ? ` / ${diagramName}` : ""}</span>
        )}
        {pendingArrangement ? <span className="canvas-tag tool" role="status">Click where the arrangement should go. Esc to cancel.</span>
          : tool ? <span className="canvas-tag tool" role="status">{toolHint(tool, firstBus, toolLabel)}</span>
          : mode !== "build" && <button type="button" className="canvas-tag" onClick={onEdit}>{{ lf: "Load flow", sc: "Short circuit", arc: "Arc flash" }[mode as "lf"]} results · Back to editing</button>}
        {!placing && notes.stale && <span className="canvas-tag stale" role="status">Model changed since the last run. Press F5 to run again.</span>}
        {!placing && activeDiagram && missingName && selectedId && (
          <div className="canvas-tag diagram-tag" role="status">
            <span>{missingName} is not on this diagram.</span>
            {onAddToDiagram && <button type="button" className="mini-button" onClick={() => onAddToDiagram(selectedId)}>Add to diagram</button>}
            <button type="button" className="mini-button" onClick={() => setActiveDiagram(null)}>Show in whole network</button>
          </div>
        )}
        {!placing && activeDiagram && missing && (missing.items.length > 0 || missing.connections > 0) && (
          <div className="canvas-tag quiet diagram-tag" role="status">
            <span>Not shown here: {[
              missing.items.length > 0 ? `${missing.items.length} ${missing.items.length === 1 ? "item" : "items"}` : "",
              missing.connections > 0 ? `${missing.connections} ${missing.connections === 1 ? "connection" : "connections"} to other busbars` : "",
            ].filter(Boolean).join(", ")}</span>
            {missing.items.length > 0 && (
              <button
                type="button"
                className="mini-button"
                onClick={() => {
                  let changed = false;
                  updateGrid((model) => {
                    const next = addToDiagram(model, activeDiagram, missing.items.map((item) => item.id), false);
                    changed = next !== model;
                    return next;
                  });
                  if (changed) useEditor.setState((state) => ({ revision: state.revision + 1 }));
                }}
              >
                Add items
              </button>
            )}
          </div>
        )}
      </div>
      {!nodes.length && !placing && <div className="canvas-empty"><b>{activeDiagram ? "Empty diagram" : "Empty drawing"}</b><span>{activeDiagram ? "Use Add equipment in the diagram menu or place a busbar." : "Pick Busbar in the ribbon, then click here to place it."}</span></div>}
      <div className="canvas-foot">
        <div className="canvas-legend">
          {mode === "build" && counts.map(([label, count, tone]) => <span key={label} className={`chip ${tone}`}>{label}: {count}</span>)}
          <span className="chip">Normal</span><span className="chip amber">Warning</span><span className="chip red">Critical</span>
          {colourLegend(colorMode) && <span className="chip">{colourLegend(colorMode)}</span>}
          {mode === "lf" && notes.solved && <span className="chip">Power flow</span>}
          {mode === "sc" && notes.solved && <span className="chip red">Fault current path</span>}
        </div>
        <div className="canvas-controls">
          <label className="canvas-control"><span>Show on drawing</span>
            <select value={labelMode} onChange={(event) => setLabelMode(event.target.value as LabelMode)}>
              <option value="auto">Auto</option>
              <option value="voltage">Voltages</option>
              <option value="loading">Loading</option>
              <option value="current">Currents</option>
              <option value="losses">Losses</option>
              <option value="none">None</option>
            </select>
          </label>
          <label className="canvas-control"><span>Colour</span>
            <select value={colorMode} onChange={(event) => setColorMode(event.target.value as ColorMode)}>
              <option value="none">None</option>
              <option value="voltage">Voltage level</option>
              <option value="loading">Loading</option>
              <option value="deviation">Voltage deviation</option>
            </select>
          </label>
        </div>
        <p>{levels.map(([, text]) => text).join(" · ")}{levels.length ? " · " : ""}{problems}</p>
      </div>
      <div className="canvas-zoom">
        <button type="button" aria-label="Zoom in" onClick={() => { framed.current = true; void view.zoomIn(); }}>+</button>
        <button type="button" aria-label="Zoom out" onClick={() => { framed.current = true; void view.zoomOut(); }}>−</button>
        <span>{Math.round(zoom * 100)}%</span>
        <button type="button" aria-label="Fit drawing" title="Fit drawing" onClick={() => { framed.current = false; void view.fitView(FIT); }}><Icon name="fit" size={14} /></button>
      </div>
    </div>
  );
}

const NO_EDGES: never[] = [];
const SNAP: [number, number] = [2, 2];
const PRO = { hideAttribution: true };
// Room on the right for the labels, which are drawn outside the node boxes.
export const FIT_STUDY = { padding: { top: "28px", bottom: "56px", left: "70px", right: "150px" }, maxZoom: 1.5 } as const;
export const FIT_EDIT = { padding: { top: "44px", bottom: "84px", left: "70px", right: "150px" }, maxZoom: 1.5 } as const;

const distance = (bar: { x1: number; x2: number; y: number }, at: { x: number; y: number }) =>
  Math.hypot(Math.max(bar.x1 - at.x, 0, at.x - bar.x2), bar.y - at.y);

const singleBus = (grid: Grid) => [
  ...(grid.external_grids ?? []), ...(grid.loads ?? []), ...(grid.motors ?? []), ...(grid.static_generators ?? []),
  ...(grid.generators ?? []), ...(grid.storages ?? []), ...(grid.shunts ?? []),
];
const homes = new WeakMap<Grid, Map<string, string>>();
export function busOf(grid: Grid, id: string): string | undefined {
  let map = homes.get(grid);
  if (!map) homes.set(grid, (map = new Map(singleBus(grid).map((item) => [item.id, item.bus]))));
  return map.get(id);
}

/** Voltage class per element, cable names, and the voltages present for the legend. */
export function describe(grid: Grid) {
  const volt = new Map<string, VoltageClass>();
  const levels = new Map<VoltageClass, Set<number>>();
  for (const bus of grid.buses ?? []) {
    const kind = voltageClass(bus.vn_kv);
    volt.set(bus.id, kind);
    levels.set(kind, (levels.get(kind) ?? new Set()).add(bus.vn_kv));
  }
  singleBus(grid).forEach((item) => { const kind = volt.get(item.bus); if (kind) volt.set(item.id, kind); });
  const names = new Map((grid.lines ?? []).map((line) => [line.id, line.name || line.id]));
  const order: VoltageClass[] = ["ehv", "hv", "lv"];
  return {
    volt, names,
    levels: order.filter((kind) => levels.has(kind)).map((kind): [VoltageClass, string] => {
      const list = [...levels.get(kind)!].sort((a, b) => b - a);
      return [kind, list.length > 3 ? `${volts(list[0])} to ${volts(list[list.length - 1])}` : list.map(volts).join(", ")];
    }),
  };
}

export function findNetworkElementName(grid: Grid, id: string): string | null {
  const lists = [
    grid.buses, grid.external_grids, grid.lines, grid.transformers, grid.transformers3w,
    grid.loads, grid.motors, grid.static_generators, grid.generators, grid.storages, grid.shunts, grid.switches,
  ];
  for (const list of lists) {
    const found = list?.find((item) => item.id === id);
    if (found) return found.name || found.id;
  }
  return null;
}

function reconnect(model: Grid, id: string, bus: string, hv: boolean): Grid {
  const transformer = model.transformers?.find((item) => item.id === id);
  if (transformer) {
    if ((hv ? transformer.lv_bus : transformer.hv_bus) === bus) return model;
    return { ...model, transformers: model.transformers?.map((item) => (item.id === id ? { ...item, [hv ? "hv_bus" : "lv_bus"]: bus } : item)) };
  }
  for (const field of ["external_grids", "loads", "motors", "static_generators", "generators", "storages", "shunts"] as const) {
    const list = model[field] as Array<{ id: string; bus: string }> | undefined;
    if (list?.some((item) => item.id === id)) return { ...model, [field]: list.map((item) => (item.id === id ? { ...item, bus } : item)) } as Grid;
  }
  return model;
}
