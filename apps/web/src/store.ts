import type { NodeChange } from "@xyflow/react";
import { create } from "zustand";
import sample from "../../../examples/factory_substation.volt.json";
import { applyFlowNodeChanges, type ElementKind, type FlowNode, type Grid } from "./model/flow";
import type { ArrangementOptions } from "./model/busbarTemplates";
import { applyDiagramNodeChanges, pruneDiagrams } from "./model/diagrams";
import { isUngroupedBlockId, moveSubstation, overviewGrid, pruneSubstations } from "./model/substations";
import type { StudyResults } from "./model/voltgrid";
import { arcFlashKey, modelKey } from "./model/modelKey";
import type { SymbolStyle } from "./model/symbols";

type LogEntry = { time: string; level: "info" | "error" | "success"; text: string };
type FileMeta = { filePath?: string | null; fileName?: string | null; clean?: boolean };
export type Theme = "light" | "dark";
export type { SymbolStyle };

/** What the window is being used for. Sets overlay, inspector, table and settings together. */
export type Mode = "build" | "lf" | "sc" | "tcc" | "arc" | "all";

/** Persisted user choice for which readings appear beside elements on the drawing. */
export type LabelMode = "auto" | "voltage" | "loading" | "current" | "losses" | "none";
/** How the drawing is coloured (voltage level, loading, voltage deviation). */
export type ColorMode = "none" | "voltage" | "loading" | "deviation";
/** Resizable / collapsible chrome. */
export type PanelId = "left" | "right" | "dock";

export type LabelSet = { id: string; name: string; mode: LabelMode };

export interface WorkspaceUI {
  panelLeftWidth: number;
  panelRightWidth: number;
  dockHeight: number;
  ribbonCompact: boolean;
  collapsed: Record<PanelId, boolean>;
  labelMode: LabelMode;
  colorMode: ColorMode;
  labelSets: LabelSet[];
}

export type ArcRow = {
  bus_id: string;
  incident_energy_cal_cm2: number | null;
  arc_flash_boundary_mm?: number | null;
  ppe_category?: string | number | null;
  arcing_current_ka?: number | null;
  bolted_fault_ka?: number | null;
  working_distance_mm?: number | null;
  clearing_time_s?: number | null;
  clearing_time_min_s?: number | null;
  clearing_source?: string | null;
  clearing_source_min?: string | null;
  governing_case?: string | null;
  exposure_limited?: boolean;
  protecting_relay?: string | null;
  relay_operating_time_s?: number | null;
  relay_current_a?: number | null;
  relay_operating_time_min_s?: number | null;
  relay_current_min_a?: number | null;
  electrode_configuration?: string;
  warnings?: string[];
  error?: string;
};

/** Last answer of each study drawn on the diagram, with the model it was solved for.
 *  Unlike `results`, it survives an edit so it can be shown as out of date. */
export type Overlays = {
  load_flow?: { data: StudyResults; key: string };
  short_circuit?: { data: StudyResults; key: string };
  arc_flash?: { data: ArcRow[]; messages?: string[]; key: string };
};

export type WorkspaceTab = {
  id: string;
  grid: Grid;
  filePath: string | null;
  fileName: string | null;
  dirty: boolean;
  /** Undo history and results, kept while another tab is on screen. */
  session?: Session;
};
type Session = Pick<EditorState, "doc" | "past" | "future" | "overlays" | "faultBus" | "results" | "resultKind" | "activeDiagram" | "overview">;

let tabCounter = 1;
let docCounter = 1;
/** Which document a grid in the undo history belongs to, and the file of each document
 *  that was left. Undoing an "Open" must also bring back the file name, or the next
 *  Save would write one network over the file of another. */
const documentOf = new WeakMap<Grid, number>();
const filesOf = new Map<number, { filePath: string | null; fileName: string | null }>();

const freshSession = (): Session => ({ doc: (docCounter += 1), past: [], future: [], overlays: {}, faultBus: null, results: null, resultKind: null, activeDiagram: null, overview: false });

