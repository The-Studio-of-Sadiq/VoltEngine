import type { NodeChange } from "@xyflow/react";
import { create } from "zustand";
import sample from "../../../examples/factory_substation.volt.json";
import { applyFlowNodeChanges, type ElementKind, type FlowNode, type Grid } from "./model/flow";
import type { StudyResults } from "./model/voltgrid";
import { modelKey } from "./model/modelKey";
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
  electrode_configuration?: string;
  warnings?: string[];
};

/** Last answer of each study drawn on the diagram, with the model it was solved for.
 *  Unlike `results`, it survives an edit so it can be shown as out of date. */
export type Overlays = {
  load_flow?: { data: StudyResults; key: string };
  short_circuit?: { data: StudyResults; key: string };
  arc_flash?: { data: ArcRow[]; key: string };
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
type Session = Pick<EditorState, "doc" | "past" | "future" | "overlays" | "faultBus" | "results" | "resultKind">;

let tabCounter = 1;
let docCounter = 1;
/** Which document a grid in the undo history belongs to, and the file of each document
 *  that was left. Undoing an "Open" must also bring back the file name, or the next
 *  Save would write one network over the file of another. */
const documentOf = new WeakMap<Grid, number>();
const filesOf = new Map<number, { filePath: string | null; fileName: string | null }>();

const freshSession = (): Session => ({ doc: (docCounter += 1), past: [], future: [], overlays: {}, faultBus: null, results: null, resultKind: null });

/** An ordinary edit. Results stay when nothing a solver reads has changed. */
function edited(state: EditorState, next: Grid): Partial<EditorState> {
  documentOf.set(state.grid, state.doc);
  const same = modelKey(next) === modelKey(state.grid);
  return {
    grid: { ...next, results: same ? state.grid.results : {} },
    past: [...state.past.slice(-49), state.grid],
    future: [],
    ...(same ? {} : { results: null, resultKind: null }),
    dirty: true,
  };
}

/** Undo or redo to `target`, crossing into another document if that is where it came from. */
function travel(state: EditorState, target: Grid): Partial<EditorState> {
  documentOf.set(state.grid, state.doc);
  const doc = documentOf.get(target) ?? state.doc;
  const base = { grid: target, results: null, resultKind: null, dirty: true };
  if (doc === state.doc) return base;
  filesOf.set(state.doc, { filePath: state.currentFilePath, fileName: state.currentFileName });
  const file = filesOf.get(doc);
  return { ...base, doc, overlays: {}, faultBus: null, revision: state.revision + 1, currentFilePath: file?.filePath ?? null, currentFileName: file?.fileName ?? null };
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
  overlays: Overlays;
  /** Busbar the fault is drawn at in the short-circuit view. */
  faultBus: string | null;
  /** Goes up whenever a different drawing is loaded, so the canvas can fit it. */
  revision: number;
  /** Which document is on screen; an answer for another document must be dropped. */
  doc: number;
  setArcFlash: (rows: ArcRow[], solvedGrid?: Grid) => void;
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
          session: { doc: state.doc, past: state.past, future: state.future, overlays: state.overlays, faultBus: state.faultBus, results: state.results, resultKind: state.resultKind },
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
  setMode: (mode) => set({ mode, tool: null }),
  tool: null,
  setTool: (tool) => set({ tool }),
  overlays: {},
  faultBus: null,
  revision: 0,
  doc: 1,
  setArcFlash: (rows, solvedGrid) =>
    set((state) => ({ overlays: { ...state.overlays, arc_flash: { data: rows, key: modelKey(solvedGrid ?? state.grid) } } })),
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
      const next = applyFlowNodeChanges(state.grid, changes);
      if (next === state.grid) return state;
      return edited(state, next);
    }),
  replaceGrid: (grid, meta) =>
    set((state) => {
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
        revision: state.revision + 1,
        tool: null,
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
            ...travel(state, previous),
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
            ...travel(state, next),
            past: [...state.past, state.grid],
            future: state.future.slice(1),
          }
        : state;
    }),
  openTab: (grid, meta) => {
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
        revision: state.revision + 1,
      };
    }),
}));

