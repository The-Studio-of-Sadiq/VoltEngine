import { expect } from "vitest";
import { buildArrangement, type ArrangementOptions } from "./busbarTemplates";
import { gridToFlow, type Grid } from "./flow";
import { placeElement } from "./place";
import { sldGeometry, type SldGeometry } from "./sldGeometry";

export const emptyGrid = (): Grid => ({
  id: "test",
  name: "Test",
  schema_version: "1.2",
  frequency_hz: 50,
  buses: [],
  switches: [],
});

export const geom = (g: Grid): SldGeometry =>
  sldGeometry(
    g,
    gridToFlow(g).nodes.map((n) => ({
      id: n.id,
      kind: String(n.data.elementKind),
      x: n.position.x,
      y: n.position.y,
      w: Number(n.width ?? 116),
      h: Number(n.height ?? 86),
      dot: n.data.subtype === "node",
    })),
  );

type Rect = { k: string; x1: number; y1: number; x2: number; y2: number };
const rectsHit = (a: Rect, b: Rect) => a.x1 < b.x2 && b.x1 < a.x2 && a.y1 < b.y2 && b.y1 < a.y2;

export function checkGeometry(g: Grid, geo: SldGeometry) {
  const bad: string[] = [];
  const unmarkedCrossings: string[] = [];
  const wireById = new Map(geo.wires.map((wire) => [wire.id, wire]));
  const ends = new Map<string, string[]>();
  for (const s of g.switches ?? []) ends.set(s.id, [s.bus, s.element]);
  for (const l of g.loads ?? []) ends.set(`connection-${l.id}`, [l.bus]);
  for (const l of g.motors ?? []) ends.set(`connection-${l.id}`, [l.bus]);
  for (const l of g.static_generators ?? []) ends.set(`connection-${l.id}`, [l.bus]);
  for (const l of g.external_grids ?? []) ends.set(`connection-${l.id}`, [l.bus]);
  for (const t of g.transformers ?? []) {
    ends.set(`connection-${t.id}-hv`, [t.hv_bus]);
    ends.set(`connection-${t.id}-lv`, [t.lv_bus]);
  }
  for (const l of g.lines ?? []) ends.set(l.id, [l.from_bus, l.to_bus]);

  for (const w of geo.wires) {
    const e = ends.get(w.id) ?? [];
    const pts = [w.points[0], w.points[w.points.length - 1]];
    if (w.role !== "lead") {
      for (const id of e) {
        const b = geo.bars.get(id)!;
        if (!pts.some((p) => Math.abs(p[1] - b.y) < 0.6 && p[0] >= b.x1 - 0.6 && p[0] <= b.x2 + 0.6)) {
          bad.push(`END ${w.id} misses ${id}`);
        }
      }
    }
  }

  const segs = geo.wires.flatMap((w) =>
    w.points.slice(1).map((p, i) => ({ w: w.id, role: w.role, crossings: w.crossings ?? [], a: w.points[i], b: p })),
  );

  for (let i = 0; i < segs.length; i += 1) {
    const s = segs[i];
    for (let j = i + 1; j < segs.length; j += 1) {
      const t = segs[j];
      if (s.w === t.w) continue;
      const sv = Math.abs(s.a[0] - s.b[0]) < 0.5;
      const tv = Math.abs(t.a[0] - t.b[0]) < 0.5;
      if (sv === tv) {
        const k = sv ? 1 : 0;
        const o = sv ? 0 : 1;
        if (Math.abs(s.a[o] - t.a[o]) < 2) {
          const ov =
            Math.min(Math.max(s.a[k], s.b[k]), Math.max(t.a[k], t.b[k])) -
            Math.max(Math.min(s.a[k], s.b[k]), Math.min(t.a[k], t.b[k]));
          const sharedTap = (ends.get(s.w) ?? []).some((busId) => {
            if (!(ends.get(t.w) ?? []).includes(busId)) return false;
            const bar = geo.bars.get(busId);
            if (!bar) return false;
            const endpointOnBar = (wireId: string) => {
              const wire = wireById.get(wireId)!;
              return [wire.points[0], wire.points[wire.points.length - 1]].find(([x, y]) =>
                Math.abs(y - bar.y) < 1 && x >= bar.x1 - 1 && x <= bar.x2 + 1);
            };
            const a = endpointOnBar(s.w);
            const b = endpointOnBar(t.w);
            if (!a || !b || Math.abs(a[0] - b[0]) > 1 || Math.abs(a[1] - b[1]) > 1) return false;
            return [s.a, s.b].some((p) => Math.abs(p[0] - a[0]) < 1 && Math.abs(p[1] - a[1]) < 1) &&
              [t.a, t.b].some((p) => Math.abs(p[0] - b[0]) < 1 && Math.abs(p[1] - b[1]) < 1);
          });
          const sharedBranchCorner = ov <= 4 &&
            [s.a, s.b].some((a) => [t.a, t.b].some((b) => Math.abs(a[0] - b[0]) < 1 && Math.abs(a[1] - b[1]) < 1)) &&
            (ends.get(s.w) ?? []).some((busId) => {
              if (!(ends.get(t.w) ?? []).includes(busId)) return false;
              const bar = geo.bars.get(busId);
              if (!bar) return false;
              const isTap = (wireId: string) => {
                const wire = wireById.get(wireId)!;
                return [wire.points[0], wire.points[wire.points.length - 1]].some(([x, y]) =>
                  Math.abs(y - bar.y) < 1 && x >= bar.x1 - 1 && x <= bar.x2 + 1);
              };
              return isTap(s.w) && isTap(t.w);
            });
          if (ov > 1 && !sharedTap && !sharedBranchCorner) bad.push(`COINCIDE ${s.w}/${t.w} ${ov.toFixed(0)}px`);
        }
      }
    }
  }

  for (const s of segs) {
    const x1 = Math.min(s.a[0], s.b[0]);
    const x2 = Math.max(s.a[0], s.b[0]);
    const y1 = Math.min(s.a[1], s.b[1]);
    const y2 = Math.max(s.a[1], s.b[1]);
    const e = ends.get(s.w) ?? [];
    for (const b of geo.bars.values()) {
      if (e.includes(b.id)) continue;
      const pad = b.dot ? 5 : 0;
      if (x1 < b.x2 + pad + 0.1 && x2 > b.x1 - pad - 0.1 && y1 < b.y + 3 && y2 > b.y - 3) {
        if (b.dot) {
          bad.push(`THROUGH-DOT ${s.w} over ${b.id}`);
        } else {
          const marked = s.crossings.some(([cx, cy]) => Math.abs(cx - x1) < 1 && Math.abs(cy - b.y) < 1);
          if (!marked) unmarkedCrossings.push(`UNMARKED-CROSSBAR ${s.w} over ${b.id}`);
        }
      }
      for (const [id, centre] of geo.centres) {
        if (id === wireById.get(s.w)?.elementId) continue;
        if (x1 < centre.cx + 20 && x2 > centre.cx - 20 && y1 < centre.cy + 20 && y2 > centre.cy - 20) {
          bad.push(`THROUGH-NODE ${s.w} over ${id}`);
        }
      }
    }
  }

  const symBoxes: Rect[] = [];
  for (const w of geo.wires) {
    for (const sw of w.switches) {
      symBoxes.push({
        k: `sym ${sw.id}`,
        x1: sw.x - (sw.vertical ? 13 : 16),
        x2: sw.x + (sw.vertical ? 13 : 16),
        y1: sw.y - (sw.vertical ? 16 : 13),
        y2: sw.y + (sw.vertical ? 16 : 13),
      });
    }
  }
  for (const s of segs) {
    const r: Rect = {
      k: s.w,
      x1: Math.min(s.a[0], s.b[0]) - 1,
      x2: Math.max(s.a[0], s.b[0]) + 1,
      y1: Math.min(s.a[1], s.b[1]) - 1,
      y2: Math.max(s.a[1], s.b[1]) + 1,
    };
    const ownSwIds = new Set(geo.wires.find((w) => w.id === s.w)?.switches.map((sw) => `sym ${sw.id}`) ?? []);
    for (const b of symBoxes) {
      if (!ownSwIds.has(b.k) && rectsHit(r, b)) {
        bad.push(`WIRE ${s.w} thru ${b.k}`);
      }
    }
  }

  return { bad, unmarkedCrossings };
}

