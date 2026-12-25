import { describe, expect, it } from "vitest";
import plant from "../../../../examples/industrial_plant.volt.json";
import factory from "../../../../examples/factory_substation.volt.json";
import type { Grid } from "./flow";
import { arcFlashKey, modelKey } from "./modelKey";
import type { Overlays } from "../store";
import type { StudyResults } from "./voltgrid";
import {
  BLOCK_H,
  BLOCK_W,
  UNGROUPED_PREFIX,
  areasOf,
  blockOfElement,
  blockWidthForPorts,
  clearOverviewLayout,
  createFromAreas,
  createSubstation,
  moveSubstation,
  openSubstation,
  overviewGeometry,
  overviewGrid,
  pruneSubstations,
  removeSubstation,
  renameSubstation,
  setSubstationBuses,
  substationOfElement,
  substationStatus,
  voltagesOf,
} from "./substations";
import { deleteDiagram } from "./diagrams";

const plantGrid = plant as unknown as Grid;
const factoryGrid = factory as unknown as Grid;

function makeLf(overrides: Partial<StudyResults> = {}): StudyResults {
  return {
    study: "load_flow",
    converged: true,
    solver: "pandapower",
    solver_version: "3.5.6",
    buses: {},
    lines: {},
    transformers: {},
    transformers3w: {},
    short_circuit: {},
    violations: [],
    messages: [],
    ...overrides,
  };
}

function makeSc(overrides: Partial<StudyResults> = {}): StudyResults {
  return {
    study: "short_circuit",
    converged: true,
    solver: "pandapower",
    solver_version: "3.5.6",
    buses: {},
    lines: {},
    transformers: {},
    short_circuit: {},
    violations: [],
    messages: [],
    ...overrides,
  };
}

