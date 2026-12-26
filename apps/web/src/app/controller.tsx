import { flushSync } from "react-dom";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  addAnnotation,
  deleteElement,
  nextId,
  setAnnotationText,
  type ElementKind,
  type Grid,
} from "../model/flow";
import {
  addDiagramAnnotation,
  addArrangement,
  addToDiagram,
  applyDiagramElkLayout,
  diagramView,
  isOnDiagram,
  nextDiagramNoteId,
  removeFromDiagram,
  rotateOnDiagram,
  setDiagramAnnotationText,
} from "../model/diagrams";
import {
  blockOfElement,
  clearOverviewLayout,
  createSubstation,
  isUngroupedBlockId,
  openSubstation,
  overviewGeometry,
  overviewGrid,
  removeSubstation,
  setSubstationBuses,
} from "../model/substations";
import { type ArrangementOptions, sortBusIdsBarFirst } from "../model/busbarTemplates";
import { elkLayoutPositions, withLayout } from "../model/elkLayout";
import type {
  CoordinationPair,
  Relay,
  StudyResults,
} from "../model/voltgrid";
import {
  FALLBACK_PACKS,
  mergePackInfos,
  projectFolderOf,
  type PackInfo,
} from "../model/packs";
import {
  checkoutGitBranch,
  createGitBranch,
  deleteProjectScenario,
  copyProjectCase,
  deleteProjectCase,
  fetchGitBranches,
  fetchGitDiff,
  fetchProjectCases,
  fetchProjectSummary,
  initProject,
  installPack,
  loadProjectCase,
  loadProjectScenario,
  projectDirOf,
  renameProjectCase,
  rollbackPack,
  saveProjectCase,
  saveProjectScenario,
  scenarioSlug,
  searchProject,
  setActiveScenario,
  type CaseEntry,
  type GitBranches,
  type GitDiff,
  type ProjectSearchMatch,
  type ProjectSearchResult,
  type ProjectSummary,
  type StudyCase,
} from "../model/project";
import {
  caseResultFreshness,
  compareCases,
  makeCaseResult,
  storeCaseResult,
  type CaseResult,
} from "../model/caseResults";
import { withResults } from "../model/withResults";
import { type McpToolAction } from "../model/tools";
import {
  type TccReport,
} from "../model/tcc";
import { applyCableProposal, type CableSizingReport } from "../model/cable";
import { buildSldSvg, svgToPngBlob } from "../model/sldExport";
import {
  ansiDutyRows,
  buildStudyRequest,
  extractTable,
  isAnsiScResults,
  lfOptionsBody,
  scOptionsBody,
  LINE_CONSTANT_PRESETS,
  loadDynScenarios,
  parseAndesRuntimeStatus,
  saveDynScenarios,
  STUDY_ACTIONS,
  summarizeAnalysis,
  type AndesRuntimeStatus,
  type DynScenario,
  type FaultCase,
  type FaultType,
  type LineConstantsForm,
  type LoadFlowAlgorithm,
  type StudyActionId,
  type StudyOptions,
} from "../model/studies";
import { useLang } from "../model/i18n";
import {
  formatWindowTitle,
  getApiBase,
  ensureDesktopApiToken,
  getSidecarError,
  isTauri,
  onSidecarTerminated,
  onWindowMaximized,
  openGridFile,
  saveGridFile,
  setWindowTitle,
} from "../platform";
import { checkPair, circuitsAtBusGroup, coordinationKey, gradeRelays, NO_CURRENTS, relaysFromBreakers, type TccCurrents } from "../model/coordination";
import { arcFlashKey, modelKey } from "../model/modelKey";
import { placeElement, spotForBus, spotOnBus, transformerSpot, type Placement } from "../model/place";
import { useEditor, type ArcRow, type Mode } from "../store";

/** Ribbon on screen. "home", "standards" and the like only change the ribbon, not the view. */
export type NavId = "home" | "sld" | "studies" | "sc" | "standards" | "annotations" | "reports" | "benchmarks";
/** Full-page views from the tabs over the drawing. */
export type PageId = "overview" | "lf" | "sc" | "bom" | "data" | "cases" | "log";
/** Example network shipped with the app itself. */
export const INDUSTRIAL_PLANT = "industrial plant";
/** Studies a saved case can run by itself, by the name stored in the case. */
const CASE_STUDIES: Record<string, "load-flow" | "short-circuit" | undefined> = { load_flow: "load-flow", short_circuit: "short-circuit" };
const pageMode = (page: PageId): Mode => (page === "lf" || page === "sc" ? page : "build");
export type DrawerId = "project" | "packs" | "outputs" | "ai" | "script" | "mcp";
import {
  type AnalysisResult,
  type AutofixSuggestion,
  downloadBlob,
  downloadTextFile,
  elementName,
  errorDetail,
  type GitStatus,
  palette,
  records,
  specsFor,
} from "./helpers";

