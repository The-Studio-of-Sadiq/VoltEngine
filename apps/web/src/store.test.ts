import { beforeEach, describe, expect, it } from "vitest";
import { useEditor } from "./store";
import type { StudyResults } from "./model/voltgrid";
import { UNGROUPED_PREFIX, createSubstation, openSubstation, overviewGrid, removeSubstation, renameSubstation } from "./model/substations";
import { deleteDiagram } from "./model/diagrams";
import { addAnnotation, deleteElement, type Grid } from "./model/flow";

const initialGrid = useEditor.getState().grid;

describe("opening a file", () => {
  it("keeps a busbar only in the first substation that lists it", () => {
    const bus = initialGrid.buses![0].id;
    const grid: Grid = { ...initialGrid, schema_version: "1.2", substations: [{ id: "s1", name: "One", buses: [bus] }, { id: "s2", name: "Two", buses: [bus] }] };
    useEditor.getState().openTab(grid);
    expect(useEditor.getState().grid.substations!.map((s) => s.buses)).toEqual([[bus], []]);
    useEditor.getState().replaceGrid(grid);
    expect(useEditor.getState().grid.substations!.map((s) => s.buses)).toEqual([[bus], []]);
  });
});
const loadFlowResult: StudyResults = {
  study: "load_flow",
  converged: true,
  solver: "pandapower",
  solver_version: "3.5.6",
  buses: {},
  lines: {},
  transformers: {},
  short_circuit: {},
  violations: [],
  messages: [],
};

describe("editor store study results", () => {
  beforeEach(() => {
    useEditor.setState({
      grid: initialGrid,
      results: null,
      resultKind: null,
      past: [],
      future: [],
    });
  });

  it("keeps results and history unchanged for a node dimensions change", () => {
    useEditor.getState().setResult(loadFlowResult);

    useEditor.getState().applyNodeChanges([
      { type: "dimensions", id: "bus-11kv", dimensions: { width: 360, height: 64 } },
    ]);

    expect(useEditor.getState().results).toBe(loadFlowResult);
    expect(useEditor.getState().past).toHaveLength(0);
  });

  it("records one undo step when a drag ends, and keeps results: moving a symbol changes no answer", () => {
    useEditor.getState().setResult(loadFlowResult);

    useEditor.getState().applyNodeChanges([
      { type: "position", id: "bus-11kv", position: { x: 420, y: 180 }, dragging: true },
    ]);
    expect(useEditor.getState().results).toBe(loadFlowResult);
    expect(useEditor.getState().past).toHaveLength(0);

    useEditor.getState().applyNodeChanges([
      { type: "position", id: "bus-11kv", position: { x: 420, y: 180 }, dragging: false },
    ]);
    expect(useEditor.getState().results).toBe(loadFlowResult);
    expect(useEditor.getState().past).toHaveLength(1);
  });

  it("clears results and records history for a property edit", () => {
    useEditor.getState().setResult(loadFlowResult);

    useEditor.getState().updateGrid((grid) => ({
      ...grid,
      buses: grid.buses?.map((bus) => bus.id === "bus-11kv" ? { ...bus, vn_kv: 10 } : bus),
    }));

    expect(useEditor.getState().results).toBeNull();
    expect(useEditor.getState().past).toHaveLength(1);
  });

  it("marks the document dirty when a study result is stored", () => {
    useEditor.getState().markSaved({ filePath: null, fileName: "x.volt.json" });
    expect(useEditor.getState().dirty).toBe(false);
    useEditor.getState().setResult(loadFlowResult);
    expect(useEditor.getState().dirty).toBe(true);
    useEditor.getState().markSaved({ filePath: null, fileName: "x.volt.json" });
    expect(useEditor.getState().dirty).toBe(false);
  });

  it("defaults to the light theme and toggles to dark", () => {
    expect(useEditor.getState().theme).toBe("light");
    useEditor.getState().setTheme("dark");
    expect(useEditor.getState().theme).toBe("dark");
    useEditor.getState().setTheme("light");
    expect(useEditor.getState().theme).toBe("light");
  });

  it("defaults to IEC symbols and toggles to IEEE", () => {
    expect(useEditor.getState().symbolStyle).toBe("iec");
    useEditor.getState().setSymbolStyle("ieee");
    expect(useEditor.getState().symbolStyle).toBe("ieee");
    useEditor.getState().setSymbolStyle("iec");
    expect(useEditor.getState().symbolStyle).toBe("iec");
  });
});

