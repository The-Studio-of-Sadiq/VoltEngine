"""Tests for bus fusion across closed bus switches in all studies, checks, and exports."""

from __future__ import annotations

import copy
import io
import json
from functools import lru_cache
from pathlib import Path

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.checks.harmonics import harmonic_frequency_scan, harmonic_scan
from voltengine.checks.model_check import check_model
from voltengine.checks.tcc import clearing_times_from_relays
from voltengine.packs.loader import load_pack
from voltengine.reporting.duty import breaker_duty_table
from voltengine.reporting.sld_pdf import render_sld_pdf
from voltengine.solvers.ansi_c37010 import run_c37010_short_circuit
from voltengine.solvers.bus_fusion import fuse_buses
from voltengine.solvers.cgmes_import import parse_cgmes_text
from voltengine.solvers.contingency import run_contingencies
from voltengine.solvers.dc_load_flow import run_dc_load_flow
from voltengine.solvers.dynamics import simulate_transient_stability
from voltengine.solvers.raw_export import grid_to_raw_text, grid_to_seq_text
from voltengine.solvers.raw_import import parse_raw_text
from voltengine.solvers.scopf import run_scopf_lp
from voltengine.solvers.sensitivities import flow_sensitivities, voltage_sensitivities
from voltengine.solvers.studies import _isolated_buses, run_load_flow, run_short_circuit

FIXTURES = Path(__file__).parent / "fixtures"
FACTORY = Path(__file__).resolve().parents[2] / "examples" / "factory_substation.volt.json"
KV = 33.0


class _Builder:
    def __init__(self) -> None:
        self.buses: list[dict] = []
        self.switches: list[dict] = []
        self.n = 0

    def bus(self, bid: str, kind: str = "node", kv: float = KV) -> str:
        x = 120.0 * len(self.buses)
        self.buses.append(
            {
                "id": bid,
                "name": bid,
                "kind": kind,
                "vn_kv": kv,
                "layout": {"x": x, "y": 0.0, "width": 20.0 if kind == "node" else 200.0},
            }
        )
        return bid

    def sw(self, a: str, b: str, kind: str = "CB", closed: bool = True, **kw) -> str:
        self.n += 1
        sid = f"{kind.lower()}{self.n}_{a}_{b}"
        d: dict = {
            "id": sid,
            "name": sid,
            "kind": kind,
            "bus": a,
            "element_type": "bus",
            "element": b,
            "closed": closed,
        }
        if kind == "CB":
            d.update(rated_breaking_ka=25.0, rated_making_ka=63.0, rated_current_a=1250.0)
        d.update(kw)
        self.switches.append(d)
        return sid

    def brk(self, a: str, b: str, ds: bool, closed: bool = True) -> str:
        if not ds:
            return self.sw(a, b, closed=closed)
        x = self.bus(f"{a}.{b}.1")
        y = self.bus(f"{a}.{b}.2")
        self.sw(a, x, "DS", closed=closed)
        cb = self.sw(x, y, "CB", closed=closed)
        self.sw(y, b, "DS", closed=closed)
        return cb


def _build_station(arr: str, ds: bool, n: int = 6) -> tuple[_Builder, list[str]]:
    q = _Builder()
    bays = [f"bay{i + 1}" for i in range(n)]
    if arr == "single1":
        q.bus("bar1", "busbar")
        for b in bays:
            q.bus(b)
            q.brk("bar1", b, ds)
    elif arr == "single2":
        q.bus("bar1", "busbar")
        q.bus("bar2", "busbar")
        q.brk("bar1", "bar2", ds)
        for i, b in enumerate(bays):
            q.bus(b)
            q.brk("bar1" if i % 2 == 0 else "bar2", b, ds)
    elif arr == "double":
        q.bus("bar1", "busbar")
        q.bus("bar2", "busbar")
        q.brk("bar1", "bar2", ds)
        for i, b in enumerate(bays):
            j = q.bus(f"j{i + 1}")
            q.bus(b)
            q.sw("bar1", j, "DS", closed=(i % 2 == 0))
            q.sw("bar2", j, "DS", closed=(i % 2 == 1))
            if ds:
                k = q.bus(f"k{i + 1}")
                q.sw(j, k)
                q.sw(k, b, "DS")
            else:
                q.sw(j, b)
    elif arr == "bh":
        q.bus("bar1", "busbar")
        q.bus("bar2", "busbar")
        for d in range(0, n, 2):
            a, b = q.bus(bays[d]), q.bus(bays[d + 1])
            q.brk("bar1", a, ds)
            q.brk(a, b, ds)
            q.brk(b, "bar2", ds)
    elif arr == "ring":
        for b in bays:
            q.bus(b)
        for i in range(n):
            q.brk(bays[i], bays[(i + 1) % n], ds)
    else:
        raise ValueError(arr)
    return q, bays


