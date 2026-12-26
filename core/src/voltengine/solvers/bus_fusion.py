"""One electrical network from a grid with bus switches.

``fuse_buses`` joins the buses that closed bus switches connect. ``live_network``
does the same and also takes out of service what no supply reaches, for the
solvers that cannot work with dead parts. Neither changes the input grid, and
both hand back the original object when there is nothing to do, so grids
without bus switches keep their exact results.
"""

from __future__ import annotations

import copy
import math
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, is_dataclass, replace
from itertools import combinations
from typing import TypeVar

from pydantic import BaseModel

from voltengine.cgm.models import Transformer2W, Transformer3W, VoltGrid

T = TypeVar("T")

_EQUIPMENT = (
    "external_grids", "loads", "static_generators", "generators", "motors",
    "storages", "shunts", "earthing_grids",
)


# --------------------------------------------------------------------------- connectivity


def is_closed(switch) -> bool:
    """Whether the switch conducts. Out of service opens a bus switch only, as in the load flow."""
    return bool(switch.closed and (switch.element_type != "bus" or switch.in_service))


def open_ends(grid: VoltGrid) -> set[tuple[str, str, str]]:
    """``(element type, element id, bus)`` of every open line and transformer switch.

    A winding of a three-winding transformer on a bus out of service is open as well.
    """
    off = {b.id for b in grid.buses if not b.in_service}
    return {
        (sw.element_type, sw.element, sw.bus)
        for sw in grid.switches
        if sw.element_type != "bus" and not sw.closed
    } | {
        ("transformer3w", t3.id, bus)
        for t3 in grid.transformers3w
        for bus in (t3.hv_bus, t3.mv_bus, t3.lv_bus)
        if bus in off
    }


def open_branches(grid: VoltGrid) -> set[tuple[str, str]]:
    """Lines and two-winding transformers that an open switch takes out of the network."""
    return {(kind, eid) for kind, eid, _ in open_ends(grid) if kind != "transformer3w"}


def connected_windings(t3: Transformer3W, ends: set[tuple[str, str, str]]) -> list[str]:
    """Buses of the windings that are not in ``ends``, the open ends of the grid."""
    return [b for b in (t3.hv_bus, t3.mv_bus, t3.lv_bus) if ("transformer3w", t3.id, b) not in ends]


def bus_links(grid: VoltGrid) -> Iterator[tuple[str, str]]:
    """Every pair of buses that something in service connects."""
    ends = open_ends(grid)
    opened = open_branches(grid)
    for line in grid.lines:
        if line.in_service and ("line", line.id) not in opened:
            yield line.from_bus, line.to_bus
    for trafo in grid.transformers:
        if trafo.in_service and ("transformer", trafo.id) not in opened:
            yield trafo.hv_bus, trafo.lv_bus
    for t3 in grid.transformers3w:
        if t3.in_service:
            yield from combinations(connected_windings(t3, ends), 2)
    for sw in grid.switches:
        if sw.element_type == "bus" and is_closed(sw):
            yield sw.bus, sw.element


def reachable_buses(
    grid: VoltGrid, roots: Iterable[str], *, without: Iterable[str] = ()
) -> set[str]:
    """In-service buses connected to ``roots``, never passing through ``without``."""
    blocked = set(without)
    near: dict[str, set[str]] = {
        b.id: set() for b in grid.buses if b.in_service and b.id not in blocked
    }
    for a, b in bus_links(grid):
        if a in near and b in near:
            near[a].add(b)
            near[b].add(a)
    seen = {r for r in roots if r in near}
    todo = list(seen)
    while todo:
        for nxt in near[todo.pop()] - seen:
            seen.add(nxt)
            todo.append(nxt)
    return seen


def supply_buses(grid: VoltGrid) -> list[str]:
    """In-service buses that hold the voltage in a load flow: external grids, then slack generators."""
    live = {b.id for b in grid.buses if b.in_service}
    found = [e.bus for e in grid.external_grids if e.in_service]
    found += [g.bus for g in grid.generators if g.in_service and g.slack]
    return [b for b in dict.fromkeys(found) if b in live]


