"""Wire routes of the single-line diagram, shared by the PDF, DXF and Word drawings.

``plan_wires`` gives every connection its own wire. One rule decides on a route:
it must not pass through a busbar, connection point or symbol it does not end on,
and it must not share a stretch with another wire. For every connection a short
list of routes is tried in a fixed order, and the first one that keeps the rule is
taken. A wire that crosses a busbar at right angles, or at a slope, does so in an
arc, because a straight crossing reads as a connection. When every route breaks
the rule, the wire is a sloping line between its ends.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Hashable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from itertools import chain
from typing import NamedTuple

Point = tuple[float, float]
Bar = tuple[float, float, float]
"""Left end, right end and level of a busbar."""
Link = tuple[Hashable, Hashable, Hashable]
"""Key of a connection and what it joins: ids of bars or points."""

_HOP_RADIUS = 12.0
_CLEARANCE = 24.0
_LEAD = 24.0
_SYMBOL_ROOM = 60.0
_TOUCH = 10.0
"""Wires closer than this look like one wire."""
_SAME_WAY = 0.25
"""Sine of the angle below which two wires count as running alongside each other."""
_POINT_ROOM = 24.0
_SWITCH_ROOM = 20.0
_UNIT_ROOM = 34.0
_LIMITS = (
    (_CLEARANCE, 1.0, 1.0), (_CLEARANCE, 1.0, 0.85), (_HOP_RADIUS, 0.8, 0.85), (_HOP_RADIUS, 0.6, 0.85),
    (_HOP_RADIUS, 0.6, 0.6),
)
"""How strict the search is, see ``_Drawing.allows``: with room for everything first, closer after that."""
_MAX_TRIES = 4000
"""Routes to look at in one drawing, besides two for every wire. Only very large drawings
without free space need more; the rest of their wires is drawn as sloping lines."""
_LANES = (48.0, -48.0, 96.0, -96.0, 24.0, -24.0, 72.0, -72.0, 144.0, -144.0, 192.0, -192.0)


class Symbols(NamedTuple):
    """Symbols that sit on a wire: switches at its two ends, and one in its middle that
    needs the room ``middle``."""

    start: int = 0
    end: int = 0
    middle: float = 0.0
    step: float = 44.0


@dataclass(frozen=True)
class Wire:
    route: list[Point]
    straights: list[tuple[Point, Point]]
    """The pieces between hops and bends, in order."""

    def middle(self) -> tuple[Point, Point]:
        """Middle of the longest straight piece, and the direction of the wire there."""
        a, b = max(self.straights, key=lambda s: math.dist(*s))
        return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0), _direction(a, b)

    def near_end(
        self, from_end: bool, index: int, count: int, *, until: Point | None = None, step: float = 44.0
    ) -> tuple[Point, Point]:
        """Place of switch ``index`` of ``count`` at the start (or end) of the wire, and the
        direction away from that end. ``until`` is a symbol on the wire to stay before."""
        pieces = [(b, a) for a, b in reversed(self.straights)] if from_end else list(self.straights)
        if until is not None:
            for k, (a, b) in enumerate(pieces):
                if math.dist(a, until) + math.dist(until, b) - math.dist(a, b) < 1e-6:
                    pieces = [*pieces[:k], (a, until)]
                    break
        a, b = next(
            (s for s in pieces if math.dist(*s) >= _SYMBOL_ROOM),
            max(pieces, key=lambda s: math.dist(*s)),
        )
        length = math.dist(a, b)
        ux, uy = _direction(a, b)
        if length < 1e-6:
            return (a[0] + index * step, a[1]), (0.0, 1.0)
        along = min(48.0, 0.25 * length) + index * min(step, 0.65 * length / max(count, 1))
        return (a[0] + along * ux, a[1] + along * uy), (ux, uy)

    def without(self, gaps: list[tuple[Point, float]]) -> list[list[Point]]:
        """The route in pieces, open for the given half length around each point on it."""
        ends = [0.0]
        for p, q in zip(self.route, self.route[1:]):
            ends.append(ends[-1] + math.dist(p, q))

        def distance_along(at: Point) -> float:
            def off(k: int) -> float:
                p, q = self.route[k], self.route[k + 1]
                return math.dist(p, at) + math.dist(at, q) - math.dist(p, q)

            k = min(range(len(self.route) - 1), key=off)
            return ends[k] + math.dist(self.route[k], at)

        def point_at(s: float) -> Point:
            k = next((k for k in range(len(ends) - 1) if s <= ends[k + 1]), len(ends) - 2)
            p, q = self.route[k], self.route[k + 1]
            part = (s - ends[k]) / ((ends[k + 1] - ends[k]) or 1.0)
            return (p[0] + part * (q[0] - p[0]), p[1] + part * (q[1] - p[1]))

        pieces, start = [], 0.0
        for s, half in sorted((distance_along(at), half) for at, half in gaps):
            if s - half > start:
                pieces.append((start, s - half))
            start = max(start, s + half)
        if start < ends[-1]:
            pieces.append((start, ends[-1]))
        return [
            [point_at(s0), *(p for p, s in zip(self.route, ends) if s0 < s < s1), point_at(s1)]
            for s0, s1 in pieces
        ]

    def flipped(self) -> Wire:
        """The same wire for a drawing whose y axis points up."""
        return Wire([(x, -y) for x, y in self.route], [((ax, -ay), (bx, -by)) for (ax, ay), (bx, by) in self.straights])


def has_place(element) -> bool:
    """Whether an element has a position of its own: without one it stays at the origin."""
    layout = getattr(element, "layout", None)
    return bool(getattr(layout, "x", None) or getattr(layout, "y", None))


def _direction(a: Point, b: Point) -> Point:
    length = math.dist(a, b)
    return ((b[0] - a[0]) / length, (b[1] - a[1]) / length) if length > 1e-6 else (0.0, 1.0)


# --------------------------------------------------------------------------- busbars


class _Bars:
    """The busbars of a drawing, sorted by level and place."""

    def __init__(self, bars: Mapping[Hashable, Bar]):
        self.all = bars
        rows: dict[float, list[tuple[float, float, Hashable]]] = {}
        for bar_id, (x0, x1, y) in bars.items():
            rows.setdefault(y, []).append((x0, x1, bar_id))
        self.levels = sorted(rows)
        self.rows = {y: sorted(row, key=lambda bar: bar[:2]) for y, row in rows.items()}
        self.longest = {y: max(x1 - x0 for x0, x1, _ in row) for y, row in rows.items()}
        self.shared = {y: _overlaps(row) for y, row in self.rows.items()}
        self._free: dict[Hashable, list[tuple[float, float]]] = {}

    def __contains__(self, end: Hashable) -> bool:
        return end in self.all

    def free(self, bar_id: Hashable) -> list[tuple[float, float]]:
        """The parts of a bar that no other bar at the same level covers: a wire there could belong to either."""
        if bar_id not in self._free:
            x0, x1, y = self.all[bar_id]
            self._free[bar_id] = _uncovered((x0, x1), self.shared[y])
        return self._free[bar_id]

    def widest(self, bar_id: Hashable) -> tuple[float, float]:
        return max(self.free(bar_id), key=lambda s: s[1] - s[0], default=self.all[bar_id][:2])

    def middle(self, bar_id: Hashable) -> Point:
        x0, x1 = self.widest(bar_id)
        return ((x0 + x1) / 2.0, self.all[bar_id][2])

    def nearest(self, bar_id: Hashable, x: float) -> Point:
        x0, x1, y = self.all[bar_id]
        return (min(max(x, x0), x1), y)

    def common(self, a: Hashable, b: Hashable) -> tuple[float, float] | None:
        """The stretch over which a straight upright wire can join two bars."""
        if a not in self.all or b not in self.all or abs(self.all[a][2] - self.all[b][2]) <= 1e-6:
            return None
        both = [
            (max(p0, q0), min(p1, q1))
            for p0, p1 in self.free(a)
            for q0, q1 in self.free(b)
            if max(p0, q0) <= min(p1, q1)
        ]
        return max(both, key=lambda s: s[1] - s[0], default=None)

    def near(self, x0: float, x1: float, y0: float, y1: float) -> Iterator[tuple[float, float, float, Hashable]]:
        """Bars that reach into this box."""
        for y in self.levels[bisect_left(self.levels, y0) : bisect_right(self.levels, y1)]:
            row = self.rows[y]
            for k in range(bisect_left(row, (x0 - self.longest[y],)), len(row)):
                start, end, bar_id = row[k]
                if start > x1:
                    break
                if end >= x0:
                    yield start, end, y, bar_id

    def crossed(self, a: Point, b: Point, ends: tuple, margin: float = 0.0) -> list[tuple[float, Point, float]]:
        """Bars other than ``ends`` that the straight wire ``a``-``b`` crosses, in wire order: the
        part of the way, the place, and how far the place lies within the bar."""
        low, high = min(a[1], b[1]), max(a[1], b[1])
        hits = []
        for y in self.levels[bisect_right(self.levels, low) : bisect_left(self.levels, high)]:
            t = (y - a[1]) / (b[1] - a[1])
            x = a[0] + t * (b[0] - a[0])
            for start, end, _, bar_id in self.near(x - margin, x + margin, y, y):
                if bar_id not in ends:
                    hits.append((t, (x, y), min(x - start, end - x)))
        return sorted(hits)


def _overlaps(row: list[tuple[float, float, Hashable]]) -> list[tuple[float, float]]:
    """Stretches that two or more bars of one level cover. ``row`` is sorted."""
    found: list[tuple[float, float]] = []
    reach = -math.inf
    for x0, x1, _ in row:
        if min(x1, reach) > x0:
            if found and x0 <= found[-1][1]:
                found[-1] = (found[-1][0], max(found[-1][1], min(x1, reach)))
            else:
                found.append((x0, min(x1, reach)))
        reach = max(reach, x1)
    return found


def _uncovered(span: tuple[float, float], covers: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Parts of ``span`` outside ``covers``."""
    free = [span]
    for c0, c1 in covers:
        free = [
            part
            for x0, x1 in free
            for part in (((x0, x1),) if c1 <= x0 or c0 >= x1 else ((x0, c0), (c1, x1)))
            if part[1] > part[0]
        ]
    return free


