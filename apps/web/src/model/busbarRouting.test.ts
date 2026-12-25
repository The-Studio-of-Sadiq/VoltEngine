import { describe, expect, it } from "vitest";
import { arrangementBounds, arrangementGroups, buildArrangement, type ArrangementOptions } from "./busbarTemplates";
import { sweepSizes } from "./busbarTemplates.testkit";
import { addArrangement, addToDiagram, createDiagram, diagramView, removeFromDiagram } from "./diagrams";
import { applyElkLayout, elkLayoutPositions } from "./elkLayout";
import type { Grid } from "./flow";
import { placeElement, spotOnBus, transformerSpot, type Placement } from "./place";
import { buildSldSvg } from "./sldExport";
import { boxNodes, pathOf, sldGeometry } from "./sldGeometry";

const empty = (): Grid => ({ id: "t", name: "T", schema_version: "1.2", frequency_hz: 50, buses: [], switches: [] });
const geometry = (grid: Grid) => sldGeometry(grid, boxNodes(grid));
const put = (grid: Grid, kind: Parameters<typeof placeElement>[1], at: Placement): Grid => {
  const placed = placeElement(grid, kind, at);
  if ("error" in placed) throw new Error(placed.error);
  return placed.grid;
};
const board = (grid: Grid, options: Partial<ArrangementOptions>, at = { x: 100, y: 100 }): Grid =>
  buildArrangement(grid, { kind: "single", name: "A", vnKv: 33, count: 4, ...options }, at).grid;
const bays = (grid: Grid, prefix: string) => grid.buses!.filter((bus) => bus.name!.startsWith(`${prefix} Bay`));
const crowded = (grid: Grid) => geometry(grid).wires.filter((wire) => wire.crowded).map((wire) => wire.id);
const clean = (grid: Grid, label: string) => {
  expect(crowded(grid), `${label} crowded`).toEqual([]);
  expect(faults(grid), label).toEqual([]);
};
const EVERY = (["single", "double", "breaker_and_a_half", "ring"] as const).flatMap((kind) => [false, true].flatMap((disconnectors) =>
  (kind === "ring" ? ["down"] as const : ["down", "up"] as const).map((baysPoint) => ({ kind, disconnectors, baysPoint, count: kind === "breaker_and_a_half" ? 2 : 4 }))));
const label = (item: (typeof EVERY)[number]) => `${item.kind} ds=${item.disconnectors} ${item.baysPoint}`;

