"""Time–current characteristic (TCC) coordination engine (A1).

Supports IEC 60255 inverse-time curves (standard/very/extremely inverse and
definite time) and IEEE C37.112 inverse-time curves (moderately/very/
extremely inverse), relay operating times at given fault currents, and
coordination margins (CTI) between upstream/downstream relay pairs.

Coordination assumption: for a three-phase fault at the downstream relay's
bus, each relay sees the fault current in its own circuit at its own nominal
voltage (or, when per-relay currents are omitted, the downstream busbar
current converted by the nominal voltage ratio for the upstream relay).
`margin_s = upstream_time - downstream_time` must be at least the pair's
`required_cti_s` (default 0.30 s). Two-phase faults (such as behind a
delta-star transformer, where one HV phase carries 1.15 times as much relative
current) are not covered.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Collection
from dataclasses import dataclass, field

from voltengine.cgm.models import Bus, Line, Relay, Switch, VoltGrid
from voltengine.solvers.bus_fusion import (
    connected_windings,
    fuse_buses,
    name_some,
    open_branches,
    open_ends,
    reachable_buses,
)
from voltengine.solvers.fault_shares import SupplyFaultCurrents, supply_fault_currents

NO_TRIP_TIME_S = 2.0  # Assumed clearing time when a supply relay does not trip (not a calculated time).
MAX_PICKUP_MULTIPLE = 20.0  # Engineering limit on inverse curves in arc-flash timing to avoid extrapolation.

# IEEE C37.112 coefficients: t = TMS * (A / (M**p - 1) + B)
_IEEE_COEFFS = {
    "ieee_moderately_inverse": (0.0515, 0.114, 0.02),
    "ieee_very_inverse": (19.61, 0.491, 2.0),
    "ieee_extremely_inverse": (28.2, 0.1217, 2.0),
}

SUPPORTED_CURVES = (
    "iec_standard_inverse",
    "iec_very_inverse",
    "iec_extremely_inverse",
    "definitive_time",
    "ieee_moderately_inverse",
    "ieee_very_inverse",
    "ieee_extremely_inverse",
)


def curve_time(curve: str, multiple_of_pickup: float, tms: float) -> float | None:
    """Operating time (s) for a multiple-of-pickup M; None when M <= 1 (no trip)."""
    if multiple_of_pickup <= 1.0:
        return None
    m = multiple_of_pickup
    if curve == "iec_standard_inverse":
        return tms * 0.14 / (m**0.02 - 1.0)
    if curve == "iec_very_inverse":
        return tms * 13.5 / (m - 1.0)
    if curve == "iec_extremely_inverse":
        return tms * 80.0 / (m**2 - 1.0)
    if curve == "definitive_time":
        return float(tms)
    if curve in _IEEE_COEFFS:
        a, b, p = _IEEE_COEFFS[curve]
        return tms * (a / (m**p - 1.0) + b)
    raise ValueError(f"unsupported relay curve: {curve!r} (supported: {', '.join(SUPPORTED_CURVES)})")


def pickup_secondary_a(relay: Relay) -> float:
    """Secondary-referred pickup setting implied by the primary pickup and CT ratio."""
    return relay.pickup_a * relay.ct_secondary_a / relay.ct_primary_a


def relay_operating_time(relay: Relay, fault_current_a: float) -> float | None:
    """Operating time at the relay's pickup multiple for a given fault current."""
    if fault_current_a <= 0:
        return None
    return curve_time(relay.curve, fault_current_a / relay.pickup_a, relay.tms)


@dataclass(frozen=True)
class _SupplyCircuit:
    eid: str
    kind: str
    label: str
    terminals: tuple[str, ...]
    g_terms: tuple[str, ...]
    sup_terms: tuple[str, ...]
    amps: dict[str, float]
    parallel: int
    is_gen: bool


def _label(item) -> str:
    name = (getattr(item, "name", "") or "").strip()
    return f"{name} ({item.id})" if name and name != item.id else item.id


def _supply_circuits(
    grid: VoltGrid,
    group: tuple[str, ...],
    shares: SupplyFaultCurrents,
    fault_bus: str,
    case: str,
) -> tuple[list[_SupplyCircuit], bool]:
    """Supply circuits feeding a fault at ``group``, with per-terminal currents (A)."""
    group_set = set(group)
    sources = [
        *(e for e in grid.external_grids if e.in_service),
        *(g for g in grid.generators if g.in_service),
    ]
    supplied = reachable_buses(grid, [s.bus for s in sources], without=group)
    ends, opened = open_ends(grid), open_branches(grid)

    branches: list[tuple[str, str, tuple[str, ...], int, str]] = [
        (ln.id, _label(ln), (ln.from_bus, ln.to_bus), ln.parallel, "line")
        for ln in grid.lines
        if ln.in_service and ("line", ln.id) not in opened
    ]
    branches += [
        (tr.id, _label(tr), (tr.hv_bus, tr.lv_bus), tr.parallel, "trafo")
        for tr in grid.transformers
        if tr.in_service and ("transformer", tr.id) not in opened
    ]
    branches += [
        (t3.id, _label(t3), tuple(connected_windings(t3, ends)), 1, "trafo3w")
        for t3 in grid.transformers3w
        if t3.in_service
    ]

    circuits: list[_SupplyCircuit] = []
    branch_sum = 0.0
    for eid, label, terms, parallel, kind in branches:
        unique_terms = tuple(dict.fromkeys(terms))
        g_terms = tuple(b for b in unique_terms if b in group_set)
        sup_terms = tuple(b for b in unique_terms if b in supplied)
        if not (g_terms and sup_terms):
            continue
        if kind == "trafo3w":
            # Only windings that reach a source outside this 3-winding transformer can feed the fault.
            without_t3 = grid.model_copy(
                update={"transformers3w": [t3 for t3 in grid.transformers3w if t3.id != eid]}
            )
            ext_supplied = reachable_buses(without_t3, [s.bus for s in sources], without=group)
            sup_terms = tuple(b for b in unique_terms if b in ext_supplied)
            if not sup_terms:
                continue
        par = max(int(parallel or 1), 1)
        amps = {b: shares.branch_a.get((eid, b), {}).get(fault_bus, 0.0) for b in unique_terms}
        circuits.append(
            _SupplyCircuit(
                eid=eid,
                kind=kind,
                label=label,
                terminals=unique_terms,
                g_terms=g_terms,
                sup_terms=sup_terms,
                amps=amps,
                parallel=par,
                is_gen=False,
            )
        )
        branch_sum += sum(amps[b] * par for b in g_terms)

    here_grids = [e for e in grid.external_grids if e.in_service and e.bus in group_set]
    here_gens = [g for g in grid.generators if g.in_service and g.bus in group_set]
    rest = max(shares.total_a.get(fault_bus, 0.0) - branch_sum, 0.0)
    scale_f = shares.scale.get(fault_bus, 1.0)
    bus_vn = {b.id: float(b.vn_kv) for b in grid.buses}

    # Use each external grid's own fault level capped at `rest` so a local generator does not inflate it.
    grid_currents = [
        ((e.s_sc_max_mva if case == "max" else e.s_sc_min_mva) or 0.0)
        * 1e3
        / (math.sqrt(3.0) * bus_vn[e.bus])
        * scale_f
        for e in here_grids
    ]
    grid_total = sum(grid_currents)
    if grid_total > rest and grid_total > 0.0:
        factor = rest / grid_total
        grid_currents = [c * factor for c in grid_currents]
        rem = 0.0
    else:
        rem = max(rest - grid_total, 0.0)

    for e, cur_a in zip(here_grids, grid_currents):
        circuits.append(
            _SupplyCircuit(
                eid=e.id,
                kind="ext_grid",
                label=_label(e),
                terminals=(e.bus,),
                g_terms=(e.bus,),
                sup_terms=(),
                amps={e.bus: cur_a},
                parallel=1,
                is_gen=False,
            )
        )

    gen_weights = [g.sn_mva / (g.xdss_pu or 0.2) for g in here_gens]
    w_sum = sum(gen_weights)
    for g, w in zip(here_gens, gen_weights):
        cur_a = (rem * w / w_sum) if w_sum > 0.0 else 0.0
        circuits.append(
            _SupplyCircuit(
                eid=g.id,
                kind="gen",
                label=_label(g),
                terminals=(g.bus,),
                g_terms=(g.bus,),
                sup_terms=(),
                amps={g.bus: cur_a},
                parallel=1,
                is_gen=True,
            )
        )

    has_gen_supply = any(
        g.in_service and (g.bus in group_set or g.bus in supplied) for g in grid.generators
    )
    return circuits, has_gen_supply


