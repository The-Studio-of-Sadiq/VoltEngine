import {
  Background,
  BackgroundVariant,
  MiniMap,
  ReactFlow,
  ViewportPortal,
  useReactFlow,
  useStore,
  type NodeChange,
  type NodeProps,
} from "@xyflow/react";
import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { annotate } from "../model/annotate";
import { isConnectionPoint } from "../model/busbarTemplates";
import { elementColours } from "../model/colour";
import { gridToFlow, type ElementKind } from "../model/flow";
import {
  BLOCK_H,
  BLOCK_W,
  allSubstationStatuses,
  blockOfElement,
  overviewGeometry,
  overviewGrid,
  voltagesOf,
  type OverviewBlock,
  type SubstationStatus,
} from "../model/substations";
import { hasEditor } from "../shell/editor/kinds";
import { Icon } from "../shell/icons";
import { AddSubstationsDialog, busSelectionSummary } from "../shell/SubstationDialogs";
import { useEditor, type ColorMode, type LabelMode } from "../store";
import {
  EquipmentNode,
  WireLayer,
  colourLegend,
  describe,
  findNetworkElementName,
  type DrawData,
  type DrawNode,
} from "./SldCanvas";
import { useZoom } from "./zoom";

const FIT_OVERVIEW_STUDY = { padding: { top: "28px", bottom: "104px", left: "40px", right: "60px" }, maxZoom: 1.5 } as const;
const FIT_OVERVIEW_EDIT = { padding: { top: "40px", bottom: "104px", left: "40px", right: "60px" }, maxZoom: 1.5 } as const;

type BlockData = DrawData & {
  substation?: OverviewBlock;
  subtitle?: string;
  status?: SubstationStatus;
  faultBusName?: string;
  ungroupedTargetBus?: string;
  onOpenSubstation?: (id: string) => void;
  onShowInWholeNetwork?: (elementId?: string) => void;
  onSelectSubstation?: (id: string | null) => void;
  onDeleteSubstation?: (id: string) => void;
};
type OverviewNode = Omit<DrawNode, "data"> & { data: BlockData };

function StatusContent({ status }: { status: SubstationStatus }) {
  const worst = status.problems[0];
  if (!worst) {
    return (
      <span className="substation-block-status-content">
        <span className="substation-block-status-name">{status.text}</span>
      </span>
    );
  }
  if (worst.quantity === "no supply") {
    return (
      <span className="substation-block-status-content">
        <span className="substation-block-status-fix">No supply:</span>
        <span className="substation-block-status-name">{worst.name}</span>
      </span>
    );
  }
  if ((worst.quantity === "breaking capacity" || worst.quantity === "making capacity") && worst.value.endsWith("%")) {
    return (
      <span className="substation-block-status-content">
        <span className="substation-block-status-name">{worst.name}</span>
        <span className="substation-block-status-fix">{worst.value} of {worst.quantity === "making capacity" ? "Icm" : "Icu"}</span>
      </span>
    );
  }
  if (worst.quantity === "voltage drop" || worst.quantity === "breaker current") {
    return (
      <span className="substation-block-status-content">
        <span className="substation-block-status-name">{worst.name} {worst.quantity}</span>
        <span className="substation-block-status-fix">{worst.value}</span>
      </span>
    );
  }
  return (
    <span className="substation-block-status-content">
      <span className="substation-block-status-name">{worst.name}</span>
      {worst.value && <span className="substation-block-status-fix">{worst.value}</span>}
    </span>
  );
}

