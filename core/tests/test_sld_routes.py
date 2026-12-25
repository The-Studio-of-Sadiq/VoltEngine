"""The finished wires of the PDF, DXF and Word drawings, measured on random diagrams.

The checks here use plain geometry on the routes that the drawings receive. They
share no helper with the code that plans the routes.
"""

from __future__ import annotations

import io
import math
import random
from itertools import combinations

import pytest

from voltengine.cgm.models import VoltGrid

RENDERERS = ("pdf", "dxf", "word")


def _bar(bid, x, y, width, kv=11.0):
    return {"id": bid, "vn_kv": kv, "layout": {"x": x, "y": y, "width": width}}


def _node(bid, x, y, kv=11.0):
    return {"id": bid, "vn_kv": kv, "kind": "node", "layout": {"x": x, "y": y, "width": 20.0}}


def _line(lid, a, b):
    return {"id": lid, "from_bus": a, "to_bus": b, "length_km": 1.0, "r_ohm_per_km": 0.1,
            "x_ohm_per_km": 0.1, "max_i_ka": 0.4}


def _sw(sid, bus, element, closed=True, to="bus", kind="CB"):
    return {"id": sid, "kind": kind, "bus": bus, "element_type": to, "element": element, "closed": closed}


def _load(lid, bus, x, y):
    return {"id": lid, "bus": bus, "p_mw": 1.0, "layout": {"x": x, "y": y}}


def _drawing(**parts) -> VoltGrid:
    return VoltGrid.model_validate({"id": "d", **parts})


# ------------------------------------------------------------------- what is drawn


def _routes(grid: VoltGrid, renderer: str) -> dict:
    """The route of every wire of one drawing, in project coordinates."""
    from voltengine.reporting import docx_report, dxf_export, sld_pdf

    module, draw = {
        "pdf": (sld_pdf, sld_pdf.render_sld_pdf),
        "dxf": (dxf_export, dxf_export.grid_to_dxf_text),
        "word": (docx_report, docx_report._sld_png_bytes),
    }[renderer]
    if renderer == "word":
        pytest.importorskip("matplotlib")
    if renderer == "dxf":
        pytest.importorskip("ezdxf")
    seen = []
    plan = module.plan_wires
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(module, "plan_wires", lambda *a, **k: seen.append(plan(*a, **k)) or seen[-1])
        assert draw(grid)
    assert len(seen) == 1, "the wires are planned once per drawing"
    return {key: wire.route for key, wire in seen[0].items()}


def _symbols(grid: VoltGrid, renderer: str) -> dict[tuple, tuple[float, float]]:
    """Centre of every breaker symbol by the key of its wire and its id."""
    keys = {sw.id: (("bus", sw.id) if sw.element_type == "bus" else (sw.element_type, sw.element)) for sw in grid.switches}
    if renderer == "pdf":
        from voltengine.reporting.sld_pdf import _collect_nodes

        nodes = _collect_nodes(grid)
        return {(keys[i], i): (nodes[i]["x"] + nodes[i]["w"] / 2, nodes[i]["y"] + nodes[i]["h"] / 2) for i in keys}
    ezdxf = pytest.importorskip("ezdxf")
    from voltengine.reporting.dxf_export import grid_to_dxf_text

    msp = ezdxf.read(io.StringIO(grid_to_dxf_text(grid)[0])).modelspace()
    boxes = []
    for ent in msp.query("LWPOLYLINE"):
        xs, ys = zip(*((p[0], p[1]) for p in ent.get_points()))
        if ent.dxf.layer == "VE-EQUIPMENT" and ent.closed and abs(max(xs) - min(xs) - 20.0) < 1e-6:
            boxes.append(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2))
    found = {}
    for ent in msp.query("TEXT"):
        if ent.dxf.text.startswith("SW "):
            sid = ent.dxf.text[3:].removesuffix(" (OPEN)")
            x, y = ent.dxf.insert.x, ent.dxf.insert.y
            at = min(boxes, key=lambda b: min(math.dist(b, (x - 15.0, y + 3.0)), math.dist(b, (x, y + 20.0))))
            found[keys[sid], sid] = (at[0], -at[1])
    return found


# ------------------------------------------------------------------- the measurements


def _off(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = min(max(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1.0), 0.0), 1.0)
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def _from_route(p, route) -> float:
    return min(_off(p, a, b) for a, b in zip(route, route[1:]))