def _open_terminals(grid: VoltGrid, opened_terms: dict[str, set[str]]) -> VoltGrid:
    """Copy of ``grid`` once the breakers at ``opened_terms`` (element id -> buses) are open.

    A three-winding transformer loses only the listed windings, everything else is off as a whole.
    """
    if not opened_terms:
        return grid

    def off(items):
        return [e.model_copy(update={"in_service": False}) if e.id in opened_terms else e for e in items]

    windings = [
        Switch(
            id=f"__tcc_open_{t3.id}_{bus}",
            bus=bus,
            element_type="transformer3w",
            element=t3.id,
            closed=False,
        )
        for t3 in grid.transformers3w
        for bus in opened_terms.get(t3.id, ())
    ]
    return grid.model_copy(
        update={
            "lines": off(grid.lines),
            "transformers": off(grid.transformers),
            "external_grids": off(grid.external_grids),
            "generators": off(grid.generators),
            "switches": [*grid.switches, *windings],
        }
    )


def _without_relay(
    left: list[_SupplyCircuit], covered_terms: dict[str, set[str]], bus_vn: dict[str, float]
) -> list[str]:
    """Names of the supply circuits in ``left`` that no relay can clear."""
    names = []
    for c in left:
        cov = covered_terms[c.eid]
        bare = [b for b in c.sup_terms if b not in cov]
        if all(b in cov for b in c.g_terms) or (c.sup_terms and not bare):
            continue
        sides = ", ".join(f"{bus_vn[b]:g} kV" for b in bare)
        names.append(f"{c.label} ({sides} side)" if cov and bare else c.label)
    return names


def _feed_id(source_id: str) -> str:
    return f"__tcc_feed_{source_id}"


def _with_source_feeds(grid: VoltGrid, source_ids: Collection[str]) -> VoltGrid:
    """Copy of ``grid`` with a line of almost no impedance in front of the named sources.

    The short-circuit run gives currents of branches only; this line shows that of the source.
    """
    kv = {b.id: float(b.vn_kv) for b in grid.buses}
    buses, lines = list(grid.buses), list(grid.lines)

    def moved(items, rated_mva):
        out = []
        for e in items:
            if e.in_service and e.id in source_ids:
                fid, z_ohm = _feed_id(e.id), 1e-6 * kv[e.bus] ** 2 / rated_mva(e)
                bus = f"{fid}_bus"  # not the id of the line: ids must be unique
                buses.append(Bus(id=bus, vn_kv=kv[e.bus]))
                lines.append(
                    Line(
                        id=fid, from_bus=bus, to_bus=e.bus, length_km=1.0, r_ohm_per_km=z_ohm,
                        x_ohm_per_km=z_ohm, max_i_ka=1.0, endtemp_degree=20.0,
                    )
                )
                # Behind the line a generator is no longer at its unit transformer, so it counts as a plain one.
                tags = {k: v for k, v in e.tags.items() if k != "power_station_trafo"}
                e = e.model_copy(update={"bus": bus, "tags": tags})
            out.append(e)
        return out

    grids = moved(grid.external_grids, lambda e: e.s_sc_max_mva or e.s_sc_min_mva or 1e3)
    gens = moved(grid.generators, lambda g: g.sn_mva)
    return grid.model_copy(
        update={"buses": buses, "lines": lines, "external_grids": grids, "generators": gens}
    )


def _relay_current_a(shares: SupplyFaultCurrents, eid: str, bus: str, fault_bus: str) -> float:
    """Current of line, transformer or source ``eid`` at ``bus`` for a fault at ``fault_bus``."""
    row = shares.branch_a.get((_feed_id(eid), bus)) or shares.branch_a.get((eid, bus), {})
    return row.get(fault_bus, 0.0)


