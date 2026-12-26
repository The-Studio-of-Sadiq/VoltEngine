"""D6: security-constrained OPF (screening + PTDF corrective redispatch)."""

import pytest
from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import VoltGrid
from voltengine.solvers.contingency import run_contingencies
from voltengine.solvers.opf import run_opf
from voltengine.solvers.scopf import run_scopf

client = TestClient(app)


def _grid():
    return VoltGrid.model_validate(
        {
            "id": "scopf3",
            "sn_mva": 100.0,
            "buses": [
                {"id": "B1", "vn_kv": 11.0},
                {"id": "B2", "vn_kv": 11.0},
                {"id": "B3", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "EG", "bus": "B1", "vm_pu": 1.0, "s_sc_max_mva": 500.0, "rx_max": 0.1}
            ],
            "generators": [
                {"id": "G2", "bus": "B2", "p_mw": 0.0, "vm_pu": 1.0, "sn_mva": 40.0, "cos_phi": 0.95},
                {"id": "G3", "bus": "B3", "p_mw": 0.0, "vm_pu": 1.0, "sn_mva": 40.0, "cos_phi": 0.95},
            ],
            "lines": [
                {"id": "L12", "from_bus": "B1", "to_bus": "B2", "length_km": 2.0,
                 "r_ohm_per_km": 0.05, "x_ohm_per_km": 0.2, "max_i_ka": 3.0},
                {"id": "L23", "from_bus": "B2", "to_bus": "B3", "length_km": 2.0,
                 "r_ohm_per_km": 0.05, "x_ohm_per_km": 0.2, "max_i_ka": 3.0},
                {"id": "L13", "from_bus": "B1", "to_bus": "B3", "length_km": 2.0,
                 "r_ohm_per_km": 0.05, "x_ohm_per_km": 0.35, "max_i_ka": 0.9},
            ],
            "loads": [{"id": "LD3", "bus": "B3", "p_mw": 30.0, "q_mvar": 3.0}],
        }
    )


COSTS = {"ext_grid": 50.0, "generators": {"G2": 5.0, "G3": 90.0}}


def test_scopf_secures_generator_outage_by_redispatch():
    result = run_scopf(_grid(), costs=COSTS)
    assert result["base_opf"]["optimal"] is True
    # Base OPF leans on cheap G2; SCOPF must move some output to expensive G3 at B3.
    assert result["dispatch_mw"].get("G3", 0.0) > 5.0
    assert result["secure"] is True
    assert result["iterations"], "expected at least one corrective iteration"
    worst = max(
        c["max_loading_percent"] for c in result["screening_after"]["contingencies"] if c["converged"]
    )
    assert worst <= 100.0


def test_scopf_endpoint_and_n_minus_1_1_screen():
    payload = {
        "grid": _grid().model_dump(mode="json"),
        "costs": COSTS,
        "check_n_minus_1_1": True,
        "max_pairs": 6,
    }
    r = client.post("/studies/scop-f", json=payload)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["study"] == "scopf" and body["secure"] is True
    assert body["n_minus_1_1"]["pairs_checked"] >= 1
    assert "worst_pair" in body["n_minus_1_1"]


