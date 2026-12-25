"""Independent hand checks for Brief 16 numerical methods."""
import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.reliability import run_reliability
from voltengine.solvers.unbalanced_lf import run_unbalanced_load_flow
from voltengine.solvers.studies import run_load_flow


def grid(load_p=0.03, phases="abc", split=None):
    load = {"id": "ld", "bus": "b2", "p_mw": load_p, "q_mvar": 0.0, "customers": 10, "phases": phases}
    if split:
        load.update(split)
    return VoltGrid.model_validate({"id": "hand-feeder", "schema_version": "1.1", "frequency_hz": 50, "sn_mva": 1,
        "buses": [{"id":"b1","vn_kv":0.4},{"id":"b2","vn_kv":0.4}],
        "external_grids":[{"id":"src","bus":"b1","s_sc_max_mva":1000,"s_sc_min_mva":1000,"rx_max":0.1,"rx_min":0.1,"x0x_max":1,"r0x0_max":0.1}],
        "lines":[{"id":"l","from_bus":"b1","to_bus":"b2","length_km":0.1,"r_ohm_per_km":0.2,"x_ohm_per_km":0.1,"r0_ohm_per_km":0.6,"x0_ohm_per_km":0.3,"c0_nf_per_km":0,"max_i_ka":1,"reliability":{"failure_rate_per_km_year":0.2,"repair_time_h":5,"switching_time_h":0.5}}],
        "loads":[load]})


def test_reliability_hand_calculation_single_line():
    # One line, no breakers: lambda = 0.2 /km-y x 0.1 km = 0.02 /y, repair 5 h (nothing to switch to).
    # U = 0.1 h/y; 10 customers: SAIFI 0.02, SAIDI 0.1, CAIDI 5 h; ENS 0.1 x 0.03 MW = 0.003 MWh/y.
    result = run_reliability(grid())
    assert result["load_points"]["ld"]["lambda_per_year"] == pytest.approx(0.02)
    assert result["load_points"]["ld"]["u_h_per_year"] == pytest.approx(0.1)
    assert result["saifi"] == pytest.approx(0.02)
    assert result["saidi"] == pytest.approx(0.1)
    assert result["caidi"] == pytest.approx(5.0)
    assert result["ens_mwh"] == pytest.approx(0.003)


def _feeder(with_tie: bool = False) -> VoltGrid:
    """src(b1) -CB- l1 -> b2 (LP1, 10 cust) -DS- l2 -> b3 (LP2, 20 cust) [-open- l3 <- b4 (src2)]."""
    rel1 = {"failure_rate_per_year": 0.1, "repair_time_h": 5, "switching_time_h": 1}
    rel2 = {"failure_rate_per_year": 0.2, "repair_time_h": 4, "switching_time_h": 1}
    line = {"length_km": 1, "r_ohm_per_km": 0.2, "x_ohm_per_km": 0.1, "max_i_ka": 1}
    data = {
        "id": "feeder", "schema_version": "1.1",
        "buses": [{"id": f"b{i}", "vn_kv": 11} for i in (1, 2, 3, 4)],
        "external_grids": [{"id": "s1", "bus": "b1", "s_sc_max_mva": 100}],
        "lines": [
            {"id": "l1", "from_bus": "b1", "to_bus": "b2", "reliability": rel1, **line},
            {"id": "l2", "from_bus": "b2", "to_bus": "b3", "reliability": rel2, **line},
        ],
        "switches": [
            {"id": "cb1", "kind": "CB", "bus": "b1", "element_type": "line", "element": "l1"},
            {"id": "ds2", "kind": "DS", "bus": "b2", "element_type": "line", "element": "l2"},
        ],
        "loads": [
            {"id": "lp1", "bus": "b2", "p_mw": 1.0, "q_mvar": 0, "customers": 10},
            {"id": "lp2", "bus": "b3", "p_mw": 2.0, "q_mvar": 0, "customers": 20},
        ],
    }
    if with_tie:
        data["external_grids"].append({"id": "s2", "bus": "b4", "s_sc_max_mva": 100})
        data["lines"].append({"id": "l3", "from_bus": "b4", "to_bus": "b3",
                              "reliability": {"failure_rate_per_year": 0.05, "repair_time_h": 3, "switching_time_h": 1}, **line})
        data["switches"].append({"id": "no", "kind": "DS", "bus": "b3", "element_type": "line", "element": "l3", "closed": False})
    return VoltGrid.model_validate(data)