def _shares_after_first_trips(
    grid: VoltGrid,
    group: tuple[str, ...],
    fault_bus: str,
    shares: SupplyFaultCurrents,
    tripping: list[tuple],
    upstream: list[tuple],
    circuits: list[_SupplyCircuit],
    ratio: float,
    breaker_time_s: float,
    run: Callable[[dict[str, set[str]]], SupplyFaultCurrents],
    case: str,
) -> tuple[list[tuple], dict[str, float], set[str], set[str]]:
    """Correct relays that see less current once a faster relay has opened part of the supply.

    ``tripping`` are the relays on the circuits that end at the fault, ``upstream`` those further
    away. Among the circuits at the fault only a three-winding unit can take current away from the
    other relays, whichever winding opens: removing any other circuit raises the current in the
    rest. Returns the relays that still trip, the current of those that no longer do, the ids of the delayed ones and those of
    the upstream relays that opened first. A delayed relay is taken to start again when the
    breaker opens, which is an upper limit.
    """
    relays = {r.id: r for r in grid.relays}
    windings = {(c.eid, b) for c in circuits if c.kind == "trafo3w" for b in (*c.g_terms, *c.sup_terms)}
    far = {t[1] for t in upstream}
    first = {t[1]: t for t in tripping}
    at_current = {t[1]: t[0] for t in (*tripping, *upstream)}
    pending, done = sorted([*tripping, *upstream], key=lambda t: t[0]), []
    lost: dict[str, float] = {}
    delayed: set[str] = set()
    opened: dict[str, set[str]] = {}
    far_opened: list[tuple] = []
    left: set[tuple[str, str]] = set()
    while pending:
        trip = pending.pop(0)
        t_trip, trip_id, _i, eid, term, certain = trip
        if trip_id not in far:
            done.append(trip)
        if not certain:
            continue
        t_open = t_trip + breaker_time_s
        waiting = any(t[0] > t_open and t[1] not in far for t in pending)
        if trip_id in far and not (waiting or lost):
            continue
        opened.setdefault(eid, set()).add(term)
        if trip_id in far:
            far_opened.append(trip)
        if (trip_id not in far and (eid, term) not in windings) or not (waiting or lost):
            continue
        left = {
            (c.eid, b)
            for c in _supply_circuits(_open_terminals(grid, opened), group, shares, fault_bus, case)[0]
            for b in (*c.g_terms, *c.sup_terms)
        }
        reduced = run(opened) if left else None
        if reduced is not None:
            # A unit cut off from the fault busbar can still feed it through a parallel one.
            left |= {
                (t[3], t[4])
                for t in pending
                if (t[3], t[4]) in windings
                and t[3] in opened
                and t[4] not in opened[t[3]]
                and (reduced.error is not None or _relay_current_a(reduced, t[3], t[4], fault_bus) > 1.0)
            }
        still = []
        for t in pending:
            t_old, rid, _i, e, b, sure = t
            if rid in far:
                if reduced is None:
                    continue
            elif (e, b) not in left:
                still.append(first[rid])  # Nothing feeds the arc through it any more.
                delayed.discard(rid)
                if trip_id in far and t_trip > first[rid][0] and trip not in done:
                    done.append(trip)  # The arc lasts until this relay opens.
                continue
            if t_old <= t_open:
                still.append(t)
                continue
            if reduced.error is not None:
                still.append(t)
                if rid not in far:
                    delayed.add(rid)
                continue
            i_new = _relay_current_a(reduced, e, b, fault_bus) * ratio
            relay = relays[rid]
            t_new = relay_operating_time(relay, min(i_new, MAX_PICKUP_MULTIPLE * relay.pickup_a))
            if t_new is None:
                if rid not in far:
                    lost[rid] = i_new
                    delayed.discard(rid)
            elif t_new > at_current[rid] * 1.001:
                at_current[rid] = t_new
                still.append((t_open + t_new, rid, i_new, e, b, sure))
                if rid not in far:
                    delayed.add(rid)
            else:
                still.append(t)
        pending = sorted(still, key=lambda t: t[0])
    if lost and not any(first[rid][3:5] in left for rid in lost):
        # The upstream relays have cut the whole supply through the lost ones and set the time.
        done.extend(t for t in far_opened if t not in done)
    return done, lost, delayed, {t[1] for t in far_opened} if lost or delayed else set()


def _inverter_infeed_a(grid: VoltGrid, group: tuple[str, ...], vn_kv: float) -> float:
    """Upper limit (no impedance in between) of the current from inverters that reach ``group``."""
    if vn_kv <= 0.0:
        return 0.0
    left = reachable_buses(grid, group)
    mva = sum(
        sg.k_sc * sg.sn_mva
        for sg in grid.static_generators
        if sg.in_service and sg.sn_mva and sg.bus in left
    )
    mva += sum(
        1.2 * st.sn_mva for st in grid.storages if st.in_service and st.sn_mva and st.bus in left
    )
    return mva * 1e3 / (math.sqrt(3.0) * vn_kv)


def _unrated_inverters(grid: VoltGrid, group: tuple[str, ...]) -> list[str]:
    """Names of the inverters that reach ``group`` and have no rated power."""
    left = reachable_buses(grid, group)
    return [
        _label(u)
        for u in (*grid.static_generators, *grid.storages)
        if u.in_service and not u.sn_mva and u.bus in left
    ]