describe("editor store workspace tabs", () => {
  const secondGrid = { ...initialGrid, id: "grid-second", name: "Second grid" };
  const thirdGrid = { ...initialGrid, id: "grid-third", name: "Third grid" };

  function resetTabs() {
    useEditor.setState({
      grid: initialGrid,
      results: null,
      resultKind: null,
      selectedId: null,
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
    });
  }

  beforeEach(() => {
    resetTabs();
  });

  it("starts with a single initial tab", () => {
    const state = useEditor.getState();
    expect(state.tabs).toHaveLength(1);
    expect(state.activeTabId).toBe("tab-1");
    expect(state.tabs[0].id).toBe("tab-1");
    expect(state.tabs[0].grid).toBe(initialGrid);
    expect(state.tabs[0].filePath).toBeNull();
    expect(state.tabs[0].fileName).toBe("factory_substation.volt.json");
    expect(state.tabs[0].dirty).toBe(false);
  });

  it("openTab activates the new tab and preserves the previous grid in its tab", () => {
    const edited = { ...initialGrid, name: "Edited factory" };
    useEditor.getState().updateGrid(() => edited);
    const editedInStore = useEditor.getState().grid;
    useEditor.getState().select("bus-11kv");

    const id = useEditor.getState().openTab(secondGrid, {
      filePath: "C:\\jobs\\second.volt.json",
      fileName: "second.volt.json",
    });

    const state = useEditor.getState();
    expect(state.activeTabId).toBe(id);
    expect(state.tabs).toHaveLength(2);
    expect(state.grid).toBe(secondGrid);
    expect(state.currentFilePath).toBe("C:\\jobs\\second.volt.json");
    expect(state.currentFileName).toBe("second.volt.json");
    expect(state.dirty).toBe(false);
    expect(state.results).toBeNull();
    expect(state.resultKind).toBeNull();
    expect(state.selectedId).toBeNull();
    expect(state.past).toHaveLength(0);
    expect(state.future).toHaveLength(0);
    const previous = state.tabs.find((tab) => tab.id === "tab-1");
    expect(previous?.grid).toBe(editedInStore);
    expect(previous?.grid.name).toBe("Edited factory");
    expect(previous?.dirty).toBe(true);
    const opened = state.tabs.find((tab) => tab.id === id);
    expect(opened?.grid).toBe(secondGrid);
    expect(opened?.dirty).toBe(false);
    expect(opened?.fileName).toBe("second.volt.json");
  });

  it("switchTab round-trip restores edits from each tab", () => {
    const secondId = useEditor.getState().openTab(secondGrid, { filePath: null, fileName: "second.volt.json" });
    const editedSecond = { ...secondGrid, name: "Second edited" };
    useEditor.getState().updateGrid(() => editedSecond);
    const editedSecondInStore = useEditor.getState().grid;

    useEditor.getState().switchTab("tab-1");
    let state = useEditor.getState();
    expect(state.activeTabId).toBe("tab-1");
    expect(state.grid).toBe(initialGrid);
    expect(state.dirty).toBe(false);
    expect(state.past).toHaveLength(0);
    expect(state.results).toBeNull();
    expect(state.selectedId).toBeNull();

    useEditor.getState().switchTab(secondId);
    state = useEditor.getState();
    expect(state.activeTabId).toBe(secondId);
    expect(state.grid).toBe(editedSecondInStore);
    expect(state.grid.name).toBe("Second edited");
    expect(state.currentFileName).toBe("second.volt.json");
    expect(state.dirty).toBe(true);
    const first = state.tabs.find((tab) => tab.id === "tab-1");
    expect(first?.grid).toBe(initialGrid);
  });

  it("switchTab with the same id is a no-op", () => {
    useEditor.getState().updateGrid(() => ({ ...initialGrid, name: "Changed" }));
    useEditor.getState().setResult(loadFlowResult);
    const before = useEditor.getState();
    useEditor.getState().switchTab("tab-1");
    const after = useEditor.getState();
    expect(after.grid).toBe(before.grid);
    expect(after.past).toBe(before.past);
    expect(after.results).toBe(loadFlowResult);
    expect(after.activeTabId).toBe("tab-1");
  });

  it("switchTab with an unknown id is a no-op", () => {
    const before = useEditor.getState();
    useEditor.getState().switchTab("tab-999");
    expect(useEditor.getState().grid).toBe(before.grid);
    expect(useEditor.getState().activeTabId).toBe("tab-1");
  });

  it("closeTab on the active tab activates the previous neighbour", () => {
    const secondId = useEditor.getState().openTab(secondGrid);
    const thirdId = useEditor.getState().openTab(thirdGrid);
    expect(useEditor.getState().activeTabId).toBe(thirdId);

    useEditor.getState().closeTab(thirdId);
    const state = useEditor.getState();
    expect(state.tabs).toHaveLength(2);
    expect(state.activeTabId).toBe(secondId);
    expect(state.grid).toBe(secondGrid);

    useEditor.getState().closeTab(secondId);
    expect(useEditor.getState().activeTabId).toBe("tab-1");
    expect(useEditor.getState().grid).toBe(initialGrid);
  });

  it("closeTab on the only tab is a no-op", () => {
    useEditor.getState().closeTab("tab-1");
    const state = useEditor.getState();
    expect(state.tabs).toHaveLength(1);
    expect(state.activeTabId).toBe("tab-1");
    expect(state.grid).toBe(initialGrid);
  });

  it("closeTab on an inactive tab keeps the active grid", () => {
    const secondId = useEditor.getState().openTab(secondGrid);
    const editedSecond = { ...secondGrid, name: "Kept" };
    useEditor.getState().updateGrid(() => editedSecond);
    const keptGrid = useEditor.getState().grid;

    useEditor.getState().closeTab("tab-1");
    const state = useEditor.getState();
    expect(state.tabs).toHaveLength(1);
    expect(state.activeTabId).toBe(secondId);
    expect(state.grid).toBe(keptGrid);
    expect(state.grid.name).toBe("Kept");
  });

  it("replaceGrid updates the active tab entry with grid, meta and dirty=false", () => {
    const loaded = { ...initialGrid, id: "grid-loaded", name: "Loaded" };
    useEditor.getState().updateGrid(() => ({ ...initialGrid, name: "Dirty before load" }));
    useEditor.getState().replaceGrid(loaded, {
      filePath: "C:\\jobs\\loaded.volt.json",
      fileName: "loaded.volt.json",
    });

    const state = useEditor.getState();
    expect(state.grid).toBe(loaded);
    expect(state.dirty).toBe(false);
    const active = state.tabs.find((tab) => tab.id === state.activeTabId);
    expect(active?.grid).toBe(loaded);
    expect(active?.filePath).toBe("C:\\jobs\\loaded.volt.json");
    expect(active?.fileName).toBe("loaded.volt.json");
    expect(active?.dirty).toBe(false);
  });

  it("replaceGrid without a disk filePath reads dirty, not Saved (issue #1)", () => {
    useEditor.getState().replaceGrid({ ...initialGrid, id: "grid-imported" }, { filePath: null, fileName: "import.raw" });
    expect(useEditor.getState().dirty).toBe(true);
    const active = useEditor.getState().tabs.find((tab) => tab.id === useEditor.getState().activeTabId);
    expect(active?.dirty).toBe(true);
  });
});