def _samples(route, step=2.0):
    for a, b in zip(route, route[1:]):
        n = max(1, int(math.dist(a, b) / step))
        yield from ((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n))
    yield route[-1]


def _faults(grid: VoltGrid, renderer: str) -> list[str]:
    routes = _routes(grid, renderer)
    ends = {("line", ln.id): {ln.from_bus, ln.to_bus} for ln in grid.lines}
    ends |= {("bus", sw.id): {sw.bus, sw.element} for sw in grid.switches if sw.element_type == "bus"}
    kind = {"pdf": "equipment", "dxf": "load", "word": "equipment"}[renderer]
    ends |= {(kind, ld.id): {ld.bus, ld.id} for ld in grid.loads}
    assert set(routes) == set(ends)
    bars = {b.id: (b.layout.x, b.layout.x + b.layout.width, b.layout.y + 32.0) for b in grid.buses if b.kind != "node"}
    dots = {b.id: (b.layout.x + 10.0, b.layout.y + 32.0) for b in grid.buses if b.kind == "node"}
    dots |= {ld.id: (ld.layout.x + 58.0, ld.layout.y + 43.0) for ld in grid.loads}
    found = []
    for key, route in routes.items():
        # Both ends are on the right symbols.
        for bus in ends[key]:
            place = min(
                math.dist(p, dots[bus]) if bus in dots else _off(p, (bars[bus][0], bars[bus][2]), (bars[bus][1], bars[bus][2]))
                for p in (route[0], route[-1])
            )
            if place > 1e-6:
                found.append(f"{key} does not reach {bus}")
        for a, b in zip(route, route[1:]):
            if math.dist(a, b) < 7.0:
                continue  # part of the arc over a bar
            for bar, (x0, x1, y) in bars.items():
                if bar in ends[key]:
                    # On its own bar a wire has one point only.
                    inside = [p for p in _samples([a, b]) if abs(p[1] - y) < 1.0 and x0 - 1.0 < p[0] < x1 + 1.0]
                    if len(inside) > 12:
                        found.append(f"{key} runs along its own bar {bar}")
                elif min(a[1], b[1]) - 1e-6 <= y <= max(a[1], b[1]) + 1e-6:
                    x = a[0] if abs(a[1] - b[1]) < 1e-6 else a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
                    level = abs(a[1] - b[1]) < 1e-6
                    if (x0 <= x <= x1) if not level else (min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0):
                        found.append(f"{key} touches bar {bar}")
        for dot, at in dots.items():
            if dot not in ends[key] and _from_route(at, route) < 14.0:
                found.append(f"{key} passes through {dot}")
    for (k1, r1), (k2, r2) in combinations(routes.items(), 2):
        together = 2.0 * sum(_from_route(p, r2) < 3.0 for p in _samples(r1))
        if together > 36.0:
            found.append(f"{k1} and {k2} share {together:.0f}")
    if renderer != "word":
        for (own, sid), at in _symbols(grid, renderer).items():
            if _from_route(at, routes[own]) > 1.0:
                found.append(f"symbol {sid} is not on its wire")
            for key, route in routes.items():
                if key != own and _from_route(at, route) < 11.0:
                    found.append(f"symbol {sid} is on the wire of {key}")
    return found


# ------------------------------------------------------------------- the drawings


def _links(rnd: random.Random, pairs: list[tuple[str, str]]) -> dict:
    """Lines and couplers between these pairs, with open and closed breakers."""
    lines, switches = [], []
    for k, (a, b) in enumerate(pairs):
        if rnd.random() < 0.7:
            lines.append(_line(f"L{k}", a, b))
            for end in (a, b):
                if rnd.random() < 0.6:
                    switches.append(_sw(f"Q{k}{end}", end, f"L{k}", rnd.random() < 0.5, "line"))
        else:
            switches.append(_sw(f"K{k}", a, b, rnd.random() < 0.5))
    return {"lines": lines, "switches": switches}


