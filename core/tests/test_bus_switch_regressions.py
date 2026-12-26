"""Faults found in the review of closed bus switches (E5), each against an independent reference:
a hand calculation, another solver, or the same network drawn by hand without switches."""

from __future__ import annotations

import io
import math

import pytest

from voltengine.cgm.models import ShortCircuitBusResult, StudyResults, VoltGrid
from voltengine.checks.explainer import explain_grid
from voltengine.checks.tcc import clearing_times_from_relays
from voltengine.reporting.dashboard import build_dashboard
from voltengine.reporting.duty import breaker_duty_table
from voltengine.solvers.ansi_c37010 import run_c37010_short_circuit
from voltengine.solvers.bus_fusion import fuse_buses
from voltengine.solvers.contingency import run_contingencies
from voltengine.solvers.dc_load_flow import run_dc_load_flow
from voltengine.solvers.dynamics import simulate_transient_stability
from voltengine.solvers.raw_export import grid_to_raw_text, grid_to_seq_text
from voltengine.solvers.raw_import import parse_raw_text
from voltengine.solvers.scopf import _run_scopf_heuristic, run_scopf_lp
from voltengine.solvers.sensitivities import flow_sensitivities, voltage_sensitivities
from voltengine.solvers.studies import _isolated_buses, run_load_flow, run_short_circuit


def _bus(bid, kv=33.0, kind="node", x=0.0, y=0.0, width=20.0, **kw):
    return {"id": bid, "name": bid, "vn_kv": kv, "kind": kind, "layout": {"x": x, "y": y, "width": width}, **kw}


def _sw(sid, a, b, closed=True, kind="CB", to="bus", **kw):
    return {"id": sid, "bus": a, "element": b, "element_type": to, "closed": closed, "kind": kind, **kw}


def _ext(eid, bus, mva=500.0, vm=1.0):
    return {"id": eid, "bus": bus, "vm_pu": vm, "s_sc_max_mva": mva, "s_sc_min_mva": 0.8 * mva,
            "rx_max": 0.1, "rx_min": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1}


def _line(lid, a, b, km=5.0, **kw):
    return {"id": lid, "from_bus": a, "to_bus": b, "length_km": km, "r_ohm_per_km": 0.1,
            "x_ohm_per_km": 0.3, "c_nf_per_km": 10.0, "max_i_ka": 0.4, **kw}


def _load(lid, bus, p, q=0.0):
    return {"id": lid, "bus": bus, "p_mw": p, "q_mvar": q}


def _gen(gid, bus, p=20.0, **kw):
    return {"id": gid, "bus": bus, "p_mw": p, "sn_mva": 40.0, "xdss_pu": 0.25, "cos_phi": 0.9, "vn_kv": 33.0, **kw}


def _t3(hv="hv", mv="m", lv="l", kv=(110.0, 33.0, 33.0), **kw):
    return {"id": "t", "hv_bus": hv, "mv_bus": mv, "lv_bus": lv,
            "sn_hv_mva": 63.0, "sn_mv_mva": 40.0, "sn_lv_mva": 40.0,
            "vn_hv_kv": kv[0], "vn_mv_kv": kv[1], "vn_lv_kv": kv[2],
            "vk_hv_percent": 10.0, "vk_mv_percent": 6.0, "vk_lv_percent": 11.0,
            "vkr_hv_percent": 0.3, "vkr_mv_percent": 0.3, "vkr_lv_percent": 0.3,
            "shift_lv_degree": 0.0, "vector_group": "YNyn0yn0", **kw}


def _grid(**kw) -> VoltGrid:
    return VoltGrid.model_validate({"id": "g", "sn_mva": 100.0, **kw})


def _raw_section(text: str, name: str) -> list[list[str]]:
    body = text.split(f"BEGIN {name} DATA", 1)[1].split("\n", 1)[1].split("\n0 /", 1)[0]
    return [[f.strip().strip("'").strip() for f in row.split(",")] for row in body.splitlines() if row.strip()]


# ---------------------------------------------------------------- finding 1: tied windings


def _tied(**kw) -> VoltGrid:
    return _grid(
        buses=[_bus("hv", 110.0, "busbar"), _bus("m", kind="busbar"), _bus("l", kind="busbar"), _bus("far")],
        external_grids=[_ext("e", "hv", 2000.0)],
        transformers3w=[_t3(**kw)],
        lines=[_line("L1", "m", "far")],
        loads=[_load("d", "far", 10.0, 2.0)],
        switches=[_sw("c", "m", "l")],
    )


def test_tied_windings_keep_the_transformer_in_the_fault_study():
    grid = _tied()
    # By hand on 100 MVA: star arms from the pair values (bases 40, 40 and 40 MVA), two in parallel.
    def pair(vk):
        return complex(0.003, math.sqrt((vk / 100.0) ** 2 - 0.003**2)) * 100.0 / 40.0

    hm, ml, hl = pair(10.0), pair(6.0), pair(11.0)
    h, m, low = (hm + hl - ml) / 2, (hm + ml - hl) / 2, (hl + ml - hm) / 2
    source = 100.0 / 2000.0
    source_x = source / math.sqrt(1.01)
    x = source_x + (h + m * low / (m + low)).imag
    r = 0.1 * source_x + (h + m * low / (m + low)).real
    by_hand = 100.0 / (math.sqrt(3) * 33.0) / math.hypot(r, x)

    ansi = run_c37010_short_circuit(grid)
    iec = run_short_circuit(grid).short_circuit
    for bus in ("m", "l"):
        assert ansi.buses[bus].momentary_sym_ka == pytest.approx(by_hand, rel=2e-3)
        # IEC 60909 adds the voltage factor 1.1 and a small transformer correction.
        assert iec[bus].ikss_ka == pytest.approx(1.1 * by_hand, rel=0.02)
    assert any("t" in m and "two-winding" in m for m in ansi.messages)
    assert _isolated_buses(grid) == []
    assert run_contingencies(grid)["base"]["isolated_buses"] == []


@pytest.mark.parametrize(
    "t3, tie, tolerance",
    [
        ({}, ("m", "l"), 1e-6),
        # 5 % between the tied windings: the equivalent leaves out the reactive loss of the
        # circulating current. Without the tap the voltage would be 2.5 % off.
        ({"tap_side": "mv", "tap_pos": 4, "tap_step_percent": 1.25}, ("m", "l"), 4e-3),
        ({"tap_side": "hv", "tap_pos": -3, "tap_step_percent": 1.5}, ("m", "l"), 1e-6),
        ({"kv": (33.0, 33.0, 11.0), "shift_lv_degree": 30.0}, ("hv", "m"), 1e-6),
        ({"kv": (33.0, 11.0, 33.0), "shift_mv_degree": 150.0}, ("hv", "l"), 1e-6),
    ],
)
def test_equivalent_of_tied_windings_matches_the_full_load_flow(t3, tie, tolerance):
    kv = dict(zip(("hv", "m", "l"), t3.get("kv", (110.0, 33.0, 33.0))))
    alone = next(b for b in kv if b not in tie)
    grid = _grid(
        buses=[_bus(b, v, "busbar") for b, v in kv.items()],
        external_grids=[_ext("e", "hv", 2000.0)],
        transformers3w=[_t3(**t3)],
        loads=[_load("d", "l" if alone == "hv" else alone, 15.0, 6.0)],
        switches=[_sw("c", *tie)],
    )
    fusion = fuse_buses(grid)
    assert fusion.tied_transformers3w == ("t",) and not fusion.reduced_grid.transformers3w
    # The full load flow keeps the three windings and the switch.
    full, reduced = run_load_flow(grid).buses, run_load_flow(fusion.reduced_grid).buses
    for bus, rep in fusion.bus_map.items():
        assert reduced[rep].vm_pu == pytest.approx(full[bus].vm_pu, abs=tolerance)
        off = (reduced[rep].va_degree - full[bus].va_degree + 180.0) % 360.0 - 180.0
        assert off == pytest.approx(0.0, abs=0.05)


def test_open_breaker_on_a_tied_winding_leaves_the_other_winding():
    grid = _tied()
    grid.switches.append(grid.switches[0].model_copy(
        update={"id": "w", "bus": "l", "element": "t", "element_type": "transformer3w", "closed": False}))
    source_x = 0.05 / math.sqrt(1.01)
    zk = complex(0.003, math.sqrt(0.1**2 - 0.003**2)) * 2.5  # HV-MV pair only
    by_hand = 100.0 / (math.sqrt(3) * 33.0) / abs(complex(0.1 * source_x, source_x) + zk)
    assert run_c37010_short_circuit(grid).buses["l"].momentary_sym_ka == pytest.approx(by_hand, rel=2e-3)


def test_raw_export_keeps_a_transformer_with_tied_windings():
    grid = _tied()
    back, _ = parse_raw_text(grid_to_raw_text(grid)[0])
    volts = {b.name: r.vm_pu for b in back.buses for r in [run_load_flow(back).buses[b.id]]}
    here = run_load_flow(grid).buses
    assert volts["m"] == pytest.approx(here["m"].vm_pu, abs=2e-4)
    assert volts["far"] == pytest.approx(here["far"].vm_pu, abs=2e-4)


# ---------------------------------------------------------------- finding 9: one winding open