function elementIdSet(g: Grid): Set<string> {
  return new Set([
    ...(g.buses ?? []).map((e) => e.id),
    ...(g.external_grids ?? []).map((e) => e.id),
    ...(g.lines ?? []).map((e) => e.id),
    ...(g.transformers ?? []).map((e) => e.id),
    ...(g.transformers3w ?? []).map((e) => e.id),
    ...(g.loads ?? []).map((e) => e.id),
    ...(g.motors ?? []).map((e) => e.id),
    ...(g.static_generators ?? []).map((e) => e.id),
    ...(g.generators ?? []).map((e) => e.id),
    ...(g.storages ?? []).map((e) => e.id),
    ...(g.shunts ?? []).map((e) => e.id),
    ...(g.switches ?? []).map((e) => e.id),
    ...(g.dc_buses ?? []).map((e) => e.id),
    ...(g.batteries ?? []).map((e) => e.id),
    ...(g.chargers ?? []).map((e) => e.id),
    ...(g.dc_loads ?? []).map((e) => e.id),
    ...(g.dc_lines ?? []).map((e) => e.id),
    ...(g.earthing_grids ?? []).map((e) => e.id),
    ...(g.relays ?? []).map((e) => e.id),
    ...(g.coordination_pairs ?? []).map((e) => e.id),
  ]);
}

function sameElementIds(a: Grid, b: Grid): boolean {
  const setA = elementIdSet(a);
  const setB = elementIdSet(b);
  if (setA.size !== setB.size) return false;
  for (const id of setA) {
    if (!setB.has(id)) return false;
  }
  return true;
}

function mainLayoutsChanged(a: Grid, b: Grid): boolean {
  const lists: Array<readonly [{ id: string; layout?: unknown }[] | undefined, { id: string; layout?: unknown }[] | undefined]> = [
    [a.buses, b.buses],
    [a.external_grids, b.external_grids],
    [a.transformers, b.transformers],
    [a.transformers3w, b.transformers3w],
    [a.loads, b.loads],
    [a.motors, b.motors],
    [a.static_generators, b.static_generators],
    [a.generators, b.generators],
    [a.storages, b.storages],
    [a.shunts, b.shunts],
    [a.lines, b.lines],
  ];
  for (const [listA, listB] of lists) {
    const mapB = new Map((listB ?? []).map((e) => [e.id, e.layout]));
    for (const item of listA ?? []) {
      if (!mapB.has(item.id)) continue;
      if (JSON.stringify(item.layout ?? null) !== JSON.stringify(mapB.get(item.id) ?? null)) return true;
    }
  }
  return JSON.stringify(a.annotations ?? []) !== JSON.stringify(b.annotations ?? []);
}

function diagramDiff(from: Grid, to: Grid): { added: string[]; removed: string[]; modified: string[] } {
  const fromMap = new Map((from.diagrams ?? []).map((d) => [d.id, d]));
  const toMap = new Map((to.diagrams ?? []).map((d) => [d.id, d]));
  const added: string[] = [];
  const removed: string[] = [];
  const modified: string[] = [];
  for (const id of toMap.keys()) {
    const prev = fromMap.get(id);
    if (!prev) added.push(id);
    else if (JSON.stringify(prev) !== JSON.stringify(toMap.get(id))) modified.push(id);
  }
  for (const id of fromMap.keys()) {
    if (!toMap.has(id)) removed.push(id);
  }
  return { added, removed, modified };
}

function substationsChanged(a: Grid, b: Grid): boolean {
  return JSON.stringify(a.substations ?? []) !== JSON.stringify(b.substations ?? []);
}