const SubstationBlockNode = memo(function SubstationBlockNode({ data, selected }: NodeProps<OverviewNode>) {
  const sub = data.substation!;
  const subtitle = data.subtitle || "No busbars";
  const status = data.status ?? { kind: "unchecked" as const, text: "Not checked", unchecked: 0, problems: [] };
  const faultText = data.faulted ? (data.faultBusName ? `Fault at ${data.faultBusName}` : "Fault") : "";
  const label = `${sub.name}, ${subtitle}, ${status.text}${faultText ? `, ${faultText}` : ""}`;
  return (
    <div
      className={`substation-block${sub.ungrouped ? " ungrouped" : ""} status-${status.kind}${selected ? " selected" : ""}${data.faulted ? " faulted" : ""}`}
      role="button"
      tabIndex={0}
      aria-label={label}
      title={faultText ? `${sub.name} — ${faultText}` : sub.name}
      onKeyDown={(event) => {
        if (event.key === "Enter") {
          event.stopPropagation();
          event.preventDefault();
          if (sub.ungrouped) data.onShowInWholeNetwork?.(data.ungroupedTargetBus ?? sub.buses?.[0]);
          else data.onOpenSubstation?.(sub.id);
        } else if (event.key === " ") {
          event.stopPropagation();
          event.preventDefault();
          data.onSelectSubstation?.(sub.id);
        } else if (event.key === "Delete" && selected) {
          event.stopPropagation();
          event.preventDefault();
          data.onDeleteSubstation?.(sub.id);
        }
      }}
    >
      <div className="substation-block-head">
        <div className="substation-block-name" title={sub.name}>{sub.name}</div>
        {data.faulted && (
          <span className="substation-block-fault" title={faultText}>
            <svg width="10" height="12" viewBox="0 0 12 16" fill="currentColor" aria-hidden="true">
              <path d="M7 0L0 9h4.5L3 16l9-10H7.5z" />
            </svg>
            Fault
          </span>
        )}
      </div>
      <div className="substation-block-voltages">{subtitle}</div>
      <div className={`substation-block-status ${status.kind}`} title={status.tooltip || status.text}>
        <span className="substation-block-dot" aria-hidden="true" />
        <StatusContent status={status} />
      </div>
    </div>
  );
});

const overviewNodeTypes = {
  substation: SubstationBlockNode,
  equipment: EquipmentNode,
};