describe("substations model", () => {
  it("overviewGrid caches per grid, uses unique pseudo-ids, and hides internal equipment", () => {
    const { grid: g1, id: s1 } = createSubstation(factoryGrid, "HV Bay", ["bus-11kv"]);
    const { grid: g2, id: s2 } = createSubstation(g1, "LV Bay", ["bus-04kv", "bus-mcc"]);

    const p1 = overviewGrid(g2);
    const p2 = overviewGrid(g2);
    expect(p1).toBe(p2);
    expect(p1.blocks.size).toBe(2);

    const realIds = new Set([
      ...(g2.buses ?? []).map((b) => b.id),
      ...(g2.substations ?? []).map((s) => s.id),
    ]);
    for (const [nodeId, sub] of p1.blocks) {
      expect(realIds.has(nodeId)).toBe(false);
      expect([s1, s2]).toContain(sub.id);
    }

    // Internal line cbl-mcc (bus-04kv -> bus-mcc) is inside LV Bay, so NOT drawn.
    expect(p1.grid.lines?.some((l) => l.id === "cbl-mcc")).toBe(false);
    // Transformer tr-1 connects HV Bay and LV Bay, so IT IS drawn with ends on the blocks.
    expect(p1.grid.transformers?.map((t) => t.id)).toEqual(["tr-1"]);
    const tr = p1.grid.transformers![0];
    expect(p1.blocks.get(tr.hv_bus)?.id).toBe(s1);
    expect(p1.blocks.get(tr.lv_bus)?.id).toBe(s2);
    // Single-bus equipment inside substations is hidden.
    expect(p1.grid.loads).toEqual([]);
    expect(p1.grid.external_grids).toEqual([]);
  });

  it("overviewGrid groups ungrouped busbars into dashed blocks and ignores unknown ids", () => {
    const malformed: Grid = {
      ...factoryGrid,
      substations: [
        { id: "s1", name: "LV Only", buses: ["bus-04kv", "unknown-bus"], diagram_id: "missing-diag" },
      ],
    };
    const { grid, blocks } = overviewGrid(malformed);
    // s1 (bus-04kv) + 2 separate ungrouped blocks (bus-11kv and bus-mcc, separated by s1)
    expect(blocks.size).toBe(3);
    const ungr = [...blocks.values()].filter((b) => b.ungrouped);
    expect(ungr).toHaveLength(2);
    expect(ungr.every((b) => b.id.startsWith(UNGROUPED_PREFIX))).toBe(true);
    // tr-1 and cbl-mcc connect ungrouped blocks with s1.
    expect(grid.transformers?.map((t) => t.id)).toEqual(["tr-1"]);
    expect(grid.lines?.map((l) => l.id)).toEqual(["cbl-mcc"]);
    // Single-bus equipment (load-main in s1, load-mcc & grid in ungrouped blocks) are inside their blocks.
    expect(grid.loads).toEqual([]);
    expect(grid.external_grids).toEqual([]);
  });

  it("automatic arrangement orders rows by supply distance, puts unconnected last, wraps 12 blocks under 1800px without overlaps", () => {
    // 13 substations: 1 supply substation feeding 12 downstream substations + 1 unconnected substation.
    const buses = [
      { id: "b-sup", vn_kv: 11, layout: { x: 500, y: 0 } },
      ...Array.from({ length: 12 }, (_, i) => ({ id: `b-${i}`, vn_kv: 11, layout: { x: i * 150, y: 300 } })),
      { id: "b-iso", vn_kv: 11, layout: { x: 0, y: 600 } },
    ];
    const grid: Grid = {
      id: "wrap-test",
      buses,
      external_grids: [{ id: "eg", bus: "b-sup", vm_pu: 1 }],
      lines: Array.from({ length: 12 }, (_, i) => ({
        id: `ln-${i}`,
        from_bus: "b-sup",
        to_bus: `b-${i}`,
        length_km: 0.1,
        r_ohm_per_km: 0.1,
        x_ohm_per_km: 0.1,
        max_i_ka: 0.4,
      })),
      substations: [
        { id: "sub-sup", name: "Supply", buses: ["b-sup"] },
        ...Array.from({ length: 12 }, (_, i) => ({ id: `sub-${i}`, name: `Sub ${i}`, buses: [`b-${i}`] })),
        { id: "sub-iso", name: "Isolated", buses: ["b-iso"] },
      ],
    };

    const { grid: ov, blocks } = overviewGrid(grid);
    const posBySub = new Map<string, { x: number; y: number }>();
    for (const b of ov.buses ?? []) {
      const sub = blocks.get(b.id);
      if (sub) posBySub.set(sub.id, { x: b.layout!.x!, y: b.layout!.y! });
    }

    const supPos = posBySub.get("sub-sup")!;
    const isoPos = posBySub.get("sub-iso")!;
    const row1Ys = Array.from({ length: 12 }, (_, i) => posBySub.get(`sub-${i}`)!.y);
    expect(Math.min(...row1Ys)).toBeGreaterThan(supPos.y);
    expect(isoPos.y).toBeGreaterThan(Math.max(...row1Ys));

    const xs = Array.from({ length: 12 }, (_, i) => posBySub.get(`sub-${i}`)!.x);
    const ys = Array.from({ length: 12 }, (_, i) => posBySub.get(`sub-${i}`)!.y);
    const totalWidth = Math.max(...xs) + BLOCK_W - Math.min(...xs);
    const totalHeight = Math.max(...ys) + BLOCK_H - supPos.y;
    expect(totalWidth).toBeLessThan(1800);
    // On a 1040x660 pane with padding, zoom remains readable (>= 0.45).
    const fittedZoom = Math.min(1040 / (totalWidth + 220), 660 / (totalHeight + 120));
    expect(fittedZoom).toBeGreaterThanOrEqual(0.45);

    // No block overlaps.
    const rects = [...posBySub.values()].map((p) => ({ x: p.x, y: p.y, w: BLOCK_W, h: BLOCK_H }));
    for (let i = 0; i < rects.length; i += 1) {
      for (let j = i + 1; j < rects.length; j += 1) {
        const a = rects[i];
        const b = rects[j];
        const overlap = !(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y);
        expect(overlap).toBe(false);
      }
    }
  });

  it("uses stored substation layout, keeps outside equipment non-editable, and handles open/out-of-service wires & switches", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const sub1 = customPlant.substations!.find((s) => s.name === "SUB1")!;
    const moved = moveSubstation(customPlant, sub1.id, { x: 1234, y: 567 });
    const { grid: ov, blocks } = overviewGrid(moved);
    const blockBus = ov.buses!.find((b) => blocks.get(b.id)?.id === sub1.id)!;
    expect(blockBus.layout?.x).toBe(1234);
    expect(blockBus.layout?.y).toBe(567);

    // Check overviewGeometry on industrial plant: CB_COUP is open -> wire.open === true, and clear of blocks.
    const geo = overviewGeometry(customPlant);
    const coup = geo.wires.find((w) => w.elementId === "CB_COUP");
    expect(coup?.open).toBe(true);
    expect(coup?.switches.length).toBe(1);

    // Switches near blocks are never half-hidden by any block rect.
    const blockRects = ov.buses!
      .filter((b) => blocks.has(b.id))
      .map((b) => ({ x: b.layout!.x!, y: b.layout!.y!, w: BLOCK_W, h: BLOCK_H }));
    for (const wire of geo.wires) {
      for (const sw of wire.switches) {
        for (const br of blockRects) {
          const inside = sw.x >= br.x - 18 && sw.x <= br.x + br.w + 18 && sw.y >= br.y - 18 && sw.y <= br.y + br.h + 18;
          expect(inside).toBe(false);
        }
      }
    }

    // Out-of-service line between substations also looks open.
    const oosGrid: Grid = {
      ...customPlant,
      lines: customPlant.lines!.map((ln) => (ln.id === "L_SUB1" ? { ...ln, in_service: false } : ln)),
    };
    const oosGeo = overviewGeometry(oosGrid);
    expect(oosGeo.wires.find((w) => w.elementId === "L_SUB1")?.open).toBe(true);
  });

  it("substationStatus follows all LF, SC, Arc, stale, unchecked, no-supply, and out-of-service rules", () => {
    const base: Grid = {
      id: "status-test",
      buses: [
        { id: "b1", name: "SUB1 11 kV", vn_kv: 11, in_service: true },
        { id: "b2", name: "SUB1 MCC-2", vn_kv: 0.4, in_service: true },
        { id: "b3", name: "SUB2 Bus", vn_kv: 0.4, in_service: true },
        { id: "b_off", name: "Off Bus", vn_kv: 0.4, in_service: false },
      ],
      transformers: [
        {
          id: "T1",
          name: "Transformer T1",
          hv_bus: "b1",
          lv_bus: "b2",
          sn_mva: 1,
          vn_hv_kv: 11,
          vn_lv_kv: 0.4,
          vk_percent: 5,
          vkr_percent: 1,
        },
      ],
      lines: [
        {
          id: "L_TIE",
          name: "Tie Cable",
          from_bus: "b2",
          to_bus: "b3",
          length_km: 0.1,
          r_ohm_per_km: 0.1,
          x_ohm_per_km: 0.1,
          max_i_ka: 0.4,
        },
      ],
      switches: [
        { id: "CB1", name: "CB1", bus: "b1", element_type: "transformer", element: "T1", closed: true, rated_breaking_ka: 25 },
        { id: "CB_NR", name: "CB_NR", bus: "b2", element_type: "line", element: "L_TIE", closed: true },
      ],
      substations: [
        { id: "s1", name: "SUB1", buses: ["b1", "b2"] },
        { id: "s2", name: "SUB2", buses: ["b3"] },
        { id: "s_empty", name: "Empty", buses: [] },
        { id: "s_off", name: "Off", buses: ["b_off"] },
      ],
    };

    const sub1 = base.substations![0];
    const sub2 = base.substations![1];
    const emptySub = base.substations![2];
    const offSub = base.substations![3];

    // No busbars / out of service / not checked
    expect(substationStatus(base, {}, "lf", emptySub)).toMatchObject({ kind: "off", text: "No busbars" });
    expect(substationStatus(base, {}, "lf", offSub)).toMatchObject({ kind: "off", text: "Out of service" });
    expect(substationStatus(base, {}, "lf", sub1)).toMatchObject({ kind: "unchecked", text: "Not checked" });
    expect(substationStatus(base, {}, "build", sub1)).toMatchObject({ kind: "unchecked", text: "Not checked" });

    // Stale results
    const staleOverlays: Overlays = { load_flow: { key: "other", data: makeLf() } };
    expect(substationStatus(base, staleOverlays, "lf", sub1)).toMatchObject({ kind: "stale", text: "Results out of date" });

    const key = modelKey(base);

    // No supply (missing/NaN/0 vm_pu)
    const noSupply = makeLf({
      buses: { b1: { vm_pu: 1.0, va_degree: 0 }, b2: { vm_pu: 0, va_degree: 0 }, b3: { vm_pu: 1.0, va_degree: 0 } },
      transformers: { T1: { loading_percent: 50, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 } },
      lines: { L_TIE: { loading_percent: 40, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 } },
    });
    const stNoSupply = substationStatus(base, { load_flow: { key, data: noSupply } }, "lf", sub1);
    expect(stNoSupply.kind).toBe("critical");
    expect(stNoSupply.text).toContain("No supply");
    expect(stNoSupply.text).toContain("SUB1 MCC-2");

    // Critical beats warning; largest excess wins; cross-substation element counts for both
    const bothProblems = makeLf({
      buses: { b1: { vm_pu: 1.0, va_degree: 0 }, b2: { vm_pu: 0.921, va_degree: 0 }, b3: { vm_pu: 1.0, va_degree: 0 } },
      transformers: { T1: { loading_percent: 104, i_ka: 0.2, p_from_mw: 0.5, q_from_mvar: 0, p_to_mw: -0.5, q_to_mvar: 0 } },
      lines: { L_TIE: { loading_percent: 85, i_ka: 0.2, p_from_mw: 0.2, q_from_mvar: 0, p_to_mw: -0.2, q_to_mvar: 0 } },
    });
    const stWorst = substationStatus(base, { load_flow: { key, data: bothProblems } }, "build", sub1);
    expect(stWorst.kind).toBe("critical");
    expect(stWorst.text).toBe("Transformer T1 104 %");
    expect(stWorst.elementId).toBe("T1");
    expect(stWorst.problems.map((p) => p.elementId)).toEqual(["T1", "b2", "L_TIE"]);
    // L_TIE warning counts for SUB2 too
    expect(substationStatus(base, { load_flow: { key, data: bothProblems } }, "lf", sub2)).toMatchObject({
      kind: "warning",
      text: "Tie Cable 85 %",
      elementId: "L_TIE",
    });

    // Item in service without result -> "n not checked" instead of "Within limits"
    const missingLineRes = makeLf({
      buses: { b1: { vm_pu: 1, va_degree: 0 }, b2: { vm_pu: 1, va_degree: 0 }, b3: { vm_pu: 1, va_degree: 0 } },
      transformers: { T1: { loading_percent: 50, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 } },
    });
    expect(substationStatus(base, { load_flow: { key, data: missingLineRes } }, "lf", sub1)).toMatchObject({
      kind: "unchecked",
      text: "1 not checked",
      unchecked: 1,
    });

    // All fine -> "Within limits"
    const allOk = makeLf({
      buses: { b1: { vm_pu: 1, va_degree: 0 }, b2: { vm_pu: 0.99, va_degree: 0 }, b3: { vm_pu: 1, va_degree: 0 } },
      transformers: { T1: { loading_percent: 50, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 } },
      lines: { L_TIE: { loading_percent: 50, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 } },
    });
    expect(substationStatus(base, { load_flow: { key, data: allOk } }, "lf", sub1)).toMatchObject({
      kind: "ok",
      text: "Within limits",
    });

    // Short-circuit mode: breaker duty, unrated breaker -> not checked; no breakers -> No breakers to check
    const scData = makeSc({ short_circuit: { b1: { ikss_ka: 27.5 }, b2: { ikss_ka: 10 }, b3: { ikss_ka: 10 } } });
    const stSc1 = substationStatus(base, { short_circuit: { key, data: scData } }, "sc", sub1);
    expect(stSc1).toMatchObject({ kind: "critical", text: "CB1 110 % of breaking capacity", elementId: "CB1", unchecked: 1 });
    expect(substationStatus(base, { short_circuit: { key, data: scData } }, "sc", sub2)).toMatchObject({
      kind: "unchecked",
      text: "No breakers to check",
    });

    // Arc-flash mode
    const stArc = substationStatus(
      base,
      { arc_flash: { key: arcFlashKey(base), data: [{ bus_id: "b1", incident_energy_cal_cm2: 45 }, { bus_id: "b2", incident_energy_cal_cm2: 4 }] } },
      "arc",
      sub1,
    );
    expect(stArc).toMatchObject({ kind: "critical", text: "SUB1 11 kV 45.0 cal/cm²", elementId: "b1" });
  });

  it("voltagesOf formats distinct levels highest first", () => {
    const { grid, id } = createSubstation(plantGrid, "SUB1", ["SUB1_04", "SUB1_MCC1", "SUB1_11"]);
    const sub = grid.substations!.find((s) => s.id === id)!;
    expect(voltagesOf(grid, sub)).toBe("11 / 0.4 kV");
    expect(voltagesOf(grid, { id: "empty", name: "Empty", buses: ["does-not-exist"] })).toBe("");
  });

  it("pure edits preserve references on no-op, enforce schema 1.2, unique names/ids, and single substation per bus", () => {
    const baseKey = modelKey(plantGrid);
    const areas = areasOf(plantGrid);
    expect(areas.length).toBe(14);
    expect(areas.find((a) => a.zone === "SUB1")?.count).toBe(5);

    const withAreas = createFromAreas(plantGrid, ["SUB1", "SUB2"]);
    expect(withAreas.schema_version).toBe("1.2");
    expect(withAreas.substations?.length).toBe(2);
    expect(modelKey(withAreas)).toBe(baseKey);
    // Creating from already-claimed areas is a no-op returning same grid reference.
    expect(createFromAreas(withAreas, ["SUB1"])).toBe(withAreas);
    expect(areasOf(withAreas).some((a) => a.zone === "SUB1")).toBe(false);

    // Explicitly passing a busbar already in SUB1 moves it to the new substation.
    const movedBus = createSubstation(withAreas, "SUB1", ["SUB1_11"]);
    expect(movedBus.grid.substations?.find((s) => s.id === movedBus.id)?.name).toBe("SUB1 2");
    expect(movedBus.grid.substations?.find((s) => s.name === "SUB1")?.buses).not.toContain("SUB1_11");

    // Rename, move, clearOverviewLayout, setSubstationBuses, removeSubstation
    const renamed = renameSubstation(movedBus.grid, movedBus.id, "SUB1");
    expect(renamed.substations?.find((s) => s.id === movedBus.id)?.name).toBe("SUB1 2");
    expect(renameSubstation(movedBus.grid, movedBus.id, "SUB1 2")).toBe(movedBus.grid);

    const pos = moveSubstation(renamed, movedBus.id, { x: 100, y: 200 });
    expect(moveSubstation(pos, movedBus.id, { x: 100, y: 200 })).toBe(pos);
    const cleared = clearOverviewLayout(pos);
    expect(cleared.substations?.every((s) => s.layout == null)).toBe(true);
    expect(clearOverviewLayout(cleared)).toBe(cleared);

    const reassigned = setSubstationBuses(cleared, movedBus.id, ["SUB1_04"]);
    expect(reassigned.substations?.find((s) => s.name === "SUB1")?.buses).not.toContain("SUB1_04");
    expect(setSubstationBuses(reassigned, movedBus.id, ["SUB1_04"])).toBe(reassigned);

    const open1 = openSubstation(withAreas, withAreas.substations![0].id);
    expect(open1.diagramId).toBeTruthy();
    expect(open1.grid.substations![0].diagram_id).toBe(open1.diagramId);
    // Second open returns exact same grid and diagramId.
    const open2 = openSubstation(open1.grid, open1.grid.substations![0].id);
    expect(open2.grid).toBe(open1.grid);
    expect(open2.diagramId).toBe(open1.diagramId);

    // removeSubstation keeps equipment and diagram.
    const ungrouped = removeSubstation(open1.grid, open1.grid.substations![0].id);
    expect(ungrouped.diagrams?.some((d) => d.id === open1.diagramId)).toBe(true);
    expect(ungrouped.buses?.length).toBe(plantGrid.buses?.length);
    expect(removeSubstation(ungrouped, "non-existent")).toBe(ungrouped);

    // Empty substation gives empty diagram.
    const emptyCreated = createSubstation(ungrouped, "Empty", []);
    const emptyOpened = openSubstation(emptyCreated.grid, emptyCreated.id);
    const emptyDiag = emptyOpened.grid.diagrams?.find((d) => d.id === emptyOpened.diagramId);
    expect(emptyDiag?.items).toEqual([]);
  });

  it("pruneSubstations drops deleted busbars and dead diagram_id while keeping empty substations", () => {
    const { grid, id } = createSubstation(factoryGrid, "LV", ["bus-04kv"]);
    const opened = openSubstation(grid, id);
    expect(pruneSubstations(opened.grid)).toBe(opened.grid);

    const withoutDiag = deleteDiagram(opened.grid, opened.diagramId!);
    const withoutBus: Grid = {
      ...withoutDiag,
      buses: withoutDiag.buses!.filter((b) => b.id !== "bus-04kv"),
    };
    const pruned = pruneSubstations(withoutBus);
    expect(pruned.substations?.length).toBe(1);
    expect(pruned.substations![0].buses).toEqual([]);
    expect(pruned.substations![0].diagram_id).toBeNull();
    expect(pruneSubstations(pruned)).toBe(pruned);
  });

  it("substationOfElement returns substation only when all busbars belong to it", () => {
    const { grid } = createSubstation(factoryGrid, "LV", ["bus-04kv", "bus-mcc"]);
    expect(substationOfElement(grid, "load-main")?.name).toBe("LV");
    expect(substationOfElement(grid, "cbl-mcc")?.name).toBe("LV");
    expect(substationOfElement(grid, "tr-1")).toBeNull();
    expect(substationOfElement(grid, "bus-11kv")).toBeNull();
  });

  it("Item 1 & 109: non-converged load flow reports 'Did not converge' and short circuit reports 'Study not completed' with tooltip", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const key = modelKey(customPlant);
    const failedLf = makeLf({ converged: false, buses: {}, lines: {}, transformers: {} });
    const failedSc = makeSc({
      converged: false,
      short_circuit: {},
      messages: ["Short-circuit calculation missing s_sc_max_mva for external grid(s): grid1, grid2."],
    });

    for (const sub of customPlant.substations!) {
      expect(substationStatus(customPlant, { load_flow: { key, data: failedLf } }, "lf", sub)).toMatchObject({
        kind: "unchecked",
        text: "Did not converge",
      });
      expect(substationStatus(customPlant, { short_circuit: { key, data: failedSc } }, "sc", sub)).toMatchObject({
        kind: "unchecked",
        text: "Study not completed",
        tooltip: "Short-circuit calculation missing s_sc_max_mva for external grid(s): grid1, grid2.",
      });
    }
  });

  it("Item 2: merges overlay violations with element name and unit, no duplicates, touching both ends", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const mvSecA = customPlant.substations!.find((s) => s.name === "MV-SecA")!;
    const sub3 = customPlant.substations!.find((s) => s.name === "SUB3")!;
    const key = modelKey(customPlant);

    // Populate healthy vm_pu and loadings for all buses/branches
    const buses: NonNullable<StudyResults["buses"]> = {};
    for (const b of customPlant.buses ?? []) buses[b.id] = { vm_pu: 1.0, va_degree: 0 };
    const lines: NonNullable<StudyResults["lines"]> = {};
    for (const l of customPlant.lines ?? []) {
      lines[l.id] = { loading_percent: 30, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 };
    }
    const transformers: NonNullable<StudyResults["transformers"]> = {};
    for (const t of customPlant.transformers ?? []) {
      transformers[t.id] = { loading_percent: 30, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 };
    }

    const lf = makeLf({
      buses,
      lines,
      transformers,
      violations: [
        {
          rule: "load_flow.breaker_loading_percent",
          element: "CB_SUB3_FDR",
          severity: "critical",
          value: 142.4,
          limit: 100,
          message: "Breaker carries 7 A, above its rated current of 5 A.",
        },
        // Duplicate violation for same element with lower severity should not create a second entry
        {
          rule: "load_flow.breaker_loading_percent",
          element: "CB_SUB3_FDR",
          severity: "warning",
          value: 110,
          limit: 100,
          message: "Warning",
        },
        // Violation with missing/unknown element belongs to no substation
        {
          rule: "load_flow.bus_voltage_pu",
          element: "not-in-any-substation",
          severity: "critical",
          value: 0.8,
          limit: 0.93,
          message: "Unknown",
        },
      ],
    });

    const sw = customPlant.switches!.find((s) => s.id === "CB_SUB3_FDR")!;
    const expectedName = sw.name || sw.id;
    const stMv = substationStatus(customPlant, { load_flow: { key, data: lf } }, "lf", mvSecA);
    const stSub3 = substationStatus(customPlant, { load_flow: { key, data: lf } }, "lf", sub3);

    expect(stMv.kind).toBe("critical");
    expect(stMv.text).toContain(expectedName);
    expect(stMv.text).toContain("142 %");
    expect(stMv.problems.filter((p) => p.elementId === "CB_SUB3_FDR")).toHaveLength(1);

    expect(stSub3.kind).toBe("critical");
    expect(stSub3.text).toContain(expectedName);
    expect(stSub3.text).toContain("142 %");
    expect(stSub3.problems.filter((p) => p.elementId === "CB_SUB3_FDR")).toHaveLength(1);
  });

  it("Items 3 & 4: short circuit checks makingUnchecked, min case, and non-3ph fault qualification", () => {
    const base: Grid = {
      id: "sc-rules",
      buses: [{ id: "b1", name: "Bus 1", vn_kv: 11 }],
      switches: [
        {
          id: "cb1",
          name: "Main CB",
          bus: "b1",
          element_type: "bus",
          element: "b1",
          rated_breaking_ka: 25,
          rated_making_ka: 63,
        },
      ],
      substations: [{ id: "s1", name: "Sub 1", buses: ["b1"] }],
    };
    const sub = base.substations![0];
    const key = modelKey(base);

    // Item 3: 1ph fault gives no ip_ka -> makingUnchecked=true -> must NOT say Within limits
    const sc1phNoIp = makeSc({
      fault: "1ph",
      case: "max",
      short_circuit: { b1: { ikss_ka: 10, ip_ka: null } },
    });
    const st1 = substationStatus(base, { short_circuit: { key, data: sc1phNoIp } }, "sc", sub);
    expect(st1.kind).toBe("unchecked");
    expect(st1.text).toBe("1 not checked");
    expect(st1.unchecked).toBe(1);

    // Breaking problem still reported alongside unchecked making
    const sc1phFail = makeSc({
      fault: "1ph",
      case: "max",
      short_circuit: { b1: { ikss_ka: 30, ip_ka: null } },
    });
    const stFail = substationStatus(base, { short_circuit: { key, data: sc1phFail } }, "sc", sub);
    expect(stFail.kind).toBe("critical");
    expect(stFail.text).toBe("Main CB 120 % of breaking capacity");
    expect(stFail.unchecked).toBe(1);

    // Item 4: case 'min' with no problems -> 'Minimum fault level only' (unchecked); problems still shown
    const scMinOk = makeSc({
      fault: "3ph",
      case: "min",
      short_circuit: { b1: { ikss_ka: 10, ip_ka: 25 } },
    });
    expect(substationStatus(base, { short_circuit: { key, data: scMinOk } }, "sc", sub)).toMatchObject({
      kind: "unchecked",
      text: "Minimum fault level only",
    });

    const scMinFail = makeSc({
      fault: "3ph",
      case: "min",
      short_circuit: { b1: { ikss_ka: 28, ip_ka: 25 } },
    });
    expect(substationStatus(base, { short_circuit: { key, data: scMinFail } }, "sc", sub)).toMatchObject({
      kind: "critical",
      text: "Main CB 112 % of breaking capacity",
    });

    // Item 4: non-3ph max case qualifies all-clear
    const sc1phMaxOk = makeSc({
      fault: "1ph",
      case: "max",
      short_circuit: { b1: { ikss_ka: 10, ip_ka: 25 } },
    });
    expect(substationStatus(base, { short_circuit: { key, data: sc1phMaxOk } }, "sc", sub)).toMatchObject({
      kind: "ok",
      text: "Within limits (1-phase fault)",
    });

    const sc2phMaxOk = makeSc({
      fault: "2ph",
      case: "max",
      short_circuit: { b1: { ikss_ka: 10, ip_ka: 25 } },
    });
    expect(substationStatus(base, { short_circuit: { key, data: sc2phMaxOk } }, "sc", sub)).toMatchObject({
      kind: "ok",
      text: "Within limits (2-phase fault)",
    });
  });

  it("Items 5 & 7: 3W transformer keeps winding breakers separate and out-of-service trafos draw open", () => {
    const grid3w: Grid = {
      id: "t3w-overview",
      buses: [
        { id: "b-hv", name: "HV", vn_kv: 33 },
        { id: "b-mv", name: "MV", vn_kv: 11 },
        { id: "b-lv", name: "LV", vn_kv: 0.4 },
      ],
      external_grids: [{ id: "eg", bus: "b-hv", vm_pu: 1 }],
      transformers3w: [
        {
          id: "T3W1",
          name: "3W Trafo",
          hv_bus: "b-hv",
          mv_bus: "b-mv",
          lv_bus: "b-lv",
          sn_hv_mva: 10,
          sn_mv_mva: 10,
          sn_lv_mva: 5,
          vn_hv_kv: 33,
          vn_mv_kv: 11,
          vn_lv_kv: 0.4,
          vk_hv_percent: 10,
          vk_mv_percent: 8,
          vk_lv_percent: 12,
          vkr_hv_percent: 0.5,
          vkr_mv_percent: 0.4,
          vkr_lv_percent: 0.6,
        },
      ],
      switches: [
        { id: "Qh", name: "Qh", bus: "b-hv", element_type: "transformer3w", element: "T3W1", closed: true },
        { id: "Qm", name: "Qm", bus: "b-mv", element_type: "transformer3w", element: "T3W1", closed: false },
      ],
      substations: [{ id: "sub-a", name: "Sub A", buses: ["b-hv", "b-mv"] }],
    };

    const geo = overviewGeometry(grid3w);
    const hvLead = geo.wires.find((w) => w.id === "connection-T3W1-hv")!;
    const mvLead = geo.wires.find((w) => w.id === "connection-T3W1-mv")!;
    const lvLead = geo.wires.find((w) => w.id === "connection-T3W1-lv")!;

    expect(hvLead.open).toBe(false);
    expect(hvLead.switches.map((s) => s.id)).toEqual(["Qh"]);
    expect(mvLead.open).toBe(true);
    expect(mvLead.switches.map((s) => s.id)).toEqual(["Qm"]);
    expect(lvLead.open).toBe(false);
    expect(lvLead.switches).toEqual([]);

    // Item 7: out-of-service 2W and 3W transformers draw open leads
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const oosPlant: Grid = {
      ...customPlant,
      transformers: customPlant.transformers!.map((t) => (t.id === "T1" ? { ...t, in_service: false } : t)),
    };
    const oosGeo = overviewGeometry(oosPlant);
    expect(oosGeo.wires.find((w) => w.id === "connection-T1-hv")?.open).toBe(true);
    expect(oosGeo.wires.find((w) => w.id === "connection-T1-lv")?.open).toBe(true);

    const oos3w: Grid = {
      ...grid3w,
      transformers3w: grid3w.transformers3w!.map((t) => ({ ...t, in_service: false })),
    };
    const oos3wGeo = overviewGeometry(oos3w);
    expect(oos3wGeo.wires.find((w) => w.id === "connection-T3W1-hv")?.open).toBe(true);
    expect(oos3wGeo.wires.find((w) => w.id === "connection-T3W1-lv")?.open).toBe(true);
  });

  it("Item 8: tie line open at both ends or isolated on converged LF is not counted as unchecked", () => {
    const tieGrid: Grid = {
      id: "tie-open",
      buses: [
        { id: "b1", name: "Bus 1", vn_kv: 11 },
        { id: "b2", name: "Bus 2", vn_kv: 11 },
      ],
      lines: [
        {
          id: "L_TIE",
          name: "Open Tie",
          from_bus: "b1",
          to_bus: "b2",
          length_km: 0.2,
          r_ohm_per_km: 0.1,
          x_ohm_per_km: 0.1,
          max_i_ka: 0.4,
        },
      ],
      switches: [
        { id: "cb1", bus: "b1", element_type: "line", element: "L_TIE", closed: false },
        { id: "cb2", bus: "b2", element_type: "line", element: "L_TIE", closed: false },
      ],
      substations: [
        { id: "s1", name: "Sub 1", buses: ["b1"] },
        { id: "s2", name: "Sub 2", buses: ["b2"] },
      ],
    };
    const key = modelKey(tieGrid);
    const lf = makeLf({
      buses: { b1: { vm_pu: 1.0, va_degree: 0 }, b2: { vm_pu: 1.0, va_degree: 0 } },
      lines: {},
    });
    expect(substationStatus(tieGrid, { load_flow: { key, data: lf } }, "lf", tieGrid.substations![0])).toMatchObject({
      kind: "ok",
      text: "Within limits",
      unchecked: 0,
    });
    expect(substationStatus(tieGrid, { load_flow: { key, data: lf } }, "lf", tieGrid.substations![1])).toMatchObject({
      kind: "ok",
      text: "Within limits",
      unchecked: 0,
    });
  });

  it("Items 18, 35, 36: setSubstationBuses order-insensitive, pruneSubstations deduplicates across substations, emoji names preserved", () => {
    // Item 18: reversed order is a no-op returning same grid reference
    const { grid: g1, id: s1 } = createSubstation(factoryGrid, "LV", ["bus-04kv", "bus-mcc"]);
    expect(setSubstationBuses(g1, s1, ["bus-mcc", "bus-04kv"])).toBe(g1);

    // Item 35: duplicate bus across two substations stays in the first substation
    const dupGrid: Grid = {
      ...factoryGrid,
      substations: [
        { id: "s1", name: "First", buses: ["bus-04kv"] },
        { id: "s2", name: "Second", buses: ["bus-04kv", "bus-mcc"] },
      ],
    };
    const repaired = pruneSubstations(dupGrid);
    expect(repaired).not.toBe(dupGrid);
    expect(repaired.substations![0].buses).toEqual(["bus-04kv"]);
    expect(repaired.substations![1].buses).toEqual(["bus-mcc"]);
    expect(pruneSubstations(repaired)).toBe(repaired);

    // allSubstationStatuses & voltagesOf also respect first claim even before prune
    expect(voltagesOf(dupGrid, dupGrid.substations![1])).toBe("0.4 kV");

    // Item 36: 127 chars + emoji does not split surrogate pair
    const longEmoji = `${"a".repeat(127)}🚀`;
    const c1 = createSubstation(factoryGrid, longEmoji, []);
    const sub1 = c1.grid.substations!.find((s) => s.id === c1.id)!;
    expect(Array.from(sub1.name)).toHaveLength(128);
    expect(sub1.name.endsWith("🚀")).toBe(true);
    expect(/[\uD800-\uDFFF]/.test(sub1.name.replace(/\uD83D\uDE80/g, ""))).toBe(false);

    // Collision suffix on 126-char + emoji keeps valid UTF-16
    const nearLimitEmoji = `${"a".repeat(126)}🚀`;
    const gA = createSubstation(factoryGrid, nearLimitEmoji, []);
    const gB = createSubstation(gA.grid, nearLimitEmoji, []);
    const subB = gB.grid.substations!.find((s) => s.id === gB.id)!;
    expect(() => encodeURIComponent(subB.name)).not.toThrow();
    expect(Array.from(subB.name).length).toBeLessThanOrEqual(128);
  });

  it("Items 32 & 33: id generators skip substation ids and dead substation references", () => {
    const weird: Grid = {
      ...factoryGrid,
      substations: [
        { id: "diagram-1", name: "Weird 1", buses: ["bus-99"] },
        { id: "bus-4", name: "Weird 2", buses: ["bus-04kv"], diagram_id: "diagram-2" },
      ],
    };
    const opened = openSubstation(weird, "diagram-1");
    expect(opened.diagramId).toBe("diagram-3");
  });

  it("101: ungrouped busbars merge by connectivity (ignoring open/OOS) without passing through substations", () => {
    // Only SUB1 grouped -> rest of plant is connected into a single ungrouped block (49 busbars),
    // and leaving out SUB10 only -> SUB10's 4 busbars form one ungrouped block named "Not grouped".
    const allZones = areasOf(plantGrid).map((a) => a.zone);
    const onlySub1 = createFromAreas(plantGrid, ["SUB1"]);
    const ov1 = overviewGrid(onlySub1);
    const ungr1 = [...ov1.blocks.values()].filter((b) => b.ungrouped);
    expect(ungr1).toHaveLength(1);
    expect(ungr1[0].name).toBe("Not grouped");
    expect(ungr1[0].buses).toHaveLength(49);
    expect(voltagesOf(onlySub1, ungr1[0])).toBe("33 / 11 / 0.4 kV");

    // Open coupler & out-of-service branch still stay merged in ungrouped component
    const oosCoupler: Grid = {
      ...onlySub1,
      switches: onlySub1.switches!.map((sw) => (sw.id === "CB_COUP" ? { ...sw, closed: false } : sw)),
      lines: onlySub1.lines!.map((ln) => (ln.id === "L_SUB10" ? { ...ln, in_service: false } : ln)),
    };
    const ovOos = overviewGrid(oosCoupler);
    expect([...ovOos.blocks.values()].filter((b) => b.ungrouped)).toHaveLength(1);

    // Leaving out SUB10 gives one ungrouped block for SUB10's 4 busbars
    const withoutSub10 = createFromAreas(plantGrid, allZones.filter((z) => z !== "SUB10"));
    const ov10 = overviewGrid(withoutSub10);
    const ungr10 = [...ov10.blocks.values()].filter((b) => b.ungrouped);
    expect(ungr10).toHaveLength(1);
    expect(ungr10[0].buses?.sort()).toEqual(["SUB10_04", "SUB10_11", "SUB10_MCC1", "SUB10_MCC2"].sort());
    expect(ungr10[0].id).toBe(`${UNGROUPED_PREFIX}SUB10_04`);

    // Single ungrouped busbar uses busbar's name if present, else "Not grouped"
    const withoutHvA = createFromAreas(plantGrid, allZones.filter((z) => z !== "HV-SecA"));
    const ungrHvA = [...overviewGrid(withoutHvA).blocks.values()].find((b) => b.ungrouped)!;
    expect(ungrHvA.name).toBe("33 kV Busbar A");

    const unnamedGrid: Grid = {
      id: "unnamed",
      buses: [{ id: "b1", vn_kv: 11 }, { id: "b2", vn_kv: 11 }],
      substations: [{ id: "s1", name: "S1", buses: ["b1"] }],
    };
    const ungrUnnamed = [...overviewGrid(unnamedGrid).blocks.values()].find((b) => b.ungrouped)!;
    expect(ungrUnnamed.name).toBe("Not grouped");

    // blockOfElement finds element in ungrouped block and pruneSubstations drops __ungrouped__: ids
    expect(blockOfElement(withoutSub10, "TSUB10")?.id).toBe(ungr10[0].id);
    expect(blockOfElement(withoutSub10, "L_SUB10")).toBeNull();
    const polluted: Grid = { ...withoutSub10, substations: [...(withoutSub10.substations ?? []), { id: `${UNGROUPED_PREFIX}SUB10_04`, name: "Bad", buses: ["SUB10_04"] }] };
    expect(pruneSubstations(polluted).substations!.some((s) => s.id.startsWith(UNGROUPED_PREFIX))).toBe(false);
  });

  it("102: blockWidthForPorts keeps >= 220px and widens above 13 ports", () => {
    expect(blockWidthForPorts(1)).toBe(220);
    expect(blockWidthForPorts(13)).toBe(220);
    expect(blockWidthForPorts(14)).toBe(232);
    expect(blockWidthForPorts(30)).toBe(24 + 29 * 16);
  });

  it("104 & 111: SubstationProblem keeps name/quantity/value separate, keeps both loading and voltage drop on one cable, and preserves Unicode minus", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const key = modelKey(customPlant);
    const sub1 = customPlant.substations!.find((s) => s.name === "SUB1")!;
    const mvSecA = customPlant.substations!.find((s) => s.name === "MV-SecA")!;

    const buses: NonNullable<StudyResults["buses"]> = {};
    for (const b of customPlant.buses ?? []) buses[b.id] = { vm_pu: 1.0, va_degree: 0 };
    const lines: NonNullable<StudyResults["lines"]> = {};
    for (const l of customPlant.lines ?? []) {
      lines[l.id] = { loading_percent: l.id === "L_SUB1_MCC1" ? 85 : 30, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 };
    }
    const transformers: NonNullable<StudyResults["transformers"]> = {};
    for (const t of customPlant.transformers ?? []) {
      transformers[t.id] = { loading_percent: 30, i_ka: 0.1, p_from_mw: 0.1, q_from_mvar: 0, p_to_mw: -0.1, q_to_mvar: 0 };
    }

    const lf = makeLf({
      buses,
      lines,
      transformers,
      violations: [
        {
          rule: "load_flow.voltage_drop_percent",
          element: "L_SUB1_MCC1",
          severity: "warning",
          value: 6.0,
          limit: 5.0,
          message: "Voltage drop exceeded",
        },
        {
          rule: "load_flow.generator_q_limit",
          element: "GEN1",
          severity: "warning",
          value: -3.01,
          limit: -0.5,
          message: "Generator absorbing reactive power",
        },
      ],
    });

    const stSub1 = substationStatus(customPlant, { load_flow: { key, data: lf } }, "lf", sub1);
    const lProblems = stSub1.problems.filter((p) => p.elementId === "L_SUB1_MCC1");
    expect(lProblems).toHaveLength(2);
    expect(lProblems.find((p) => p.quantity === "loading")?.text).toMatch(/85 %$/);
    expect(lProblems.find((p) => p.quantity === "voltage drop")).toMatchObject({
      quantity: "voltage drop",
      value: "6.0 %",
      text: expect.stringContaining("voltage drop 6.0 %"),
    });

    const stMv = substationStatus(customPlant, { load_flow: { key, data: lf } }, "lf", mvSecA);
    const genProb = stMv.problems.find((p) => p.elementId === "GEN1")!;
    expect(genProb.value).toBe("−3.01 Mvar");
    expect(genProb.text).toContain("−3.01 Mvar");
  });

  it("105, 106, 108: SC duty belongs only to breaker's bus substation, counts FUSE like CB (ignoring DS/LBS), and prefers % over kA", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const mvSecA = customPlant.substations!.find((s) => s.name === "MV-SecA")!;
    const mvSecB = customPlant.substations!.find((s) => s.name === "MV-SecB")!;
    const sub10 = customPlant.substations!.find((s) => s.name === "SUB10")!;

    // Lower CB_SUB10_FDR (stands on B2_11 in MV-SecB, feeding L_SUB10 to SUB10) rating to 5 kA
    const modified: Grid = {
      ...customPlant,
      switches: [
        ...customPlant.switches!.map((sw) => (sw.id === "CB_SUB10_FDR" ? { ...sw, rated_breaking_ka: 5 } : sw)),
        { id: "DS_EXTRA", name: "Disconnector", bus: "B1_11", element_type: "line", element: "L_SUB1", kind: "DS", closed: true },
        { id: "LBS_EXTRA", name: "Load switch", bus: "B1_11", element_type: "line", element: "L_SUB2", kind: "LBS", closed: true, rated_breaking_ka: 0.63 },
        { id: "FUSE_5KA", name: "Fuse 5kA", bus: "SUB1_04", element_type: "line", element: "L_SUB1_MCC1", kind: "FUSE", closed: true, rated_breaking_ka: 5 },
        { id: "FUSE_UNRATED", name: "Fuse Unrated", bus: "SUB2_04", element_type: "line", element: "L_SUB2_MCC1", kind: "FUSE", closed: true },
      ],
    };

    const scMap: NonNullable<StudyResults["short_circuit"]> = {};
    for (const b of modified.buses ?? []) scMap[b.id] = { ikss_ka: b.id === "SUB1_04" ? 9.4 : 9.15, ip_ka: 20 };
    const key = modelKey(modified);
    const sc = makeSc({
      short_circuit: scMap,
      violations: [
        {
          rule: "short_circuit.breaker_duty",
          element: "CB_SUB10_FDR",
          severity: "critical",
          value: 9.15,
          limit: 5,
          message: "Breaker duty exceeded",
        },
        // Bus coupler CB_COUP (B1_11 <-> B2_11) affects both MV-SecA and MV-SecB
        {
          rule: "short_circuit.breaker_duty",
          element: "CB_COUP",
          severity: "warning",
          value: 8.5,
          limit: 10,
          message: "Coupler warning",
        },
        // DS/LBS violation filtered, FUSE violation kept
        {
          rule: "short_circuit.breaker_duty",
          element: "LBS_EXTRA",
          severity: "critical",
          value: 9.15,
          limit: 0.63,
          message: "LBS violation ignored",
        },
        {
          rule: "short_circuit.breaker_duty",
          element: "FUSE_5KA",
          severity: "critical",
          value: 9.4,
          limit: 5,
          message: "Fuse duty exceeded",
        },
      ],
    });

    const sub1 = modified.substations!.find((s) => s.name === "SUB1")!;
    const sub2 = modified.substations!.find((s) => s.name === "SUB2")!;
    const stB = substationStatus(modified, { short_circuit: { key, data: sc } }, "sc", mvSecB);
    const stSub10 = substationStatus(modified, { short_circuit: { key, data: sc } }, "sc", sub10);
    const stA = substationStatus(modified, { short_circuit: { key, data: sc } }, "sc", mvSecA);
    const stSub1 = substationStatus(modified, { short_circuit: { key, data: sc } }, "sc", sub1);
    const stSub2 = substationStatus(modified, { short_circuit: { key, data: sc } }, "sc", sub2);

    // 105: CB_SUB10_FDR belongs ONLY to MV-SecB, NOT SUB10
    expect(stB.kind).toBe("critical");
    expect(stB.text).toContain("183 % of breaking capacity");
    expect(stSub10.kind).toBe("ok");
    expect(stSub10.text).toBe("Within limits");
    // Bus coupler warning shows in both MV-SecA and MV-SecB
    expect(stA.problems.some((p) => p.elementId === "CB_COUP")).toBe(true);
    expect(stB.problems.some((p) => p.elementId === "CB_COUP")).toBe(true);
    // DS/LBS on B1_11 neither trigger critical nor increment unchecked
    expect(stA.problems.some((p) => ["DS_EXTRA", "LBS_EXTRA"].includes(p.elementId))).toBe(false);
    expect(stA.unchecked).toBe(0);
    // 5 kA fuse at 9.4 kA is critical in the block; unrated fuse on live busbar is "not checked"
    expect(stSub1).toMatchObject({ kind: "critical", elementId: "FUSE_5KA", text: "Fuse 5kA 188 % of breaking capacity" });
    expect(stSub2).toMatchObject({ kind: "unchecked", text: "1 not checked", unchecked: 1 });
    // 108: % always wins over kA (and violation converts to %)
    expect(stB.problems.filter((p) => p.elementId === "CB_SUB10_FDR")).toHaveLength(1);
    expect(stB.problems.find((p) => p.elementId === "CB_SUB10_FDR")?.value).toBe("183 %");
  });

  it("110: branch with an out-of-service busbar at any end is idle, not unchecked", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const sub10 = customPlant.substations!.find((s) => s.name === "SUB10")!;
    const oosSub10: Grid = {
      ...customPlant,
      buses: customPlant.buses!.map((b) =>
        b.id.startsWith("SUB10_") && b.id !== "SUB10_11" ? { ...b, in_service: false } : b,
      ),
    };
    const key = modelKey(oosSub10);
    const buses: NonNullable<StudyResults["buses"]> = {};
    for (const b of oosSub10.buses ?? []) {
      if (b.in_service !== false) buses[b.id] = { vm_pu: 0.99, va_degree: 0 };
    }
    const lf = makeLf({
      buses,
      lines: { L_SUB10: { loading_percent: 1, i_ka: 0.01, p_from_mw: 0.01, q_from_mvar: 0, p_to_mw: -0.01, q_to_mvar: 0 } },
      transformers: {}, // TSUB10 has no loading because LV busbar SUB10_04 is out of service
    });
    const st = substationStatus(oosSub10, { load_flow: { key, data: lf } }, "lf", sub10);
    expect(st).toMatchObject({ kind: "ok", text: "Within limits", unchecked: 0 });
  });

  it("SC idle switches: SUB10 0.4 kV busbars out of service and isolated live busbars are idle, while energized live busbars without result are not checked", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const sub10 = customPlant.substations!.find((s) => s.name === "SUB10")!;

    // Set SUB10 0.4 kV busbars out of service; SC only solves live busbars
    const oosSub10: Grid = {
      ...customPlant,
      buses: customPlant.buses!.map((b) =>
        ["SUB10_04", "SUB10_MCC1", "SUB10_MCC2"].includes(b.id) ? { ...b, in_service: false } : b,
      ),
    };
    const scMap: NonNullable<StudyResults["short_circuit"]> = {};
    for (const b of oosSub10.buses ?? []) {
      if (b.in_service !== false) scMap[b.id] = { ikss_ka: 8, ip_ka: 18 };
    }
    const stOos = substationStatus(oosSub10, { short_circuit: { key: modelKey(oosSub10), data: makeSc({ short_circuit: scMap }) } }, "sc", sub10);
    expect(stOos).toMatchObject({ kind: "ok", text: "Within limits", unchecked: 0 });

    // Live busbar with NO closed in-service path to any source and no SC result is idle ("No breakers to check")
    const isolatedSub10: Grid = {
      ...oosSub10,
      switches: oosSub10.switches!.map((sw) => (sw.id === "CB_SUB10_FDR" ? { ...sw, closed: false } : sw)),
    };
    const scIso: NonNullable<StudyResults["short_circuit"]> = { ...scMap };
    delete scIso.SUB10_11;
    const stIso = substationStatus(isolatedSub10, { short_circuit: { key: modelKey(isolatedSub10), data: makeSc({ short_circuit: scIso }) } }, "sc", sub10);
    expect(stIso).toMatchObject({ kind: "unchecked", text: "No breakers to check", unchecked: 0 });

    // Live busbar WITH a closed in-service path to a source but missing SC result still counts as "not checked"
    const scMissingLive: NonNullable<StudyResults["short_circuit"]> = { ...scMap };
    delete scMissingLive.SUB10_11;
    const stMissing = substationStatus(oosSub10, { short_circuit: { key: modelKey(oosSub10), data: makeSc({ short_circuit: scMissingLive }) } }, "sc", sub10);
    expect(stMissing).toMatchObject({ kind: "unchecked", text: "1 not checked", unchecked: 1 });
  });

  it("moving any one plant block by 2 px or by 60 px into free space leaves every other block where it was", () => {
    const customPlant = createFromAreas(plantGrid, areasOf(plantGrid).map((a) => a.zone));
    const baseOv = overviewGrid(customPlant);
    const posOf = (ov: ReturnType<typeof overviewGrid>) => {
      const out = new Map<string, { x: number; y: number; w: number }>();
      for (const b of ov.grid.buses ?? []) {
        const sub = ov.blocks.get(b.id);
        if (sub) out.set(sub.id, { x: b.layout!.x!, y: b.layout!.y!, w: b.layout!.width! });
      }
      return out;
    };
    const basePos = posOf(baseOv);

    for (const sub of customPlant.substations!) {
      const orig = basePos.get(sub.id)!;

      // 2 px move
      const moved2 = moveSubstation(customPlant, sub.id, { x: orig.x + 2, y: orig.y + 2 });
      const pos2 = posOf(overviewGrid(moved2));
      expect(pos2.get(sub.id)).toEqual({ x: orig.x + 2, y: orig.y + 2, w: orig.w });
      for (const other of customPlant.substations!) {
        if (other.id === sub.id) continue;
        expect(pos2.get(other.id)).toEqual(basePos.get(other.id));
      }

      // 60 px move into a free direction
      const dirs = [
        [60, 0],
        [-60, 0],
        [0, 60],
        [0, -60],
      ] as const;
      const freeDir = dirs.find(([dx, dy]) => {
        const nx = orig.x + dx;
        const ny = orig.y + dy;
        return ![...basePos.entries()].some(([oid, o]) => {
          if (oid === sub.id) return false;
          return !(nx + orig.w <= o.x || o.x + o.w <= nx || ny + BLOCK_H <= o.y || o.y + BLOCK_H <= ny);
        });
      })!;
      const moved60 = moveSubstation(customPlant, sub.id, { x: orig.x + freeDir[0], y: orig.y + freeDir[1] });
      const pos60 = posOf(overviewGrid(moved60));
      expect(pos60.get(sub.id)).toEqual({ x: orig.x + freeDir[0], y: orig.y + freeDir[1], w: orig.w });
      for (const other of customPlant.substations!) {
        if (other.id === sub.id) continue;
        expect(pos60.get(other.id)).toEqual(basePos.get(other.id));
      }
    }

    // Moving a block directly onto another block nudges only the overlapped block minimally
    const hvA = customPlant.substations!.find((s) => s.name === "HV-SecA")!;
    const hvB = customPlant.substations!.find((s) => s.name === "HV-SecB")!;
    const hvBPos = basePos.get(hvB.id)!;
    const overlapGrid = moveSubstation(customPlant, hvA.id, { x: hvBPos.x + 10, y: hvBPos.y });
    const overlapPos = posOf(overviewGrid(overlapGrid));
    expect(overlapPos.get(hvA.id)).toEqual({ x: hvBPos.x + 10, y: hvBPos.y, w: basePos.get(hvA.id)!.w });
    for (const other of customPlant.substations!) {
      if (other.id === hvA.id || other.id === hvB.id) continue;
      expect(overlapPos.get(other.id)).toEqual(basePos.get(other.id));
    }
    const nudgedB = overlapPos.get(hvB.id)!;
    expect(nudgedB).not.toEqual(hvBPos);
    expect(Math.hypot(nudgedB.x - hvBPos.x, nudgedB.y - hvBPos.y)).toBeLessThanOrEqual(120);
  });
});