def test_reliability_protection_zone_and_isolation_hand_calculation():
    # l1 fault: CB1 trips, nothing can be re-fed -> both loads repair 5 h.
    # l2 fault: no breaker at b2, CB1 trips the whole feeder; after isolating l2
    #           LP1 is back after 1 h, LP2 waits 4 h.
    r = run_reliability(_feeder())
    lp1, lp2 = r["load_points"]["lp1"], r["load_points"]["lp2"]
    assert lp1["lambda_per_year"] == pytest.approx(0.3)
    assert lp1["u_h_per_year"] == pytest.approx(0.1 * 5 + 0.2 * 1)
    assert lp2["lambda_per_year"] == pytest.approx(0.3)
    assert lp2["u_h_per_year"] == pytest.approx(0.1 * 5 + 0.2 * 4)
    assert r["saifi"] == pytest.approx(0.3)
    assert r["saidi"] == pytest.approx((0.7 * 10 + 1.3 * 20) / 30)
    assert r["ens_mwh"] == pytest.approx(0.7 * 1 + 1.3 * 2)
    assert r["minimal_cut_sets"] == []


def test_reliability_normally_open_tie_restores_by_switching():
    # With the tie, l2 faults restore in 1 h and lp2 is restored for every
    # single outage. But isolating an l1 fault opens ds2 at b2 (the closed
    # disconnector at the faulted element's bus), which blocks backfeed into
    # b2 through l2, so lp1 waits for the l1 repair — the sectionalizing
    # convention of Allan et al.'s RBTS Bus 2 FMEA. l3 never interrupts (open).
    r = run_reliability(_feeder(with_tie=True))
    first = [m for m in r["failure_modes"] if "+" not in m["component"]]
    assert {(m["load_point"], m["component"], m["restoration_mode"]) for m in first} == {
        ("lp1", "l1", "repair"), ("lp1", "l2", "switching"),
        ("lp2", "l1", "switching"), ("lp2", "l2", "switching"),
    }
    # lp1 U = l1 repair (0.1 x 5 h) + l2 switching (0.2 x 1 h); l1 is a
    # first-order cut for lp1, so only lp2 has overlapping outages:
    # l1+l3 leaves b3 reachable only through the faulted l1, l2+l3 isolates b3.
    assert r["load_points"]["lp1"]["u_h_per_year"] == pytest.approx(0.1 * 5 + 0.2 * 1)
    pairs = {(c["load_point"], tuple(c["components"])) for c in r["minimal_cut_sets"]}
    assert pairs == {("lp2", ("l1", "l3")), ("lp2", ("l2", "l3"))}
    l1l3 = next(c for c in r["minimal_cut_sets"] if c["load_point"] == "lp2" and c["components"] == ["l1", "l3"])
    assert l1l3["lambda_per_year"] == pytest.approx(0.1 * 0.05 * (5 + 3) / 8760)
    assert l1l3["interruption_h"] == pytest.approx(5 * 3 / 8)


def test_closed_bus_coupler_connects_buses():
    g = _feeder()
    g2 = VoltGrid.model_validate({**g.model_dump(), "buses": [*g.model_dump()["buses"], {"id": "b5", "vn_kv": 11}],
        "switches": [*g.model_dump()["switches"], {"id": "bc", "kind": "DS", "bus": "b3", "element_type": "bus", "element": "b5"}],
        "loads": [*g.model_dump()["loads"], {"id": "lp3", "bus": "b5", "p_mw": 0.5, "q_mvar": 0, "customers": 5}]})
    r = run_reliability(g2)
    assert r["load_points"]["lp3"]["u_h_per_year"] == pytest.approx(r["load_points"]["lp2"]["u_h_per_year"])
    assert not r["messages"]