def test_heuristic_static_gen_limit_and_q_scaling():
    # Night PV (p_mw=0) cannot supply load to make the grid secure.
    g_night = VoltGrid.model_validate(
        {
            "id": "heur-night",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.03}],
            "lines": [
                {"id": "L1", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 1.0, "max_i_ka": 0.25},
                {"id": "L2", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 1.0, "max_i_ka": 0.25},
            ],
            "static_generators": [{"id": "pv", "bus": "b", "kind": "pv", "p_mw": 0.0, "sn_mva": 12.0}],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 18.0}],
        }
    )
    r_night = run_scopf(g_night)
    assert r_night["secure"] is False
    assert r_night["dispatch_mw"]["pv"] == pytest.approx(0.0)
    # By hand: 18 / (sqrt(3) * 33 * 1.03 * 0.25) = 122.3 %.
    assert max(c["max_loading_percent"] for c in r_night["screening_after"]["contingencies"]) == pytest.approx(122.3, abs=0.1)

    # A price for the unit does not give it more sun: 4 MW x 0.5 = 2 MW, 16 MW on one line = 108.7 %.
    d = g_night.model_dump(mode="json")
    d["static_generators"][0].update(p_mw=4.0, scaling=0.5)
    r_priced = run_scopf(VoltGrid.model_validate(d), costs={"static_generators": {"pv": 1.0}})
    assert r_priced["secure"] is False
    assert r_priced["dispatch_mw"]["pv"] == pytest.approx(2.0, abs=1e-3)
    assert max(c["max_loading_percent"] for c in r_priced["screening_after"]["contingencies"]) == pytest.approx(108.7, abs=0.1)

    # Scaled PV reactive power (p=10, q=14, scaling=0.5) must match unscaled (p=5, q=7, scaling=1).
    g_scaled = VoltGrid.model_validate(
        {
            "id": "heur-qscale",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "lines": [
                {"id": "L1", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 0.25},
                {"id": "L2", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 0.25},
            ],
            "static_generators": [{"id": "pv", "bus": "b", "kind": "pv", "p_mw": 10.0, "q_mvar": 14.0, "scaling": 0.5, "sn_mva": 20.0}],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 14.0, "q_mvar": 19.0}],
        }
    )
    r_sc = run_scopf(g_scaled)
    assert r_sc["secure"] is False
    assert r_sc["dispatch_mw"]["pv"] == pytest.approx(5.0)
    assert max(c["max_loading_percent"] for c in r_sc["screening_after"]["contingencies"]) == pytest.approx(105.0, abs=0.5)  # 15 MVA on 14.289 MVA

    # Loss of the only supply only cuts buses off: named once, not also as "not checked".
    g_slack = VoltGrid.model_validate(
        {
            "id": "heur-slack",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "lines": g_scaled.model_dump(mode="json")["lines"],
            "generators": [
                {"id": "S", "bus": "a", "p_mw": 5.0, "sn_mva": 40.0, "vm_pu": 1.0, "slack": True},
                {"id": "g", "bus": "b", "p_mw": 2.0, "sn_mva": 40.0, "vm_pu": 1.0},
            ],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 5.0}],
        }
    )
    r_slack = run_scopf(g_slack)
    assert r_slack["secure"] is True
    assert not any("not checked" in m for m in r_slack["messages"])
    assert any("not counted as insecure: S." in m for m in r_slack["messages"])


def _slack_grid(s_mva: float) -> VoltGrid:
    return VoltGrid.model_validate(
        {
            "id": "small-slack",
            "sn_mva": 100.0,
            "buses": [{"id": b, "vn_kv": 33.0} for b in ("a", "a2", "b")],
            "switches": [{"id": "sw", "bus": "a", "element": "a2", "element_type": "bus", "closed": True}],
            "generators": [
                {"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": s_mva, "slack": True},
                {"id": "g1", "bus": "b", "p_mw": 10.0, "sn_mva": 20.0},
            ],
            "lines": [
                {"id": lid, "from_bus": "a2", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.3, "max_i_ka": 1.0}
                for lid in ("L1", "L2")
            ],
            "loads": [
                {"id": "ld", "bus": "b", "p_mw": 13.0, "q_mvar": 2.0},
                {"id": "ld2", "bus": "a2", "p_mw": 4.0, "scaling": 0.5},
            ],
        }
    )