/* eslint-disable @typescript-eslint/no-explicit-any */
/** Everything a reader could take for a joint, or that hides a symbol or a name. Wires marked crowded are left out. */
type R={x1:number;y1:number;x2:number;y2:number};
const hit=(a:R,b:R)=>a.x1<b.x2&&b.x1<a.x2&&a.y1<b.y2&&b.y1<a.y2;
/** Independent audit; returns faults not covered by a crowded wire. */
function faults(g: any, q: any = geometry(g)){
  const bad:string[]=[]; const ends=new Map<string,string[]>(); const own=new Map<string,string>();
  for(const s of g.switches??[]) if(s.element_type==="bus") ends.set(s.id,[s.bus,s.element]);
  for(const k of ["external_grids","loads","motors","static_generators","generators","storages","shunts"]) for(const l of g[k]??[]){ends.set("connection-"+l.id,[l.bus]);own.set("connection-"+l.id,l.id)}
  for(const t of g.transformers??[]) for(const w of ["hv","lv"]){ends.set(`connection-${t.id}-${w}`,[t[w+"_bus"]]);own.set(`connection-${t.id}-${w}`,t.id)}
  for(const t of g.transformers3w??[]) for(const w of ["hv","mv","lv"]){ends.set(`connection-${t.id}-${w}`,[t[w+"_bus"]]);own.set(`connection-${t.id}-${w}`,t.id)}
  for(const l of g.lines??[]) ends.set(l.id,[l.from_bus,l.to_bus]);
  const names=new Map<string,string>(); for(const k of Object.keys(g)) if(Array.isArray(g[k])) for(const i of g[k]) if(i?.id) names.set(i.id,i.name||i.id);
  const hidden=new Set<string>(); for(const b of g.buses) if(b.kind==="node"&&!/Bay/.test(b.name)) hidden.add(b.id);
  const add=(m:string,...ws:any[])=>{if(!ws.some(w=>w.crowded))bad.push(m)};
  const segs:any[]=[];
  for(const w of q.wires) for(let i=1;i<w.points.length;i++){const[a,b]=[w.points[i-1],w.points[i]];
    if(Math.abs(a[0]-b[0])>.5&&Math.abs(a[1]-b[1])>.5)bad.push("DIAG "+w.id);
    segs.push({w,i,v:Math.abs(a[0]-b[0])<.5,x1:Math.min(a[0],b[0]),x2:Math.max(a[0],b[0]),y1:Math.min(a[1],b[1]),y2:Math.max(a[1],b[1]),a,b})}
  // ends really connect
  for(const w of q.wires){const e=ends.get(w.id)!;const at=(p:any,id:string)=>{const b=q.bars.get(id);return Math.abs(p[1]-b.y)<.6&&p[0]>=b.x1-1.1&&p[0]<=b.x2+1.1};
    if(!at(w.points[0],e[0]))bad.push("END "+w.id); if(e[1]&&!at(w.points.at(-1),e[1]))bad.push("END2 "+w.id)}
  const sharedPoint=(s:any,t:any)=>{ // both start at one dot
    const e=(ends.get(s.w.id)??[]).filter(x=>(ends.get(t.w.id)??[]).includes(x)&&q.bars.get(x)?.dot);
    return e.some(id=>{const b=q.bars.get(id);const tip=(z:any)=>[z.w.points[0],z.w.points.at(-1)].some((p:any)=>Math.abs(p[0]-b.x1)<1&&Math.abs(p[1]-b.y)<1);return tip(s)&&tip(t)})};
  for(let i=0;i<segs.length;i++)for(let j=i+1;j<segs.length;j++){const s=segs[i],t=segs[j];if(s.w===t.w)continue;
    const same=sharedPoint(s,t);
    if(s.v===t.v){const d=s.v?Math.abs(s.x1-t.x1):Math.abs(s.y1-t.y1);const o=s.v?Math.min(s.y2,t.y2)-Math.max(s.y1,t.y1):Math.min(s.x2,t.x2)-Math.max(s.x1,t.x1);
      if(d<5&&o>1&&!same)add(`COINCIDE ${s.w.id}/${t.w.id} ${o.toFixed(0)}`,s.w,t.w)}
    else {const v=s.v?s:t,h=s.v?t:s; // touch without passing = looks like a joint
      const x=v.x1,y=h.y1; if(x<h.x1-3||x>h.x2+3||y<v.y1-3||y>v.y2+3)continue;
      const mid=x>h.x1+3&&x<h.x2-3&&y>v.y1+3&&y<v.y2-3; if(!mid&&!same)add(`TOUCH ${s.w.id}/${t.w.id} at ${x},${y}`,s.w,t.w)}
  }
  const sym:any[]=[]; for(const w of q.wires)for(const s of w.switches)sym.push({w,id:s.id,s,x1:s.x-(s.vertical?13:16),x2:s.x+(s.vertical?13:16),y1:s.y-(s.vertical?16:13),y2:s.y+(s.vertical?16:13)});
  for(let i=0;i<sym.length;i++)for(let j=i+1;j<sym.length;j++)if(hit(sym[i],sym[j]))add(`SYMSYM ${sym[i].id}/${sym[j].id}`,sym[i].w,sym[j].w);
  const eq:any[]=[...q.centres].map(([id,c]:any)=>{const t=(g.transformers??[]).some((x:any)=>x.id===id),t3=(g.transformers3w??[]).some((x:any)=>x.id===id);const h=t?24:t3?25:14;const hw=t?15:t3?24:14;return{id,x1:c.cx-hw,x2:c.cx+hw,y1:c.cy-h,y2:c.cy+h,t:t||t3,c}});
  for(const s of segs){const e=ends.get(s.w.id)??[];
    for(const b of q.bars.values()){const mine=e.includes(b.id);
      if(b.dot){ if(!mine&&hit(s,{x1:b.x1-6,x2:b.x1+6,y1:b.y-6,y2:b.y+6}))add(`DOT ${s.w.id} over ${b.id}`,s.w)}
      else if(!mine&&!s.v&&s.x2>b.x1-3&&s.x1<b.x2+3&&Math.abs(s.y1-b.y)<8)add(`ALONGBAR ${s.w.id} ${b.id}`,s.w);
      else if(s.v&&s.x1>=b.x1-3&&s.x1<=b.x2+3&&s.y1<b.y+3&&s.y2>b.y-3){
        if(!mine){const ok=(s.w.crossings??[]).some((c:any)=>Math.abs(c[0]-s.x1)<1&&Math.abs(c[1]-b.y)<1)&&s.y1<b.y-7&&s.y2>b.y+7;if(!ok)add(`BAR ${s.w.id} ${b.id}`,s.w)}
        else if(s.y1<b.y-3&&s.y2>b.y+3)add(`OWNBAR ${s.w.id}`,s.w)}
    }
    for(const c of eq)if(hit(s,{x1:c.x1+1,x2:c.x2-1,y1:c.y1+1,y2:c.y2-1}))add(`EQUIP ${s.w.id} thru ${c.id}`,s.w);
    for(const b of sym){ if(b.w===s.w&&((b.s.vertical&&s.v&&Math.abs(b.s.x-s.x1)<1&&b.y1>=s.y1&&b.y2<=s.y2)||(!b.s.vertical&&!s.v&&Math.abs(b.s.y-s.y1)<1&&b.x1>=s.x1&&b.x2<=s.x2)))continue; if(hit({x1:s.x1-.5,x2:s.x2+.5,y1:s.y1-.5,y2:s.y2+.5},b))add(`SYM ${s.w.id} thru ${b.id}`,s.w,b.w)}
  }
  for(const b of sym){for(const d of q.bars.values()){const r=d.dot?{x1:d.x1-3.9,x2:d.x1+3.9,y1:d.y-3.9,y2:d.y+3.9}:{x1:d.x1,x2:d.x2,y1:d.y-3,y2:d.y+3};if(hit(b,r))add(`SYMON ${b.id} on ${d.id}`,b.w)}
    for(const c of eq)if(hit(b,c))add(`SYMEQ ${b.id} ${c.id}`,b.w)}
  {
    const tx:any[]=[]; const W=(n:string)=>Math.min(100,n.length*6.6);
    for(const b of q.bars.values())if(!hidden.has(b.id)){const n=names.get(b.id)!;const x=b.dot?b.x1+9:b.x1;tx.push({id:"name "+n,x1:x,x2:x+W(n),y1:b.y-20,y2:b.y-9})}
    for(const c of eq){const n=names.get(c.id)!;const x=c.c.cx+(c.t?30:24);tx.push({id:"label "+c.id,x1:x,x2:x+Math.max(W(n),c.t?100:40),y1:c.c.cy-12,y2:c.c.cy+13})}
    for(const b of sym){const n=names.get(b.id)!;tx.push(b.s.vertical?{id:"sw "+b.id,x1:b.s.x+24,x2:b.s.x+24+Math.min(76,W(n)),y1:b.s.y-12,y2:b.s.y}:{id:"sw "+b.id,x1:b.s.x-20,x2:b.s.x-20+Math.min(76,W(n)),y1:b.s.y+21,y2:b.s.y+32})}
    for(const w of q.wires)if(w.role==='line'){const l=w.label;const x=l.vertical?l.x+16:l.below?l.x-12:l.x-40,y=l.vertical?l.y-13:l.below?l.y+3:l.y-25;tx.push({id:'line '+w.id,x1:x,x2:x+Math.max(40,W(names.get(w.id)!)),y1:y,y2:y+26,own:w.id})}
    for(const s of segs)for(const t of tx)if(hit(s,t))add(`TEXT ${s.w.id} over ${t.id}`,s.w);
    for(let i=0;i<tx.length;i++)for(let j=i+1;j<tx.length;j++)if(hit(tx[i],tx[j]))bad.push(`TXTTXT ${tx[i].id} / ${tx[j].id}`);
    for(const t of tx)for(const c of eq)if(hit(t,c))bad.push(`TXTEQ ${t.id} ${c.id}`);
  }
  return bad;
}
/* eslint-enable @typescript-eslint/no-explicit-any */