def test_balanced_three_phase_matches_positive_sequence_load_flow():
    g = grid()
    result = run_unbalanced_load_flow(g)
    balanced = run_load_flow(g)
    assert result["converged"]
    for p in "abc":
        assert abs(result["buses"]["b2"][f"vm_{p}_pu"] - balanced.buses["b2"].vm_pu) < 1e-6
    assert result["buses"]["b2"]["vuf_percent"] < 1e-6


def test_single_phase_load_gives_unbalanced_voltage():
    # 30 kW on phase A at 400 V line-line means 230.94 V phase-neutral and
    # approximately 129.9 A. For Ia=I, Ib=Ic=0, each sequence current is I/3.
    # With Z1=Z2=0.02+j0.01 Ω and Z0=0.06+j0.03 Ω, the phase-A equivalent
    # is (2 Z1 + Z0)/3 = 0.0333+j0.0167 Ω; linear voltage drop predicts ~0.981 pu.
    g = grid(0.03, "a")
    result = run_unbalanced_load_flow(g)
    assert result["converged"]
    va = result["buses"]["b2"]["vm_a_pu"]
    assert 0.978 < va < 0.984
    assert result["buses"]["b2"]["vuf_percent"] > 0.1


@pytest.mark.parametrize("loads", [
    [{"id": "ld", "bus": "b2", "p_mw": 0.03, "q_mvar": 0.0, "phases": "a"}],
    [{"id": "ld", "bus": "b2", "p_mw": 0.06, "q_mvar": 0.015, "p_a_mw": 0.03, "p_b_mw": 0.02, "p_c_mw": 0.01,
      "q_a_mvar": 0.01, "q_b_mvar": 0.005, "q_c_mvar": 0.0}],
])
def test_unbalanced_lf_matches_opendss(loads):
    """Same sequence-impedance network solved by OpenDSS (independent engine)."""
    import math

    d = pytest.importorskip("opendssdirect")
    g = grid()
    g = VoltGrid.model_validate({**g.model_dump(), "loads": loads})
    res = run_unbalanced_load_flow(g)["buses"]["b2"]
    zsc = 0.4**2 / 1000
    x1 = zsc / math.sqrt(1 + 0.01)
    r1 = 0.1 * x1
    d.Text.Command("clear")
    d.Text.Command(f"new circuit.ub basekv=0.4 pu=1.0 phases=3 bus1=b1 Z1=[{r1},{x1}] Z0=[{r1},{x1}]")
    d.Text.Command("new line.l bus1=b1 bus2=b2 phases=3 length=0.1 units=km R1=0.2 X1=0.1 R0=0.6 X0=0.3 C1=0 C0=0")
    ld = loads[0]
    if ld.get("p_a_mw") is None:
        ps, qs = {"a": ld["p_mw"]}, {"a": ld["q_mvar"]}
    else:
        ps = {p: ld[f"p_{p}_mw"] for p in "abc"}
        qs = {p: ld[f"q_{p}_mvar"] for p in "abc"}
    for i, p in enumerate("abc", 1):
        if ps.get(p):
            d.Text.Command(f"new load.{p} bus1=b2.{i}.0 phases=1 kV={0.4 / math.sqrt(3)} kW={ps[p] * 1000} "
                           f"kvar={qs[p] * 1000} model=1 vminpu=0.5 vmaxpu=1.5")
    d.Text.Command("set voltagebases=[0.4]")
    d.Text.Command("calcv")
    d.Text.Command("solve")
    d.Circuit.SetActiveBus("b2")
    mags = d.Bus.puVmagAngle()
    for j, p in enumerate("abc"):
        assert res[f"vm_{p}_pu"] == pytest.approx(mags[2 * j], abs=1e-4)
        assert res[f"va_{p}_degree"] == pytest.approx(mags[2 * j + 1], abs=0.01)


