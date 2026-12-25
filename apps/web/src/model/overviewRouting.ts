/** Deterministic orthogonal router for the Substations overview.
 *
 *  Produces the same `GeoWire` / `SldGeometry` shape as `sldGeometry`, while
 *  guaranteeing that overview cables get distinct ports on block edges (>= 16 px
 *  apart, >= 12 px from corners), route through free horizontal lanes and
 *  vertical channels around blocks and inter-block transformers, avoid blocks
 *  and close parallel runs (< 6 px), and place labels in free space or hide them.
 */

import type { Grid } from "./flow";
import type { BoxNode, GeoBar, GeoSwitch, GeoWire, Pt, SldGeometry } from "./sldGeometry";
import { symbolHalf } from "./symbols";
import type { Substation, Switch } from "./voltgrid";

const PORT_GAP = 16;
const CORNER_PAD = 12;
const LANE_SEP = 10;
const MIN_WIRE_SEP = 6;
const LANE_STEP = 10;
const LANE_MARGIN = 26;
const SWITCH_AT = 38;
const SWITCH_CLEAR = 22;
const LABEL_W = 170;
const LABEL_H = 46;
const LABEL_MIN_SEG = 52;
const OBST_PAD = 6;
const BUCKET = 64;

type Side = "top" | "bottom";

type Obstacle = {
  idx: number;
  id: string;
  kind: string;
  isBlock: boolean;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
};

type HSeg = { y: number; x1: number; x2: number; wireId: string };
type VSeg = { x: number; y1: number; y2: number; wireId: string };
type Rect = { x1: number; y1: number; x2: number; y2: number };

type WireSpec = {
  id: string;
  elementId: string;
  role: "line" | "coupler" | "lead";
  bus: string;
  fromId: string;
  toId: string;
  fromFixedPt?: Pt;
  toFixedPt?: Pt;
  fromSideHint?: Side;
  toSideHint?: Side;
  startSwitches: Switch[];
  endSwitches: Switch[];
  forceOpen: boolean;
  isCoupler?: boolean;
};

const live = (item: { in_service?: boolean | null }) => item.in_service !== false;
const clamp = (v: number, lo: number, hi: number) => (hi < lo ? (lo + hi) / 2 : Math.min(hi, Math.max(lo, v)));
const segLen = (a: Pt, b: Pt) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const totalLen = (pts: Pt[]) => pts.slice(1).reduce((s, p, i) => s + segLen(pts[i], p), 0);

function tidy(points: Pt[]): Pt[] {
  const out: Pt[] = [];
  for (const pt of points) {
    const last = out[out.length - 1];
    if (last && Math.abs(last[0] - pt[0]) < 0.5 && Math.abs(last[1] - pt[1]) < 0.5) continue;
    const prev = out[out.length - 2];
    if (
      last &&
      prev &&
      ((Math.abs(prev[0] - last[0]) < 0.5 && Math.abs(last[0] - pt[0]) < 0.5) ||
        (Math.abs(prev[1] - last[1]) < 0.5 && Math.abs(last[1] - pt[1]) < 0.5))
    ) {
      out.pop();
    }
    out.push(pt);
  }
  return out;
}

function along(points: Pt[], distance: number): { x: number; y: number; vertical: boolean } {
  let left = Math.min(distance, totalLen(points) / 2);
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    const len = segLen(a, b);
    if (left <= len || i === points.length - 1) {
      const ratio = len ? Math.min(1, left / len) : 0;
      return {
        x: a[0] + (b[0] - a[0]) * ratio,
        y: a[1] + (b[1] - a[1]) * ratio,
        vertical: Math.abs(a[0] - b[0]) < 0.5,
      };
    }
    left -= len;
  }
  return { x: points[0]?.[0] ?? 0, y: points[0]?.[1] ?? 0, vertical: true };
}

function geoSwitch(sw: Switch, x: number, y: number, vertical: boolean): GeoSwitch {
  return {
    id: sw.id,
    x,
    y,
    vertical,
    subtype: [sw.kind ?? "CB", sw.instrument ?? ""].filter(Boolean).join("+").toUpperCase(),
    closed: sw.closed !== false,
    name: sw.name || sw.id,
    rating: sw.rated_breaking_ka ?? null,
  };
}

function rectsIntersect(a: Rect, b: Rect): boolean {
  return !(a.x2 <= b.x1 || b.x2 <= a.x1 || a.y2 <= b.y1 || b.y2 <= a.y1);
}

class SpatialIndex {
  readonly obstacles: Obstacle[];
  readonly obsById = new Map<string, Obstacle>();
  readonly obsSortedX: Obstacle[];
  readonly hSegs: HSeg[] = [];
  readonly vSegs: VSeg[] = [];
  private readonly hBuckets = new Map<number, HSeg[]>();
  private readonly vBuckets = new Map<number, VSeg[]>();
  private readonly obsYBuckets = new Map<number, Obstacle[]>();
  private readonly obsXBuckets = new Map<number, Obstacle[]>();
  private readonly obsStamp: Int32Array;
  private stamp = 0;

  constructor(obstacles: Obstacle[]) {
    this.obstacles = obstacles;
    this.obsStamp = new Int32Array(obstacles.length);
    for (let i = 0; i < obstacles.length; i += 1) {
      const o = obstacles[i];
      o.idx = i;
      this.obsById.set(o.id, o);
      const yb0 = Math.floor(o.y1 / BUCKET);
      const yb1 = Math.floor(o.y2 / BUCKET);
      for (let b = yb0; b <= yb1; b += 1) {
        let list = this.obsYBuckets.get(b);
        if (!list) this.obsYBuckets.set(b, (list = []));
        list.push(o);
      }
      const xb0 = Math.floor(o.x1 / BUCKET);
      const xb1 = Math.floor(o.x2 / BUCKET);
      for (let b = xb0; b <= xb1; b += 1) {
        let list = this.obsXBuckets.get(b);
        if (!list) this.obsXBuckets.set(b, (list = []));
        list.push(o);
      }
    }
    this.obsSortedX = [...obstacles].sort((a, b) => a.x1 - b.x1);
  }

  addWire(wireId: string, pts: Pt[]): void {
    for (let i = 1; i < pts.length; i += 1) {
      const a = pts[i - 1];
      const b = pts[i];
      if (Math.abs(a[1] - b[1]) < 0.5) {
        const seg: HSeg = { y: (a[1] + b[1]) / 2, x1: Math.min(a[0], b[0]), x2: Math.max(a[0], b[0]), wireId };
        if (seg.x2 - seg.x1 < 0.5) continue;
        this.hSegs.push(seg);
        const bk = Math.floor(seg.y / BUCKET);
        let list = this.hBuckets.get(bk);
        if (!list) this.hBuckets.set(bk, (list = []));
        list.push(seg);
      } else if (Math.abs(a[0] - b[0]) < 0.5) {
        const seg: VSeg = { x: (a[0] + b[0]) / 2, y1: Math.min(a[1], b[1]), y2: Math.max(a[1], b[1]), wireId };
        if (seg.y2 - seg.y1 < 0.5) continue;
        this.vSegs.push(seg);
        const bk = Math.floor(seg.x / BUCKET);
        let list = this.vBuckets.get(bk);
        if (!list) this.vBuckets.set(bk, (list = []));
        list.push(seg);
      }
    }
  }

  reservePortStub(wireId: string, pt: Pt, dir: 1 | -1, len = 12): void {
    const y1 = Math.min(pt[1], pt[1] + dir * len);
    const y2 = Math.max(pt[1], pt[1] + dir * len);
    const seg: VSeg = { x: pt[0], y1, y2, wireId };
    this.vSegs.push(seg);
    const bk = Math.floor(seg.x / BUCKET);
    let list = this.vBuckets.get(bk);
    if (!list) this.vBuckets.set(bk, (list = []));
    list.push(seg);
  }

  hasHConflict(y: number, x1: number, x2: number, sep: number, ignoreWireId?: string): boolean {
    const b0 = Math.floor((y - sep) / BUCKET);
    const b1 = Math.floor((y + sep) / BUCKET);
    for (let bk = b0; bk <= b1; bk += 1) {
      const list = this.hBuckets.get(bk);
      if (!list) continue;
      for (const s of list) {
        if (s.wireId === ignoreWireId) continue;
        if (Math.abs(s.y - y) < sep && Math.min(s.x2, x2) > Math.max(s.x1, x1) + 0.5) return true;
      }
    }
    return false;
  }

  hasVConflict(x: number, y1: number, y2: number, sep: number, ignoreWireId?: string): boolean {
    const b0 = Math.floor((x - sep) / BUCKET);
    const b1 = Math.floor((x + sep) / BUCKET);
    for (let bk = b0; bk <= b1; bk += 1) {
      const list = this.vBuckets.get(bk);
      if (!list) continue;
      for (const s of list) {
        if (s.wireId === ignoreWireId) continue;
        if (Math.abs(s.x - x) < sep && Math.min(s.y2, y2) > Math.max(s.y1, y1) + 0.5) return true;
      }
    }
    return false;
  }