export function useController() {
  const { lang, t, setLang } = useLang();
  const grid = useEditor((state) => state.grid);
  const results = useEditor((state) => state.results);
  const resultKind = useEditor((state) => state.resultKind);
  const selectedId = useEditor((state) => state.selectedId);
  const logs = useEditor((state) => state.logs);
  const updateGrid = useEditor((state) => state.updateGrid);
  const replaceGrid = useEditor((state) => state.replaceGrid);
  const markSaved = useEditor((state) => state.markSaved);
  const currentFilePath = useEditor((state) => state.currentFilePath);
  const currentFileName = useEditor((state) => state.currentFileName);
  const dirty = useEditor((state) => state.dirty);
  const setResult = useEditor((state) => state.setResult);
  const select = useEditor((state) => state.select);
  const log = useEditor((state) => state.log);
  const undo = useEditor((state) => state.undo);
  const redo = useEditor((state) => state.redo);
  const theme = useEditor((state) => state.theme);
  const setTheme = useEditor((state) => state.setTheme);
  const symbolStyle = useEditor((state) => state.symbolStyle);
  const setSymbolStyle = useEditor((state) => state.setSymbolStyle);
  const tabs = useEditor((state) => state.tabs);
  const activeTabId = useEditor((state) => state.activeTabId);
  const activeDiagram = useEditor((state) => state.activeDiagram);
  const setActiveDiagram = useEditor((state) => state.setActiveDiagram);
  const overview = useEditor((state) => state.overview);
  const openOverview = useEditor((state) => state.openOverview);
  const openTab = useEditor((state) => state.openTab);
  const switchTab = useEditor((state) => state.switchTab);
  const closeTab = useEditor((state) => state.closeTab);
  const [apiBase, setApiBase] = useState<string | null>(null);
  const [solverStatus, setSolverStatus] = useState<"starting" | "warming" | "ready" | "offline">("starting");
  const [busy, setBusy] = useState(false);
  const [activeTab, setActiveTab] = useState<"Results" | "Problems" | "Log">("Results");
  const [commandOpen, setCommandOpen] = useState(false);
  const [editor, setEditor] = useState<{ kind: ElementKind; id: string } | null>(null);
  const openEditor = useCallback((kind: ElementKind, id: string) => setEditor({ kind, id }), []);
  const closeEditor = useCallback(() => setEditor(null), []);
  const [packInfos, setPackInfos] = useState<PackInfo[]>(FALLBACK_PACKS);
  const [packsFromSolver, setPacksFromSolver] = useState(false);
  const [gitStatus, setGitStatus] = useState<GitStatus | null>(null);
  const [gitBusy, setGitBusy] = useState(false);
  const [gitBranches, setGitBranches] = useState<GitBranches | null>(null);
  const [gitDiff, setGitDiff] = useState<GitDiff | null>(null);
  const [newBranchName, setNewBranchName] = useState("");
  const [selectedGitBranch, setSelectedGitBranch] = useState("");
  const [projectQuery, setProjectQuery] = useState("");
  const [projectSearch, setProjectSearch] = useState<ProjectSearchResult | null>(null);
  const [projectSummary, setProjectSummary] = useState<ProjectSummary | null>(null);
  const [projectBusy, setProjectBusy] = useState(false);
  const [cases, setCases] = useState<CaseEntry[]>([]);
  const [casesBusy, setCasesBusy] = useState(false);
  const [sessionOnly, setSessionOnly] = useState(false);
  const [sessionCaseGrids, setSessionCaseGrids] = useState<Record<string, Grid>>({});
  const [caseResults, setCaseResults] = useState<Record<string, CaseResult>>({});
  const [currentCaseId, setCurrentCaseId] = useState<string | null>(null);
  const [runAllProgress, setRunAllProgress] = useState<{ done: number; total: number; current: string | null; error: string | null }>({ done: 0, total: 0, current: null, error: null });
  const [newScenarioName, setNewScenarioName] = useState("");
  const [packSource, setPackSource] = useState("");
  const [packForce, setPackForce] = useState(false);
  const [faultType, setFaultType] = useState<FaultType>("3ph");
  const [faultCase, setFaultCase] = useState<FaultCase>("max");
  /** Study options: load-flow algorithm/enforce Q limits, SC contact parting/thermal time. */
  const [lfAlgorithm, setLfAlgorithm] = useState<LoadFlowAlgorithm>("nr");
  const [lfEnforceQlims, setLfEnforceQlims] = useState(false);
  const [scContactPartingCycles, setScContactPartingCycles] = useState(3);
  const [scThermalTimeS, setScThermalTimeS] = useState(1);
  /** Fault level and exposure limit the arc flash result on screen was solved with. */
  const [arcCase, setArcCase] = useState<FaultCase>("max");
  const [arcMaxExposureS, setArcMaxExposureS] = useState<number | null>(null);
  const [arcExposure, setArcExposure] = useState<number | null>(null);
  const [targetBusId, setTargetBusId] = useState("");
  const [motorKva, setMotorKva] = useState("100");
  const [lineConstants, setLineConstants] = useState<LineConstantsForm>(LINE_CONSTANT_PRESETS.overhead);
  const [bomCurrency, setBomCurrency] = useState("");
  const [ratePackDir, setRatePackDir] = useState("");
  const [rateItemId, setRateItemId] = useState("");
  const [rateMaterialCost, setRateMaterialCost] = useState("");
  const [rateInstallationCost, setRateInstallationCost] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  /** Model the analysis was solved for; when it differs from the drawing the result is out of date. */
  const [analysisKey, setAnalysisKey] = useState("");
  const doc = useEditor((state) => state.doc);
  const ticket = useRef(0);
  /** Start a run. Only the newest run may write, and only into the document it was started for. */
  const beginRun = useCallback(() => {
    const mine = (ticket.current += 1);
    const home = useEditor.getState().doc;
    return { latest: () => ticket.current === mine, wanted: () => ticket.current === mine && useEditor.getState().doc === home };
  }, []);
  const [catalogQuery, setCatalogQuery] = useState("");
  const [catalogKind, setCatalogKind] = useState("");
  const [catalogHits, setCatalogHits] = useState<Record<string, unknown>[]>([]);
  const [libraryPath, setLibraryPath] = useState("");
  const [scriptCode, setScriptCode] = useState("lf = run_load_flow(grid)\nprint('converged:', lf['converged'])");
  const [scriptOutput, setScriptOutput] = useState("");
  const [llmBaseUrl, setLlmBaseUrl] = useState("");
  const [llmModel, setLlmModel] = useState("");
  const [llmApiKey, setLlmApiKey] = useState("");
  const [chatDraft, setChatDraft] = useState("");
  const [chatLog, setChatLog] = useState<string[]>([]);
  const [pendingGrid, setPendingGrid] = useState<Grid | null>(null);
  const [libraryKind, setLibraryKind] = useState("cables");
  const [tccBusy, setTccBusy] = useState(false);
  const [relayBus, setRelayBus] = useState("");
  const [relayElement, setRelayElement] = useState<string | undefined>(undefined);
  const [relayPickup, setRelayPickup] = useState("200");
  const [relayCt, setRelayCt] = useState("400");
  const [relayCurve, setRelayCurve] = useState("iec_standard_inverse");
  const [relayTms, setRelayTms] = useState("0.5");
  const [pairUpstream, setPairUpstream] = useState("");
  const [pairDownstream, setPairDownstream] = useState("");
  const [pairCti, setPairCti] = useState("0.3");
  const mode = useEditor((state) => state.mode);
  const setMode = useEditor((state) => state.setMode);
  const overlays = useEditor((state) => state.overlays);
  const setArcFlash = useEditor((state) => state.setArcFlash);
  /** Study picked in "All studies". */
  const [studyId, setStudyId] = useState<StudyActionId>("run_contingency");
  /** Tool panel open over the right side: project files, packs, reports and so on. */
  const [drawer, setDrawer] = useState<DrawerId | null>(null);
  const [nav, setNav] = useState<NavId>("sld");
  const [openPage, setOpenPage] = useState<PageId | null>(null);
  // A study started from another page is shown on the drawing.
  const page = openPage && pageMode(openPage) === mode ? openPage : null;
  const [panning, setPanning] = useState(false);
  /** Why the last run failed, shown where its results would be. */
  const [runError, setRunError] = useState<string | null>(null);
  /** Fault currents the coordination check used, and the model they belong to. */
  const [tccCurrents, setTccCurrents] = useState<TccCurrents>(NO_CURRENTS);
  const tccTried = useRef("");
  /** One-line message about something that could not be done. */
  const [notice, setNotice] = useState<string | null>(null);
  const [arrangementOpen, setArrangementOpen] = useState(false);
  const [andesStatus, setAndesStatus] = useState<AndesRuntimeStatus | null>(null);
  const [dynScenarios, setDynScenarios] = useState<DynScenario[]>(() => loadDynScenarios());
  const [activeDynScenario, setActiveDynScenario] = useState<string>("");
  const [dynScenarioName, setDynScenarioName] = useState("");
  const [autofixSuggestions, setAutofixSuggestions] = useState<AutofixSuggestion[]>([]);
  const [andesBusy, setAndesBusy] = useState(false);
  const [windowMaximized, setWindowMaximized] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const rawInput = useRef<HTMLInputElement>(null);
  const cgmesInput = useRef<HTMLInputElement>(null);
  const dxfInput = useRef<HTMLInputElement>(null);
  const compareInput = useRef<HTMLInputElement>(null);
  const terminatedRef = useRef(false);

  const overviewOnScreen = overview && !page && mode !== "all" && mode !== "tcc";
  const selectedSubstation = useMemo(
    () => (overviewOnScreen && selectedId ? (grid.substations ?? []).find((s) => s.id === selectedId) ?? null : null),
    [grid.substations, overviewOnScreen, selectedId],
  );
  const selectedUngrouped = useMemo(() => {
    if (!overviewOnScreen || !selectedId || !isUngroupedBlockId(selectedId)) return null;
    return overviewGrid(grid).blocks.get(selectedId) ?? null;
  }, [grid, overviewOnScreen, selectedId]);
  const selected = useMemo(() => {
    if (!selectedId || selectedSubstation || selectedUngrouped) return null;
    for (const kind of palette.map((item) => item.kind)) {
      const element = records(grid, kind).find((item) => item.id === selectedId);
      if (element) return { kind, element };
    }
    return null;
  }, [grid, selectedId, selectedSubstation, selectedUngrouped]);
  const properties = selected ? specsFor(selected.kind, selected.element) : [];
  const busChoices = useMemo(() => sortBusIdsBarFirst(grid.buses), [grid.buses]);
  const diagramOnScreen = !page && !overview && mode !== "all" && mode !== "tcc" ? activeDiagram : null;
  const diagramOnScreenObj = diagramOnScreen ? (grid.diagrams ?? []).find((item) => item.id === diagramOnScreen) ?? null : null;
  const selectedAnnotation = !overviewOnScreen && selectedId
    ? ((diagramOnScreenObj ? diagramOnScreenObj.annotations : grid.annotations) ?? []).find((item) => item.id === selectedId) ?? null
    : null;
  const selectedOnDiagram = Boolean(
    selectedAnnotation || (selected && (!diagramOnScreen || isOnDiagram(grid, diagramOnScreen, selected.element.id))),
  );
  const elapsed = overlays.load_flow?.data.elapsed_ms;
  const elapsedLabel = elapsed == null ? "—" : elapsed < 1000 ? `${Math.round(elapsed)} ms` : `${(elapsed / 1000).toFixed(2)} s`;

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    let cancelled = false;
    let unlisten: (() => void) | null = null;
    void onWindowMaximized((maximized) => {
      if (!cancelled) setWindowMaximized(maximized);
    }).then((unsub) => {
      if (cancelled) unsub();
      else unlisten = unsub;
    });
    return () => {
      cancelled = true;
      unlisten?.();
    };
  }, []);

  const addNote = useCallback(() => {
    if (overview) {
      if (page || mode === "all" || mode === "tcc") {
        setMode("build");
        setOpenPage(null);
      }
      setNotice("Open a substation or the whole network to add equipment.");
      return;
    }
    const id = nextDiagramNoteId(grid);
    updateGrid((model) =>
      diagramOnScreen ? addDiagramAnnotation(model, diagramOnScreen, undefined, "New note", id) : addAnnotation(model, undefined, "New note", id),
    );
    setMode("build");
    select(id);
    log("info", `Annotation ${id} added — double-click it on the drawing to edit.`);
  }, [diagramOnScreen, grid, log, mode, overview, page, select, setMode, updateGrid]);

  const updateNoteText = useCallback((noteId: string, text: string) => {
    updateGrid((model) =>
      diagramOnScreen ? setDiagramAnnotationText(model, diagramOnScreen, noteId, text) : setAnnotationText(model, noteId, text),
    );
  }, [diagramOnScreen, updateGrid]);

  const resolveApiBase = useCallback(async () => {
    if (apiBase) return apiBase;
    await ensureDesktopApiToken();
    const resolved = await getApiBase();
    setApiBase(resolved);
    (window as any).__voltengineApiBase = resolved;
    return resolved;
  }, [apiBase]);

  const handleOpenedFile = useCallback(async (browserFile?: File) => {
    try {
      const opened = await openGridFile(browserFile);
      if (!opened) return;
      replaceGrid(await withLayout(opened.grid), { filePath: opened.filePath, fileName: opened.fileName, clean: true });
      select(null);
      log("success", `${opened.fileName} opened.`);
    } catch (error) {
      log("error", `Could not open file: ${error instanceof Error ? error.message : String(error)}`);
    }
  }, [log, replaceGrid, select]);

  const triggerOpen = useCallback(() => {
    if (isTauri()) {
      void handleOpenedFile();
    } else {
      fileInput.current?.click();
    }
  }, [handleOpenedFile]);

  const save = useCallback(async (saveAs = false) => {
    const { doc: home, grid, currentFilePath } = useEditor.getState();
    try {
      const saved = await saveGridFile(grid, saveAs ? null : currentFilePath);
      if (!saved) return;
      const now = useEditor.getState();
      if (now.doc === home) {
        markSaved(saved);
        // Something was edited while the file was being written.
        if (now.grid !== grid) useEditor.setState({ dirty: true });
      }
      log("success", `${saved.fileName} saved.`);
    } catch (error) {
      log("error", `Could not save file: ${error instanceof Error ? error.message : String(error)}`);
    }
  }, [log, markSaved]);

  /** Keep a solved result in the per-case registry, keyed on network+study+options+pack. */
  const recordCaseResult = useCallback((caseId: string, caseName: string | null, study: string, options: StudyOptions, solvedGrid: Grid, result: StudyResults, arc?: ArcRow[]) => {
    const packId = solvedGrid.standards_pack?.id ?? null;
    const packVersion = solvedGrid.standards_pack?.version ?? "1.0.0";
    setCaseResults((prev) => storeCaseResult(prev, makeCaseResult(caseId, caseName, study, options, packId, packVersion, solvedGrid, result, null, arc)));
  }, []);

  /** Ask the engine for one study. Changes nothing on screen, and throws when the engine refuses. */
  const solveStudy = useCallback(async (study: "load-flow" | "short-circuit", effective: StudyOptions, runGrid: Grid): Promise<StudyResults> => {
    const base = await resolveApiBase();
    const body: Record<string, unknown> = { grid: runGrid, pack_id: runGrid.standards_pack?.id ?? FALLBACK_PACKS[0].id };
    if (study === "load-flow") body.options = lfOptionsBody(effective);
    else Object.assign(body, { fault: effective.fault, case: effective.faultCase }, scOptionsBody(effective));
    const response = await fetch(`${base}/studies/${study}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error(errorDetail(await response.json().catch(() => null), `The solver answered HTTP ${response.status}`));
    return await response.json() as StudyResults;
  }, [resolveApiBase]);
  /** The options behind each result on screen, so a case never stores an answer to other options. */
  const solvedWith = useRef<Partial<Record<"load_flow" | "short_circuit", { data: StudyResults; options: StudyOptions }>>>({});

  const runStudy = useCallback(async (study: "load-flow" | "short-circuit", options?: Partial<StudyOptions>, gridOverride?: Grid, caseId?: string, caseName?: string | null) => {
    const run = beginRun();
    setBusy(true);
    setRunError(null);
    setMode(study === "load-flow" ? "lf" : "sc");
    setActiveTab("Results");
    log("info", `${study === "load-flow" ? "Load flow" : "Short circuit"} started.`);
    try {
      const runGrid = gridOverride ?? grid;
      const effective: StudyOptions = {
        fault: options?.fault ?? faultType,
        faultCase: options?.faultCase ?? faultCase,
        algorithm: options?.algorithm ?? lfAlgorithm,
        enforceQlims: options?.enforceQlims ?? lfEnforceQlims,
        contactPartingCycles: options?.contactPartingCycles ?? scContactPartingCycles,
        thermalTimeS: options?.thermalTimeS ?? scThermalTimeS,
      };
      const result = await solveStudy(study, effective, runGrid);
      setSolverStatus("ready");
      if (!run.wanted()) return;
      setResult(result, runGrid);
      solvedWith.current[study === "load-flow" ? "load_flow" : "short_circuit"] = { data: result, options: effective };
      if (caseId) {
        recordCaseResult(caseId, caseName ?? null, study === "load-flow" ? "load_flow" : "short_circuit", effective, runGrid, result);
      }
      log(result.converged ? "success" : "error", result.messages?.join(" ") || `${study} finished${result.converged ? "" : " without convergence"}.`);
    } catch (error) {
      const reason = error instanceof Error ? error.message : String(error);
      // fetch throws a TypeError only when the solver cannot be reached at all.
      if (error instanceof TypeError) setSolverStatus("offline");
      if (!run.wanted()) return;
      setRunError(error instanceof TypeError ? "The solver is not answering. Restart the app, then run again." : reason);
      log("error", `${study === "load-flow" ? "Load flow" : "Short circuit"} failed: ${reason}`);
    } finally {
      if (run.latest()) setBusy(false);
    }
  }, [beginRun, faultCase, faultType, grid, lfAlgorithm, lfEnforceQlims, log, recordCaseResult, scContactPartingCycles, scThermalTimeS, setMode, setResult, solveStudy]);

  const refreshPacks = useCallback(async () => {
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/packs`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setPackInfos(mergePackInfos(await response.json()));
      setPacksFromSolver(true);
    } catch {
      setPackInfos(FALLBACK_PACKS);
      setPacksFromSolver(false);
    }
  }, [resolveApiBase]);

  useEffect(() => {
    if (solverStatus === "ready") void refreshPacks();
  }, [solverStatus, refreshPacks]);

  const refreshAndesStatus = useCallback(async () => {
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/studies/dynamics-andes/status`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setAndesStatus(parseAndesRuntimeStatus(await response.json()));
    } catch {
      setAndesStatus(null);
    }
  }, [resolveApiBase]);

  useEffect(() => {
    if (solverStatus === "ready") void refreshAndesStatus();
  }, [solverStatus, refreshAndesStatus]);

  useEffect(() => {
    if (andesStatus?.install.state !== "running") return;
    const timer = window.setInterval(() => void refreshAndesStatus(), 3000);
    return () => window.clearInterval(timer);
  }, [andesStatus?.install.state, refreshAndesStatus]);

  const installAndesRuntime = useCallback(async () => {
    setAndesBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/studies/dynamics-andes/install`, { method: "POST" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      log("info", "ANDES runtime install started (downloads from PyPI) — polling status.");
      await refreshAndesStatus();
    } catch (error) {
      log("error", `ANDES install could not start: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setAndesBusy(false);
    }
  }, [log, refreshAndesStatus, resolveApiBase]);

  const removeAndesRuntime = useCallback(async () => {
    setAndesBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/studies/dynamics-andes/remove`, { method: "POST" });
      const body = (await response.json().catch(() => ({}))) as { message?: string; detail?: string };
      if (!response.ok) throw new Error(body.detail ?? `HTTP ${response.status}`);
      log("info", body.message ?? "ANDES runtime removed.");
      await refreshAndesStatus();
    } catch (error) {
      log("error", `ANDES runtime remove failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setAndesBusy(false);
    }
  }, [log, refreshAndesStatus, resolveApiBase]);

  const applyPack = useCallback((pack: PackInfo) => {
    updateGrid((model) => ({
      ...model,
      standards_pack: { id: pack.id, version: pack.version ?? "1.0.0" },
      frequency_hz: (pack.frequency_hz as 50 | 60 | undefined) ?? model.frequency_hz,
    }));
    log("info", `Standards pack: ${pack.id}${pack.version ? ` v${pack.version}` : ""}.`);
  }, [log, updateGrid]);

  const projectFolder = useMemo(() => projectFolderOf(currentFilePath), [currentFilePath]);

  const refreshGitBranches = useCallback(async () => {
    if (!projectFolder) {
      setGitBranches(null);
      return;
    }
    try {
      const base = await resolveApiBase();
      const branches = await fetchGitBranches(base, projectFolder);
      setGitBranches(branches);
      setSelectedGitBranch(branches.current || branches.branches[0]?.name || "");
    } catch {
      setGitBranches(null);
    }
  }, [projectFolder, resolveApiBase]);

  const refreshGitStatus = useCallback(async () => {
    if (!projectFolder) {
      setGitStatus(null);
      setGitBranches(null);
      return;
    }
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/project/git-status?folder=${encodeURIComponent(projectFolder)}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setGitStatus(await response.json() as GitStatus);
    } catch {
      setGitStatus(null);
    }
    await refreshGitBranches();
  }, [projectFolder, refreshGitBranches, resolveApiBase]);

  useEffect(() => {
    void refreshGitStatus();
  }, [refreshGitStatus]);

  const gitInit = useCallback(async () => {
    if (!projectFolder) return;
    setGitBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/project/git-init`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ folder: projectFolder }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail ?? `HTTP ${response.status}`);
      setGitStatus(payload as GitStatus);
      log("success", `Git versioning initialised in ${projectFolder}.`);
      void refreshGitBranches();
    } catch (error) {
      log("error", `Git init failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setGitBusy(false);
    }
  }, [log, projectFolder, refreshGitBranches, resolveApiBase]);

  const gitCommit = useCallback(async () => {
    if (!projectFolder) return;
    setGitBusy(true);
    try {
      if (dirty) await save(false);
      const base = await resolveApiBase();
      const response = await fetch(`${base}/project/git-commit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ folder: projectFolder, message: `VoltEngine snapshot — ${grid.name || grid.id}` }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail ?? `HTTP ${response.status}`);
      setGitStatus(payload as GitStatus);
      log("success", `Git snapshot committed (${String(payload.commit ?? "").slice(0, 8)}).`);
      void refreshGitBranches();
    } catch (error) {
      log("error", `Git commit failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setGitBusy(false);
    }
  }, [dirty, grid.id, grid.name, log, projectFolder, refreshGitBranches, resolveApiBase, save]);

  const gitBranchToSwitch =
    selectedGitBranch || gitBranches?.current || gitBranches?.branches?.[0]?.name || "";

  const switchGitBranch = useCallback(async () => {
    if (!projectFolder || !gitBranchToSwitch) return;
    setGitBusy(true);
    try {
      const base = await resolveApiBase();
      const result = await checkoutGitBranch(base, projectFolder, gitBranchToSwitch);
      setGitBranches(result);
      setSelectedGitBranch(result.current || result.branches[0]?.name || "");
      setGitDiff(null);
      log("success", `Switched to branch ${result.current || gitBranchToSwitch}.`);
      void refreshGitStatus();
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (message.includes("uncommitted")) {
        log("error", `${message} — commit your changes first before switching branches.`);
      } else {
        log("error", `Git branch switch failed: ${message}`);
      }
    } finally {
      setGitBusy(false);
    }
  }, [gitBranchToSwitch, log, projectFolder, refreshGitStatus, resolveApiBase]);

  const createBranch = useCallback(async () => {
    const name = newBranchName.trim();
    if (!projectFolder || !name) return;
    setGitBusy(true);
    try {
      const base = await resolveApiBase();
      const result = await createGitBranch(base, projectFolder, name);
      setGitBranches(result);
      setSelectedGitBranch(result.current || result.branches[0]?.name || "");
      setNewBranchName("");
      log("success", `Branch ${name} created.`);
      void refreshGitStatus();
    } catch (error) {
      log("error", `Git branch create failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setGitBusy(false);
    }
  }, [log, newBranchName, projectFolder, refreshGitStatus, resolveApiBase]);

  const showGitDiff = useCallback(async () => {
    if (!projectFolder) return;
    setGitBusy(true);
    try {
      const base = await resolveApiBase();
      setGitDiff(await fetchGitDiff(base, projectFolder));
    } catch (error) {
      log("error", `Git diff failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setGitBusy(false);
    }
  }, [log, projectFolder, resolveApiBase]);

  const duplicateCurrentIntoTab = useCallback(() => {
    const copy = JSON.parse(JSON.stringify(grid)) as Grid;
    openTab(copy, { filePath: currentFilePath, fileName: currentFileName });
    log("info", "Duplicated current grid into a new workspace tab.");
  }, [currentFileName, currentFilePath, grid, log, openTab]);

  const voltProjectDir = useMemo(() => projectDirOf(currentFilePath), [currentFilePath]);

  const refreshProjectSummary = useCallback(async () => {
    if (!voltProjectDir) {
      setProjectSummary(null);
      return;
    }
    try {
      const base = await resolveApiBase();
      setProjectSummary(await fetchProjectSummary(base, voltProjectDir));
    } catch {
      setProjectSummary(null);
    }
  }, [resolveApiBase, voltProjectDir]);

  useEffect(() => {
    void refreshProjectSummary();
  }, [refreshProjectSummary]);

  const createProject = useCallback(async () => {
    if (!voltProjectDir) return;
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      setProjectSummary(await initProject(base, voltProjectDir, undefined, grid.standards_pack?.id));
      log("success", `VoltEngine project initialised in ${voltProjectDir}.`);
    } catch (error) {
      log("error", `Project create failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [grid.standards_pack?.id, log, resolveApiBase, voltProjectDir]);

  const openProjectScenario = useCallback(async (scenarioId: string) => {
    if (!voltProjectDir) return;
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      const loaded = await loadProjectScenario(base, voltProjectDir, scenarioId);
      replaceGrid(await withLayout(loaded), {
        filePath: `${voltProjectDir}/scenarios/${scenarioId}.volt.json`,
        fileName: `${scenarioId}.volt.json`,
      });
      select(null);
      log("success", `Scenario ${scenarioId} opened.`);
    } catch (error) {
      log("error", `Could not open scenario ${scenarioId}: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [log, replaceGrid, resolveApiBase, select, voltProjectDir]);

  const saveToActiveScenario = useCallback(async () => {
    const activeId = projectSummary?.active_scenario;
    if (!voltProjectDir || !activeId) return;
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      const entry = await saveProjectScenario(base, voltProjectDir, activeId, grid);
      await refreshProjectSummary();
      log("success", `Saved grid to scenario ${entry.id}.`);
    } catch (error) {
      log("error", `Saving to active scenario failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [grid, log, projectSummary?.active_scenario, refreshProjectSummary, resolveApiBase, voltProjectDir]);

  const createScenarioFromGrid = useCallback(async () => {
    if (!voltProjectDir) return;
    const name = newScenarioName.trim();
    const scenarioId = scenarioSlug(name);
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      const entry = await saveProjectScenario(base, voltProjectDir, scenarioId, grid, name || undefined);
      setNewScenarioName("");
      await refreshProjectSummary();
      log("success", `Scenario ${entry.id} saved.`);
    } catch (error) {
      log("error", `Creating scenario failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [grid, log, newScenarioName, refreshProjectSummary, resolveApiBase, voltProjectDir]);

  const activateScenario = useCallback(async (scenarioId: string) => {
    if (!voltProjectDir) return;
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      setProjectSummary(await setActiveScenario(base, voltProjectDir, scenarioId));
      log("success", `Active scenario: ${scenarioId}.`);
    } catch (error) {
      log("error", `Could not set active scenario: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [log, resolveApiBase, voltProjectDir]);

  const removeScenario = useCallback(async (scenarioId: string) => {
    if (!voltProjectDir) return;
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      setProjectSummary(await deleteProjectScenario(base, voltProjectDir, scenarioId));
      log("success", `Scenario ${scenarioId} deleted.`);
    } catch (error) {
      log("error", `Could not delete scenario ${scenarioId}: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [log, resolveApiBase, voltProjectDir]);

  const runProjectSearch = useCallback(async () => {
    const folder = voltProjectDir ?? projectFolder;
    const query = projectQuery.trim();
    if (!folder) {
      log("error", "Open a file inside a project folder to search its elements.");
      return;
    }
    if (!query) return;
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      setProjectSearch(await searchProject(base, folder, query));
    } catch (error) {
      log("error", `Project search failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [log, projectFolder, projectQuery, resolveApiBase, voltProjectDir]);

  const selectSubstationOnOverview = useCallback(
    (substationId: string) => {
      if (!(useEditor.getState().grid.substations ?? []).some((sub) => sub.id === substationId)) return;
      setOpenPage(null);
      if (mode === "all" || mode === "tcc") setMode("build");
      openOverview();
      select(substationId);
    },
    [mode, openOverview, select, setMode],
  );

  const openSearchMatch = useCallback(
    async (match: ProjectSearchMatch) => {
      if (!match.scenario_id || !voltProjectDir || match.scenario_id === projectSummary?.active_scenario) {
        if (match.list === "diagrams") {
          if ((grid.diagrams ?? []).some((diagram) => diagram.id === match.id)) {
            setOpenPage(null);
            if (mode === "all" || mode === "tcc") setMode("build");
            setActiveDiagram(match.id);
          }
        } else if (match.list === "substations") {
          selectSubstationOnOverview(match.id);
        } else {
          select(match.id);
        }
        return;
      }
      setProjectBusy(true);
      try {
        const base = await resolveApiBase();
        const loaded = await loadProjectScenario(base, voltProjectDir, match.scenario_id);
        const laidOut = await withLayout(loaded);
        openTab(laidOut, {
          filePath: `${voltProjectDir}/scenarios/${match.scenario_id}.volt.json`,
          fileName: `${match.scenario_id}.volt.json`,
        });
        if (match.list === "diagrams") {
          if ((laidOut.diagrams ?? []).some((diagram) => diagram.id === match.id)) {
            setOpenPage(null);
            if (mode === "all" || mode === "tcc") setMode("build");
            setActiveDiagram(match.id);
          }
        } else if (match.list === "substations") {
          if ((laidOut.substations ?? []).some((sub) => sub.id === match.id)) {
            setOpenPage(null);
            if (mode === "all" || mode === "tcc") setMode("build");
            openOverview();
            select(match.id);
          }
        } else {
          select(match.id);
        }
        log("success", `Scenario ${match.scenario_id} opened in a new tab.`);
      } catch (error) {
        log(
          "error",
          `Could not open scenario ${match.scenario_id}: ${error instanceof Error ? error.message : String(error)}`,
        );
      } finally {
        setProjectBusy(false);
      }
    },
    [grid.diagrams, log, mode, openOverview, openTab, projectSummary?.active_scenario, resolveApiBase, select, selectSubstationOnOverview, setActiveDiagram, setMode, voltProjectDir],
  );

  const installPackFromSource = useCallback(async () => {
    const source = packSource.trim();
    if (!source) {
      log("error", "Enter a pack source folder or .zip path first.");
      return;
    }
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      const results = await installPack(base, source, { root: voltProjectDir ?? undefined, force: packForce });
      for (const result of results) {
        log(
          "success",
          `Pack ${result.id}${result.version ? ` v${result.version}` : ""} ${result.status ?? "installed"}${result.backup ? " (previous version kept for rollback)" : ""}.`,
        );
      }
      await refreshProjectSummary();
      void refreshPacks();
    } catch (error) {
      log("error", `Pack install failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [log, packForce, packSource, refreshPacks, refreshProjectSummary, resolveApiBase, voltProjectDir]);

  const rollbackInstalledPack = useCallback(async () => {
    const rollbackId = projectSummary?.pack?.id || projectSummary?.installed_packs?.[0]?.id;
    if (!rollbackId) {
      log("error", "No installed pack to roll back.");
      return;
    }
    setProjectBusy(true);
    try {
      const base = await resolveApiBase();
      const result = await rollbackPack(base, rollbackId, voltProjectDir ?? undefined);
      log("success", `Pack ${result.id} rolled back${result.version ? ` to v${result.version}` : ""}.`);
      await refreshProjectSummary();
      void refreshPacks();
    } catch (error) {
      log("error", `Pack rollback failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setProjectBusy(false);
    }
  }, [log, projectSummary, refreshPacks, refreshProjectSummary, resolveApiBase, voltProjectDir]);

  const generateBom = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/bom`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid, pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id, ...(bomCurrency ? { currency: bomCurrency } : {}) }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail ?? `HTTP ${response.status}`);
      const totals = payload.totals ?? {};
      downloadTextFile(`voltengine-bom${bomCurrency ? `-${bomCurrency.toLowerCase()}` : ""}.json`, JSON.stringify(payload, null, 2), "application/json");
      log("success", `BOM: ${(payload.items ?? []).length} items · ${payload.currency ?? ""} ${totals.grand_total ?? "—"} (material ${totals.material ?? "—"} + installation ${totals.installation ?? "—"}).`);
    } catch (error) {
      log("error", `BOM failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [bomCurrency, grid, log, resolveApiBase]);

  const exportBomFile = useCallback(async (format: "xlsx" | "csv") => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/bom/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid, pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id, ...(bomCurrency ? { currency: bomCurrency } : {}), format }),
      });
      if (!response.ok) throw new Error(errorDetail(await response.json().catch(() => ({})), `HTTP ${response.status}`));
      downloadBlob(await response.blob(), `voltengine-bom${bomCurrency ? `-${bomCurrency.toLowerCase()}` : ""}.${format}`);
      log("success", `BOM downloaded (${format.toUpperCase()}${bomCurrency ? `, ${bomCurrency}` : ", pack default currency"}).`);
    } catch (error) {
      log("error", `BOM ${format.toUpperCase()} export failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [bomCurrency, grid, log, resolveApiBase]);

  const downloadArcLabels = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/checks/arc-flash/labels`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          grid,
          case: faultCase,
          edition: "2018",
          electrode_configuration: "VCB",
          clearing_from_tcc: true,
          ...(arcMaxExposureS != null && arcMaxExposureS > 0 ? { max_exposure_s: arcMaxExposureS } : {}),
        }),
      });
      if (!response.ok) throw new Error(errorDetail(await response.json().catch(() => ({})), `HTTP ${response.status}`));
      downloadBlob(await response.blob(), "voltengine-arc-flash-labels.pdf");
      log("success", "NFPA 70E arc-flash labels downloaded (PDF).");
    } catch (error) {
      log("error", `Arc-flash label export failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [arcMaxExposureS, faultCase, grid, log, resolveApiBase]);

  const diagramExportContext = useCallback(() => {
    if (!activeDiagram) {
      return { exportGrid: grid, suffix: "", empty: false, diagramName: null as string | null };
    }
    const diagram = grid.diagrams?.find((item) => item.id === activeDiagram);
    const projected = diagramView(grid, activeDiagram);
    const empty = !(projected.buses?.length) && !(projected.annotations?.length);
    const diagramName = diagram?.name || activeDiagram;
    const projectName = grid.name || grid.id;
    const safe = diagramName.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || activeDiagram;
    return {
      exportGrid: { ...projected, name: `${projectName} - ${diagramName}` },
      suffix: `-${safe}`,
      empty,
      diagramName,
    };
  }, [activeDiagram, grid]);

  const downloadSld = useCallback(async (format: "svg" | "png") => {
    try {
      const { exportGrid, suffix, empty, diagramName } = diagramExportContext();
      if (empty) {
        const message = `Diagram "${diagramName}" is empty. Add equipment before exporting.`;
        setNotice(message);
        log("error", message);
        return;
      }
      const { svg, width, height } = buildSldSvg(exportGrid, withResults(grid, overlays).results?.load_flow);
      if (format === "svg") {
        downloadTextFile(`voltengine-sld${suffix}.svg`, svg, "image/svg+xml");
      } else {
        downloadBlob(await svgToPngBlob(svg, width, height), `voltengine-sld${suffix}.png`);
      }
      log("success", `Single-line diagram downloaded (${format.toUpperCase()}${overview ? ", whole network" : ""}).`);
    } catch (error) {
      log("error", `SLD ${format.toUpperCase()} export failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }, [diagramExportContext, grid, log, overlays, overview]);

  const downloadSldPdf = useCallback(async () => {
    const { exportGrid, suffix, empty, diagramName } = diagramExportContext();
    if (empty) {
      const message = `Diagram "${diagramName}" is empty. Add equipment before exporting.`;
      setNotice(message);
      log("error", message);
      return;
    }
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const overlay = Boolean(overlays.load_flow?.data);
      const fullWithResults = withResults(grid, overlays);
      const payloadGrid = activeDiagram ? { ...exportGrid, results: fullWithResults.results } : fullWithResults;
      const response = await fetch(`${base}/sld/export-pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid: payloadGrid, theme, overlay, symbol_style: symbolStyle }),
      });
      if (!response.ok) throw new Error(errorDetail(await response.json().catch(() => ({})), `HTTP ${response.status}`));
      downloadBlob(await response.blob(), `voltengine-sld${suffix}.pdf`);
      log("success", `Single-line diagram downloaded (PDF${overview ? ", whole network" : ""}${overlay ? ", load-flow overlay" : ""}).`);
    } catch (error) {
      log("error", `SLD PDF export failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [activeDiagram, diagramExportContext, grid, log, overlays, overview, resolveApiBase, symbolStyle, theme]);

  const exportReport = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const current = caseResults[currentCaseId ?? ""] ?? null;
      // Name the case only while the network on screen is still the one it was solved for.
      const caseCtx = current && current.networkKey === modelKey(grid) ? {
        case_id: current.caseId,
        case_name: current.caseName,
        study: current.study,
        options: current.options,
        run_time_ms: current.result.elapsed_ms ?? null,
      } : {};
      const response = await fetch(`${base}/report/compliance`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid: withResults(grid, overlays), pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id, ...caseCtx }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail ?? `HTTP ${response.status}`);
      }
      downloadTextFile("compliance-report.html", await response.text(), "text/html");
      log("success", "Compliance report downloaded (compliance-report.html).");
    } catch (error) {
      log("error", `Compliance report failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [caseResults, currentCaseId, grid, log, overlays, resolveApiBase]);

  const exportReportPdf = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/report/compliance-pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid: withResults(grid, overlays), pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail ?? `HTTP ${response.status}`);
      }
      downloadBlob(await response.blob(), "compliance-report.pdf");
      log("success", "Compliance report downloaded (compliance-report.pdf).");
    } catch (error) {
      log("error", `PDF report failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, log, overlays, resolveApiBase]);

  const downloadDocx = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/report/docx`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid: withResults(grid, overlays), pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id, ...(bomCurrency ? { currency: bomCurrency } : {}) }),
      });
      if (!response.ok) throw new Error(errorDetail(await response.json().catch(() => ({})), `HTTP ${response.status}`));
      downloadBlob(await response.blob(), "voltengine-report.docx");
      log("success", "DOCX report downloaded (voltengine-report.docx).");
    } catch (error) {
      log("error", `DOCX report failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [bomCurrency, grid, log, overlays, resolveApiBase]);

  const exportRaw = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/export/raw`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid: withResults(grid, overlays) }),
      });
      if (!response.ok) throw new Error(errorDetail(await response.json().catch(() => ({})), `HTTP ${response.status}`));
      downloadTextFile("voltengine.raw", await response.text(), "text/plain");
      log("success", "PSS/E RAW downloaded (voltengine.raw).");
    } catch (error) {
      log("error", `PSS/E RAW export failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, log, overlays, resolveApiBase]);

  const exportDxf = useCallback(async () => {
    const { exportGrid, suffix, empty, diagramName } = diagramExportContext();
    if (empty) {
      const message = `Diagram "${diagramName}" is empty. Add equipment before exporting.`;
      setNotice(message);
      log("error", message);
      return;
    }
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/export/dxf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid: exportGrid }),
      });
      if (!response.ok) throw new Error(errorDetail(await response.json().catch(() => ({})), `HTTP ${response.status}`));
      downloadTextFile(`voltengine${suffix}.dxf`, await response.text(), "application/dxf");
      log("success", `SLD layout downloaded (voltengine${suffix}.dxf${overview ? ", whole network" : ""}, export only).`);
    } catch (error) {
      log("error", `DXF export failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [diagramExportContext, log, overview, resolveApiBase]);

  const updatePackRate = useCallback(async () => {
    const packDir = ratePackDir.trim();
    const itemId = rateItemId.trim();
    if (!packDir || !itemId) {
      log("error", "Pack-rate update needs a pack directory and an item id.");
      return;
    }
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const active = packInfos.find((pack) => pack.id === (grid.standards_pack?.id ?? FALLBACK_PACKS[0].id));
      const currency = bomCurrency || active?.currencies?.[0] || "USD";
      const materialCost = Number(rateMaterialCost);
      const installationCost = Number(rateInstallationCost);
      const response = await fetch(`${base}/packs/rates/update`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          pack_dir: packDir,
          currency,
          item_id: itemId,
          ...(rateMaterialCost.trim() !== "" && Number.isFinite(materialCost) ? { material_cost: materialCost } : {}),
          ...(rateInstallationCost.trim() !== "" && Number.isFinite(installationCost) ? { installation_cost: installationCost } : {}),
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const entry = (payload as { entry?: Record<string, unknown> }).entry ?? {};
      log("success", `Rate updated: ${itemId} (${currency}) · material ${String(entry.material_cost ?? "—")} · installation ${String(entry.installation_cost ?? "—")}.`);
    } catch (error) {
      log("error", `Pack-rate update failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [bomCurrency, grid.standards_pack?.id, log, packInfos, rateInstallationCost, rateItemId, rateMaterialCost, ratePackDir, resolveApiBase]);

  const runLibrary = useCallback(async (direction: "export" | "import") => {
    const packDir = ratePackDir.trim();
    const targetPath = libraryPath.trim();
    if (!packDir || !targetPath) {
      log("error", "Library export/import needs a pack directory (above) and a library file path.");
      return;
    }
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const endpoint = direction === "export" ? "/packs/library/export" : "/packs/library/import";
      const body = direction === "export"
        ? { pack_dir: packDir, out_path: targetPath, kind: libraryKind }
        : { pack_dir: packDir, in_path: targetPath, kind: libraryKind };
      const response = await fetch(`${base}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      log("success", direction === "export"
        ? `Library exported: ${String(payload.records ?? "—")} record(s) -> ${targetPath}.`
        : `Library imported into ${libraryKind}: ${String(payload.added ?? 0)} added · ${String(payload.updated ?? 0)} updated · ${String(payload.skipped ?? 0)} skipped.`);
    } catch (error) {
      log("error", `Library ${direction} failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [libraryKind, libraryPath, log, ratePackDir, resolveApiBase]);

  const runScript = useCallback(async () => {
    const startDoc = useEditor.getState().doc;
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/project/run-script`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid, code: scriptCode }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const lines = [payload.output ?? ""];
      if (payload.error) lines.push(`Error: ${payload.error}`);
      lines.push(`(${payload.steps ?? 0} script steps)`);
      setScriptOutput(lines.join("\n"));
      if (payload.ok && payload.grid) {
        if (useEditor.getState().doc !== startDoc || useEditor.getState().grid !== grid) {
          throw new Error("The model changed while the script was running. Run it again.");
        }
        updateGrid(() => payload.grid as Grid);
        log("success", "Script ran; canvas updated with the script's grid copy.");
      } else {
        log("error", `Script failed: ${payload.error ?? "unknown error"}`);
      }
    } catch (error) {
      setScriptOutput(`Request failed: ${error instanceof Error ? error.message : String(error)}`);
      log("error", `Script failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, log, resolveApiBase, scriptCode, updateGrid]);

  const llmBody = useCallback(() => ({
    base_url: llmBaseUrl.trim() || undefined,
    model: llmModel.trim() || undefined,
    api_key: llmApiKey.trim() || undefined,
  }), [llmApiKey, llmBaseUrl, llmModel]);

  const sendChat = useCallback(async () => {
    const prompt = chatDraft.trim();
    if (!prompt) return;
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/llm/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...llmBody(), messages: [{ role: "user", content: prompt }] }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      setChatLog((prev) => [...prev, `You: ${prompt}`, `Assistant: ${payload.content ?? ""}`]);
      setChatDraft("");
    } catch (error) {
      log("error", `Chat failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [chatDraft, llmBody, log, resolveApiBase]);

  const generateGridFromPrompt = useCallback(async () => {
    const prompt = chatDraft.trim();
    if (!prompt) return;
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/llm/prompt-to-grid`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...llmBody(), prompt, pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      setPendingGrid(payload.grid as Grid);
      setChatLog((prev) => [...prev, `Prompt-to-grid: converged=${payload.converged} — review below, then Apply to insert.`]);
    } catch (error) {
      log("error", `Prompt-to-grid failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [chatDraft, grid, llmBody, log, resolveApiBase]);

  const runNarrate = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/llm/narrate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...llmBody(), grid, pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      setChatLog((prev) => [...prev, `Narration (${payload.mode}): ${payload.text ?? ""}`]);
    } catch (error) {
      log("error", `Narrate failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, llmBody, log, resolveApiBase]);

  const runAutofix = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/llm/autofix`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...llmBody(), grid }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const items = (payload.suggestions ?? []) as AutofixSuggestion[];
      setAutofixSuggestions(items);
      const lines = items.length
        ? items.map((s) => `• ${s.element_id ?? "?"}: ${s.issue ?? ""} → ${typeof s.proposed_change === "string" ? s.proposed_change : JSON.stringify(s.proposed_change ?? "")}`)
        : ["No auto-fix suggestions — no issues found by the explainer."];
      setChatLog((prev) => [...prev, `Auto-fix preview (${payload.mode}, nothing applied):`, ...lines]);
    } catch (error) {
      log("error", `Auto-fix failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, llmBody, log, resolveApiBase]);

  const runRagAsk = useCallback(async () => {
    const query = chatDraft.trim();
    if (!query) return;
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const packId = grid.standards_pack?.id ?? FALLBACK_PACKS[0].id;
      const response = await fetch(`${base}/llm/rag`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, pack_id: packId }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const citations = (payload.citations ?? []) as Array<{ source?: string; record_id?: string | null; snippet?: string }>;
      const lines = citations.length
        ? citations.map((c) => `• [${c.source}${c.record_id ? `:${c.record_id}` : ""}] ${c.snippet ?? ""}`)
        : ["No matching pack passages."];
      setChatLog((prev) => [...prev, `Pack search "${query}" (${packId}):`, ...lines]);
    } catch (error) {
      log("error", `Pack search failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [chatDraft, grid, log, resolveApiBase]);

  const runDashboard = useCallback(async () => {
    setBusy(true);
    log("info", "Compliance dashboard started.");
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/report/dashboard`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid, pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const summary = summarizeAnalysis("dashboard", payload);
      setAnalysis({ title: "Compliance dashboard", action: "dashboard", payload, summary });
      setAnalysisKey(modelKey(grid));
      setMode("all");
      setActiveTab("Results");
      log(payload.overall === "fail" ? "error" : "success", summary[0] ?? "Dashboard finished.");
    } catch (error) {
      log("error", `Dashboard failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, log, resolveApiBase]);

  const searchCatalog = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/packs/catalog-search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id,
          query: catalogQuery,
          ...(catalogKind ? { kind: catalogKind } : {}),
          limit: 50,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const hits = Array.isArray(payload.hits) ? (payload.hits as Record<string, unknown>[]) : [];
      setCatalogHits(hits);
      log("success", `Catalog search: ${hits.length} hit(s) in ${String(payload.pack_id ?? "pack")}.`);
    } catch (error) {
      log("error", `Catalog search failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [catalogKind, catalogQuery, grid.standards_pack?.id, log, resolveApiBase]);

  const loadCatalogue = useCallback(async (kind: string): Promise<Record<string, unknown>[]> => {
    const base = await resolveApiBase();
    const response = await fetch(`${base}/packs/catalog-search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id,
        query: "",
        ...(kind ? { kind } : {}),
        limit: 500,
      }),
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
    return Array.isArray(payload.hits) ? (payload.hits as Record<string, unknown>[]) : [];
  }, [grid.standards_pack?.id, resolveApiBase]);

  const resolvedTargetBusId = useCallback(() => {
    if (targetBusId) return targetBusId;
    if (selected?.kind === "bus") return selected.element.id;
    // The last busbar, as before there were connection points: the first is usually the infeed.
    const all = grid.buses ?? [];
    return ([...all].reverse().find((bus) => bus.kind !== "node") ?? all[all.length - 1])?.id ?? "";
  }, [grid.buses, selected, targetBusId]);

  const saveDynScenarioFromTarget = useCallback(() => {
    const bus = resolvedTargetBusId();
    if (!bus) {
      log("error", "No target bus — add a busbar first.");
      return;
    }
    const stamp = new Date().toISOString().slice(11, 19);
    const name = dynScenarioName.trim() || `${bus} fault ${stamp}`;
    const scenario: DynScenario = {
      name,
      events: [{ type: "fault", bus, t_on: 1.0, t_off: 1.15, z: 0.05 }],
    };
    setDynScenarios((prev) => {
      const next = [...prev.filter((item) => item.name !== name), scenario];
      saveDynScenarios(next);
      return next;
    });
    setActiveDynScenario(name);
    setDynScenarioName("");
    log("success", `Dynamics scenario "${name}" saved (fault at ${bus}).`);
  }, [dynScenarioName, log, resolvedTargetBusId]);

  const deleteDynScenario = useCallback((name: string) => {
    setDynScenarios((prev) => {
      const next = prev.filter((item) => item.name !== name);
      saveDynScenarios(next);
      return next;
    });
    setActiveDynScenario((current) => (current === name ? "" : current));
  }, []);

  const updateLineConstantsField = (key: keyof LineConstantsForm, value: number | null) => {
    setLineConstants((current) => ({ ...current, [key]: value }));
  };
  const updateLineConstantsPosition = (index: number, axis: 0 | 1, value: number) => {
    setLineConstants((current) => ({
      ...current,
      positions: current.positions.map((p, i) => (i === index ? [axis === 0 ? value : p[0], axis === 1 ? value : p[1]] : p)),
    }));
  };

  const runAnalysis = useCallback(async (action: StudyActionId, options?: { faultCase?: FaultCase }) => {
    const run = beginRun();
    const label = STUDY_ACTIONS.find((item) => item.id === action)?.label ?? action;
    setBusy(true);
    setRunError(null);
    log("info", `${label} started.`);
    if (action !== "scale_loads") {
      if (action !== "arc_flash") setStudyId(action);
      setMode(action === "arc_flash" ? "arc" : "all");
      setActiveTab("Results");
    }
    try {
      const base = await resolveApiBase();
      const request = buildStudyRequest(action, withResults(grid, overlays), grid.standards_pack?.id ?? FALLBACK_PACKS[0].id, {
        fault: faultType,
        faultCase: options?.faultCase ?? faultCase,
        maxExposureS: arcMaxExposureS,
        targetBusId: resolvedTargetBusId(),
        motorKva: Number(motorKva) || 100,
        lineConstants,
        dynamicsEvents: action === "dynamics_andes" || action === "run_dynamics"
          ? dynScenarios.find((item) => item.name === activeDynScenario)?.events
          : undefined,
      });
      const response = await fetch(`${base}${request.endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request.body),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      setSolverStatus("ready");
      if (!run.wanted()) return;
      if (action === "scale_loads") {
        // Edits made while it ran would be lost, so refuse instead.
        if (useEditor.getState().grid !== grid) throw new Error("the model changed while the loads were being scaled. Run it again.");
        updateGrid(() => payload as Grid);
        log("success", "Loads scaled ×1.5 — use Undo (Ctrl Z) to revert.");
        return;
      }
      if (action === "run_dynamics") payload.events = request.body.events;
      const summary = summarizeAnalysis(action, payload);
      setAnalysis({ title: label, action, payload, summary });
      setAnalysisKey(action === "arc_flash" ? arcFlashKey(grid) : modelKey(grid));
      if (action === "arc_flash") {
        const level = options?.faultCase ?? faultCase;
        const payloadMessages = Array.isArray((payload as { messages?: unknown }).messages)
          ? (payload as { messages: unknown[] }).messages.map(String).filter(Boolean)
          : [];
        setArcFlash(((payload as { rows?: ArcRow[] }).rows ?? []), grid, payloadMessages);
        setArcCase(level);
        setArcExposure(arcMaxExposureS);
        for (const msg of payloadMessages) log("info", msg);
        log("success", summary[payloadMessages.length] ?? summary[0] ?? `${label} finished.`);
      } else {
        log("success", summary[0] ?? `${label} finished.`);
      }
    } catch (error) {
      const reason = error instanceof Error ? error.message : String(error);
      if (error instanceof TypeError) setSolverStatus("offline");
      if (!run.wanted()) return;
      setRunError(error instanceof TypeError ? "The solver is not answering. Restart the app, then run again." : reason);
      log("error", `${label} failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      if (run.latest()) setBusy(false);
    }
  }, [activeDynScenario, arcMaxExposureS, beginRun, dynScenarios, faultCase, faultType, grid, lineConstants, log, motorKva, overlays, resolveApiBase, resolvedTargetBusId, setArcFlash, setMode, updateGrid]);

  const relays = grid.relays ?? [];
  const coordinationPairs = grid.coordination_pairs ?? [];

  const addRelay = useCallback(() => {
    const bus = relayBus || busChoices[0] || "";
    if (!bus) {
      log("error", "Add a busbar before adding a relay.");
      return;
    }
    const circuits = circuitsAtBusGroup(grid, bus);
    const chosenElement = relayElement === undefined
      ? (circuits.length === 1 ? circuits[0].id : null)
      : (relayElement && circuits.some((c) => c.id === relayElement) ? relayElement : null);
    const id = nextId(grid, "relay");
    const relay: Relay = {
      id,
      name: id,
      bus,
      ...(chosenElement ? { element: chosenElement } : {}),
      ct_primary_a: Number(relayCt) || 400,
      ct_secondary_a: 5,
      curve: relayCurve,
      pickup_a: Number(relayPickup) || 200,
      tms: Number(relayTms) || 0.5,
    };
    updateGrid((model) => ({ ...model, relays: [...(model.relays ?? []), relay] }));
    log("info", `Relay ${id} added at ${bus} (pickup ${relay.pickup_a} A, TMS ${relay.tms}).`);
  }, [busChoices, grid, log, relayBus, relayCt, relayCurve, relayElement, relayPickup, relayTms, updateGrid]);

  const updateRelay = useCallback((relayId: string, patch: Partial<Relay>) => {
    updateGrid((model) => ({
      ...model,
      relays: (model.relays ?? []).map((item) => (item.id === relayId ? { ...item, ...patch } : item)),
    }));
  }, [updateGrid]);

  const removeRelay = useCallback((relayId: string) => {
    updateGrid((model) => ({
      ...model,
      relays: (model.relays ?? []).filter((item) => item.id !== relayId),
      coordination_pairs: (model.coordination_pairs ?? []).filter(
        (pair) => pair.upstream_relay !== relayId && pair.downstream_relay !== relayId,
      ),
    }));
  }, [updateGrid]);

  const addCoordinationPair = useCallback(() => {
    const upstream = pairUpstream || relays[relays.length - 1]?.id || "";
    const downstream = pairDownstream || relays[0]?.id || "";
    if (!upstream || !downstream) {
      log("error", "Add at least two relays before creating a coordination pair.");
      return;
    }
    if (upstream === downstream) {
      log("error", "Upstream and downstream relays must differ.");
      return;
    }
    const id = nextId(grid, "pair");
    const pair: CoordinationPair = {
      id,
      upstream_relay: upstream,
      downstream_relay: downstream,
      required_cti_s: Number(pairCti) || 0.3,
    };
    updateGrid((model) => ({ ...model, coordination_pairs: [...(model.coordination_pairs ?? []), pair] }));
    log("info", `Coordination pair ${id}: ${downstream} → ${upstream} (CTI ≥ ${pair.required_cti_s} s).`);
  }, [grid, log, pairCti, pairDownstream, pairUpstream, relays, updateGrid]);

  const removeCoordinationPair = useCallback((pairId: string) => {
    updateGrid((model) => ({
      ...model,
      coordination_pairs: (model.coordination_pairs ?? []).filter((item) => item.id !== pairId),
    }));
  }, [updateGrid]);

  const runTcc = useCallback(async () => {
    const home = useEditor.getState().doc;
    setTccBusy(true);
    setRunError(null);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/checks/tcc`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      if (useEditor.getState().doc !== home) return;
      const report = payload as TccReport;
      const relaysMap: Record<string, number | null> = {};
      for (const row of report.relays ?? []) {
        relaysMap[row.id] = row.relay_current_a ?? null;
      }
      const pairsMap: TccCurrents["pairs"] = {};
      for (const row of report.pairs ?? []) {
        pairsMap[row.id] = {
          upstream: row.upstream_current_a ?? null,
          downstream: row.downstream_current_a ?? null,
          messages: Array.isArray(row.messages) ? row.messages : [],
        };
      }
      const messages = Array.isArray(report.messages) ? report.messages : [];
      setTccCurrents({ key: coordinationKey(grid), relays: relaysMap, pairs: pairsMap, messages });
      for (const msg of messages) {
        if (msg) log("info", msg);
      }
      const failing = report.pairs.filter((pair) => !pair.pass).length;
      log(
        report.all_pairs_pass ? "success" : "error",
        report.pairs.length
          ? `TCC coordination ${report.all_pairs_pass ? "passes" : `fails (${failing} of ${report.pairs.length} pairs)`}.`
          : "TCC curves computed (no coordination pairs defined).",
      );
    } catch (error) {
      if (useEditor.getState().doc !== home) return;
      setRunError(error instanceof Error ? error.message : String(error));
      log("error", `Coordination failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setTccBusy(false);
    }
  }, [grid, log, resolveApiBase]);

  const applyCable = useCallback((lineId: string, report: CableSizingReport) => {
    const row = report.rows.find((item) => item.line_id === lineId);
    if (!row?.proposed_cable) return;
    const proposed = row.proposed_cable;
    updateGrid((model) => applyCableProposal(model, lineId, proposed));
    // The other proposals in this report were sized one line at a time, so they still apply.
    setAnalysisKey(modelKey(useEditor.getState().grid));
    setAnalysis((current) =>
      current ? { ...current, summary: [`Applied ${proposed.size_mm2} mm² cable to ${lineId} (${proposed.catalog_ref ?? "custom"}) — undo with Ctrl Z, then re-run Auto-size cables.`] } : current,
    );
    log("success", `Applied ${proposed.size_mm2} mm² cable (${proposed.catalog_ref ?? "custom"}) to ${lineId}.`);
  }, [log, updateGrid]);

  const exportXlsx = useCallback(async () => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const response = await fetch(`${base}/results/export-xlsx`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid, pack_id: grid.standards_pack?.id ?? FALLBACK_PACKS[0].id }),
      });
      if (!response.ok) {
        throw new Error(errorDetail(await response.json().catch(() => ({})), `HTTP ${response.status}`));
      }
      downloadBlob(await response.blob(), "voltengine-results.xlsx");
      log("success", "Results workbook downloaded (voltengine-results.xlsx).");
    } catch (error) {
      log("error", `XLSX export failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, log, resolveApiBase]);

  const importTextFile = useCallback(async (file: File, endpoint: string, label: string, useElk: boolean) => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const text = await file.text();
      const response = await fetch(`${base}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const imported = await withLayout(payload.grid as Grid, useElk);
      replaceGrid(imported, { filePath: null, fileName: file.name });
      select(null);
      const warnings = Array.isArray(payload.warnings) ? payload.warnings.length : 0;
      log("success", `Imported ${label} ${file.name}: ${(imported.buses ?? []).length} buses, ${(imported.transformers ?? []).length} transformers, ${warnings} warning(s).`);
      } catch (error) {
        log("error", `${label} import failed: ${error instanceof Error ? error.message : String(error)}`);
      } finally {
        setBusy(false);
      }
  }, [log, replaceGrid, resolveApiBase, select]);

  const importRawFile = useCallback(
    (file: File) => importTextFile(file, "/import/raw", "RAW", true),
    [importTextFile],
  );

  const autoLayout = useCallback(async () => {
    if (overviewOnScreen) {
      setBusy(true);
      try {
        updateGrid((model) => clearOverviewLayout(model));
        useEditor.setState((state) => ({ revision: state.revision + 1 }));
        log("success", "Overview layout cleared.");
      } finally {
        setBusy(false);
      }
      return;
    }
    setBusy(true);
    try {
      const target = activeDiagram ? diagramView(grid, activeDiagram) : grid;
      const positions = await elkLayoutPositions(target);
      // An ordinary edit: it can be undone, and the file and its results stay.
      updateGrid((model) => applyDiagramElkLayout(model, activeDiagram, positions));
      useEditor.setState((state) => ({ revision: state.revision + 1 }));
      log("success", "Layout tidied.");
    } catch (error) {
      log("error", `ELK layout failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [activeDiagram, grid, log, overviewOnScreen, updateGrid]);

  const compareWithFile = useCallback(async (file: File) => {
    setBusy(true);
    try {
      const base = await resolveApiBase();
      const otherGrid = JSON.parse(await file.text()) as unknown;
      const response = await fetch(`${base}/grid/compare`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grid, other_grid: otherGrid }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
      const summary = summarizeAnalysis("compare", payload);
      setAnalysis({ title: `Compare vs ${file.name}`, action: "compare", payload, summary });
      setAnalysisKey(modelKey(grid));
      setMode("all");
      setActiveTab("Results");
      log("success", summary[0] ?? "Compare finished.");
    } catch (error) {
      log("error", `Compare failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setBusy(false);
    }
  }, [grid, log, resolveApiBase]);

  const runMcpTool = useCallback(async (action: McpToolAction) => {
    log("info", `MCP tool ${action} invoked.`);
    switch (action) {
      case "list_packs": {
        await refreshPacks();
        for (const pack of packInfos) {
          log("info", `${pack.id}${pack.version ? ` v${pack.version}` : ""}${pack.sha256 ? ` #${pack.sha256.slice(0, 8)}` : ""}${pack.currencies?.length ? ` · ${pack.currencies.join("/")}` : ""}`);
        }
        break;
      }
      case "run_load_flow": void runStudy("load-flow"); break;
      case "run_short_circuit": void runStudy("short-circuit"); break;
      case "generate_bom": void generateBom(); break;
      case "export_compliance_report": void exportReport(); break;
      case "check_model":
      case "run_contingency":
      case "run_time_series":
      case "run_opf":
      case "pv_curve":
      case "qv_curve":
      case "run_dynamics":
      case "harmonic_scan":
      case "motor_starting":
      case "arc_flash":
      case "breaker_duty":
        void runAnalysis(action); break;
    }
  }, [exportReport, generateBom, log, packInfos, refreshPacks, runAnalysis, runStudy]);

  useEffect(() => {
    void setWindowTitle(formatWindowTitle(currentFileName, grid.id, dirty));
  }, [currentFileName, dirty, grid.id]);

  useEffect(() => {
    let cancelled = false;
    let unlisten: (() => void) | null = null;
    let pollTimer: number | undefined;
    let intervalTimer: number | undefined;

    const init = async () => {
      if (isTauri()) {
        const startupError = await getSidecarError();
        if (startupError && !cancelled) {
          terminatedRef.current = true;
          setSolverStatus("offline");
          log("error", startupError);
        }
        unlisten = await onSidecarTerminated((payload) => {
          if (!cancelled) {
            terminatedRef.current = true;
            setSolverStatus("offline");
            log("error", payload.message);
          }
        });
      }

      const base = await getApiBase();
      if (cancelled) return;
      setApiBase(base);

      const check = async (): Promise<{ ok: boolean; warm: boolean }> => {
        try {
          const response = await fetch(`${base}/health`);
          if (cancelled) return { ok: false, warm: false };
          if (response.ok) {
            const data = await response.json().catch(() => ({})) as { warm?: boolean };
            if (cancelled) return { ok: false, warm: false };
            const warm = data.warm !== false;
            setSolverStatus(warm ? "ready" : "warming");
            return { ok: true, warm };
          }
        } catch {
          // handled below
        }
        return { ok: false, warm: false };
      };

      const tauriMode = isTauri();
      const startedAt = Date.now();
      const pollStartup = async () => {
        if (cancelled || terminatedRef.current) return;
        const { ok, warm } = await check();
        if (cancelled || terminatedRef.current) return;
        if (ok && warm) {
          intervalTimer = window.setInterval(() => {
            void check().then(({ ok: healthy }) => {
              if (!healthy && !cancelled) setSolverStatus("offline");
            });
          }, 15000);
          return;
        }
        if ((ok || tauriMode) && Date.now() - startedAt < 60000) {
          pollTimer = window.setTimeout(() => { void pollStartup(); }, 250);
        } else {
          if (!ok) setSolverStatus("offline");
          intervalTimer = window.setInterval(() => {
            void check().then(({ ok: healthy }) => {
              if (!healthy && !cancelled) setSolverStatus("offline");
            });
          }, 15000);
        }
      };

      void pollStartup();
    };

    void init();
    return () => {
      cancelled = true;
      if (pollTimer !== undefined) window.clearTimeout(pollTimer);
      if (intervalTimer !== undefined) window.clearInterval(intervalTimer);
      if (unlisten) unlisten();
    };
  }, [log]);

  const overviewBlockedNotice = useCallback(() => {
    setNotice("Open a substation or the whole network to add equipment.");
  }, []);

  const openSubstationView = useCallback((substationId: string, selectElementId?: string) => {
    const currentGrid = useEditor.getState().grid;
    const opened = openSubstation(currentGrid, substationId);
    if (opened.grid !== currentGrid) updateGrid(() => opened.grid);
    if (opened.diagramId) {
      setOpenPage(null);
      if (mode === "all" || mode === "tcc") setMode("build");
      setActiveDiagram(opened.diagramId);
    }
    if (selectElementId !== undefined) select(selectElementId);
  }, [mode, select, setActiveDiagram, setMode, updateGrid]);

  const showInWholeNetwork = useCallback((selectElementId?: string) => {
    setOpenPage(null);
    if (mode === "all" || mode === "tcc") setMode("build");
    setActiveDiagram(null);
    if (selectElementId !== undefined) useEditor.setState({ selectedId: selectElementId });
  }, [mode, setActiveDiagram, setMode]);

  const ungroupSubstation = useCallback((substationId: string) => {
    if (isUngroupedBlockId(substationId)) {
      setNotice("This equipment is not in a substation. Nothing to ungroup.");
      return;
    }
    const currentGrid = useEditor.getState().grid;
    const sub = currentGrid.substations?.find((s) => s.id === substationId);
    if (!sub) return;
    updateGrid((model) => removeSubstation(model, substationId));
    log("info", `Substation ${sub.name} ungrouped. Its equipment is still in the network.`);
    if (useEditor.getState().selectedId === substationId) select(null);
  }, [log, select, updateGrid]);

  const addElement = useCallback((kind: ElementKind, at: Placement = {}) => {
    if (overview) {
      overviewBlockedNotice();
      return;
    }
    if (!activeDiagram) {
      const placed = placeElement(grid, kind, at);
      if ("error" in placed) {
        log("error", placed.error);
        setNotice(placed.error);
        return;
      }
      updateGrid(() => placed.grid);
      select(placed.id);
      log("info", `${palette.find((item) => item.kind === kind)?.label ?? kind} added.`);
      return;
    }

    const view = diagramView(grid, activeDiagram);
    const viewBuses = view.buses ?? [];
    if (kind !== "bus" && !viewBuses.length) {
      const message = "Add a busbar to this diagram first.";
      log("error", message);
      setNotice(message);
      return;
    }

    const bus = at.bus ?? viewBuses[0]?.id;
    const otherViewBuses = viewBuses.filter((item) => item.id !== bus).map((item) => item.id);
    let bus2 = at.bus2;
    let bus3 = at.bus3;
    if ((kind === "transformer" || kind === "line") && !bus2) {
      if (!otherViewBuses.length) {
        const message = kind === "transformer" ? "A transformer needs two busbars on this diagram." : "A cable or line needs two different busbars on this diagram.";
        log("error", message);
        setNotice(message);
        return;
      }
      bus2 = otherViewBuses[0];
    }
    if (kind === "transformer3w") {
      if (otherViewBuses.length < 2) {
        const message = "A three-winding transformer needs three busbars on this diagram.";
        log("error", message);
        setNotice(message);
        return;
      }
      bus2 = bus2 ?? otherViewBuses[0];
      bus3 = bus3 ?? otherViewBuses.find((id) => id !== bus2);
    }
    let switchElement = at.element;
    if (kind === "switch" && !switchElement) {
      const fitted = new Set((grid.switches ?? []).map((item) => `${item.bus}:${item.element}`));
      const viewSpots = [
        ...(view.lines ?? []).flatMap((item) => [item.from_bus, item.to_bus].map((end) => ({ bus: end, element: item.id }))),
        ...(view.transformers ?? []).flatMap((item) => [item.lv_bus, item.hv_bus].map((end) => ({ bus: end, element: item.id }))),
      ].filter((spot) => !fitted.has(`${spot.bus}:${spot.element}`));
      if (!viewSpots.length) {
        const message = "Add a cable or transformer to this diagram first. A breaker is fitted to one.";
        log("error", message);
        setNotice(message);
        return;
      }
      switchElement = viewSpots[0].element;
    }

    const placed = placeElement(grid, kind, { ...at, bus, bus2, bus3, element: switchElement, position: undefined });
    if ("error" in placed) {
      log("error", placed.error);
      setNotice(placed.error);
      return;
    }

    let nextGrid = placed.grid;
    if (kind !== "line" && kind !== "switch") {
      let pos = at.position;
      if (!pos) {
        if (kind === "bus") {
          pos = spotForBus(view);
        } else if (kind === "transformer" || kind === "transformer3w") {
          pos = transformerSpot(view, [bus, bus2, bus3].filter((id): id is string => !!id).slice(0, kind === "transformer" ? 2 : 3));
        } else {
          pos = spotOnBus(view, bus, undefined, kind === "external_grid");
        }
      }
      nextGrid = addToDiagram(nextGrid, activeDiagram, [placed.id], false, new Map([[placed.id, pos]]));
      if (kind === "bus") {
        const ownerSub = (nextGrid.substations ?? []).find((s) => s.diagram_id === activeDiagram);
        if (ownerSub) {
          nextGrid = setSubstationBuses(nextGrid, ownerSub.id, [...(ownerSub.buses ?? []), placed.id]);
        }
      }
    }

    updateGrid(() => nextGrid);
    select(placed.id);
    log("info", `${palette.find((item) => item.kind === kind)?.label ?? kind} added.`);
  }, [activeDiagram, grid, log, overview, overviewBlockedNotice, select, updateGrid]);

  const openArrangementDialog = useCallback(() => {
    if (overview) {
      if (mode !== "build" || page) {
        setMode("build");
        setOpenPage(null);
      }
      overviewBlockedNotice();
      return;
    }
    if (mode !== "build" || page) {
      setMode("build");
      setOpenPage(null);
    }
    setPanning(false);
    useEditor.getState().setTool(null);
    setArrangementOpen(true);
  }, [mode, overview, overviewBlockedNotice, page, setMode]);

  const placeArrangement = useCallback((options: ArrangementOptions, origin: { x: number; y: number }) => {
    if (overview) {
      overviewBlockedNotice();
      return;
    }
    let mainBusId = "";
    let finalNamePrefix = options.name;
    updateGrid((model) => {
      const built = addArrangement(model, options, origin, activeDiagram);
      mainBusId = built.mainBusId;
      finalNamePrefix = built.namePrefix;
      let next = built.grid;
      if (options.makeSubstation) {
        const ownerSub = activeDiagram
          ? (next.substations ?? []).find((s) => s.diagram_id === activeDiagram)
          : undefined;
        if (ownerSub) {
          next = setSubstationBuses(next, ownerSub.id, [...(ownerSub.buses ?? []), ...built.busIds]);
        } else {
          next = createSubstation(next, built.namePrefix, built.busIds).grid;
        }
      }
      return next;
    });
    if (mainBusId) select(mainBusId);
    useEditor.setState((state) => ({ revision: state.revision + 1 }));
    log("info", `${finalNamePrefix || "Busbar arrangement"} placed.`);
  }, [activeDiagram, log, overview, overviewBlockedNotice, select, updateGrid]);

  /** Create coordination devices from the breakers already on the drawing. */
  const relaysFromDrawing = useCallback(() => {
    const next = relaysFromBreakers(grid);
    if ((next.relays?.length ?? 0) === (grid.relays?.length ?? 0)) {
      setNotice("No breaker has a rated current yet. Set one on a breaker first, or add a device by hand.");
      return;
    }
    updateGrid(() => next);
    select(next.relays?.[next.relays.length - 1]?.id ?? null);
  }, [grid, select, updateGrid]);

  /** Raise upstream time dials until every pair keeps its margin. */
  const findSettings = useCallback(() => {
    if (tccCurrents.key !== coordinationKey(grid)) { setNotice("Fault currents are out of date. Press F5, then try again."); return; }
    const graded = gradeRelays(grid, tccCurrents.pairs);
    if (graded.grid !== grid) updateGrid(() => graded.grid);
    if (!graded.ok) {
      const checks = (graded.grid.coordination_pairs ?? []).map((pair) => checkPair(graded.grid, pair, tccCurrents.pairs));
      const ungradable = checks.some((check) => check && (!check.known || check.upstreamTime == null || check.downstreamTime == null));
      setNotice(
        ungradable
          ? "A pair has an unknown current or a relay that does not trip. A time dial cannot fix that pair."
          : "No time dial up to 3.0 gives every pair its margin. Try a different curve or pickup.",
      );
    }
  }, [grid, tccCurrents, updateGrid]);

  const runMode = useCallback((target: Mode = mode) => {
    if (busy || tccBusy) return;
    if (target === "sc") void runStudy("short-circuit");
    else if (target === "arc") void runAnalysis("arc_flash");
    else if (target === "tcc") void runTcc();
    else if (target === "all") void runAnalysis(studyId);
    else void runStudy("load-flow");
  }, [busy, mode, runAnalysis, runStudy, runTcc, studyId, tccBusy]);

  useEffect(() => {
    setNav(mode === "build" || mode === "lf" ? "sld" : mode === "sc" ? "sc" : "studies");
  }, [mode]);

  /** Open a view; a study that has never been run is run straight away. */
  const waitingMode = useRef<Mode | null>(null);
  const enterMode = useCallback((target: Mode) => {
    setMode(target);
    setOpenPage(null);
    setActiveTab("Results");
    setRunError(null);
    const solved = target === "lf"
      ? overlays.load_flow
      : target === "sc"
        ? overlays.short_circuit
        : target === "arc"
          ? (overlays.arc_flash && overlays.arc_flash.key === arcFlashKey(grid) ? overlays.arc_flash : undefined)
          : true;
    // Opened before the solver has started, or while another study runs: run once it is free.
    const free = solverStatus === "ready" && !busy && !tccBusy;
    waitingMode.current = !solved && !free ? target : null;
    if (!solved && free) runMode(target);
  }, [busy, grid, overlays, runMode, setMode, solverStatus, tccBusy]);
  const showPage = useCallback((target: PageId) => { enterMode(pageMode(target)); setOpenPage(target); }, [enterMode]);
  /** The drawing, with the results of the study on screen if there is one. */
  const showDiagram = useCallback(() => setOpenPage(null), []);
  useEffect(() => {
    const target = waitingMode.current;
    if (solverStatus !== "ready" || busy || tccBusy || !target) return;
    waitingMode.current = null;
    if (target === mode) runMode(target);
  }, [busy, mode, runMode, solverStatus, tccBusy]);

  // Nothing solved for one document may show up in another.
  useEffect(() => {
    setAnalysis(null);
    setRunError(null);
    setTccCurrents(NO_CURRENTS);
    tccTried.current = "";
    setTccBusy(false);
    setEditor(null);
  }, [doc]);

  // Coordination needs fault currents for the model on screen; fetch them once per model.
  useEffect(() => {
    if (mode !== "tcc" || tccBusy || !relays.length || solverStatus !== "ready") return;
    const cKey = coordinationKey(grid);
    if (tccCurrents.key === cKey) return;
    if (tccTried.current === cKey) return;
    tccTried.current = cKey;
    void runTcc();
  }, [grid, mode, relays, runTcc, solverStatus, tccBusy, tccCurrents]);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), 6000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const rotateSelected = useCallback(() => {
    if (overviewOnScreen) return;
    if (!selected || selected.kind === "line" || selected.kind === "switch") return;
    if (diagramOnScreen && !isOnDiagram(grid, diagramOnScreen, selected.element.id)) return;
    updateGrid((model) => rotateOnDiagram(model, diagramOnScreen, selected.element.id));
  }, [diagramOnScreen, grid, overviewOnScreen, selected, updateGrid]);

  const removeFromActiveDiagram = useCallback(() => {
    if (!diagramOnScreen || !selectedId) return;
    const diagramName = grid.diagrams?.find((item) => item.id === diagramOnScreen)?.name ?? diagramOnScreen;
    if (selectedAnnotation) {
      updateGrid((model) => removeFromDiagram(model, diagramOnScreen, selectedAnnotation.id));
      log("info", `Removed ${selectedAnnotation.id} from diagram ${diagramName}.`);
      select(null);
      return;
    }
    if (!selected) return;
    if (!isOnDiagram(grid, diagramOnScreen, selected.element.id)) {
      setNotice(`${elementName(selected.element)} is not on this diagram.`);
      return;
    }
    if (selected.kind === "line" || selected.kind === "switch") {
      setNotice("Cables, lines and breakers follow their busbars. Use Delete from network to delete this one.");
      return;
    }
    updateGrid((model) => removeFromDiagram(model, diagramOnScreen, selected.element.id));
    log("info", `Removed ${elementName(selected.element)} from diagram ${diagramName}. It is still in the network.`);
    select(null);
  }, [diagramOnScreen, grid, log, select, selected, selectedAnnotation, selectedId, updateGrid]);

  const deleteSelectedFromNetwork = useCallback(() => {
    if (!selected && !selectedAnnotation) return;
    if (selectedAnnotation && diagramOnScreen) {
      const diagramName = grid.diagrams?.find((item) => item.id === diagramOnScreen)?.name ?? diagramOnScreen;
      updateGrid((model) => removeFromDiagram(model, diagramOnScreen, selectedAnnotation.id));
      log("info", `Removed ${selectedAnnotation.id} from diagram ${diagramName}.`);
      select(null);
      return;
    }
    const targetId = selected?.element.id ?? selectedAnnotation?.id;
    if (!targetId) return;
    const otherCount = (grid.diagrams ?? []).filter((item) => item.id !== diagramOnScreen && isOnDiagram(grid, item.id, targetId)).length;
    const label = selected ? elementName(selected.element) : (selectedAnnotation?.id ?? targetId);
    updateGrid((model) => deleteElement(model, targetId));
    if (otherCount > 0) {
      log("info", `Deleted ${label} from the network. It was also on ${otherCount} ${otherCount === 1 ? "diagram" : "diagrams"}.`);
    } else {
      log("info", `Removed ${targetId}.`);
    }
    select(null);
  }, [diagramOnScreen, grid, log, select, selected, selectedAnnotation, updateGrid]);

  const removeSelected = useCallback(() => {
    if (overviewOnScreen) {
      if (selectedSubstation) {
        ungroupSubstation(selectedSubstation.id);
        return;
      }
      if (selectedUngrouped) {
        setNotice("This equipment is not in a substation. Nothing to ungroup.");
        return;
      }
      const targetId = selected?.element.id ?? selectedAnnotation?.id ?? selectedId;
      if (!targetId) return;
      if (isUngroupedBlockId(targetId) || targetId.startsWith("__")) {
        select(null);
        return;
      }
      const isNote =
        (grid.annotations ?? []).some((a) => a.id === targetId) ||
        (grid.diagrams ?? []).some((d) => (d.annotations ?? []).some((a) => a.id === targetId));
      const label = selected ? elementName(selected.element) : isNote ? "Note" : "This item";
      if ((grid.substations?.length ?? 0) === 0) {
        setNotice(`${label} is not shown on this view. Open the whole network to delete it.`);
        return;
      }
      const block = blockOfElement(grid, targetId);
      if (block) {
        if (block.ungrouped) {
          setNotice(`${label} is not shown on this view. Open the whole network to delete it.`);
        } else {
          setNotice(`${label} is inside ${block.name}. Open ${block.name} to delete it.`);
        }
        return;
      }
      const { grid: shown } = overviewGrid(grid);
      const drawnOnOverview =
        (shown.lines ?? []).some((l) => l.id === targetId) ||
        (shown.transformers ?? []).some((t) => t.id === targetId) ||
        (shown.transformers3w ?? []).some((t) => t.id === targetId) ||
        overviewGeometry(grid).wires.some(
          (w) => (w.role === "coupler" && w.elementId === targetId) || w.switches.some((sw) => sw.id === targetId),
        );
      if (!drawnOnOverview) {
        setNotice(`${label} is not shown on this view. Open the whole network to delete it.`);
        return;
      }
      deleteSelectedFromNetwork();
      return;
    }
    if (diagramOnScreen) removeFromActiveDiagram();
    else deleteSelectedFromNetwork();
  }, [deleteSelectedFromNetwork, diagramOnScreen, grid, overviewOnScreen, removeFromActiveDiagram, selected, selectedAnnotation, selectedId, selectedSubstation, selectedUngrouped, ungroupSubstation]);

  const addSelectedToActiveDiagram = useCallback((id: string) => {
    if (!activeDiagram) return;
    const ln = (grid.lines ?? []).find((item) => item.id === id);
    const sw = (grid.switches ?? []).find((item) => item.id === id);
    const ids = ln
      ? [ln.from_bus, ln.to_bus]
      : sw
        ? sw.element_type === "bus"
          ? [sw.bus, sw.element]
          : sw.element_type === "line"
            ? (() => {
                const target = (grid.lines ?? []).find((item) => item.id === sw.element);
                return target ? [target.from_bus, target.to_bus] : [sw.bus];
              })()
            : [sw.element]
        : [id];
    let changed = false;
    updateGrid((model) => {
      const next = addToDiagram(model, activeDiagram, ids, false);
      changed = next !== model;
      return next;
    });
    if (changed) useEditor.setState((state) => ({ revision: state.revision + 1 }));
  }, [activeDiagram, grid.lines, grid.switches, updateGrid]);

  /** Value of the focused field when it was entered or last saved with Enter. */
  const typedFrom = useRef("");
  // F5 saves the field being edited first; the run must then use the model that includes it.
  const newest = useRef({ runMode });
  newest.current = { runMode };

  useEffect(() => {
    const commitField = (field: EventTarget | null) => {
      if (field instanceof HTMLElement && ["INPUT", "TEXTAREA"].includes(field.tagName)) flushSync(() => field.blur());
    };
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target;
      const editing = target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName));
      const modifier = event.ctrlKey || event.metaKey;
      // While text is being typed, Ctrl Z belongs to the text, not to the model.
      const typing = editing && !(target instanceof HTMLSelectElement) && (!(target instanceof HTMLInputElement) || target.value !== typedFrom.current);
      if (modifier && event.key.toLowerCase() === "o") { event.preventDefault(); triggerOpen(); }
      else if (modifier && event.shiftKey && event.key.toLowerCase() === "s") { event.preventDefault(); commitField(target); void save(true); }
      else if (modifier && event.key.toLowerCase() === "s") { event.preventDefault(); commitField(target); void save(false); }
      else if (modifier && event.key.toLowerCase() === "k") { event.preventDefault(); setCommandOpen((open) => !open); }
      else if (modifier && event.key.toLowerCase() === "z") { if (!typing) { event.preventDefault(); if (event.shiftKey) redo(); else undo(); } }
      else if (modifier && event.key.toLowerCase() === "y") { if (!typing) { event.preventDefault(); redo(); } }
      else if (event.key === "F5") { event.preventDefault(); commitField(target); newest.current.runMode(mode === "build" ? "lf" : mode); }
      else if (!editing && event.key === "F6") { event.preventDefault(); void runStudy("short-circuit"); }
      else if (!editing && event.key === "Delete") { event.preventDefault(); removeSelected(); }
      else if (!editing && event.key.toLowerCase() === "r") { rotateSelected(); }
      else if (event.key === "Escape") { setCommandOpen(false); setDrawer(null); }
    };
    const mark = (event: Event) => { if (event.target instanceof HTMLInputElement) typedFrom.current = event.target.value; };
    const markEnter = (event: KeyboardEvent) => { if (event.key === "Enter") mark(event); };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keydown", markEnter);
    window.addEventListener("focusin", mark);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keydown", markEnter);
      window.removeEventListener("focusin", mark);
    };
  }, [mode, redo, removeSelected, rotateSelected, runStudy, save, triggerOpen, undo]);

  const loadBenchmark = async (name: string) => {
    try {
      if (name === INDUSTRIAL_PLANT) {
        const plant = (await import("../../../../examples/industrial_plant.volt.json")).default as unknown as Grid;
        replaceGrid(await withLayout(plant), { filePath: null, fileName: "industrial_plant.volt.json" });
        select(null);
        log("success", "Industrial plant example loaded.");
        return;
      }
      const base = await resolveApiBase();
      const response = await fetch(`${base}/benchmarks/${name}`);
      if (!response.ok) throw new Error(`Benchmark request returned HTTP ${response.status}`);
      replaceGrid(await withLayout(await response.json() as Grid), { filePath: null, fileName: `${name}.volt.json` });
      select(null);
      log("success", `Loaded ${name} benchmark.`);
    } catch (error) {
      log("error", `Could not load benchmark: ${error instanceof Error ? error.message : String(error)}`);
    }
  };

  const ansiRows = useMemo(
    () => {
      const solved = overlays.short_circuit?.key === modelKey(grid) ? overlays.short_circuit.data : null;
      return solved && isAnsiScResults(solved) ? ansiDutyRows(grid, solved) : [];
    },
    [grid, overlays.short_circuit],
  );

  const key = modelKey(grid);
  const fresh = (item: { data: StudyResults; key: string } | undefined) => (item && item.key === key ? item.data : null);
  /** Result the Problems list speaks for: the study on screen, or the last one run. Never an out-of-date one. */
  const checked = mode === "lf" ? fresh(overlays.load_flow) : mode === "sc" ? fresh(overlays.short_circuit) : results;
  const violations = checked?.violations ?? [];
  const analysisStale = !!analysis && analysisKey !== (analysis.action === "arc_flash" ? arcFlashKey(grid) : key);
  const analysisTable = analysis ? extractTable(analysis.payload) : null;
  const cableReport: CableSizingReport | null =
    analysis?.action === "cable_sizing" ? (analysis.payload as CableSizingReport) : null;
  const packId = grid.standards_pack?.id ?? FALLBACK_PACKS[0].id;
  const activePack = packInfos.find((pack) => pack.id === packId);
  const packCurrencies = activePack?.currencies?.length ? activePack.currencies : ["USD", "EUR", "BDT", "GBP", "INR", "AED"];

  const refreshCases = useCallback(async () => {
    setCasesBusy(true);
    try {
      if (voltProjectDir) {
        setSessionOnly(false);
        const base = await resolveApiBase();
        setCases(await fetchProjectCases(base, voltProjectDir));
      } else {
        setSessionOnly(true);
        setCases([]);
      }
    } catch (error) {
      log("error", `Could not list study cases: ${error instanceof Error ? error.message : String(error)}`);
      setCases([]);
      setSessionOnly(!voltProjectDir);
    } finally {
      setCasesBusy(false);
    }
  }, [log, resolveApiBase, setCases, setSessionOnly, setCasesBusy, voltProjectDir]);

  useEffect(() => {
    void refreshCases();
  }, [refreshCases]);

  /** Show a case: its network, its options, then its study. */
  const applyCase = useCallback(async (caseData: StudyCase, gridOverride?: Grid) => {
    const options = (caseData.options ?? {}) as StudyOptions;
    let gridToLoad: Grid;
    let filePath: string | null = null;
    let fileName = caseData.name ?? caseData.id;
    if (caseData.scenario_id && voltProjectDir) {
      try {
        gridToLoad = await loadProjectScenario(await resolveApiBase(), voltProjectDir, caseData.scenario_id);
      } catch {
        log("error", `Scenario ${caseData.scenario_id} is missing, so the case cannot be opened.`);
        return;
      }
      filePath = `${voltProjectDir}/scenarios/${caseData.scenario_id}.volt.json`;
      fileName = `${caseData.scenario_id}.volt.json`;
    } else if (gridOverride) {
      gridToLoad = gridOverride;
    } else {
      log("error", `Case ${caseData.id} has no network to open.`);
      return;
    }
    setFaultType(options.fault ?? "3ph");
    setFaultCase(options.faultCase ?? "max");
    setLfAlgorithm(options.algorithm ?? "nr");
    setLfEnforceQlims(Boolean(options.enforceQlims));
    setScContactPartingCycles(Number(options.contactPartingCycles) || 3);
    setScThermalTimeS(Number(options.thermalTimeS) || 1);
    setArcMaxExposureS(typeof options.maxExposureS === "number" && Number.isFinite(options.maxExposureS) && options.maxExposureS > 0 ? options.maxExposureS : null);
    if (options.targetBusId) setTargetBusId(options.targetBusId);
    if (options.motorKva) setMotorKva(String(options.motorKva));
    replaceGrid(await withLayout(gridToLoad), { filePath, fileName });
    select(null);
    setCurrentCaseId(caseData.id);
    const study = CASE_STUDIES[caseData.study_type ?? ""];
    if (study) {
      setMode(study === "short-circuit" ? "sc" : "lf");
      showPage(study === "short-circuit" ? "sc" : "lf");
      void runStudy(study, options, gridToLoad, caseData.id, caseData.name ?? null);
    } else if (caseData.study_type === "arc_flash") {
      showDiagram();
      setMode("arc");
    } else if (STUDY_ACTIONS.some((item) => item.id === caseData.study_type)) {
      setStudyId(caseData.study_type as StudyActionId);
      showDiagram();
      setMode("all");
    }
    log("success", `Case ${caseData.name ?? caseData.id} opened.${study ? "" : " Press F5 to run its study."}`);
  }, [log, replaceGrid, resolveApiBase, runStudy, select, setMode, showDiagram, showPage, voltProjectDir]);

  const saveCurrentCase = useCallback(async (name?: string) => {
    const caseName = (name || grid.name || grid.id || "case").trim();
    const studyType = mode === "all" ? String(studyId) : mode === "sc" ? "short_circuit" : mode === "arc" ? "arc_flash" : "load_flow";
    const taken = new Set([...cases.map((item) => item.id), ...(projectSummary?.scenarios ?? []).map((item) => item.id)]);
    const slug = scenarioSlug(caseName);
    let caseId = slug;
    for (let n = 2; taken.has(caseId); n += 1) caseId = `${slug}-${n}`;
    const options: StudyOptions = studyType === "load_flow"
      ? { fault: faultType, faultCase, algorithm: lfAlgorithm, enforceQlims: lfEnforceQlims }
      : studyType === "short_circuit"
        ? { fault: faultType, faultCase, contactPartingCycles: scContactPartingCycles, thermalTimeS: scThermalTimeS }
        : studyType === "arc_flash"
          ? {
              fault: faultType,
              faultCase,
              ...(typeof arcMaxExposureS === "number" && Number.isFinite(arcMaxExposureS) && arcMaxExposureS > 0 ? { maxExposureS: arcMaxExposureS } : {}),
            }
          : { fault: faultType, faultCase, targetBusId: resolvedTargetBusId(), motorKva: Number(motorKva) || 100 };
    // An unchanged scenario is shared; anything else is stored as a scenario of its own.
    const openScenario = (projectSummary?.scenarios ?? []).find((item) => !dirty && currentFileName === `${item.id}.volt.json`)?.id;
    const caseData: StudyCase = {
      id: caseId,
      name: caseName,
      scenario_id: voltProjectDir ? openScenario ?? caseId : null,
      study_type: studyType,
      options: options as unknown as Record<string, unknown>,
      pack_id: grid.standards_pack?.id ?? undefined,
      pack_version: grid.standards_pack?.version ?? undefined,
    };
    try {
      if (voltProjectDir) {
        const base = await resolveApiBase();
        if (!openScenario) await saveProjectScenario(base, voltProjectDir, caseId, grid, caseName);
        await saveProjectCase(base, voltProjectDir, caseId, caseData, caseName);
        await refreshCases();
        await refreshProjectSummary();
      } else {
        setSessionOnly(true);
        setSessionCaseGrids((prev) => ({ ...prev, [caseId]: grid }));
        setCases((prev) => [...prev, { ...caseData, scenario_missing: false }]);
      }
      setCurrentCaseId(caseId);
      // Keep the result on screen only when it answers exactly this network and these options.
      const shown = studyType === "load_flow" || studyType === "short_circuit" ? overlays[studyType] : undefined;
      const solved = studyType === "load_flow" || studyType === "short_circuit" ? solvedWith.current[studyType] : undefined;
      if (shown && solved?.data === shown.data && shown.key === modelKey(grid)
        && Object.entries(options).every(([key, value]) => (solved.options as Record<string, unknown>)[key] === value)) {
        recordCaseResult(caseId, caseName, studyType, options, grid, shown.data);
      } else if (studyType === "arc_flash") {
        const arcShown = overlays.arc_flash;
        const expectedExp = options.maxExposureS ?? null;
        if (arcShown && arcShown.key === arcFlashKey(grid) && arcCase === faultCase && arcExposure === expectedExp) {
          recordCaseResult(
            caseId,
            caseName,
            studyType,
            options,
            grid,
            { study: "short_circuit", converged: true, solver: "arc_flash", solver_version: "2018", violations: [], messages: arcShown.messages ?? [] },
            arcShown.data,
          );
        }
      }
      log(voltProjectDir ? "success" : "info", `Study case "${caseName}" saved${voltProjectDir ? "" : " for this session"}.`);
    } catch (error) {
      log("error", `Could not save study case: ${error instanceof Error ? error.message : String(error)}`);
    }
  }, [arcCase, arcExposure, arcMaxExposureS, cases, currentFileName, dirty, faultCase, faultType, grid, lfAlgorithm, lfEnforceQlims, log, mode, motorKva, overlays, projectSummary?.scenarios, recordCaseResult, refreshCases, refreshProjectSummary, resolveApiBase, resolvedTargetBusId, scContactPartingCycles, scThermalTimeS, studyId, voltProjectDir]);

  const openCase = useCallback(async (caseId: string) => {
    try {
      if (voltProjectDir) {
        const entry = cases.find((item) => item.id === caseId);
        if (entry?.scenario_missing) {
          log("error", `Scenario ${entry.scenario_id} missing — cannot open case.`);
          return;
        }
        if (!entry) { log("error", `Study case ${caseId} not found.`); return; }
        const base = await resolveApiBase();
        const caseData = await loadProjectCase(base, voltProjectDir, caseId);
        await applyCase(caseData);
      } else {
        const entry = cases.find((item) => item.id === caseId);
        if (!entry) { log("error", `Study case ${caseId} not found.`); return; }
        if (entry.scenario_missing) {
          log("error", `scenario missing`);
          return;
        }
        const gridOverride = sessionCaseGrids[caseId];
        if (!gridOverride) { log("error", `Case ${caseId} has no grid to open.`); return; }
        await applyCase(entry as unknown as StudyCase, gridOverride);
      }
    } catch (error) {
      log("error", `Could not open study case: ${error instanceof Error ? error.message : String(error)}`);
    }
  }, [applyCase, cases, log, resolveApiBase, sessionCaseGrids, voltProjectDir]);

  const copyCase = useCallback(async (caseId: string, newName?: string) => {
    if (!voltProjectDir) {
      const source = cases.find((item) => item.id === caseId);
      if (!source) { log("error", `Study case ${caseId} not found.`); return; }
      const slug = scenarioSlug(newName || `copy of ${source.name}`);
      let id = slug;
      for (let n = 2; cases.some((item) => item.id === id); n += 1) id = `${slug}-${n}`;
      setSessionOnly(true);
      setSessionCaseGrids((prev) => ({ ...prev, [id]: prev[caseId] }));
      setCases((prev) => [...prev, { ...source, id, name: newName || source.name }]);
      log("info", `Study case "${source.name}" copied for this session.`);
      return;
    }
    setCasesBusy(true);
    try {
      const base = await resolveApiBase();
      const slug = scenarioSlug(newName || `copy-of-${caseId}`);
      let id = slug;
      for (let n = 2; cases.some((item) => item.id === id); n += 1) id = `${slug}-${n}`;
      await copyProjectCase(base, voltProjectDir, caseId, id, newName);
      await refreshCases();
      log("success", `Study case "${caseId}" copied.`);
    } catch (error) {
      log("error", `Could not copy study case: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setCasesBusy(false);
    }
  }, [cases, log, refreshCases, resolveApiBase, scenarioSlug, setCases, setCasesBusy, setSessionOnly, voltProjectDir]);

  const renameCase = useCallback(async (caseId: string, name: string) => {
    if (!voltProjectDir) {
      setCases((prev) => prev.map((item) => item.id === caseId ? { ...item, name } : item));
      log("info", `Study case renamed to "${name}".`);
      return;
    }
    setCasesBusy(true);
    try {
      const base = await resolveApiBase();
      await renameProjectCase(base, voltProjectDir, caseId, name);
      await refreshCases();
      log("success", `Study case renamed to "${name}".`);
    } catch (error) {
      log("error", `Could not rename study case: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setCasesBusy(false);
    }
  }, [cases, log, refreshCases, resolveApiBase, setCases, setCasesBusy, voltProjectDir]);

  const deleteCase = useCallback(async (caseId: string) => {
    if (!voltProjectDir) {
      setCases((prev) => prev.filter((item) => item.id !== caseId));
      setSessionCaseGrids((prev) => { const { [caseId]: _removed, ...rest } = prev; return rest; });
      log("info", "Study case deleted for this session.");
      return;
    }
    setCasesBusy(true);
    try {
      const base = await resolveApiBase();
      await deleteProjectCase(base, voltProjectDir, caseId);
      await refreshCases();
      log("success", "Study case deleted.");
    } catch (error) {
      log("error", `Could not delete study case: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setCasesBusy(false);
    }
  }, [log, refreshCases, resolveApiBase, setCases, setCasesBusy, setSessionCaseGrids, voltProjectDir]);

  /** The stored result for a case, and whether it still answers the case's network. */
  const caseResultFor = useCallback((caseId: string): { result: CaseResult | null; fresh: boolean; reason: string | null } => {
    const stored = caseResults[caseId] ?? null;
    if (!stored) return { result: null, fresh: false, reason: "not run yet" };
    const scenario = cases.find((item) => item.id === caseId)?.scenario_id;
    const onScreen = caseId === currentCaseId || (!!scenario && currentFileName === `${scenario}.volt.json`);
    if (!onScreen) return { result: stored, fresh: true, reason: null };
    return { result: stored, ...caseResultFreshness(stored, grid, stored.study, stored.options, grid.standards_pack?.id ?? null, grid.standards_pack?.version ?? "1.0.0") };
  }, [caseResults, cases, currentCaseId, currentFileName, grid]);

  /** Run one saved case without touching the drawing, its results or the user's options. */
  const runCase = useCallback(async (caseId: string): Promise<boolean> => {
    const entry = cases.find((item) => item.id === caseId);
    setRunAllProgress((p) => ({ ...p, current: entry?.name ?? caseId }));
    try {
      if (!entry) throw new Error("the case was not found.");
      let caseData = entry as unknown as StudyCase;
      let gridToRun: Grid | undefined = sessionCaseGrids[caseId];
      if (voltProjectDir) {
        const base = await resolveApiBase();
        caseData = await loadProjectCase(base, voltProjectDir, caseId);
        if (!caseData.scenario_id) throw new Error("the case has no scenario.");
        gridToRun = await loadProjectScenario(base, voltProjectDir, caseData.scenario_id);
      }
      if (!gridToRun) throw new Error("the case has no network.");
      const options = (caseData.options ?? {}) as StudyOptions;
      if (caseData.study_type === "arc_flash") {
        const base = await resolveApiBase();
        const request = buildStudyRequest("arc_flash", gridToRun, gridToRun.standards_pack?.id ?? FALLBACK_PACKS[0].id, {
          ...options,
          fault: options.fault ?? "3ph",
          faultCase: options.faultCase ?? "max",
        });
        const response = await fetch(`${base}${request.endpoint}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(request.body),
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
        const messages = Array.isArray((payload as { messages?: unknown }).messages)
          ? (payload as { messages: unknown[] }).messages.map(String).filter(Boolean)
          : [];
        const rows = ((payload as { rows?: ArcRow[] }).rows ?? []);
        recordCaseResult(
          caseId,
          caseData.name ?? null,
          "arc_flash",
          options,
          gridToRun,
          { study: "short_circuit", converged: true, solver: "arc_flash", solver_version: "2018", violations: [], messages },
          rows,
        );
        return true;
      }
      const study = CASE_STUDIES[caseData.study_type ?? ""];
      if (!study) throw new Error("only load flow, short circuit and arc flash run from here. Open the case to run its study.");
      const result = await solveStudy(study, { ...options, fault: options.fault ?? "3ph", faultCase: options.faultCase ?? "max" }, gridToRun);
      recordCaseResult(caseId, caseData.name ?? null, caseData.study_type ?? "", options, gridToRun, result);
      if (!result.converged) throw new Error(result.messages?.join(" ") || "the study did not converge.");
      return true;
    } catch (error) {
      const reason = error instanceof Error ? error.message : String(error);
      setRunAllProgress((p) => ({ ...p, error: `${entry?.name ?? caseId}: ${reason}` }));
      log("error", `Case ${entry?.name ?? caseId} failed: ${reason}`);
      return false;
    }
  }, [cases, log, recordCaseResult, resolveApiBase, sessionCaseGrids, solveStudy, voltProjectDir]);

  const stopCases = useRef(false);
  const cancelCases = useCallback(() => { stopCases.current = true; }, []);
  /** Run the cases in turn, with progress. One failure does not stop the rest. */
  const runAllCases = useCallback(async (caseIds: string[]): Promise<{ ok: string[]; failed: string[] }> => {
    const ok: string[] = [];
    const failed: string[] = [];
    stopCases.current = false;
    setRunAllProgress({ done: 0, total: caseIds.length, current: null, error: null });
    for (const caseId of caseIds) {
      if (stopCases.current) break;
      (await runCase(caseId) ? ok : failed).push(caseId);
      setRunAllProgress((p) => ({ ...p, done: p.done + 1 }));
    }
    setRunAllProgress((p) => ({ ...p, total: 0, current: null }));
    log(failed.length ? "error" : "success", `${ok.length} of ${caseIds.length} cases solved${stopCases.current ? ", then stopped" : ""}.`);
    return { ok, failed };
  }, [log, runCase]);

  /** Compare two case results: voltages, loadings, fault currents, plus new/cleared violations. */
  const compareCaseResults = useCallback((caseIdA: string, caseIdB: string): { result: ReturnType<typeof compareCases> | null; error: string | null } => {
    const a = caseResults[caseIdA];
    const b = caseResults[caseIdB];
    if (!a || !b) return { result: null, error: "Both cases must have results to compare." };
    return { result: compareCases(a, b), error: null };
  }, [caseResults]);

  const currentCaseResult = useCallback((): CaseResult | null => caseResults[currentCaseId ?? ""] ?? null, [caseResults, currentCaseId]);

  return {
    lang,
    t,
    setLang,
    grid,
    results,
    resultKind,
    selectedId,
    logs,
    updateGrid,
    replaceGrid,
    markSaved,
    currentFilePath,
    currentFileName,
    dirty,
    setResult,
    select,
    log,
    undo,
    redo,
    theme,
    setTheme,
    symbolStyle,
    setSymbolStyle,
    tabs,
    activeTabId,
    activeDiagram,
    diagramOnScreen,
    setActiveDiagram,
    overview,
    overviewOnScreen,
    openOverview,
    selectSubstationOnOverview,
    selectedSubstation,
    selectedUngrouped,
    openSubstationView,
    showInWholeNetwork,
    ungroupSubstation,
    overviewBlockedNotice,
    openTab,
    switchTab,
    closeTab,
    apiBase,
    solverStatus,
    busy,
    activeTab,
    setActiveTab,
    commandOpen,
    setCommandOpen,
    editor,
    openEditor,
    closeEditor,
    packInfos,
    packsFromSolver,
    gitStatus,
    gitBusy,
    gitBranches,
    gitDiff,
    newBranchName,
    setNewBranchName,
    selectedGitBranch,
    setSelectedGitBranch,
    gitBranchToSwitch,
    projectQuery,
    setProjectQuery,
    projectSearch,
    projectSummary,
    projectBusy,
    cases,
    casesBusy,
    caseResults,
    currentCaseId,
    setCurrentCaseId,
    sessionOnly,
    newScenarioName,
    setNewScenarioName,
    packSource,
    setPackSource,
    packForce,
    setPackForce,
    faultType,
    setFaultType,
    faultCase,
    setFaultCase,
    lfAlgorithm,
    setLfAlgorithm,
    lfEnforceQlims,
    setLfEnforceQlims,
    scContactPartingCycles,
    setScContactPartingCycles,
    scThermalTimeS,
    setScThermalTimeS,
    targetBusId,
    setTargetBusId,
    motorKva,
    setMotorKva,
    lineConstants,
    setLineConstants,
    bomCurrency,
    setBomCurrency,
    ratePackDir,
    setRatePackDir,
    rateItemId,
    setRateItemId,
    rateMaterialCost,
    setRateMaterialCost,
    rateInstallationCost,
    setRateInstallationCost,
    analysis,
    catalogQuery,
    setCatalogQuery,
    catalogKind,
    setCatalogKind,
    catalogHits,
    libraryPath,
    setLibraryPath,
    scriptCode,
    setScriptCode,
    scriptOutput,
    llmBaseUrl,
    setLlmBaseUrl,
    llmModel,
    setLlmModel,
    llmApiKey,
    setLlmApiKey,
    chatDraft,
    setChatDraft,
    chatLog,
    pendingGrid,
    setPendingGrid,
    libraryKind,
    setLibraryKind,
    tccBusy,
    relayBus,
    setRelayBus,
    relayElement,
    setRelayElement,
    relayPickup,
    setRelayPickup,
    relayCt,
    setRelayCt,
    relayCurve,
    setRelayCurve,
    relayTms,
    setRelayTms,
    pairUpstream,
    setPairUpstream,
    pairDownstream,
    setPairDownstream,
    pairCti,
    setPairCti,
    mode,
    setMode,
    enterMode,
    runMode,
    studyId,
    setStudyId,
    drawer,
    setDrawer,
    nav,
    setNav,
    page,
    showPage,
    showDiagram,
    panning,
    setPanning,
    runError,
    notice,
    setNotice,
    arrangementOpen,
    setArrangementOpen,
    openArrangementDialog,
    placeArrangement,
    // Only fault currents that belong to the model on screen may be used.
    tccCurrents: tccCurrents.key === coordinationKey(grid) ? tccCurrents : NO_CURRENTS,
    relaysFromDrawing,
    findSettings,
    andesStatus,
    dynScenarios,
    activeDynScenario,
    setActiveDynScenario,
    dynScenarioName,
    setDynScenarioName,
    autofixSuggestions,
    andesBusy,
    windowMaximized,
    fileInput,
    rawInput,
    cgmesInput,
    dxfInput,
    compareInput,
    selected,
    selectedOnDiagram,
    properties,
    busChoices,
    selectedAnnotation,
    elapsedLabel,
    addNote,
    updateNoteText,
    resolveApiBase,
    handleOpenedFile,
    triggerOpen,
    save,
    runStudy,
    refreshPacks,
    refreshAndesStatus,
    installAndesRuntime,
    removeAndesRuntime,
    applyPack,
    projectFolder,
    gitInit,
    gitCommit,
    switchGitBranch,
    createBranch,
    showGitDiff,
    duplicateCurrentIntoTab,
    voltProjectDir,
    refreshProjectSummary,
    createProject,
    openProjectScenario,
    saveToActiveScenario,
    createScenarioFromGrid,
    activateScenario,
    removeScenario,
    refreshCases,
    saveCurrentCase,
    openCase,
    copyCase,
    renameCase,
    deleteCase,
    runProjectSearch,
    openSearchMatch,
    installPackFromSource,
    rollbackInstalledPack,
    generateBom,
    exportBomFile,
    downloadArcLabels,
    downloadSld,
    downloadSldPdf,
    exportReport,
    exportReportPdf,
    downloadDocx,
    exportRaw,
    exportDxf,
    updatePackRate,
    runLibrary,
    runScript,
    sendChat,
    generateGridFromPrompt,
    runNarrate,
    runAutofix,
    runRagAsk,
    runDashboard,
    searchCatalog,
    loadCatalogue,
    resolvedTargetBusId,
    saveDynScenarioFromTarget,
    deleteDynScenario,
    updateLineConstantsField,
    updateLineConstantsPosition,
    runAnalysis,
    relays,
    coordinationPairs,
    addRelay,
    updateRelay,
    removeRelay,
    addCoordinationPair,
    removeCoordinationPair,
    runTcc,
    applyCable,
    exportXlsx,
    importTextFile,
    importRawFile,
    autoLayout,
    compareWithFile,
    runMcpTool,
    addElement,
    rotateSelected,
    removeSelected,
    removeFromActiveDiagram,
    deleteSelectedFromNetwork,
    addSelectedToActiveDiagram,
    loadBenchmark,
    ansiRows,
    violations,
    checked,
    analysisStale,
    arcCase,
    arcMaxExposureS,
    setArcMaxExposureS,
    arcExposure,
    analysisTable,
    cableReport,
    runAllProgress,
    runCase,
    runAllCases,
    cancelCases,
    compareCaseResults,
    caseResultFor,
    currentCaseResult,
    overlays,
    packId,
    activePack,
    packCurrencies,
  };
}

export type Controller = ReturnType<typeof useController>;

export const AppContext = createContext<Controller | null>(null);

export function useApp(): Controller {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used within AppContext.Provider");
  return context;
}