def clearing_times_from_relays(
    grid: VoltGrid,
    bolted_a: dict[str, float],
    arcing_a: dict[str, tuple[float, ...]],
    breaker_time_s: float = 0.05,
    *,
    default_time_s: float = 0.2,
    max_exposure_s: float | None = None,
    entered: Collection[str] = (),
    messages: list[str] | None = None,
    standard: str | None = None,
    case: str = "max",
    breaker_time_assumed: bool = False,
) -> dict[str, list[dict]]:
    """Per-bus arc-flash clearing times derived from TCC curves at each relay's share of arcing current.

    For each fault bus in ``arcing_a``, returns a list of dicts (one per arcing
    current case in ``arcing_a[bus]``) with ``time_s``, ``relay_time_s``,
    ``relay_current_a``, ``breaker_time_s``, ``relay_id``, ``source``
    (``"tcc"`` or ``"assumed"``), and ``exposure_limited``.

    Buses with no relay on any incoming supply are omitted (caller uses
    ``default_time_s``). ``messages`` receives warnings ordered by importance,
    grouped by reason with ``name_some``. Buses in ``entered`` are not named.
    """
    if breaker_time_s < 0:
        raise ValueError("breaker_time_s must be non-negative")
    if default_time_s <= 0:
        raise ValueError("default_time_s must be positive")
    if max_exposure_s is not None and max_exposure_s <= 0:
        raise ValueError("max_exposure_s must be positive")

    entered_set = set(entered)
    if not arcing_a:
        return {}
    if not grid.relays:
        if messages is not None:
            shown = [b for b in arcing_a if b not in entered_set]
            if shown:
                messages.append(
                    f"{name_some(grid, shown)}: no relay on an incoming supply, so the default "
                    f"clearing time of {default_time_s:g} s is used. The real time and the arc "
                    "energy can be higher. Enter the clearing time."
                )
        return {}

    shares = supply_fault_currents(grid, standard=standard, case=case)
    if shares.error is not None:
        if messages is not None:
            shown = [b for b in arcing_a if b not in entered_set]
            if shown:
                messages.append(
                    f"{name_some(grid, shown)}: relay clearing times could not be calculated "
                    f"({shares.error}), so the default clearing time of {default_time_s:g} s is "
                    "used. The real time and the arc energy can be higher. Enter the clearing time."
                )
        return {}

    fusion = fuse_buses(grid)
    bus_vn = {b.id: float(b.vn_kv) for b in grid.buses}

    circuit_terms: dict[str, tuple[str, tuple[str, ...]]] = {}
    for ln in grid.lines:
        circuit_terms[ln.id] = (_label(ln), (ln.from_bus, ln.to_bus))
    for tr in grid.transformers:
        circuit_terms[tr.id] = (_label(tr), (tr.hv_bus, tr.lv_bus))
    for t3 in grid.transformers3w:
        circuit_terms[t3.id] = (_label(t3), (t3.hv_bus, t3.mv_bus, t3.lv_bus))
    for eg in grid.external_grids:
        circuit_terms[eg.id] = (_label(eg), (eg.bus,))
    for gen in grid.generators:
        circuit_terms[gen.id] = (_label(gen), (gen.bus,))

    other_elements: dict[str, str] = {}
    for el in grid.all_elements():
        if el.id not in circuit_terms:
            other_elements[el.id] = _label(el)

    eligible_relays: list[Relay] = []
    left_out_msgs: list[str] = []
    left_out_ids: set[str] = set()
    for relay in grid.relays:
        if relay.element is None:
            eligible_relays.append(relay)
            continue
        if relay.element in circuit_terms:
            c_label, terms = circuit_terms[relay.element]
            r_group = fusion.bus_map.get(relay.bus, relay.bus)
            term_groups = {fusion.bus_map.get(b, b) for b in terms}
            if r_group not in term_groups:
                left_out_ids.add(relay.id)
                left_out_msgs.append(
                    f"Relay {_label(relay)} is left out: {c_label} does not end at its busbar."
                )
                continue
            eligible_relays.append(relay)
        else:
            left_out_ids.add(relay.id)
            el_label = other_elements.get(relay.element, relay.element)
            left_out_msgs.append(
                f"Relay {_label(relay)} is left out: {el_label} is not a supply line, transformer or source."
            )

    relays_by_id = {r.id: r for r in grid.relays}
    used_relays: set[str] = set()
    out: dict[str, list[dict]] = {}

    # Message buckets grouped by reason (key -> list of bus_ids)
    no_trip_buckets: dict[tuple[str, int, int], list[str]] = {}
    missing_relay_buckets: dict[tuple[str, float], list[str]] = {}
    gen_buses: list[str] = []
    inv_buses: list[str] = []
    unrated_buckets: dict[str, list[str]] = {}
    delayed_buckets: dict[tuple[str, float], list[str]] = {}
    after_opening: dict[tuple, SupplyFaultCurrents] = {}

    source_ids = {s.id for s in (*grid.external_grids, *grid.generators)}
    feeds_grid = _with_source_feeds(grid, {r.element for r in eligible_relays} & source_ids)

    def shares_after(opened: dict[str, set[str]]) -> SupplyFaultCurrents:
        key = tuple(sorted((eid, tuple(sorted(terms))) for eid, terms in opened.items()))
        if key not in after_opening:
            after_opening[key] = supply_fault_currents(
                _open_terminals(feeds_grid, opened), standard=standard, case=case
            )
        return after_opening[key]

    unstated_buckets: dict[str, list[str]] = {}
    parallel_buckets: dict[tuple[str, int], list[str]] = {}
    default_buses: list[str] = []
    limited_buckets: dict[float, list[str]] = {}
    above_2s_buckets: dict[float, list[str]] = {}

    for fault_bus, ia_tuple in arcing_a.items():
        rep = fusion.bus_map.get(fault_bus, fault_bus)
        group = fusion.groups.get(rep, (fault_bus,))
        circuits, has_gen_supply = _supply_circuits(grid, group, shares, fault_bus, case)

        attached: dict[str, list[tuple[Relay, str, float, bool]]] = {c.eid: [] for c in circuits}
        covered_terms: dict[str, set[str]] = {c.eid: set() for c in circuits}

        for relay in eligible_relays:
            if relay.element is not None:
                for c in circuits:
                    if c.eid != relay.element:
                        continue
                    term = (
                        relay.bus
                        if relay.bus in c.terminals
                        else next(
                            (
                                b
                                for b in c.terminals
                                if fusion.bus_map.get(b) == fusion.bus_map.get(relay.bus)
                            ),
                            None,
                        )
                    )
                    if term is not None and (term in c.g_terms or term in c.sup_terms):
                        attached[c.eid].append((relay, term, c.amps.get(term, 0.0), True))
                        covered_terms[c.eid].add(term)
                        used_relays.add(relay.id)
            else:
                candidates = [c for c in circuits if relay.bus in c.g_terms]
                if len(candidates) == 1:
                    chosen = candidates[0]
                    attached[chosen.eid].append((relay, relay.bus, chosen.amps.get(relay.bus, 0.0), False))
                    covered_terms[chosen.eid].add(relay.bus)
                    used_relays.add(relay.id)
                elif len(candidates) > 1:
                    chosen = min(candidates, key=lambda c: c.amps.get(relay.bus, 0.0))
                    attached[chosen.eid].append((relay, relay.bus, chosen.amps.get(relay.bus, 0.0), False))
                    covered_terms[chosen.eid].add(relay.bus)
                    used_relays.add(relay.id)

        attached_items = [
            (c, relay, term, cur_a, certain)
            for c in circuits
            for relay, term, cur_a, certain in attached[c.eid]
        ]
        if not attached_items:
            if fault_bus not in entered_set:
                default_buses.append(fault_bus)
            continue

        here = {relay.id for _c, relay, _t, _a, _s in attached_items}
        far_relays: list[tuple[Relay, str, float]] = []
        for relay in eligible_relays:
            if relay.element is None or relay.id in here:
                continue
            term = next(
                (
                    b
                    for b in sorted(circuit_terms[relay.element][1], key=lambda b: b != relay.bus)
                    if fusion.bus_map.get(b, b) == fusion.bus_map.get(relay.bus, relay.bus)
                ),
                relay.bus,
            )
            full = shares_after({}) if relay.element in source_ids else shares
            if (cur_a := _relay_current_a(full, relay.element, term, fault_bus)) > 0.0:
                far_relays.append((relay, term, cur_a))

        unstated_labels: list[str] = []
        parallel_labels: list[tuple[str, int]] = []
        for c in circuits:
            if c.parallel > 1:
                parallel_labels.append((c.label, c.parallel))
            for relay, _term, _amp, certain in attached[c.eid]:
                if not certain:
                    unstated_labels.append(_label(relay))

        ib_a = float(bolted_a.get(fault_bus, 0.0))
        static_assumed = bool(unstated_labels or parallel_labels or has_gen_supply)
        large_inverters = False

        case_rows: list[dict] = []
        prev_time_s: float | None = None
        bus_no_trip_keys: list[tuple[str, int, int]] = []
        uncovered_labels: list[str] = []
        unrated_labels: list[str] = []
        delayed_labels: list[str] = []
        max_unclipped_t = 0.0
        max_limited_from = 0.0
        max_above_2s = 0.0

        for ia in ia_tuple:
            r_c = (float(ia) / ib_a) if ib_a > 0.0 else 1.0
            tripping: list[tuple[float, str, float, str, str, bool]] = []
            non_tripping: list[tuple[str, float, float, str, str, str]] = []
            for c, relay, term, cur_a, certain in attached_items:
                i_arc = cur_a * r_c
                i_eff = min(i_arc, MAX_PICKUP_MULTIPLE * relay.pickup_a)
                t_rel = relay_operating_time(relay, i_eff)
                if t_rel is not None and math.isfinite(t_rel):
                    tripping.append((t_rel, relay.id, i_arc, c.eid, term, certain))
                else:
                    non_tripping.append((relay.id, i_arc, relay.pickup_a, _label(relay), c.eid, term))

            all_tripping = {t[1]: t for t in tripping}
            upstream = []
            for relay, term, cur_a in far_relays:
                i_arc = cur_a * r_c
                t_rel = relay_operating_time(relay, min(i_arc, MAX_PICKUP_MULTIPLE * relay.pickup_a))
                if t_rel is not None and math.isfinite(t_rel):
                    upstream.append((t_rel, relay.id, i_arc, relay.element, term, True))
            tripping, lost, delayed, first_open = _shares_after_first_trips(
                grid, group, fault_bus, shares, tripping, upstream, circuits, r_c, breaker_time_s,
                shares_after, case,
            )
            used_relays |= first_open
            for rid, i_low in lost.items():
                relay = relays_by_id[rid]
                non_tripping.append((rid, i_low, relay.pickup_a, _label(relay), *all_tripping[rid][3:5]))

            tripping_terms: dict[str, set[str]] = {}
            for _t, _rid, _ia, eid, term, certain in tripping:
                if certain:
                    tripping_terms.setdefault(eid, set()).add(term)

            # Only what still reaches the fault after these relays have opened can prolong the arc.
            open_grid = _open_terminals(grid, tripping_terms)
            left = (
                _supply_circuits(open_grid, group, shares, fault_bus, case)[0]
                if tripping_terms
                else circuits
            )
            left_terms = {c.eid: {*c.g_terms, *c.sup_terms} for c in left}
            rem_uncovered = _without_relay(left, covered_terms, bus_vn)
            rem_non_tripping = [nt for nt in non_tripping if nt[5] in left_terms.get(nt[4], ())]
            inverters_left = (
                0.0 < 0.05 * ib_a < _inverter_infeed_a(open_grid, group, bus_vn.get(fault_bus, 0.0))
            )
            large_inverters = large_inverters or inverters_left
            unrated = _unrated_inverters(open_grid, group)
            unrated_labels.extend(unrated)
            uncovered_labels.extend(rem_uncovered)

            if tripping:
                slowest_t, slowest_id, slowest_i = max(
                    ((t, rid, i_arc) for t, rid, i_arc, _e, _tm, _cert in tripping),
                    key=lambda x: x[0],
                )
                t_known = slowest_t + breaker_time_s
                if slowest_id in delayed:
                    delayed_labels.append(_label(relays_by_id[slowest_id]))
            else:
                slowest_t, slowest_id, slowest_i = None, None, None
                t_known = 0.0

            if rem_non_tripping:
                delayed_labels.extend(nt[3] for nt in rem_non_tripping if nt[0] in lost)
                nt_id, nt_i, _nt_p, _nt_label, _eid, _term = rem_non_tripping[0]
                time_s = max(t_known, float(default_time_s), NO_TRIP_TIME_S)
                source = "assumed"
                relay_id = nt_id
                relay_time_s = None
                relay_current_a = nt_i
                bus_no_trip_keys = [
                    (label, round(i), round(p))
                    for _id, i, p, label, _e, _tm in rem_non_tripping
                ]
            elif static_assumed or rem_uncovered or inverters_left or unrated or slowest_id in delayed:
                time_s = max(t_known, float(default_time_s))
                source = "assumed"
                relay_id = slowest_id
                relay_time_s = slowest_t
                relay_current_a = slowest_i
            else:
                time_s = t_known
                source = "tcc"
                relay_id = slowest_id
                relay_time_s = slowest_t
                relay_current_a = slowest_i

            if prev_time_s is not None:
                time_s = max(time_s, prev_time_s)
            prev_time_s = time_s
            max_unclipped_t = max(max_unclipped_t, time_s)

            exposure_limited = False
            if max_exposure_s is not None and time_s > max_exposure_s:
                max_limited_from = max(max_limited_from, time_s)
                time_s = float(max_exposure_s)
                exposure_limited = True
            elif max_exposure_s is None and time_s > 2.0:
                max_above_2s = max(max_above_2s, time_s)

            case_rows.append(
                {
                    "time_s": time_s,
                    "relay_time_s": relay_time_s,
                    "relay_current_a": relay_current_a,
                    "breaker_time_s": breaker_time_s,
                    "relay_id": relay_id,
                    "source": source,
                    "exposure_limited": exposure_limited,
                }
            )

        out[fault_bus] = case_rows
        if fault_bus not in entered_set:
            for key in dict.fromkeys(bus_no_trip_keys):
                no_trip_buckets.setdefault(key, []).append(fault_bus)
            for c_label in dict.fromkeys(uncovered_labels):
                missing_relay_buckets.setdefault((c_label, round(max_unclipped_t, 3)), []).append(fault_bus)
            if has_gen_supply:
                gen_buses.append(fault_bus)
            if large_inverters:
                inv_buses.append(fault_bus)
            for i_label in dict.fromkeys(unrated_labels):
                unrated_buckets.setdefault(i_label, []).append(fault_bus)
            for r_label in dict.fromkeys(delayed_labels):
                delayed_buckets.setdefault((r_label, round(max_unclipped_t, 3)), []).append(fault_bus)
            for r_label in dict.fromkeys(unstated_labels):
                unstated_buckets.setdefault(r_label, []).append(fault_bus)
            for c_label, n_par in dict.fromkeys(parallel_labels):
                parallel_buckets.setdefault((c_label, n_par), []).append(fault_bus)
            if max_limited_from > 0.0:
                limited_buckets.setdefault(round(max_limited_from, 3), []).append(fault_bus)
            if max_above_2s > 0.0:
                above_2s_buckets.setdefault(round(max_above_2s, 3), []).append(fault_bus)

    if messages is not None:
        for (r_label, cur_a, pick_a), buses in no_trip_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: relay {r_label} does not trip at its part of the "
                f"arcing current ({cur_a} A, pickup {pick_a} A). {NO_TRIP_TIME_S:g} s is assumed "
                "as a placeholder and is not a calculated time; the arc can last longer. "
                "Enter the clearing time."
            )
        for (r_label, t_val), buses in delayed_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: relay {r_label} sees less current once a faster relay has "
                "opened another part of the supply, so it is slower or does not "
                f"trip. {t_val:.3g} s is assumed. Enter the clearing time."
            )
        for (c_label, t_val), buses in missing_relay_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: no relay on the supply through {c_label}, so "
                f"{t_val:.3g} s is assumed. The real time can be longer. Enter the clearing time."
            )
        if gen_buses:
            messages.append(
                f"{name_some(grid, gen_buses)}: a generator feeds the fault and its current falls "
                "with time, so the relay can be slower or may not trip at all. Enter the clearing time."
            )
        if inv_buses:
            messages.append(
                f"{name_some(grid, inv_buses)}: inverters can feed the fault with more than 5 % of its "
                "current and have no clearing time. Enter the clearing time."
            )
        for i_label, buses in unrated_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: the rated power of {i_label} is missing, so its part of the "
                "fault current is not known and the clearing time is assumed. Enter the rated power."
            )
        for r_label, buses in unstated_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: relay {r_label} does not say which circuit it is on. "
                "It is taken as the relay of the supply; if it is a feeder relay the real time "
                "can be longer. Set its circuit. Enter the clearing time."
            )
        for (c_label, n_par), buses in parallel_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: {c_label} has {n_par} parallel circuits; the relay is "
                "taken to measure one of them. Enter the clearing time."
            )
        if default_buses:
            messages.append(
                f"{name_some(grid, default_buses)}: no relay on an incoming supply, so the default "
                f"clearing time of {default_time_s:g} s is used. The real time and the arc energy "
                "can be higher. Enter the clearing time."
            )
        for unclipped_t, buses in limited_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: clearing time of {unclipped_t:.3g} s was limited to "
                f"the exposure limit of {max_exposure_s:g} s."
            )
        for t_val, buses in above_2s_buckets.items():
            messages.append(
                f"{name_some(grid, buses)}: derived clearing time is {t_val:.3g} s (above 2 s); "
                "an exposure limit option is available if a person can leave the arc."
            )

        messages.extend(left_out_msgs)
        unused_labels = [
            _label(r) for r in grid.relays if r.id not in used_relays and r.id not in left_out_ids
        ]
        if unused_labels:
            shown_relays = ", ".join(unused_labels[:5])
            if len(unused_labels) > 5:
                shown_relays += f" and {len(unused_labels) - 5} more"
            messages.append(f"Relays not used for arc flash: {shown_relays}.")

        if any(bus_id not in entered_set for bus_id in out):
            messages.append(
                "Relays are taken as phase overcurrent relays. An earth-fault relay does not "
                "see a three-phase arc."
            )
            level = "maximum" if case == "max" else "minimum"
            messages.append(
                f"Relay times are for the {level} fault level only. A lower fault current can "
                "make a relay slower or stop it from tripping; run the other level too."
            )
            messages.append(
                "An arc on the supply side of an incoming breaker in the same switchgear is not "
                "cleared by that incomer relay; check the upstream protection."
            )
            if breaker_time_assumed:
                messages.append("A breaker opening time of 0.05 s is assumed.")
            motors = any(m.in_service for m in grid.motors)
            storages = any(st.in_service for st in grid.storages)
            inverters = storages or any(sg.in_service for sg in grid.static_generators)
            if case == "min" and standard != "ANSI_C37":  # IEC 60909 leaves them out
                if motors or inverters:
                    messages.append(
                        "Motors and inverters are not counted in the minimum fault current or in "
                        "the arc energy."
                    )
            else:
                if motors:
                    messages.append(
                        "Motors are counted in the arc energy for the whole time, "
                        "but not in the relay currents, because their current falls quickly."
                    )
                if inverters:
                    messages.append("Inverters are not counted in the relay currents.")
                if storages and standard != "ANSI_C37":
                    messages.append(
                        "Storages are not counted in the fault current or in the arc energy."
                    )

    return out