def test_heuristic_and_n_minus_1_check_the_slack_generator_rating():
    # Load 13 + 4 x 0.5 = 15 MW. Without g1 all of it falls on S.
    res = run_scopf(_slack_grid(5.0))
    assert res["dispatch_mw"]["g1"] == pytest.approx(15.0, abs=0.01)
    assert res["secure"] is False
    assert res["messages"][0] == (
        "Slack generator S has to give 15.0 MW on a rating of 5 MVA after the outage of g1; "
        "1 outage(s) put a slack generator outside its rating."
    )
    assert run_scopf(_slack_grid(16.0))["secure"] is True

    # The entered 10 MW of g1 leave 5 MW for S in the base case.
    n1 = run_contingencies(_slack_grid(4.0))
    assert n1["base"]["slack_generators"]["S"]["p_mw"] == pytest.approx(5.0, abs=0.01)
    assert n1["messages"] == [
        "Slack generator S has to give 5.0 MW on a rating of 4 MVA in the base case.",
        "Slack generator S has to give 15.0 MW on a rating of 4 MVA after the outage of g1; "
        "3 outage(s) put a slack generator outside its rating.",
    ]
    assert run_contingencies(_slack_grid(16.0))["messages"] == []

    # 20 MW entered for 15 MW of load: S would have to take in 5 MW.
    d = _slack_grid(16.0).model_dump(mode="json")
    d["generators"][1]["p_mw"] = 20.0
    assert run_contingencies(VoltGrid.model_validate(d))["messages"][0] == (
        "Slack generator S has to take in 5.0 MW on a rating of 16 MVA in the base case."
    )


def test_slack_generator_is_checked_against_its_entered_mw_limit():
    # A 16 MVA set whose engine gives 6 MW cannot take over the 15 MW of load.
    d = _slack_grid(16.0).model_dump(mode="json")
    d["generators"][0]["max_p_mw"] = 6.0
    grid = VoltGrid.model_validate(d)
    assert run_contingencies(grid)["messages"] == [
        "Slack generator S has to give 15.0 MW with a limit of 6 MW after the outage of g1; "
        "1 outage(s) put a slack generator outside its rating."
    ]
    assert run_scopf(grid)["secure"] is False
    # Taking in power is still judged against the rating, also for a unit that may give none.
    d["generators"][0]["max_p_mw"] = 0.0
    d["generators"][1]["p_mw"] = 20.0
    text = run_contingencies(VoltGrid.model_validate(d))["messages"][0]
    assert text == "Slack generator S has to take in 5.0 MW on a rating of 16 MVA in the base case."


def test_opf_keeps_the_slack_generator_within_its_rating():
    # g1 costs more than S, but S stops at 5 of the 15 MW. With a rating of 40 MVA S does it all.
    costs = {"generators": {"S": 20.0, "g1": 90.0}}
    assert run_opf(_slack_grid(5.0), costs=costs)["dispatch_mw"]["g1"] == pytest.approx(10.0, abs=0.02)
    assert run_opf(_slack_grid(40.0), costs=costs)["dispatch_mw"]["g1"] == pytest.approx(0.0, abs=0.02)


def _radial_island(**change) -> VoltGrid:
    """S (slack) at a, g1 and 10 MW at b, two lines a-b, 3 MW at c behind the radial line R."""
    def line(lid, a, b):
        return {"id": lid, "from_bus": a, "to_bus": b, "length_km": 1.0, "r_ohm_per_km": 0.01,
                "x_ohm_per_km": 0.3, "max_i_ka": 1.0}

    return VoltGrid.model_validate(
        {
            "id": "island",
            "sn_mva": 100.0,
            "buses": [{"id": b, "vn_kv": 33.0} for b in "abc"],
            "generators": [
                {"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": 40.0, "slack": True},
                {"id": "g1", "bus": "b", "p_mw": 13.0, "sn_mva": 40.0},
            ],
            "lines": [line("L1", "a", "b"), line("L2", "a", "b"), line("R", "b", "c")],
            "loads": [
                {"id": "main", "bus": "b", "p_mw": 10.0, "q_mvar": 2.0},
                {"id": "rad", "bus": "c", "p_mw": 3.0},
            ],
        }
        | change
    )