def _source_and_line(**elements) -> VoltGrid:
    return VoltGrid.model_validate(
        {
            "id": "one-line",
            "buses": [{"id": "a", "vn_kv": 10.0}, {"id": "b", "vn_kv": 10.0}],
            "external_grids": [
                {"id": "eg", "bus": "a", "s_sc_max_mva": 1000.0, "rx_max": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1}
            ],
            "lines": [
                {"id": "l", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.2,
                 "x_ohm_per_km": 0.4, "r0_ohm_per_km": 0.6, "x0_ohm_per_km": 1.2, "c0_nf_per_km": 0.0,
                 "max_i_ka": 0.5, "reliability": {"failure_rate_per_year": 0.2, "repair_time_h": 4.0}}
            ],
            **elements,
        }
    )


def test_energy_not_supplied_follows_load_scaling():
    for scaling in (0.0, 0.5, 1.0, 2.0):
        res = run_reliability(_source_and_line(loads=[{"id": "ld", "bus": "b", "p_mw": 2.0, "scaling": scaling}]))
        # 0.2 failures a year * 4 h * 2 MW
        assert res["ens_mwh"] == pytest.approx(1.6 * scaling)


def test_unbalanced_load_flow_includes_static_generators():
    for scaling in (0.0, 1.0, 2.0):
        res = run_unbalanced_load_flow(
            _source_and_line(
                static_generators=[{"id": "pv", "bus": "b", "p_mw": 3.0, "q_mvar": 1.0, "scaling": scaling}]
            )
        )
        # Injection behind 0.2 + j0.4 ohm at 10 kV (pu on 100 MVA)
        p, q = -0.03 * scaling, -0.01 * scaling
        b = 1.0 - 2.0 * (0.2 * p + 0.4 * q)
        by_hand = ((b + (b**2 - 4.0 * 0.2 * (p**2 + q**2)) ** 0.5) / 2.0) ** 0.5
        assert res["converged"]
        for ph in "abc":
            assert res["buses"]["b"][f"vm_{ph}_pu"] == pytest.approx(by_hand, abs=1e-5)


def _unit(vector_group: str, **trafo) -> VoltGrid:
    """0.4 MW on phase a of a 2 MVA unit with 6 % in all sequences, on a stiff supply."""
    return VoltGrid.model_validate(
        {
            "id": "unit",
            "buses": [{"id": "hv", "vn_kv": 20.0}, {"id": "lv", "vn_kv": 0.4}],
            "external_grids": [
                {"id": "eg", "bus": "hv", "s_sc_max_mva": 1e7, "rx_max": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1}
            ],
            "transformers": [
                {"id": "t", "name": "T1", "hv_bus": "hv", "lv_bus": "lv", "sn_mva": 2.0, "vn_hv_kv": 20.0,
                 "vn_lv_kv": 0.4, "vk_percent": 6.0, "vkr_percent": 1.0, "vk0_percent": 6.0, "vkr0_percent": 1.0,
                 "vector_group": vector_group, **trafo}
            ],
            "loads": [{"id": "ld", "bus": "lv", "p_mw": 0.4, "phases": "a"}],
        }
    )


@pytest.mark.parametrize("vector_group", ["Dyn11", "YNyn0", "Yzn11"])
def test_single_phase_load_drops_the_voltage_of_its_own_phase_only(vector_group):
    z, v = complex(0.01, 0.0035**0.5), 1.0 + 0j
    for _ in range(50):
        v = 1.0 - z * (0.4 * 1.5 / v).conjugate()  # pu of 2 MVA / 3
    assert abs(v) == pytest.approx(0.99332, abs=1e-5)
    res = run_unbalanced_load_flow(_unit(vector_group))
    assert res["converged"]
    assert [res["buses"]["lv"][f"vm_{p}_pu"] for p in "abc"] == pytest.approx([abs(v), 1.0, 1.0], abs=2e-5)