def _curve_points(relay: Relay, fault_current_a: float | None) -> list[dict]:
    """Log-spaced (current, time) points for plotting one relay curve."""
    hi_multiple = 20.0
    if fault_current_a:
        hi_multiple = max(hi_multiple, (fault_current_a * 1.25) / relay.pickup_a)
    points: list[dict] = []
    for i in range(41):
        multiple = 1.05 * (hi_multiple / 1.05) ** (i / 40.0)
        t = curve_time(relay.curve, multiple, relay.tms)
        if t is not None and math.isfinite(t):
            points.append({"current_a": round(relay.pickup_a * multiple, 3), "time_s": round(t, 6)})
    return points


@dataclass(frozen=True)
class RelayFaultCurrents:
    """Fault currents seen by each relay in coordination pairs and at its own busbar."""

    pairs: dict[str, tuple[float | None, float | None, list[str]]] = field(default_factory=dict)
    own: dict[str, float | None] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)


_TWO_PHASE_PAIR_MSG = (
    "Only three-phase faults are checked. For a two-phase fault behind a delta-star "
    "transformer one phase on the high-voltage side carries 1.15 times as much relative "
    "current, so the upstream relay can be faster than shown. This is not covered; leave "
    "extra margin."
)
_BUS_CURRENT_MSG = (
    "Each relay is taken to carry the whole busbar current, converted by the voltage ratio. "
    "The shares of parallel supplies are not calculated."
)
_MOTOR_PAIR_MSG = (
    "Motor current is counted for the relay of an outgoing circuit, but not for a relay on a supply."
)
_INVERTER_PAIR_MSG = (
    "Inverter current is counted for the relay of an outgoing circuit, but not for a relay on a supply."
)


