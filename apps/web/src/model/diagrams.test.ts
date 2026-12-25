import { beforeEach, describe, expect, it } from "vitest";
import factory from "../../../../examples/factory_substation.volt.json";
import plant from "../../../../examples/industrial_plant.volt.json";
import { useEditor } from "../store";
import { applyElkLayout, busWidths } from "./elkLayout";
import { addAnnotation, addLine, deleteElement, gridToFlow, nextId, setAnnotationText, type Grid } from "./flow";
import { modelKey } from "./modelKey";
import type { StudyResults } from "./voltgrid";
import {
  addDiagramAnnotation,
  addToDiagram,
  applyDiagramElkLayout,
  applyDiagramNodeChanges,
  createDiagram,
  deleteDiagram,
  diagramView,
  isOnDiagram,
  missingFrom,
  moveOnDiagram,
  nextDiagramNoteId,
  pruneDiagrams,
  removeFromDiagram,
  renameDiagram,
  rotateOnDiagram,
  setDiagramAnnotationText,
} from "./diagrams";

const factoryGrid = factory as unknown as Grid;
const plantGrid = plant as unknown as Grid;

describe("diagrams model", () => {
  it("diagramView returns the exact same grid for null or unknown id and caches projections", () => {
    expect(diagramView(factoryGrid, null)).toBe(factoryGrid);
    expect(diagramView(factoryGrid, "does-not-exist")).toBe(factoryGrid);

    const { grid, id } = createDiagram(factoryGrid, "LV view", { kind: "empty" });
    const withBus = addToDiagram(grid, id, ["bus-04kv"], true);
    const v1 = diagramView(withBus, id);
    const v2 = diagramView(withBus, id);
    expect(v1).toBe(v2);
    expect(v1).not.toBe(withBus);
  });

  it("enforces invariant 4 and rule 3 when projecting, ignoring unknown ids", () => {
    const broken: Grid = {
      ...factoryGrid,
      schema_version: "1.2",
      relays: [{ id: "r1", name: "R1", bus: "bus-11kv", ct_primary_a: 100, ct_secondary_a: 5, curve: "iec_standard_inverse", pickup_a: 100, tms: 0.5 }],
      coordination_pairs: [{ id: "p1", upstream_relay: "r1", downstream_relay: "r1", required_cti_s: 0.3 }],
      dc_buses: [{ id: "dc1", vn_v: 48 }],
      diagrams: [
        {
          id: "diagram-1",
          name: "Broken file",
          items: [
            { id: "bus-04kv", x: 10, y: 20, width: 300, rotation: 90 },
            { id: "bus-mcc", x: 10, y: 220 },
            // tr-1 needs bus-11kv too -> must not be drawn!
            { id: "tr-1", x: 50, y: 100 },
            // load on missing bus-11kv (if any) or unknown item -> ignored
            { id: "does-not-exist", x: 0, y: 0 },
          ],
          annotations: [{ id: "note-9", text: "Local note", x: 12, y: 34 }],
        },
      ],
    };

    const view = diagramView(broken, "diagram-1");
    expect(view.buses?.map((b) => b.id)).toEqual(["bus-04kv", "bus-mcc"]);
    expect(view.buses?.[0].layout).toEqual({ x: 10, y: 20, width: 300, rotation: 90 });
    expect(view.transformers).toEqual([]);
    // Line cbl-mcc connects bus-04kv and bus-mcc -> drawn automatically
    expect(view.lines?.map((l) => l.id)).toEqual(["cbl-mcc"]);
    // Switches on cbl-mcc (if any) drawn, switch on tr-1 omitted
    expect(view.switches?.every((sw) => sw.element === "cbl-mcc")).toBe(true);
    expect(view.annotations).toEqual([{ id: "note-9", text: "Local note", x: 12, y: 34 }]);
    expect(view.diagrams).toEqual([]);
    expect(view.relays).toEqual([]);
    expect(view.coordination_pairs).toEqual([]);
    expect(view.dc_buses).toEqual([]);
  });

  it("createDiagram assigns sequential ids, deduplicates names, sets schema 1.2, and copies notes cleanly", () => {
    const withNote: Grid = {
      ...factoryGrid,
      annotations: [{ id: "note-1", text: "Main", x: 10, y: 10 }],
    };
    const c1 = createDiagram(withNote, "Feeders", { kind: "copy", of: null });
    expect(c1.id).toBe("diagram-1");
    expect(c1.grid.schema_version).toBe("1.2");
    expect(c1.grid.diagrams?.[0].name).toBe("Feeders");
    expect(c1.grid.diagrams?.[0].annotations?.[0].id).not.toBe("note-1");

    const c2 = createDiagram(c1.grid, "Feeders", { kind: "copy", of: c1.id });
    expect(c2.id).toBe("diagram-2");
    expect(c2.grid.diagrams?.[1].name).toBe("Feeders 2");

    const c3 = createDiagram(c2.grid, "Feeders", { kind: "empty" });
    expect(c3.id).toBe("diagram-3");
    expect(c3.grid.diagrams?.[2].name).toBe("Feeders 3");
  });

  it("supplied-bus start on industrial_plant for 'SUB1 11 kV Bus' contains only SUB1 buses and equipment", () => {
    const sub1Bus = plantGrid.buses?.find((b) => b.name === "SUB1 11 kV Bus");
    expect(sub1Bus).toBeDefined();
    const { grid, id } = createDiagram(plantGrid, "SUB1", { kind: "supplied", bus: sub1Bus!.id });
    const view = diagramView(grid, id);
    const busIds = new Set(view.buses?.map((b) => b.id));
    expect(busIds).toEqual(new Set(["SUB1_11", "SUB1_04", "SUB1_MCC1", "SUB1_MCC2", "SUB1_MCC3"]));
    expect(view.transformers?.map((t) => t.id)).toEqual(["TSUB1"]);
    expect(view.loads?.map((l) => l.id).sort()).toEqual(["L_SUB1_1", "L_SUB1_2", "L_SUB1_3", "L_SUB1_AUX"]);
    expect(view.static_generators?.map((p) => p.id)).toEqual(["PV_SUB1"]);
    expect(view.motors?.map((m) => m.id).sort()).toEqual(["M_SUB1_1", "M_SUB1_2", "M_SUB1_3"]);
  });

  it("supplied-bus handles slack generators and unsupplied buses", () => {
    const slackGrid: Grid = {
      id: "slack-test",
      buses: [
        { id: "b-src", vn_kv: 11 },
        { id: "b-mid", vn_kv: 11 },
        { id: "b-leaf", vn_kv: 11 },
        { id: "b-isolated", vn_kv: 11 },
      ],
      generators: [{ id: "g-slack", bus: "b-src", p_mw: 1, sn_mva: 2, slack: true }],
      lines: [
        { id: "l1", from_bus: "b-src", to_bus: "b-mid", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
        { id: "l2", from_bus: "b-mid", to_bus: "b-leaf", length_km: 1, r_ohm_per_km: 0.1, x_ohm_per_km: 0.1, max_i_ka: 0.4 },
      ],
      loads: [
        { id: "ld-leaf", bus: "b-leaf", p_mw: 0.1 },
        { id: "ld-iso", bus: "b-isolated", p_mw: 0.1 },
      ],
    };

    const supplied = createDiagram(slackGrid, "Mid", { kind: "supplied", bus: "b-mid" });
    expect(diagramView(supplied.grid, supplied.id).buses?.map((b) => b.id).sort()).toEqual(["b-leaf", "b-mid"]);

    const iso = createDiagram(slackGrid, "Iso", { kind: "supplied", bus: "b-isolated" });
    const isoView = diagramView(iso.grid, iso.id);
    expect(isoView.buses?.map((b) => b.id)).toEqual(["b-isolated"]);
    expect(isoView.loads?.map((l) => l.id)).toEqual(["ld-iso"]);
  });

  it("supplied-bus takes positions from the active source diagram when provided", () => {
    const first = createDiagram(factoryGrid, "Copy", { kind: "copy", of: null });
    const moved = moveOnDiagram(first.grid, first.id, new Map([["bus-04kv", { x: 777, y: 888 }]]));
    const second = createDiagram(moved, "Sub", { kind: "supplied", bus: "bus-04kv" }, first.id);
    const view = diagramView(second.grid, second.id);
    expect(view.buses?.find((b) => b.id === "bus-04kv")?.layout?.x).toBe(777);
    expect(view.buses?.find((b) => b.id === "bus-04kv")?.layout?.y).toBe(888);
    expect(moved.buses?.find((b) => b.id === "bus-04kv")?.layout?.x).toBe(150);
  });

  it("renameDiagram and deleteDiagram keep equipment untouched", () => {
    const { grid, id } = createDiagram(factoryGrid, "One", { kind: "copy", of: null });
    const renamed = renameDiagram(grid, id, "Renamed");
    expect(renamed.diagrams?.[0].name).toBe("Renamed");

    const deleted = deleteDiagram(renamed, id);
    expect(deleted.diagrams).toEqual([]);
    expect(deleted.buses).toEqual(factoryGrid.buses);
  });

  it("addToDiagram adds required busbars, optional attached items, and avoids overlaps", () => {
    const { grid, id } = createDiagram(factoryGrid, "Custom", { kind: "empty" });
    // Adding tr-1 must also add bus-11kv and bus-04kv
    const withTr = addToDiagram(grid, id, ["tr-1"], false);
    const v1 = diagramView(withTr, id);
    expect(v1.buses?.map((b) => b.id).sort()).toEqual(["bus-04kv", "bus-11kv"]);
    expect(v1.transformers?.map((t) => t.id)).toEqual(["tr-1"]);

    // Move bus-04kv right onto bus-mcc's Whole network position, then add bus-mcc
    const moved = moveOnDiagram(withTr, id, new Map([["bus-04kv", { x: 600, y: 556 }]]));
    const withMcc = addToDiagram(moved, id, ["bus-mcc"], true);
    const v2 = diagramView(withMcc, id);
    const bus04 = v2.buses?.find((b) => b.id === "bus-04kv")!;
    const busMcc = v2.buses?.find((b) => b.id === "bus-mcc")!;
    expect(busMcc.layout?.y).not.toBe(bus04.layout?.y);
    // Attached load/motor on bus-mcc should also be present
    expect(v2.loads?.some((l) => l.bus === "bus-mcc")).toBe(true);
  });

  it("removeFromDiagram cascades from busbar to connected equipment without touching the network", () => {
    const { grid, id } = createDiagram(factoryGrid, "Full", { kind: "copy", of: null });
    const removed = removeFromDiagram(grid, id, "bus-04kv");
    const view = diagramView(removed, id);
    expect(view.buses?.some((b) => b.id === "bus-04kv")).toBe(false);
    expect(view.transformers).toEqual([]);
    expect(view.loads?.every((l) => l.bus !== "bus-04kv")).toBe(true);
    // Network is completely intact
    expect(removed.buses?.length).toBe(factoryGrid.buses?.length);
    expect(removed.transformers?.length).toBe(factoryGrid.transformers?.length);
  });

  it("missingFrom reports missing node items on shown buses and connections to unshown buses", () => {
    const { grid, id } = createDiagram(factoryGrid, "Only 04kV", { kind: "empty" });
    const withBus = addToDiagram(grid, id, ["bus-04kv"], false);
    const missing = missingFrom(withBus, id);
    // tr-1 + loads/pv/etc attached to bus-04kv are missing
    expect(missing.items.some((item) => item.id === "tr-1")).toBe(true);
    expect(missing.items.some((item) => item.id === "load-main")).toBe(true);
    // cbl-mcc goes from bus-04kv (shown) to bus-mcc (not shown)
    expect(missing.connections).toBe(1);
    expect(isOnDiagram(withBus, id, "bus-04kv")).toBe(true);
    expect(isOnDiagram(withBus, id, "bus-11kv")).toBe(false);
  });

  it("move, rotate, and ELK layout on a diagram never modify element layout", () => {
    const { grid, id } = createDiagram(factoryGrid, "Edit", { kind: "copy", of: null });
    const beforeBus = grid.buses?.find((b) => b.id === "bus-11kv")?.layout;

    const moved = applyDiagramNodeChanges(grid, id, [
      { type: "position", id: "bus-11kv", position: { x: 999, y: 888 }, dragging: false },
    ]);
    const rotated = rotateOnDiagram(moved, id, "tr-1");
    const laidOut = applyDiagramElkLayout(rotated, id, new Map([["bus-11kv", { x: 50, y: 60 }]]));

    const view = diagramView(laidOut, id);
    expect(view.buses?.find((b) => b.id === "bus-11kv")?.layout?.x).toBe(50);
    expect(view.transformers?.find((t) => t.id === "tr-1")?.layout?.rotation).toBe(90);
    expect(laidOut.buses?.find((b) => b.id === "bus-11kv")?.layout).toEqual(beforeBus);
    expect(laidOut.transformers?.find((t) => t.id === "tr-1")?.layout?.rotation ?? 0).toBe(0);
  });

  it("modelKey is unchanged by every diagram operation (v1.0 and v1.1)", () => {
    for (const base of [factoryGrid, plantGrid]) {
      const baseKey = modelKey(base);
      const c = createDiagram(base, "D1", { kind: "copy", of: null });
      expect(modelKey(c.grid)).toBe(baseKey);
      const r = renameDiagram(c.grid, c.id, "D1 renamed");
      expect(modelKey(r)).toBe(baseKey);
      const m = moveOnDiagram(r, c.id, new Map([[base.buses![0].id, { x: 10, y: 20 }]]));
      expect(modelKey(m)).toBe(baseKey);
      const rot = rotateOnDiagram(m, c.id, base.buses![0].id);
      expect(modelKey(rot)).toBe(baseKey);
      const noteId = nextDiagramNoteId(rot);
      const noted = setDiagramAnnotationText(addDiagramAnnotation(rot, c.id, { x: 1, y: 2 }, "Hi", noteId), c.id, noteId, "Updated");
      expect(modelKey(noted)).toBe(baseKey);
      const rem = removeFromDiagram(noted, c.id, base.buses![0].id);
      expect(modelKey(rem)).toBe(baseKey);
      const added = addToDiagram(rem, c.id, [base.buses![0].id], true);
      expect(modelKey(added)).toBe(baseKey);
      const del = deleteDiagram(added, c.id);
      expect(modelKey(del)).toBe(baseKey);
    }
  });

  it("pruneDiagrams drops stale items and returns exact same reference when clean", () => {
    const { grid } = createDiagram(factoryGrid, "D1", { kind: "copy", of: null });
    expect(pruneDiagrams(grid)).toBe(grid);

    const withoutLoad = deleteElement(grid, "load-mcc");
    const pruned = pruneDiagrams(withoutLoad);
    expect(pruned).not.toBe(withoutLoad);
    expect(pruned.diagrams?.[0].items?.some((it) => it.id === "load-mcc")).toBe(false);
    expect(pruneDiagrams(pruned)).toBe(pruned);
  });

  it("1: missingFrom includes items whose busbar is missing and addToDiagram brings them back", () => {
    const broken: Grid = {
      ...factoryGrid,
      schema_version: "1.2",
      diagrams: [
        {
          id: "d1",
          name: "Broken",
          items: [
            { id: "bus-04kv", x: 150, y: 384, width: 690 },
            { id: "tr-1", x: 250, y: 200 },
          ],
        },
      ],
    };
    const missing = missingFrom(broken, "d1");
    expect(missing.items.some((it) => it.id === "tr-1")).toBe(true);

    const restored = addToDiagram(broken, "d1", ["tr-1"], false);
    const view = diagramView(restored, "d1");
    expect(view.buses?.some((b) => b.id === "bus-11kv")).toBe(true);
    expect(view.transformers?.some((t) => t.id === "tr-1")).toBe(true);
  });

  it("2: createDiagram supplied uses source positions only when source holds every included item", () => {
    const partial = createDiagram(factoryGrid, "Partial", { kind: "empty" });
    const withBusOnly = addToDiagram(partial.grid, partial.id, ["bus-04kv"], false);
    const moved = moveOnDiagram(withBusOnly, partial.id, new Map([["bus-04kv", { x: 777, y: 888 }]]));

    const supplied = createDiagram(moved, "Sub", { kind: "supplied", bus: "bus-04kv" }, partial.id);
    const view = diagramView(supplied.grid, supplied.id);
    expect(view.buses?.find((b) => b.id === "bus-04kv")?.layout?.x).toBe(150);
    expect(view.buses?.find((b) => b.id === "bus-04kv")?.layout?.y).toBe(384);
  });

  it("3: rotateOnDiagram with null diagram returns exact same grid for lines and switches", () => {
    expect(rotateOnDiagram(factoryGrid, null, "cbl-mcc")).toBe(factoryGrid);
    expect(rotateOnDiagram(factoryGrid, null, "cb-mcc")).toBe(factoryGrid);
  });

  it("4: createDiagram and addToDiagram take gridToFlow positions when x/y missing while keeping rotation and width", () => {
    const noCoords: Grid = {
      id: "no-coords",
      buses: [
        { id: "b1", vn_kv: 11, layout: { width: 260, rotation: 180 } },
        { id: "b2", vn_kv: 0.4 },
      ],
      loads: [
        { id: "ld-1", bus: "b1", p_mw: 0.2 },
        { id: "ld-2", bus: "b1", p_mw: 0.3, layout: { rotation: 90 } },
      ],
      transformers: [
        {
          id: "tr-a",
          hv_bus: "b1",
          lv_bus: "b2",
          sn_mva: 1,
          vn_hv_kv: 11,
          vn_lv_kv: 0.4,
          vk_percent: 5,
          vkr_percent: 1,
        },
      ],
    };
    const drawn = new Map(gridToFlow(noCoords).nodes.map((n) => [n.id, n.position]));
    expect(drawn.get("ld-2")).toEqual({ x: 400, y: 100 });

    const copied = createDiagram(noCoords, "Copy", { kind: "copy", of: null });
    const copyItems = new Map(copied.grid.diagrams![0].items!.map((it) => [it.id, it]));
    expect(copyItems.get("ld-2")).toEqual({ id: "ld-2", x: 400, y: 100, rotation: 90 });
    expect(copyItems.get("b1")).toEqual({ id: "b1", x: 100, y: 100, rotation: 180, width: 260 });
    expect(copyItems.get("tr-a")).toEqual({ id: "tr-a", x: 250, y: 100, rotation: 0 });

    const empty = createDiagram(noCoords, "Empty", { kind: "empty" });
    const added = addToDiagram(empty.grid, empty.id, ["ld-2"], false);
    const addedItems = new Map(added.diagrams![0].items!.map((it) => [it.id, it]));
    expect(addedItems.get("ld-2")).toEqual({ id: "ld-2", x: 400, y: 100, rotation: 90 });
    expect(addedItems.get("b1")).toEqual({ id: "b1", x: 100, y: 100, rotation: 180, width: 260 });
  });

  it("5: addToDiagram places items relative to moved busbars and puts new busbars below when existing buses moved", () => {
    // 5a: Single-busbar equipment on moved busbar uses spotOnBus, not distant Whole network position
    const d1 = createDiagram(factoryGrid, "D1", { kind: "empty" });
    const withBus04 = addToDiagram(d1.grid, d1.id, ["bus-04kv"], false);
    const movedBus04 = moveOnDiagram(withBus04, d1.id, new Map([["bus-04kv", { x: 900, y: 900 }]]));
    const withLoad = addToDiagram(movedBus04, d1.id, ["load-main"], false);
    const loadPos = diagramView(withLoad, d1.id).loads?.find((l) => l.id === "load-main")?.layout;
    expect(loadPos?.x).toBeGreaterThan(800);
    expect(loadPos?.y).toBeGreaterThan(900);

    // 5b: Transformer on moved busbars goes midway between them, not Whole network position
    const withBus11 = addToDiagram(movedBus04, d1.id, ["bus-11kv"], false);
    const movedBoth = moveOnDiagram(
      withBus11,
      d1.id,
      new Map([
        ["bus-11kv", { x: 500, y: 100 }],
        ["bus-04kv", { x: 500, y: 500 }],
      ]),
    );
    const withTr = addToDiagram(movedBoth, d1.id, ["tr-1"], false);
    const trPos = diagramView(withTr, d1.id).transformers?.find((t) => t.id === "tr-1")?.layout;
    expect(trPos?.x).toBeGreaterThan(500);
    expect(trPos?.y).toBe(289);

    // 5c: Newly added busbar goes below when existing busbar is moved, even if its Whole network position is free
    const d2 = createDiagram(factoryGrid, "D2", { kind: "empty" });
    const with11 = addToDiagram(d2.grid, d2.id, ["bus-11kv"], false);
    const moved11 = moveOnDiagram(with11, d2.id, new Map([["bus-11kv", { x: 800, y: 200 }]]));
    const with04 = addToDiagram(moved11, d2.id, ["bus-04kv"], false);
    const bus04Pos = diagramView(with04, d2.id).buses?.find((b) => b.id === "bus-04kv")?.layout;
    expect(bus04Pos?.x).toBe(800);
    expect(bus04Pos?.y).toBe(330);
  });

  it("6: applyDiagramElkLayout and applyElkLayout return same grid when unchanged and keep unchanged item objects", () => {
    const { grid, id } = createDiagram(factoryGrid, "Layout", { kind: "copy", of: null });
    const view = diagramView(grid, id);
    const widths = busWidths(view);
    const settled = applyDiagramElkLayout(
      grid,
      id,
      new Map(
        grid.diagrams![0].items!.map((it) => [it.id, { x: it.x, y: it.y }]),
      ),
    );
    // Bus widths on copy didn't match busWidths(view), so settle once, then a second pass is a strict no-op
    expect(widths.size).toBeGreaterThan(0);
    const samePos = new Map(settled.diagrams![0].items!.map((it) => [it.id, { x: it.x, y: it.y }]));
    expect(applyDiagramElkLayout(settled, id, samePos)).toBe(settled);

    const oneMoved = applyDiagramElkLayout(settled, id, new Map([["load-main", { x: 123, y: 456 }]]));
    expect(oneMoved).not.toBe(settled);
    expect(oneMoved.diagrams![0].items!.find((it) => it.id === "bus-11kv")).toBe(
      settled.diagrams![0].items!.find((it) => it.id === "bus-11kv"),
    );

    const wholeWidths = busWidths(factoryGrid);
    const wholeWithWidths: Grid = {
      ...factoryGrid,
      buses: factoryGrid.buses!.map((b) => ({ ...b, layout: { ...b.layout, width: wholeWidths.get(b.id) } })),
    };
    const wholeSame = new Map(gridToFlow(wholeWithWidths).nodes.map((n) => [n.id, n.position]));
    expect(applyElkLayout(wholeWithWidths, wholeSame)).toBe(wholeWithWidths);
  });

  it("8: nextId avoids ids of notes on extra diagrams", () => {
    const d = createDiagram(factoryGrid, "Notes", { kind: "empty" });
    const withDiagNote = addDiagramAnnotation(d.grid, d.id, { x: 10, y: 20 }, "Diagram note", "note-1");
    expect(nextId(withDiagNote, "note")).toBe("note-2");
  });
});

describe("store activeDiagram and undo/redo", () => {
  beforeEach(() => {
    useEditor.setState({
      grid: factoryGrid,
      results: null,
      resultKind: null,
      selectedId: null,
      past: [],
      future: [],
      dirty: false,
      activeDiagram: null,
      tool: "bus",
      revision: 0,
      tabs: [{ id: "tab-1", grid: factoryGrid, filePath: null, fileName: "factory.volt.json", dirty: false }],
      activeTabId: "tab-1",
    });
  });

  it("setActiveDiagram bumps revision and clears tool without dirty or undo history", () => {
    const { grid, id } = createDiagram(factoryGrid, "Sub", { kind: "empty" });
    useEditor.setState({ grid, tool: "load", dirty: false, past: [], revision: 1 });

    useEditor.getState().setActiveDiagram(id);
    const s = useEditor.getState();
    expect(s.activeDiagram).toBe(id);
    expect(s.revision).toBe(2);
    expect(s.tool).toBeNull();
    expect(s.dirty).toBe(false);
    expect(s.past).toHaveLength(0);
  });

  it("keeps activeDiagram per tab and resets on replaceGrid", () => {
    const { grid, id } = createDiagram(factoryGrid, "Sub", { kind: "empty" });
    useEditor.setState({ grid });
    useEditor.getState().setActiveDiagram(id);

    const tab2 = useEditor.getState().openTab(plantGrid, { fileName: "plant.volt.json" });
    expect(useEditor.getState().activeDiagram).toBeNull();

    useEditor.getState().switchTab("tab-1");
    expect(useEditor.getState().activeDiagram).toBe(id);

    useEditor.getState().switchTab(tab2);
    expect(useEditor.getState().activeDiagram).toBeNull();

    useEditor.getState().switchTab("tab-1");
    useEditor.getState().replaceGrid(plantGrid, { fileName: "plant.volt.json", clean: true });
    expect(useEditor.getState().activeDiagram).toBeNull();
  });

  it("falls back to null when active diagram is deleted and switches on undo/redo", () => {
    const created = createDiagram(factoryGrid, "Sub", { kind: "copy", of: null });
    useEditor.getState().updateGrid(() => created.grid);
    useEditor.getState().setActiveDiagram(created.id);
    expect(useEditor.getState().activeDiagram).toBe(created.id);

    // Move on diagram, then switch to Whole network, then undo -> returns to diagram
    useEditor.getState().applyNodeChanges([
      { type: "position", id: "bus-11kv", position: { x: 500, y: 200 }, dragging: false },
    ]);
    useEditor.getState().setActiveDiagram(null);
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBe(created.id);

    // Move on Whole network while viewing diagram -> undo -> shows Whole network
    useEditor.getState().setActiveDiagram(null);
    useEditor.getState().applyNodeChanges([
      { type: "position", id: "bus-11kv", position: { x: 700, y: 200 }, dragging: false },
    ]);
    useEditor.getState().setActiveDiagram(created.id);
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBeNull();

    // Deleting active diagram falls back to null; undo restores and shows it
    useEditor.getState().setActiveDiagram(created.id);
    useEditor.getState().updateGrid((g) => deleteDiagram(g, created.id));
    expect(useEditor.getState().activeDiagram).toBeNull();
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBe(created.id);
  });

  it("prunes deleted equipment in edited() so reused ids cannot reappear on old diagrams", () => {
    const created = createDiagram(factoryGrid, "Sub", { kind: "copy", of: null });
    useEditor.getState().updateGrid(() => created.grid);
    useEditor.getState().updateGrid((g) => deleteElement(g, "load-mcc"));
    expect(useEditor.getState().grid.diagrams?.[0].items?.some((it) => it.id === "load-mcc")).toBe(false);

    // Re-add a load with the same id 'load-mcc'
    useEditor.getState().updateGrid((g) => ({
      ...g,
      loads: [...(g.loads ?? []), { id: "load-mcc", bus: "bus-mcc", p_mw: 0.2, q_mvar: 0.05 }],
    }));
    expect(useEditor.getState().grid.diagrams?.[0].items?.some((it) => it.id === "load-mcc")).toBe(false);
  });

  it("9: travel keeps active diagram on model changes (cable undo on diagram, load delete undo on whole network)", () => {
    const created = createDiagram(factoryGrid, "Sub", { kind: "copy", of: null });
    useEditor.getState().updateGrid(() => created.grid);

    // Draw a cable on Diagram 1, then undo -> stays on Diagram 1
    useEditor.getState().setActiveDiagram(created.id);
    useEditor.getState().updateGrid((g) => addLine(g, "bus-11kv", "bus-mcc"));
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBe(created.id);

    // Delete on Whole network a load that is also on Diagram 1, then undo -> stays on Whole network
    useEditor.getState().setActiveDiagram(null);
    useEditor.getState().updateGrid((g) => deleteElement(g, "load-mcc"));
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBeNull();

    // Edit main note while on Whole network, switch to Diagram 1, undo -> switches to Whole network
    useEditor.getState().updateGrid((g) => addAnnotation(g, { x: 20, y: 30 }, "Main", "note-main"));
    const withNote = useEditor.getState().grid;
    expect(withNote.annotations?.length).toBe(1);
    useEditor.getState().setActiveDiagram(created.id);
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBeNull();

    // Edit main note text -> switch to Diagram 1 -> undo -> switches to Whole network
    useEditor.getState().redo();
    useEditor.getState().updateGrid((g) => setAnnotationText(g, "note-main", "Updated"));
    useEditor.getState().setActiveDiagram(created.id);
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBeNull();

    // Create Diagram 2, switch to Diagram 1, undo (loses Diagram 2 -> keeps Diagram 1), redo (gains Diagram 2 -> opens Diagram 2)
    const second = createDiagram(useEditor.getState().grid, "D2", { kind: "empty" });
    useEditor.getState().updateGrid(() => second.grid);
    useEditor.getState().setActiveDiagram(created.id);
    useEditor.getState().undo();
    expect(useEditor.getState().activeDiagram).toBe(created.id);
    useEditor.getState().redo();
    expect(useEditor.getState().activeDiagram).toBe(second.id);
  });

  it("10: travel keeps results and resultKind when doc and modelKey are unchanged", () => {
    const lf: StudyResults = {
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
    const created = createDiagram(factoryGrid, "Sub", { kind: "copy", of: null });
    useEditor.getState().updateGrid(() => created.grid);
    useEditor.getState().setActiveDiagram(created.id);
    useEditor.getState().setResult(lf);

    useEditor.getState().applyNodeChanges([
      { type: "position", id: "bus-11kv", position: { x: 410, y: 210 }, dragging: false },
    ]);
    useEditor.getState().undo();
    expect(useEditor.getState().results).toBe(lf);
    expect(useEditor.getState().resultKind).toBe("load_flow");

    // Changing modelKey clears results on edit and on undo
    useEditor.getState().updateGrid((g) => addLine(g, "bus-11kv", "bus-mcc"));
    expect(useEditor.getState().results).toBeNull();
    useEditor.getState().undo();
    expect(useEditor.getState().results).toBeNull();
    expect(useEditor.getState().resultKind).toBeNull();
  });

  it("11: setActiveDiagram clears selectedId only for notes not on target and skips revision bump when unchanged", () => {
    const created = createDiagram(
      addAnnotation(factoryGrid, { x: 10, y: 10 }, "Main", "note-main"),
      "Sub",
      { kind: "empty" },
    );
    const withDiagNote = addDiagramAnnotation(created.grid, created.id, { x: 20, y: 20 }, "Local", "note-sub");
    useEditor.setState({ grid: withDiagNote, activeDiagram: null, revision: 5 });

    // Same diagram -> no revision bump
    useEditor.getState().setActiveDiagram(null);
    expect(useEditor.getState().revision).toBe(5);

    // Selected main note cleared when switching to extra diagram
    useEditor.getState().select("note-main");
    useEditor.getState().setActiveDiagram(created.id);
    expect(useEditor.getState().selectedId).toBeNull();
    expect(useEditor.getState().revision).toBe(6);

    // Same diagram -> no revision bump
    useEditor.getState().setActiveDiagram(created.id);
    expect(useEditor.getState().revision).toBe(6);

    // Selected diagram note cleared when switching to Whole network
    useEditor.getState().select("note-sub");
    useEditor.getState().setActiveDiagram(null);
    expect(useEditor.getState().selectedId).toBeNull();

    // Selected network equipment NOT on extra diagram stays selected when switching
    useEditor.getState().select("load-main");
    useEditor.getState().setActiveDiagram(created.id);
    expect(useEditor.getState().selectedId).toBe("load-main");
  });

  it("createDiagram skips substation ids, dead substation diagram_ids, and preserves emoji names", () => {
    const weird: Grid = {
      ...factoryGrid,
      substations: [
        { id: "diagram-1", name: "Sub 1", buses: ["bus-04kv"], diagram_id: "diagram-2" },
      ],
    };
    const created = createDiagram(weird, `${"x".repeat(127)}🚀`, { kind: "empty" });
    expect(created.id).toBe("diagram-3");
    const d1 = created.grid.diagrams!.find((d) => d.id === created.id)!;
    expect(Array.from(d1.name)).toHaveLength(128);
    expect(d1.name.endsWith("🚀")).toBe(true);
    expect(() => encodeURIComponent(d1.name)).not.toThrow();

    const dup = createDiagram(created.grid, d1.name, { kind: "empty" });
    const d2 = dup.grid.diagrams!.find((d) => d.id === dup.id)!;
    expect(() => encodeURIComponent(d2.name)).not.toThrow();
    expect(Array.from(d2.name).length).toBeLessThanOrEqual(128);
  });
});