def test_island_that_can_lose_a_radial_load_is_secure():
    # g1 is cheaper, but with 13 MW from it S would have to take in 3 MW once R is out.
    # With 10 MW from g1, S gives 3 MW, 0 MW without R and 13 MW without g1.
    res = run_scopf(_radial_island())
    assert res["secure"] is True
    assert res["dispatch_mw"]["g1"] == pytest.approx(10.0, abs=0.02)
    out = {c["element_id"]: c["slack_generators"] for c in res["screening_after"]["contingencies"]}
    assert out["R"]["S"]["p_mw"] == pytest.approx(0.0, abs=0.02)
    assert out["g1"]["S"]["p_mw"] == pytest.approx(13.0, abs=0.02)
    assert any("Generation was moved" in m and "g1 -3.0 MW" in m for m in res["messages"])

    # S rated 2 MVA cannot give 13 MW without g1, whatever the dispatch is.
    d = _radial_island().model_dump(mode="json")
    d["generators"][0]["sn_mva"] = 2.0
    small = run_scopf(VoltGrid.model_validate(d))
    assert small["secure"] is False
    assert "Slack generator S has to give 13.0 MW on a rating of 2 MVA after the outage of g1" in small["messages"][0]


def test_opf_without_solution_gives_the_reason_and_the_outages_of_the_entered_dispatch():
    pv = _radial_island(static_generators=[{"id": "pv", "bus": "b", "p_mw": 20.0, "sn_mva": 22.0}])
    reason = "pv gives 20 MW but the load is only 13 MW. Slack generator S cannot take in the rest."
    opf = run_opf(pv)
    assert opf["optimal"] is False and opf["messages"][0] == reason
    res = run_scopf(pv)
    assert res["secure"] is False and reason in res["messages"]
    # As entered: 13 - 20 - 13 = -20 MW.
    assert any("Slack generator S has to take in 20.0 MW" in m and "base case" in m for m in res["messages"])
    assert len(res["screening_after"]["contingencies"]) == 6

    d = _radial_island().model_dump(mode="json")
    d["loads"][0]["q_mvar"] = 20.0
    for g in d["generators"]:
        g["sn_mva"] = 8.0
    msgs = run_opf(VoltGrid.model_validate(d))["messages"]
    assert msgs[0] == "The load needs 20 Mvar but the generators can give only 16 Mvar."


def test_opf_total_cost_is_price_times_mw():
    # g1 gives all 13 MW at 7 per MWh. Capped at 8 MVA, S gives the other 5 MW at 30.
    costs = {"generators": {"S": 30.0, "g1": 7.0}}
    assert run_opf(_radial_island(), costs=costs)["total_cost_per_hour"] == pytest.approx(13 * 7, rel=2e-3)
    d = _radial_island().model_dump(mode="json")
    d["generators"][1]["sn_mva"] = 8.0
    assert run_opf(VoltGrid.model_validate(d), costs=costs)["total_cost_per_hour"] == pytest.approx(
        8 * 7 + 5 * 30, rel=2e-3
    )


def test_n_minus_1_1_pair_that_overloads_the_slack_generator_is_named():
    # Two units of 8 MVA feed 15 MW: one loss leaves at most 8 MW for S (rated 10), both leave 15 MW.
    d = _slack_grid(10.0).model_dump(mode="json")
    d["generators"][1]["sn_mva"] = 8.0
    d["generators"].append({"id": "g2", "bus": "b", "p_mw": 5.0, "sn_mva": 8.0})
    res = run_scopf(VoltGrid.model_validate(d), check_n_minus_1_1=True)
    assert res["secure"] is True
    assert [{p["first"]["element_id"], p["second"]["element_id"]} for p in res["n_minus_1_1"]["violating_pairs"]] == [{"g1", "g2"}] * 2
    note = next(m for m in res["messages"] if "N-1-1 pair" in m)
    assert note.startswith("Slack generator S has to give 15.0 MW on a rating of 10 MVA after the N-1-1 pair g")