def _no_current_message(upstream: Relay, downstream: Relay, fault_bus: Bus) -> str:
    return (
        f"Relay {_label(upstream)} sees no current for a fault at {_label(fault_bus)}, "
        f"so it cannot back up relay {_label(downstream)}."
    )


def _switch_message(relay: Relay, label: str) -> str:
    return (
        f"Relay {_label(relay)} is not checked: {label} is a switch, and the current through a "
        "switch is not calculated. Set the line, transformer or source that the relay measures."
    )


def _resolve_terminal(bus_id: str, terms: tuple[str, ...], bus_map: dict[str, str]) -> str | None:
    """Return ``bus_id`` if it is a terminal in ``terms``, else a terminal in its fused busbar group."""
    if bus_id in terms:
        return bus_id
    r_group = bus_map.get(bus_id, bus_id)
    return next((b for b in terms if bus_map.get(b, b) == r_group), None)


def _circuit_info(
    grid: VoltGrid,
) -> tuple[
    dict[str, tuple[str, str, tuple[str, ...], bool, int]],
    dict[str, tuple[str, tuple[str, ...]]],
]:
    """Index supply-capable circuits and other grid elements by id for relay lookup."""
    circuit_terms: dict[str, tuple[str, str, tuple[str, ...], bool, int]] = {}
    for ln in grid.lines:
        circuit_terms[ln.id] = (
            "line",
            _label(ln),
            (ln.from_bus, ln.to_bus),
            ln.in_service,
            max(int(ln.parallel or 1), 1),
        )
    for tr in grid.transformers:
        circuit_terms[tr.id] = (
            "transformer",
            _label(tr),
            (tr.hv_bus, tr.lv_bus),
            tr.in_service,
            max(int(tr.parallel or 1), 1),
        )
    for t3 in grid.transformers3w:
        circuit_terms[t3.id] = (
            "transformer3w",
            _label(t3),
            (t3.hv_bus, t3.mv_bus, t3.lv_bus),
            t3.in_service,
            1,
        )
    for eg in grid.external_grids:
        circuit_terms[eg.id] = ("ext_grid", _label(eg), (eg.bus,), eg.in_service, 1)
    for gen in grid.generators:
        circuit_terms[gen.id] = ("gen", _label(gen), (gen.bus,), gen.in_service, 1)

    other_elements: dict[str, tuple[str, tuple[str, ...]]] = {}
    for el in grid.all_elements():
        if el.id in circuit_terms:
            continue
        if isinstance(el, Switch) and el.element_type == "bus":
            terms: tuple[str, ...] = (el.bus, el.element)
        elif hasattr(el, "bus"):
            terms = (el.bus,)
        elif hasattr(el, "ac_bus"):
            terms = (el.ac_bus,)
        else:
            terms = ()
        other_elements[el.id] = (_label(el), terms)

    return circuit_terms, other_elements