def fault_infeed_buses(grid: VoltGrid, standard: str | None = None, case: str = "max") -> list[str]:
    """The bus of every source and motor that adds current in the short-circuit study.

    ``standard`` and ``case`` are those of ``run_short_circuit``. IEC 60909 leaves
    motors and inverters out of the minimum case. ANSI C37.010 also counts loads
    that are motors, and storages. A machine that the study leaves out for lack of
    data is in the list, because it does feed a real fault.
    """
    machines = [*grid.external_grids, *grid.generators]
    if standard == "ANSI_C37":
        machines += [*grid.motors, *(ld for ld in grid.loads if ld.kind == "motor" and (ld.p_mw or ld.q_mvar))]
        inverters = [*grid.static_generators, *grid.storages]
    elif case == "min":
        inverters = []
    else:
        machines += grid.motors
        inverters = grid.static_generators
    return [s.bus for s in (*machines, *(i for i in inverters if i.sn_mva)) if s.in_service]


def isolated_buses(grid: VoltGrid) -> list[str]:
    """In-service buses that no external grid or slack generator reaches."""
    live = reachable_buses(grid, supply_buses(grid))
    return sorted(b.id for b in grid.buses if b.in_service and b.id not in live)


# --------------------------------------------------------------------------- fusion


@dataclass(frozen=True)
class BusFusionResult:
    """A grid without bus switches, and where every original bus went."""

    reduced_grid: VoltGrid
    bus_map: dict[str, str]
    groups: dict[str, tuple[str, ...]]
    merged_switch_count: int
    open_bus_switches: tuple[str, ...]
    collapsed_branch_ids: tuple[str, ...] = ()
    """Branches whose ends all fell on one bus; they are not in the reduced grid."""
    tied_transformers3w: tuple[str, ...] = ()
    """Three-winding units with two windings on one bus, now two-winding units."""