describe("arrangement drawings", () => {
  it.each(EVERY)("keeps one to three items per bay off names, labels, joints and switches: $kind $disconnectors $baysPoint", (options) => {
    let grid = board(empty(), options);
    clean(grid, "empty");
    for (let count = 1; count <= 3; count += 1) {
      for (const bay of bays(grid, "A")) grid = put(grid, count === 2 ? "motor" : "load", { bus: bay.id });
      clean(grid, `${count} items`);
    }
  });

  it("finds a clean place for a load and an infeed on every busbar", () => {
    for (const options of EVERY) {
      const grid = board(empty(), options);
      for (const bar of grid.buses!.filter((bus) => bus.kind === "busbar")) {
        for (const kind of ["load", "external_grid"] as const) clean(put(grid, kind, { bus: bar.id }), `${label(options)} ${kind} on ${bar.name}`);
      }
    }
  });

  it("puts three transformers between two boards apart, near their bays and on clean wires, with a cable beside them", { timeout: 60_000 }, () => {
    const below = [{ kind: "single" as const, count: 4 }, { kind: "double" as const, count: 4, disconnectors: true }];
    for (const upper of EVERY) for (const lower of below) for (const at of [{ x: 100, y: 1000 }, { x: 1700, y: 100 }, { x: 900, y: -900 }]) {
      const name = `${label(upper)} / ${lower.kind} at ${at.x},${at.y}`;
      let grid = board(board(empty(), { ...upper, vnKv: 132 }), { ...lower, name: "B", vnKv: 33 }, at);
      const [a, b] = [bays(grid, "A"), bays(grid, "B")];
      for (let i = 0; i < 3; i += 1) grid = put(grid, "transformer", { bus: a[i].id, bus2: b[i].id });
      const spots = grid.transformers!.map((item) => item.layout!);
      expect(new Set(spots.map((spot) => `${spot.x},${spot.y}`)).size, name).toBe(3);
      if (at.x === 100) spots.forEach((spot, i) => {
        expect(Math.abs(spot.x! + 58 - (a[i].layout!.x! + b[i].layout!.x!) / 2 - 10), `${name} transformer ${i}`).toBeLessThan(400);
        expect(spot.y!, name).toBeLessThan(at.y);
      });
      clean(put(grid, "line", { bus: a[3].id, bus2: b[3].id }), name);
    }
  });

  it("puts transformers between an ordinary busbar and an arrangement in the gap", () => {
    for (const options of EVERY) {
      let grid = board({ ...empty(), buses: [{ id: "top", name: "Top", vn_kv: 132, layout: { x: 100, y: 100, width: 300 } }] }, options, { x: 100, y: 500 });
      for (const bay of bays(grid, "A").slice(0, 2)) grid = put(grid, "transformer", { bus: "top", bus2: bay.id });
      for (const item of grid.transformers!) {
        expect(item.layout!.y!, label(options)).toBeGreaterThan(132);
        expect(item.layout!.y!, label(options)).toBeLessThan(500);
      }
      clean(grid, label(options));
    }
  });

  it("stays clean after Tidy with two boards, transformers and a cable", { timeout: 60_000 }, async () => {
    for (const options of EVERY) {
      let grid = board(board(empty(), { ...options, vnKv: 132 }), { name: "B", vnKv: 11 }, { x: 100, y: 1000 });
      const [a, b] = [bays(grid, "A"), bays(grid, "B")];
      for (let i = 0; i < 2; i += 1) grid = put(grid, "transformer", { bus: a[i].id, bus2: b[i].id });
      grid = put(grid, "line", { bus: a[2].id, bus2: b[3].id });
      clean(applyElkLayout(grid, await elkLayoutPositions(grid)), label(options));
    }
  });

  it("marks wires as crowded, and only then, when a busbar or joint is moved onto its neighbours", () => {
    let marked = 0;
    for (const options of EVERY) {
      let grid = board(empty(), options);
      for (const bay of bays(grid, "A")) grid = put(grid, "load", { bus: bay.id });
      for (const bus of grid.buses!) for (const [dx, dy] of [[0, 100], [60, 0], [0, -60], [0, 200]]) {
        const moved = { ...grid, buses: grid.buses!.map((item) => item.id === bus.id ? { ...item, layout: { ...item.layout, x: item.layout!.x! + dx, y: item.layout!.y! + dy } } : item) };
        marked += crowded(moved).length ? 1 : 0;
        // Names may meet when things are pushed together; wires may not.
        expect(faults(moved).filter((fault) => !/^(TEXT|TXTTXT|TXTEQ) /.test(fault)), `${label(options)} ${bus.name} ${dx},${dy}`).toEqual([]);
      }
    }
    expect(marked).toBeGreaterThan(0);
  }, 60_000);

  it("keeps generated routes clear or visibly crowded across single busbar sizes and moved busbars", () => {
    const crowdedCases = sweepSizes(["single"]);
    expect(crowdedCases.some((entry) => entry.startsWith("single moved S Bar 1 by 100px (compressed bar/node): switch-1, "))).toBe(true);
    expect(crowdedCases.some((entry) => entry.startsWith("single 10 ds=true dir=up:"))).toBe(false);
    expect(crowdedCases.filter((entry) => !entry.includes("(compressed bar/node)"))).toEqual([]);
  }, 120_000);

  it("leaves room between the switch names at a ring corner", () => {
    for (const count of [3, 4, 8]) {
      const grid = board(empty(), { kind: "ring", count, disconnectors: true });
      const names = geometry(grid).wires.flatMap((wire) => wire.switches).map((sw) => sw.vertical ? { x: sw.x + 24, y: sw.y } : { x: sw.x - 20, y: sw.y + 34 });
      names.forEach((p, i) => names.slice(i + 1).forEach((q) => expect(Math.abs(p.y - q.y) >= 20 || Math.abs(p.x - q.x) >= 60, `${count} ${JSON.stringify([p, q])}`).toBe(true)));
    }
  });
});