def test_open_breaker_on_one_winding_leaves_the_other_two_in_service():
    grid = _grid(
        buses=[_bus("hv", 110.0, "busbar"), _bus("m", kind="busbar"), _bus("l", 11.0, "busbar")],
        external_grids=[_ext("e", "hv", 2000.0)],
        transformers3w=[_t3(kv=(110.0, 33.0, 11.0))],
        loads=[_load("d", "m", 10.0, 2.0)],
        switches=[_sw("c", "l", "t", closed=False, to="transformer3w")],
    )
    assert _isolated_buses(grid) == ["l"]
    source_x = 0.05 / math.sqrt(1.01)
    zk = complex(0.003, math.sqrt(0.1**2 - 0.003**2)) * 2.5
    by_hand = 100.0 / (math.sqrt(3) * 33.0) / abs(complex(0.1 * source_x, source_x) + zk)
    ansi = run_c37010_short_circuit(grid)
    assert ansi.buses["m"].momentary_sym_ka == pytest.approx(by_hand, rel=2e-3)
    assert "l" not in ansi.buses

    text, _ = grid_to_raw_text(grid)
    assert _raw_section(text, "TRANSFORMER")[0][11] == "3"  # PSS/E: only winding 3 out
    back, _ = parse_raw_text(text)
    after = {b.name: run_load_flow(back).buses[b.id].vm_pu for b in back.buses}
    assert after["m"] == pytest.approx(run_load_flow(grid).buses["m"].vm_pu, abs=2e-4)
    assert math.isnan(after["l"])


# ---------------------------------------------------------------- findings 2, 6, 7, 8, 10: dead bay


def _station(*, dead: bool = False, dead_load: bool = False) -> VoltGrid:
    """Grid at a, generator and loads at b, two lines; optionally a bay behind an open breaker."""
    buses = [_bus("a", kind="busbar"), _bus("n"), _bus("b", kind="busbar")]
    switches = [_sw("s1", "a", "n")]
    loads = [_load("d", "b", 15.0, 3.0)]
    if dead:
        buses.append(_bus("spare"))
        switches.append(_sw("s2", "a", "spare", closed=False))
    if dead_load:
        loads.append(_load("lost", "spare", 3.0, 1.0))
    return _grid(
        buses=buses, switches=switches, loads=loads,
        external_grids=[_ext("e", "a")],
        lines=[_line("L1", "n", "b", 20.0), _line("L2", "a", "b", 30.0)],
        generators=[_gen("g1", "b", 10.0, vm_pu=1.0)],
    )


FAULT = [{"type": "fault", "bus": "b", "time_s": 0.1, "clear_time_s": 0.2}]


def _names_dead_bay(lines) -> bool:
    text = " ".join(lines)
    return "spare" in text and "lost" in text


def test_classical_dynamics_with_a_dead_bay_and_load():
    want = simulate_transient_stability(_station(), events=FAULT, t_end_s=0.6)
    got = simulate_transient_stability(_station(dead=True, dead_load=True), events=FAULT, t_end_s=0.6)
    angles = got["machines"]["g1"]["delta_deg"]
    assert all(math.isfinite(a) for a in angles)
    assert angles == pytest.approx(want["machines"]["g1"]["delta_deg"], rel=1e-6)
    assert got["stable"] == want["stable"]
    assert _names_dead_bay(got["messages"])
    # A fault where there is no supply is refused, not reported as survived.
    refused = simulate_transient_stability(
        _station(dead=True), events=[{**FAULT[0], "bus": "spare"}], t_end_s=0.6)
    assert refused["stable"] is False and "spare" in refused["messages"][-1]


def test_classical_dynamics_never_calls_non_finite_angles_stable():
    got = simulate_transient_stability(
        _station(), machine_params={"g1": {"H": float("nan")}}, t_end_s=0.2)
    assert got["stable"] is False
    assert got["messages"]


def test_dc_studies_with_a_dead_bay():
    want, got = run_dc_load_flow(_station()), run_dc_load_flow(_station(dead=True, dead_load=True))
    assert got["branch_flows"] == want["branch_flows"]
    assert "spare" not in got["bus_angles_deg"]
    assert _names_dead_bay(got["notes"])
    # 5 MW go from a to b over 6 and 9 ohm in parallel.
    flows = {f["id"]: f["flow_mw"] for f in got["branch_flows"]}
    assert flows == pytest.approx({"L1": 3.0, "L2": 2.0})

    ptdf = flow_sensitivities(_station(dead=True))
    assert ptdf["ptdf"]["L1"]["b"] == pytest.approx(-0.6)
    assert "spare" not in ptdf["ptdf"]["L1"] and any("spare" in n for n in ptdf["notes"])
    volts = voltage_sensitivities(_station(dead=True, dead_load=True))
    assert volts["injection_buses"] == ["b"]
    assert all(math.isfinite(v) for row in volts["dv_dq_pu_per_pu"].values() for v in row.values())


def test_dc_load_flow_solves_two_separately_supplied_parts():
    # Open coupler, a grid on each side: 4 MW and 7 MW, each from its own grid.
    grid = _grid(
        buses=[_bus("a", kind="busbar"), _bus("b", kind="busbar"), _bus("c"), _bus("d")],
        external_grids=[_ext("e1", "a"), _ext("e2", "b")],
        switches=[_sw("coupler", "a", "b", closed=False)],
        lines=[_line("L1", "a", "c"), _line("L2", "b", "d")],
        loads=[_load("x", "c", 4.0), _load("y", "d", 7.0)],
    )
    got = run_dc_load_flow(grid)
    assert {f["id"]: f["flow_mw"] for f in got["branch_flows"]} == pytest.approx({"L1": 4.0, "L2": 7.0})
    assert "separate parts" in " ".join(run_scopf_lp(grid)["messages"])


def test_security_study_with_a_dead_bay_still_judges_the_cases():
    # Losing L1 puts 20 MW on L2, rated for about 11 MVA: never "secure" without action.
    raw = _station(dead=True, dead_load=True).model_dump(mode="json")
    raw["generators"][0]["bus"] = "a"  # the LP balances the load with generators
    raw["loads"][0].update(p_mw=20.0)
    raw["lines"][1]["max_i_ka"] = 0.2
    grid = VoltGrid.model_validate(raw)
    rules = {"load_flow": {"thermal_loading_percent": {"line": 100.0}}}
    assert run_contingencies(grid, rules=rules)["base"]["isolated_buses"] == ["spare"]
    assert _run_scopf_heuristic(grid, None, rules, 5, False, 10, 100)["secure"] is False
    by_lp = run_scopf_lp(grid, rules=rules)
    # The programme may shed load to keep L2 within its rating, but it must look at the case.
    assert by_lp["base_opf"]["optimal"]
    assert by_lp["secure"] is False or by_lp["load_shed_mw"]["line_L1"]["b"] > 5.0
    assert _names_dead_bay(by_lp["messages"])


def test_opendss_with_an_empty_dead_bay():
    pytest.importorskip("opendssdirect")
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    want, got = run_opendss_load_flow(_station()), run_opendss_load_flow(_station(dead=True))
    assert got["converged"] and "spare" not in got["bus_voltages"]
    assert any("spare" in m for m in got["messages"])
    for bus in ("a", "n", "b"):
        assert got["bus_voltages"][bus]["vm_pu"]["A"] == pytest.approx(
            want["bus_voltages"][bus]["vm_pu"]["A"], rel=1e-9)


def test_pypsa_with_load_on_a_dead_bay():
    pytest.importorskip("pypsa")
    from voltengine.solvers.pypsa_opt import hosting_capacity, run_der_optimization

    want = run_der_optimization(_station(), hours=4)
    grid = _station(dead=True, dead_load=True)
    got = run_der_optimization(grid, hours=4)
    assert got["optimal"]
    assert got["total_generation_mwh"] == pytest.approx(want["total_generation_mwh"], rel=1e-6)
    assert _names_dead_bay(got["messages"])
    room = hosting_capacity(grid, "spare", hours=4, iterations=4)
    assert room["hosting_mw"] == 0.0 and any("spare" in n for n in room["notes"])


def test_andes_leaves_the_dead_bay_out():
    pytest.importorskip("andes")
    from voltengine.solvers.dynamics_andes import run_andes

    got = run_andes(_station(dead=True, dead_load=True), tf=0.2)
    assert got["converged"] and got["stable"]
    assert "spare" not in got["bus_vm_pu"]  # was reported as 1.0 pu
    assert _names_dead_bay(got["messages"])
    assert got["bus_vm_pu"]["b"][0] == pytest.approx(
        run_load_flow(_station()).buses["b"].vm_pu, abs=1e-3)


def test_dashboard_does_not_pass_voltages_it_does_not_have():
    raw = _station().model_dump(mode="json")
    raw["external_grids"][0]["in_service"] = False
    grid = VoltGrid.model_validate(raw)
    from voltengine.cgm.models import BusResult

    lf = StudyResults(
        study="load_flow", converged=True, solver="t", solver_version="1",
        buses={b.id: BusResult(vm_pu=float("nan"), va_degree=float("nan")) for b in grid.buses})
    from voltengine.packs.loader import load_pack

    board = build_dashboard(grid, load_pack("pack-iec-global"), lf=lf, run_sc=False)
    check = next(c for c in board["checks"] if c["id"] == "load_flow.bus_voltage")
    assert check["status"] == "not_evaluated"


# ---------------------------------------------------------------- finding 3: grids on one group


def test_two_grids_on_one_group_are_one_source():
    # Each of the two has half the fault level, because the grid is a voltage behind its impedance (F57).
    def grid(two: bool, switched: bool) -> VoltGrid:
        g = _station()
        if not switched:
            raw = g.model_dump(mode="json")
            raw["buses"] = [b for b in raw["buses"] if b["id"] != "n"]
            raw["switches"], raw["lines"][0]["from_bus"] = [], "a"
            g = VoltGrid.model_validate(raw)
        if two:
            e = g.external_grids[0]
            for field in ("s_sc_max_mva", "s_sc_min_mva"):
                if getattr(e, field) is not None:
                    setattr(e, field, getattr(e, field) / 2.0)
            g.external_grids.append(
                g.external_grids[0].model_copy(update={"id": "e2", "bus": "n" if switched else "a"}))
        return g

    for events in ([], FAULT):
        want = simulate_transient_stability(grid(False, False), events=events, t_end_s=0.8)
        angle = want["machines"]["g1"]["delta_deg"]
        for two, switched in ((True, True), (True, False), (False, True)):
            got = simulate_transient_stability(grid(two, switched), events=events, t_end_s=0.8)
            assert got["machines"]["g1"]["delta_deg"] == pytest.approx(angle, rel=1e-6)