def _tied_transformer(
    t3: Transformer3W, buses: tuple[str, str, str], open_at: set[str]
) -> Transformer2W:
    """Two-winding equivalent of a unit with two windings on the same bus.

    The star equivalent of the unit has two arms ending on that bus; they are
    put in parallel. ``open_at`` holds the original buses of windings that an
    open switch disconnects: such an arm is left out.
    """
    names = ("hv", "mv", "lv")
    closed = [bus not in open_at for bus in (t3.hv_bus, t3.mv_bus, t3.lv_bus)]
    ratings = (t3.sn_hv_mva, t3.sn_mv_mva, t3.sn_lv_mva)
    shifts = (0.0, t3.shift_mv_degree, t3.shift_lv_degree)
    tap = (t3.tap_pos - t3.tap_neutral) * t3.tap_step_percent / 100.0
    volts = [
        vn * (1.0 + tap) if t3.tap_side == name else vn
        for name, vn in zip(names, (t3.vn_hv_kv, t3.vn_mv_kv, t3.vn_lv_kv))
    ]
    single = next(k for k in range(3) if buses.count(buses[k]) == 1)
    tied = [k for k in range(3) if k != single]
    arms = [k for k in tied if closed[k]] or tied

    def series(
        pairs: dict[tuple[int, int], tuple[float, float]],
    ) -> tuple[complex, list[complex]]:
        """Impedance in percent per MVA of rating, and the part of the current in each arm."""

        def z(p: int, q: int) -> complex:
            vkr, vk = pairs[min(p, q), max(p, q)]
            return complex(vkr, math.sqrt(max(vk * vk - vkr * vkr, 0.0))) / min(
                ratings[p], ratings[q]
            )

        if len(arms) == 1:
            return z(single, arms[0]), [1.0 + 0.0j]
        a, b = arms
        z_a = (z(single, a) + z(a, b) - z(single, b)) / 2.0
        z_b = (z(single, b) + z(a, b) - z(single, a)) / 2.0
        share_a = z_b / z(a, b) if z(a, b) else 0.5 + 0.0j
        parallel = z_a * z_b / z(a, b) if z(a, b) else 0.0
        return z(single, a) - z_a + parallel, [share_a, 1.0 - share_a]

    z1, shares = series(
        {
            (0, 1): (t3.vkr_hv_percent, t3.vk_hv_percent),
            (1, 2): (t3.vkr_mv_percent, t3.vk_mv_percent),
            (0, 2): (t3.vkr_lv_percent, t3.vk_lv_percent),
        }
    )
    zero = {
        (0, 1): (t3.vkr0_hv_percent, t3.vk0_hv_percent),
        (1, 2): (t3.vkr0_mv_percent, t3.vk0_mv_percent),
        (0, 2): (t3.vkr0_lv_percent, t3.vk0_lv_percent),
    }
    z0 = None if any(v is None for pair in zero.values() for v in pair) else series(zero)[0]

    # The first winding to reach its own rating limits the unit.
    rating = min(
        ratings[single], *(ratings[k] / abs(s) for k, s in zip(arms, shares) if abs(s) > 1e-9)
    )
    z1 *= rating
    z0 = None if z0 is None else z0 * rating

    # Off-nominal ratios of the two arms: their no-load voltages, weighted by admittance.
    tied_kv = volts[arms[0]]
    if len(arms) == 2 and volts[arms[0]] != volts[arms[1]]:
        tied_kv = sum(s.real / volts[k] for s, k in zip(shares, arms)) / sum(
            s.real / volts[k] ** 2 for s, k in zip(shares, arms)
        )

    letters = re.findall(r"yn|zn|y|z|d", (t3.vector_group or "").lower())
    letters += ["yn", "yn", "yn"][len(letters):]
    tied_letter = min(
        (letters[k] for k in arms), key=lambda w: (not w.endswith("n"), w.startswith("d"))
    )
    if single == 0:
        ends = dict(hv_bus=buses[0], lv_bus=buses[arms[0]], vn_hv_kv=volts[0], vn_lv_kv=tied_kv)
        group, shift = (letters[0], tied_letter), shifts[arms[0]]
    else:
        ends = dict(hv_bus=buses[0], lv_bus=buses[single], vn_hv_kv=tied_kv, vn_lv_kv=volts[single])
        group, shift = (tied_letter, letters[single]), shifts[single] - shifts[arms[0]]
    shift %= 360.0
    vector_group = f"{group[0].upper()}{group[1]}{round(shift / 30.0) % 12}"
    tags = dict(t3.tags)
    if tags.get("vector_group_assumed") == t3.vector_group:
        tags["vector_group_assumed"] = vector_group  # still assumed under its new name
    return Transformer2W(
        id=t3.id,
        name=t3.name,
        in_service=t3.in_service and closed[single] and any(closed[k] for k in tied),
        tags=tags,
        sn_mva=rating,
        vk_percent=max(abs(z1), 1e-6),
        vkr_percent=max(z1.real, 0.0),
        vk0_percent=None if z0 is None else abs(z0),
        vkr0_percent=None if z0 is None else max(z0.real, 0.0),
        pfe_kw=t3.pfe_kw,
        i0_percent=t3.i0_percent * t3.sn_hv_mva / rating,
        vector_group=vector_group,
        shift_degree=shift,
        layout=t3.layout.model_copy(),
        **ends,
    )