def _attach(q: _Builder, bays: list[str], grids: int = 1, gen: bool = True) -> VoltGrid:
    sc = {
        "s_sc_max_mva": 500.0,
        "s_sc_min_mva": 400.0,
        "rx_max": 0.1,
        "rx_min": 0.1,
        "x0x_max": 1.0,
        "r0x0_max": 0.1,
    }
    ext_grids = [{"id": "eg1", "bus": bays[0], **sc}]
    if grids == 2:
        ext_grids.append({"id": "eg2", "bus": bays[1], **sc})
    q.bus("rem", "busbar")
    q.bus("lv", "busbar", 11.0)
    ln = {
        "length_km": 5.0,
        "r_ohm_per_km": 0.12,
        "x_ohm_per_km": 0.3,
        "c_nf_per_km": 200.0,
        "max_i_ka": 0.4,
        "r0_ohm_per_km": 0.3,
        "x0_ohm_per_km": 1.0,
        "c0_nf_per_km": 100.0,
        "endtemp_degree": 80.0,
    }
    data: dict = {
        "schema_version": "1.2",
        "id": "t",
        "name": "t",
        "buses": q.buses,
        "switches": q.switches,
        "external_grids": ext_grids,
        "lines": [{"id": "L1", "from_bus": bays[2], "to_bus": "rem", **ln}],
        "transformers": [
            {
                "id": "T1",
                "hv_bus": bays[3],
                "lv_bus": "lv",
                "sn_mva": 20.0,
                "vn_hv_kv": 33.0,
                "vn_lv_kv": 11.0,
                "vkr_percent": 0.5,
                "vk_percent": 10.0,
                "vector_group": "Dyn11",
                "shift_degree": 330.0,
                "vk0_percent": 10.0,
                "vkr0_percent": 0.5,
            }
        ],
        "loads": [
            {"id": "ld_rem", "bus": "rem", "p_mw": 6.0, "q_mvar": 2.0},
            {"id": "ld_lv", "bus": "lv", "p_mw": 10.0, "q_mvar": 3.0},
            {"id": "ld_bay", "bus": bays[4], "p_mw": 4.0, "q_mvar": 1.0},
        ],
    }
    if gen:
        data["generators"] = [
            {
                "id": "G1",
                "bus": "lv",
                "p_mw": 5.0,
                "vm_pu": 1.0,
                "sn_mva": 8.0,
                "xdss_pu": 0.2,
                "cos_phi": 0.85,
                "rdss_ohm": 0.1,
                "vn_kv": 11.0,
            }
        ]
    return VoltGrid.model_validate(data)


def _make(arr: str, ds: bool = False, grids: int = 1, gen: bool = True) -> VoltGrid:
    q, bays = _build_station(arr, ds)
    return _attach(q, bays, grids=grids, gen=gen)


@lru_cache(maxsize=None)
def _solved_plain(study, grid_json: str, **kwargs):
    return study(VoltGrid.model_validate_json(grid_json), **kwargs)


def _on_plain(study, plain: VoltGrid, **kwargs):
    """Result of ``study`` on the plain grid. Many arrangements collapse to the same one: solve it once."""
    return _solved_plain(study, plain.model_dump_json(), **kwargs)


def _plain_equivalent(grid: VoltGrid) -> tuple[VoltGrid, dict[str, str]]:
    """Independent reference collapse (no bus_fusion import) for test verification."""
    d = grid.model_dump(mode="json")
    parent = {b["id"]: b["id"] for b in d["buses"]}

    def find(x: str) -> str:
        while parent[x] != x:
            x = parent[x]
        return x

    for s in d["switches"]:
        if s["element_type"] == "bus" and s["closed"] and s.get("in_service", True):
            a, b = find(s["bus"]), find(s["element"])
            if a != b:
                parent[b] = a
    groups: dict[str, list[str]] = {}
    for b in d["buses"]:
        groups.setdefault(find(b["id"]), []).append(b["id"])
    kind_by_id = {b["id"]: b.get("kind", "busbar") for b in d["buses"]}
    rep_by_root = {}
    for r, members in groups.items():
        bar = next((m for m in members if kind_by_id[m] == "busbar"), None)
        rep_by_root[r] = bar if bar is not None else members[0]
    bus_map = {b["id"]: rep_by_root[find(b["id"])] for b in d["buses"]}
    d["buses"] = [dict(b, kind="busbar") for b in d["buses"] if bus_map[b["id"]] == b["id"]]
    for b in d["buses"]:
        b["layout"] = {}  # drawing positions differ, the network does not
    d["switches"] = []
    for coll in ("external_grids", "loads", "generators", "static_generators", "motors", "storages", "shunts"):
        for e in d[coll]:
            e["bus"] = bus_map[e["bus"]]
    for e in d["lines"]:
        e["from_bus"] = bus_map[e["from_bus"]]
        e["to_bus"] = bus_map[e["to_bus"]]
    for e in d["transformers"]:
        e["hv_bus"] = bus_map[e["hv_bus"]]
        e["lv_bus"] = bus_map[e["lv_bus"]]
    return VoltGrid.model_validate(d), bus_map