  segmentHitsObstacle(
    a: Pt,
    b: Pt,
    endA: string,
    endB: string,
    pad: number,
    isFirstSeg: boolean,
    isLastSeg: boolean,
    hasFixedA: boolean,
    hasFixedB: boolean,
  ): boolean {
    const horiz = Math.abs(a[1] - b[1]) < 0.5;
    const minX = Math.min(a[0], b[0]);
    const maxX = Math.max(a[0], b[0]);
    const minY = Math.min(a[1], b[1]);
    const maxY = Math.max(a[1], b[1]);

    const b0 = horiz ? Math.floor((a[1] - pad) / BUCKET) : Math.floor((a[0] - pad) / BUCKET);
    const b1 = horiz ? Math.floor((a[1] + pad) / BUCKET) : Math.floor((a[0] + pad) / BUCKET);
    const buckets = horiz ? this.obsYBuckets : this.obsXBuckets;
    const stamp = (this.stamp += 1);

    for (let bk = b0; bk <= b1; bk += 1) {
      const list = buckets.get(bk);
      if (!list) continue;
      for (const o of list) {
        if (this.obsStamp[o.idx] === stamp) continue;
        this.obsStamp[o.idx] = stamp;
        const isEndA = o.id === endA;
        const isEndB = o.id === endB;
        if (!isEndA && !isEndB) {
          const ox1 = o.x1 - pad;
          const ox2 = o.x2 + pad;
          const oy1 = o.y1 - pad;
          const oy2 = o.y2 + pad;
          if (horiz) {
            if (a[1] >= oy1 && a[1] <= oy2 && maxX >= ox1 && minX <= ox2) return true;
          } else {
            if (a[0] >= ox1 && a[0] <= ox2 && maxY >= oy1 && minY <= oy2) return true;
          }
          continue;
        }

        // Endpoint obstacle: wire may only touch its own port on the outside or its lead terminal.
        if (o.isBlock) {
          const touchesStart = isEndA && isFirstSeg;
          const touchesEnd = isEndB && isLastSeg;
          if (horiz) {
            if (a[1] >= o.y1 - 0.5 && a[1] <= o.y2 + 0.5 && maxX > o.x1 + 0.5 && minX < o.x2 - 0.5) return true;
            if (!touchesStart && !touchesEnd && a[1] >= o.y1 && a[1] <= o.y2 && maxX >= o.x1 && minX <= o.x2) return true;
          } else {
            if (a[0] >= o.x1 - 0.5 && a[0] <= o.x2 + 0.5 && maxY > o.y1 + 0.5 && minY < o.y2 - 0.5) return true;
            if (!touchesStart && !touchesEnd && a[0] >= o.x1 && a[0] <= o.x2 && maxY >= o.y1 && minY <= o.y2) return true;
          }
        } else {
          const allowEquipLead =
            ((isEndA && isFirstSeg && hasFixedA) || (isEndB && isLastSeg && hasFixedB)) && !horiz;
          if (allowEquipLead) continue;
          if (horiz) {
            if (a[1] >= o.y1 && a[1] <= o.y2 && maxX >= o.x1 && minX <= o.x2) return true;
          } else {
            if (a[0] >= o.x1 && a[0] <= o.x2 && maxY >= o.y1 && minY <= o.y2) return true;
          }
        }
      }
    }
    return false;
  }

  isPathClear(
    pts: Pt[],
    endA: string,
    endB: string,
    pad: number,
    sep: number,
    hasFixedA: boolean,
    hasFixedB: boolean,
    ignoreWireId?: string,
  ): boolean {
    const clean = tidy(pts);
    if (clean.length < 2) return false;
    for (let i = 1; i < clean.length; i += 1) {
      const a = clean[i - 1];
      const b = clean[i];
      const horiz = Math.abs(a[1] - b[1]) < 0.5;
      const vert = Math.abs(a[0] - b[0]) < 0.5;
      if (!horiz && !vert) return false;
      if (horiz) {
        if (this.hasHConflict(a[1], Math.min(a[0], b[0]), Math.max(a[0], b[0]), sep, ignoreWireId)) return false;
      } else {
        if (this.hasVConflict(a[0], Math.min(a[1], b[1]), Math.max(a[1], b[1]), sep, ignoreWireId)) return false;
      }
      if (this.segmentHitsObstacle(a, b, endA, endB, pad, i === 1, i === clean.length - 1, hasFixedA, hasFixedB)) {
        return false;
      }
    }
    return true;
  }

  /** Furthest Y reachable from `pt` in direction `dir` (+1 down, -1 up) before hitting any obstacle. */
  maxVerticalReach(
    x: number,
    startY: number,
    dir: 1 | -1,
    limitY: number,
    endA: string,
    endB: string,
    pad: number,
  ): number {
    const xb0 = Math.floor((x - pad) / BUCKET);
    const xb1 = Math.floor((x + pad) / BUCKET);
    const stamp = (this.stamp += 1);
    let best = limitY;

    for (let bk = xb0; bk <= xb1; bk += 1) {
      const list = this.obsXBuckets.get(bk);
      if (!list) continue;
      for (const o of list) {
        if (this.obsStamp[o.idx] === stamp) continue;
        this.obsStamp[o.idx] = stamp;
        if (o.id === endA || o.id === endB) continue;
        if (x < o.x1 - pad || x > o.x2 + pad) continue;
        if (dir > 0) {
          if (o.y1 - pad >= startY && o.y1 - pad < best) best = o.y1 - pad - 1;
        } else {
          if (o.y2 + pad <= startY && o.y2 + pad > best) best = o.y2 + pad + 1;
        }
      }
    }
    return best;
  }

  freeVerticalChannels(yMin: number, yMax: number, preferX: number, pad: number, step = LANE_STEP): number[] {
    const blocked: Array<[number, number]> = [];
    for (const o of this.obsSortedX) {
      if (o.y2 + pad < yMin || o.y1 - pad > yMax) continue;
      const x1 = o.x1 - pad;
      const x2 = o.x2 + pad;
      const last = blocked[blocked.length - 1];
      if (last && x1 <= last[1]) {
        if (x2 > last[1]) last[1] = x2;
      } else {
        blocked.push([x1, x2]);
      }
    }

    const candidates: number[] = [];
    if (blocked.length === 0) {
      candidates.push(preferX);
      for (let s = step; s <= 240; s += step) {
        candidates.push(preferX + s, preferX - s);
      }
      return candidates;
    }

    // Outer left and outer right channels
    const minLeft = blocked[0][0] - step;
    const maxRight = blocked[blocked.length - 1][1] + step;
    for (let k = 0; k < 40; k += 1) {
      candidates.push(minLeft - k * step);
      candidates.push(maxRight + k * step);
    }

    // Internal gaps between blocked X intervals
    for (let i = 1; i < blocked.length; i += 1) {
      const gx1 = blocked[i - 1][1] + 2;
      const gx2 = blocked[i][0] - 2;
      if (gx2 < gx1) continue;
      const mid = (gx1 + gx2) / 2;
      candidates.push(mid);
      for (let offset = step; mid + offset <= gx2 || mid - offset >= gx1; offset += step) {
        if (mid + offset <= gx2) candidates.push(mid + offset);
        if (mid - offset >= gx1) candidates.push(mid - offset);
      }
    }

    candidates.sort((a, b) => Math.abs(a - preferX) - Math.abs(b - preferX));
    return candidates;
  }
}

function candidateLanes(
  py: number,
  qy: number,
  sideP: Side,
  sideQ: Side,
  preferLowerSpace: boolean,
  obs: Obstacle[],
  margin: number,
  step: number,
  loBound?: number,
  hiBound?: number,
): number[] {
  const out: number[] = [];
  const seen = new Set<number>();
  const add = (y: number) => {
    const r = Math.round(y * 2) / 2;
    if (!seen.has(r)) {
      seen.add(r);
      out.push(r);
    }
  };

  if (sideP !== sideQ) {
    let lo = Math.min(py, qy) + margin;
    let hi = Math.max(py, qy) - margin;
    if (loBound !== undefined) lo = Math.max(lo, loBound);
    if (hiBound !== undefined) hi = Math.min(hi, hiBound);
    if (lo <= hi) {
      if (preferLowerSpace) {
        const lowerEdge = Math.max(py, qy);
        const preferredHi = Math.min(hi, lowerEdge - 56);
        for (let y = lo; y <= preferredHi; y += step) add(y);
      }
      const mid = (lo + hi) / 2;
      add(mid);
      for (let s = step; mid - s >= lo || mid + s <= hi; s += step) {
        if (mid - s >= lo) add(mid - s);
        if (mid + s <= hi) add(mid + s);
      }
    }
    let tightLo = Math.min(py, qy) + 8;
    let tightHi = Math.max(py, qy) - 8;
    if (loBound !== undefined) tightLo = Math.max(tightLo, loBound);
    if (hiBound !== undefined) tightHi = Math.min(tightHi, hiBound);
    if (tightLo <= tightHi && tightHi - tightLo < 100) {
      for (let y = tightLo; y <= tightHi; y += step) add(y);
    }
  } else {
    const dir = sideP === "bottom" ? 1 : -1;
    const start = dir > 0 ? Math.max(py, qy) + margin : Math.min(py, qy) - margin;
    for (let k = 0; k < 24; k += 1) add(start + dir * k * step);
    for (const o of obs) {
      if (dir > 0 && o.y2 >= Math.max(py, qy)) add(o.y2 + margin);
      if (dir < 0 && o.y1 <= Math.min(py, qy)) add(o.y1 - margin);
    }
  }
  return out;
}

function exitLaneOffsets(py: number, side: Side, limitCount: number, margin: number, step: number, preferLabel = false): number[] {
  const dir = side === "bottom" ? 1 : -1;
  const out: number[] = [];
  if (preferLabel) {
    for (let k = 0; k < limitCount; k += 1) out.push(py + dir * (58 + k * step));
    for (let k = 0; k < 4; k += 1) out.push(py + dir * (margin + k * step));
  } else {
    for (let k = 0; k < limitCount; k += 1) out.push(py + dir * (margin + k * step));
  }
  return out;
}

function addGapLanes(
  intervals: Array<[number, number]>,
  nearA: number,
  nearB: number,
  denseAll: boolean,
  out: number[],
): void {
  const starts = [...new Set(intervals.map(([s]) => Math.round(s)))].sort((a, b) => a - b);
  const ends = [...new Set(intervals.map(([, e]) => Math.round(e)))].sort((a, b) => a - b);
  let si = 0;
  for (const a of ends) {
    while (si < starts.length && starts[si] <= a + 8) si += 1;
    if (si >= starts.length) break;
    const b = starts[si];
    const gap = b - a;
    if (gap < 10) continue;
    const isNear =
      denseAll ||
      Math.abs(a - nearA) < 220 ||
      Math.abs(b - nearA) < 220 ||
      Math.abs(a - nearB) < 220 ||
      Math.abs(b - nearB) < 220;
    if (isNear && gap <= 260) {
      for (let v = a + 4; v <= b - 4; v += 8) out.push(v);
    } else {
      out.push(a + 8, a + 20, (a + b) / 2, b - 20, b - 8);
    }
  }
}