def fuse_buses(grid: VoltGrid) -> BusFusionResult:
    """Fuse buses joined by closed, in-service bus switches without changing ``grid``.

    A group is named after its first busbar in file order, else after its first
    bus. Without such a switch the original ``grid`` object is returned.
    """
    in_service = {bus.id for bus in grid.buses if bus.in_service}
    bus_switches = [sw for sw in grid.switches if sw.element_type == "bus"]
    open_switches = tuple(sw.id for sw in bus_switches if not is_closed(sw))
    closed = [
        sw
        for sw in bus_switches
        if is_closed(sw) and sw.bus != sw.element and {sw.bus, sw.element} <= in_service
    ]
    if not closed:
        return BusFusionResult(
            reduced_grid=grid,
            bus_map={b.id: b.id for b in grid.buses},
            groups={b.id: (b.id,) for b in grid.buses},
            merged_switch_count=0,
            open_bus_switches=open_switches,
        )

    parent = {bus.id: bus.id for bus in grid.buses}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for sw in closed:
        parent[find(sw.element)] = find(sw.bus)

    members: dict[str, list] = {}
    for bus in grid.buses:
        members.setdefault(find(bus.id), []).append(bus)
    groups = {
        next((b for b in group if b.kind == "busbar"), group[0]).id: tuple(b.id for b in group)
        for group in members.values()
    }
    bus_map = {bid: rep for rep, group in groups.items() for bid in group}

    dropped: set[tuple[str, str]] = set()
    tied: list[str] = []
    lines, trafos, trafos3w = [], [], []
    for line in grid.lines:
        ends = {"from_bus": bus_map[line.from_bus], "to_bus": bus_map[line.to_bus]}
        if ends["from_bus"] == ends["to_bus"]:
            dropped.add(("line", line.id))
        else:
            lines.append(line.model_copy(update=ends))
    for trafo in grid.transformers:
        ends = {"hv_bus": bus_map[trafo.hv_bus], "lv_bus": bus_map[trafo.lv_bus]}
        if ends["hv_bus"] == ends["lv_bus"]:
            dropped.add(("transformer", trafo.id))
        else:
            trafos.append(trafo.model_copy(update=ends))
    switched_off = open_ends(grid)
    for t3 in grid.transformers3w:
        at = (bus_map[t3.hv_bus], bus_map[t3.mv_bus], bus_map[t3.lv_bus])
        if len(set(at)) == 1:
            dropped.add(("transformer3w", t3.id))
        elif len(set(at)) == 2:
            open_at = {b for kind, eid, b in switched_off if (kind, eid) == ("transformer3w", t3.id)}
            trafos.append(_tied_transformer(t3, at, open_at))
            tied.append(t3.id)
        else:
            trafos3w.append(t3.model_copy(update=dict(zip(("hv_bus", "mv_bus", "lv_bus"), at))))

    def moved(items):
        return [item.model_copy(update={"bus": bus_map[item.bus]}) for item in items]

    reduced = grid.model_copy(
        update={
            "buses": [bus for bus in grid.buses if bus_map[bus.id] == bus.id],
            "lines": lines,
            "transformers": trafos,
            "transformers3w": trafos3w,
            # The switches of a tied unit are already part of its equivalent.
            "switches": moved(
                sw
                for sw in grid.switches
                if sw.element_type != "bus"
                and (sw.element_type, sw.element) not in dropped
                and not (sw.element_type == "transformer3w" and sw.element in tied)
            ),
            "chargers": [
                c.model_copy(update={"ac_bus": bus_map[c.ac_bus]}) for c in grid.chargers
            ],
            "substations": [],
            "voltage_levels": [],
            "bays": [],
            "diagrams": [],
            **{name: moved(getattr(grid, name)) for name in (*_EQUIPMENT, "relays")},
        }
    )
    return BusFusionResult(
        reduced_grid=reduced,
        bus_map=bus_map,
        groups=groups,
        merged_switch_count=len(closed),
        open_bus_switches=open_switches,
        collapsed_branch_ids=tuple(
            el.id
            for kind, items in (
                ("line", grid.lines),
                ("transformer", grid.transformers),
                ("transformer3w", grid.transformers3w),
            )
            for el in items
            if (kind, el.id) in dropped
        ),
        tied_transformers3w=tuple(tied),
    )


def expand_bus_results(
    per_bus: dict[str, T],
    bus_map: dict[str, str],
    *,
    only_buses: set[str] | None = None,
) -> dict[str, T]:
    """Give every original bus its own copy of the result of its group."""

    def own(value, bus_id: str):
        if isinstance(value, BaseModel):
            return value.model_copy(deep=True)
        if is_dataclass(value):
            return replace(value, **({"bus_id": bus_id} if hasattr(value, "bus_id") else {}))
        return copy.deepcopy(value)

    return {
        bus: own(per_bus[rep], bus)
        for bus, rep in bus_map.items()
        if rep in per_bus and (only_buses is None or bus in only_buses)
    }


# --------------------------------------------------------------------------- live part


def name_some(grid: VoltGrid, ids: Iterable[str], limit: int = 5) -> str:
    """The first few names and, when there are more, how many."""
    wanted = set(ids)
    names = [
        (el.name or "").strip() or el.id
        for items in (grid.buses, grid.loads, grid.generators, grid.motors, grid.storages)
        for el in items
        if el.id in wanted
    ]
    more = len(names) - limit
    return ", ".join(names[:limit]) + (f" and {more} more" if more > 0 else "")