def _row(rnd):
    n = rnd.randint(3, 6)
    buses = [_bar(f"B{k}", 320.0 * k, 100.0, 220.0) for k in range(n)]
    pairs = [tuple(sorted(rnd.sample(range(n), 2))) for _ in range(rnd.randint(2, 4))]
    pairs += [pairs[0]] if rnd.random() < 0.6 else []
    loads = [_load(f"d{k}", f"B{k}", 320.0 * k + 52.0, 320.0) for k in range(n) if rnd.random() < 0.5]
    return _drawing(buses=buses, loads=loads, **_links(rnd, [(f"B{a}", f"B{b}") for a, b in pairs]))


def _stack(rnd):
    """Bars above each other, bays that can go to any of them, and circuits between the bars."""
    n, gap = rnd.randint(2, 4), rnd.choice((100.0, 120.0, 160.0))
    buses = [_bar(f"B{k}", 0.0, gap * k, 900.0) for k in range(n)]
    low = gap * (n - 1) + rnd.choice((100.0, 120.0))
    switches = []
    for j in range(rnd.randint(1, 3)):
        buses.append(_node(f"J{j}", 140.0 + 290.0 * j, low))
        on = rnd.randrange(n)
        switches += [_sw(f"S{j}{k}", f"B{k}", f"J{j}", k == on) for k in range(n)]
    parts = _links(rnd, [tuple(f"B{k}" for k in sorted(rnd.sample(range(n), 2))) for _ in range(rnd.randint(1, 3))])
    return _drawing(buses=buses, lines=parts["lines"], switches=switches + parts["switches"])


def _touching(rnd):
    """Two bars that overlap by nothing or by very little, with several circuits."""
    overlap = rnd.choice((0.0, 0.0, 10.0, 20.0, 40.0, -40.0))
    buses = [_bar("A", 0.0, 100.0, 300.0), _bar("B", 300.0 - overlap, rnd.choice((300.0, 400.0, 500.0)), 300.0)]
    return _drawing(buses=buses, **_links(rnd, [("A", "B")] * rnd.randint(1, 3)))


def _boards(rnd):
    """Two boards with bays at one height, and ties between bays and boards."""
    buses, switches = [], []
    for s, x in (("A", 0.0), ("B", 560.0)):
        buses.append(_bar(f"B{s}", x, 100.0, 480.0))
        for k in range(3):
            buses.append(_node(f"{s}{k}", x + 70.0 + 160.0 * k, 400.0))
            switches.append(_sw(f"Q{s}{k}", f"B{s}", f"{s}{k}", rnd.random() < 0.7))
    bays = [b["id"] for b in buses if b.get("kind") == "node"]
    pairs = [tuple(rnd.sample(bays, 2)) for _ in range(rnd.randint(1, 2))]
    pairs += [("BA", rnd.choice(["BB", "B1", "A1"]))]
    parts = _links(rnd, pairs)
    return _drawing(buses=buses, lines=parts["lines"], switches=switches + parts["switches"])


def _arrangement(name: str) -> tuple[list[dict], list[tuple[str, str]]]:
    """Buses and switched connections of the four substation arrangements of the app."""
    if name == "single":
        buses = [_bar("M1", 0.0, 0.0, 320.0), _bar("M2", 760.0, 0.0, 320.0), _node("c1", 450.0, 0.0), _node("c2", 610.0, 0.0)]
        joins = [("M1", "c1"), ("c1", "c2"), ("c2", "M2")]
        for k, x in enumerate((70.0, 230.0, 830.0, 990.0)):
            buses += [_node(f"{p}{k}", x, y) for p, y in (("a", 100.0), ("b", 200.0), ("f", 300.0))]
            joins += [("M1" if k < 2 else "M2", f"a{k}"), (f"a{k}", f"b{k}"), (f"b{k}", f"f{k}")]
    elif name == "double":
        buses = [_bar("M1", 0.0, 0.0, 1200.0), _bar("M2", 0.0, 160.0, 1200.0), _node("c1", 510.0, 260.0), _node("c2", 670.0, 260.0)]
        joins = [("M1", "c1"), ("c1", "c2"), ("M2", "c2")]
        for k, x in enumerate((110.0, 350.0, 830.0, 1070.0)):
            buses += [_node(f"{p}{k}", x, y) for p, y in (("a", 260.0), ("b", 380.0), ("f", 480.0))]
            joins += [("M1", f"a{k}"), ("M2", f"a{k}"), (f"a{k}", f"b{k}"), (f"b{k}", f"f{k}")]
    elif name == "breaker_and_a_half":
        buses = [_bar("M1", 0.0, 0.0, 1280.0), _bar("M2", 0.0, 160.0, 1280.0)]
        joins = []
        for k, x in enumerate((70.0, 710.0)):
            buses += [_node(f"f{k}", x, 460.0), _node(f"g{k}", x + 480.0, 460.0), _node(f"m{k}", x + 160.0, 460.0),
                      _node(f"n{k}", x + 320.0, 460.0)]
            buses += [_node(f"{p}{k}", x + dx, y) for p, dx, y in
                      (("a", 0.0, 260.0), ("b", 0.0, 360.0), ("c", 480.0, 260.0), ("d", 480.0, 360.0))]
            joins += [("M1", f"a{k}"), (f"a{k}", f"b{k}"), (f"b{k}", f"f{k}"), (f"f{k}", f"m{k}"), (f"m{k}", f"n{k}"),
                      (f"n{k}", f"g{k}"), ("M2", f"c{k}"), (f"c{k}", f"d{k}"), (f"d{k}", f"g{k}")]
    else:
        around = [(0, 0), (160, 0), (320, 0), (480, 0), (480, 100), (480, 200), (480, 300), (320, 300), (160, 300),
                  (0, 300), (0, 200), (0, 100)]
        buses = [_node(f"r{k}", float(x), float(y)) for k, (x, y) in enumerate(around)]
        joins = [(f"r{k}", f"r{(k + 1) % 12}") for k in range(12)]
    return buses, joins