def pair_fault_currents(
    grid: VoltGrid,
    fault_currents_a: dict[str, float] | None,
    *,
    standard: str | None = None,
    case: str = "max",
) -> RelayFaultCurrents:
    """Resolve per-relay primary fault currents (A) for a 3-phase fault at each downstream bus."""
    fault_currents_a = fault_currents_a or {}
    if not grid.relays:
        return RelayFaultCurrents()

    source_ids = {s.id for s in (*grid.external_grids, *grid.generators)}
    feeds_grid = _with_source_feeds(grid, {r.element for r in grid.relays} & source_ids)
    shares = supply_fault_currents(feeds_grid, standard=standard, case=case)

    fusion = fuse_buses(grid)
    ends = open_ends(grid)
    opened = open_branches(grid)
    bus_by_id = {b.id: b for b in grid.buses}
    bus_vn = {b.id: float(b.vn_kv) for b in grid.buses}
    circuit_terms, other_elements = _circuit_info(grid)
    switch_ids = {sw.id for sw in grid.switches}
    inverter_ids = {u.id for u in (*grid.static_generators, *grid.storages)}

    supply_cache: dict[str, list[_SupplyCircuit]] = {}
    reach_cache: dict[str, set[str]] = {}

    def _supply_for(fault_bus: str) -> list[_SupplyCircuit]:
        if fault_bus not in supply_cache:
            rep = fusion.bus_map.get(fault_bus, fault_bus)
            group = fusion.groups.get(rep, (fault_bus,))
            supply_cache[fault_bus] = _supply_circuits(grid, group, shares, fault_bus, case)[0]
        return supply_cache[fault_bus]

    def _reachable_from(fault_bus: str) -> set[str]:
        if fault_bus not in reach_cache:
            reach_cache[fault_bus] = reachable_buses(grid, [fault_bus])
        return reach_cache[fault_bus]

    def _bus_current(fault_bus: str) -> float | None:
        val = fault_currents_a.get(fault_bus)
        if val is None:
            return None
        fval = float(val)
        return fval if math.isfinite(fval) and fval > 0.0 else None

    def _downstream_current(
        relay: Relay, fault_bus: str, fault_a: float
    ) -> tuple[float | None, list[str]]:
        if relay.element is None:
            return (
                fault_a,
                [
                    f"Relay {_label(relay)} does not say which circuit it is on. "
                    "It is taken as the relay of an outgoing circuit, which carries the whole "
                    "fault current. Set its circuit."
                ],
            )
        if relay.element in circuit_terms:
            kind, c_label, terms, in_service, parallel = circuit_terms[relay.element]
            terminal = _resolve_terminal(relay.bus, terms, fusion.bus_map)
            if terminal is None:
                return (
                    None,
                    [f"Relay {_label(relay)} is not checked: circuit {c_label} does not end at its busbar."],
                )
            if not in_service or (kind, relay.element, terminal) in ends:
                return (
                    None,
                    [
                        f"Relay {_label(relay)} is not checked: circuit {c_label} is out of service "
                        "or open at its busbar."
                    ],
                )
            is_supply = any(
                c.eid == relay.element and (terminal in c.g_terms or terminal in c.sup_terms)
                for c in _supply_for(fault_bus)
            )
            if is_supply:
                if shares.error is not None:
                    return fault_a * bus_vn[fault_bus] / bus_vn[relay.bus], []
                cur_a = _relay_current_a(shares, relay.element, terminal, fault_bus)
                msgs = (
                    [
                        f"{c_label} has {parallel} parallel circuits. Relay {_label(relay)} is "
                        "taken to measure one of them, which is the safe side for the relay that "
                        "must trip first."
                    ]
                    if parallel > 1 and cur_a > 0.0
                    else []
                )
                # A ring cable or a feeder with a generator behind it can be meant as an outgoing circuit.
                others_a = fault_a - cur_a * parallel
                if others_a > 1.05 * cur_a * parallel:
                    msgs.append(
                        f"Relay {_label(relay)} is read at the {cur_a:.0f} A that {c_label} feeds "
                        f"into the busbar. For a fault on {c_label} itself the rest of the network "
                        f"gives up to about {others_a:.0f} A, which is not checked."
                    )
                return cur_a, msgs
            return fault_a, []

        el_label, terms = other_elements.get(relay.element, (relay.element, ()))
        if relay.element in switch_ids:
            return None, [_switch_message(relay, el_label)]
        if _resolve_terminal(relay.bus, terms, fusion.bus_map) is None:
            return (
                None,
                [f"Relay {_label(relay)} is not checked: circuit {el_label} does not end at its busbar."],
            )
        return fault_a, []

    def _upstream_current(
        upstream: Relay, downstream: Relay, fault_bus: str, fault_a: float
    ) -> tuple[float | None, list[str]]:
        no_cur_msg = _no_current_message(upstream, downstream, bus_by_id[fault_bus])
        if upstream.element is None:
            if upstream.bus not in _reachable_from(fault_bus):
                return 0.0, [no_cur_msg]
            return (
                fault_a * bus_vn[fault_bus] / bus_vn[upstream.bus],
                [
                    f"Relay {_label(upstream)} does not say which circuit it is on. "
                    "It is taken to carry the whole fault current. Set its circuit."
                ],
            )
        if upstream.element in circuit_terms:
            kind, c_label, terms, in_service, parallel = circuit_terms[upstream.element]
            terminal = _resolve_terminal(upstream.bus, terms, fusion.bus_map)
            if terminal is None:
                return (
                    None,
                    [f"Relay {_label(upstream)} is not checked: circuit {c_label} does not end at its busbar."],
                )
            if shares.error is not None:
                is_open = (
                    not in_service
                    or (kind, upstream.element, terminal) in ends
                    or (kind in ("line", "transformer") and (kind, upstream.element) in opened)
                )
                if is_open or upstream.bus not in _reachable_from(fault_bus):
                    return 0.0, [no_cur_msg]
                return fault_a * bus_vn[fault_bus] / bus_vn[upstream.bus], []
            # One relay per circuit or one for all is not known: all is the faster, so the safe one here.
            cur_a = _relay_current_a(shares, upstream.element, terminal, fault_bus) * parallel
            if cur_a < 1.0:
                return 0.0, [no_cur_msg]
            msgs = (
                [
                    f"{c_label} has {parallel} parallel circuits. Relay {_label(upstream)} is "
                    "taken to measure all of them together, which is the safe side for a backup relay."
                ]
                if parallel > 1
                else []
            )
            return cur_a, msgs

        if upstream.element in switch_ids:
            return None, [_switch_message(upstream, other_elements[upstream.element][0])]
        if upstream.element in inverter_ids:
            return (
                None,
                [
                    f"Relay {_label(upstream)} is not checked: the current of inverter "
                    f"{other_elements[upstream.element][0]} is not calculated."
                ],
            )
        return 0.0, [no_cur_msg]

    messages: list[str] = []
    own: dict[str, float | None] = {}
    paired = {rid for p in grid.coordination_pairs for rid in (p.upstream_relay, p.downstream_relay)}
    for relay in grid.relays:
        fa = _bus_current(relay.bus)
        own[relay.id], notes = _downstream_current(relay, relay.bus, fa) if fa is not None else (None, [])
        if fa is not None and own[relay.id] is None and relay.id not in paired:
            messages += notes

    relays_by_id = {relay.id: relay for relay in grid.relays}
    pairs: dict[str, tuple[float | None, float | None, list[str]]] = {}
    for pair in grid.coordination_pairs:
        upstream = relays_by_id[pair.upstream_relay]
        downstream = relays_by_id[pair.downstream_relay]
        fa = _bus_current(downstream.bus)
        if fa is None:
            pairs[pair.id] = (None, None, [f"No fault current at {_label(bus_by_id[downstream.bus])}."])
            continue
        up_a, up_msgs = _upstream_current(upstream, downstream, downstream.bus, fa)
        down_a, down_msgs = _downstream_current(downstream, downstream.bus, fa)
        pairs[pair.id] = (up_a, down_a, list(dict.fromkeys([*up_msgs, *down_msgs])))

    if shares.error is not None:
        messages.append(
            f"The current of each relay could not be calculated ({shares.error}). "
            "The whole busbar current, converted by the voltage ratio, is used."
        )
    if any(
        not math.isclose(
            bus_vn[relays_by_id[p.upstream_relay].bus],
            bus_vn[relays_by_id[p.downstream_relay].bus],
        )
        for p in grid.coordination_pairs
    ):
        messages.append(_TWO_PHASE_PAIR_MSG)
    if grid.coordination_pairs and any(m.in_service for m in grid.motors) and (
        case != "min" or standard == "ANSI_C37"
    ):
        messages.append(_MOTOR_PAIR_MSG)
    inverters = [*grid.static_generators, *(grid.storages if standard == "ANSI_C37" else [])]
    if (
        grid.coordination_pairs
        and (case != "min" or standard == "ANSI_C37")
        and any(u.in_service and u.sn_mva for u in inverters)
    ):
        messages.append(_INVERTER_PAIR_MSG)

    return RelayFaultCurrents(
        pairs=pairs,
        own=own,
        messages=list(dict.fromkeys(messages)),
    )


