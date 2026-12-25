"""Distribution reliability by failure-mode analysis (FMECA) with protection zones.

For each component outage (lines, two- and three-winding transformers):

1. **Trip.** The fault is cleared by the circuit breakers (Switch kind "CB")
   nearest to it: the protection zone is everything reachable from the faulted
   component without passing a CB. Every bus that then has no path to a source
   is interrupted (failure rate lambda counts for its loads).
2. **Restore.** After the switching time the faulted component is isolated
   and normally-open points (open switches) are closed; loads that are again
   connected to a source see the switching time, the rest wait for the repair
   time. Isolation opens the closed disconnectors (Switch kind "DS"/"LBS")
   terminating at the faulted component's buses, as a crew must to sectionalize
   the fault; if such a disconnector sits on a neighbouring element at that bus,
   opening it can block backfeed into the bus, so its loads wait for repair.
   This is the sectionalizing convention used in Allan et al.'s RBTS Bus 2
   reference results (a load point whose immediately upstream main section
   faults waits for repair).
3. **Overlapping outages.** Pairs of components that only together cut a load
   off in the restored network add lambda = l1 l2 (r1 + r2) / 8760 with
   r = r1 r2 / (r1 + r2) (independent overlapping repairs).

System indices follow IEEE Std 1366: SAIFI, SAIDI, CAIDI, ASAI, ENS, AENS.
Missing data uses IEEE Std 493 screening values (listed in the result).
Not modelled: transfer capacity limits of normally-open ties, protection
failures and common-mode outages.
"""

from __future__ import annotations

from collections import deque
from itertools import combinations
from typing import Any

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.motor_loads import motors_as_loads

DEFAULTS = {"line": (0.1, 5.0), "transformer": (0.01, 50.0), "transformer3w": (0.01, 50.0)}
DEFAULT_SWITCHING_H = 1.0


def _terminals(e) -> list[str]:
    if hasattr(e, "from_bus"):
        return [e.from_bus, e.to_bus]
    if hasattr(e, "mv_bus"):
        return [e.hv_bus, e.mv_bus, e.lv_bus]
    return [e.hv_bus, e.lv_bus]