describe("arrangements on diagrams", () => {
  it("uses one free place on the diagram and another in the whole network", () => {
    for (const options of EVERY) {
      let grid = board(empty(), { name: "X", count: 6 });
      const ids: string[] = [];
      for (const [i, name] of ["A", "B"].entries()) {
        const diagram = createDiagram(grid, `D${i}`, { kind: "empty" });
        ids.push(diagram.id);
        grid = addArrangement(diagram.grid, { vnKv: 33, ...options, name }, { x: 100, y: 100 }, diagram.id).grid;
      }
      clean(grid, `${label(options)} whole network`);
      ids.forEach((id, i) => {
        const view = diagramView(grid, id);
        expect(view.buses!.length).toBe(grid.buses!.filter((bus) => bus.name!.startsWith(["A ", "B "][i])).length);
        expect(Math.min(...view.buses!.map((bus) => bus.layout!.x!))).toBeLessThan(200);
        clean(view, `${label(options)} diagram`);
      });
    }
  });

  it("finds the transformer place from the positions on the diagram", () => {
    for (const options of EVERY) {
      const start = createDiagram(empty(), "D", { kind: "empty" });
      let grid = addArrangement(start.grid, { vnKv: 33, ...options, name: "A" }, { x: 2000, y: 100 }, start.id).grid;
      grid = addArrangement(grid, { kind: "single", vnKv: 11, count: 4, name: "B" }, { x: 2000, y: 1000 }, start.id).grid;
      const view = diagramView(grid, start.id);
      const [hv, lv] = [bays(view, "A")[0].id, bays(view, "B")[0].id];
      const layout = transformerSpot(view, [hv, lv]);
      expect(layout.x).toBeGreaterThan(1700);
      clean({ ...view, transformers: [{ id: "t", name: "T", hv_bus: hv, lv_bus: lv, layout } as NonNullable<Grid["transformers"]>[number]] }, label(options));
    }
  });

  it("keeps items on a bay clear when an arrangement is added to another diagram", () => {
    let grid = board(empty(), { kind: "double", disconnectors: true });
    for (const bay of [...bays(grid, "A"), ...bays(grid, "A")]) grid = put(grid, "load", { bus: bay.id });
    const diagram = createDiagram(grid, "D", { kind: "empty" });
    clean(diagramView(addToDiagram(diagram.grid, diagram.id, grid.buses!.map((bus) => bus.id), true), diagram.id), "copy");
  });
});