ARRANGEMENTS = ("single", "double", "breaker_and_a_half", "ring")


def _with_ties(name, rnd):
    buses, joins = _arrangement(name)
    switches = [_sw(f"S{k}", a, b, rnd.random() < 0.8) for k, (a, b) in enumerate(joins)]
    pairs = [tuple(rnd.sample([b["id"] for b in buses], 2)) for _ in range(rnd.randint(1, 2))]
    parts = _links(rnd, pairs)
    return _drawing(buses=buses, lines=parts["lines"], switches=switches + parts["switches"])


FAMILIES = {"row": _row, "stack": _stack, "touching": _touching, "boards": _boards,
            **{name: lambda rnd, name=name: _with_ties(name, rnd) for name in ARRANGEMENTS}}


@pytest.mark.parametrize("renderer", RENDERERS)
@pytest.mark.parametrize("family", FAMILIES)
def test_no_wire_runs_through_something_or_along_another_wire(family, renderer):
    bad = {}
    for seed in range(8 if renderer == "word" else 40):
        grid = FAMILIES[family](random.Random(seed))
        faults = _faults(grid, renderer)
        if faults:
            bad[seed] = faults
    assert not bad


def _row_of(n):
    return [_bar("ABCD"[k], 320.0 * k, 300.0, 220.0) for k in range(n)]


def _with_open_second(a, b, lines):
    return [_sw(f"Q{k}", a, ln["id"], k != 1, "line") for k, ln in enumerate(lines)]


_DOUBLE = [_line("L1", "A", "C"), _line("L2", "A", "C")]
_ABOVE = [_line("L1", "A", "B"), _line("L2", "A", "B")]
CASES = {
    # A bypass line on the level of the section coupler, a feeder with a point in its way.
    "line-over-section-chain": _drawing(
        buses=[_bar("B1", 0.0, 100.0, 320.0), _node("Sa", 450.0, 100.0), _node("Sb", 610.0, 100.0),
               _bar("B2", 760.0, 100.0, 320.0)],
        lines=[_line("L", "B1", "B2")],
        switches=[_sw("S1", "B1", "Sa"), _sw("SCB", "Sa", "Sb", False), _sw("S2", "Sb", "B2")]),
    "point-in-the-way": _drawing(
        buses=[_bar("A", 0.0, 100.0, 400.0), _node("n1", 190.0, 250.0), _node("n2", 190.0, 400.0)],
        lines=[_line("L", "A", "n2")], switches=[_sw("K", "n1", "n2", False)]),
    "lines-over-a-row": _drawing(buses=_row_of(4), lines=[_line("L1", "A", "C"), _line("L2", "B", "D")]),
    "two-lines-from-one-bar": _drawing(
        buses=_row_of(4), lines=[_line("L1", "A", "C"), _line("L2", "A", "D")],
        switches=[_sw("Q1", "A", "L1", True, "line"), _sw("Q2", "A", "L2", False, "line")]),
    "double-circuit-past-a-bar": _drawing(buses=_row_of(3), lines=_DOUBLE, switches=_with_open_second("A", "C", _DOUBLE)),
    "double-circuit-between-touching-bars": _drawing(
        buses=[_bar("A", 0.0, 100.0, 300.0), _bar("B", 300.0, 400.0, 300.0)], lines=_ABOVE,
        switches=_with_open_second("A", "B", _ABOVE)),
    "three-bars-over-a-bay": _drawing(
        buses=[_bar("M1", 0.0, 100.0, 600.0), _bar("M2", 0.0, 220.0, 600.0), _bar("TB", 0.0, 340.0, 600.0),
               _node("J", 190.0, 460.0)],
        switches=[_sw("D1", "M1", "J"), _sw("D2", "M2", "J", False), _sw("D3", "TB", "J", False)]),
}