class _Net:
    def __init__(self, grid: VoltGrid):
        self.sources = {s.bus for s in grid.external_grids if s.in_service} | {
            g.bus for g in grid.generators if g.in_service and g.slack
        }
        self.kind: dict[str, str] = {}
        self.terms: dict[str, list[str]] = {}
        for kind, seq in (("line", grid.lines), ("transformer", grid.transformers), ("transformer3w", grid.transformers3w)):
            for e in seq:
                if e.in_service:
                    self.kind[e.id] = kind
                    self.terms[e.id] = _terminals(e)
        self.cb_at: set[tuple[str, str]] = set()  # (element, bus) with a closed CB
        self.ds_at: set[tuple[str, str]] = set()  # (element, bus) with a closed disconnector
        self.open_at: set[tuple[str, str]] = set()  # (element, bus) open: normally-open point
        for s in grid.switches:
            if not s.in_service:
                continue
            if s.element_type == "bus":
                link = f"__coupler__{s.id}"
                self.kind[link] = "coupler"
                self.terms[link] = [s.bus, s.element]
                key = (link, s.bus)
            else:
                if s.element not in self.terms:
                    continue
                key = (s.element, s.bus)
            if not s.closed:
                self.open_at.add(key)
            elif s.kind == "CB":
                self.cb_at.add(key)
            elif s.element_type != "bus":
                self.ds_at.add(key)
        self.buses = {b.id for b in grid.buses}

    def connected_terms(self, eid: str, ties_closed: bool,
                        extra_open: frozenset[tuple[str, str]] = frozenset()) -> list[str]:
        return [b for b in self.terms[eid]
                if (eid, b) not in extra_open and (ties_closed or (eid, b) not in self.open_at)]

    def energized(self, removed: set[str], ties_closed: bool,
                  extra_open: frozenset[tuple[str, str]] = frozenset()) -> set[str]:
        adj: dict[str, list[str]] = {b: [] for b in self.buses}
        for eid in self.terms:
            if eid in removed:
                continue
            ts = self.connected_terms(eid, ties_closed, extra_open)
            for a, b in combinations(ts, 2):
                adj.setdefault(a, []).append(b)
                adj.setdefault(b, []).append(a)
        seen = set(self.sources)
        q = deque(self.sources)
        while q:
            x = q.popleft()
            for y in adj.get(x, ()):
                if y not in seen:
                    seen.add(y)
                    q.append(y)
        return seen

    def restored_energized(self, faulted: set[str]) -> set[str]:
        """Buses live after isolating the faulted component(s).

        The faulted components are removed, normally-open ties are closed,
        and closed disconnectors terminating at their buses are opened to
        isolate them (a disconnector on a neighbouring element at such a bus
        blocks backfeed through that element's end at the bus).
        """
        buses = {b for eid in faulted for b in self.terms[eid]}
        blocked = frozenset(p for p in self.ds_at if p[1] in buses and p[0] not in faulted)
        return self.energized(set(faulted), ties_closed=True, extra_open=blocked)

    def protection_zone(self, eid: str) -> set[str]:
        """Elements reachable from the faulted one without passing a closed CB."""
        zone = {eid}
        stack = [(eid, b) for b in self.connected_terms(eid, False) if (eid, b) not in self.cb_at]
        seen_bus: set[str] = set()
        while stack:
            _, bus = stack.pop()
            if bus in seen_bus:
                continue
            seen_bus.add(bus)
            for other, ts in self.terms.items():
                if other in zone or bus not in self.connected_terms(other, False):
                    continue
                if (other, bus) in self.cb_at:
                    continue  # this breaker opens
                zone.add(other)
                for b2 in self.connected_terms(other, False):
                    if b2 != bus and (other, b2) not in self.cb_at:
                        stack.append((other, b2))
        return zone