/** An ordinary edit. Results stay when nothing a solver reads has changed. */
function edited(state: EditorState, next: Grid): Partial<EditorState> {
  documentOf.set(state.grid, state.doc);
  const pruned = pruneSubstations(pruneDiagrams(next));
  const same = modelKey(pruned) === modelKey(state.grid);
  const activeValid = !state.overview && state.activeDiagram && (pruned.diagrams ?? []).some((d) => d.id === state.activeDiagram)
    ? state.activeDiagram
    : null;
  const lostUngrouped =
    !!state.selectedId &&
    isUngroupedBlockId(state.selectedId) &&
    (!state.overview || !overviewGrid(pruned).blocks.has(state.selectedId));
  const lostSub =
    !!state.selectedId &&
    (state.grid.substations ?? []).some((s) => s.id === state.selectedId) &&
    !(pruned.substations ?? []).some((s) => s.id === state.selectedId);
  return {
    grid: { ...pruned, results: same ? state.grid.results : {} },
    past: [...state.past.slice(-49), state.grid],
    future: [],
    ...(same ? {} : { results: null, resultKind: null }),
    ...(activeValid !== state.activeDiagram ? { activeDiagram: activeValid, revision: state.revision + 1 } : {}),
    ...(lostUngrouped || lostSub ? { selectedId: null } : {}),
    dirty: true,
  };
}

function cleanViewSelection(
  currentGrid: Grid,
  targetGrid: Grid,
  selectedId: string | null,
  nextOverview: boolean,
  nextDiagram: string | null,
): string | null {
  if (!selectedId) return null;
  const hasNoteIn = (g: Grid) =>
    (g.annotations ?? []).some((a) => a.id === selectedId) ||
    (g.diagrams ?? []).some((d) => (d.annotations ?? []).some((a) => a.id === selectedId));
  const isAnyNote = hasNoteIn(currentGrid) || hasNoteIn(targetGrid);
  const isUngrouped = isUngroupedBlockId(selectedId);
  if (nextOverview) {
    const isLostSub =
      (currentGrid.substations ?? []).some((s) => s.id === selectedId) &&
      !(targetGrid.substations ?? []).some((s) => s.id === selectedId);
    const isLostUngrouped = isUngrouped && !overviewGrid(targetGrid).blocks.has(selectedId);
    return isAnyNote || isLostSub || isLostUngrouped ? null : selectedId;
  }
  const targetNotes = nextDiagram
    ? (targetGrid.diagrams?.find((d) => d.id === nextDiagram)?.annotations ?? [])
    : (targetGrid.annotations ?? []);
  if (isAnyNote && !targetNotes.some((a) => a.id === selectedId)) return null;
  const isSub =
    isUngrouped ||
    (currentGrid.substations ?? []).some((s) => s.id === selectedId) ||
    (targetGrid.substations ?? []).some((s) => s.id === selectedId);
  return isSub ? null : selectedId;
}