def _ports(a: Hashable, b: Hashable, bars: _Bars, points: Mapping[Hashable, Point]) -> tuple[Point, Point]:
    span = bars.common(a, b)
    if span is not None:
        x = (span[0] + span[1]) / 2.0
        return (x, bars.all[a][2]), (x, bars.all[b][2])
    if a not in bars and b not in bars:
        return points[a], points[b]
    if a not in bars:
        return points[a], bars.nearest(b, points[a][0])
    if b not in bars:
        return bars.nearest(a, points[b][0]), points[b]
    # No upright wire is possible: aim at the middle of the shorter bar.
    short, long = sorted((a, b), key=lambda end: bars.all[end][1] - bars.all[end][0])
    at_short = bars.middle(short)
    if min(bars.all[a][1], bars.all[b][1]) <= max(bars.all[a][0], bars.all[b][0]):  # side by side: nearest ends
        at_short = bars.nearest(short, bars.middle(long)[0])
    at_long = bars.nearest(long, at_short[0])
    return (at_short, at_long) if a == short else (at_long, at_short)


def ports(a: str, b: str, bars: dict[str, Bar], points: dict[str, Point]) -> tuple[Point, Point]:
    """Where a single wire between ``a`` and ``b`` starts and ends."""
    return _ports(a, b, _Bars(bars), points)