def no_supply_message(grid: VoltGrid, bus_ids: Iterable[str]) -> str:
    dead = set(bus_ids)
    return f"Left out because no supply reaches them ({len(dead)}): {name_some(grid, dead)}."


NO_SUPPLY = "No external grid or slack generator is in service, so nothing supplies the network."


@dataclass(frozen=True)
class LiveNetwork:
    """The fused grid with everything that has no supply switched off."""

    grid: VoltGrid
    fusion: BusFusionResult
    live: set[str]
    """Original in-service buses that a supply reaches."""
    messages: list[str]
    elsewhere: set[str]
    """Original buses that only a supply outside ``roots`` reaches."""

    def spread(self, per_bus: dict[str, T]) -> dict[str, T]:
        """Results of the network for every original live bus."""
        if self.fusion.merged_switch_count == 0:
            return per_bus
        return expand_bus_results(per_bus, self.fusion.bus_map, only_buses=self.live)


def switch_off_dead_parts(grid: VoltGrid, roots: Iterable[str] | None = None) -> VoltGrid:
    """Copy of ``grid`` in which only what ``roots`` (default: every supply) reach is in service.

    Dead buses, their equipment, and branches that are open or end on a dead bus
    get ``in_service=False``. Without any root everything counts as live. The
    same object comes back when nothing changes.
    """
    in_service = {b.id for b in grid.buses if b.in_service}
    start = list(supply_buses(grid) if roots is None else roots)
    alive = reachable_buses(grid, start) if start else in_service
    ends = open_ends(grid)
    opened = open_branches(grid)

    def dead(name: str, el) -> bool:
        if name == "buses":
            return el.id not in alive
        if name == "lines":
            return ("line", el.id) in opened or not {el.from_bus, el.to_bus} <= alive
        if name == "transformers":
            return ("transformer", el.id) in opened or not {el.hv_bus, el.lv_bus} <= alive
        if name == "transformers3w":
            return len(set(connected_windings(el, ends)) & alive) < 2
        return el.bus not in alive

    changes = {}
    for name in ("buses", "lines", "transformers", "transformers3w", *_EQUIPMENT):
        items = getattr(grid, name)
        kept = [
            el.model_copy(update={"in_service": False}) if el.in_service and dead(name, el) else el
            for el in items
        ]
        if any(new is not old for new, old in zip(kept, items)):
            changes[name] = kept
    return grid.model_copy(update=changes) if changes else grid


def live_network(
    grid: VoltGrid,
    roots: Callable[[VoltGrid], Iterable[str]] = supply_buses,
    *,
    models_three_winding: bool = False,
) -> LiveNetwork:
    """Fuse ``grid`` and switch off whatever ``roots(fused grid)`` does not reach.

    The messages name the dead buses and the loads on them, and apart from them
    the buses and machines that another supply feeds.
    """
    fusion = fuse_buses(grid)
    work = switch_off_dead_parts(fusion.reduced_grid, roots(fusion.reduced_grid))
    alive = {b.id for b in work.buses if b.in_service}
    live = {b.id for b in grid.buses if b.in_service and fusion.bus_map[b.id] in alive}
    messages = []
    elsewhere = reachable_buses(grid, supply_buses(grid)) - live
    dead = [b.id for b in grid.buses if b.in_service and b.id not in live | elsewhere]
    if elsewhere:
        left_out = elsewhere | {g.id for g in grid.generators if g.in_service and g.bus in elsewhere}
        messages.append(
            f"Fed by another supply, not simulated ({len(left_out)}): {name_some(grid, left_out)}."
        )
    if dead:
        messages.append(no_supply_message(grid, dead))
    unserved = [
        ld.id
        for ld in (*grid.loads, *grid.motors)
        if ld.in_service and ld.bus not in live | elsewhere
    ]
    if unserved:
        messages.append(f"Loads without supply ({len(unserved)}): {name_some(grid, unserved)}.")
    if not models_three_winding and any(t3.in_service for t3 in work.transformers3w):
        messages.append("Three-winding transformers are not modelled in this study.")
    return LiveNetwork(grid=work, fusion=fusion, live=live, messages=messages, elsewhere=elsewhere)
