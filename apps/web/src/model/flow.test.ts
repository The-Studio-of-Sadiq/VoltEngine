import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { addAnnotation, addLine, applyFlowNodeChanges, deleteElement, gridToFlow, nextId, setAnnotationText, type Grid } from "./flow";

const sample = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../../examples/factory_substation.volt.json", import.meta.url)), "utf8"),
) as Grid;

describe("flow model conversion", () => {
  it("round trips all example node positions and branch relationships", () => {
    const flow = gridToFlow(sample);
    expect(flow.nodes).toHaveLength(8);
    expect(flow.edges).toHaveLength(7);
    // Top-level dimensions feed the MiniMap, which ignores style-only sizing.
    expect(flow.nodes.find((item) => item.id === "bus-11kv")).toMatchObject({ width: 360, height: 64 });
    expect(flow.nodes.find((item) => item.id === "tr-1")).toMatchObject({ width: 116, height: 86 });
    expect(flow.nodes.find((item) => item.id === "bus-11kv")?.position).toEqual({ x: 280, y: 130 });
    expect(flow.edges.find((item) => item.id === "cbl-mcc")).toMatchObject({
      source: "bus-04kv",
      target: "bus-mcc",
    });
    const updated = applyFlowNodeChanges(sample, [
      { type: "position", id: "bus-11kv", position: { x: 420, y: 180 } },
    ]);
    expect(updated.buses?.find((item) => item.id === "bus-11kv")?.layout).toMatchObject({ x: 420, y: 180 });
  });

  it("stamps node subtypes used for glyph variants", () => {
    const flow = gridToFlow(sample);
    expect(flow.nodes.find((item) => item.id === "tr-1")?.data.subtype).toBe("2w");
    expect(flow.nodes.find((item) => item.id === "load-main")?.data.subtype).toBe("industrial");
    expect(flow.nodes.find((item) => item.id === "load-mcc")?.data.subtype).toBe("motor");
    expect(flow.nodes.find((item) => item.id === "pv-1")?.data.subtype).toBe("pv");
    // Sample buses carry no kind, so no subtype is stamped (rendered as busbars).
    expect(flow.nodes.find((item) => item.id === "bus-11kv")?.data.subtype).toBeUndefined();
    const withNodeBus: Grid = {
      ...sample,
      buses: (sample.buses ?? []).map((bus) => bus.id === "bus-mcc" ? { ...bus, kind: "node" as const } : bus),
    };
    expect(gridToFlow(withNodeBus).nodes.find((item) => item.id === "bus-mcc")?.data.subtype).toBe("node");
    // Switch kind rides on the connection edges that carry the switch.
    expect(flow.edges.find((item) => item.data?.switchId)?.data?.subtype).toBe("CB");
  });

  it("adds a line with usable electrical defaults between different buses", () => {
    const updated = addLine(sample, "bus-11kv", "bus-04kv");
    expect(updated.lines).toHaveLength((sample.lines ?? []).length + 1);
    expect(updated.lines?.at(-1)).toMatchObject({
      from_bus: "bus-11kv",
      to_bus: "bus-04kv",
      max_i_ka: 0.4,
    });
    expect(addLine(sample, "bus-11kv", "bus-11kv")).toBe(sample);
  });

  it("deleting a bus removes equipment, branches, and terminal switches that depend on it", () => {
    const updated = deleteElement(sample, "bus-04kv");
    expect(updated.buses?.some((item) => item.id === "bus-04kv")).toBe(false);
    expect(updated.transformers).toHaveLength(0);
    expect(updated.lines).toHaveLength(0);
    expect(updated.loads?.some((item) => item.bus === "bus-04kv")).toBe(false);
    expect(updated.switches?.some((item) => item.bus === "bus-04kv" || item.element === "tr-1")).toBe(false);
  });

  it("deleting a circuit clears relay.element; deleting a busbar drops its relays and pairs", () => {
    const withRelays: Grid = {
      ...sample,
      relays: [
        { id: "r-tr", name: "R_TR", bus: "bus-11kv", element: "tr-1", ct_primary_a: 100, ct_secondary_a: 5, curve: "iec_standard_inverse", pickup_a: 100, tms: 0.2 },
        { id: "r-04", name: "R_04", bus: "bus-04kv", element: "cbl-mcc", ct_primary_a: 600, ct_secondary_a: 5, curve: "iec_standard_inverse", pickup_a: 600, tms: 0.2 },
        { id: "r-mcc", name: "R_MCC", bus: "bus-mcc", element: "cbl-mcc", ct_primary_a: 400, ct_secondary_a: 5, curve: "iec_standard_inverse", pickup_a: 400, tms: 0.1 },
      ],
      coordination_pairs: [
        { id: "p-1", upstream_relay: "r-tr", downstream_relay: "r-04", required_cti_s: 0.3 },
        { id: "p-2", upstream_relay: "r-04", downstream_relay: "r-mcc", required_cti_s: 0.3 },
      ],
    };

    const withoutLine = deleteElement(withRelays, "cbl-mcc");
    expect(withoutLine.relays).toHaveLength(3);
    expect(withoutLine.relays?.find((r) => r.id === "r-tr")?.element).toBe("tr-1");
    expect(withoutLine.relays?.find((r) => r.id === "r-04")?.element).toBeNull();
    expect(withoutLine.relays?.find((r) => r.id === "r-mcc")?.element).toBeNull();
    expect(withoutLine.coordination_pairs).toHaveLength(2);

    const withoutBus = deleteElement(withRelays, "bus-04kv");
    expect(withoutBus.relays?.map((r) => r.id)).toEqual(["r-tr", "r-mcc"]);
    // Deleting bus-04kv also removed tr-1 and cbl-mcc, so remaining relays clear those element refs.
    expect(withoutBus.relays?.every((r) => r.element === null)).toBe(true);
    expect(withoutBus.coordination_pairs).toHaveLength(0);
  });

  it("round trips annotations as draggable canvas nodes", () => {
    const withNote = addAnnotation(sample, { x: 130, y: 260 }, "Check cooler duty");
    expect(withNote.annotations).toHaveLength(1);
    const noteId = withNote.annotations?.[0].id ?? "";
    expect(noteId).toMatch(/^note-/);
    const flow = gridToFlow(withNote);
    expect(flow.nodes.find((item) => item.id === noteId)).toMatchObject({
      type: "annotation",
      width: 190,
      height: 64,
      position: { x: 130, y: 260 },
      data: { elementKind: "annotation", text: "Check cooler duty" },
    });
    const moved = applyFlowNodeChanges(withNote, [
      { type: "position", id: noteId, position: { x: 200, y: 300 } },
    ]);
    expect(moved.annotations?.[0]).toMatchObject({ x: 200, y: 300, text: "Check cooler duty" });
    const edited = setAnnotationText(moved, noteId, "Updated note");
    expect(edited.annotations?.[0].text).toBe("Updated note");
    const removed = deleteElement(edited, noteId);
    expect(removed.annotations).toHaveLength(0);
    expect(gridToFlow(sample).nodes.some((item) => item.type === "annotation")).toBe(false);
  });

  it("loads v1.1 files with every additive element list", () => {
    const v11: Grid = {
      ...sample, schema_version: "1.1",
      transformers3w: [{ id: "t3", name: "T3", hv_bus: "bus-11kv", mv_bus: "bus-04kv", lv_bus: "bus-mcc", sn_hv_mva: 2, sn_mv_mva: 2, sn_lv_mva: 1, vn_hv_kv: 11, vn_mv_kv: 0.415, vn_lv_kv: 0.415, vk_hv_percent: 10, vk_mv_percent: 8, vk_lv_percent: 12, vkr_hv_percent: 0.5, vkr_mv_percent: 0.4, vkr_lv_percent: 0.6 }],
      motors: [{ id: "m1", name: "M1", bus: "bus-mcc", kind: "induction", pn_mech_mw: 0.1 }],
      dc_buses: [{ id: "db1", name: "DC", vn_v: 110 }],
      batteries: [{ id: "bat1", name: "Battery", dc_bus: "db1", chemistry: "lead_acid_vla", cells: 55, capacity_ah: 100, v_cell_float: 2.23, v_cell_end: 1.75 }],
      chargers: [{ id: "ch1", name: "Charger", ac_bus: "bus-11kv", dc_bus: "db1", rated_a: 10, efficiency_percent: 90 }],
      dc_loads: [{ id: "dl1", name: "DC load", dc_bus: "db1", kind: "continuous", duty_cycle: [] }],
      dc_lines: [{ id: "dl2", name: "DC line", from_dc_bus: "db1", to_dc_bus: "db1", length_m: 1, r_ohm_per_km: 0.1, max_i_a: 10 }],
      earthing_grids: [{ id: "eg1", name: "Grid earth", bus: "bus-11kv", length_m: 10, width_m: 10, spacing_m: 2, conductor_mm2: 70, soil_resistivity_ohm_m: 100 }],
    };
    const flow = gridToFlow(v11);
    expect(flow.nodes.map((node) => node.id)).toContain("t3");
    expect(flow.nodes.map((node) => node.id)).toContain("m1");
    expect(flow.edges.filter((edge) => edge.id.startsWith("connection-t3-"))).toHaveLength(3);
    const moved = applyFlowNodeChanges(v11, [{ type: "position", id: "t3", position: { x: 10, y: 20 } }]);
    expect(moved.transformers3w?.[0].layout).toMatchObject({ x: 10, y: 20 });
    expect(deleteElement(v11, "bus-04kv").transformers3w).toHaveLength(0);
  });

  it("nextId reserves substation ids and substation-referenced bus/diagram ids", () => {
    const withSubs: Grid = {
      ...sample,
      substations: [
        { id: "bus-1", name: "Colliding Sub", buses: ["bus-2"], diagram_id: "note-1" },
      ],
    };
    expect(nextId(withSubs, "bus")).toBe("bus-3");
    expect(nextId(withSubs, "note")).toBe("note-2");
  });
});
