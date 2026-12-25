"""DC load flow (D1) and the shared DC network builder used by sensitivities (D5).

Linearised model: flat voltage profile, ``P = B * theta`` with branch
susceptances from series reactance only (resistance, shunts, taps and
phase shifters neglected; losses ignored). Injections: loads, motors and
storages draw (storage ``p_mw > 0`` = charging), static generators and
synchronous generators inject at fixed P. The slack bus (first in-service external
grid, else a ``slack`` generator) holds angle 0 and absorbs the power
balance; without one the load flow is not solved. Three-winding transformers
enter through their star reactances, but their flows are not listed.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.bus_fusion import (
    NO_SUPPLY,
    LiveNetwork,
    connected_windings,
    live_network,
    open_branches,
    open_ends,
    reachable_buses,
    supply_buses,
)
from voltengine.solvers.motor_loads import motors_as_loads


@dataclass(frozen=True)
class DcBranch:
    element_id: str
    kind: str
    from_bus: str
    to_bus: str
    x_pu: float  # on the system base


@dataclass(frozen=True)
class DcNetwork:
    bus_ids: list[str]
    branches: list[DcBranch]
    susceptance: np.ndarray  # B' (n x n), pu on system base
    injections_pu: np.ndarray  # net injection per bus (generation - load)
    slack_index: int
    base_mva: float
    slack_indices: tuple[int, ...]  # one per separately supplied part of the network


def _slack_bus_id(grid: VoltGrid, live_buses: list[str]) -> str:
    for eg in grid.external_grids:
        if eg.in_service and eg.bus in live_buses:
            return eg.bus
    for gen in grid.generators:
        if gen.in_service and gen.slack and gen.bus in live_buses:
            return gen.bus
    return live_buses[0]


def dc_live_network(grid: VoltGrid) -> LiveNetwork:
    """The fused, supplied part of ``grid`` that the DC studies solve."""
    return live_network(
        grid,
        lambda g: supply_buses(g) or [b.id for b in g.buses if b.in_service][:1],
        models_three_winding=True,
    )


def three_winding_note(grid: VoltGrid) -> list[str]:
    units = [t3.name or t3.id for t3 in grid.transformers3w if t3.in_service]
    return [f"Flows through three-winding transformers are not listed: {', '.join(units)}."] if units else []


def _three_winding_links(grid: VoltGrid) -> list[tuple[str, str, float]]:
    """Every three-winding unit as (bus, bus, susceptance in pu): its star turned into a delta."""
    base = float(grid.sn_mva)
    ends = open_ends(grid)
    links = []
    for t3 in grid.transformers3w:
        if not t3.in_service:
            continue
        hv, mv, lv = t3.hv_bus, t3.mv_bus, t3.lv_bus
        sn = {hv: t3.sn_hv_mva, mv: t3.sn_mv_mva, lv: t3.sn_lv_mva}
        x = {
            frozenset(pair): vk / 100.0 * base / min(sn[pair[0]], sn[pair[1]])
            for pair, vk in (
                ((hv, mv), t3.vk_hv_percent),
                ((mv, lv), t3.vk_mv_percent),
                ((hv, lv), t3.vk_lv_percent),
            )
        }
        on = connected_windings(t3, ends)
        if len(on) < 3:
            links += [(a, b, 1.0 / x[frozenset((a, b))]) for a, b in combinations(on, 2)]
            continue
        half = sum(x.values()) / 2.0
        arm = {bus: half - x[frozenset({hv, mv, lv} - {bus})] for bus in on}
        spread = arm[hv] * arm[mv] + arm[mv] * arm[lv] + arm[lv] * arm[hv]
        links += [(a, b, arm[({hv, mv, lv} - {a, b}).pop()] / spread) for a, b in combinations(on, 2)]
    return links


def _injections_pu(grid: VoltGrid, bus_ids: list[str]) -> np.ndarray:
    base = float(grid.sn_mva)
    index = {bid: i for i, bid in enumerate(bus_ids)}
    injections = np.zeros(len(bus_ids))
    for load in motors_as_loads(grid).loads:
        if load.in_service and load.bus in index:
            injections[index[load.bus]] -= load.p_mw * load.scaling / base
    for sg in grid.static_generators:
        if sg.in_service and sg.bus in index:
            injections[index[sg.bus]] += sg.p_mw * sg.scaling / base
    for gen in grid.generators:
        if gen.in_service and gen.bus in index:
            injections[index[gen.bus]] += gen.p_mw / base
    for st in grid.storages:
        if st.in_service and st.bus in index:
            injections[index[st.bus]] -= st.p_mw / base  # p>0 charging = load
    return injections


def dc_branches(grid: VoltGrid, bus_ids: Iterable[str]) -> list[DcBranch]:
    """In-service branches with both ends in ``bus_ids`` and a positive reactance."""
    base = float(grid.sn_mva)
    known = set(bus_ids)
    vn_kv = {b.id: b.vn_kv for b in grid.buses}
    branches: list[DcBranch] = []
    for line in grid.lines:
        if not line.in_service or line.from_bus not in known or line.to_bus not in known:
            continue
        vn = vn_kv[line.from_bus]
        z_base = vn * vn / base
        x_pu = line.x_ohm_per_km * line.length_km / max(line.parallel, 1) / z_base
        if x_pu <= 0:
            continue
        branches.append(DcBranch(line.id, "line", line.from_bus, line.to_bus, float(x_pu)))
    for trafo in grid.transformers:
        if not trafo.in_service or trafo.hv_bus not in known or trafo.lv_bus not in known:
            continue
        # vk% on the transformer base -> system base, per parallel unit.
        x_pu = (trafo.vk_percent / 100.0) * (base / trafo.sn_mva) / max(trafo.parallel, 1)
        if x_pu <= 0:
            continue
        branches.append(DcBranch(trafo.id, "transformer", trafo.hv_bus, trafo.lv_bus, float(x_pu)))
    return branches


def build_dc_network(grid: VoltGrid) -> DcNetwork:
    """DC network of a grid whose bus switches and dead parts are already gone."""
    base = float(grid.sn_mva)
    bus_ids = [b.id for b in grid.buses if b.in_service]
    if not bus_ids:
        raise ValueError("Grid has no in-service buses.")
    index = {bid: i for i, bid in enumerate(bus_ids)}
    injections = _injections_pu(grid, bus_ids)
    branches = dc_branches(grid, bus_ids)
    B = np.zeros((len(bus_ids), len(bus_ids)))
    links = [(br.from_bus, br.to_bus, 1.0 / br.x_pu) for br in branches]
    for bus_a, bus_b, b in links + _three_winding_links(grid):
        i, j = index[bus_a], index[bus_b]
        B[i, i] += b
        B[j, j] += b
        B[i, j] -= b
        B[j, i] -= b

    slacks = [_slack_bus_id(grid, bus_ids)]
    covered = reachable_buses(grid, slacks)
    for bus in supply_buses(grid):
        if bus not in covered:
            slacks.append(bus)
            covered |= reachable_buses(grid, [bus])
    at = tuple(index[bus] for bus in slacks)
    return DcNetwork(bus_ids, branches, B, injections, at[0], base, at)


def _reduced_inverse(network: DcNetwork) -> np.ndarray:
    """Inverse of B with the slack row/col removed, re-embedded full-size (slack row/col = 0)."""
    n = len(network.bus_ids)
    keep = [i for i in range(n) if i not in network.slack_indices]
    if not keep:
        return np.zeros((n, n))
    B_red = network.susceptance[np.ix_(keep, keep)]
    try:
        X_red = np.linalg.inv(B_red)
    except np.linalg.LinAlgError as exc:
        raise ValueError(
            "DC susceptance matrix is singular — the network likely has an island "
            "disconnected from the slack bus. Check in-service branches/buses."
        ) from exc
    X = np.zeros((n, n))
    X[np.ix_(keep, keep)] = X_red
    return X


def run_dc_load_flow(grid: VoltGrid) -> dict:
    """Solve the DC load flow. Returns angles, injections and branch flows (MW)."""
    if not supply_buses(grid):
        return {
            "study": "dc_load_flow",
            "converged": False,
            "base_mva": float(grid.sn_mva),
            "slack_bus": None,
            "bus_angles_deg": {},
            "bus_injections_mw": {},
            "branch_flows": [],
            "notes": [NO_SUPPLY],
        }
    part = dc_live_network(grid)
    net = build_dc_network(part.grid)
    X = _reduced_inverse(net)
    theta = X @ net.injections_pu  # slack injection is free; its angle stays 0
    index = {bid: i for i, bid in enumerate(net.bus_ids)}
    drawn = {br.element_id: br for br in dc_branches(grid, part.live)}
    flows = []
    for br in net.branches:
        i, j = index[br.from_bus], index[br.to_bus]
        flow_pu = (theta[i] - theta[j]) / br.x_pu
        flows.append(
            {
                "id": br.element_id,
                "kind": br.kind,
                "from_bus": drawn.get(br.element_id, br).from_bus,
                "to_bus": drawn.get(br.element_id, br).to_bus,
                "x_pu": br.x_pu,
                "flow_mw": flow_pu * net.base_mva,
            }
        )
    opened = open_branches(grid)
    for eid in part.fusion.collapsed_branch_ids:  # both ends on one bus: no angle, no flow
        br = drawn.get(eid)
        if br is not None and (br.kind, eid) not in opened:
            flows.append(
                {
                    "id": eid,
                    "kind": br.kind,
                    "from_bus": br.from_bus,
                    "to_bus": br.to_bus,
                    "x_pu": br.x_pu,
                    "flow_mw": 0.0,
                }
            )
    slack_angle = float(theta[net.slack_index])
    own_buses = [b.id for b in grid.buses if b.id in part.live]
    return {
        "study": "dc_load_flow",
        "converged": True,
        "base_mva": net.base_mva,
        "slack_bus": net.bus_ids[net.slack_index],
        "bus_angles_deg": part.spread(
            {bid: float(np.degrees(theta[index[bid]] - slack_angle)) for bid in net.bus_ids}
        ),
        "bus_injections_mw": {
            bid: float(p * net.base_mva)
            for bid, p in zip(own_buses, _injections_pu(grid, own_buses))
        },
        "branch_flows": flows,
        "notes": [
            "Linear DC approximation: losses, resistance, voltage magnitude and reactive "
            "power are ignored; tap positions and phase shift are not modelled.",
            "Slack bus absorbs the balance and is fixed at 0 degrees.",
            *part.messages,
            *three_winding_note(part.grid),
        ],
    }