function astarRoute(
  idx: SpatialIndex,
  wireId: string,
  p: Pt,
  sideP: Side,
  q: Pt,
  sideQ: Side,
  endA: string,
  endB: string,
  hasFixedA: boolean,
  hasFixedB: boolean,
  pad: number,
  sep: number,
  allowSoftViolations: boolean,
  marginX: number,
  marginY: number,
  budget: { remaining: number },
): { points: Pt[]; soft: boolean; exhausted?: boolean } | null {
  if (budget.remaining <= 0) return null;

  const boxMinX = Math.min(p[0], q[0]) - marginX;
  const boxMaxX = Math.max(p[0], q[0]) + marginX;
  const boxMinY = Math.min(p[1], q[1]) - marginY;
  const boxMaxY = Math.max(p[1], q[1]) + marginY;

  const localObs =
    idx.obstacles.length <= 60
      ? idx.obstacles
      : idx.obstacles.filter((o) => o.x2 >= boxMinX && o.x1 <= boxMaxX && o.y2 >= boxMinY && o.y1 <= boxMaxY);

  const pDir = sideP === "bottom" ? 1 : -1;
  const qDir = sideQ === "bottom" ? 1 : -1;
  const xsRaw: number[] = [p[0], q[0]];
  const ysRaw: number[] = [
    p[1],
    q[1],
    p[1] + pDir * 6,
    p[1] + pDir * 12,
    p[1] + pDir * 18,
    p[1] + pDir * 24,
    q[1] + qDir * 6,
    q[1] + qDir * 12,
    q[1] + qDir * 18,
    q[1] + qDir * 24,
  ];

  let minOX = Math.min(p[0], q[0]);
  let maxOX = Math.max(p[0], q[0]);
  let minOY = Math.min(p[1], q[1]);
  let maxOY = Math.max(p[1], q[1]);
  const xIntervals: Array<[number, number]> = [];
  const yIntervals: Array<[number, number]> = [];
  for (const o of localObs) {
    if (o.x1 < minOX) minOX = o.x1;
    if (o.x2 > maxOX) maxOX = o.x2;
    if (o.y1 < minOY) minOY = o.y1;
    if (o.y2 > maxOY) maxOY = o.y2;
    xsRaw.push(o.x1 - 6, o.x2 + 6);
    ysRaw.push(o.y1 - 6, o.y2 + 6);
    xIntervals.push([o.x1, o.x2]);
    yIntervals.push([o.y1, o.y2]);
  }
  for (let k = 1; k <= 8; k += 1) {
    xsRaw.push(minOX - k * 14, maxOX + k * 14);
    ysRaw.push(minOY - k * 14, maxOY + k * 14);
  }

  const dense = localObs.length <= 50;
  addGapLanes(xIntervals, p[0], q[0], dense, xsRaw);
  addGapLanes(yIntervals, p[1], q[1], dense, ysRaw);

  // Add lanes beside already-routed wires near endpoints (or everywhere in small grids) so cables thread past >= 6 px apart.
  for (const s of idx.hSegs) {
    if (s.y < minOY - 80 || s.y > maxOY + 80 || s.x2 < boxMinX || s.x1 > boxMaxX) continue;
    if (dense || Math.abs(s.y - p[1]) < 240 || Math.abs(s.y - q[1]) < 240) {
      ysRaw.push(s.y - 6, s.y + 6);
    }
  }
  for (const s of idx.vSegs) {
    if (s.x < minOX - 80 || s.x > maxOX + 80 || s.y2 < boxMinY || s.y1 > boxMaxY) continue;
    if (dense || Math.abs(s.x - p[0]) < 240 || Math.abs(s.x - q[0]) < 240) {
      xsRaw.push(s.x - 6, s.x + 6);
    }
  }

  const dedup = (vals: number[], keepA: number, keepB: number) => {
    const rA = Math.round(keepA);
    const rB = Math.round(keepB);
    const sorted = [...new Set(vals.map((v) => Math.round(v)))].sort((a, b) => a - b);
    const out: number[] = [];
    for (const v of sorted) {
      if (v === rA || v === rB) {
        if (out.length && out[out.length - 1] !== rA && out[out.length - 1] !== rB && v - out[out.length - 1] < 6) {
          out.pop();
        }
        out.push(v);
      } else if (out.length === 0 || v - out[out.length - 1] >= 6) {
        out.push(v);
      }
    }
    return out;
  };

  const xs = dedup(xsRaw, p[0], q[0]);
  const ys = dedup(ysRaw, p[1], q[1]);

  const xiA = xs.indexOf(Math.round(p[0]));
  const yiA = ys.indexOf(Math.round(p[1]));
  const xiB = xs.indexOf(Math.round(q[0]));
  const yiB = ys.indexOf(Math.round(q[1]));
  if (xiA < 0 || yiA < 0 || xiB < 0 || yiB < 0) return null;

  const nx = xs.length;
  const ny = ys.length;
  const totalStates = nx * ny * 3;
  const dist = new Float64Array(totalStates).fill(Infinity);
  const parent = new Int32Array(totalStates).fill(-1);
  const closed = new Uint8Array(totalStates);

  const heapState: number[] = [];
  const heapScore: number[] = [];
  const pushHeap = (state: number, score: number) => {
    heapState.push(state);
    heapScore.push(score);
    let i = heapState.length - 1;
    while (i > 0) {
      const pIdx = (i - 1) >> 1;
      if (heapScore[pIdx] <= heapScore[i]) break;
      [heapState[pIdx], heapState[i]] = [heapState[i], heapState[pIdx]];
      [heapScore[pIdx], heapScore[i]] = [heapScore[i], heapScore[pIdx]];
      i = pIdx;
    }
  };
  const popHeap = (): number => {
    const top = heapState[0];
    const lastS = heapState.pop()!;
    const lastF = heapScore.pop()!;
    if (heapState.length > 0) {
      heapState[0] = lastS;
      heapScore[0] = lastF;
      let i = 0;
      const len = heapState.length;
      while (true) {
        let best = i;
        const l = 2 * i + 1;
        const r = 2 * i + 2;
        if (l < len && heapScore[l] < heapScore[best]) best = l;
        if (r < len && heapScore[r] < heapScore[best]) best = r;
        if (best === i) break;
        [heapState[i], heapState[best]] = [heapState[best], heapState[i]];
        [heapScore[i], heapScore[best]] = [heapScore[best], heapScore[i]];
        i = best;
      }
    }
    return top;
  };

  const startState = (yiA * nx + xiA) * 3;
  dist[startState] = 0;
  pushHeap(startState, Math.abs(xs[xiA] - xs[xiB]) + Math.abs(ys[yiA] - ys[yiB]));

  const dirs: Array<[number, number, number]> = [
    [1, 0, 1],
    [-1, 0, 1],
    [0, 1, 2],
    [0, -1, 2],
  ];

  let bestGoal = -1;
  let expansions = 0;
  const maxExp = Math.min(8000, budget.remaining);

  while (heapState.length > 0 && expansions < maxExp) {
    const state = popHeap();
    if (closed[state]) continue;
    closed[state] = 1;
    expansions += 1;

    const dir = state % 3;
    const cell = (state - dir) / 3;
    const xi = cell % nx;
    const yi = (cell - xi) / nx;

    if (xi === xiB && yi === yiB && dir !== 0) {
      bestGoal = state;
      break;
    }

    const curX = xs[xi];
    const curY = ys[yi];
    const isStart = xi === xiA && yi === yiA && dir === 0;

    for (const [dx, dy, nextDir] of dirs) {
      const nxi = xi + dx;
      const nyi = yi + dy;
      if (nxi < 0 || nxi >= nx || nyi < 0 || nyi >= ny) continue;

      if (isStart) {
        if (nextDir !== 2) continue;
        if (sideP === "bottom" && dy < 0) continue;
        if (sideP === "top" && dy > 0) continue;
      }
      const hitsGoal = nxi === xiB && nyi === yiB;
      if (hitsGoal) {
        if (nextDir !== 2) continue;
        if (sideQ === "bottom" && dy > 0) continue;
        if (sideQ === "top" && dy < 0) continue;
      }

      const nextX = xs[nxi];
      const nextY = ys[nyi];
      const a: Pt = [curX, curY];
      const b: Pt = [nextX, nextY];

      let penalty = 0;
      const horiz = nextDir === 1;
      const wireConflict = horiz
        ? idx.hasHConflict(curY, Math.min(curX, nextX), Math.max(curX, nextX), sep, wireId)
        : idx.hasVConflict(curX, Math.min(curY, nextY), Math.max(curY, nextY), sep, wireId);
      if (wireConflict) {
        if (!allowSoftViolations) continue;
        const tightConflict = horiz
          ? idx.hasHConflict(curY, Math.min(curX, nextX), Math.max(curX, nextX), 1.5, wireId)
          : idx.hasVConflict(curX, Math.min(curY, nextY), Math.max(curY, nextY), 1.5, wireId);
        penalty += tightConflict ? 50_000 : 400;
      }
      const obsHit = idx.segmentHitsObstacle(a, b, endA, endB, pad, isStart, hitsGoal, hasFixedA, hasFixedB);
      if (obsHit) {
        if (!allowSoftViolations) continue;
        penalty += 10_000_000;
      }

      const stepCost =
        Math.abs(nextX - curX) + Math.abs(nextY - curY) + (dir !== 0 && dir !== nextDir ? 40 : 0) + penalty;
      const nextState = (nyi * nx + nxi) * 3 + nextDir;
      const nd = dist[state] + stepCost;
      if (nd < dist[nextState]) {
        dist[nextState] = nd;
        parent[nextState] = state;
        const turnH = nextX !== xs[xiB] && nextY !== ys[yiB] ? 40 : 0;
        const h = Math.abs(nextX - xs[xiB]) + Math.abs(nextY - ys[yiB]) + turnH;
        pushHeap(nextState, nd + h);
      }
    }
  }

  budget.remaining -= expansions;
  if (bestGoal < 0) return null;

  const rev: Pt[] = [];
  let cur = bestGoal;
  while (cur >= 0) {
    const dir = cur % 3;
    const cell = (cur - dir) / 3;
    const xi = cell % nx;
    const yi = (cell - xi) / nx;
    rev.push([xs[xi], ys[yi]]);
    cur = parent[cur];
  }
  rev.reverse();
  if (rev.length >= 2) {
    rev[0] = p;
    rev[rev.length - 1] = q;
  }
  const clean = tidy(rev);
  const soft = allowSoftViolations && !idx.isPathClear(clean, endA, endB, 1, MIN_WIRE_SEP, hasFixedA, hasFixedB, wireId);
  return { points: clean, soft };
}