@pytest.mark.parametrize("second", ["slack generator", "external grid"])
def test_two_sources_that_share_the_balance_can_be_secure(second):
    d = _radial_island().model_dump(mode="json")
    d["generators"] = [
        {"id": "S2", "bus": "b", "p_mw": 0.0, "sn_mva": 20.0, "slack": True},
        {"id": "g1", "bus": "b", "p_mw": 5.0, "sn_mva": 20.0},
    ]
    if second == "external grid":
        d["external_grids"] = [{"id": "E", "bus": "a", "s_sc_max_mva": 500.0, "rx_max": 0.1}]
    else:
        d["generators"].append({"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": 20.0, "slack": True})
    res = run_scopf(VoltGrid.model_validate(d))
    assert res["secure"] is True, res["messages"]
    for case in (res["screening_after"]["base"], *res["screening_after"]["contingencies"]):
        for out in case.get("slack_generators", {}).values():
            assert -0.01 <= out["p_mw"] <= 20.01


def test_heuristic_mw_limit_overload_threshold_and_storage_price():
    from voltengine.solvers.scopf import OVERLOAD_PERCENT, _apply_dispatch, _insecure_reasons

    # _apply_dispatch clamps tiny negative solver values to 0.0.
    g0 = _radial_island()
    clamped = _apply_dispatch(g0, {"g1": -1e-12})
    assert clamped.generators[1].p_mw == 0.0

    # OVERLOAD_PERCENT == 100.05: 100.04 % (shown as 100.0 %) is secure; 100.06 % (shown as 100.1 %) is not.
    assert OVERLOAD_PERCENT == pytest.approx(100.05)
    base_ok = {"converged": True, "max_loading_percent": 100.04, "max_loading_kind": "line",
               "max_loading_element": "L1", "not_checked": [], "slack_generators": {}}
    assert _insecure_reasons({"base": base_ok, "contingencies": []}) == []
    base_over = {**base_ok, "max_loading_percent": 100.06}
    assert _insecure_reasons({"base": base_over, "contingencies": []}) == [
        "Line L1 is loaded to 100.1 % in the base case."
    ]

    # Heuristic respects max_p_mw and emits mw_limit_messages once.
    d = _slack_grid(20.0).model_dump(mode="json")
    d["generators"][1].update(p_mw=12.0, sn_mva=20.0, max_p_mw=8.0)
    res_lim = run_scopf(VoltGrid.model_validate(d))
    assert res_lim["dispatch_mw"]["g1"] <= 8.0 + 1e-4
    limit_msgs = [m for m in res_lim["messages"] if "above its limit of 8 MW" in m]
    assert len(limit_msgs) == 1

    # Non-optimal base OPF path also emits mw_limit_messages only once.
    d_bad = _slack_grid(2.0).model_dump(mode="json")
    d_bad["generators"][1].update(p_mw=12.0, sn_mva=20.0, max_p_mw=8.0)
    res_bad = run_scopf(VoltGrid.model_validate(d_bad))
    assert res_bad["base_opf"]["optimal"] is False
    assert sum("above its limit of 8 MW" in m for m in res_bad["messages"]) == 1

    # Storage price in heuristic: warns and still runs (even if internal LP fallback is triggered).
    d_st = _radial_island().model_dump(mode="json")
    d_st["generators"] = [
        {"id": "S2", "bus": "b", "p_mw": 0.0, "sn_mva": 20.0, "slack": True},
        {"id": "g1", "bus": "b", "p_mw": 5.0, "sn_mva": 20.0},
        {"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": 20.0, "slack": True},
    ]
    d_st["storages"] = [{"id": "bess", "name": "Site BESS", "bus": "b", "p_mw": 0.0, "max_e_mwh": 10.0}]
    res_st = run_scopf(VoltGrid.model_validate(d_st), costs={"storage": {"bess": 15.0}})
    assert res_st["secure"] is True
    assert sum("The price for storage is not used: Site BESS." in m for m in res_st["messages"]) == 1