# ---------------------------------------------------------------- findings 4, 13, 14: relays


def _trip_s(pickup_a: float, tms: float, current_a: float) -> float:
    """IEC standard inverse curve by hand."""
    return 0.14 * tms / ((current_a / pickup_a) ** 0.02 - 1.0)


def test_the_slowest_relay_at_a_single_supply_clears():
    grid = _grid(
        buses=[_bus("bar", kind="busbar")],
        external_grids=[_ext("e", "bar")],
        relays=[{"id": "slow", "bus": "bar", "element": "e", "pickup_a": 400.0, "tms": 0.5},
                {"id": "fast", "bus": "bar", "element": "e", "pickup_a": 50.0, "tms": 0.05}],
    )
    messages: list[str] = []
    # e is 500 MVA at 33 kV (8747.7 A > 20 * 400 = 8000 A), so slow is capped at M = 20.
    bolted = 500e3 / (math.sqrt(3) * 33.0)
    got = clearing_times_from_relays(grid, {"bar": bolted}, {"bar": (bolted,)}, messages=messages)["bar"][0]
    assert (got["relay_id"], got["source"]) == ("slow", "tcc")
    assert got["time_s"] == pytest.approx(_trip_s(400.0, 0.5, 8000.0) + 0.05)
    assert all("assumed" not in m and "no relay" not in m for m in messages)


def test_a_line_that_only_leaves_the_group_is_not_a_supply():
    grid = _grid(
        buses=[_bus("bar", kind="busbar"), _bus("bay"), _bus("in"), _bus("far"), _bus("src", kind="busbar")],
        external_grids=[_ext("e", "src")],
        lines=[_line("feed", "src", "in"), _line("out", "bay", "far")],
        switches=[_sw("s1", "bar", "in"), _sw("s2", "bar", "bay")],
        relays=[{"id": "inc", "bus": "in", "element": "feed", "pickup_a": 400.0, "tms": 0.5},
                {"id": "fdr", "bus": "bay", "element": "out", "pickup_a": 50.0, "tms": 0.05}],
    )
    fault_a = run_short_circuit(grid).short_circuit["bar"].ikss_ka * 1000.0
    got = clearing_times_from_relays(grid, {"bar": fault_a, "bay": fault_a}, {"bar": (fault_a,), "bay": (fault_a,)})
    assert {got[b][0]["relay_id"] for b in ("bar", "bay")} == {"inc"}
    assert {got[b][0]["source"] for b in ("bar", "bay")} == {"tcc"}
    # A supply relay that does not trip gives the 2.0 s assumed placeholder.
    low = clearing_times_from_relays(grid, {"bar": fault_a}, {"bar": (300.0,)})
    assert (low["bar"][0]["time_s"], low["bar"][0]["source"]) == (2.0, "assumed")


# ---------------------------------------------------------------- findings 5, 11, 12: RAW


def test_raw_export_writes_open_line_switches_and_unique_circuits():
    grid = _grid(
        buses=[_bus("a", kind="busbar"), _bus("a1"), _bus("a2"), _bus("b", kind="busbar"), _bus("b1"), _bus("b2")],
        external_grids=[_ext("e", "a")],
        lines=[_line("L1", "a1", "b1"), _line("L2", "b2", "a2", 9.0), _line("L3", "a", "b", 2.0)],
        loads=[_load("d", "b", 10.0, 2.0)],
        switches=[_sw("s1", "a", "a1"), _sw("s2", "a", "a2"), _sw("s3", "b", "b1"), _sw("s4", "b", "b2"),
                  _sw("s5", "a", "L3", closed=False, to="line")],
    )
    text, notes = grid_to_raw_text(grid)
    rows = _raw_section(text, "BRANCH")
    assert [row[23] for row in rows] == ["1", "1", "0"]  # status
    circuits = {(frozenset(row[:2]), row[2]) for row in rows}
    assert len(circuits) == 3
    assert any("L3" in n and "open" in n for n in notes)
    assert {(frozenset(r[:2]), r[2]) for r in _raw_section(grid_to_seq_text(grid), "ZERO SEQ. NON-TRANSFORMER BRANCH")} == circuits

    back, _ = parse_raw_text(text)
    names = {b.name: b.id for b in back.buses}
    assert run_load_flow(back).buses[names["b"]].vm_pu == pytest.approx(
        run_load_flow(grid).buses["b"].vm_pu, abs=1e-4)
    assert run_short_circuit(back).short_circuit[names["b"]].ikss_ka == pytest.approx(
        run_short_circuit(grid).short_circuit["b"].ikss_ka, rel=1e-3)


def test_raw_export_disconnects_out_of_service_buses():
    grid = _grid(
        buses=[_bus("a", kind="busbar"), _bus("b", kind="busbar"), _bus("off", kind="busbar", in_service=False)],
        external_grids=[_ext("e", "a")],
        lines=[_line("L1", "a", "b"), _line("L2", "a", "off")],
        loads=[_load("d", "b", 5.0), _load("x", "off", 4.0)],
        generators=[_gen("g", "off")],
    )
    text, notes = grid_to_raw_text(grid)
    assert [row[3] for row in _raw_section(text, "BUS")] == ["3", "1", "4"]
    assert [row[23] for row in _raw_section(text, "BRANCH")] == ["1", "0"]
    assert [row[2] for row in _raw_section(text, "LOAD")] == ["1", "0"]
    assert any("off" in n for n in notes)
    back, _ = parse_raw_text(text)
    assert [b.in_service for b in back.buses] == [True, True, False]
    assert not any(g.slack for g in back.generators)


# ---------------------------------------------------------------- findings 16, 20, 21: checks


def _duty_case(kind="CB", **ratings) -> tuple[VoltGrid, StudyResults]:
    grid = _grid(
        buses=[_bus("Bar-1", kind="busbar"), _bus("Bar-2", kind="busbar")],
        external_grids=[_ext("e1", "Bar-1"), _ext("e2", "Bar-2")],
        switches=[_sw("K", "Bar-1", "Bar-2", closed=False, kind=kind, **ratings)],
    )
    sc = StudyResults(study="short_circuit", converged=True, solver="t", solver_version="1", short_circuit={
        "Bar-1": ShortCircuitBusResult(ikss_ka=20.99, ip_ka=33.8),
        "Bar-2": ShortCircuitBusResult(ikss_ka=20.47, ip_ka=55.5),
    })
    return grid, sc


def test_duty_table_checks_making_on_the_side_with_the_higher_peak():
    row, = breaker_duty_table(*_duty_case(rated_breaking_ka=25.0, rated_making_ka=45.0))
    assert row["status"] == "critical"
    assert row["bus"] == "Bar-2" and "Bar-2" in row["message"]
    assert row["making_utilization_percent"] == pytest.approx(100 * 55.5 / 45.0)
    assert row["breaking_utilization_percent"] == pytest.approx(100 * 20.99 / 25.0)


def test_low_voltage_drop_is_reported_once_per_load():
    # Two transformers side by side: the load is reached from both.
    trafo = {"hv_bus": "hv", "sn_mva": 0.63, "vn_hv_kv": 11.0, "vn_lv_kv": 0.4,
             "vkr_percent": 1.0, "vk_percent": 4.0}
    grid = _grid(
        buses=[_bus("hv", 11.0), _bus("lv1", 0.4, "busbar"), _bus("lv2", 0.4, "busbar"), _bus("end", 0.4)],
        external_grids=[_ext("e", "hv")],
        transformers=[{"id": "T1", "lv_bus": "lv1", **trafo}, {"id": "T2", "lv_bus": "lv2", **trafo}],
        lines=[_line("c", "lv1", "end", 0.3)],
        loads=[_load("d", "end", 0.15, 0.05)],
        switches=[_sw("s", "lv1", "lv2")],
    )
    lf = run_load_flow(grid, rules={"load_flow": {"voltage_drop_percent": {"total_from_transformer_max": 2.0}}})
    found = [v for v in lf.violations if v.rule == "load_flow.voltage_drop_percent" and v.element == "d"]
    assert len(found) == 1
    assert found[0].value == pytest.approx(100 * (lf.buses["lv1"].vm_pu - lf.buses["end"].vm_pu))


def test_a_fuse_is_called_a_fuse_and_a_margin_warning_a_warning():
    grid, sc = _duty_case("FUSE", rated_breaking_ka=22.0)
    rules = {"short_circuit": {"breaker_duty_safety_margin_percent": 10}}
    item = next(e for e in explain_grid(grid, sc=sc, rules=rules)["explanations"] if e["element"] == "K")
    text = " ".join([item["title"], item["detail"], *item["suggested_actions"]]).lower()
    assert "fuse" in text and "breaker" not in text
    assert "close to" in item["title"] and "Bar-1" in item["detail"]
    board = build_dashboard(grid, {"rules": rules}, sc=sc)
    duty = next(c for c in board["checks"] if c["label"] == "Breaker duty")
    assert "circuit breaker" not in duty["detail"]


# ---------------------------------------------------------------- findings 17, 18, 19: drawings


def _double(first_closed: bool) -> VoltGrid:
    return _grid(
        buses=[_bus("bar1", kind="busbar", width=600.0), _bus("bar2", kind="busbar", y=160.0, width=600.0),
               _bus("j", x=290.0, y=260.0)],
        external_grids=[{**_ext("e", "bar1"), "layout": {"x": 20.0, "y": -140.0}}],
        switches=[_sw("q1", "bar1", "j", first_closed, "DS"), _sw("q2", "bar2", "j", not first_closed, "DS")],
    )