@pytest.mark.parametrize("renderer", RENDERERS)
@pytest.mark.parametrize("case", CASES)
def test_every_circuit_has_a_wire_of_its_own(case, renderer):
    assert _faults(CASES[case], renderer) == []


def test_two_transformers_between_touching_bars_stand_apart():
    unit = {"hv_bus": "A", "lv_bus": "B", "sn_mva": 1.0, "vn_hv_kv": 11.0, "vn_lv_kv": 11.0, "vk_percent": 6.0,
            "vkr_percent": 1.0}
    grid = _drawing(buses=[_bar("A", 0.0, 100.0, 300.0), _bar("B", 300.0, 400.0, 300.0)],
                    transformers=[{"id": "T1", **unit}, {"id": "T2", **unit}])
    ezdxf = pytest.importorskip("ezdxf")
    from voltengine.reporting.dxf_export import grid_to_dxf_text

    msp = ezdxf.read(io.StringIO(grid_to_dxf_text(grid)[0])).modelspace()
    one, two = [(c.dxf.center.x, c.dxf.center.y) for c in msp.query("CIRCLE") if c.dxf.radius == 28.0]
    assert math.dist(one, two) >= 56.0


def test_a_large_drawing_does_not_try_routes_without_end(monkeypatch):
    from voltengine.reporting import sld_routes

    rnd = random.Random(1)
    bars = {f"b{k}": (250.0 * (k % 40), 250.0 * (k % 40) + 180.0, 200.0 * (k // 40)) for k in range(1500)}
    links = [(("line", k), f"b{k}", f"b{rnd.randrange(max(0, k - 45), k)}") for k in range(1, 1500)]
    links += [(("line", -k), *(f"b{i}" for i in rnd.sample(range(1500), 2))) for k in range(1, 501)]
    tries = []
    allows = sld_routes._Drawing.allows
    monkeypatch.setattr(sld_routes._Drawing, "allows", lambda *a: tries.append(1) or allows(*a))
    assert len(sld_routes.plan_wires(links, bars, {})) == len(links)
    assert len(tries) <= 5 * len(links)


def test_a_transformer_stands_clear_of_the_equipment_beside_it():
    from voltengine.reporting.dxf_export import grid_to_dxf_text

    ezdxf = pytest.importorskip("ezdxf")
    # The straight wire between the two bars runs 13 units beside the storage.
    grid = _drawing(
        buses=[_bar("A", 280.0, 200.0, 320.0), _bar("B", 100.0, 370.0, 260.0)],
        transformers=[{"id": "T1", "hv_bus": "A", "lv_bus": "B", "sn_mva": 1.0, "vn_hv_kv": 11.0, "vn_lv_kv": 11.0,
                       "vk_percent": 6.0, "vkr_percent": 1.0}],
        storages=[{"id": "S", "bus": "A", "p_mw": 0.0, "sn_mva": 1.0, "max_e_mwh": 1.0,
                   "layout": {"x": 275.0, "y": 274.0}}])
    msp = ezdxf.read(io.StringIO(grid_to_dxf_text(grid)[0])).modelspace()
    (unit, r0), (storage, r1) = sorted(
        (((c.dxf.center.x, c.dxf.center.y), c.dxf.radius) for c in msp.query("CIRCLE")), key=lambda c: -c[1])
    assert (r0, r1) == (28.0, 20.0)
    assert math.dist(unit, storage) >= r0 + r1