# --------------------------------------------------------------------------- the rule


class _Drawing:
    """What is on the paper so far, and whether a new route keeps the rule."""

    _CELL = 200.0

    def __init__(self, bars: _Bars, points: Mapping[Hashable, Point]):
        self.bars = bars
        self.legs: list[tuple[float, float, float, float, float, float]] = []  # both ends, direction
        self.leg_cells: dict[tuple[int, int], list[int]] = {}
        self.dots: dict[tuple[int, int], list[tuple[float, float, float, Hashable]]] = {}
        for point_id, at in points.items():
            self._add_dot(at, _POINT_ROOM, point_id)

    def _add_dot(self, at: Point, room: float, owner: Hashable) -> None:
        size = self._CELL
        for i in range(math.floor((at[0] - room) / size), math.floor((at[0] + room) / size) + 1):
            for j in range(math.floor((at[1] - room) / size), math.floor((at[1] + room) / size) + 1):
                self.dots.setdefault((i, j), []).append((at[0], at[1], room, owner))

    def _cells(self, a: Point, b: Point, pad: float) -> Iterator[tuple[int, int]]:
        """Cells within ``pad`` of the straight line ``a``-``b``."""
        size = self._CELL
        (x0, y0), (x1, y1) = sorted((a, b))
        slope = (y1 - y0) / (x1 - x0) if x1 - x0 > 1e-6 else None
        for i in range(math.floor((x0 - pad) / size), math.floor((x1 + pad) / size) + 1):
            low, high = min(y0, y1), max(y0, y1)
            if slope is not None:
                ya = y0 + slope * (min(max(i * size - pad, x0), x1) - x0)
                yb = y0 + slope * (min(max((i + 1) * size + pad, x0), x1) - x0)
                low, high = min(ya, yb), max(ya, yb)
            for j in range(math.floor((low - pad) / size), math.floor((high + pad) / size) + 1):
                yield i, j

    def add(self, corners: list[Point], spots: list[tuple[Point, float]]) -> None:
        for a, b in zip(corners, corners[1:]):
            if math.dist(a, b) < 1e-6:
                continue
            for cell in self._cells(a, b, 0.0):
                self.leg_cells.setdefault(cell, []).append(len(self.legs))
            self.legs.append((*a, *b, *_direction(a, b)))
        for at, room in spots:
            self._add_dot(at, room, None)

    def allows(
        self, corners: list[Point], ends: tuple, symbols: Symbols, need: float, room: float, packing: float
    ) -> bool:
        """Whether a route keeps the rule, with ``need`` between it and any wire alongside.

        ``room`` below 1 lets it come closer to symbols, still without touching them, and
        ``packing`` below 1 lets its own symbols stand closer to those of other wires.
        """
        legs = list(zip(corners, corners[1:]))
        if not (
            all(self._clear_of_bars(a, b, ends) for a, b in legs)
            and all(self._clear_of_dots(a, b, corners, ends, room) for a, b in legs)
            and all(self._clear_of_legs(a, b, need - 1e-6) for a, b in legs)
        ):
            return False
        if not any(symbols[:3]):
            return True
        wire = _with_hops(corners, self.bars, ends)
        return all(
            self._clear_of_wires(at, room * size) and self._clear_of_symbols(at, size, packing, ends)
            for at, size in _spots(wire, symbols)
        )

    def _clear_of_bars(self, a: Point, b: Point, ends: tuple) -> bool:
        bars = self.bars
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        length = math.dist(a, b)
        if y1 - y0 <= 0.15 * length:
            # Nearly level: it would run along a bar instead of crossing it.
            return not any(
                bar_id not in ends or min(end, x1) - max(start, x0) > 1.0
                for start, end, _, bar_id in bars.near(x0, x1, y0 - _HOP_RADIUS, y1 + _HOP_RADIUS)
            )
        for t, _, within in bars.crossed(a, b, ends, margin=6.0):
            # The arc needs room on the wire, and the bar has to be there.
            if within < 0.0 or not _HOP_RADIUS < t * length < length - _HOP_RADIUS:
                return False
        for end_id in ends:
            if end_id in bars and y0 < bars.all[end_id][2] < y1:
                start, end, y = bars.all[end_id]
                if start <= a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0]) <= end:
                    return False
        for x, y in (a, b):
            touched = {bar_id for *_, bar_id in bars.near(x, x, y, y)}
            if touched and not touched & set(ends):
                return False
        return True

    def _clear_of_dots(self, a: Point, b: Point, corners: list[Point], ends: tuple, part: float) -> bool:
        ux, uy = _direction(a, b)
        length = math.dist(a, b)
        dots = self.dots
        for cell in self._cells(a, b, 0.0):
            for x, y, full, owner in dots.get(cell, ()):
                room = part * full
                dx, dy = x - a[0], y - a[1]
                if abs(dx * uy - dy * ux) >= room:
                    continue
                along = dx * ux + dy * uy
                if along < 0.0 or along > length:
                    if math.dist((x, y), a if along < 0.0 else b) >= room:
                        continue
                if owner is not None and owner in ends:
                    continue
                # Nothing helps against a symbol that sits on an end of the wire.
                if owner is None or min(math.dist((x, y), corners[0]), math.dist((x, y), corners[-1])) >= room:
                    return False
        return True

    def _clear_of_legs(self, a: Point, b: Point, need: float) -> bool:
        """Whether no wire runs along this leg within ``need``, and none only touches it."""
        ax, ay = a
        ux, uy = _direction(a, b)
        length = math.dist(a, b)
        done: set[int] = set()
        for cell in self._cells(a, b, _CLEARANCE):
            for k in self.leg_cells.get(cell, ()):
                if k in done:
                    continue
                done.add(k)
                cx, cy, dx, dy, vx, vy = self.legs[k]
                c_off = (cx - ax) * uy - (cy - ay) * ux
                d_off = (dx - ax) * uy - (dy - ay) * ux
                if (c_off >= need and d_off >= need) or (c_off <= -need and d_off <= -need):
                    continue
                c_at = (cx - ax) * ux + (cy - ay) * uy
                d_at = (dx - ax) * ux + (dy - ay) * uy
                low, high = (c_at, d_at) if c_at < d_at else (d_at, c_at)
                if high < -_TOUCH or low > length + _TOUCH:
                    continue
                c, d = (cx, cy), (dx, dy)
                level = abs(ux * vy - uy * vx) < _SAME_WAY
                shared = next((p for p in (c, d) if _same(p, a) or _same(p, b)), None)
                if shared is not None:
                    # Two wires that leave one place must part at once.
                    same_side = _same(shared, a) == _same(shared, c)
                    if level and same_side == (ux * vx + uy * vy > 0.0):
                        return False
                    continue
                low, high = max(0.0, low), min(length, high)
                if level and high - low > 1.0:
                    slope = (d_off - c_off) / (d_at - c_at)
                    off0, off1 = c_off + slope * (low - c_at), c_off + slope * (high - c_at)
                    if off0 * off1 <= 0.0 or min(abs(off0), abs(off1)) < need:
                        return False
                # An end or bend on another wire reads as a connection.
                elif (
                    abs(c_off) < _TOUCH and _from_leg(c, a, b) < _TOUCH
                    or abs(d_off) < _TOUCH and _from_leg(d, a, b) < _TOUCH
                    or _from_leg(a, c, d) < _TOUCH
                    or _from_leg(b, c, d) < _TOUCH
                ):
                    return False
        return True

    def _clear_of_symbols(self, at: Point, size: float, part: float, ends: tuple) -> bool:
        """Whether a symbol fits here next to those on other wires, and next to other points."""
        near = self._cells((at[0] - size, at[1]), (at[0] + size, at[1]), size)
        return all(
            math.dist(at, (x, y)) >= part * (size + other)
            for cell in near
            for x, y, other, owner in self.dots.get(cell, ())
            if owner is None or owner not in ends
        )

    def _clear_of_wires(self, at: Point, room: float) -> bool:
        cell = (math.floor(at[0] / self._CELL), math.floor(at[1] / self._CELL))
        near = {
            k
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            for k in self.leg_cells.get((cell[0] + i, cell[1] + j), ())
        }
        return all(_from_leg(at, self.legs[k][:2], self.legs[k][2:4]) >= room for k in near)