it("shows crowded wires lighter and with a title in the exported drawing", () => {
  const grid = board(empty(), { disconnectors: true });
  expect(buildSldSvg(grid).svg).not.toContain("no free path");
  const moved = { ...grid, buses: grid.buses!.map((bus) => bus.name === "A Bar 1" ? { ...bus, layout: { ...bus.layout, y: bus.layout!.y! + 100 } } : bus) };
  const count = crowded(moved).length;
  expect(count).toBeGreaterThan(0);
  const { svg } = buildSldSvg(moved);
  expect(svg.match(/opacity="0\.6"><title>[^<]+ — Drawn close to other items: no free path<\/title>/g)).toHaveLength(count);
  expect(svg).toContain("<title>A DS 1.1 — Drawn close");
});

describe("arrangements next to other things", () => {
  const byName = (grid: Grid, name: string) => grid.buses!.find((bus) => bus.name === name)!;
  /** Pairs of bars or points on one level with less than 20 px between them. */
  const joined = (grid: Grid) => {
    const bars = [...geometry(grid).bars.values()];
    return bars.flatMap((a, i) => bars.slice(i + 1).filter((b) => Math.abs(a.y - b.y) < 20 && a.x1 - 19.9 < b.x2 && b.x1 - 19.9 < a.x2).map((b) => `${a.id}/${b.id}`));
  };
  const pair = () => board(board(empty(), { vnKv: 11, count: 3 }, { x: 100, y: 300 }), { name: "B", count: 3 }, { x: 640, y: 300 });

  it("never pulls a bar up to the next one for items placed on it", () => {
    for (const kind of ["external_grid", "load"] as const) for (const wantX of [undefined, 110, 570]) {
      let grid = pair();
      const bar = byName(grid, "A Bar 1").id;
      for (let i = 0; i < 8; i += 1) {
        grid = put(grid, kind, { bus: bar, position: spotOnBus(grid, bar, wantX, kind === "external_grid") });
        expect(joined(grid), `${kind} ${i} at ${wantX}`).toEqual([]);
        expect(crowded(grid), `${kind} ${i} at ${wantX}`).toEqual([]);
      }
    }
    let grid = board(empty(), { count: 2, sections: 2 });
    const bar = byName(grid, "A Bar 1");
    for (let i = 0; i < 7; i += 1) grid = put(grid, "load", { bus: bar.id, position: spotOnBus(grid, bar.id, bar.layout!.x! + bar.layout!.width! - 10) });
    expect(joined(grid)).toEqual([]);
  });

  it("stops a bar short of the next one and marks the wire when an item is dragged there", () => {
    const grid = put(pair(), "load", { bus: byName(pair(), "A Bar 1").id, position: { x: 700, y: 420 } });
    expect(joined(grid)).toEqual([]);
    expect(crowded(grid)).toEqual([`connection-${grid.loads![0].id}`]);
  });

  it("lets wires share only the stretch at their common connection point", () => {
    let compared = 0;
    for (const [dx, dy] of [[200, 120], [200, 180], [200, 240], [250, -60], [0, 120]]) {
      const start = board(empty(), { kind: "double" }, { x: 400, y: 400 });
      const [one, two] = bays(start, "A");
      const at = { x: one.layout!.x! + 10, y: one.layout!.y! + 32 };
      const grid = {
        ...start,
        buses: [...start.buses!, { id: "far", name: "Far", vn_kv: 11, layout: { x: at.x + dx, y: at.y + dy + (dy < 0 ? -400 : 400), width: 200 } }],
        transformers: [{ id: "tr", name: "T", hv_bus: one.id, lv_bus: "far", layout: { x: at.x + dx - 58, y: at.y + dy - 43 } }],
        lines: [{ id: "ln", name: "L", from_bus: two.id, to_bus: one.id, length_km: 1 }],
        switches: [...start.switches!, { id: "cb", name: "X", element_type: "line", element: "ln", bus: two.id, closed: false, kind: "CB" }],
      } as unknown as Grid;
      const wires = geometry(grid).wires.filter((wire) => !wire.crowded);
      const [cable, lead] = ["ln", "connection-tr-hv"].map((id) => wires.find((wire) => wire.id === id));
      if (!cable || !lead) continue;
      compared += 1;
      const pieces = (points: Array<[number, number]>) => points.slice(1).map((point, i) => [points[i], point]);
      for (const [a, b] of pieces(cable.points)) for (const [c, d] of pieces(lead.points)) for (const [along, across] of [[0, 1], [1, 0]]) {
        if ([b, c, d].some((point) => Math.abs(point[across] - a[across]) > 2)) continue;
        const low = Math.max(Math.min(a[along], b[along]), Math.min(c[along], d[along]));
        const high = Math.min(Math.max(a[along], b[along]), Math.max(c[along], d[along]));
        if (high - low <= 1) continue;
        const point = [at.x, geometry(grid).bars.get(one.id)!.y];
        expect(Math.abs(point[across] - a[across]) < 1 && point[along] >= low - 1 && point[along] <= high + 1, `${dx},${dy}: ${low}-${high}`).toBe(true);
      }
    }
    expect(compared).toBeGreaterThan(2);
  });

  it("draws a hop or marks the wire, however close an item is to the bar", () => {
    const start = board(empty(), { kind: "double" });
    const [upper, lower] = [byName(start, "A Bar 1"), byName(start, "A Bar 2")];
    let hops = 0;
    for (let below = 10; below <= 30; below += 0.5) {
      const grid = put(start, "load", { bus: upper.id });
      grid.loads![0].layout = { x: 232, y: lower.layout!.y! + 32 + below - 43 };
      const drawn = geometry(grid);
      const wire = drawn.wires.find((item) => item.role === "lead")!;
      const level = drawn.bars.get(lower.id)!.y;
      expect(Math.max(...wire.points.map((point) => point[1])), `${below}`).toBeGreaterThan(level - 5);
      const hop = pathOf(wire.points, wire.crossings).includes("A");
      expect(hop || !!wire.crowded, `${below} px below`).toBe(true);
      if (hop) hops += 1;
    }
    expect(hops).toBeGreaterThan(5);
  });

  it("draws and places quickly at any distance", () => {
    const start = board(empty(), { kind: "double" });
    const quick = (name: string, work: () => void) => {
      const times = [0, 1].map(() => { const from = performance.now(); work(); return performance.now() - from; });
      expect(Math.min(...times), name).toBeLessThan(200);
    };
    for (const size of [1e6, 1e7, 1e12, 1e300]) for (const value of [size, -size]) for (const axis of ["x", "y"]) for (const index of [0, 2]) {
      const grid = { ...start, buses: start.buses!.map((bus, i) => i === index ? { ...bus, layout: { ...bus.layout, [axis]: value } } : bus) };
      quick(`bus ${index} ${axis}=${value}`, () => geometry(grid));
    }
    for (const at of [1e5, 2e5, 1e12, 1e300]) {
      const grid = board(start, { name: "B", vnKv: 11 }, { x: at, y: at });
      quick(`boards ${at} apart`, () => transformerSpot(grid, [bays(grid, "A")[0].id, bays(grid, "B")[0].id]));
    }
  });

  it("adds the rest of a board where most of it is shown, and clear of other items", () => {
    for (const at of [{ x: 420, y: 220 }, { x: 460, y: 200 }, { x: 480, y: 260 }]) {
      const start = board(empty(), {});
      const [one, two, ...rest] = bays(start, "A");
      const diagram = createDiagram({ ...start, buses: [...start.buses!, { id: "six", name: "Bus 6", vn_kv: 33, layout: { ...at, width: 180 } }] }, "D", { kind: "empty" });
      let grid = addToDiagram(diagram.grid, diagram.id, [byName(start, "A Bar 1").id, one.id, two.id]);
      grid = addToDiagram(grid, diagram.id, ["six"], false, new Map([["six", at]]));
      const view = diagramView(addToDiagram(grid, diagram.id, rest.map((bus) => bus.id)), diagram.id);
      const [third, fourth] = rest.map((bus) => view.buses!.find((item) => item.id === bus.id)!.layout!);
      const other = view.buses!.find((item) => item.id === "six")!.layout!;
      for (const spot of [third, fourth]) {
        expect(spot.x! >= other.x! + 180 || spot.x! + 20 <= other.x! || spot.y! >= other.y! + 64 || spot.y! + 64 <= other.y!, `${at.x},${at.y}`).toBe(true);
      }
      expect([fourth.x! - third.x!, fourth.y! - third.y!]).toEqual([rest[1].layout!.x! - rest[0].layout!.x!, 0]);
    }
    const start = board(empty(), {});
    const diagram = createDiagram(start, "D", { kind: "empty" });
    const ids = start.buses!.map((bus) => bus.id);
    const [bar, third] = [byName(start, "A Bar 1").id, bays(start, "A")[2].id];
    let grid = removeFromDiagram(addToDiagram(diagram.grid, diagram.id, ids), diagram.id, third);
    grid = { ...grid, diagrams: grid.diagrams!.map((item) => ({ ...item, items: item.items!.map((entry) => entry.id === bar ? { ...entry, y: entry.y - 80 } : entry) })) };
    const levels = bays(diagramView(addToDiagram(grid, diagram.id, [third]), diagram.id), "A").map((bus) => bus.layout!.y);
    expect(new Set(levels).size).toBe(1);
  });

  it("keeps loads on a bay on their own side of another board", () => {
    for (const above of EVERY.filter((item) => item.baysPoint === "down")) for (const kind of ["single", "double"] as const) {
      const options = { ...above, name: "A", vnKv: 33 };
      let grid = board(board(empty(), options), { kind, count: 3, baysPoint: "up", name: "B", vnKv: 11 }, { x: 100, y: 200 + arrangementBounds(options).height });
      const bay = bays(grid, "B")[0].id;
      grid = put(grid, "transformer", { bus: bays(grid, "A")[0].id, bus2: bay });
      for (let i = 0; i < 3; i += 1) grid = put(grid, "load", { bus: bay });
      const drawn = geometry(grid);
      const levels = grid.buses!.filter((bus) => bus.kind === "busbar" && bus.name!.startsWith("A ")).map((bus) => drawn.bars.get(bus.id)!.y);
      const across = grid.loads!.filter((load) => drawn.wires.find((wire) => wire.elementId === load.id)!.crossings?.some((point) => levels.some((y) => Math.abs(y - point[1]) < 1)));
      expect(across, `${label(above)} / ${kind}`).toEqual([]);
      expect(crowded(grid), `${label(above)} / ${kind}`).toEqual([]);
    }
  });

  it("does not take ordinary buses joined by switches for an arrangement", async () => {
    const chain = {
      ...empty(),
      buses: [0, 1, 2, 3, 4, 5].map((i) => ({ id: `b${i}`, name: `Bus ${i}`, vn_kv: 11, kind: i === 1 ? "node" : "busbar", layout: { x: 100, y: 100 + 70 * i, width: 180 } })),
      switches: [0, 1, 2, 3, 4].map((i) => ({ id: `s${i}`, name: `S${i}`, element_type: "bus", bus: `b${i}`, element: `b${i + 1}`, closed: true })),
      loads: [{ id: "l", name: "L", bus: "b5", p_mw: 1, layout: { x: 30, y: 30 } }],
    } as unknown as Grid;
    expect(arrangementGroups(chain)).toEqual([]);
    const tidied = applyElkLayout(chain, await elkLayoutPositions(chain));
    expect(tidied.buses!.map((bus) => bus.layout!.y)).toEqual([12, 126, 240, 354, 468, 582]);
    expect(tidied.loads![0].layout).toMatchObject({ x: 64, y: 696 });
  });

  it("separates overlapping equipment on a board with Tidy and leaves the rest in place", async () => {
    let grid = board(empty(), {});
    for (const bay of bays(grid, "A")) grid = put(grid, "load", { bus: bay.id });
    grid = put(grid, "load", { bus: bays(grid, "A")[0].id });
    const first = grid.loads![0].layout!;
    grid.loads![4] = { ...grid.loads![4], layout: { x: first.x! + 4, y: first.y! + 4 } };
    const tidied = applyElkLayout(grid, await elkLayoutPositions(grid));
    clean(tidied, "after Tidy");
    const offsets = (item: Grid) => item.loads!.slice(0, 4).map((load, i) => [load.layout!.x! - bays(item, "A")[i].layout!.x!, load.layout!.y! - bays(item, "A")[i].layout!.y!]);
    expect(offsets(tidied)).toEqual(offsets(grid));
  });
});