def test_measured_zero_sequence_magnetising_value_is_kept():
    # Zm0 = Z0, 90 % of Z0 on the HV side: Z0 seen from the LV side is 0.1 + 0.9 * 1 / 1.9 of 6 %.
    res = run_unbalanced_load_flow(_unit("Dyn11", vkr_percent=0.0, vkr0_percent=0.0, tags={"mag0_percent": "100"}))
    z1 = 0.06j
    z0 = z1 * (0.1 + 0.9 / 1.9)
    v = 1.0 + 0j
    for _ in range(50):
        i = (0.4 * 1.5 / v).conjugate()
        v = 1.0 - (2.0 * z1 + z0) / 3.0 * i
    other = [abs(a - (z0 - z1) / 3.0 * i) for a in (complex(-0.5, -(0.75**0.5)), complex(-0.5, 0.75**0.5))]
    assert [res["buses"]["lv"][f"vm_{p}_pu"] for p in "abc"] == pytest.approx([abs(v), *other], abs=2e-5)


def test_vector_group_the_three_phase_study_cannot_model_is_named():
    res = run_unbalanced_load_flow(_unit("Yyn0"))
    assert res["converged"] is False
    assert any("T1 (Yyn0)" in m and "magnetises the core" in m for m in res["messages"])
    # Out of service it does not matter.
    grid = _source_and_line(loads=[{"id": "ld", "bus": "b", "p_mw": 1.0}])
    spare = _unit("Yyn0").transformers[0].model_copy(update={"in_service": False, "hv_bus": "a", "lv_bus": "b"})
    assert run_unbalanced_load_flow(grid.model_copy(update={"transformers": [spare]}))["converged"]


@pytest.mark.parametrize("closed", [False, True])
def test_spare_transformer_with_a_switch_does_not_disturb_the_three_phase_study(closed):
    grid = _unit("Dyn11")
    alone = run_unbalanced_load_flow(grid)["buses"]["lv"]
    data = grid.model_dump()
    data["transformers"].append({**data["transformers"][0], "id": "t2", "name": "Spare", "in_service": False})
    data["switches"] = [
        {"id": "q", "kind": "CB", "bus": "hv", "element_type": "transformer", "element": "t2", "closed": closed}
    ]
    res = run_unbalanced_load_flow(VoltGrid.model_validate(data))
    assert res["converged"], res["messages"]
    for p in "abc":
        assert res["buses"]["lv"][f"vm_{p}_pu"] == pytest.approx(alone[f"vm_{p}_pu"], abs=1e-9)


def _behind_a_line(vector_group: str, *loads, **elements) -> VoltGrid:
    data = _unit(vector_group).model_dump()
    data["buses"].append({"id": "s", "vn_kv": 20.0})
    data["external_grids"][0]["bus"] = "s"
    data["lines"] = [
        {"id": "l", "from_bus": "s", "to_bus": "hv", "length_km": 10.0, "r_ohm_per_km": 0.2, "x_ohm_per_km": 0.35,
         "r0_ohm_per_km": 0.2, "x0_ohm_per_km": 0.35, "c0_nf_per_km": 0.0, "max_i_ka": 1.0}
    ]
    data["loads"] = [
        {"id": f"d{n}", "bus": bus, "phases": ph, "p_mw": p, "q_mvar": 0.2} for n, (bus, ph, p) in enumerate(loads)
    ]
    return VoltGrid.model_validate({**data, **elements})


@pytest.mark.parametrize("vector_group", ["Yd11", "Dy11", "Yy0", "Dd0"])
def test_units_that_pass_no_neutral_current_are_refused_only_where_the_result_is_wrong(vector_group):
    for loads in ([("hv", "a", 0.8)], [("hv", "abc", 0.8), ("lv", "abc", 1.5)]):
        res = run_unbalanced_load_flow(_behind_a_line(vector_group, *loads))
        assert res["converged"] is False and res["buses"] == {}
        assert any(f"T1 ({vector_group})" in m and "cannot model" in m for m in res["messages"])

    # Balanced and nothing behind the unit: the same as the AC load flow.
    grid = _behind_a_line(vector_group, ("hv", "abc", 0.8))
    res, balanced = run_unbalanced_load_flow(grid), run_load_flow(grid)
    assert res["converged"], res["messages"]
    # With its breaker open the unit does not matter, also in an unbalanced network.
    switch = {"id": "q", "kind": "CB", "bus": "hv", "element_type": "transformer", "element": "t", "closed": False}
    idle = run_unbalanced_load_flow(_behind_a_line(vector_group, ("hv", "a", 0.8), switches=[switch]))
    assert idle["converged"], idle["messages"]
    for p in "abc":
        for bus in ("hv", "lv"):
            assert res["buses"][bus][f"vm_{p}_pu"] == pytest.approx(balanced.buses[bus].vm_pu, abs=1e-6)