def _same(p: Point, q: Point) -> bool:
    return abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6


def _from_leg(p: Point, a: Point, b: Point) -> float:
    """Distance from ``p`` to the straight line between ``a`` and ``b``."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1.0)
    t = min(max(t, 0.0), 1.0)
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _spots(wire: Wire, symbols: Symbols) -> list[tuple[Point, float]]:
    """Places of the symbols on a wire and the room they need."""
    middle = wire.middle()[0]
    until = middle if symbols.middle else None
    spots = [
        (wire.near_end(from_end, k, count, until=until, step=symbols.step)[0], _SWITCH_ROOM)
        for from_end, count in ((False, symbols.start), (True, symbols.end))
        for k in range(count)
    ]
    if symbols.middle:
        spots.append((middle, symbols.middle))
    return spots


# --------------------------------------------------------------------------- routes


def _with_hops(corners: list[Point], bars: _Bars, ends: tuple) -> Wire:
    route, straights = [corners[0]], []
    for a, b in zip(corners, corners[1:]):
        ux, uy = _direction(a, b)
        start = a
        for _, (x, y), _ in bars.crossed(a, b, ends):
            straights.append((start, (x, y)))
            start = (x, y)
            for cos, sin in _ARC:
                route.append((x - cos * ux - sin * uy, y - cos * uy + sin * ux))
        straights.append((start, b))
        route.append(b)
    return Wire(route, straights)


_ARC = [(_HOP_RADIUS * math.cos(math.pi * k / 6), _HOP_RADIUS * math.sin(math.pi * k / 6)) for k in range(7)]


def _bowed(a: Point, b: Point, aside: float) -> list[Point]:
    """Corners of a wire that runs ``aside`` of the straight line between its ends."""
    ux, uy = _direction(a, b)
    lead = min(_LEAD, math.dist(a, b) / 4.0)
    return [
        a,
        (a[0] + lead * ux - aside * uy, a[1] + lead * uy + aside * ux),
        (b[0] - lead * ux - aside * uy, b[1] - lead * uy + aside * ux),
        b,
    ]


def _upright_lanes(span: tuple[float, float]) -> Iterator[tuple[float, float]]:
    """Places for an upright wire from the middle of ``span`` outwards, and the distance that
    each has to keep from the next wire: generous at first, then closer."""
    middle, half = (span[0] + span[1]) / 2.0, (span[1] - span[0]) / 2.0
    yield middle, _CLEARANCE
    for step in (96.0, 48.0, 24.0, 12.0):
        for k in range(1, min(int(half / step + 1e-9), 12) + 1):
            yield middle + k * step, step
            yield middle - k * step, step


def _routes(
    a: Hashable, b: Hashable, bars: _Bars, points: Mapping[Hashable, Point], start: Point, end: Point
) -> Iterator[list[Point]]:
    """Routes for a wire after the straight one, in order of preference."""
    if (a in bars) != (b in bars):
        bar_id, tap, point = (a, start, end) if a in bars else (b, end, start)
        x0, x1 = bars.widest(bar_id)
        turned = b in bars
        if abs(tap[1] - point[1]) > 1e-6:
            # Down beside the point, then into it: level, or from a little before it.
            down = math.copysign(min(_LEAD, abs(point[1] - tap[1]) / 4.0), point[1] - tap[1])
            for lane in _LANES:
                x = tap[0] - lane
                if x0 <= x <= x1 and abs(x - point[0]) > 1.0:
                    for y in (point[1], point[1] - down):
                        route = [(x, tap[1]), (x, y), point]
                        yield route[::-1] if turned else route
            for lane in _LANES:
                x = tap[0] - lane
                if x0 <= x <= x1:
                    yield [point, (x, tap[1])] if turned else [(x, tap[1]), point]
    elif a in bars:
        ya, yb = start[1], end[1]
        if abs(ya - yb) > 1e-6:
            # Sloping wires side by side.
            (p0, p1), (q0, q1) = bars.widest(a), bars.widest(b)
            for lane_a in (0.0, *_LANES):
                for lane_b in (lane_a, 0.0, -lane_a):
                    xa, xb = start[0] + lane_a, end[0] + lane_b
                    if p0 <= xa <= p1 and q0 <= xb <= q1:
                        yield [(xa, ya), (xb, yb)]
    for lane in _LANES:
        yield _bowed(start, end, lane)
    if a in bars and b in bars:
        # Out of the bars themselves, between their ends and along a level of its own.
        (p0, p1), (q0, q1) = bars.widest(a), bars.widest(b)
        side = 1.0 if start[0] <= end[0] else -1.0
        for inset in (24.0, 48.0, 96.0):
            xa, xb = start[0] - side * inset, end[0] + side * inset
            if p0 <= xa <= p1 and q0 <= xb <= q1:
                for lane in _LANES:
                    yield [(xa, start[1]), (xa, start[1] + lane), (xb, start[1] + lane), (xb, end[1])]
        return
    yield from _around(a, b, bars, start, end)


def _around(a: Hashable, b: Hashable, bars: _Bars, start: Point, end: Point) -> Iterator[list[Point]]:
    """Routes along the free lanes between rows and columns of symbols, for a wire to a point."""
    if a in bars:
        yield from (route[::-1] for route in _around(b, a, bars, end, start))
        return
    (px, py), (qx, qy) = start, end
    sides = (48.0, -48.0, 24.0, -24.0, 96.0, -96.0, 80.0, -80.0)
    if b in bars:
        # From the point into a lane beside its row, along it, and upright to the bar.
        x0, x1 = bars.widest(b)
        for low in sides:
            y = py + low
            for lane in (0.0, *_LANES, 240.0, -240.0, 288.0, -288.0):
                x = qx + lane
                if x0 <= x <= x1 and abs(x - px) > 2 * _LEAD and abs(y - qy) > 1.0:
                    yield [start, (px + math.copysign(_LEAD, x - px), y), (x, y), (x, qy)]
        return
    # Beside the column of one point and the row of the other.
    for aside in sides:
        for low in sides:
            x, y = px + aside, qy + low
            if abs(y - py) > 2 * _LEAD and abs(x - qx) > 2 * _LEAD:
                yield [start, (x, py + math.copysign(_LEAD, y - py)), (x, y), (qx + math.copysign(_LEAD, x - qx), y), end]
            x, y = qx + aside, py + low
            if abs(y - qy) > 2 * _LEAD and abs(x - px) > 2 * _LEAD:
                yield [start, (px + math.copysign(_LEAD, x - px), y), (x, y), (x, qy + math.copysign(_LEAD, y - qy)), end]


def _side_by_side(start: Point, end: Point, a: Hashable, b: Hashable, bars: _Bars, index: int, count: int) -> list[Point]:
    """The sloping line between two ends; parallel circuits get a place each."""
    offset = (index - (count - 1) / 2.0) * _CLEARANCE
    if not offset:
        return [start, end]
    places = []
    for end_id, at in ((a, start), (b, end)):
        if end_id not in bars:
            return _bowed(start, end, offset * 2.0)
        x0, x1 = bars.widest(end_id)
        room = min(_CLEARANCE, (x1 - x0) / count)
        low = min(max(at[0] - room * (count - 1) / 2.0, x0), x1 - room * (count - 1))
        places.append((low + index * room, at[1]))
    return _bowed(start, end, offset * 2.0) if places[0][1] == places[1][1] else places


def plan_wires(
    links: Iterable[Link],
    bars: Mapping[Hashable, Bar],
    points: Mapping[Hashable, Point],
    symbols: Mapping[Hashable, Symbols] | None = None,
) -> dict[Hashable, Wire]:
    """A wire for every link, from its first to its second end. ``symbols`` says what sits on it."""
    links = list(links)
    index = _Bars(bars)
    drawing = _Drawing(index, points)
    pairs = Counter(frozenset((a, b)) for _, a, b in links)
    used: Counter = Counter()

    # Wires to a point have little choice, least of all short ones that cross no bar: they go
    # first. Wires between two bars can move aside for them.
    jobs = []
    for number, (key, a, b) in enumerate(links):
        start, end = _ports(a, b, index, points)
        span = index.common(a, b)
        order = (span is not None, len(index.crossed(start, end, (a, b))), math.dist(start, end), number)
        jobs.append((order, key, a, b, start, end, span))
    jobs.sort(key=lambda job: job[0])

    wires: dict[Hashable, Wire] = {}
    tries = _MAX_TRIES + 2 * len(links)
    for _, key, a, b, start, end, span in jobs:
        on_it = (symbols or {}).get(key) or Symbols()
        pair = frozenset((a, b))
        nth, count = used[pair], pairs[pair]
        used[pair] += 1
        corners = None
        if math.dist(start, end) < 1e-6:
            wires[key] = Wire([start, end], [(start, end)])
            continue
        if span is not None:
            first = [([(x, start[1]), (x, end[1])], need, 1.0, 1.0) for x, need in _upright_lanes(span)]
        else:
            first = [([start, end], _CLEARANCE, 1.0, 1.0)]
        others = (
            (route, *limits)
            for limits in _LIMITS
            for route in _routes(a, b, index, points, start, end)
        )
        for route, *limits in chain(first, others):
            if tries <= 0:
                break
            tries -= 1
            if drawing.allows(route, (a, b), on_it, *limits):
                corners = route
                break
        if corners is None:
            corners = _side_by_side(start, end, a, b, index, nth, count)
        wires[key] = _with_hops(corners, index, (a, b))
        drawing.add(corners, _spots(wires[key], on_it))
    return wires


def symbols_on(
    links: Iterable[Link], switches: Mapping[tuple[Hashable, Hashable], int], units: str = "", step: float = 44.0
) -> dict[Hashable, Symbols]:
    """The symbols on every wire. ``switches`` counts them by wire and bus; a wire of the kind
    ``units`` has a transformer in its middle, a wire of the kind "bus" its switch."""
    found = {}
    for key, a, b in links:
        middle = {"bus": _SWITCH_ROOM, units: _UNIT_ROOM}.get(key[0], 0.0)
        ends = (0, 0) if key[0] == "bus" else (switches.get((key, a), 0), switches.get((key, b), 0))
        if middle or any(ends):
            found[key] = Symbols(*ends, middle, step)
    return found