/** Undo or redo to `target`, crossing into another document if that is where it came from. */
function travel(state: EditorState, target: Grid, direction: "undo" | "redo"): Partial<EditorState> {
  documentOf.set(state.grid, state.doc);
  const doc = documentOf.get(target) ?? state.doc;
  const sameDoc = doc === state.doc;
  const sameModel = sameDoc && modelKey(target) === modelKey(state.grid);
  const base = {
    grid: target,
    results: sameModel ? state.results : null,
    resultKind: sameModel ? state.resultKind : null,
    dirty: true,
  };
  if (sameDoc) {
    const targetHasActive = !!state.activeDiagram && (target.diagrams ?? []).some((d) => d.id === state.activeDiagram);
    let nextActive: string | null = targetHasActive ? state.activeDiagram : null;
    let nextOverview = state.overview;
    if (sameModel && sameElementIds(state.grid, target)) {
      const { added, removed, modified } = diagramDiff(state.grid, target);
      const mainChanged = mainLayoutsChanged(state.grid, target);
      const subsChanged = substationsChanged(state.grid, target);
      const diagsChanged = added.length > 0 || removed.length > 0 || modified.length > 0;
      if (!diagsChanged && !mainChanged && subsChanged) {
        nextOverview = true;
        nextActive = null;
      } else if (direction === "undo" && subsChanged && removed.length === 1 && added.length === 0 && modified.length === 0 && !mainChanged) {
        nextOverview = true;
        nextActive = null;
      } else if (subsChanged && added.length === 1 && removed.length === 0 && modified.length === 0 && !mainChanged) {
        nextOverview = false;
        nextActive = added[0];
      } else if (added.length === 0 && removed.length === 0 && modified.length === 1 && !mainChanged && !subsChanged) {
        nextOverview = false;
        nextActive = modified[0];
      } else if (added.length === 0 && removed.length === 0 && modified.length === 0 && mainChanged && !subsChanged) {
        nextOverview = false;
        nextActive = null;
      } else if (added.length === 1 && removed.length === 0 && modified.length === 0 && !mainChanged && !subsChanged) {
        nextOverview = false;
        nextActive = added[0];
      }
    }
    if (nextOverview) nextActive = null;
    const viewChanged = nextActive !== state.activeDiagram || nextOverview !== state.overview;
    const nextSelectedId = cleanViewSelection(state.grid, target, state.selectedId, nextOverview, nextActive);
    return {
      ...base,
      activeDiagram: nextActive,
      overview: nextOverview,
      ...(nextSelectedId !== state.selectedId ? { selectedId: nextSelectedId } : {}),
      ...(viewChanged ? { tool: null, pendingArrangement: null, revision: state.revision + 1 } : {}),
    };
  }
  filesOf.set(state.doc, { filePath: state.currentFilePath, fileName: state.currentFileName });
  const file = filesOf.get(doc);
  const nextSelectedId = cleanViewSelection(state.grid, target, state.selectedId, false, null);
  return {
    ...base,
    doc,
    overlays: {},
    faultBus: null,
    activeDiagram: null,
    overview: false,
    tool: null,
    pendingArrangement: null,
    selectedId: nextSelectedId,
    revision: state.revision + 1,
    currentFilePath: file?.filePath ?? null,
    currentFileName: file?.fileName ?? null,
  };
}

const THEME_KEY = "voltengine-theme";
const SYMBOLS_KEY = "voltengine-symbols";
const WORKSPACE_KEY = "voltengine-workspace";