describe("documents, undo and late answers", () => {
  const blank = (id: string) => ({ id, buses: [{ id: "b", vn_kv: 11 }] }) as unknown as ReturnType<typeof useEditor.getState>["grid"];

  it("undoing an Open brings back the old file name too, so Save cannot overwrite the wrong file", () => {
    const { replaceGrid, undo, redo } = useEditor.getState();
    replaceGrid(blank("a"), { filePath: "C:/a.volt.json", fileName: "a.volt.json" });
    replaceGrid(blank("b"), { filePath: "C:/b.volt.json", fileName: "b.volt.json" });
    undo();
    expect(useEditor.getState()).toMatchObject({ grid: { id: "a" }, currentFilePath: "C:/a.volt.json" });
    redo();
    expect(useEditor.getState()).toMatchObject({ grid: { id: "b" }, currentFilePath: "C:/b.volt.json" });
  });

  it("undoing an edit after Save as keeps the new file name", () => {
    const store = useEditor.getState();
    store.replaceGrid(blank("a"), { filePath: "C:/a.volt.json", fileName: "a.volt.json" });
    store.updateGrid((grid) => ({ ...grid, name: "x" }));
    store.markSaved({ filePath: "C:/copy.volt.json", fileName: "copy.volt.json" });
    store.undo();
    expect(useEditor.getState().currentFilePath).toBe("C:/copy.volt.json");
  });

  it("an answer for an older model is shown as out of date but never stored with the new one", () => {
    const store = useEditor.getState();
    store.replaceGrid(blank("a"));
    const sent = useEditor.getState().grid;
    store.updateGrid((grid) => ({ ...grid, buses: [{ ...grid.buses![0], vn_kv: 33 }] }));
    store.setResult(loadFlowResult, sent);
    expect(useEditor.getState().overlays.load_flow).toBeDefined();
    expect(useEditor.getState().results).toBeNull();
    expect(useEditor.getState().grid.results?.load_flow).toBeUndefined();
  });

  it("keeps undo history and results while another tab is on screen", () => {
    const store = useEditor.getState();
    store.replaceGrid(blank("a"));
    store.updateGrid((grid) => ({ ...grid, buses: [{ ...grid.buses![0], vn_kv: 33 }] }));
    store.setResult(loadFlowResult);
    const { activeTabId, doc, past } = useEditor.getState();
    const other = store.openTab(blank("t"));
    expect(useEditor.getState()).toMatchObject({ past: [], overlays: {} });
    expect(useEditor.getState().doc).not.toBe(doc);
    store.switchTab(activeTabId);
    expect(useEditor.getState()).toMatchObject({ doc, past });
    expect(useEditor.getState().overlays.load_flow).toBeDefined();
    store.closeTab(other);
  });
});

