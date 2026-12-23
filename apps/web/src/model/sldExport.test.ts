import { describe, expect, it } from "vitest";
import { buildSldSvg } from "./sldExport";
import { gridToFlow, type Grid } from "./flow";
import { pathOf, sldGeometry } from "./sldGeometry";

const grid: Grid = {
  id: "g1",
  name: "Test SLD",
  buses: [
    { id: "bus-hv", name: "11 kV Bus", vn_kv: 11, layout: { x: 100, y: 80 } },
    { id: "bus-lv", name: "415 V Bus", vn_kv: 0.415, layout: { x: 100, y: 420 } },
  ],
  transformers: [
    {
      id: "tr-1",
      name: "TR-1",
      hv_bus: "bus-hv",
      lv_bus: "bus-lv",
      sn_mva: 1,
      vn_hv_kv: 11,
      vn_lv_kv: 0.415,
      vk_percent: 5,
      vkr_percent: 1,
      pfe_kw: 0,
      i0_percent: 0,
      layout: { x: 130, y: 240 },
    },
  ],
  lines: [],
  external_grids: [{ id: "ext-1", name: "Utility", bus: "bus-hv", layout: { x: 140, y: 180 } }],
};

describe("buildSldSvg", () => {
  it("emits bus bars, transformer circles and equipment symbols with labels", () => {
    const { svg, width, height } = buildSldSvg(grid);
    expect(svg).toContain("<svg");
    expect(svg).toContain("415 V Bus");
    expect(svg).toContain("TR-1");
    expect(svg).toContain("Utility");
    // Two overlapping circles for the transformer symbol.
    expect(svg.match(/<circle/g)!.length).toBeGreaterThanOrEqual(2);
    expect(width).toBeGreaterThan(0);
    expect(height).toBeGreaterThan(0);
  });

  it("escapes XML-sensitive characters in labels", () => {
    const { svg } = buildSldSvg({ ...grid, name: "A < B & C" });
    expect(svg).toContain("A &lt; B &amp; C");
    expect(svg).not.toContain("A < B");
  });

  it("draws every switch once, draws all wires, and emits no CSS variables", () => {
    const richGrid: Grid = {
      ...grid,
      buses: [
        ...(grid.buses ?? []),
        { id: "bus-lv2", name: "LV Sub-Bus", vn_kv: 0.415, layout: { x: 420, y: 420 } },
      ],
      lines: [
        {
          id: "line-1",
          name: "Feeder Cable",
          kind: "cable",
          from_bus: "bus-lv",
          to_bus: "bus-lv2",
          length_km: 0.25,
          r_ohm_per_km: 0.1,
          x_ohm_per_km: 0.08,
          c_nf_per_km: 0,
          max_i_ka: 0.4,
        },
      ],
      loads: [
        { id: "load-above", name: "Above Load", bus: "bus-hv", p_mw: 0.5, layout: { x: 220, y: 10 } },
      ],
      switches: [
        { id: "sw-line", name: "CB-Feeder", bus: "bus-lv", element_type: "line", element: "line-1", closed: true },
        { id: "sw-tr", bus: "bus-hv", element_type: "transformer", element: "tr-1", closed: false },
      ],
      annotations: [{ id: "note-1", text: "Note <1>", x: 420, y: 120 }],
    };

    const { svg } = buildSldSvg(richGrid);
    expect(svg).not.toContain("var(");
    expect(svg).toContain("Note &lt;1&gt;");
    expect(svg).toContain('transform="rotate(180)"');

    for (const sw of richGrid.switches ?? []) {
      const label = sw.name || sw.id;
      const occurrences = svg.split(label).length - 1;
      expect(occurrences).toBe(1);
    }

    const { nodes } = gridToFlow(richGrid);
    const geometry = sldGeometry(
      richGrid,
      nodes.map((n) => ({
        id: n.id,
        kind: String(n.data.elementKind),
        x: n.position.x,
        y: n.position.y,
        w: Number(n.width ?? 116),
        h: Number(n.height ?? 86),
        dot: n.data.subtype === "node",
      })),
    );
    for (const wire of geometry.wires) {
      expect(svg).toContain(`d="${pathOf(wire.points)}"`);
    }
  });

  it("sizes viewBox to include rightmost labels with margin and renders load-flow results", () => {
    const lfGrid: Grid = {
      ...grid,
      buses: [
        { id: "bus-ehv", name: "132 kV Bus", vn_kv: 132, layout: { x: 100, y: 80 } },
        { id: "bus-hv", name: "11 kV Bus", vn_kv: 11, layout: { x: 100, y: 240 } },
        { id: "bus-lv", name: "415 V Bus", vn_kv: 0.415, layout: { x: 100, y: 420 } },
      ],
      loads: [
        { id: "load-right", name: "Very Long Rightmost Equipment Label", bus: "bus-lv", p_mw: 0.5, layout: { x: 520, y: 460 } },
      ],
      results: {
        load_flow: {
          study: "load_flow",
          converged: true,
          solver: "pandapower",
          solver_version: "2.0",
          buses: {
            "bus-ehv": { vm_pu: 1.01, va_degree: 0 },
            "bus-hv": { vm_pu: 0.995, va_degree: -1 },
            "bus-lv": { vm_pu: 0.982, va_degree: -2 },
          },
          transformers: {
            "tr-1": { loading_percent: 62, i_ka: 0.05, p_from_mw: 0.62, q_from_mvar: 0.1, p_to_mw: -0.6, q_to_mvar: -0.09 },
          },
        },
      },
    };
    const { svg } = buildSldSvg(lfGrid);
    expect(svg).toContain("#7A3E9D");
    expect(svg).toContain("#1E5B9E");
    expect(svg).toContain("#15211C");
    expect(svg).toContain("0.982");
    expect(svg).toContain("pu");
    expect(svg).toContain("62");
    expect(svg).toContain("%");

    const match = svg.match(/viewBox="([^"]+)"/);
    expect(match).not.toBeNull();
    const [vx, , vw] = match![1].split(" ").map(Number);
    // Rightmost load box is at x=520 (centre 578), label starts at 578+24=602 with ~35 chars.
    expect(vx + vw).toBeGreaterThan(860);
  });
});