export function OverviewCanvas({
  panning,
  problems,
  onEdit,
  onOpenEditor,
  onOpenSubstation,
  onShowInWholeNetwork,
  onDeleteSubstation,
  onBlockedAction,
}: {
  panning: boolean;
  problems: string;
  onEdit: () => void;
  onOpenEditor?: (kind: ElementKind, id: string) => void;
  onOpenSubstation: (substationId: string) => void;
  onShowInWholeNetwork: (elementId?: string) => void;
  onDeleteSubstation: (substationId: string) => void;
  onBlockedAction: () => void;
}) {
  const grid = useEditor((state) => state.grid);
  const mode = useEditor((state) => state.mode);
  const overlays = useEditor((state) => state.overlays);
  const faultBus = useEditor((state) => state.faultBus);
  const selectedId = useEditor((state) => state.selectedId);
  const select = useEditor((state) => state.select);
  const revision = useEditor((state) => state.revision);
  const applyNodeChanges = useEditor((state) => state.applyNodeChanges);
  const colorMode = useEditor((state) => state.workspace.colorMode);
  const setColorMode = useEditor((state) => state.setColorMode);
  const labelMode = useEditor((state) => state.workspace.labelMode);
  const setLabelMode = useEditor((state) => state.setLabelMode);
  const results = useEditor((state) => state.results);

  const view = useReactFlow<OverviewNode>();
  const far = useStore((state) => state.transform[2] < 0.42);
  const FIT = mode === "build" ? FIT_OVERVIEW_EDIT : FIT_OVERVIEW_STUDY;
  const zoom = useStore((state) => state.transform[2]);
  useEffect(() => {
    useZoom.setState({ zoom });
  }, [zoom]);
  const paneWidth = useStore((state) => state.width);
  const paneHeight = useStore((state) => state.height);

  const framed = useRef(false);
  const addBtnRef = useRef<HTMLButtonElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const [moving, setMoving] = useState<Map<string, { x: number; y: number }>>(new Map());
  const [addOpen, setAddOpen] = useState(false);

  const empty = (grid.substations?.length ?? 0) === 0;
  const { grid: shownGrid, blocks } = useMemo(() => overviewGrid(grid), [grid]);
  const { nodes: modelNodes } = useMemo(
    () => (empty ? { nodes: [] as DrawNode[] } : gridToFlow(shownGrid)),
    [empty, shownGrid],
  );
  const placed = useMemo(
    () =>
      moving.size
        ? modelNodes.map((node) => (moving.has(node.id) ? { ...node, position: moving.get(node.id)! } : node))
        : modelNodes,
    [modelNodes, moving],
  );
  const settledGeometry = useMemo(
    () => (empty ? EMPTY_GEO : overviewGeometry(grid)),
    [empty, grid],
  );
  const geometry = useMemo(
    () => (empty ? EMPTY_GEO : moving.size ? overviewGeometry(grid, moving, settledGeometry) : settledGeometry),
    [empty, grid, moving, settledGeometry],
  );

  const realFault =
    faultBus && (grid.buses ?? []).some((bus) => bus.id === faultBus)
      ? faultBus
      : grid.buses?.[0]?.id ?? null;
  const notes = useMemo(() => annotate(grid, overlays, mode, realFault), [grid, mode, overlays, realFault]);
  const statuses = useMemo(
    () => (empty ? new Map<string, SubstationStatus>() : allSubstationStatuses(grid, overlays, mode, blocks.values())),
    [blocks, empty, grid, mode, overlays],
  );
  const { volt, names, levels } = useMemo(() => describe(shownGrid), [shownGrid]);
  const colours = useMemo(() => elementColours(colorMode, grid, results), [colorMode, grid, results]);

  const subtitleByBlock = useMemo(() => {
    const busById = new Map((grid.buses ?? []).map((b) => [b.id, b]));
    const map = new Map<string, string>();
    for (const block of blocks.values()) {
      const voltages = voltagesOf(grid, block);
      if (block.ungrouped) {
        let barCount = 0;
        let nodeCount = 0;
        for (const id of block.buses ?? []) {
          const b = busById.get(id);
          if (!b) continue;
          if (isConnectionPoint(b)) nodeCount += 1;
          else barCount += 1;
        }
        const countText = barCount > 0
          ? `${barCount} ${barCount === 1 ? "busbar" : "busbars"}`
          : `${nodeCount} ${nodeCount === 1 ? "connection point" : "connection points"}`;
        map.set(block.id, voltages ? `${voltages}, ${countText}` : countText);
      } else {
        map.set(block.id, voltages);
      }
    }
    return map;
  }, [blocks, grid]);

  const blockIds = useMemo(() => new Set([...blocks.values()].map((b) => b.id)), [blocks]);

  const faultedBusObj =
    mode === "sc" && notes.solved && realFault
      ? (grid.buses ?? []).find((bus) => bus.id === realFault) ?? null
      : null;
  const faultedBlock = faultedBusObj ? blockOfElement(grid, faultedBusObj.id) : null;
  const faultedBlockId = faultedBlock?.id ?? null;
  const faultBusName = faultedBusObj ? (faultedBusObj.name || faultedBusObj.id) : undefined;

  const blockDataById = useMemo(() => {
    const map = new Map<string, BlockData>();
    const activeFault = mode === "sc" ? realFault : faultBus;
    for (const [nodeId, block] of blocks) {
      const isFaulted = faultedBlockId === block.id;
      const ungroupedTargetBus =
        block.ungrouped && activeFault && block.buses?.includes(activeFault)
          ? activeFault
          : block.buses?.[0];
      map.set(block.id, {
        elementId: nodeId,
        label: block.name,
        elementKind: "bus",
        substation: block,
        subtitle: subtitleByBlock.get(block.id) ?? "",
        status: statuses.get(block.id),
        faulted: isFaulted,
        faultBusName: isFaulted ? faultBusName : undefined,
        ungroupedTargetBus,
        onOpenSubstation,
        onShowInWholeNetwork,
        onSelectSubstation: select,
        onDeleteSubstation,
      });
    }
    return map;
  }, [blocks, faultBus, faultBusName, faultedBlockId, mode, onDeleteSubstation, onOpenSubstation, onShowInWholeNetwork, realFault, select, statuses, subtitleByBlock]);

  const hasFaultPath = useMemo(
    () => !empty && mode === "sc" && notes.solved && geometry.wires.some((wire) => notes.faultPath.has(wire.id)),
    [empty, geometry.wires, mode, notes.faultPath, notes.solved],
  );

  const { substationCount, ungrouped } = useMemo(() => {
    let subs = 0;
    const loose: string[] = [];
    for (const b of blocks.values()) {
      if (b.ungrouped) loose.push(...(b.buses ?? []));
      else subs += 1;
    }
    return { substationCount: subs, ungrouped: loose.length ? busSelectionSummary(grid, loose) : "" };
  }, [blocks, grid]);

  const insideSelected = useMemo(() => {
    if (empty || !selectedId || blockIds.has(selectedId)) return null;
    const block = blockOfElement(grid, selectedId);
    if (!block) return null;
    const name = findNetworkElementName(grid, selectedId);
    return name ? { block, name } : null;
  }, [blockIds, empty, grid, selectedId]);

  const nodes = useMemo(
    () =>
      empty
        ? NO_NODES
        : placed.map((node): OverviewNode => {
            const block = blocks.get(node.id);
            if (block) {
              const w = block.width || BLOCK_W;
              return {
                ...node,
                type: "substation",
                width: w,
                height: BLOCK_H,
                style: { width: w, height: BLOCK_H },
                selected: block.id === selectedId,
                draggable: !block.ungrouped && mode === "build" && !panning,
                focusable: false,
                zIndex: 2,
                data: blockDataById.get(block.id)!,
              };
            }
            return {
              ...node,
              type: "equipment",
              selected: node.id === selectedId,
              draggable: false,
              zIndex: 1,
              data: {
                ...node.data,
                note: notes.notes.get(node.id),
                volt: volt.get(node.id),
                colour: colours.get(node.id),
                flip: false,
                faulted: false,
                target: false,
              },
            };
          }),
    [blockDataById, blocks, colours, empty, mode, notes.notes, panning, placed, selectedId, volt],
  );

  const halo = useMemo(() => {
    if (empty || !selectedId || blockIds.has(selectedId)) return null;
    const sw = geometry.wires.flatMap((wire) => wire.switches).find((item) => item.id === selectedId);
    if (sw) return { x: sw.x - 20, y: sw.y - 19, w: sw.vertical ? 160 : 40, h: 38 };
    const centre = geometry.centres.get(selectedId);
    const kind = placed.find((node) => node.id === selectedId)?.data.elementKind;
    if (!centre || kind === "annotation") return null;
    const half = kind === "transformer" || kind === "transformer3w" ? 30 : 24;
    return { x: centre.cx - half, y: centre.cy - half, w: half + 170, h: half * 2 };
  }, [blockIds, empty, geometry, placed, selectedId]);

  useEffect(() => {
    if (!revision) return;
    framed.current = false;
    const frame = window.setTimeout(() => void view.fitView(FIT), 60);
    return () => window.clearTimeout(frame);
  }, [revision, view]);

  useEffect(() => {
    if (framed.current || !paneWidth || !paneHeight) return;
    const frame = window.setTimeout(() => void view.fitView(FIT), 30);
    return () => window.clearTimeout(frame);
  }, [paneHeight, paneWidth, view]);

  const onNodesChange = useCallback(
    (changes: NodeChange<OverviewNode>[]) => {
      const live = changes.flatMap((change) => {
        if (change.type !== "position" || !change.dragging || !change.position) return [];
        const b = blocks.get(change.id);
        return b && !b.ungrouped ? [[change.id, change.position] as const] : [];
      });
      if (live.length) setMoving((before) => new Map([...before, ...live]));
    },
    [blocks],
  );

  const settle = useCallback(
    (moved: OverviewNode[]) => {
      const blockMoves = moved
        .filter((node) => {
          const b = blocks.get(node.id);
          return !!b && !b.ungrouped;
        })
        .map((node) => ({ id: node.id, type: "position" as const, position: node.position, dragging: false }));
      if (blockMoves.length) applyNodeChanges(blockMoves);
      setMoving(new Map());
    },
    [applyNodeChanges, blocks],
  );

  const colourChip = colourLegend(colorMode);

  return (
    <div
      ref={wrapRef}
      tabIndex={-1}
      className={`canvas-wrap${notes.stale ? " stale" : ""}${far ? " far" : ""}${mode === "build" ? " editing" : ""}${panning ? " panning" : ""}`}
      role="application"
      aria-label="Substations overview"
      onDragOver={(event) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = "none";
      }}
      onDrop={(event) => {
        event.preventDefault();
        onBlockedAction();
      }}
    >
      <ReactFlow<OverviewNode>
        nodes={nodes}
        edges={NO_EDGES}
        nodeTypes={overviewNodeTypes}
        onNodesChange={onNodesChange}
        onMoveStart={(event) => {
          if (event) framed.current = true;
        }}
        onNodeDragStart={() => {
          framed.current = true;
        }}
        onNodeDragStop={(_, node, group) => settle(group.length ? group : [node])}
        onSelectionDragStop={(_, group) => settle(group)}
        onNodeClick={(_, node) => {
          const block = blocks.get(node.id);
          select(block ? block.id : node.id);
        }}
        onNodeDoubleClick={(_, node) => {
          const block = blocks.get(node.id);
          if (block) {
            if (block.ungrouped) onShowInWholeNetwork(node.data.ungroupedTargetBus ?? block.buses?.[0]);
            else onOpenSubstation(block.id);
          } else if (node.data.elementKind !== "annotation" && hasEditor(node.data.elementKind)) {
            onOpenEditor?.(node.data.elementKind, node.id);
          }
        }}
        onPaneClick={() => select(null)}
        nodesDraggable={mode === "build" && !panning}
        nodesConnectable={false}
        deleteKeyCode={null}
        zoomOnDoubleClick={false}
        fitView
        fitViewOptions={FIT}
        minZoom={0.05}
        maxZoom={3}
        onlyRenderVisibleElements
        snapToGrid
        snapGrid={SNAP}
        proOptions={PRO}
      >
        <Background variant={BackgroundVariant.Dots} gap={20} size={1.3} color="var(--grid)" bgColor="transparent" />
        {!empty && (
          <ViewportPortal>
            <WireLayer
              wires={geometry.wires}
              notes={notes.notes}
              volt={volt}
              colours={colours}
              names={names}
              selectedId={selectedId}
              flow={notes.flow}
              faultPath={notes.faultPath}
              halo={halo}
              onPick={select}
              onOpenEditor={onOpenEditor}
            />
          </ViewportPortal>
        )}
        {!empty && nodes.length > 40 && (
          <MiniMap position="top-right" pannable zoomable nodeColor="var(--ink2)" maskColor="var(--hover)" />
        )}
      </ReactFlow>

      <div className="canvas-tags">
        <nav className="canvas-title" aria-label="Path">
          <span>SLD canvas / {grid.name || grid.id} / Substations</span>
        </nav>
        {!empty && (
          <button ref={addBtnRef} type="button" className="canvas-tag" onClick={() => setAddOpen(true)}>
            Add substations
          </button>
        )}
        {!empty && mode !== "build" && (
          <button type="button" className="canvas-tag" onClick={onEdit}>
            {{ lf: "Load flow", sc: "Short circuit", arc: "Arc flash" }[mode as "lf"]} results · Back to editing
          </button>
        )}
        {!empty && notes.stale && (
          <span className="canvas-tag stale" role="status">
            Model changed since the last run. Press F5 to run again.
          </span>
        )}
        {!empty && insideSelected && (
          <div className="canvas-tag diagram-tag" role="status">
            {insideSelected.block.ungrouped ? (
              <>
                <span>{insideSelected.name} is not in a substation.</span>
                <button type="button" className="mini-button" onClick={() => onShowInWholeNetwork(selectedId!)}>
                  Show in whole network
                </button>
              </>
            ) : (
              <>
                <span>{insideSelected.name} is in {insideSelected.block.name}.</span>
                <button type="button" className="mini-button" onClick={() => onOpenSubstation(insideSelected.block.id)}>
                  Open {insideSelected.block.name}
                </button>
              </>
            )}
          </div>
        )}
      </div>

      {empty && (
        <div className="canvas-empty substation-empty">
          <b>No substations yet</b>
          <span>Group busbars into substations to view a simplified block overview of your network.</span>
          <button type="button" className="primary-button" onClick={() => setAddOpen(true)}>
            Add substations
          </button>
        </div>
      )}

      {!empty && (
        <>
          <div className="canvas-foot">
            <div className="canvas-legend">
              <span className="chip">Substations: {substationCount}</span>
              {ungrouped && (
                <span className="chip blue">
                  Not grouped: {ungrouped}
                </span>
              )}
              <span className="chip">Normal</span>
              <span className="chip amber">Warning</span>
              <span className="chip red">Critical</span>
              {colourChip && <span className="chip">{colourChip}</span>}
              {mode === "lf" && notes.solved && <span className="chip">Power flow</span>}
              {hasFaultPath && <span className="chip red">Fault current path</span>}
            </div>
            <div className="canvas-controls">
              <label className="canvas-control">
                <span>Show on drawing</span>
                <select value={labelMode} onChange={(event) => setLabelMode(event.target.value as LabelMode)}>
                  <option value="auto">Auto</option>
                  <option value="voltage">Voltages</option>
                  <option value="loading">Loading</option>
                  <option value="current">Currents</option>
                  <option value="losses">Losses</option>
                  <option value="none">None</option>
                </select>
              </label>
              <label className="canvas-control">
                <span>Colour</span>
                <select value={colorMode} onChange={(event) => setColorMode(event.target.value as ColorMode)}>
                  <option value="none">None</option>
                  <option value="voltage">Voltage level</option>
                  <option value="loading">Loading</option>
                  <option value="deviation">Voltage deviation</option>
                </select>
              </label>
            </div>
            <p>
              {levels.map(([, text]) => text).join(" · ")}
              {levels.length ? " · " : ""}
              {problems}
            </p>
          </div>

          <div className="canvas-zoom">
            <button
              type="button"
              aria-label="Zoom in"
              onClick={() => {
                framed.current = true;
                void view.zoomIn();
              }}
            >
              +
            </button>
            <button
              type="button"
              aria-label="Zoom out"
              onClick={() => {
                framed.current = true;
                void view.zoomOut();
              }}
            >
              −
            </button>
            <span>{Math.round(zoom * 100)}%</span>
            <button
              type="button"
              aria-label="Fit drawing"
              title="Fit drawing"
              onClick={() => {
                framed.current = false;
                void view.fitView(FIT);
              }}
            >
              <Icon name="fit" size={14} />
            </button>
          </div>
        </>
      )}

      {addOpen && (
        <AddSubstationsDialog
          onDone={() => {
            requestAnimationFrame(() => {
              if (!document.activeElement || document.activeElement === document.body) {
                (addBtnRef.current ?? wrapRef.current)?.focus();
              }
            });
          }}
          onClose={() => setAddOpen(false)}
        />
      )}
    </div>
  );
}

const NO_NODES: OverviewNode[] = [];
const NO_EDGES: never[] = [];
const SNAP: [number, number] = [2, 2];
const PRO = { hideAttribution: true };
const EMPTY_GEO = { bars: new Map(), centres: new Map(), wires: [] };