@pytest.mark.parametrize("vector_group", ["YNyn2", "YNyn4", "YNyn8", "YNyn10"])
def test_star_star_units_with_other_clock_numbers_are_refused_only_in_an_unbalanced_network(vector_group):
    res = run_unbalanced_load_flow(_behind_a_line(vector_group, ("hv", "b", 0.8), ("lv", "a", 0.4)))
    assert res["converged"] is False and res["buses"] == {}
    assert any(f"T1 ({vector_group}" in m and "phase shift" in m for m in res["messages"])

    grid = _behind_a_line(vector_group, ("hv", "abc", 0.8), ("lv", "abc", 0.4))
    res, balanced = run_unbalanced_load_flow(grid), run_load_flow(grid)
    assert res["converged"], res["messages"]
    for p in "abc":
        assert res["buses"]["lv"][f"vm_{p}_pu"] == pytest.approx(balanced.buses["lv"].vm_pu, abs=1e-6)


@pytest.mark.parametrize("vk0", [2.0, 6.0, 12.0])
def test_single_phase_fault_behind_a_zigzag_unit_follows_the_entered_zero_sequence_impedance(vk0):
    """3 I3 / (2 + Z0/Z1) with Z1 = 6 % of 2 MVA, which a Dyn unit meets too."""
    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.studies import run_short_circuit

    def run(group, fault):
        grid = VoltGrid.model_validate(
            {
                "id": "z",
                "buses": [{"id": "hv", "vn_kv": 20.0}, {"id": "lv", "vn_kv": 0.4}],
                "external_grids": [{"id": "eg", "bus": "hv", "s_sc_max_mva": 1e6, "rx_max": 0.1,
                                    "x0x_max": 1.0, "r0x0_max": 0.1}],
                "transformers": [
                    {"id": "t", "hv_bus": "hv", "lv_bus": "lv", "sn_mva": 2.0, "vn_hv_kv": 20.0, "vn_lv_kv": 0.4,
                     "vk_percent": 6.0, "vkr_percent": 0.0, "vk0_percent": vk0, "vkr0_percent": 0.0,
                     "vector_group": group}
                ],
            }
        )
        return run_short_circuit(grid, fault=fault).short_circuit["lv"].ikss_ka

    i3, i1 = run("Yzn11", "3ph"), run("Yzn11", "1ph")
    assert i1 == pytest.approx(run("Dyn11", "1ph"), rel=1e-6)
    assert i1 == pytest.approx(3.0 * i3 / (2.0 + vk0 / 6.0), rel=0.03)


def test_assumed_vector_group_is_named_once():
    def named(**trafo):
        result = run_unbalanced_load_flow(_unit("Dyn11", **trafo))
        assert result["converged"]
        return [m for m in result["messages"] if "gives no vector group" in m]

    message = named(tags={"vector_group_assumed": "Dyn11"})
    assert len(message) == 1 and "T1" in message[0]
    assert named() == []
    assert named(tags={"vector_group_assumed": "Yy0"}) == []


def test_assumed_vector_group_is_named_when_the_study_refuses_it():
    # A RAW file without a vector group and without a phase shift gives Yy0, which passes no neutral current.
    result = run_unbalanced_load_flow(_unit("Yy0", tags={"vector_group_assumed": "Yy0"}))
    assert not result["converged"]
    assert "pass no neutral current" in result["messages"][0]
    assert len([m for m in result["messages"] if "gives no vector group" in m and "T1" in m]) == 1
    assert len(run_unbalanced_load_flow(_unit("Yy0"))["messages"]) == 1