def _fallback_relay_currents(
    grid: VoltGrid, fault_currents_a: dict[str, float]
) -> RelayFaultCurrents:
    """Voltage-ratio fallback when coordination_report is called with busbar currents only."""
    relays_by_id = {r.id: r for r in grid.relays}
    bus_by_id = {b.id: b for b in grid.buses}
    bus_vn = {b.id: float(b.vn_kv) for b in grid.buses}

    def _pos(bus_id: str) -> float | None:
        val = fault_currents_a.get(bus_id)
        if val is None:
            return None
        fval = float(val)
        return fval if math.isfinite(fval) and fval > 0.0 else None

    own = {r.id: _pos(r.bus) for r in grid.relays}
    pairs: dict[str, tuple[float | None, float | None, list[str]]] = {}
    for pair in grid.coordination_pairs:
        up = relays_by_id[pair.upstream_relay]
        down = relays_by_id[pair.downstream_relay]
        fa = _pos(down.bus)
        if fa is None:
            pairs[pair.id] = (None, None, [f"No fault current at {_label(bus_by_id[down.bus])}."])
            continue
        if up.bus not in reachable_buses(grid, [down.bus]):
            pairs[pair.id] = (0.0, fa, [_no_current_message(up, down, bus_by_id[down.bus])])
            continue
        pairs[pair.id] = (fa * bus_vn[down.bus] / bus_vn[up.bus], fa, [])
    return RelayFaultCurrents(pairs=pairs, own=own, messages=[_BUS_CURRENT_MSG] if pairs else [])


def coordination_report(
    grid: VoltGrid,
    fault_currents_a: dict[str, float] | None = None,
    relay_currents: RelayFaultCurrents | None = None,
) -> dict:
    """Relay operating times, pair CTI margins, and plottable TCC curves.

    `fault_currents_a` maps bus id -> fault current (A) at that bus (typically
    short-circuit Ik'' from the SC study). `relay_currents` supplies per-relay
    circuit currents from `pair_fault_currents`; when omitted, each relay uses
    its busbar current and pair upstream currents are scaled by the nominal
    voltage ratio. Relays without a positive current still get curves, but no
    operating time or pair verdict.
    """
    fault_currents_a = fault_currents_a or {}
    if relay_currents is None:
        relay_currents = _fallback_relay_currents(grid, fault_currents_a)
    relays_by_id = {relay.id: relay for relay in grid.relays}

    relay_rows: list[dict] = []
    curves: dict[str, list[dict]] = {}
    for relay in grid.relays:
        fault_a = fault_currents_a.get(relay.bus)
        rel_a = relay_currents.own.get(relay.id)
        t_rel = relay_operating_time(relay, rel_a) if rel_a and rel_a > 0 else None
        relay_rows.append(
            {
                "id": relay.id,
                "name": relay.name or relay.id,
                "bus": relay.bus,
                "curve": relay.curve,
                "ct_primary_a": relay.ct_primary_a,
                "ct_secondary_a": relay.ct_secondary_a,
                "pickup_a": relay.pickup_a,
                "pickup_secondary_a": round(pickup_secondary_a(relay), 4),
                "tms": relay.tms,
                "fault_current_a": fault_a,
                "relay_current_a": rel_a,
                "operating_time_s": round(t_rel, 6) if t_rel is not None else None,
            }
        )
        curve_ref = max(fault_a or 0.0, rel_a or 0.0) or None
        curves[relay.id] = _curve_points(relay, curve_ref)

    pair_rows: list[dict] = []
    for pair in grid.coordination_pairs:
        downstream = relays_by_id[pair.downstream_relay]
        upstream = relays_by_id[pair.upstream_relay]
        fault_a = fault_currents_a.get(downstream.bus)
        up_a, down_a, pair_msgs = relay_currents.pairs.get(pair.id, (None, None, []))
        t_down = relay_operating_time(downstream, down_a) if down_a and down_a > 0 else None
        t_up = relay_operating_time(upstream, up_a) if up_a and up_a > 0 else None
        margin = (t_up - t_down) if (t_up is not None and t_down is not None) else None
        passed = bool(
            up_a
            and up_a > 0
            and down_a
            and down_a > 0
            and margin is not None
            and margin >= pair.required_cti_s
        )
        pair_rows.append(
            {
                "id": pair.id,
                "upstream_relay": pair.upstream_relay,
                "downstream_relay": pair.downstream_relay,
                "fault_bus": downstream.bus,
                "fault_current_a": fault_a,
                "upstream_current_a": up_a,
                "downstream_current_a": down_a,
                "downstream_time_s": round(t_down, 6) if t_down is not None else None,
                "upstream_time_s": round(t_up, 6) if t_up is not None else None,
                "margin_s": round(margin, 6) if margin is not None else None,
                "required_cti_s": pair.required_cti_s,
                "pass": passed,
                "messages": list(dict.fromkeys(pair_msgs)),
            }
        )

    return {
        "relays": relay_rows,
        "pairs": pair_rows,
        "curves": curves,
        "all_pairs_pass": bool(pair_rows) and all(row["pass"] for row in pair_rows),
        "messages": list(dict.fromkeys(relay_currents.messages)),
    }