function buildWireSpecs(
  origGrid: Grid,
  shown: Grid,
  bars: Map<string, GeoBar>,
  centres: Map<string, { cx: number; cy: number }>,
): WireSpec[] {
  // Match switches against the REAL unprojected grid so 3-winding transformers
  // with two windings in the same block never share a winding breaker.
  const origSwitchesOf = new Map<string, Switch[]>();
  for (const sw of origGrid.switches ?? []) {
    let list = origSwitchesOf.get(sw.element);
    if (!list) origSwitchesOf.set(sw.element, (list = []));
    list.push(sw);
  }
  const origLnById = new Map((origGrid.lines ?? []).map((l) => [l.id, l]));
  const origTrById = new Map((origGrid.transformers ?? []).map((t) => [t.id, t]));
  const origT3ById = new Map((origGrid.transformers3w ?? []).map((t) => [t.id, t]));

  const specs: WireSpec[] = [];

  for (const tr of shown.transformers ?? []) {
    const at = centres.get(tr.id);
    if (!at) continue;
    const hvBar = bars.get(tr.hv_bus);
    const lvBar = bars.get(tr.lv_bus);
    if (!hvBar || !lvBar) continue;
    const hvUp = hvBar.y <= lvBar.y;
    const half = symbolHalf("transformer");
    const origTr = origTrById.get(tr.id);
    const own = (origSwitchesOf.get(tr.id) ?? []).filter((sw) => sw.element_type === "transformer");
    const hvSw = origTr ? own.filter((sw) => sw.bus === origTr.hv_bus) : own.filter((sw) => sw.bus === tr.hv_bus);
    const lvSw = origTr ? own.filter((sw) => sw.bus === origTr.lv_bus) : own.filter((sw) => sw.bus === tr.lv_bus);
    const oos = !live(tr);
    specs.push({
      id: `connection-${tr.id}-hv`,
      elementId: tr.id,
      role: "lead",
      bus: tr.hv_bus,
      fromId: tr.hv_bus,
      toId: tr.id,
      toFixedPt: [at.cx, at.cy + (hvUp ? -half : half)],
      toSideHint: hvUp ? "top" : "bottom",
      startSwitches: hvSw,
      endSwitches: [],
      forceOpen: oos,
    });
    specs.push({
      id: `connection-${tr.id}-lv`,
      elementId: tr.id,
      role: "lead",
      bus: tr.lv_bus,
      fromId: tr.lv_bus,
      toId: tr.id,
      toFixedPt: [at.cx, at.cy + (hvUp ? half : -half)],
      toSideHint: hvUp ? "bottom" : "top",
      startSwitches: lvSw,
      endSwitches: [],
      forceOpen: oos,
    });
  }

  for (const t3 of shown.transformers3w ?? []) {
    const at = centres.get(t3.id);
    if (!at) continue;
    const midX = (id: string) => {
      const b = bars.get(id);
      return b ? (b.x1 + b.x2) / 2 : 0;
    };
    const mvLeft = midX(t3.mv_bus) <= midX(t3.lv_bus);
    const origT3 = origT3ById.get(t3.id);
    const own = (origSwitchesOf.get(t3.id) ?? []).filter((sw) => sw.element_type === "transformer3w");
    const oos = !live(t3);
    const windings: Array<{
      key: "hv" | "mv" | "lv";
      bus: string;
      origBus: string;
      pt: Pt;
      side: Side;
    }> = [
      { key: "hv", bus: t3.hv_bus, origBus: origT3?.hv_bus ?? t3.hv_bus, pt: [at.cx, at.cy - 25], side: "top" },
      {
        key: "mv",
        bus: t3.mv_bus,
        origBus: origT3?.mv_bus ?? t3.mv_bus,
        pt: [at.cx + (mvLeft ? -10 : 10), at.cy + 25],
        side: "bottom",
      },
      {
        key: "lv",
        bus: t3.lv_bus,
        origBus: origT3?.lv_bus ?? t3.lv_bus,
        pt: [at.cx + (mvLeft ? 10 : -10), at.cy + 25],
        side: "bottom",
      },
    ];
    for (const w of windings) {
      if (!bars.has(w.bus)) continue;
      specs.push({
        id: `connection-${t3.id}-${w.key}`,
        elementId: t3.id,
        role: "lead",
        bus: w.bus,
        fromId: w.bus,
        toId: t3.id,
        toFixedPt: w.pt,
        toSideHint: w.side,
        startSwitches: own.filter((sw) => sw.bus === w.origBus),
        endSwitches: [],
        forceOpen: oos,
      });
    }
  }

  for (const ln of shown.lines ?? []) {
    if (!bars.has(ln.from_bus) || !bars.has(ln.to_bus) || ln.from_bus === ln.to_bus) continue;
    const origLn = origLnById.get(ln.id);
    const own = (origSwitchesOf.get(ln.id) ?? []).filter((sw) => sw.element_type === "line");
    const startSw = origLn ? own.filter((sw) => sw.bus !== origLn.to_bus) : own.filter((sw) => sw.bus !== ln.to_bus);
    const endSw = origLn ? own.filter((sw) => sw.bus === origLn.to_bus) : own.filter((sw) => sw.bus === ln.to_bus);
    specs.push({
      id: ln.id,
      elementId: ln.id,
      role: "line",
      bus: ln.from_bus,
      fromId: ln.from_bus,
      toId: ln.to_bus,
      startSwitches: startSw,
      endSwitches: endSw,
      forceOpen: !live(ln),
    });
  }

  for (const sw of shown.switches ?? []) {
    if (sw.element_type !== "bus") continue;
    if (!bars.has(sw.bus) || !bars.has(sw.element) || sw.bus === sw.element) continue;
    specs.push({
      id: sw.id,
      elementId: sw.id,
      role: "coupler",
      bus: sw.bus,
      fromId: sw.bus,
      toId: sw.element,
      startSwitches: [sw],
      endSwitches: [],
      forceOpen: !live(sw),
      isCoupler: true,
    });
  }

  return specs;
}

function buildWireSwitches(spec: WireSpec, points: Pt[]): { switches: GeoSwitch[]; open: boolean } {
  const placedRaw: GeoSwitch[] = [];
  if (spec.isCoupler) {
    const sw = spec.startSwitches[0];
    if (sw) {
      const at = along(points, totalLen(points) / 2);
      placedRaw.push(geoSwitch(sw, at.x, at.y, at.vertical));
    }
  } else {
    spec.startSwitches.forEach((sw, i) => {
      const at = along(points, SWITCH_AT + i * 44);
      placedRaw.push(geoSwitch(sw, at.x, at.y, at.vertical));
    });
    const rev = [...points].reverse();
    spec.endSwitches.forEach((sw, i) => {
      const at = along(rev, SWITCH_AT + i * 44);
      placedRaw.push(geoSwitch(sw, at.x, at.y, at.vertical));
    });
  }
  const open = spec.forceOpen || placedRaw.some((sw) => !sw.closed);
  return { switches: placedRaw, open };
}

/** Fast provisional routing while dragging: keeps unattached wires from `prevGeometry` and draws simple orthogonal lines for attached wires. */
function routeProvisionalDrag(
  specs: WireSpec[],
  boxById: Map<string, BoxNode>,
  moving: Map<string, { x: number; y: number }>,
  prevGeometry: SldGeometry,
): GeoWire[] {
  const prevById = new Map(prevGeometry.wires.map((w) => [w.id, w]));
  const attached: WireSpec[] = [];
  const wires: GeoWire[] = [];

  for (const spec of specs) {
    if (moving.has(spec.fromId) || moving.has(spec.toId)) {
      attached.push(spec);
    } else {
      const prev = prevById.get(spec.id);
      if (prev) wires.push(prev);
      else attached.push(spec);
    }
  }

  const centerOf = (id: string, fixedPt?: Pt): Pt => {
    if (fixedPt) return fixedPt;
    const b = boxById.get(id);
    return b ? [b.x + b.w / 2, b.y + b.h / 2] : [0, 0];
  };

  // Group attached port ends per (block, side) so even provisional ports sit neatly on the edge.
  const portGroups = new Map<string, Array<{ spec: WireSpec; end: "from" | "to"; otherX: number; side: Side }>>();
  const attachedEnds = new Map<string, { p: Pt; q: Pt; sideA: Side; sideB: Side }>();

  for (const spec of attached) {
    const bA = boxById.get(spec.fromId);
    const bB = boxById.get(spec.toId);
    if (!bA || !bB) continue;
    const cA = centerOf(spec.fromId, spec.fromFixedPt);
    const cB = centerOf(spec.toId, spec.toFixedPt);

    let sideA: Side = spec.fromSideHint ?? "bottom";
    let sideB: Side = spec.toSideHint ?? "top";
    if (!spec.fromFixedPt && spec.toFixedPt) {
      sideA = bA.y + bA.h <= spec.toFixedPt[1] - 4 ? "bottom" : bA.y >= spec.toFixedPt[1] + 4 ? "top" : cA[1] <= cB[1] ? "bottom" : "top";
    } else if (spec.fromFixedPt && !spec.toFixedPt) {
      sideB = bB.y >= spec.fromFixedPt[1] + 4 ? "top" : bB.y + bB.h <= spec.fromFixedPt[1] - 4 ? "bottom" : cB[1] >= cA[1] ? "top" : "bottom";
    } else {
      if (bA.y + bA.h <= bB.y - 4) {
        sideA = "bottom";
        sideB = "top";
      } else if (bB.y + bB.h <= bA.y - 4) {
        sideA = "top";
        sideB = "bottom";
      } else {
        sideA = "bottom";
        sideB = "bottom";
      }
    }

    attachedEnds.set(spec.id, {
      p: spec.fromFixedPt ?? [cA[0], sideA === "top" ? bA.y : bA.y + bA.h],
      q: spec.toFixedPt ?? [cB[0], sideB === "top" ? bB.y : bB.y + bB.h],
      sideA,
      sideB,
    });
    if (!spec.fromFixedPt) {
      const k = `${spec.fromId}::${sideA}`;
      let list = portGroups.get(k);
      if (!list) portGroups.set(k, (list = []));
      list.push({ spec, end: "from", otherX: cB[0], side: sideA });
    }
    if (!spec.toFixedPt) {
      const k = `${spec.toId}::${sideB}`;
      let list = portGroups.get(k);
      if (!list) portGroups.set(k, (list = []));
      list.push({ spec, end: "to", otherX: cA[0], side: sideB });
    }
  }

  for (const [key, list] of portGroups) {
    const [nodeId, side] = key.split("::") as [string, Side];
    const b = boxById.get(nodeId);
    if (!b) continue;
    list.sort((a, bItem) => a.otherX - bItem.otherX || a.spec.id.localeCompare(bItem.spec.id));
    const spanLo = b.x + CORNER_PAD;
    const spanHi = b.x + b.w - CORNER_PAD;
    const y = side === "top" ? b.y : b.y + b.h;
    const n = list.length;
    const avail = Math.max(0, spanHi - spanLo);
    const step = n > 1 ? Math.min(28, avail / (n - 1)) : 0;
    const startX = (spanLo + spanHi) / 2 - (step * (n - 1)) / 2;
    list.forEach((item, idx) => {
      const x = n === 1 ? Math.round(clamp(item.otherX, spanLo, spanHi)) : Math.round(startX + idx * step);
      const entry = attachedEnds.get(item.spec.id)!;
      if (item.end === "from") entry.p = [x, y];
      else entry.q = [x, y];
    });
  }

  attached.forEach((spec, idx) => {
    const ends = attachedEnds.get(spec.id);
    if (!ends) return;
    const { p, q, sideA, sideB } = ends;
    let points: Pt[];
    if (Math.abs(p[0] - q[0]) < 1 && sideA !== sideB) {
      points = [p, [p[0], q[1]]];
    } else if (sideA !== sideB && ((sideA === "bottom" && p[1] < q[1]) || (sideA === "top" && p[1] > q[1]))) {
      const midY = Math.round((p[1] + q[1]) / 2 + ((idx % 5) - 2) * 8);
      const clampedY = clamp(midY, Math.min(p[1], q[1]) + 10, Math.max(p[1], q[1]) - 10);
      points = tidy([p, [p[0], clampedY], [q[0], clampedY], q]);
    } else {
      const dir = sideA === "bottom" ? 1 : -1;
      const laneY = Math.round((dir > 0 ? Math.max(p[1], q[1]) : Math.min(p[1], q[1])) + dir * (20 + (idx % 6) * 8));
      points = tidy([p, [p[0], laneY], [q[0], laneY], q]);
    }
    const { switches: rawSw, open } = buildWireSwitches(spec, points);
    const switches = rawSw.filter((sw) => spec.role !== "line" || !sw.closed);
    wires.push({
      id: spec.id,
      elementId: spec.elementId,
      role: spec.role,
      bus: spec.bus,
      points,
      switches,
      label: { x: points[0][0], y: points[0][1], vertical: true },
      open,
      hideLabel: true,
    });
  });

  return wires;
}