def run_reliability(grid: VoltGrid) -> dict[str, Any]:
    net = _Net(grid)
    real_load_ids = {ld.id for ld in grid.loads if ld.in_service}
    has_motors = any(m.in_service for m in grid.motors)
    loads = [ld for ld in motors_as_loads(grid).loads if ld.in_service]
    messages: list[str] = []
    if has_motors:
        messages.append(
            "Motors count in the energy not supplied, but not as customers (SAIFI, SAIDI). "
            "Energy not supplied assumes each motor runs at its entered loading all year."
        )
    elements = {e.id: e for seq in (grid.lines, grid.transformers, grid.transformers3w) for e in seq if e.in_service}

    data: dict[str, tuple[float, float, float]] = {}
    defaulted: list[str] = []
    for eid, e in elements.items():
        kind = net.kind[eid]
        d = e.reliability
        rate = d.failure_rate_per_year if d and d.failure_rate_per_year is not None else None
        if rate is None and kind == "line" and d and d.failure_rate_per_km_year is not None:
            rate = d.failure_rate_per_km_year * e.length_km
        dr, dt = DEFAULTS[kind]
        if rate is None:
            rate = dr * (e.length_km if kind == "line" else 1.0)
            defaulted.append(f"{eid}.failure_rate")
        repair = d.repair_time_h if d and d.repair_time_h is not None else None
        if repair is None:
            repair = dt
            defaulted.append(f"{eid}.repair_time")
        switching = d.switching_time_h if d and d.switching_time_h is not None else None
        if switching is None:
            switching = DEFAULT_SWITCHING_H
            defaulted.append(f"{eid}.switching_time")
        data[eid] = (float(rate), float(repair), float(switching))

    normal = net.energized(set(), ties_closed=False)
    for ld in loads:
        if ld.bus not in normal:
            messages.append(f"load {ld.id} is not supplied in the normal configuration")

    modes: list[dict[str, Any]] = []
    for eid in elements:
        lam, repair, switching = data[eid]
        zone = net.protection_zone(eid)
        after_trip = net.energized(zone, ties_closed=False)
        restored = net.restored_energized({eid})
        for ld in loads:
            if ld.bus not in normal or ld.bus in after_trip:
                continue
            if ld.bus in restored:
                modes.append({"load_point": ld.id, "component": eid, "lambda_per_year": lam,
                              "interruption_h": min(switching, repair), "restoration_mode": "switching"})
            else:
                modes.append({"load_point": ld.id, "component": eid, "lambda_per_year": lam,
                              "interruption_h": repair, "restoration_mode": "repair"})

    cut_sets: list[dict[str, Any]] = []
    restored_by_eid = {eid: net.restored_energized({eid}) for eid in elements}
    first_order_cut = {(ld.id, eid) for ld in loads for eid in elements
                       if ld.bus in normal and ld.bus not in restored_by_eid[eid]}
    ids = list(elements)
    if len(ids) > 200:
        messages.append("more than 200 components: second-order overlapping outages skipped")
        ids = []
    for a, b in combinations(ids, 2):
        reach = None
        for ld in loads:
            if ld.bus not in normal or (ld.id, a) in first_order_cut or (ld.id, b) in first_order_cut:
                continue
            if reach is None:
                reach = net.restored_energized({a, b})
            if ld.bus in reach:
                continue
            la, ra, _ = data[a]
            lb, rb, _ = data[b]
            lam = la * lb * (ra + rb) / 8760.0
            r = ra * rb / (ra + rb) if ra + rb > 0 else 0.0
            cut_sets.append({"load_point": ld.id, "components": [a, b], "order": 2, "lambda_per_year": lam, "interruption_h": r})
            modes.append({"load_point": ld.id, "component": f"{a}+{b}", "lambda_per_year": lam,
                          "interruption_h": r, "restoration_mode": "repair_overlap"})

    customers = {ld.id: (ld.customers or 0) for ld in loads}
    if loads and not any(customers.values()):
        if real_load_ids:
            customers = {ld.id: (1 if ld.id in real_load_ids else 0) for ld in loads}
            messages.append("no customer counts given: each load counted as one customer")
        elif has_motors:
            messages.append(
                "SAIFI and SAIDI are not available: the network has motors but no loads with customers."
            )
    total_customers = sum(customers.values())
    lp: dict[str, dict[str, float]] = {}
    saifi_n = saidi_n = ens = 0.0
    for ld in loads:
        fs = [m for m in modes if m["load_point"] == ld.id]
        lam = sum(m["lambda_per_year"] for m in fs)
        u = sum(m["lambda_per_year"] * m["interruption_h"] for m in fs)
        p = max(ld.p_mw * ld.scaling, 0.0)
        lp[ld.id] = {"lambda_per_year": lam, "r_h": u / lam if lam else 0.0, "u_h_per_year": u, "ens_mwh_per_year": u * p}
        saifi_n += lam * customers[ld.id]
        saidi_n += u * customers[ld.id]
        ens += u * p
    saifi = saifi_n / total_customers if total_customers else None
    saidi = saidi_n / total_customers if total_customers else None
    return {
        "study": "reliability",
        "saifi": saifi,
        "saidi": saidi,
        "caidi": saidi / saifi if saifi else None,
        "asai": 1.0 - saidi / 8760.0 if saidi is not None else None,
        "ens_mwh": ens,
        "aens_mwh": ens / total_customers if total_customers else None,
        "load_points": lp,
        "failure_modes": modes,
        "minimal_cut_sets": cut_sets,
        "defaulted_elements": sorted(set(defaulted)),
        "default_source": (
            "Screening values in the style of IEEE Std 493 tables (lines 0.1 /km-year, 5 h; transformers "
            "0.01 /year, 50 h; switching 1 h): replace with utility or project data"
        ),
        "method": (
            "FMECA with breaker protection zones, restoration by isolation and normally-open ties, "
            "second-order overlapping outages; IEEE 1366 indices"
        ),
        "messages": messages,
    }