ARRANGEMENTS = ["single1", "single2", "double", "bh", "ring"]
ALL_CASES = [(arr, ds, ng) for arr in ARRANGEMENTS for ds in (False, True) for ng in (1, 2)]
# The slow solvers see the same fused network whatever the arrangement, and the core studies
# cover every combination: one case per arrangement, with disconnectors and a second grid mixed in.
SLOW_CASES = [(arr, i % 2 == 0, 1 + (i // 2) % 2) for i, arr in enumerate(ARRANGEMENTS)]


def test_bus_fusion_helper_contract_and_unchanged_without_bus_switches():
    # Representative prefers busbar, then first in file order; never mutates input.
    g = _make("ring", ds=False, grids=1)
    before = g.model_dump(mode="json")
    fusion = fuse_buses(g)
    assert g.model_dump(mode="json") == before
    assert fusion.bus_map["bay3"] == "bay1"  # all nodes -> first in file order

    g_dbl = _make("double", ds=True, grids=1)
    f_dbl = fuse_buses(g_dbl)
    assert f_dbl.bus_map["bay1"] == "bar1"  # busbar preferred over earlier node
    assert f_dbl.reduced_grid.switches == []

    # No closed bus switches -> returns exact same grid object.
    plain, _ = _plain_equivalent(g_dbl)
    f_plain = fuse_buses(plain)
    assert f_plain.reduced_grid is plain
    assert f_plain.merged_switch_count == 0

    # Factory example without bus switches gives bit-identical results.
    factory = VoltGrid.model_validate_json(FACTORY.read_text(encoding="utf-8"))
    assert fuse_buses(factory).reduced_grid is factory
    lf = run_load_flow(factory)
    sc = run_short_circuit(factory)
    ansi = run_c37010_short_circuit(factory)
    dc = run_dc_load_flow(factory)
    assert lf.converged and sc.converged and ansi.converged and dc["converged"]


def test_collapsed_branch_whose_ends_fuse_to_same_bus_does_not_crash():
    g = _make("single1", ds=False, grids=1)
    d = g.model_dump(mode="json")
    d["lines"].append(
        {
            "id": "L_loop",
            "from_bus": "bay1",
            "to_bus": "bay2",
            "length_km": 1.0,
            "r_ohm_per_km": 0.1,
            "x_ohm_per_km": 0.2,
            "c_nf_per_km": 100.0,
            "max_i_ka": 0.4,
        }
    )
    d["switches"].append(
        {
            "id": "sw_loop",
            "kind": "CB",
            "bus": "bay1",
            "element_type": "line",
            "element": "L_loop",
            "closed": True,
        }
    )
    g_loop = VoltGrid.model_validate(d)
    fusion = fuse_buses(g_loop)
    assert fusion.collapsed_branch_ids == ("L_loop",)
    assert all(sw.element != "L_loop" for sw in fusion.reduced_grid.switches)

    dc = run_dc_load_flow(g_loop)
    loop_flow = next(f for f in dc["branch_flows"] if f["id"] == "L_loop")
    assert loop_flow["flow_mw"] == 0.0
    ptdf = flow_sensitivities(g_loop)
    assert all(v == 0.0 for v in ptdf["ptdf"]["L_loop"].values())
    ansi = run_c37010_short_circuit(g_loop)
    assert ansi.converged and "bay2" in ansi.buses
    harm = harmonic_scan(g_loop, {"lv": {5: 20.0}})
    assert harm["buses"]["bay2"]["thd_voltage_percent"] > 0.0
    dyn = simulate_transient_stability(g_loop, t_end_s=0.3)
    assert dyn["stable"]
    raw, notes = grid_to_raw_text(g_loop)
    assert "L_loop" in " ".join(notes)
    assert "BEGIN BUS DATA" in raw


@pytest.mark.parametrize("arr,ds,ng", ALL_CASES)
def test_core_studies_match_plain_bus_network(arr: str, ds: bool, ng: int):
    g = _make(arr, ds=ds, grids=ng)
    plain, bmap = _plain_equivalent(g)

    # 1. Load flow + voltage sensitivities
    lf_t = run_load_flow(g)
    lf_p = _on_plain(run_load_flow, plain)
    assert lf_t.converged and lf_p.converged
    for b in ("bay1", "bay3", "bay5", "lv", "rem"):
        assert lf_t.buses[b].vm_pu == pytest.approx(lf_p.buses[bmap[b]].vm_pu, rel=1e-6)
        assert lf_t.buses[b].va_degree == pytest.approx(lf_p.buses[bmap[b]].va_degree, abs=1e-6)

    # 2. IEC 60909 short circuit
    sc_t = run_short_circuit(g)
    sc_p = _on_plain(run_short_circuit, plain)
    assert sc_t.converged and sc_p.converged
    for b in ("bay1", "bay3", "bay5", "lv", "rem"):
        assert sc_t.short_circuit[b].ikss_ka == pytest.approx(
            sc_p.short_circuit[bmap[b]].ikss_ka, rel=1e-6
        )

    # 3. ANSI C37.010 short circuit (every live node gets duty)
    ansi_t = run_short_circuit(g, standard="ANSI_C37")
    ansi_p = _on_plain(run_short_circuit, plain, standard="ANSI_C37")
    assert ansi_t.converged and ansi_p.converged
    assert set(ansi_t.short_circuit) == {b.id for b in g.buses if b.in_service}
    for b in ("bay1", "bay3", "bay5", "lv", "rem"):
        assert ansi_t.short_circuit[b].ikss_ka == pytest.approx(
            ansi_p.short_circuit[bmap[b]].ikss_ka, rel=1e-6
        )
        assert ansi_t.short_circuit[b].interrupting_ka == pytest.approx(
            ansi_p.short_circuit[bmap[b]].interrupting_ka, rel=1e-6
        )

    # 4. DC load flow + PTDF
    dc_t = run_dc_load_flow(g)
    dc_p = _on_plain(run_dc_load_flow, plain)
    flows_t = {f["id"]: f["flow_mw"] for f in dc_t["branch_flows"]}
    flows_p = {f["id"]: f["flow_mw"] for f in dc_p["branch_flows"]}
    assert set(flows_t) == set(flows_p)
    for k in flows_p:
        assert flows_t[k] == pytest.approx(flows_p[k], rel=1e-6, abs=1e-9)
    for b in ("bay1", "bay3", "bay5", "lv", "rem"):
        assert dc_t["bus_angles_deg"][b] == pytest.approx(
            dc_p["bus_angles_deg"][bmap[b]], abs=1e-6
        )

    ptdf_t = flow_sensitivities(g)
    ptdf_p = _on_plain(flow_sensitivities, plain)
    for b in ("bay1", "bay3", "bay5", "lv", "rem"):
        assert ptdf_t["ptdf"]["T1"][b] == pytest.approx(
            ptdf_p["ptdf"]["T1"][bmap[b]], rel=1e-6, abs=1e-9
        )

    # 5. Harmonics (screening and phasor)
    inj = {"lv": {5: 20.0, 7: 10.0}}
    h_t = harmonic_scan(g, inj)
    h_p = harmonic_scan(plain, inj)
    hp_t = harmonic_frequency_scan(g, inj)
    hp_p = harmonic_frequency_scan(plain, inj)
    for b in ("bay1", "bay3", "bay5", "lv", "rem"):
        assert h_t["buses"][b]["thd_voltage_percent"] == pytest.approx(
            h_p["buses"][bmap[b]]["thd_voltage_percent"], rel=1e-6
        )
        assert hp_t["buses"][b]["thd_voltage_percent"] == pytest.approx(
            hp_p["buses"][bmap[b]]["thd_voltage_percent"], rel=1e-6
        )

    # 6. Classical dynamics
    dyn_t = simulate_transient_stability(g, t_end_s=0.5)
    dyn_p = _on_plain(simulate_transient_stability, plain, t_end_s=0.5)
    assert dyn_t["stable"] == dyn_p["stable"]
    assert dyn_t["machines"]["G1"]["delta_deg"][-1] == pytest.approx(
        dyn_p["machines"]["G1"]["delta_deg"][-1], rel=1e-6
    )

    assert _isolated_buses(g) == []


@pytest.mark.parametrize("arr,ds,ng", SLOW_CASES)
def test_voltage_sensitivities_and_contingencies_match_plain_network(arr: str, ds: bool, ng: int):
    """Each of these solves a load flow per bus or branch, so one case per arrangement."""
    g = _make(arr, ds=ds, grids=ng)
    plain, _ = _plain_equivalent(g)
    vs_t = voltage_sensitivities(g, bus_ids=("lv",))
    vs_p = _on_plain(voltage_sensitivities, plain, bus_ids=("lv",))
    assert vs_t["dv_dq_pu_per_pu"]["lv"]["lv"] == pytest.approx(
        vs_p["dv_dq_pu_per_pu"]["lv"]["lv"], rel=1e-6
    )

    n1_t = run_contingencies(g)
    n1_p = _on_plain(run_contingencies, plain)
    assert n1_t["base"]["isolated_buses"] == []
    for ct, cp in zip(n1_t["contingencies"], n1_p["contingencies"]):
        assert ct["converged"] == cp["converged"]
        assert ct["min_vm_pu"] == pytest.approx(cp["min_vm_pu"], rel=1e-6)
        assert len(ct["isolated_buses"]) >= len(cp["isolated_buses"])
        if not cp["isolated_buses"]:
            assert ct["isolated_buses"] == []


@pytest.mark.parametrize("arr", ARRANGEMENTS)
def test_lp_scopf_matches_plain_network(arr: str):
    # Parallel line + parallel transformer + two controllable generators so LP SCOPF is feasible.
    d = _make(arr, ds=True, grids=1, gen=True).model_dump(mode="json")
    d["lines"].append(dict(d["lines"][0], id="L2"))
    d["transformers"].append(dict(d["transformers"][0], id="T2"))
    d["generators"].append(
        {
            "id": "G2",
            "bus": "bay2",
            "p_mw": 5.0,
            "vm_pu": 1.0,
            "sn_mva": 15.0,
            "xdss_pu": 0.2,
            "cos_phi": 0.85,
            "rdss_ohm": 0.1,
            "vn_kv": 33.0,
        }
    )
    g = VoltGrid.model_validate(d)
    plain, _ = _plain_equivalent(g)

    r_t = run_scopf_lp(g, max_cases=4)
    r_p = _on_plain(run_scopf_lp, plain, max_cases=4)
    assert r_t["secure"] == r_p["secure"]
    assert r_t["base_opf"]["optimal"] and r_p["base_opf"]["optimal"]
    assert r_t["dispatch_mw"] == pytest.approx(r_p["dispatch_mw"], rel=1e-6)
    assert r_t["base_opf"]["lp_objective"] == pytest.approx(
        r_p["base_opf"]["lp_objective"], rel=1e-6
    )


@pytest.mark.parametrize("arr,ds,ng", SLOW_CASES)
def test_opendss_matches_plain_network(arr: str, ds: bool, ng: int):
    pytest.importorskip("opendssdirect")
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    g = _make(arr, ds=ds, grids=ng)
    plain, bmap = _plain_equivalent(g)
    r_t = run_opendss_load_flow(g)
    r_p = _on_plain(run_opendss_load_flow, plain)
    assert r_t["converged"] and r_p["converged"]
    for b in ("bay1", "bay3", "bay5", "lv", "rem"):
        assert r_t["bus_voltages"][b]["vm_pu"]["A"] == pytest.approx(
            r_p["bus_voltages"][bmap[b]]["vm_pu"]["A"], rel=1e-6
        )


@pytest.mark.parametrize("arr,ds,ng", SLOW_CASES)
def test_pypsa_der_and_hosting_match_plain_network(arr: str, ds: bool, ng: int):
    pytest.importorskip("pypsa")
    pytest.importorskip("pandas")
    from voltengine.solvers.pypsa_opt import hosting_capacity, run_der_optimization

    g = _make(arr, ds=ds, grids=ng)
    plain, bmap = _plain_equivalent(g)
    der_t = run_der_optimization(g, hours=6)
    der_p = _on_plain(run_der_optimization, plain, hours=6)
    assert der_t["optimal"] and der_p["optimal"]
    assert der_t["total_generation_mwh"] == pytest.approx(
        der_p["total_generation_mwh"], rel=1e-6
    )
    assert der_t["objective_currency"] == pytest.approx(
        der_p["objective_currency"], rel=1e-6
    )

    h_t = hosting_capacity(g, "bay3", hours=6, iterations=3)
    h_p = _on_plain(hosting_capacity, plain, bus_id=bmap["bay3"], hours=6, iterations=3)
    assert h_t["bus_id"] == "bay3"
    assert h_t["hosting_mw"] == pytest.approx(h_p["hosting_mw"], rel=1e-6)


@pytest.mark.parametrize("arr,ds,ng", SLOW_CASES)
def test_andes_matches_plain_network(arr: str, ds: bool, ng: int):
    pytest.importorskip("andes")
    from voltengine.solvers.dynamics_andes import run_andes

    g = _make(arr, ds=ds, grids=ng)
    plain, bmap = _plain_equivalent(g)
    r_t = run_andes(g, tf=0.5, dt=0.01)
    r_p = _on_plain(run_andes, plain, tf=0.5, dt=0.01)
    assert r_t["converged"] and r_p["converged"]
    assert r_t["stable"] == r_p["stable"]
    assert r_t["max_angle_separation_deg"] == pytest.approx(
        r_p["max_angle_separation_deg"], rel=1e-6
    )
    assert r_t["bus_vm_pu"]["bay3"][-1] == pytest.approx(
        r_p["bus_vm_pu"][bmap["bay3"]][-1], rel=1e-6
    )


def test_generator_connected_only_through_bus_switches_dynamics_and_fault():
    # Generator G1 sits on bay2 at 33 kV, connected to eg1 (bay1) and loads only via bus switches.
    q, bays = _build_station("single1", ds=True, n=6)
    g = _attach(q, bays, grids=1, gen=False)
    d = g.model_dump(mode="json")
    d["generators"] = [
        {
            "id": "G1",
            "bus": bays[1],
            "p_mw": 5.0,
            "vm_pu": 1.0,
            "sn_mva": 10.0,
            "xdss_pu": 0.2,
            "cos_phi": 0.85,
            "rdss_ohm": 0.1,
            "vn_kv": 33.0,
        }
    ]
    g_gen = VoltGrid.model_validate(d)
    plain, bmap = _plain_equivalent(g_gen)

    # Classical dynamics: no-fault and with a fault event on bay3
    dyn_t = simulate_transient_stability(g_gen, t_end_s=0.6)
    dyn_p = simulate_transient_stability(plain, t_end_s=0.6)
    assert dyn_t["stable"] and dyn_p["stable"]
    assert dyn_t["machines"]["G1"]["delta_deg"][-1] == pytest.approx(
        dyn_p["machines"]["G1"]["delta_deg"][-1], rel=1e-6
    )

    ev_t = [{"type": "fault", "bus": "bay3", "time_s": 0.1, "clear_time_s": 0.2, "impedance_pu": 0.05}]
    ev_p = [{"type": "fault", "bus": bmap["bay3"], "time_s": 0.1, "clear_time_s": 0.2, "impedance_pu": 0.05}]
    dyn_ft = simulate_transient_stability(g_gen, events=ev_t, t_end_s=0.8)
    dyn_fp = simulate_transient_stability(plain, events=ev_p, t_end_s=0.8)
    assert dyn_ft["stable"] == dyn_fp["stable"]
    assert dyn_ft["max_delta_separation_deg"] == pytest.approx(
        dyn_fp["max_delta_separation_deg"], rel=1e-6
    )

    # ANDES dynamics: no-fault and with fault event on bay3
    andes = pytest.importorskip("andes")  # noqa: F841
    from voltengine.solvers.dynamics_andes import run_andes

    a_t = run_andes(g_gen, tf=0.5, dt=0.01)
    a_p = run_andes(plain, tf=0.5, dt=0.01)
    assert a_t["converged"] and a_t["stable"]
    assert a_t["max_angle_separation_deg"] == pytest.approx(
        a_p["max_angle_separation_deg"], rel=1e-6
    )

    aev_t = [{"type": "fault", "bus": "bay3", "t_on": 0.1, "t_off": 0.2, "z": 0.05}]
    aev_p = [{"type": "fault", "bus": bmap["bay3"], "t_on": 0.1, "t_off": 0.2, "z": 0.05}]
    af_t = run_andes(g_gen, events=aev_t, tf=0.6, dt=0.01)
    af_p = run_andes(plain, events=aev_p, tf=0.6, dt=0.01)
    assert af_t["converged"] and af_t["stable"] == af_p["stable"]
    assert af_t["max_angle_separation_deg"] == pytest.approx(
        af_p["max_angle_separation_deg"], rel=1e-6
    )


def test_open_coupler_two_fault_levels_duty_and_fuse_ds_lbs_rules():
    # Double busbar with 2 grids of different fault levels and an open coupler CB.
    d = _make("double", ds=False, grids=2).model_dump(mode="json")
    d["external_grids"][0]["s_sc_max_mva"] = 600.0
    d["external_grids"][1]["s_sc_max_mva"] = 150.0
    d["switches"][0]["closed"] = False
    d["switches"][0]["rated_breaking_ka"] = 9.0  # bar1 > 9 kA, bar2 < 9 kA
    pack = load_pack("pack-iec-global")

    g_ab = VoltGrid.model_validate(d)
    d_flip = copy.deepcopy(d)
    d_flip["switches"][0]["bus"], d_flip["switches"][0]["element"] = (
        d_flip["switches"][0]["element"],
        d_flip["switches"][0]["bus"],
    )
    g_ba = VoltGrid.model_validate(d_flip)

    for g in (g_ab, g_ba):
        sc = run_short_circuit(g, rules=pack.rules)
        assert sc.short_circuit["bar1"].ikss_ka > 9.0
        assert sc.short_circuit["bar2"].ikss_ka < 9.0
        row = next(r for r in breaker_duty_table(g, sc) if r["switch_id"] == d["switches"][0]["id"])
        assert row["bus"] == "bar1"
        assert row["status"] == "critical"
        assert "bar1" in row["message"]
        viol = next(v for v in sc.violations if v.element == d["switches"][0]["id"])
        assert viol.severity == "critical"
        assert "bar1" in viol.message

        # ANSI also shows two distinct fault levels across the open coupler
        ansi = run_short_circuit(g, standard="ANSI_C37", rules=pack.rules)
        assert ansi.short_circuit["bar1"].ikss_ka > 9.0
        assert ansi.short_circuit["bar2"].ikss_ka < 9.0
        assert any(v.element == d["switches"][0]["id"] for v in ansi.violations)

    # Kind FUSE judged on breaking capacity only (never making); DS & LBS stay unjudged.
    d_kinds = copy.deepcopy(d)
    d_kinds["switches"][0]["kind"] = "FUSE"
    d_kinds["switches"][0]["rated_breaking_ka"] = 25.0  # ok for ~10.5 kA
    d_kinds["switches"][0]["rated_making_ka"] = 1.0  # would fail if making were checked!
    d_kinds["switches"][1]["kind"] = "LBS"
    d_kinds["switches"][1]["rated_breaking_ka"] = 1.0
    g_ok_fuse = VoltGrid.model_validate(d_kinds)
    sc_ok = run_short_circuit(
        g_ok_fuse,
        rules={"short_circuit": {"require_peak_making_check": True, "breaker_duty_safety_margin_percent": 10}},
    )
    assert not any(v.element == d_kinds["switches"][0]["id"] for v in sc_ok.violations)
    assert not any(v.element == d_kinds["switches"][1]["id"] for v in sc_ok.violations)
    table_ok = {r["switch_id"]: r for r in breaker_duty_table(g_ok_fuse, sc_ok)}
    assert table_ok[d_kinds["switches"][0]["id"]]["status"] == "ok"
    assert d_kinds["switches"][1]["id"] not in table_ok
    assert all(r["kind"] != "DS" for r in table_ok.values())

    # Overloaded fuse emits fuse-worded breaking violation and critical table row
    d_kinds["switches"][0]["rated_breaking_ka"] = 5.0
    g_bad_fuse = VoltGrid.model_validate(d_kinds)
    sc_bad = run_short_circuit(
        g_bad_fuse,
        rules={"short_circuit": {"require_peak_making_check": True}},
    )
    fuse_viols = [v for v in sc_bad.violations if v.element == d_kinds["switches"][0]["id"]]
    assert len(fuse_viols) == 1
    assert fuse_viols[0].rule == "short_circuit.breaker_duty"
    assert "fuse" in fuse_viols[0].message.lower()
    assert "bar1" in fuse_viols[0].message
    fuse_row = next(r for r in breaker_duty_table(g_bad_fuse, sc_bad) if r["switch_id"] == d_kinds["switches"][0]["id"])
    assert fuse_row["status"] == "critical"
    assert "fuse" in fuse_row["message"].lower()


def test_dead_bay_handling_across_studies():
    g = _make("double", ds=False, grids=1)
    d = g.model_dump(mode="json")
    for s in d["switches"]:
        if s["element"] == "bay5":
            s["closed"] = False
    dead = VoltGrid.model_validate(d)

    assert "bay5" in _isolated_buses(dead)
    ansi = run_c37010_short_circuit(dead)
    assert ansi.converged
    assert "bay5" not in ansi.buses
    assert any("bay5" in m for m in ansi.messages)
    assert "bay3" in ansi.buses

    harm = harmonic_scan(dead, {"lv": {5: 20.0}})
    assert harm["buses"]["bay5"]["thd_voltage_percent"] == 0.0
    assert any("bay5" in m for m in harm["messages"])

    # The live part is solved as if the dead bay (with its 4 MW load) were not there.
    without = copy.deepcopy(d)
    without["buses"] = [b for b in d["buses"] if b["id"] != "bay5"]
    without["loads"] = [ld for ld in d["loads"] if ld["bus"] != "bay5"]
    without["switches"] = [s for s in d["switches"] if s["element"] != "bay5"]
    plain, bmap = _plain_equivalent(VoltGrid.model_validate(without))

    dc, dc_p = run_dc_load_flow(dead), run_dc_load_flow(plain)
    assert "bay5" not in dc["bus_angles_deg"]
    assert dc["bus_angles_deg"]["lv"] == pytest.approx(dc_p["bus_angles_deg"]["lv"], abs=1e-9)
    assert any("bay5" in m for m in dc["notes"])

    pytest.importorskip("opendssdirect")
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    od, od_p = run_opendss_load_flow(dead), _on_plain(run_opendss_load_flow, plain)
    assert od["converged"]
    assert "bay5" not in od["bus_voltages"]
    assert any("bay5" in m for m in od["messages"])
    assert od["bus_voltages"]["bay3"]["vm_pu"]["A"] == pytest.approx(
        od_p["bus_voltages"][bmap["bay3"]]["vm_pu"]["A"], rel=1e-6
    )


def test_open_branch_switch_and_in_service_false_on_bus_switch():
    g = _make("single1", ds=False, grids=1)
    d = g.model_dump(mode="json")
    # Add an open line switch on L1; L1 feeds ld_rem on rem
    d["switches"].append(
        {
            "id": "sw_l1_open",
            "kind": "CB",
            "bus": "bay3",
            "element_type": "line",
            "element": "L1",
            "closed": False,
        }
    )
    g_open_line = VoltGrid.model_validate(d)
    assert "rem" in _isolated_buses(g_open_line)
    dc_open = run_dc_load_flow(g_open_line)
    assert "rem" not in dc_open["bus_angles_deg"]
    assert any("rem" in m for m in dc_open["notes"])
    assert [f["id"] for f in dc_open["branch_flows"]] == ["T1"]
    # 10 MW load less 5 MW generation on lv
    assert dc_open["branch_flows"][0]["flow_mw"] == pytest.approx(5.0)

    # With parallel line L2 closed, DC LF, PTDF, OpenDSS, PyPSA treat L1 as out of service (flow 0)
    d["lines"].append(dict(d["lines"][0], id="L2"))
    g_par = VoltGrid.model_validate(d)
    dc = run_dc_load_flow(g_par)
    flows = {f["id"]: f["flow_mw"] for f in dc["branch_flows"]}
    assert "L1" not in flows and "L2" in flows
    ptdf = flow_sensitivities(g_par)
    assert "L1" not in ptdf["ptdf"] and "L2" in ptdf["ptdf"]
    pypsa = pytest.importorskip("pypsa")  # noqa: F841
    pandas = pytest.importorskip("pandas")  # noqa: F841
    from voltengine.solvers.pypsa_opt import run_der_optimization

    der = run_der_optimization(g_par, hours=24)
    assert der["optimal"]

    # in_service=False on a closed bus switch behaves as open everywhere
    d2 = _make("single1", ds=False, grids=1).model_dump(mode="json")
    for s in d2["switches"]:
        if s["element"] == "bay3":
            s["in_service"] = False
    g_oos = VoltGrid.model_validate(d2)
    assert "bay3" in _isolated_buses(g_oos)
    assert "rem" in _isolated_buses(g_oos)
    lf_oos = run_load_flow(g_oos)
    assert lf_oos.buses["rem"].vm_pu != lf_oos.buses["rem"].vm_pu  # NaN
    assert any(v.rule == "model_check.isolated_bus" and v.element == "bay3" for v in check_model(g_oos))
    assert fuse_buses(g_oos).bus_map["bay3"] == "bay3"


def test_lv_total_voltage_drop_crosses_closed_bus_switches():
    d = {
        "schema_version": "1.2",
        "id": "lv",
        "name": "lv",
        "buses": [
            {"id": "hv", "vn_kv": 11.0},
            {"id": "lvb", "vn_kv": 0.4},
            {"id": "bay", "vn_kv": 0.4, "kind": "node"},
            {"id": "end", "vn_kv": 0.4},
        ],
        "external_grids": [{"id": "e", "bus": "hv"}],
        "transformers": [
            {
                "id": "T",
                "hv_bus": "hv",
                "lv_bus": "lvb",
                "sn_mva": 0.63,
                "vn_hv_kv": 11.0,
                "vn_lv_kv": 0.4,
                "vkr_percent": 1.0,
                "vk_percent": 4.0,
            }
        ],
        "lines": [
            {
                "id": "c",
                "from_bus": "bay",
                "to_bus": "end",
                "length_km": 0.3,
                "r_ohm_per_km": 0.2,
                "x_ohm_per_km": 0.08,
                "max_i_ka": 0.4,
            }
        ],
        "loads": [{"id": "l", "bus": "end", "p_mw": 0.15, "q_mvar": 0.05}],
        "switches": [{"id": "s", "kind": "CB", "bus": "lvb", "element_type": "bus", "element": "bay"}],
    }
    g = VoltGrid.model_validate(d)
    rules = {"load_flow": {"voltage_drop_percent": {"total_from_transformer_max": 5.0}}}
    lf = run_load_flow(g, rules=rules)
    assert any(v.rule == "load_flow.voltage_drop_percent" and v.element == "l" for v in lf.violations)


def test_voltage_violations_grouped_for_nodes_but_per_busbar():
    rules = {
        "load_flow": {
            "bus_voltage_pu": {
                "normal_min": 0.95,
                "normal_max": 1.05,
                "warning_min": 0.90,
                "warning_max": 1.10,
            }
        }
    }
    # Single busbar with 6 bay nodes -> voltage violation reported once on bar1.
    d_single = _make("single1", ds=True, grids=1).model_dump(mode="json")
    d_single["external_grids"][0]["vm_pu"] = 0.88
    g_single = VoltGrid.model_validate(d_single)
    lf_s = run_load_flow(g_single, rules=rules)
    v_s = [v.element for v in lf_s.violations if v.rule == "load_flow.bus_voltage_pu"]
    assert v_s == ["bar1", "rem"]  # bar1 once + rem (busbar), no bay nodes!

    # Ring with 6 node corners (no busbar) -> reported once on one node (bay1).
    d_ring = _make("ring", ds=True, grids=1).model_dump(mode="json")
    d_ring["external_grids"][0]["vm_pu"] = 0.88
    g_ring = VoltGrid.model_validate(d_ring)
    lf_r = run_load_flow(g_ring, rules=rules)
    v_r = [v.element for v in lf_r.violations if v.rule == "load_flow.bus_voltage_pu"]
    assert v_r == ["bay1", "rem"]

    # Double busbar with closed coupler: both busbars reported as today, nodes suppressed.
    d_dbl = _make("double", ds=False, grids=1).model_dump(mode="json")
    d_dbl["external_grids"][0]["vm_pu"] = 0.88
    g_dbl = VoltGrid.model_validate(d_dbl)
    lf_d = run_load_flow(g_dbl, rules=rules)
    v_d = [v.element for v in lf_d.violations if v.rule == "load_flow.bus_voltage_pu"]
    assert v_d == ["bar1", "bar2", "rem"]


def test_model_check_dangling_trafo3w_and_bus_switch_warnings():
    # Live template with empty bay6 (kind node) -> no dangling_bus and no isolated_bus.
    g = _make("double", ds=True, grids=1)
    mc = [v for v in check_model(g) if "catalog" not in v.rule]
    assert mc == []

    # transformer3w switch does not raise KeyError in check_model.
    d3 = json.loads((FIXTURES / "trafo3w_mini.volt.json").read_text(encoding="utf-8"))
    t3 = d3["transformers3w"][0]
    d3.setdefault("switches", []).append(
        {"id": "z3", "bus": t3["hv_bus"], "element_type": "transformer3w", "element": t3["id"]}
    )
    assert isinstance(check_model(VoltGrid.model_validate(d3)), list)

    # New warnings: voltage mismatch and self bus switch (plain English, no field names).
    d_bad = _make("ring", ds=False, grids=1).model_dump(mode="json")
    d_bad["switches"][0]["element"] = d_bad["switches"][0]["bus"]  # self switch
    d_bad["switches"].append(
        {"id": "sw_kv", "kind": "CB", "bus": "bay2", "element_type": "bus", "element": "lv"}
    )
    g_bad = VoltGrid.model_validate(d_bad)
    mc_bad = check_model(g_bad)
    self_v = [v for v in mc_bad if v.rule == "model_check.self_bus_switch"]
    kv_v = [v for v in mc_bad if v.rule == "model_check.bus_switch_voltage_mismatch"]
    assert len(self_v) == 1 and self_v[0].severity == "warning"
    assert len(kv_v) == 1 and kv_v[0].severity == "warning"
    assert "vn_kv" not in kv_v[0].message and "element" not in self_v[0].message


def test_raw_export_fuses_and_notes_and_cgmes_warns():
    g = _make("double", ds=True, grids=1)
    raw, notes = grid_to_raw_text(g)
    assert any("merged" in n.lower() and "open" in n.lower() for n in notes)
    # Open bar2 selector DS ids appear in the note
    open_ids = [s.id for s in g.switches if s.element_type == "bus" and not s.closed]
    assert all(oid in " ".join(notes) for oid in open_ids)
    # Round-trip RAW converges with 0 NaN buses
    rt, _ = parse_raw_text(raw)
    lf = run_load_flow(rt)
    assert lf.converged
    assert sum(v.vm_pu != v.vm_pu for v in lf.buses.values()) == 0
    # SEQ export also uses fused bus set
    seq = grid_to_seq_text(g)
    assert seq.rstrip().endswith("Q")

    # CGMES import warns when breakers / disconnectors are skipped
    cim_text = (FIXTURES / "minimal.cim.xml").read_text(encoding="utf-8")
    cim_with_sw = cim_text.replace(
        "</rdf:RDF>",
        '<cim:Breaker rdf:ID="BR1"><cim:IdentifiedObject.name>BR1</cim:IdentifiedObject.name></cim:Breaker></rdf:RDF>',
    )
    _, report = parse_cgmes_text(cim_with_sw)
    assert "Breaker" in report["skipped"]
    assert any("Breaker" in w for w in report["warnings"])


def test_pdf_and_dxf_draw_node_as_dot_not_bar():
    g = _make("single1", ds=False, grids=1)
    pdf_bytes = render_sld_pdf(g, overlay=True)
    assert pdf_bytes.startswith(b"%PDF")
    assert b"bay1" in pdf_bytes or len(pdf_bytes) > 2000

    ezdxf = pytest.importorskip("ezdxf")
    from voltengine.reporting.dxf_export import grid_to_dxf_text

    dxf_text, _ = grid_to_dxf_text(g)
    doc = ezdxf.read(io.StringIO(dxf_text))
    msp = doc.modelspace()
    bus_bars = [e for e in msp.query("LWPOLYLINE") if e.dxf.layer == "VE-BUS"]
    bus_dots = [e for e in msp.query("CIRCLE") if e.dxf.layer == "VE-BUS"]
    # Only bar1, rem, lv are busbars; bay1..bay6 are nodes (circles, not rectangles).
    assert len(bus_bars) == 3
    assert len(bus_dots) == 6


def test_clearing_times_from_relays_crosses_bus_switches():
    # The grid comes in at bay1, and G1 feeds back through T1 at bay4.
    d = _make("single1", ds=True, grids=1).model_dump(mode="json")

    def relay(rid: str, bus: str, tms: float) -> dict:
        return {"id": rid, "bus": bus, "curve": "iec_standard_inverse", "pickup_a": 400.0, "tms": tms}

    def times(*relays: dict) -> tuple[dict, list[str]]:
        g = VoltGrid.model_validate({**d, "relays": list(relays)})
        messages: list[str] = []
        return (
            clearing_times_from_relays(
                g, {"bar1": 8000.0, "bay3": 8000.0}, {"bar1": (8000.0,), "bay3": (8000.0,)}, messages=messages
            ),
            messages,
        )

    # Relays on the bar or on the outgoing bay 3 do not clear either supply.
    got, messages = times(relay("R1", "bar1", 0.1), relay("FDR", "bay3", 0.01))
    assert got == {}
    assert any("the default clearing time of 0.2 s is used" in m for m in messages)
    # Two supplies: a generator feeds through T1, so the time is always assumed.
    # With only IN1 on eg1, IN1 governs at M=20; with IN2 on T1 too, IN2 sees only T1's smaller share and is slower.
    for relays, exp_relay, exp_t in (
        ([relay("IN1", "bay1", 0.5)], "IN1", 0.14 * 0.5 / (20**0.02 - 1) + 0.05),
        ([relay("IN1", "bay1", 0.5), relay("IN2", "bay4", 0.2), relay("FDR", "bay3", 0.01)], "IN2", None),
    ):
        got, messages = times(*relays)
        assert any("Enter the clearing time" in m for m in messages)
        for bus in ("bar1", "bay3"):
            assert (got[bus][0]["relay_id"], got[bus][0]["source"]) == (exp_relay, "assumed")
            if exp_t is not None:
                assert got[bus][0]["time_s"] == pytest.approx(exp_t)
            else:
                assert got[bus][0]["time_s"] > 0.14 * 0.5 / (20**0.02 - 1) + 0.05