/** Every template size, loaded and with one busbar moved. Returns the drawings that have crowded wires. */
export function sweepSizes(kinds: ArrangementOptions["kind"][]): string[] {
  const cases: ArrangementOptions[] = [];
  for (let n = 1; n <= 20; n += 1) {
    for (const disconnectors of [false, true]) {
      for (const baysPoint of ["down", "up"] as const) {
        cases.push({ kind: "single", name: "S", vnKv: 11, count: n, disconnectors, baysPoint });
        if (n >= 2) {
          cases.push({ kind: "single", name: "S2", vnKv: 11, count: n, sections: 2, disconnectors, baysPoint });
          cases.push({ kind: "double", name: "D", vnKv: 33, count: n, disconnectors, baysPoint });
        }
      }
    }
  }
  for (let n = 1; n <= 10; n += 1) {
    for (const disconnectors of [false, true]) {
      for (const baysPoint of ["down", "up"] as const) {
        cases.push({ kind: "breaker_and_a_half", name: "B", vnKv: 220, count: n, disconnectors, baysPoint });
      }
    }
  }
  for (let n = 3; n <= 8; n += 1) {
    for (const disconnectors of [false, true]) {
      cases.push({ kind: "ring", name: "R", vnKv: 132, count: n, disconnectors });
    }
  }

  const offsets = [20, 40, 60, 80, 100, 120, 140, 160, 180, 200];
  const crowdedCases: string[] = [];
  cases.forEach((options, caseIndex) => {
    if (!kinds.includes(options.kind)) return;
    const built = buildArrangement(emptyGrid(), options, { x: 100, y: 100 });
    let loaded = built.grid;
    const bays = loaded.buses!.filter((bus) => (bus.name ?? "").startsWith(`${options.name} Bay`));
    const countPerBay = (caseIndex % 3) + 1;
    bays.forEach((bay, bayIndex) => {
      for (let i = 0; i < countPerBay; i += 1) {
        // The middle bays of a long board are alike, so they take the places found for the third one.
        if (bays.length > 8 && bayIndex > 2 && bayIndex < bays.length - 1) {
          const model = loaded.loads![2 * countPerBay + i];
          const shift = bay.layout!.x! - bays[2].layout!.x!;
          loaded = { ...loaded, loads: [...loaded.loads!, { ...model, id: `load-${loaded.loads!.length + 1}`, bus: bay.id, layout: { ...model.layout, x: model.layout!.x! + shift } }] };
          continue;
        }
        const placed = placeElement(loaded, "load", { bus: bay.id });
        if ("error" in placed) throw new Error(placed.error);
        loaded = placed.grid;
      }
    });
    const check = (grid: Grid, label: string, allowCrowded = false) => {
      const geometry = geom(grid);
      const crowded = geometry.wires.filter((wire) => wire.crowded);
      if (crowded.length) crowdedCases.push(`${label}${allowCrowded ? " (compressed bar/node)" : ""}: ${crowded.map((wire) => wire.id).join(", ")}`);
      const result = checkGeometry(grid, geometry);
      expect(result.bad.filter((issue) => !crowded.some((wire) => issue.includes(wire.id))), `${label}: ${JSON.stringify({
          issues: result.bad,
          wires: geometry.wires.filter((wire) => result.bad.some((issue) => issue.includes(wire.id))),
        })}`).toEqual([]);
      expect(result.unmarkedCrossings.filter((issue) => !crowded.some((wire) => issue.includes(wire.id))), `${label}: ${JSON.stringify({
          issues: result.unmarkedCrossings,
          wires: geometry.wires.filter((wire) => result.unmarkedCrossings.some((issue) => issue.includes(wire.id))),
        })}`).toEqual([]);
    };
    check(loaded, `${options.kind} ${options.count} ds=${options.disconnectors} dir=${options.baysPoint}`);

    const bars = loaded.buses!.filter((bus) => bus.kind === "busbar");
    if (bars.length) {
      const busbar = bars[caseIndex % bars.length];
      const offset = offsets[caseIndex % offsets.length];
      const moved = {
        ...loaded,
        buses: loaded.buses!.map((bus) => bus.id === busbar.id
          ? { ...bus, layout: { ...bus.layout!, ...(caseIndex % 2 ? { x: bus.layout!.x! + offset } : { y: bus.layout!.y! + offset }) } }
          : bus),
      };
      const connectedIds = (moved.switches ?? [])
        .filter((item) => item.element_type === "bus" && (item.bus === busbar.id || item.element === busbar.id))
        .map((item) => item.bus === busbar.id ? item.element : item.bus);
      const compressed = caseIndex % 2 === 0 && connectedIds.some((id) => {
        const linked = moved.buses!.find((bus) => bus.id === id);
        return linked?.layout?.y != null && Math.abs(linked.layout.y - moved.buses!.find((bus) => bus.id === busbar.id)!.layout!.y!) < 36;
      });
      const centres = geom(moved).centres;
      const onEquipment = (moved.loads ?? []).some((load) => {
        const at = centres.get(load.id)!;
        return Math.abs(at.cy - moved.buses!.find((bus) => bus.id === busbar.id)!.layout!.y! - 32) < 30;
      });
      check(moved, `${options.kind} moved ${busbar.name} by ${offset}px`, compressed || onEquipment);
    }
  });
  return crowdedCases;
}