/** Route all wires for the Substations overview deterministically without block or wire collisions. */
export function routeOverview(
  origGrid: Grid,
  shown: Grid,
  blocks: Map<string, Substation>,
  nodes: BoxNode[],
  moving?: Map<string, { x: number; y: number }>,
  prevGeometry?: SldGeometry,
): SldGeometry {
  const bars = new Map<string, GeoBar>();
  const centres = new Map<string, { cx: number; cy: number }>();
  const boxById = new Map<string, BoxNode>();

  for (const node of nodes) {
    boxById.set(node.id, node);
    const cx = node.x + node.w / 2;
    const cy = node.y + node.h / 2;
    if (node.kind === "bus") {
      bars.set(node.id, {
        id: node.id,
        x1: node.x,
        x2: node.x + node.w,
        y: cy,
        dot: false,
      });
    } else {
      centres.set(node.id, { cx, cy });
    }
  }

  const specs = buildWireSpecs(origGrid, shown, bars, centres);

  if (moving && moving.size > 0 && prevGeometry) {
    return {
      bars,
      centres,
      wires: routeProvisionalDrag(specs, boxById, moving, prevGeometry),
    };
  }

  // Build obstacles (blocks + inter-block transformers including 170 px right-side text).
  const obstacles: Obstacle[] = [];
  for (const node of nodes) {
    if (blocks.has(node.id)) {
      obstacles.push({
        idx: 0,
        id: node.id,
        kind: "block",
        isBlock: true,
        x1: node.x,
        y1: node.y,
        x2: node.x + node.w,
        y2: node.y + node.h,
      });
    } else {
      const cx = node.x + node.w / 2;
      obstacles.push({
        idx: 0,
        id: node.id,
        kind: node.kind,
        isBlock: false,
        x1: Math.min(node.x, cx - 28),
        y1: node.y,
        x2: Math.max(node.x + node.w, cx + LABEL_W),
        y2: node.y + node.h,
      });
    }
  }

  const idx = new SpatialIndex(obstacles);
  const blockRects = obstacles.filter((o) => o.isBlock);

  // 1. Identify direct same-row horizontal neighbour wires (no obstacle between them).
  const directNeighborRoutes = new Map<string, Pt[]>();
  const neighborGroups = new Map<string, WireSpec[]>();
  for (const spec of specs) {
    if (spec.fromFixedPt || spec.toFixedPt) continue;
    const obsA = idx.obsById.get(spec.fromId);
    const obsB = idx.obsById.get(spec.toId);
    if (!obsA?.isBlock || !obsB?.isBlock) continue;
    const yLo = Math.max(obsA.y1, obsB.y1);
    const yHi = Math.min(obsA.y2, obsB.y2);
    if (yHi - yLo < 32) continue;
    const [left, right] = obsA.x1 < obsB.x1 ? [obsA, obsB] : [obsB, obsA];
    if (right.x1 - left.x2 < 24) continue;
    const corridorClear = idx.obstacles.every(
      (o) =>
        o.id === obsA.id ||
        o.id === obsB.id ||
        o.x2 <= left.x2 ||
        o.x1 >= right.x1 ||
        o.y2 <= yLo + 8 ||
        o.y1 >= yHi - 8,
    );
    if (!corridorClear) continue;
    const key = left.id < right.id ? `${left.id}::${right.id}` : `${right.id}::${left.id}`;
    let list = neighborGroups.get(key);
    if (!list) neighborGroups.set(key, (list = []));
    list.push(spec);
  }

  for (const group of neighborGroups.values()) {
    group.sort((a, b) => a.id.localeCompare(b.id));
    const obsA = idx.obsById.get(group[0].fromId)!;
    const obsB = idx.obsById.get(group[0].toId)!;
    const yLo = Math.max(obsA.y1, obsB.y1) + 16;
    const yHi = Math.min(obsA.y2, obsB.y2) - 16;
    const maxDirect = Math.min(group.length, Math.floor((yHi - yLo) / PORT_GAP) + 1);
    const midY = (yLo + yHi) / 2;
    const startY = midY - ((maxDirect - 1) * PORT_GAP) / 2;

    for (let i = 0; i < maxDirect; i += 1) {
      const spec = group[i];
      const a = idx.obsById.get(spec.fromId)!;
      const b = idx.obsById.get(spec.toId)!;
      const y = Math.round(startY + i * PORT_GAP);
      const pts: Pt[] = a.x1 < b.x1 ? [[a.x2, y], [b.x1, y]] : [[a.x1, y], [b.x2, y]];
      if (!idx.hasHConflict(y, Math.min(pts[0][0], pts[1][0]), Math.max(pts[0][0], pts[1][0]), LANE_SEP)) {
        directNeighborRoutes.set(spec.id, pts);
        idx.addWire(spec.id, pts);
      }
    }
  }

  // 2. Allocate top/bottom ports for all remaining wires, >= 16 px apart and >= 12 px from corners.
  type PortRequest = {
    spec: WireSpec;
    end: "from" | "to";
    nodeId: string;
    otherCx: number;
    otherCy: number;
    side: Side;
  };
  const portBuckets = new Map<string, PortRequest[]>();
  const wireSides = new Map<string, { fromSide: Side; toSide: Side }>();

  const nodeCenter = (id: string, fixedPt?: Pt): Pt => {
    if (fixedPt) return fixedPt;
    const o = idx.obsById.get(id);
    if (!o) return [0, 0];
    return [(o.x1 + o.x2) / 2, (o.y1 + o.y2) / 2];
  };

  for (const spec of specs) {
    if (directNeighborRoutes.has(spec.id)) continue;
    const oA = idx.obsById.get(spec.fromId);
    const oB = idx.obsById.get(spec.toId);
    if (!oA || !oB) continue;

    let sideA: Side = spec.fromSideHint ?? "bottom";
    let sideB: Side = spec.toSideHint ?? "top";
    const cA = nodeCenter(spec.fromId, spec.fromFixedPt);
    const cB = nodeCenter(spec.toId, spec.toFixedPt);

    if (!spec.fromFixedPt && spec.toFixedPt) {
      sideB = spec.toSideHint ?? "top";
      if (oA.y2 <= spec.toFixedPt[1] - 4) sideA = "bottom";
      else if (oA.y1 >= spec.toFixedPt[1] + 4) sideA = "top";
      else sideA = Math.abs(oA.y2 - spec.toFixedPt[1]) <= Math.abs(oA.y1 - spec.toFixedPt[1]) ? "bottom" : "top";
    } else if (spec.fromFixedPt && !spec.toFixedPt) {
      sideA = spec.fromSideHint ?? "bottom";
      if (oB.y1 >= spec.fromFixedPt[1] + 4) sideB = "top";
      else if (oB.y2 <= spec.fromFixedPt[1] - 4) sideB = "bottom";
      else sideB = Math.abs(oB.y1 - spec.fromFixedPt[1]) <= Math.abs(oB.y2 - spec.fromFixedPt[1]) ? "top" : "bottom";
    } else {
      if (oA.y2 <= oB.y1 - 4) {
        sideA = "bottom";
        sideB = "top";
      } else if (oB.y2 <= oA.y1 - 4) {
        sideA = "top";
        sideB = "bottom";
      } else {
        sideA = "bottom";
        sideB = "bottom";
      }
    }

    wireSides.set(spec.id, { fromSide: sideA, toSide: sideB });

    if (!spec.fromFixedPt) {
      const k = `${spec.fromId}::${sideA}`;
      let list = portBuckets.get(k);
      if (!list) portBuckets.set(k, (list = []));
      list.push({ spec, end: "from", nodeId: spec.fromId, otherCx: cB[0], otherCy: cB[1], side: sideA });
    }
    if (!spec.toFixedPt) {
      const k = `${spec.toId}::${sideB}`;
      let list = portBuckets.get(k);
      if (!list) portBuckets.set(k, (list = []));
      list.push({ spec, end: "to", nodeId: spec.toId, otherCx: cA[0], otherCy: cA[1], side: sideB });
    }
  }

  // Only spill ports if an edge exceeds its block width capacity (e.g. during unsaved move where layout wasn't re-packed).
  for (const [key, list] of [...portBuckets.entries()]) {
    const [nodeId, side] = key.split("::") as [string, Side];
    const o = idx.obsById.get(nodeId);
    if (!o?.isBlock) continue;
    const cap = Math.floor((o.x2 - o.x1 - 2 * CORNER_PAD) / PORT_GAP) + 1;
    if (list.length <= cap) continue;
    const opp: Side = side === "bottom" ? "top" : "bottom";
    const oppKey = `${nodeId}::${opp}`;
    const oppList = portBuckets.get(oppKey) ?? [];
    const canMove = Math.min(list.length - cap, Math.max(0, cap - oppList.length));
    if (canMove > 0) {
      list.sort((a, b) => a.otherCx - b.otherCx || a.spec.id.localeCompare(b.spec.id));
      const moved = list.splice(list.length - canMove);
      for (const req of moved) {
        req.side = opp;
        const sides = wireSides.get(req.spec.id)!;
        if (req.end === "from") sides.fromSide = opp;
        else sides.toSide = opp;
        oppList.push(req);
      }
      portBuckets.set(oppKey, oppList);
    }
  }

  const assignedPorts = new Map<string, { fromPt: Pt; toPt: Pt }>();
  const setAssigned = (spec: WireSpec, end: "from" | "to", pt: Pt) => {
    const cur = assignedPorts.get(spec.id) ?? {
      fromPt: spec.fromFixedPt ?? [0, 0],
      toPt: spec.toFixedPt ?? [0, 0],
    };
    if (end === "from") cur.fromPt = pt;
    else cur.toPt = pt;
    assignedPorts.set(spec.id, cur);
  };

  for (const spec of specs) {
    if (spec.fromFixedPt || spec.toFixedPt) {
      assignedPorts.set(spec.id, {
        fromPt: spec.fromFixedPt ?? [0, 0],
        toPt: spec.toFixedPt ?? [0, 0],
      });
    }
  }

  // Assign multi-port edges before 1-port edges so a 1-port block aims straight at its partner's assigned port when aligned.
  const orderedBuckets = [...portBuckets.values()].sort((a, b) => b.length - a.length);
  for (const list of orderedBuckets) {
    list.sort((a, b) => a.otherCx - b.otherCx || a.otherCy - b.otherCy || a.spec.id.localeCompare(b.spec.id));
    const nodeId = list[0].nodeId;
    const side = list[0].side;
    const o = idx.obsById.get(nodeId)!;
    const spanLo = o.x1 + CORNER_PAD;
    const spanHi = o.x2 - CORNER_PAD;
    const y = side === "top" ? o.y1 : o.y2;
    const n = list.length;

    if (n === 1) {
      const req = list[0];
      const existing = assignedPorts.get(req.spec.id);
      const partnerX = existing
        ? (req.end === "from" ? existing.toPt[0] : existing.fromPt[0])
        : req.otherCx;
      const aimX = req.end === "from" && req.spec.toFixedPt
        ? req.spec.toFixedPt[0]
        : req.end === "to" && req.spec.fromFixedPt
          ? req.spec.fromFixedPt[0]
          : partnerX;
      let x: number;
      if (o.isBlock && side === "top" && req.spec.role === "line" && o.x2 - o.x1 >= LABEL_W + 30 && aimX >= spanLo && aimX <= spanHi) {
        x = Math.round(aimX);
      } else if (o.isBlock && side === "top" && req.spec.role === "line" && o.x2 - o.x1 >= LABEL_W + 30) {
        x = Math.round(clamp(o.x1 + 32, spanLo, spanHi));
      } else {
        x = Math.round(clamp(aimX, spanLo, spanHi));
      }
      setAssigned(req.spec, req.end, [x, y]);
    } else {
      const avail = Math.max(0, spanHi - spanLo);
      const step = avail >= (n - 1) * PORT_GAP ? Math.min(28, Math.floor(avail / (n - 1))) : avail / (n - 1);
      const totalSpan = step * (n - 1);
      const center = (spanLo + spanHi) / 2;
      const startX = clamp(Math.round(center - totalSpan / 2), spanLo, Math.max(spanLo, spanHi - totalSpan));
      for (let i = 0; i < n; i += 1) {
        const req = list[i];
        const x = Math.round(clamp(startX + i * step, spanLo, spanHi));
        setAssigned(req.spec, req.end, [x, y]);
      }
    }
  }

  // 3. Route non-direct wires in deterministic order (leads first, then short spans).
  const toRoute = specs.filter((s) => !directNeighborRoutes.has(s.id));
  for (const spec of toRoute) {
    const ptsPair = assignedPorts.get(spec.id);
    const sides = wireSides.get(spec.id);
    if (!ptsPair || !sides) continue;
    if (!spec.fromFixedPt) {
      const dir: 1 | -1 = sides.fromSide === "bottom" ? 1 : -1;
      const reach = Math.abs(idx.maxVerticalReach(ptsPair.fromPt[0], ptsPair.fromPt[1], dir, ptsPair.fromPt[1] + dir * 24, spec.fromId, spec.toId, 2) - ptsPair.fromPt[1]);
      if (reach >= 4) idx.reservePortStub(spec.id, ptsPair.fromPt, dir, Math.min(24, reach));
    }
    if (!spec.toFixedPt) {
      const dir: 1 | -1 = sides.toSide === "bottom" ? 1 : -1;
      const reach = Math.abs(idx.maxVerticalReach(ptsPair.toPt[0], ptsPair.toPt[1], dir, ptsPair.toPt[1] + dir * 24, spec.fromId, spec.toId, 2) - ptsPair.toPt[1]);
      if (reach >= 4) idx.reservePortStub(spec.id, ptsPair.toPt, dir, Math.min(24, reach));
    }
  }
  toRoute.sort((a, b) => {
    const aLead = a.role === "lead" ? 0 : 1;
    const bLead = b.role === "lead" ? 0 : 1;
    if (aLead !== bLead) return aLead - bLead;
    const pa = assignedPorts.get(a.id)!;
    const pb = assignedPorts.get(b.id)!;
    const spanYa = Math.abs(pa.fromPt[1] - pa.toPt[1]);
    const spanYb = Math.abs(pb.fromPt[1] - pb.toPt[1]);
    if (Math.abs(spanYa - spanYb) > 20) return spanYa - spanYb;
    const spanXa = Math.abs(pa.fromPt[0] - pa.toPt[0]);
    const spanXb = Math.abs(pb.fromPt[0] - pb.toPt[0]);
    if (spanXa !== spanXb) return spanXb - spanXa;
    return a.id.localeCompare(b.id);
  });

  const routedPaths = new Map<string, Pt[]>(directNeighborRoutes);
  const crowdedWires = new Set<string>();
  const astarBudget = { remaining: 1_000_000 };

  const trySimpleStrategies = (
    spec: WireSpec,
    p: Pt,
    q: Pt,
    fromSide: Side,
    toSide: Side,
    hasFixedA: boolean,
    hasFixedB: boolean,
    pad: number,
    sep: number,
    margin: number,
    step: number,
  ): Pt[] | null => {
    // Strategy 1: Direct straight vertical segment
    if (
      Math.abs(p[0] - q[0]) < 0.5 &&
      fromSide !== toSide &&
      ((fromSide === "bottom" && p[1] < q[1]) || (fromSide === "top" && p[1] > q[1]))
    ) {
      const direct: Pt[] = [p, [p[0], q[1]]];
      if (idx.isPathClear(direct, spec.fromId, spec.toId, pad, sep, hasFixedA, hasFixedB, spec.id)) {
        return direct;
      }
    }

    // Strategy 2: 3-segment Z/U-shape
    const minX = Math.min(p[0], q[0]);
    const maxX = Math.max(p[0], q[0]);
    let loBound: number | undefined;
    let hiBound: number | undefined;
    if (fromSide !== toSide) {
      if (fromSide === "bottom" && p[1] < q[1]) {
        hiBound = idx.maxVerticalReach(p[0], p[1], 1, q[1], spec.fromId, spec.toId, pad);
        loBound = idx.maxVerticalReach(q[0], q[1], -1, p[1], spec.fromId, spec.toId, pad);
      } else if (fromSide === "top" && p[1] > q[1]) {
        loBound = idx.maxVerticalReach(p[0], p[1], -1, q[1], spec.fromId, spec.toId, pad);
        hiBound = idx.maxVerticalReach(q[0], q[1], 1, p[1], spec.fromId, spec.toId, pad);
      }
    }
    if (loBound === undefined || hiBound === undefined || loBound <= hiBound) {
      const lanes = candidateLanes(
        p[1],
        q[1],
        fromSide,
        toSide,
        spec.role === "line" && margin >= 20,
        idx.obstacles,
        margin,
        step,
        loBound,
        hiBound,
      );
      for (const yLane of lanes) {
        if (idx.hasHConflict(yLane, minX, maxX, sep, spec.id)) continue;
        const cand: Pt[] = [p, [p[0], yLane], [q[0], yLane], q];
        if (idx.isPathClear(cand, spec.fromId, spec.toId, pad, sep, hasFixedA, hasFixedB, spec.id)) {
          return tidy(cand);
        }
      }
    }

    // Strategy 3: 5-segment channel route around intermediate rows/blocks
    const preferLowerQ = margin >= 20 && spec.role === "line" && q[1] >= p[1];
    const preferLowerP = margin >= 20 && spec.role === "line" && p[1] > q[1];
    const y1All = exitLaneOffsets(p[1], fromSide, 32, margin, step, preferLowerP);
    const y2All = exitLaneOffsets(q[1], toSide, 32, margin, step, preferLowerQ);

    const pDir: 1 | -1 = fromSide === "bottom" ? 1 : -1;
    const pMaxReach = idx.maxVerticalReach(p[0], p[1], pDir, p[1] + pDir * 2000, spec.fromId, spec.toId, pad);
    const validY1: number[] = [];
    for (const y1 of y1All) {
      if (pDir > 0 ? y1 > pMaxReach : y1 < pMaxReach) continue;
      if (idx.hasVConflict(p[0], Math.min(p[1], y1), Math.max(p[1], y1), sep, spec.id)) continue;
      validY1.push(y1);
    }

    const qDir: 1 | -1 = toSide === "bottom" ? 1 : -1;
    const qMaxReach = idx.maxVerticalReach(q[0], q[1], qDir, q[1] + qDir * 2000, spec.fromId, spec.toId, pad);
    const validY2: number[] = [];
    for (const y2 of y2All) {
      if (qDir > 0 ? y2 > qMaxReach : y2 < qMaxReach) continue;
      if (idx.hasVConflict(q[0], Math.min(q[1], y2), Math.max(q[1], y2), sep, spec.id)) continue;
      validY2.push(y2);
    }

    if (validY1.length > 0 && validY2.length > 0) {
      const yMinSpan = Math.min(p[1], q[1], validY1[0], validY2[0]);
      const yMaxSpan = Math.max(p[1], q[1], validY1[0], validY2[0]);
      const channels = idx.freeVerticalChannels(yMinSpan, yMaxSpan, q[0], pad, step);
      for (const cx of channels) {
        if (idx.hasVConflict(cx, yMinSpan, yMaxSpan, sep, spec.id)) continue;

        let bestY1: number | null = null;
        for (const y1 of validY1) {
          const hx1 = Math.min(p[0], cx);
          const hx2 = Math.max(p[0], cx);
          if (idx.hasHConflict(y1, hx1, hx2, sep, spec.id)) continue;
          if (idx.segmentHitsObstacle([p[0], y1], [cx, y1], spec.fromId, spec.toId, pad, false, false, hasFixedA, hasFixedB)) {
            continue;
          }
          bestY1 = y1;
          break;
        }
        if (bestY1 === null) continue;

        let bestY2: number | null = null;
        for (const y2 of validY2) {
          if (Math.abs(bestY1 - y2) < sep) continue;
          const hx1 = Math.min(cx, q[0]);
          const hx2 = Math.max(cx, q[0]);
          if (idx.hasHConflict(y2, hx1, hx2, sep, spec.id)) continue;
          if (idx.segmentHitsObstacle([cx, y2], [q[0], y2], spec.fromId, spec.toId, pad, false, false, hasFixedA, hasFixedB)) {
            continue;
          }
          bestY2 = y2;
          break;
        }
        if (bestY2 === null) continue;

        const cyLo = Math.min(bestY1, bestY2);
        const cyHi = Math.max(bestY1, bestY2);
        if (idx.hasVConflict(cx, cyLo, cyHi, sep, spec.id)) continue;
        if (idx.segmentHitsObstacle([cx, bestY1], [cx, bestY2], spec.fromId, spec.toId, pad, false, false, hasFixedA, hasFixedB)) {
          continue;
        }

        return tidy([p, [p[0], bestY1], [cx, bestY1], [cx, bestY2], [q[0], bestY2], q]);
      }
    }

    return null;
  };

  for (const spec of toRoute) {
    const ptsPair = assignedPorts.get(spec.id);
    const sides = wireSides.get(spec.id);
    if (!ptsPair || !sides) continue;
    const p = ptsPair.fromPt;
    const q = ptsPair.toPt;
    const hasFixedA = !!spec.fromFixedPt;
    const hasFixedB = !!spec.toFixedPt;
    const { fromSide, toSide } = sides;

    // First try spacious lanes (except in tight gaps < 60 px where we pack cleanly from the edge), then tighter clean lanes (>= 6 px separation, no block intersections).
    const pDirReach: 1 | -1 = fromSide === "bottom" ? 1 : -1;
    const tightFrom = Math.abs(idx.maxVerticalReach(p[0], p[1], pDirReach, p[1] + pDirReach * 64, spec.fromId, spec.toId, OBST_PAD) - p[1]) < 56;
    let chosen =
      (tightFrom ? null : trySimpleStrategies(spec, p, q, fromSide, toSide, hasFixedA, hasFixedB, OBST_PAD, LANE_SEP, LANE_MARGIN, LANE_STEP)) ??
      trySimpleStrategies(spec, p, q, fromSide, toSide, hasFixedA, hasFixedB, 3, MIN_WIRE_SEP, 6, 6);
    let soft = false;

    // Strategy 4: Orthogonal A* search with finer 10 px gap lanes and +/- 8 px wire lanes.
    if (!chosen) {
      const pDir: 1 | -1 = fromSide === "bottom" ? 1 : -1;
      const qDir: 1 | -1 = toSide === "bottom" ? 1 : -1;
      const pBlocked = Math.abs(idx.maxVerticalReach(p[0], p[1], pDir, p[1] + pDir * 12, spec.fromId, spec.toId, 2) - p[1]) < 4;
      const qBlocked = Math.abs(idx.maxVerticalReach(q[0], q[1], qDir, q[1] + qDir * 12, spec.fromId, spec.toId, 2) - q[1]) < 4;

      if (!pBlocked && !qBlocked) {
        const res1 = astarRoute(idx, spec.id, p, fromSide, q, toSide, spec.fromId, spec.toId, hasFixedA, hasFixedB, 3, MIN_WIRE_SEP, false, 480, 360, astarBudget);
        const strict =
          res1 ??
          (idx.obstacles.length > 60
            ? astarRoute(idx, spec.id, p, fromSide, q, toSide, spec.fromId, spec.toId, hasFixedA, hasFixedB, 3, MIN_WIRE_SEP, false, 100_000, 480, astarBudget)
            : null);
        if (strict) {
          chosen = strict.points;
        }
      }

      if (!chosen) {
        const softRes = astarRoute(
          idx,
          spec.id,
          p,
          fromSide,
          q,
          toSide,
          spec.fromId,
          spec.toId,
          hasFixedA,
          hasFixedB,
          1,
          MIN_WIRE_SEP,
          true,
          480,
          360,
          astarBudget,
        );
        if (softRes) {
          chosen = softRes.points;
          soft = softRes.soft;
        }
      }
    }

    if (!chosen) {
      const midY = (p[1] + q[1]) / 2;
      chosen = tidy([p, [p[0], midY], [q[0], midY], q]);
      soft = !idx.isPathClear(chosen, spec.fromId, spec.toId, 1, MIN_WIRE_SEP, hasFixedA, hasFixedB, spec.id);
    }

    if (soft) crowdedWires.add(spec.id);
    routedPaths.set(spec.id, chosen);
    idx.addWire(spec.id, chosen);
  }

  // 4. Place switches (keeping clear of blocks and other symbols; never dropping couplers, leads, or open cable switches).
  const isClearOfBlocks = (sx: number, sy: number) =>
    !blockRects.some(
      (b) =>
        sx >= b.x1 - SWITCH_CLEAR &&
        sx <= b.x2 + SWITCH_CLEAR &&
        sy >= b.y1 - SWITCH_CLEAR &&
        sy <= b.y2 + SWITCH_CLEAR,
    );
  const symbolBox = (sw: { x: number; y: number }): Rect => ({
    x1: sw.x - 20,
    y1: sw.y - 19,
    x2: sw.x + 20,
    y2: sw.y + 19,
  });
  const isClearOfTransformers = (sx: number, sy: number) => {
    for (const c of centres.values()) {
      if (Math.abs(sx - c.cx) < 28 && Math.abs(sy - c.cy) < 28) return false;
    }
    return true;
  };
  const isClearOfSymbols = (sx: number, sy: number, boxes: Rect[]) => {
    const box = symbolBox({ x: sx, y: sy });
    return !boxes.some((other) => rectsIntersect(box, other));
  };
  const minBlockClearance = (sx: number, sy: number): number => {
    let best = Infinity;
    for (const b of blockRects) {
      const dx = sx < b.x1 ? b.x1 - sx : sx > b.x2 ? sx - b.x2 : -Math.min(sx - b.x1, b.x2 - sx);
      const dy = sy < b.y1 ? b.y1 - sy : sy > b.y2 ? sy - b.y2 : -Math.min(sy - b.y1, b.y2 - sy);
      const d = dx >= 0 && dy >= 0 ? Math.hypot(dx, dy) : Math.max(dx, dy);
      if (d < best) best = d;
    }
    return best;
  };

  type SwitchCandidate = { x: number; y: number; vertical: boolean; distFromEnd: number };
  const placeSwitchOnWire = (
    spec: WireSpec,
    points: Pt[],
    sw: Switch,
    fromStart: boolean,
    indexInEnd: number,
    placedBoxes: Rect[],
  ): GeoSwitch => {
    const total = totalLen(points);
    const orig = spec.isCoupler
      ? along(points, total / 2)
      : along(fromStart ? points : [...points].reverse(), SWITCH_AT + indexInEnd * 44);
    const isClear = (x: number, y: number) =>
      isClearOfBlocks(x, y) && isClearOfTransformers(x, y) && isClearOfSymbols(x, y, placedBoxes);

    if (isClear(orig.x, orig.y)) {
      const placed = geoSwitch(sw, orig.x, orig.y, orig.vertical);
      placedBoxes.push(symbolBox(placed));
      return placed;
    }

    type SegInfo = { a: Pt; b: Pt; len: number; vertical: boolean; startDist: number; distFromEnd: number };
    const segs: SegInfo[] = [];
    let acc = 0;
    for (let i = 1; i < points.length; i += 1) {
      const a = points[i - 1];
      const b = points[i];
      const len = segLen(a, b);
      if (len >= 1) {
        const midDist = acc + len / 2;
        segs.push({
          a,
          b,
          len,
          vertical: Math.abs(a[0] - b[0]) < 0.5,
          startDist: acc,
          distFromEnd: fromStart ? midDist : total - midDist,
        });
      }
      acc += len;
    }

    segs.sort((s1, s2) => {
      if (spec.role === "lead" && s1.vertical !== s2.vertical) return s1.vertical ? -1 : 1;
      if (Math.abs(s1.len - s2.len) > 0.5) return s2.len - s1.len;
      return s1.distFromEnd - s2.distFromEnd;
    });

    const candidates: SwitchCandidate[] = [];
    for (const s of segs) {
      candidates.push({
        x: (s.a[0] + s.b[0]) / 2,
        y: (s.a[1] + s.b[1]) / 2,
        vertical: s.vertical,
        distFromEnd: s.distFromEnd,
      });
    }
    for (const s of segs) {
      if (s.len < 50) continue;
      const orderedFracs = [0.25, 0.75, 0.15, 0.35, 0.65, 0.85]
        .map((t) => {
          const d = s.startDist + t * s.len;
          return { t, distFromEnd: fromStart ? d : total - d };
        })
        .sort((p1, p2) => p1.distFromEnd - p2.distFromEnd);
      for (const { t, distFromEnd } of orderedFracs) {
        candidates.push({
          x: s.a[0] + (s.b[0] - s.a[0]) * t,
          y: s.a[1] + (s.b[1] - s.a[1]) * t,
          vertical: s.vertical,
          distFromEnd,
        });
      }
    }

    for (const c of candidates) {
      if (isClear(c.x, c.y)) {
        const placed = geoSwitch(sw, c.x, c.y, c.vertical);
        placedBoxes.push(symbolBox(placed));
        return placed;
      }
    }

    const allCandidates: SwitchCandidate[] = [
      {
        x: orig.x,
        y: orig.y,
        vertical: orig.vertical,
        distFromEnd: spec.isCoupler ? total / 2 : SWITCH_AT + indexInEnd * 44,
      },
      ...candidates,
    ];
    let best = allCandidates[0];
    let bestScore: [number, number, number, number, number, number] | null = null;
    for (const c of allCandidates) {
      const clearance = minBlockClearance(c.x, c.y);
      const insideBlock = clearance < 0 ? 1 : 0;
      const symOverlap = isClearOfSymbols(c.x, c.y, placedBoxes) ? 0 : 1;
      const trafoOverlap = isClearOfTransformers(c.x, c.y) ? 0 : 1;
      const score: [number, number, number, number, number, number] = [
        -insideBlock,
        -symOverlap,
        -trafoOverlap,
        Math.min(clearance, SWITCH_CLEAR),
        spec.role === "lead" && c.vertical ? 1 : 0,
        -c.distFromEnd,
      ];
      const better =
        !bestScore ||
        score.some((val, idx) => {
          for (let k = 0; k < idx; k += 1) if (score[k] !== bestScore![k]) return false;
          return val > bestScore![idx];
        });
      if (better) {
        best = c;
        bestScore = score;
      }
    }
    const placed = geoSwitch(sw, best.x, best.y, best.vertical);
    placedBoxes.push(symbolBox(placed));
    return placed;
  };

  const wires: GeoWire[] = [];
  const placedSymbolBoxes: Rect[] = [];
  const allSwitchBoxes: Rect[] = [];

  for (const spec of specs) {
    const points = routedPaths.get(spec.id);
    if (!points || points.length < 2) continue;
    const switches: GeoSwitch[] = [];
    if (spec.isCoupler) {
      const sw = spec.startSwitches[0];
      if (sw) switches.push(placeSwitchOnWire(spec, points, sw, true, 0, placedSymbolBoxes));
    } else {
      spec.startSwitches.forEach((sw, i) => {
        if (spec.role !== "line" || sw.closed === false) {
          switches.push(placeSwitchOnWire(spec, points, sw, true, i, placedSymbolBoxes));
        }
      });
      spec.endSwitches.forEach((sw, i) => {
        if (spec.role !== "line" || sw.closed === false) {
          switches.push(placeSwitchOnWire(spec, points, sw, false, i, placedSymbolBoxes));
        }
      });
    }
    const open =
      spec.forceOpen ||
      spec.startSwitches.some((sw) => sw.closed === false) ||
      spec.endSwitches.some((sw) => sw.closed === false);

    wires.push({
      id: spec.id,
      elementId: spec.elementId,
      role: spec.role,
      bus: spec.bus,
      points,
      switches,
      label: { x: points[0][0], y: points[0][1], vertical: true },
      open,
      ...(crowdedWires.has(spec.id) ? { crowded: true } : {}),
    });
  }

  // A breaker keeps its name only where the text has free space.
  const drawn = wires.flatMap((wire) => wire.switches.map((sw) => ({ wire, sw })));
  for (const { sw } of drawn) allSwitchBoxes.push(symbolBox(sw));
  const symbolCount = allSwitchBoxes.length;
  drawn.forEach(({ wire, sw }, i) => {
    const text: Rect = sw.vertical
      ? { x1: sw.x + 21, y1: sw.y - 19, x2: sw.x + 150, y2: sw.y + 19 }
      : { x1: sw.x - 20, y1: sw.y + 20, x2: sw.x + 110, y2: sw.y + 52 };
    const blocked =
      idx.obstacles.some((o) => o.id !== wire.elementId && rectsIntersect(text, o)) ||
      allSwitchBoxes.some((box, j) => (j >= symbolCount || j !== i) && rectsIntersect(text, box)) ||
      idx.hSegs.some((s) => s.y >= text.y1 && s.y <= text.y2 && s.x2 >= text.x1 && s.x1 <= text.x2) ||
      idx.vSegs.some((s) => s.x >= text.x1 && s.x <= text.x2 && s.y2 >= text.y1 && s.y1 <= text.y2);
    if (blocked) sw.hideLabel = true;
    else allSwitchBoxes.push(text);
  });

  // 5. Place 170x46 cable labels on the last vertical run next to the lower end, or hideLabel if crowded.
  const labelBuckets = new Map<number, Rect[]>();
  const swBuckets = new Map<number, Rect[]>();
  for (const swBox of allSwitchBoxes) {
    const b0 = Math.floor(swBox.y1 / BUCKET);
    const b1 = Math.floor(swBox.y2 / BUCKET);
    for (let b = b0; b <= b1; b += 1) {
      let list = swBuckets.get(b);
      if (!list) swBuckets.set(b, (list = []));
      list.push(swBox);
    }
  }

  const addPlacedLabel = (box: Rect) => {
    const b0 = Math.floor(box.y1 / BUCKET);
    const b1 = Math.floor(box.y2 / BUCKET);
    for (let b = b0; b <= b1; b += 1) {
      let list = labelBuckets.get(b);
      if (!list) labelBuckets.set(b, (list = []));
      list.push(box);
    }
  };

  const hLabelBuckets = new Map<number, HSeg[]>();
  for (const s of idx.hSegs) {
    const b = Math.floor(s.y / BUCKET);
    let list = hLabelBuckets.get(b);
    if (!list) hLabelBuckets.set(b, (list = []));
    list.push(s);
  }
  const vLabelBuckets = new Map<number, VSeg[]>();
  for (const s of idx.vSegs) {
    const b0 = Math.floor(s.x / BUCKET);
    let list = vLabelBuckets.get(b0);
    if (!list) vLabelBuckets.set(b0, (list = []));
    list.push(s);
  }
  const obsLabelBuckets = new Map<number, Obstacle[]>();
  for (const o of idx.obstacles) {
    const b0 = Math.floor(o.y1 / BUCKET);
    const b1 = Math.floor(o.y2 / BUCKET);
    for (let b = b0; b <= b1; b += 1) {
      let list = obsLabelBuckets.get(b);
      if (!list) obsLabelBuckets.set(b, (list = []));
      list.push(o);
    }
  }

  const labelBoxClear = (wire: GeoWire, hostSegIdx: number, box: Rect): boolean => {
    const yb0 = Math.floor(box.y1 / BUCKET);
    const yb1 = Math.floor(box.y2 / BUCKET);
    for (let yb = yb0; yb <= yb1; yb += 1) {
      for (const o of obsLabelBuckets.get(yb) ?? []) {
        if (rectsIntersect(box, o)) return false;
      }
      for (const swBox of swBuckets.get(yb) ?? []) {
        if (rectsIntersect(box, swBox)) return false;
      }
      for (const prev of labelBuckets.get(yb) ?? []) {
        if (rectsIntersect(box, prev)) return false;
      }
      for (const s of hLabelBuckets.get(yb) ?? []) {
        if (s.wireId === wire.id) continue;
        if (s.y >= box.y1 && s.y <= box.y2 && s.x2 >= box.x1 && s.x1 <= box.x2) return false;
      }
    }
    const xb0 = Math.floor(box.x1 / BUCKET);
    const xb1 = Math.floor(box.x2 / BUCKET);
    for (let xb = xb0; xb <= xb1; xb += 1) {
      for (const s of vLabelBuckets.get(xb) ?? []) {
        if (s.wireId === wire.id) continue;
        if (s.x >= box.x1 && s.x <= box.x2 && s.y2 >= box.y1 && s.y1 <= box.y2) return false;
      }
    }
    for (let i = 1; i < wire.points.length; i += 1) {
      if (i === hostSegIdx) continue;
      const a = wire.points[i - 1];
      const b = wire.points[i];
      if (
        Math.min(a[0], b[0]) <= box.x2 &&
        Math.max(a[0], b[0]) >= box.x1 &&
        Math.min(a[1], b[1]) <= box.y2 &&
        Math.max(a[1], b[1]) >= box.y1
      ) {
        return false;
      }
    }
    return true;
  };

  for (const wire of wires) {
    if (wire.role !== "line") continue;
    const pts = wire.points;
    if (pts.length < 2) {
      wire.hideLabel = true;
      continue;
    }

    const pFirst = pts[0];
    const pLast = pts[pts.length - 1];
    const lowerIsEnd = pLast[1] >= pFirst[1];
    const hostSegIdx = lowerIsEnd ? pts.length - 1 : 1;
    const a = pts[hostSegIdx - 1];
    const b = pts[hostSegIdx];

    if (Math.abs(a[0] - b[0]) >= 0.5) {
      wire.hideLabel = true;
      continue;
    }
    const vx = a[0];
    const yTop = Math.min(a[1], b[1]);
    const yBot = Math.max(a[1], b[1]);
    if (yBot - yTop < LABEL_MIN_SEG) {
      wire.hideLabel = true;
      continue;
    }

    const minLy = yTop + LABEL_H / 2 + 2;
    const maxLy = yBot - LABEL_H / 2 - 2;
    let foundLy: number | null = null;
    const step = Math.max(6, (maxLy - minLy) / 8);

    for (let ly = maxLy; ly >= minLy - 0.5; ly -= step) {
      const clampedLy = Math.max(minLy, ly);
      const box: Rect = {
        x1: vx - 4,
        y1: clampedLy - LABEL_H / 2,
        x2: vx + LABEL_W,
        y2: clampedLy + LABEL_H / 2,
      };
      if (labelBoxClear(wire, hostSegIdx, box)) {
        foundLy = Math.round(clampedLy);
        addPlacedLabel(box);
        break;
      }
    }

    if (foundLy !== null) {
      wire.label = { x: vx, y: foundLy, vertical: true };
    } else {
      wire.hideLabel = true;
      wire.label = { x: vx, y: Math.round((yTop + yBot) / 2), vertical: true };
    }
  }

  return { bars, centres, wires };
}