describe("editor store overview and substations", () => {
  beforeEach(() => {
    useEditor.setState({
      grid: initialGrid,
      results: null,
      resultKind: null,
      selectedId: null,
      past: [],
      future: [],
      dirty: false,
      activeDiagram: null,
      overview: false,
      tool: null,
      revision: 0,
      tabs: [{ id: "tab-1", grid: initialGrid, filePath: null, fileName: "factory_substation.volt.json", dirty: false }],
      activeTabId: "tab-1",
    });
  });

  it("openOverview implies activeDiagram null, setActiveDiagram turns overview off, kept per tab and reset on replaceGrid", () => {
    const { grid, id } = createSubstation(initialGrid, "LV", ["bus-04kv"]);
    const opened = openSubstation(grid, id);
    useEditor.setState({ grid: opened.grid, revision: 1 });

    useEditor.getState().setActiveDiagram(opened.diagramId);
    expect(useEditor.getState().activeDiagram).toBe(opened.diagramId);
    expect(useEditor.getState().overview).toBe(false);

    useEditor.getState().openOverview();
    expect(useEditor.getState().overview).toBe(true);
    expect(useEditor.getState().activeDiagram).toBeNull();
    expect(useEditor.getState().revision).toBe(3);

    // Per workspace tab
    const tab2 = useEditor.getState().openTab(initialGrid, { fileName: "second.volt.json" });
    expect(useEditor.getState().overview).toBe(false);

    useEditor.getState().switchTab("tab-1");
    expect(useEditor.getState().overview).toBe(true);

    // setActiveDiagram(null) turns overview off
    useEditor.getState().setActiveDiagram(null);
    expect(useEditor.getState().overview).toBe(false);
    expect(useEditor.getState().activeDiagram).toBeNull();

    // replaceGrid resets overview to false
    useEditor.getState().openOverview();
    useEditor.getState().replaceGrid(initialGrid, { fileName: "new.volt.json", clean: true });
    expect(useEditor.getState().overview).toBe(false);
    useEditor.getState().closeTab(tab2);
  });

  it("edited() prunes substations and moving a block keeps study results", () => {
    const { grid, id } = createSubstation(initialGrid, "LV", ["bus-04kv", "bus-mcc"]);
    useEditor.getState().updateGrid(() => grid);
    useEditor.getState().setResult(loadFlowResult);
    useEditor.getState().openOverview();

    const { blocks } = overviewGrid(useEditor.getState().grid);
    const nodeId = [...blocks.entries()].find(([, sub]) => sub.id === id)![0];
    useEditor.getState().applyNodeChanges([
      { type: "position", id: nodeId, position: { x: 400, y: 250 }, dragging: false },
    ]);

    expect(useEditor.getState().grid.substations?.[0].layout).toEqual({ x: 400, y: 250 });
    expect(useEditor.getState().results).toBe(loadFlowResult);

    // Deleting a busbar prunes it from substation
    useEditor.getState().updateGrid((g) => deleteElement(g, "bus-mcc"));
    expect(useEditor.getState().grid.substations?.[0].buses).toEqual(["bus-04kv"]);
  });

  it("undo/redo returns to overview on substation-only edits, stays on overview when editing there, and handles opening a substation in one undo step", () => {
    useEditor.getState().openOverview();
    const created = createSubstation(useEditor.getState().grid, "LV", ["bus-04kv"]);
    useEditor.getState().updateGrid(() => created.grid);
    useEditor.getState().updateGrid((g) => renameSubstation(g, created.id, "LV Main"));

    // Switch to whole network, then undo rename -> returns to overview
    useEditor.getState().setActiveDiagram(null);
    expect(useEditor.getState().overview).toBe(false);
    useEditor.getState().undo();
    expect(useEditor.getState().overview).toBe(true);
    expect(useEditor.getState().grid.substations?.[0].name).toBe("LV");

    // Redo rename -> stays on overview
    useEditor.getState().redo();
    expect(useEditor.getState().overview).toBe(true);
    expect(useEditor.getState().grid.substations?.[0].name).toBe("LV Main");

    // Opening substation for the first time is one undo step, and undoing returns to overview without dangling activeDiagram
    const opened = openSubstation(useEditor.getState().grid, created.id);
    useEditor.getState().updateGrid(() => opened.grid);
    useEditor.getState().setActiveDiagram(opened.diagramId);
    expect(useEditor.getState().activeDiagram).toBe(opened.diagramId);
    expect(useEditor.getState().overview).toBe(false);

    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBeNull();
    expect(useEditor.getState().overview).toBe(true);
    expect(useEditor.getState().grid.diagrams ?? []).toHaveLength(0);

    // Deleting an element while on overview, then undoing stays on overview
    useEditor.getState().updateGrid((g) => deleteElement(g, "load-mcc"));
    useEditor.getState().undo();
    expect(useEditor.getState().overview).toBe(true);
    expect((useEditor.getState().grid as Grid).loads?.some((l) => l.id === "load-mcc")).toBe(true);

    // Ungrouping and undoing returns to overview
    useEditor.getState().updateGrid((g) => removeSubstation(g, created.id));
    useEditor.getState().setActiveDiagram(null);
    useEditor.getState().undo();
    expect(useEditor.getState().overview).toBe(true);
    expect(useEditor.getState().grid.substations?.length).toBe(1);
  });

  it("undo jumping to overview clears a selected note and armed placement tool (item 14)", () => {
    // Have a note on Whole network, then create & rename a substation on overview
    useEditor.getState().updateGrid((g) => addAnnotation(g, undefined, "Hello", "note-1"));
    useEditor.getState().openOverview();
    const created = createSubstation(useEditor.getState().grid, "LV", ["bus-04kv"]);
    useEditor.getState().updateGrid(() => created.grid);
    useEditor.getState().updateGrid((g) => renameSubstation(g, created.id, "LV Main"));

    // Go to Whole network, select the note, and arm a placement tool
    useEditor.getState().setActiveDiagram(null);
    useEditor.getState().select("note-1");
    useEditor.getState().setTool("load");

    // Undo rename -> jumps to overview and clears both note selection and tool
    useEditor.getState().undo();
    expect(useEditor.getState().overview).toBe(true);
    expect(useEditor.getState().selectedId).toBeNull();
    expect(useEditor.getState().tool).toBeNull();
  });

  it("redo of deleting a substation diagram lands on Whole network, not Substations (item 17)", () => {
    const created = createSubstation(useEditor.getState().grid, "LV", ["bus-04kv"]);
    const opened = openSubstation(created.grid, created.id);
    useEditor.getState().updateGrid(() => opened.grid);
    useEditor.getState().setActiveDiagram(opened.diagramId);
    expect(useEditor.getState().activeDiagram).toBe(opened.diagramId);
    expect(useEditor.getState().overview).toBe(false);

    // Delete the substation's diagram -> lands on Whole network
    useEditor.getState().updateGrid((g) => deleteDiagram(g, opened.diagramId!));
    expect(useEditor.getState().overview).toBe(false);
    expect(useEditor.getState().activeDiagram).toBeNull();

    // Undo -> diagram returns and is shown
    useEditor.getState().undo();
    expect(useEditor.getState().overview).toBe(false);
    expect(useEditor.getState().activeDiagram).toBe(opened.diagramId);

    // Redo -> diagram deleted again, lands on Whole network (overview stays false)
    useEditor.getState().redo();
    expect(useEditor.getState().overview).toBe(false);
    expect(useEditor.getState().activeDiagram).toBeNull();
  });

  it("ungrouped blocks cannot store positions and clear selection when leaving overview", () => {
    const { grid } = createSubstation(initialGrid, "LV", ["bus-04kv"]);
    useEditor.getState().updateGrid(() => grid);
    useEditor.getState().openOverview();

    const { blocks } = overviewGrid(useEditor.getState().grid);
    const ungr = [...blocks.values()].find((b) => b.ungrouped)!;
    expect(ungr.id.startsWith(UNGROUPED_PREFIX)).toBe(true);

    useEditor.getState().select(ungr.id);
    useEditor.getState().applyNodeChanges([
      { type: "position", id: ungr.id, position: { x: 999, y: 999 }, dragging: false },
    ]);
    expect(useEditor.getState().grid.substations).toHaveLength(1);

    useEditor.getState().setActiveDiagram(null);
    expect(useEditor.getState().selectedId).toBeNull();
  });

  it("clears selectedId of an ungrouped block that no longer exists after edited, undo, or redo", () => {
    const { grid } = createSubstation(initialGrid, "LV", ["bus-04kv"]);
    useEditor.getState().updateGrid(() => grid);
    useEditor.getState().openOverview();

    const { blocks } = overviewGrid(useEditor.getState().grid);
    const ungr = [...blocks.values()].find((b) => b.ungrouped)!;
    useEditor.getState().select(ungr.id);
    expect(useEditor.getState().selectedId).toBe(ungr.id);

    // Grouping the ungrouped busbars removes that ungrouped block -> edited() clears selectedId
    useEditor.getState().updateGrid((g) => createSubstation(g, "Rest", ungr.buses ?? []).grid);
    expect(useEditor.getState().selectedId).toBeNull();

    // Undo brings back ungrouped block; re-select it, then undo back to ungrouped state or redo -> clears when missing
    useEditor.getState().undo();
    useEditor.getState().select(ungr.id);
    useEditor.getState().redo();
    expect(useEditor.getState().selectedId).toBeNull();

    // Select a different ungrouped block that only exists when only Rest is grouped, or test undo removing ungrouped block
    useEditor.getState().undo();
    expect(overviewGrid(useEditor.getState().grid).blocks.has(ungr.id)).toBe(true);
    useEditor.getState().select(ungr.id);
    // Undoing the first createSubstation merges all buses into one different ungrouped block -> old ungr.id no longer exists
    useEditor.getState().undo();
    expect(useEditor.getState().selectedId).toBeNull();
  });
});