function initialTheme(): Theme {
  try {
    return window.localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

function initialSymbolStyle(): SymbolStyle {
  try {
    return window.localStorage.getItem(SYMBOLS_KEY) === "ieee" ? "ieee" : "iec";
  } catch {
    return "iec";
  }
}

const DEFAULT_LABEL_SETS: LabelSet[] = [
  { id: "set-auto", name: "Auto", mode: "auto" },
  { id: "set-voltages", name: "Voltages", mode: "voltage" },
  { id: "set-loading", name: "Loading", mode: "loading" },
  { id: "set-currents", name: "Currents", mode: "current" },
  { id: "set-losses", name: "Losses", mode: "losses" },
  { id: "set-none", name: "None", mode: "none" },
];

function initialWorkspace(): WorkspaceUI {
  try {
    const raw = window.localStorage.getItem(WORKSPACE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<WorkspaceUI>;
      return {
        panelLeftWidth: panelSize("left", parsed.panelLeftWidth),
        panelRightWidth: panelSize("right", parsed.panelRightWidth),
        dockHeight: panelSize("dock", parsed.dockHeight),
        ribbonCompact: parsed.ribbonCompact ?? false,
        collapsed: { left: !!parsed.collapsed?.left, right: !!parsed.collapsed?.right, dock: !!parsed.collapsed?.dock },
        labelMode: (parsed.labelMode ?? "auto") as LabelMode,
        colorMode: (parsed.colorMode ?? "none") as ColorMode,
        // Saved lists hold the built-in sets too: keep one of each.
        labelSets: [...DEFAULT_LABEL_SETS, ...(parsed.labelSets ?? []).filter((item) => !DEFAULT_LABEL_SETS.some((known) => known.id === item.id))],
      };
    }
  } catch {
    // storage unavailable: workspace applies for this session only
  }
  return {
    panelLeftWidth: PANEL_LIMITS.left[2], panelRightWidth: PANEL_LIMITS.right[2], dockHeight: PANEL_LIMITS.dock[2],
    ribbonCompact: false, collapsed: { left: false, right: false, dock: false },
    labelMode: "auto", colorMode: "none", labelSets: [...DEFAULT_LABEL_SETS],
  };
}

/** Smallest, largest and default size of each panel, in pixels. */
export const PANEL_LIMITS: Record<PanelId, [number, number, number]> = { left: [180, 520, 260], right: [200, 520, 300], dock: [120, 500, 204] };

export function panelSize(panel: PanelId, value: unknown): number {
  const [min, max, fallback] = PANEL_LIMITS[panel];
  const n = typeof value === "number" && Number.isFinite(value) ? value : fallback;
  return Math.min(Math.max(n, min), max);
}
type EditorState = {
  grid: Grid;
  results: StudyResults | null;
  resultKind: "load_flow" | "short_circuit" | null;
  selectedId: string | null;
  logs: LogEntry[];
  past: Grid[];
  future: Grid[];
  currentFilePath: string | null;
  currentFileName: string | null;
  dirty: boolean;
  mode: Mode;
  setMode: (mode: Mode) => void;
  /** Equipment waiting to be placed on the canvas. */
  tool: ElementKind | null;
  setTool: (tool: ElementKind | null) => void;
  /** Busbar arrangement waiting to be placed on the canvas. */
  pendingArrangement: ArrangementOptions | null;
  setPendingArrangement: (arrangement: ArrangementOptions | null) => void;
  overlays: Overlays;
  /** Busbar the fault is drawn at in the short-circuit view. */
  faultBus: string | null;
  /** Which diagram is shown on the canvas (null = Whole network). */
  activeDiagram: string | null;
  setActiveDiagram: (id: string | null) => void;
  /** Whether the substations block overview is shown on the canvas. */
  overview: boolean;
  openOverview: () => void;
  /** Goes up whenever a different drawing is loaded, so the canvas can fit it. */
  revision: number;
  /** Which document is on screen; an answer for another document must be dropped. */
  doc: number;
  setArcFlash: (rows: ArcRow[], solvedGrid?: Grid, messages?: string[]) => void;
  updateGrid: (updater: (grid: Grid) => Grid) => void;
  applyNodeChanges: (changes: NodeChange<FlowNode>[]) => void;
  replaceGrid: (grid: Grid, meta?: FileMeta) => void;
  markSaved: (meta: { filePath: string | null; fileName: string }) => void;
  /** `solvedGrid`: the model that was sent to the solver, if edits may have happened since. */
  setResult: (result: StudyResults, solvedGrid?: Grid) => void;
  select: (id: string | null) => void;
  log: (level: LogEntry["level"], text: string) => void;
  undo: () => void;
  redo: () => void;
  theme: Theme;
  setTheme: (theme: Theme) => void;
  symbolStyle: SymbolStyle;
  setSymbolStyle: (style: SymbolStyle) => void;
  tabs: WorkspaceTab[];
  activeTabId: string;
  openTab: (grid: Grid, meta?: FileMeta) => string;
  switchTab: (id: string) => void;
  closeTab: (id: string) => void;
  /** Persisted chrome and drawing preferences. */
  workspace: WorkspaceUI;
  setPanelSize: (panel: PanelId, size: number) => void;
  collapsePanel: (panel: PanelId, collapsed: boolean) => void;
  resetPanelSizes: () => void;
  setRibbonCompact: (compact: boolean) => void;
  setLabelMode: (mode: LabelMode) => void;
  setColorMode: (mode: ColorMode) => void;
  addLabelSet: (set: LabelSet) => void;
};

const initialGrid = sample as Grid;

function snapshot(state: EditorState): WorkspaceTab[] {
  return state.tabs.map((tab) =>
    tab.id === state.activeTabId
      ? {
          ...tab, grid: state.grid, filePath: state.currentFilePath, fileName: state.currentFileName, dirty: state.dirty,
          session: { doc: state.doc, past: state.past, future: state.future, overlays: state.overlays, faultBus: state.faultBus, results: state.results, resultKind: state.resultKind, activeDiagram: state.activeDiagram, overview: state.overview },
        }
      : tab,
  );
}

export const useEditor = create<EditorState>((set) => ({
  theme: initialTheme(),
  setTheme: (theme) => {
    try {
      window.localStorage.setItem(THEME_KEY, theme);
    } catch {
      // storage unavailable (private mode): theme applies for this session only
    }
    set({ theme });
  },
  symbolStyle: initialSymbolStyle(),
  setSymbolStyle: (symbolStyle) => {
    try {
      window.localStorage.setItem(SYMBOLS_KEY, symbolStyle);
    } catch {
      // storage unavailable (private mode): symbol style applies for this session only
    }
    set({ symbolStyle });
  },
  workspace: initialWorkspace(),
  setPanelSize: (panel, size) =>
    set((state) => {
      const next = { ...state.workspace, [panel === "left" ? "panelLeftWidth" : panel === "right" ? "panelRightWidth" : "dockHeight"]: panelSize(panel, size) };
      try { window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(next)); } catch { /* session only */ }
      return { workspace: next };
    }),
  collapsePanel: (panel, collapsed) =>
    set((state) => {
      const next = { ...state.workspace, collapsed: { ...state.workspace.collapsed, [panel]: collapsed } };
      try { window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(next)); } catch { /* session only */ }
      return { workspace: next };
    }),
  resetPanelSizes: () =>
    set((state) => {
      const next = {
        ...state.workspace, panelLeftWidth: PANEL_LIMITS.left[2], panelRightWidth: PANEL_LIMITS.right[2], dockHeight: PANEL_LIMITS.dock[2],
        collapsed: { left: false, right: false, dock: false },
      };
      try { window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(next)); } catch { /* session only */ }
      return { workspace: next };
    }),
  setRibbonCompact: (compact) =>
    set((state) => {
      const next = { ...state.workspace, ribbonCompact: compact };
      try { window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(next)); } catch { /* session only */ }
      return { workspace: next };
    }),
  setLabelMode: (mode) =>
    set((state) => {
      const next = { ...state.workspace, labelMode: mode };
      try { window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(next)); } catch { /* session only */ }
      return { workspace: next };
    }),
  setColorMode: (mode) =>
    set((state) => {
      const next = { ...state.workspace, colorMode: mode };
      try { window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(next)); } catch { /* session only */ }
      return { workspace: next };
    }),
  addLabelSet: (item) =>
    set((state) => {
      const next = { ...state.workspace, labelSets: [...state.workspace.labelSets.filter((s) => s.id !== item.id), item] };
      try { window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(next)); } catch { /* session only */ }
      return { workspace: next };
    }),
  mode: "build",
  setMode: (mode) => set({ mode, tool: null, pendingArrangement: null }),
  tool: null,
  setTool: (tool) => set({ tool, pendingArrangement: null }),
  pendingArrangement: null,
  setPendingArrangement: (pendingArrangement) => set({ pendingArrangement, ...(pendingArrangement ? { tool: null } : {}) }),
  overlays: {},
  faultBus: null,
  activeDiagram: null,
  overview: false,
  openOverview: () =>
    set((state) => {
      const nextSelectedId = cleanViewSelection(state.grid, state.grid, state.selectedId, true, null);
      if (state.overview && state.activeDiagram === null) {
        return nextSelectedId !== state.selectedId || state.tool !== null || state.pendingArrangement !== null
          ? { ...(nextSelectedId !== state.selectedId ? { selectedId: nextSelectedId } : {}), tool: null, pendingArrangement: null }
          : state;
      }
      return {
        overview: true,
        activeDiagram: null,
        revision: state.revision + 1,
        tool: null,
        pendingArrangement: null,
        ...(nextSelectedId !== state.selectedId ? { selectedId: nextSelectedId } : {}),
      };
    }),
  setActiveDiagram: (id) =>
    set((state) => {
      const nextDiagram = id && (state.grid.diagrams ?? []).some((d) => d.id === id) ? id : null;
      const nextSelectedId = cleanViewSelection(state.grid, state.grid, state.selectedId, false, nextDiagram);
      if (nextDiagram === state.activeDiagram && !state.overview) {
        return nextSelectedId !== state.selectedId || state.tool !== null || state.pendingArrangement !== null
          ? { ...(nextSelectedId !== state.selectedId ? { selectedId: nextSelectedId } : {}), tool: null, pendingArrangement: null }
          : state;
      }
      return {
        activeDiagram: nextDiagram,
        overview: false,
        revision: state.revision + 1,
        tool: null,
        pendingArrangement: null,
        ...(nextSelectedId !== state.selectedId ? { selectedId: nextSelectedId } : {}),
      };
    }),
  revision: 0,
  doc: 1,
  setArcFlash: (rows, solvedGrid, messages) =>
    set((state) => ({
      overlays: {
        ...state.overlays,
        arc_flash: { data: rows, messages: messages ?? [], key: arcFlashKey(solvedGrid ?? state.grid) },
      },
    })),
  grid: initialGrid,
  results: null,
  resultKind: null,
  selectedId: null,
  logs: [{ time: new Date().toLocaleTimeString(), level: "info", text: "Factory substation model loaded." }],
  past: [],
  future: [],
  currentFilePath: null,
  currentFileName: "factory_substation.volt.json",
  dirty: false,
  tabs: [
    {
      id: "tab-1",
      grid: initialGrid,
      filePath: null,
      fileName: "factory_substation.volt.json",
      dirty: false,
    },
  ],
  activeTabId: "tab-1",
  updateGrid: (updater) =>
    set((state) => {
      const next = updater(state.grid);
      if (next === state.grid) return state;
      return edited(state, next);
    }),
  applyNodeChanges: (changes) =>
    set((state) => {
      let next = state.grid;
      if (state.overview) {
        const { blocks } = overviewGrid(state.grid);
        for (const change of changes) {
          if (change.type !== "position" || !change.position || change.dragging === true) continue;
          const block = blocks.get(change.id);
          if (block && !block.ungrouped) next = moveSubstation(next, block.id, change.position);
        }
      } else {
        next = state.activeDiagram
          ? applyDiagramNodeChanges(state.grid, state.activeDiagram, changes)
          : applyFlowNodeChanges(state.grid, changes);
      }
      if (next === state.grid) return state;
      return edited(state, next);
    }),
  replaceGrid: (loaded, meta) =>
    set((state) => {
      // A file may list a busbar in two substations; the engine refuses that.
      const grid = pruneSubstations(loaded);
      const filePath = meta?.filePath ?? null;
      const fileName = meta?.fileName ?? null;
      // A replacement grid is "clean" only when it was just loaded from disk
      // (explicit clean flag, or a real filePath). Imports, layout runs,
      // script results and generated grids are NOT on disk yet — reporting
      // them "Saved" was issue #1's false-saved bug.
      const clean = meta?.clean ?? filePath !== null;
      documentOf.set(state.grid, state.doc);
      filesOf.set(state.doc, { filePath: state.currentFilePath, fileName: state.currentFileName });
      return {
        doc: (docCounter += 1),
        overlays: {},
        faultBus: null,
        activeDiagram: null,
        overview: false,
        revision: state.revision + 1,
        tool: null,
        pendingArrangement: null,
        grid,
        past: [...state.past.slice(-49), state.grid],
        future: [],
        results: null,
        resultKind: null,
        currentFilePath: filePath,
        currentFileName: fileName,
        dirty: !clean,
        tabs:
          state.tabs.length > 0
            ? state.tabs.map((tab) =>
                tab.id === state.activeTabId ? { ...tab, grid, filePath, fileName, dirty: !clean } : tab,
              )
            : state.tabs,
      };
    }),
  markSaved: (meta) =>
    set({
      currentFilePath: meta.filePath,
      currentFileName: meta.fileName,
      dirty: false,
    }),
  setResult: (result, solvedGrid) =>
    set((state) => ({
      // Solved for an older model: show it as out of date, but never file it with the new one.
      ...(solvedGrid && modelKey(solvedGrid) !== modelKey(state.grid) ? {} : {
        results: result,
        resultKind: result.study,
        dirty: true,
      }),
      // Results live in the per-case registry, never inside the grid, so saved
      // files stay small and Git differences stay readable.
      overlays: result.study === "load_flow" || result.study === "short_circuit"
        ? { ...state.overlays, [result.study]: { data: result, key: modelKey(solvedGrid ?? state.grid) } }
        : state.overlays,
    })),
  select: (selectedId) =>
    set((state) => ({
      selectedId,
      faultBus: selectedId && (state.grid.buses ?? []).some((bus) => bus.id === selectedId) ? selectedId : state.faultBus,
    })),
  log: (level, text) =>
    set((state) => ({
      logs: [...state.logs.slice(-199), { time: new Date().toLocaleTimeString(), level, text }],
    })),
  undo: () =>
    set((state) => {
      const previous = state.past[state.past.length - 1];
      return previous
        ? {
            ...travel(state, previous, "undo"),
            past: state.past.slice(0, -1),
            future: [state.grid, ...state.future],
          }
        : state;
    }),
  redo: () =>
    set((state) => {
      const next = state.future[0];
      return next
        ? {
            ...travel(state, next, "redo"),
            past: [...state.past, state.grid],
            future: state.future.slice(1),
          }
        : state;
    }),
  openTab: (loaded, meta) => {
    const grid = pruneSubstations(loaded);
    tabCounter += 1;
    const id = `tab-${tabCounter}`;
    const newTab: WorkspaceTab = {
      id,
      grid,
      filePath: meta?.filePath ?? null,
      fileName: meta?.fileName ?? null,
      dirty: false,
    };
    set((state) => ({
      tabs: [...snapshot(state), newTab],
      activeTabId: id,
      grid,
      currentFilePath: newTab.filePath,
      currentFileName: newTab.fileName,
      dirty: false,
      ...freshSession(),
      selectedId: null,
      tool: null,
      pendingArrangement: null,
      revision: state.revision + 1,
    }));
    return id;
  },
  switchTab: (id) =>
    set((state) => {
      if (id === state.activeTabId) return state;
      const tabs = snapshot(state);
      const target = tabs.find((tab) => tab.id === id);
      if (!target) return state;
      return {
        tabs,
        activeTabId: target.id,
        grid: target.grid,
        currentFilePath: target.filePath,
        currentFileName: target.fileName,
        dirty: target.dirty,
        ...(target.session ?? freshSession()),
        selectedId: null,
        tool: null,
        pendingArrangement: null,
        revision: state.revision + 1,
      };
    }),
  closeTab: (id) =>
    set((state) => {
      if (state.tabs.length <= 1) return state;
      const index = state.tabs.findIndex((tab) => tab.id === id);
      if (index < 0) return state;
      const wasActive = id === state.activeTabId;
      const tabs = (wasActive ? snapshot(state) : state.tabs).filter((tab) => tab.id !== id);
      if (!wasActive) {
        return { tabs };
      }
      const neighbour = index > 0 ? tabs[index - 1] : tabs[0];
      return {
        tabs,
        activeTabId: neighbour.id,
        grid: neighbour.grid,
        currentFilePath: neighbour.filePath,
        currentFileName: neighbour.fileName,
        dirty: neighbour.dirty,
        ...(neighbour.session ?? freshSession()),
        selectedId: null,
        tool: null,
        pendingArrangement: null,
        revision: state.revision + 1,
      };
    }),
}));