def _dxf_pieces(msp, *layers) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Straight pieces of the wires: lines, and polylines where a wire has bends or arcs."""
    pieces = [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
              for e in msp.query("LINE") if e.dxf.layer in layers]
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer in layers and not e.closed:
            points = [(p[0], p[1]) for p in e.get_points()]
            pieces += zip(points, points[1:])
    return pieces


def _dxf_wires(grid: VoltGrid) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    ezdxf = pytest.importorskip("ezdxf")
    from voltengine.reporting.dxf_export import grid_to_dxf_text

    msp = ezdxf.read(io.StringIO(grid_to_dxf_text(grid)[0])).modelspace()
    return _dxf_pieces(msp, "VE-LINE")


def test_drawings_show_which_disconnector_is_open():
    from pypdf import PdfReader

    from voltengine.reporting.docx_report import _sld_png_bytes
    from voltengine.reporting.sld_pdf import render_sld_pdf

    def words(grid):
        return PdfReader(io.BytesIO(render_sld_pdf(grid))).pages[0].extract_text()

    a, b = _double(True), _double(False)
    assert "q2 [OPEN]" in words(a) and "q1 [OPEN]" not in words(a)
    assert "q1 [OPEN]" in words(b) and "q2 [OPEN]" not in words(b)
    assert _sld_png_bytes(a) != _sld_png_bytes(b)
    out = a.model_copy(update={"switches": [a.switches[0].model_copy(update={"in_service": False}), a.switches[1]]})
    assert "q1 [OPEN]" in words(out)


def test_word_picture_draws_bus_switches_and_connection_points(monkeypatch):
    plt = pytest.importorskip("matplotlib.pyplot")
    from voltengine.reporting.docx_report import _sld_png_bytes

    figures = []
    close = plt.close
    monkeypatch.setattr(plt, "close", lambda fig=None: figures.append(fig))
    assert _sld_png_bytes(_double(True))
    lines = [[*zip(*ln.get_data())] for ln in figures[0].axes[0].lines]
    close(figures[0])
    assert [(300.0, 292.0)] in lines  # the connection point is a dot
    assert [(0.0, 32.0), (600.0, 32.0)] in lines  # the bar has its real length
    assert any(ln[0] == (252.0, 32.0) and ln[-1] == (300.0, 292.0) for ln in lines)  # q1's wire


def test_wires_meet_the_bars_and_pass_a_bar_they_do_not_touch():
    wires = _dxf_wires(_double(True))
    points = [p for wire in wires for p in wire]
    # Each disconnector leaves its own bar inside its length, on two separate lines.
    assert (252.0, -32.0) in points and (300.0, -192.0) in points
    # The wire from bar 1 goes around bar 2 in an arc, never straight across at its own x.
    straight = [w for w in wires if w[0][0] == w[1][0] == 252.0]
    assert straight and not any(min(p[1], q[1]) < -192.0 < max(p[1], q[1]) for p, q in straight)
    assert any(abs(p[0] - 252.0) == pytest.approx(12.0) and p[1] == pytest.approx(-192.0) for p in points)


# ================================================================ second review
# ---------------------------------------------------------------- tied windings: rating


def _tied_station(sn, pairs, load_mw, gen_mw=0.0) -> VoltGrid:
    """``pairs``: impedances HV-MV, HV-LV, MV-LV in percent on the rating of the HV winding."""
    hv, mv, lv = sn
    unit = _t3(sn_hv_mva=hv, sn_mv_mva=mv, sn_lv_mva=lv,
               vk_hv_percent=pairs[0] * mv / hv, vk_lv_percent=pairs[1] * min(hv, lv) / hv,
               vk_mv_percent=pairs[2] * min(mv, lv) / hv,
               vkr_hv_percent=0.01, vkr_mv_percent=0.01, vkr_lv_percent=0.01)
    return _grid(
        buses=[_bus("hv", 110.0, "busbar"), _bus("m", kind="busbar"), _bus("l", kind="busbar")],
        external_grids=[_ext("e", "hv", 5000.0)],
        transformers3w=[unit],
        loads=[_load("d", "m", load_mw)],
        generators=[_gen("g", "l", gen_mw, sn_mva=80.0)] if gen_mw else [],
        switches=[_sw("c", "m", "l")],
    )


@pytest.mark.parametrize("sn, pairs, load_mw", [
    ((63.0, 40.0, 25.0), (10.5, 17.0, 6.5), 60.0),
    ((90.0, 60.0, 45.0), (12.0, 20.0, 7.0), 85.0),
    ((63.0, 31.5, 31.5), (14.0, 14.0, 8.0), 40.0),  # equal shares: the whole unit is the limit
])
def test_tied_windings_are_loaded_like_the_winding_that_fills_first(sn, pairs, load_mw):
    grid = _tied_station(sn, pairs, load_mw)
    full = run_load_flow(grid).transformers3w["t"].loading_percent
    reduced = run_load_flow(fuse_buses(grid).reduced_grid).transformers["t"].loading_percent
    assert reduced == pytest.approx(full, rel=0.03)


def test_no_study_accepts_an_overloaded_tied_winding():
    grid = _tied_station((63.0, 40.0, 25.0), (10.5, 17.0, 6.5), 60.0, gen_mw=30.0)
    lost = grid.model_copy(update={"generators": []})
    full = run_load_flow(lost).transformers3w["t"].loading_percent
    assert full > 140.0
    by_lp = run_scopf_lp(grid)
    assert by_lp["base_opf"]["optimal"]
    # Without the generator the unit can bring in 40 MW: the rest must be shed, or it is not secure.
    assert by_lp["secure"] is False or sum(by_lp["load_shed_mw"]["generator_g"].values()) >= 18.0
    pytest.importorskip("pypsa")
    from voltengine.solvers.pypsa_opt import run_der_optimization

    best = run_der_optimization(lost, hours=2, load_profile=[1.0, 1.0])
    assert not best["optimal"] or best["peak_line_loading_percent"] > 100.0


# ---------------------------------------------------------------- duty: which side a figure is for


def test_duty_row_says_which_side_each_figure_belongs_to():
    grid, sc = _duty_case(rated_breaking_ka=25.0, rated_making_ka=45.0)
    row, = breaker_duty_table(grid, sc)
    assert sc.short_circuit[row["breaking_bus"]].ikss_ka == row["ikss_ka"] == 20.99
    assert sc.short_circuit[row["making_bus"]].ip_ka == row["ip_ka"] == 55.5
    assert (row["breaking_bus"], row["making_bus"]) == ("Bar-1", "Bar-2")
    text = row["message"]
    assert "20.99 kA is on the Bar-1 side" in text and "55.50 kA on the Bar-2 side" in text


# ---------------------------------------------------------------- arc flash: clearing times


def _relay(rid, bus, tms=0.3, pickup=1200.0, element=None):
    d = {"id": rid, "bus": bus, "pickup_a": pickup, "tms": tms}
    if element is not None:
        d["element"] = element
    return d


def _switchboard(*relays, **kw) -> VoltGrid:
    """An 11 kV bar with bays b1, b2 and fb behind closed breakers, and a remote bus."""
    return _grid(
        buses=[_bus("bar", 11.0, "busbar"), *(_bus(b, 11.0) for b in ("b1", "b2", "fb", "far"))],
        switches=[_sw(f"s{b}", "bar", b) for b in ("b1", "b2", "fb")],
        relays=list(relays),
        **{"external_grids": [_ext("e1", "b1", 150.0)], **kw},
    )


def _motor(mid, bus, p=5.0):
    return {"id": mid, "bus": bus, "pn_mech_mw": p, "cos_phi": 0.87, "efficiency_percent": 95.0,
            "lrc_pu": 6.0, "rx": 0.1, "vn_kv": 11.0}


def _pv(sid, bus, mva=0.05):
    return {"id": sid, "bus": bus, "p_mw": mva, "sn_mva": mva}


_OUT = _line("out", "fb", "far", 2.0)
_REMOTE = {"buses": [_bus("bar", 11.0, "busbar"), *(_bus(b, 11.0) for b in ("b1", "b2", "fb", "far"))]}


def _arc_rows(grid: VoltGrid, path="", **options):
    from fastapi.testclient import TestClient

    from voltengine.api.app import app

    reply = TestClient(app).post(f"/checks/arc-flash{path}", json={
        "grid": grid.model_dump(mode="json"), "edition": "2018", "clearing_from_tcc": True, **options})
    assert reply.status_code == 200, reply.text
    if path:
        return reply.content
    return {r["bus_id"]: r for r in reply.json()["rows"]}, reply.json().get("messages", [])


@pytest.mark.parametrize("grid, expected_source, min_floor", [
    # Every supply has a relay with element set -> "tcc" at each relay's share of arcing current.
    (_switchboard(_relay("R1", "b1", 0.1, element="e1"), _relay("R2", "b2", 0.6, element="e2"),
                  external_grids=[_ext("e1", "b1", 150.0), _ext("e2", "b2", 40.0)]), "tcc", 0.0),
    (_switchboard(_relay("R1", "b1", element="eb1"), _relay("R2", "b2", element="eb2"),
                  _relay("R3", "fb", element="efb"), _relay("R4", "bar", element="ebar"),
                  external_grids=[_ext(f"e{b}", b, 150.0) for b in ("b1", "b2", "fb", "bar")]),
     "tcc", 0.0),
    # Small PV and motors no longer make the time "assumed".
    (_switchboard(_relay("R1", "b1", 0.8, element="e1"), lines=[_OUT], static_generators=[_pv("pv", "far")]),
     "tcc", 0.0),
    (_switchboard(_relay("R1", "b1", 0.3, element="e1"), motors=[_motor(f"m{i}", "fb") for i in range(4)]),
     "tcc", 0.0),
    (_switchboard(_relay("R1", "b1", 0.3, element="e1"), lines=[_OUT], motors=[_motor("m", "far")]),
     "tcc", 0.0),
    # Two feeders from one remote station: both relayed -> "tcc"; one relayed -> "assumed"; parallel > 1 -> "assumed".
    (_switchboard(_relay("R1", "b1", 0.4, element="L1"), _relay("R2", "b2", 0.4, element="L2"),
                  external_grids=[_ext("e", "far", 300.0)],
                  lines=[_line("L1", "far", "b1", 1.0), _line("L2", "far", "b2", 1.0)]), "tcc", 0.0),
    (_switchboard(_relay("R1", "b1", 0.4, element="L1"), external_grids=[_ext("e", "far", 300.0)],
                  lines=[_line("L1", "far", "b1", 1.0), _line("L2", "far", "b1", 1.0)]), "assumed", 0.2),
    (_switchboard(_relay("R1", "b1", 0.4, element="L1"), external_grids=[_ext("e", "far", 300.0)],
                  lines=[_line("L1", "far", "b1", 1.0, parallel=2)]), "assumed", 0.2),
    # Two supplies on the bar itself, one with a relay that never trips -> 2.0 s assumed.
    (_switchboard(_relay("R1", "bar", 0.1, element="e1"), _relay("R2", "bar", 0.1, 50000.0, element="e2"),
                  external_grids=[_ext("e1", "bar", 150.0), _ext("e2", "bar", 150.0)]), "assumed", 2.0),
    # Two supplies on one bus and a single relay -> "assumed".
    (_switchboard(_relay("R1", "b1", 0.4, element="e1"),
                  external_grids=[_ext("e1", "b1", 150.0), _ext("e2", "b1", 150.0)]), "assumed", 0.2),
], ids=["two-incomers", "four-incomers", "pv", "motors", "motor-behind-line", "feeders-two-bays",
        "feeders-one-bay", "double-circuit", "two-supplies-one-dead-relay",
        "two-supplies-one-relay"])
def test_an_uncertain_clearing_time_is_never_below_the_slowest_known_relay(grid, expected_source, min_floor):
    rows, messages = _arc_rows(grid)
    for bus in ("bar", "b1", "b2", "fb"):
        row = rows[bus]
        assert row["clearing_source"] == expected_source
        assert row["clearing_time_s"] >= min_floor
        # Arc energy matches entering the derived average and reduced times by hand.
        by_hand, _ = _arc_rows(
            grid,
            clearing_times={bus: row["clearing_time_s"]},
            clearing_times_min={bus: row["clearing_time_min_s"]},
        )
        assert row["incident_energy_cal_cm2"] == pytest.approx(
            by_hand[bus]["incident_energy_cal_cm2"], rel=2e-3)
        if expected_source == "assumed":
            assert any(bus in m and "Enter the clearing time" in m for m in messages)


def test_one_supply_with_tripping_relays_gives_a_derived_time():
    from voltengine.checks.arc_flash_2018 import arcing_currents_2018, typical_geometry

    storage = {"id": "bat", "bus": "far", "p_mw": 0.0, "sn_mva": 0.05, "max_e_mwh": 0.1}
    grid = _switchboard(_relay("R1", "b1", 0.8, element="e1"), _relay("F", "fb", 0.01),
                        lines=[_OUT], loads=[_load("d", "far", 1.0)], storages=[storage])
    rows, messages = _arc_rows(grid)
    ib_ka = run_short_circuit(grid).short_circuit["bar"].ikss_ka
    iarc_ka, iarc_min_ka = arcing_currents_2018(11.0, ib_ka, typical_geometry(11.0)["gap_mm"], "VCB")
    for bus in ("bar", "b1", "b2", "fb"):
        assert rows[bus]["clearing_source"] == "tcc"
        assert rows[bus]["clearing_time_s"] == pytest.approx(_trip_s(1200.0, 0.8, iarc_ka * 1000.0) + 0.05, rel=1e-3)
        assert rows[bus]["clearing_time_min_s"] == pytest.approx(
            _trip_s(1200.0, 0.8, iarc_min_ka * 1000.0) + 0.05, rel=1e-3)
    # The far end has no relay on its incoming supply: the default, and the user is told.
    assert (rows["far"]["clearing_time_s"], rows["far"]["clearing_source"]) == (0.2, "default")
    assert any("far" in m and "default clearing time of 0.2 s" in m for m in messages)
    assert all("bolted fault current" not in m for m in messages)


def test_an_entered_clearing_time_always_wins():
    grid = _switchboard(_relay("F", "fb", 0.1))  # nothing on the incoming bay
    entered = {b: 1.5 for b in ("bar", "b1", "b2", "fb")}
    rows, messages = _arc_rows(grid, clearing_times=entered)
    for bus in entered:
        assert (rows[bus]["clearing_time_s"], rows[bus]["clearing_source"]) == (1.5, "entered")
    assert not any(bus in m for m in messages for bus in entered)
    # Entered for one bus only: closed bus switches join the others to it, so they use it too (F64).
    rows, messages = _arc_rows(grid, clearing_times={"bar": 1.5})
    for bus in entered:
        assert (rows[bus]["clearing_time_s"], rows[bus]["clearing_source"]) == (1.5, "entered")
    assert not any(bus in m for m in messages for bus in entered)


def test_arc_flash_labels_show_the_clearing_time_and_the_warning():
    from pypdf import PdfReader

    def text(**options):
        pages = [p.extract_text() for p in PdfReader(io.BytesIO(_arc_rows(grid, "/labels", **options))).pages]
        # No label is cut by the end of a page.
        assert all(p.count("ARC FLASH HAZARD") == p.count("Minimum arc rating") for p in pages)
        assert all(p.count("ARC FLASH HAZARD") == p.count("Governing case") for p in pages)
        return " ".join(" ".join(pages).split())

    grid = _switchboard(_relay("F", "fb", 0.1))
    default = text()
    assert "0.2 s (default, can be longer)" in default
    assert "no relay on an incoming supply, so the default clearing time of 0.2 s is used" in default
    assert "Enter the clearing time" in default
    assert "1.5 s (entered)" in text(clearing_times={"bar": 1.5})
    grid = _switchboard(_relay("R1", "b1", 0.8, element="e1"))
    assert "s (from relay curve)" in text()
    grid = _switchboard(_relay("R1", "b1", 0.8, element="e1"), generators=[_gen("g", "fb", 1.0, sn_mva=5.0, vn_kv=11.0)])
    assert "s (assumed, can be longer)" in text() and "generator feeds the fault" in text()


# ---------------------------------------------------------------- networks without a supply


def _no_supply() -> VoltGrid:
    return _grid(
        buses=[_bus("a", kind="busbar"), _bus("b", kind="busbar")],
        external_grids=[{**_ext("e", "a"), "in_service": False}],
        lines=[_line("L1", "a", "b"), _line("L2", "a", "b")],
        generators=[_gen("g", "a", 10.0)],
        loads=[_load("d", "b", 10.0)],
    )


def test_a_network_without_a_supply_is_never_secure_or_converged():
    grid = _no_supply()
    assert run_load_flow(grid).converged is False or _isolated_buses(grid) == ["a", "b"]
    by_lp = run_scopf_lp(grid)
    assert by_lp["secure"] is False and by_lp["base_opf"]["optimal"] is False
    assert any("supplies the network" in m for m in by_lp["messages"])
    dc = run_dc_load_flow(grid)
    assert dc["converged"] is False and not dc["branch_flows"]
    assert any("supplies the network" in m for m in dc["notes"])


def test_lp_security_needs_a_base_case_that_solves():
    # 400 MW over 60 km of 33 kV line is far beyond what the voltage can carry.
    grid = _grid(
        buses=[_bus("a", kind="busbar"), _bus("b", kind="busbar")], external_grids=[_ext("e", "a")],
        lines=[_line("L1", "a", "b", 60.0, max_i_ka=20.0), _line("L2", "a", "b", 60.0, max_i_ka=20.0)],
        loads=[_load("d", "b", 400.0)], generators=[_gen("g", "a", 400.0, sn_mva=500.0)],
    )
    assert run_load_flow(grid).converged is False
    got = run_scopf_lp(grid)
    assert got["dispatch_mw"]["g"] == pytest.approx(400.0)  # the linear programme itself has a solution
    assert got["secure"] is False and got["base_opf"]["optimal"] is False
    assert any("load flow" in m and "base" in m for m in got["messages"])


def test_opendss_does_not_invent_a_source():
    pytest.importorskip("opendssdirect")
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    got = run_opendss_load_flow(_no_supply())
    assert got["converged"] is False and not got["bus_voltages"]
    assert any("supplies the network" in m for m in got["messages"])


# ---------------------------------------------------------------- which part is simulated


def test_a_generator_on_a_dead_bay_does_not_stop_the_optimisation():
    pytest.importorskip("pypsa")
    from voltengine.solvers.pypsa_opt import hosting_capacity, run_der_optimization

    raw = _station(dead=True, dead_load=True).model_dump(mode="json")
    raw["generators"].append(_gen("g0", "spare", 2.0))
    grid = VoltGrid.model_validate(raw)
    want = run_der_optimization(_station(), hours=4)
    got = run_der_optimization(grid, hours=4)
    assert got["optimal"]
    assert got["total_generation_mwh"] == pytest.approx(want["total_generation_mwh"], rel=1e-6)
    assert _names_dead_bay(got["messages"])
    room = hosting_capacity(_station(), "b", hours=4, iterations=4)["hosting_mw"]
    assert room > 0.0
    assert hosting_capacity(grid, "b", hours=4, iterations=4)["hosting_mw"] == pytest.approx(room)


def test_andes_uses_the_slack_generator_not_the_first_one():
    pytest.importorskip("andes")
    from voltengine.solvers.dynamics_andes import run_andes

    def held_by_g1(first: list[dict]) -> VoltGrid:
        raw = _station(dead=bool(first)).model_dump(mode="json")
        raw["external_grids"] = []
        raw["generators"] = [*first, {**raw["generators"][0], "slack": True}]
        return VoltGrid.model_validate(raw)

    want, got = run_andes(held_by_g1([]), tf=0.2), run_andes(held_by_g1([_gen("g0", "spare", 1.0)]), tf=0.2)
    assert got["converged"] and set(got["bus_vm_pu"]) == {"a", "n", "b"}
    for bus in want["bus_vm_pu"]:
        assert got["bus_vm_pu"][bus][0] == pytest.approx(want["bus_vm_pu"][bus][0], abs=1e-6)
    # A generator in the live part that is listed first does not take over the slack either.
    got = run_andes(held_by_g1([_gen("g0", "a", 1.0)]), tf=0.2)
    assert got["converged"] and not any("assumed to hold the voltage" in m for m in got["messages"])


def test_andes_names_a_part_with_a_supply_of_its_own():
    pytest.importorskip("andes")
    from voltengine.solvers.dynamics_andes import run_andes

    grid = _grid(
        buses=[_bus(b, kind="busbar") for b in "abcd"],
        external_grids=[_ext("e", "a"), _ext("f", "c")],
        lines=[_line("L1", "a", "b"), _line("L2", "c", "d")],
        generators=[_gen("g1", "b", 5.0), _gen("g2", "d", 5.0)],
        loads=[_load("x", "b", 5.0), _load("y", "d", 5.0)],
    )
    text = " ".join(run_andes(grid, tf=0.2)["messages"])
    assert "Fed by another supply, not simulated" in text
    assert all(name in text.split("Fed by another supply")[1] for name in ("c", "d", "g2"))
    assert "no supply" not in text.lower()
    with pytest.raises(ValueError, match="fed by another supply"):
        run_andes(grid, tf=0.2, events=[{**FAULT[0], "bus": "d"}])


def test_classical_dynamics_says_why_no_machine_can_swing():
    raw = _station(dead=True).model_dump(mode="json")
    raw["generators"][0]["bus"] = "spare"
    got = simulate_transient_stability(VoltGrid.model_validate(raw), events=FAULT, t_end_s=0.3)
    text = " ".join(got["messages"])
    assert got["stable"] is False
    assert "No supply reaches any synchronous generator" in text and "spare" in text


# ---------------------------------------------------------------- DC studies: three windings


def _three_winding_station(line_ka=0.4) -> VoltGrid:
    return _grid(
        buses=[_bus("hv", 110.0, "busbar"), _bus("m", kind="busbar"), _bus("l", kind="busbar"), _bus("far")],
        external_grids=[_ext("e", "hv", 5000.0)],
        transformers3w=[_t3()],
        lines=[_line("L1", "m", "far", max_i_ka=line_ka), _line("L2", "m", "far", max_i_ka=line_ka)],
        loads=[_load("d1", "far", 10.0), _load("d2", "l", 15.0)],
        generators=[_gen("g", "hv", 25.0, vn_kv=110.0)],
    )


def test_dc_studies_see_through_a_three_winding_transformer():
    grid = _three_winding_station()
    dc = run_dc_load_flow(grid)
    # By hand on 100 MVA: pair reactances 0.25, 0.15 and 0.275 pu give the arms of the star.
    h, m, low = (0.25 + 0.275 - 0.15) / 2, (0.25 + 0.15 - 0.275) / 2, (0.275 + 0.15 - 0.25) / 2
    assert dc["converged"]
    assert dc["bus_angles_deg"]["m"] == pytest.approx(-math.degrees(0.25 * h + 0.10 * m))
    assert dc["bus_angles_deg"]["l"] == pytest.approx(-math.degrees(0.25 * h + 0.15 * low))
    flows = {f["id"]: f["flow_mw"] for f in dc["branch_flows"]}
    assert flows["L1"] == pytest.approx(5.0) and flows["L2"] == pytest.approx(5.0)
    # The full load flow agrees to within the losses and voltage drop.
    ac = run_load_flow(grid).buses
    for bus in ("m", "l"):
        assert dc["bus_angles_deg"][bus] == pytest.approx(
            ac[bus].va_degree - ac["hv"].va_degree, abs=0.15)
    assert any("three-winding" in n for n in dc["notes"])
    assert flow_sensitivities(grid)["ptdf"]
    by_lp = run_scopf_lp(grid)
    assert by_lp["base_opf"]["optimal"] and not any("not modelled" in m for m in by_lp["messages"])
    assert by_lp["secure"] is True and by_lp["load_shed_mw"] == {}


def test_lp_security_looks_at_the_load_behind_three_windings():
    # One line alone would carry 10 MW but is rated sqrt(3) * 33 kV * 0.1 kA.
    got = run_scopf_lp(_three_winding_station(line_ka=0.1))
    assert got["base_opf"]["optimal"]
    for case in ("line_L1", "line_L2"):
        assert got["load_shed_mw"][case]["far"] == pytest.approx(10.0 - math.sqrt(3) * 3.3, rel=1e-6)


def test_lp_security_judges_the_three_winding_transformer_itself():
    raw = _three_winding_station().model_dump(mode="json")
    raw["loads"][1]["p_mw"] = 60.0  # on a winding of 40 MVA
    raw["generators"][0].update(p_mw=70.0, sn_mva=100.0)
    grid = VoltGrid.model_validate(raw)
    assert run_load_flow(grid).transformers3w["t"].loading_percent > 150.0
    got = run_scopf_lp(grid)
    assert got["dispatch_mw"]["g"] == pytest.approx(70.0)
    assert got["secure"] is False and any("Three-winding transformer t" in m for m in got["messages"])


# ---------------------------------------------------------------- drawings: wires and their switches


def _dxf_lines(grid: VoltGrid):
    """Straight pieces of all wires, y counted downwards as in the project."""
    ezdxf = pytest.importorskip("ezdxf")
    from voltengine.reporting.dxf_export import grid_to_dxf_text

    msp = ezdxf.read(io.StringIO(grid_to_dxf_text(grid)[0])).modelspace()
    return [((p[0], -p[1]), (q[0], -q[1])) for p, q in _dxf_pieces(msp, "VE-LINE", "VE-EQUIPMENT")]


def _word_lines(grid: VoltGrid):
    plt = pytest.importorskip("matplotlib.pyplot")
    from voltengine.reporting.docx_report import _sld_png_bytes

    figures = []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(plt, "close", lambda fig=None: figures.append(fig))
        assert _sld_png_bytes(grid)
    found = []
    for ln in figures[0].axes[0].lines:
        if ln.get_zorder() == 1:
            points = [*zip(*ln.get_data())]
            found += [*zip(points, points[1:])]
    plt.close(figures[0])
    return found


def _pdf_lines(grid: VoltGrid):
    """Wires as handed to the PDF canvas, back in project coordinates."""
    from reportlab.pdfgen import canvas

    from voltengine.reporting import sld_pdf

    raw: list[tuple] = []
    with pytest.MonkeyPatch.context() as patch:
        real_line, real_rect = canvas.Canvas.line, canvas.Canvas.rect
        bars: list[tuple] = []
        patch.setattr(canvas.Canvas, "line", lambda c, *a: (raw.append((a, c._lineWidth)), real_line(c, *a))[1])
        patch.setattr(canvas.Canvas, "rect", lambda c, x, y, w, h, **k: (
            bars.append((x, y + h / 2, w)), real_rect(c, x, y, w, h, **k))[1])
        assert sld_pdf.render_sld_pdf(grid).startswith(b"%PDF")
    # The first bar is drawn at its own place and length: this gives the scale.
    bus = grid.buses[0]
    x0, y0, w = next(b for b in bars if b[2] > 100.0 and b[2] < 700.0)
    scale = w / bus.layout.width

    def back(x, y):
        return (bus.layout.x + (x - x0) / scale, bus.layout.y + 32.0 - (y - y0) / scale)

    lines = [((back(*a[:2]), back(*a[2:])), width) for a, width in raw]
    blanks = [seg for seg, width in lines if width >= 4.0]
    wires = [seg for seg, width in lines if width < 4.0]
    return wires, blanks


def _at(wires, x, y) -> bool:
    """Is there ink of an upright wire at this point?"""
    return any(abs(p[0] - x) < 0.5 and abs(q[0] - x) < 0.5
               and min(p[1], q[1]) - 0.1 <= y <= max(p[1], q[1]) + 0.1 for p, q in wires)


def _upright_x(wires, y) -> list[float]:
    """Places where upright wires pass the level ``y``."""
    return sorted({round(p[0], 0) for p, q in wires
                   if abs(p[0] - q[0]) < 0.5 and min(p[1], q[1]) < y < max(p[1], q[1])})


RENDERERS = pytest.mark.parametrize(
    "wires_of", [_dxf_lines, _word_lines, lambda g: _pdf_lines(g)[0]], ids=["dxf", "word", "pdf"])
WITH_GAPS = pytest.mark.parametrize("wires_of", [_dxf_lines, _word_lines], ids=["dxf", "word"])


def _two_bars(**kw) -> VoltGrid:
    return _grid(buses=[_bus("A", kind="busbar", width=700.0), _bus("B", kind="busbar", y=400.0, width=700.0)],
                 external_grids=[{**_ext("e", "A"), "layout": {"x": 20.0, "y": -140.0}}], **kw)


def _tr(tid, x=100.0):
    return {"id": tid, "hv_bus": "A", "lv_bus": "B", "sn_mva": 10.0, "vn_hv_kv": 33.0, "vn_lv_kv": 33.0,
            "vk_percent": 8.0, "vkr_percent": 0.5, "layout": {"x": x, "y": 170.0}}


@RENDERERS
@pytest.mark.parametrize("grid", [
    _two_bars(lines=[_line("L1", "A", "B"), _line("L2", "A", "B"), _line("L3", "A", "B")]),
    _two_bars(switches=[_sw("K1", "A", "B"), _sw("K2", "A", "B", closed=False), _sw("K3", "A", "B")]),
    _two_bars(lines=[_line("L1", "A", "B")], transformers=[_tr("T1"), _tr("T2", 400.0)]),
], ids=["lines", "switches", "mixed"])
def test_parallel_connections_have_a_wire_each(grid, wires_of):
    places = _upright_x(wires_of(grid), 395.0)  # just above bar B
    assert len(places) == 3
    assert min(b - a for a, b in zip(places, places[1:])) >= 24.0


@WITH_GAPS
@pytest.mark.parametrize("kind", ["CB", "DS", "LBS", "FUSE"])
def test_an_open_switch_leaves_a_gap_in_its_own_wire_only(kind, wires_of):
    def ink(l2_closed, t2_closed):
        """Per wire: is the wire whole next to bar A, where its switch sits?"""
        grid = _two_bars(
            lines=[_line("L1", "A", "B"), _line("L2", "A", "B")], transformers=[_tr("T1"), _tr("T2")],
            switches=[_sw("Q1", "A", "L1", kind=kind, to="line"),
                      _sw("Q2", "A", "L2", l2_closed, kind=kind, to="line"),
                      _sw("Q3", "A", "T1", kind=kind, to="transformer"),
                      _sw("Q4", "A", "T2", t2_closed, kind=kind, to="transformer")])
        wires = wires_of(grid)
        places = _upright_x(wires, 425.0) or _upright_x(wires, 34.0)
        return [all(_at(wires, x, y) for y in range(34, 100)) for x in places if x != 78.0]

    assert ink(True, True).count(False) == 0
    assert ink(False, True).count(False) == 1
    assert ink(True, False).count(False) == 1
    assert ink(False, False).count(False) == 2


def test_word_picture_puts_line_switches_on_their_line():
    plt = pytest.importorskip("matplotlib.pyplot")
    from voltengine.reporting.docx_report import _sld_png_bytes

    grid = _two_bars(lines=[_line("L1", "A", "B"), _line("L2", "A", "B")],
                     switches=[_sw("Q1", "A", "L1", to="line"), _sw("Q2", "B", "L2", to="line")])
    figures = []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(plt, "close", lambda fig=None: figures.append(fig))
        assert _sld_png_bytes(grid)
    boxes = [p.get_extents().transformed(figures[0].axes[0].transData.inverted())
             for p in figures[0].axes[0].patches]
    centres = [((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2) for b in boxes if b.width < 60.0]
    plt.close(figures[0])
    lines = _upright_x(_word_lines(grid), 230.0)
    assert len(lines) == 2 and len(centres) == 2
    assert sorted(round(x) for x, _ in centres) == pytest.approx(lines, abs=1.0)
    near_a, near_b = sorted(y for _, y in centres)
    assert 32.0 < near_a < 130.0 and 330.0 < near_b < 432.0  # each at its own bus


@RENDERERS
def test_every_wire_goes_around_a_bar_it_does_not_end_on(wires_of):
    grid = _grid(
        buses=[_bus("A", kind="busbar", width=700.0), _bus("B", kind="busbar", y=200.0, width=700.0),
               _bus("C", kind="busbar", y=450.0, width=200.0)],
        external_grids=[{**_ext("e", "A"), "layout": {"x": 20.0, "y": -140.0}}],
        lines=[_line("L1", "A", "C")],
        loads=[{**_load("d1", "A", 3.0), "layout": {"x": 300.0, "y": 380.0}},
               {**_load("d2", "B", 3.0), "layout": {"x": 500.0, "y": 380.0}}],
        switches=[_sw("K", "A", "B", closed=False)],
    )
    wires = wires_of(grid)
    # L1 at x = 100 and the load of A at 358 pass bar B (level 232) in an arc.
    for x in (100.0, 358.0):
        assert _at(wires, x, 210.0) and _at(wires, x, 260.0)
        assert not _at(wires, x, 232.0)
        assert any(abs(abs(p[0] - x) - 12.0) < 0.5 and abs(p[1] - 232.0) < 0.5 for seg in wires for p in seg)
    assert _at(wires, 558.0, 232.0)  # the load of B does end on it


@RENDERERS
def test_residential_feeders_end_on_their_own_bar(wires_of):
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "docs" / "sample-projects" / "residential-lv.json"
    grid = VoltGrid.model_validate(json.loads(path.read_text(encoding="utf-8")))
    bars = {b.id: (b.layout.x, b.layout.x + b.layout.width, b.layout.y + 32.0) for b in grid.buses}
    # Cables come from above; the loads hang below the bars.
    ends = [q for seg in wires_of(grid) for p, q in (seg, seg[::-1]) if p[1] < q[1]]
    for ln in grid.lines:
        x0, x1, level = bars[ln.to_bus]
        others = [b for bid, b in bars.items() if bid != ln.to_bus and b[2] == level]
        own = [x for x, y in ends if abs(y - level) < 0.5 and x0 - 0.5 <= x <= x1 + 0.5
               and not any(o0 + 0.5 < x < o1 - 0.5 for o0, o1, _ in others)]
        assert own, f"{ln.id} does not end on a clear part of its bar"


def test_a_switch_symbol_does_not_cut_the_bar():
    # Far bays make the scale small, so symbols come close to the bars.
    grid = _grid(
        buses=[_bus("A", kind="busbar", width=2000.0), _bus("B", kind="busbar", y=140.0, width=300.0)],
        external_grids=[{**_ext("e", "A"), "layout": {"x": 20.0, "y": -140.0}}],
        lines=[_line("L1", "A", "B")], switches=[_sw("Q", "A", "L1", closed=False, to="line")])
    from reportlab.pdfgen import canvas

    from voltengine.reporting.sld_pdf import render_sld_pdf

    order: list[str] = []
    with pytest.MonkeyPatch.context() as patch:
        line, rect = canvas.Canvas.line, canvas.Canvas.rect
        patch.setattr(canvas.Canvas, "line", lambda c, *a: (
            order.append("blank") if c._lineWidth >= 4.0 else None, line(c, *a))[1])
        patch.setattr(canvas.Canvas, "rect", lambda c, x, y, w, h, **k: (
            order.append("bar") if 80.0 < w and h < 9.0 else None, rect(c, x, y, w, h, **k))[1])
        render_sld_pdf(grid)
    assert "blank" in order and "bar" in order
    assert max(i for i, o in enumerate(order) if o == "blank") < order.index("bar")


# ================================================================ third review
# ---------------------------------------------------------------- arc flash: what feeds the fault


_FEEDERS = {
    "generator": {"generators": [_gen("x", "fb", 1.0, sn_mva=5.0, vn_kv=11.0)]},
    "induction motor": {"motors": [_motor("x", "fb", 2.0)]},
    "synchronous motor": {"motors": [{**_motor("x", "fb", 2.0), "kind": "synchronous", "xdss_pu": 0.2}]},
    "inverter": {"static_generators": [_pv("x", "fb", 5.0)]},
    "storage": {"storages": [{"id": "x", "bus": "fb", "p_mw": 0.0, "sn_mva": 40.0, "max_e_mwh": 1.0}]},
    "motor load": {"loads": [{**_load("x", "fb", 20.0, 12.0), "kind": "motor"}]},
    "motor load without power": {"loads": [{**_load("x", "fb", 0.0), "kind": "motor"}]},
    "load": {"loads": [_load("x", "fb", 20.0, 12.0)]},
}


@pytest.mark.parametrize("kind", _FEEDERS)
@pytest.mark.parametrize("case", ["max", "min"])
@pytest.mark.parametrize("standard", [None, "ANSI_C37"])
def test_a_relay_time_is_certain_only_when_nothing_else_adds_current(standard, case, kind):
    grid = _switchboard(_relay("R1", "b1", 0.8, element="e1"), **_FEEDERS[kind])
    row = _arc_rows(grid, case=case, standard=standard)[0]["bar"]
    # Motors and loads are omitted from relay currents; generators and >5% inverters/storages force "assumed".
    # In IEC min (120 MVA), the 5 MVA inverter exceeds 5% of Ib; in max (150 MVA) it is 4%.
    uncertain = kind in ("generator", "storage") or (kind == "inverter" and case == "min" and standard is None)
    assert row["clearing_source"] == ("assumed" if uncertain else "tcc")


def test_the_minimum_case_keeps_a_fast_relay_time_beside_a_motor():
    fast = {**_relay("R1", "b1", 0.05, element="e1"), "curve": "definitive_time"}
    grid = _switchboard(fast, motors=[_motor("m", "fb", 2.0)])
    for case in ("min", "max"):
        row = _arc_rows(grid, case=case)[0]["bar"]
        assert (row["clearing_time_s"], row["clearing_source"]) == (pytest.approx(0.1), "tcc")


def _label_text(grid, **options) -> str:
    from pypdf import PdfReader

    pages = PdfReader(io.BytesIO(_arc_rows(grid, "/labels", **options))).pages
    return " ".join(" ".join(p.extract_text() for p in pages).split())


@pytest.mark.parametrize("by", ["api", "mcp"])
def test_a_label_shows_the_time_of_the_printed_energy(by):
    from voltengine.mcp_server import handle_arc_flash
    from voltengine.reporting.labels import render_arc_flash_labels_pdf
    from pypdf import PdfReader

    grid = _grid(buses=[_bus("A", 11.0)], external_grids=[_ext("e", "A", 150.0)])
    times = {"clearing_times": {"A": 0.1}, "clearing_times_min": {"A": 1.5}}
    if by == "api":
        row, text = _arc_rows(grid, **times)[0]["A"], _label_text(grid, **times)
    else:
        row, = handle_arc_flash({"grid": grid.model_dump(mode="json"), "edition": "2018", **times})["rows"]
        pdf = PdfReader(io.BytesIO(render_arc_flash_labels_pdf([row])))
        text = " ".join(pdf.pages[0].extract_text().split())
    assert row["governing_case"] == "reduced"
    assert (row["clearing_source"], row["clearing_source_min"]) == ("entered", "entered")
    assert f"{row['incident_energy_cal_cm2']} cal" in text
    assert "1.5 s (entered)" in text and "0.1 s" not in text


def test_the_time_of_the_reduced_case_has_its_own_source():
    grid = _grid(buses=[_bus("A", 11.0)], external_grids=[_ext("e", "A", 150.0)])
    row = _arc_rows(grid, clearing_times_min={"A": 1.5})[0]["A"]
    assert (row["clearing_source"], row["clearing_source_min"]) == ("default", "entered")
    assert "1.5 s (entered)" in _label_text(grid, clearing_times_min={"A": 1.5})
    row = _arc_rows(grid, clearing_times={"A": 0.1})[0]["A"]
    assert (row["clearing_time_min_s"], row["clearing_source_min"]) == (0.1, "entered")


@pytest.mark.parametrize("edition", ["2002", "2018"])
@pytest.mark.parametrize("by", ["api", "mcp"])
def test_a_bus_without_supply_is_no_arc_flash_result(edition, by):
    from fastapi.testclient import TestClient

    from voltengine.api.app import app
    from voltengine.mcp_server import handle_arc_flash

    grid = _grid(buses=[_bus("A", 11.0), _bus("dead", 11.0)], external_grids=[_ext("e", "A", 150.0)],
                 switches=[_sw("K", "A", "dead", closed=False)])
    assert not run_short_circuit(grid).short_circuit["dead"].ikss_ka > 0.0
    payload = {"grid": grid.model_dump(mode="json"), "edition": edition, "clearing_from_tcc": True}
    if by == "api":
        reply = TestClient(app).post("/checks/arc-flash", json=payload)
        assert reply.status_code == 200
        body = reply.json()
    else:
        body = handle_arc_flash(payload)
    rows = {r["bus_id"]: r for r in body["rows"]}
    assert rows["A"]["incident_energy_cal_cm2"] > 0.0
    assert rows["dead"]["error"] == "no bus voltage or fault current"
    assert not {"incident_energy_cal_cm2", "ppe_category", "clearing_time_s"} & set(rows["dead"])
    assert not any("dead" in m for m in body.get("messages", []))


def test_a_bus_without_supply_gets_no_label():
    from voltengine.reporting.labels import render_arc_flash_labels_pdf

    grid = _grid(buses=[_bus("A", 11.0), _bus("dead", 11.0)], external_grids=[_ext("e", "A", 150.0)],
                 switches=[_sw("K", "A", "dead", closed=False)])
    text = _label_text(grid)
    assert text.count("ARC FLASH HAZARD") == 1 and "dead" not in text
    with pytest.raises(ValueError, match="No usable"):
        render_arc_flash_labels_pdf([{"bus_id": "dead", "incident_energy_cal_cm2": math.nan, "ppe_category": ">4"}])


# ---------------------------------------------------------------- windings on dead buses


def _ring_with_unit(**dead) -> VoltGrid:
    """hv feeds m twice: by a two-winding unit and by a three-winding unit of the same reactance."""
    return _grid(
        buses=[_bus("hv", 110.0), _bus("m"), _bus("l", in_service=not dead.get("bus_off", False))],
        external_grids=[_ext("e", "hv")], loads=[_load("d", "m", 12.0)],
        transformers3w=[_t3()],
        transformers=[{"id": "t2", "hv_bus": "hv", "lv_bus": "m", "sn_mva": 40.0, "vn_hv_kv": 110.0,
                       "vn_lv_kv": 33.0, "vk_percent": 10.0, "vkr_percent": 0.3, "shift_degree": 0.0}],
        switches=[_sw("Q", "l", "t", closed=False, to="transformer3w")] if dead.get("switch_open") else [],
    )


def test_a_winding_on_a_dead_bus_counts_as_open_in_the_dc_studies():
    grid = _ring_with_unit(bus_off=True)
    result = run_dc_load_flow(grid)
    assert result["converged"]
    # Both units have 10 % on 40 MVA between hv and m, so each carries half.
    flows = {f["id"]: f["flow_mw"] for f in result["branch_flows"]}
    assert flows["t2"] == pytest.approx(6.0, rel=1e-6)
    by_switch = run_dc_load_flow(_ring_with_unit(switch_open=True))
    assert result["bus_angles_deg"]["m"] == pytest.approx(by_switch["bus_angles_deg"]["m"])
    assert flow_sensitivities(grid)["ptdf"]["t2"]["m"] == pytest.approx(-0.5, rel=1e-6)
    # Against the full load flow of the same network.
    ac = run_load_flow(grid)
    assert ac.transformers["t2"].p_from_mw == pytest.approx(6.0, abs=0.1)


def _loaded_unit(p_mw: float, **kw) -> VoltGrid:
    return _grid(
        buses=[_bus("hv", 110.0), _bus("m"), _bus("l", in_service=False)], external_grids=[_ext("e", "hv")],
        generators=[_gen("g", "hv", p_mw, sn_mva=150.0, vn_kv=110.0)],
        loads=[_load("d", "m", p_mw)], transformers3w=[_t3()], **kw)


@pytest.mark.parametrize("p_mw, secure", [(20.0, True), (80.0, False)])
def test_security_with_a_winding_on_a_dead_bus(p_mw, secure):
    grid = _loaded_unit(p_mw)
    flow = run_load_flow(grid)
    assert flow.converged
    # By hand: current in the 40 MVA winding over its rated current.
    loading = 100.0 * flow.transformers3w["t"].i_mv_ka * math.sqrt(3.0) * 33.0 / 40.0
    assert flow.transformers3w["t"].loading_percent == pytest.approx(loading)
    got = run_scopf_lp(grid)
    assert got["base_opf"]["optimal"]
    assert (loading <= 100.0) is secure
    assert got["secure"] is secure
    assert any("Three-winding transformer t is loaded" in m for m in got["messages"]) is not secure


def test_a_bus_whose_only_unit_has_no_other_live_winding_is_reported():
    grid = _grid(buses=[_bus("hv", 110.0, in_service=False), _bus("m"), _bus("l", in_service=False), _bus("s")],
                 external_grids=[_ext("e", "s")], transformers3w=[_t3()])
    from voltengine.checks.model_check import check_model

    apart = grid.model_copy(update={"transformers3w": []})
    about_m, expected = ([v.rule for v in check_model(g) if v.element == "m"] for g in (grid, apart))
    assert expected and about_m == expected


# ---------------------------------------------------------------- drawings: symbols on their wires


@pytest.mark.parametrize("kind", ["CB", "DS", "LBS", "FUSE"])
def test_only_an_open_switch_interrupts_its_wire_in_the_pdf(kind):
    grid = _two_bars(lines=[_line("L1", "A", "B"), _line("L2", "A", "B")],
                     switches=[_sw("Q1", "A", "L1", kind=kind, to="line"),
                               _sw("Q2", "A", "L2", closed=False, kind=kind, to="line")])
    _, blanks = _pdf_lines(grid)
    from voltengine.reporting.sld_pdf import _collect_nodes

    node = _collect_nodes(grid)["Q2"]
    assert len(blanks) == 1
    assert blanks[0][0][0] == pytest.approx(node["x"] + node["w"] / 2.0, abs=0.5)


@RENDERERS
def test_a_three_winding_unit_stands_at_its_own_place(wires_of):
    unit = {**_t3("H", "M", "X", kv=(33.0, 33.0, 33.0)), "layout": {"x": 142.0, "y": 220.0}}
    grid = _grid(
        buses=[_bus("H", kind="busbar", y=100.0, width=400.0), _bus("M", kind="busbar", y=400.0, width=400.0),
               _bus("X", kind="busbar", y=700.0, width=400.0)],
        external_grids=[{**_ext("e", "H"), "layout": {"x": 142.0, "y": -60.0}}],
        transformers3w=[unit], switches=[_sw("Q2", "M", "t", closed=False, to="transformer3w")])
    ends = [p for seg in wires_of(grid) for p in seg]
    assert sum(math.dist(p, (200.0, 263.0)) < 0.5 for p in ends) == 3
    # Without a place of its own it stands in the middle of its buses.
    if wires_of in (_dxf_lines, _word_lines):
        bare = grid.model_copy(update={"transformers3w": [
            grid.transformers3w[0].model_copy(update={"layout": type(grid.transformers3w[0].layout)()})]})
        ends = [p for seg in wires_of(bare) for p in seg]
        assert any(math.dist(p, (200.0, 432.0)) < 0.5 for p in ends)


def test_assumed_three_winding_group_is_named_and_stays_assumed_when_windings_are_joined():
    from voltengine.solvers.bus_fusion import fuse_buses
    from voltengine.solvers.studies import _assumed_vector_group_message

    data = {
        "id": "g",
        "name": "g",
        "buses": [{"id": "h", "vn_kv": 110}, {"id": "m", "vn_kv": 20}, {"id": "l", "vn_kv": 20}],
        "external_grids": [{"id": "e", "bus": "h", "s_sc_max_mva": 1000, "rx_max": 0.1}],
        "transformers3w": [
            {
                "id": "T3", "hv_bus": "h", "mv_bus": "m", "lv_bus": "l",
                "sn_hv_mva": 40, "sn_mv_mva": 20, "sn_lv_mva": 20,
                "vn_hv_kv": 110, "vn_mv_kv": 20, "vn_lv_kv": 20,
                "vk_hv_percent": 10, "vk_mv_percent": 10, "vk_lv_percent": 10,
                "vkr_hv_percent": 0.5, "vkr_mv_percent": 0.5, "vkr_lv_percent": 0.5,
                "vector_group": "Yy0y0", "shift_mv_degree": 0, "shift_lv_degree": 0,
                "tags": {"vector_group_assumed": "Yy0y0"},
            }
        ],
    }
    grid = VoltGrid.model_validate(data)
    assert "T3" in _assumed_vector_group_message(grid)
    data["switches"] = [{"id": "s", "bus": "m", "element": "l", "element_type": "bus", "closed": True}]
    joined = fuse_buses(VoltGrid.model_validate(data)).reduced_grid
    unit = joined.transformers[0]
    assert unit.tags["vector_group_assumed"] == unit.vector_group
    assert "T3" in _assumed_vector_group_message(joined)
    data["transformers3w"][0]["tags"] = {}
    assert _assumed_vector_group_message(VoltGrid.model_validate(data)) is None
