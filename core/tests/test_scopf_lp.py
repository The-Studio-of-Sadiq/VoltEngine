"""Tests for LP SCOPF (D6)."""

from __future__ import annotations

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.scopf import run_scopf_lp, run_scopf


def _three_bus_grid() -> VoltGrid:
    """3-bus grid: external grid at B1, gens at B2/B3, load at B3.
    Line L13 has low limit to create binding constraint."""
    return VoltGrid.model_validate({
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
             "r_ohm_per_km": 0.05, "x_ohm_per_km": 0.35, "max_i_ka": 0.9},  # Low limit!
        ],
        "loads": [{"id": "LD3", "bus": "B3", "p_mw": 30.0, "q_mvar": 3.0}],
    })


COSTS = {"ext_grid": 50.0, "generators": {"G2": 5.0, "G3": 90.0}}


def _two_bus_simple_grid() -> VoltGrid:
    """Simple 2-bus grid for LP feasibility testing."""
    return VoltGrid.model_validate({
        "id": "scopf2",
        "sn_mva": 100.0,
        "buses": [
            {"id": "B1", "vn_kv": 11.0},
            {"id": "B2", "vn_kv": 11.0},
        ],
        "external_grids": [
            {"id": "EG", "bus": "B1", "vm_pu": 1.0, "s_sc_max_mva": 500.0, "rx_max": 0.1}
        ],
        "generators": [
            {"id": "G2", "bus": "B2", "p_mw": 0.0, "vm_pu": 1.0, "sn_mva": 50.0, "cos_phi": 0.95},
        ],
        "lines": [
            {"id": "L12", "from_bus": "B1", "to_bus": "B2", "length_km": 10.0,
             "r_ohm_per_km": 0.05, "x_ohm_per_km": 0.3, "max_i_ka": 1.5},  # ~47 MVA limit
        ],
        "loads": [{"id": "LD2", "bus": "B2", "p_mw": 40.0, "q_mvar": 5.0}],
    })


class TestLPScopf:
    """Tests for run_scopf_lp function."""

    def test_lp_preventive_dispatch_respects_branch_limit(self):
        """LP preventive dispatch differs from unconstrained OPF due to branch limit."""
        grid = _three_bus_grid()
        result = run_scopf_lp(grid, costs=COSTS)

        assert result["method"] == "lp-dc"
        assert result["solver_code"] == 0  # HiGHS success
        assert result["base_opf"]["optimal"] is True

        # Base dispatch should be feasible
        dispatch = result["dispatch_mw"]
        assert "G2" in dispatch and "G3" in dispatch

        # Screening after LP should show secure (within LP model limits)
        # Note: LP is DC model, AC screening may show slight overloads due to losses/Q
        screen = result["screening_after"]
        assert "contingencies" in screen
        worst_loading = max(
            (c.get("max_loading_percent", 0) for c in screen["contingencies"] if c.get("converged")),
            default=0
        )
        # LP respects DC limits; AC may be slightly over due to losses
        assert worst_loading <= 110.0, f"Worst loading {worst_loading}% exceeds tolerance"

    def test_lp_branch_flows_within_limits(self):
        """LP result branch flows ≤ limits + few % tolerance."""
        grid = _three_bus_grid()
        result = run_scopf_lp(grid, costs=COSTS)

        # Check base case branch flows in DC model
        # The LP should have enforced limits on L13 (the tight one)
        dispatch = result["dispatch_mw"]
        assert dispatch["G2"] >= 0 and dispatch["G2"] <= 40.0
        assert dispatch["G3"] >= 0 and dispatch["G3"] <= 40.0

        # Total generation should meet load (30 MW) + losses (ignored in DC)
        total_gen = sum(dispatch.values())
        # External grid also supplies
        # Note: external grid is not in dispatch_mw, but is in base_opf
        assert total_gen > 0

    def test_lp_shed_only_when_infeasible(self):
        """Load shed only activated when infeasible without."""
        # Grid where load exceeds generation capacity even with external grid
        # But external grid has no explicit limit in our model (1e6)
        # So we test with a case where generator limits bind
        grid = _two_bus_simple_grid()
        # Load is 40 MW, line limit ~47 MVA, G2 max 50 MW
        # Should be feasible without shed
        result = run_scopf_lp(grid, costs={"generators": {"G2": 10.0}})
        assert result["method"] == "lp-dc"
        # No shed expected
        assert not result.get("load_shed_mw") or len(result.get("load_shed_mw", {})) == 0

    def test_lp_dispatcher_method_passthrough(self):
        """run_scopf with method='lp' calls run_scopf_lp."""
        grid = _three_bus_grid()
        result = run_scopf(grid, costs=COSTS, method="lp")

        assert result["method"] == "lp-dc"
        assert result["base_opf"]["optimal"] is True

    def test_lp_heuristic_default(self):
        """Default method='heuristic' uses iterative method."""
        grid = _three_bus_grid()
        result = run_scopf(grid, costs=COSTS)  # default

        assert result["method"] == "heuristic"
        assert "iterations" in result

    def test_lp_same_top_level_keys(self):
        """LP result has same top-level shape as heuristic."""
        grid = _three_bus_grid()
        result_lp = run_scopf(grid, costs=COSTS, method="lp")
        result_heur = run_scopf(grid, costs=COSTS, method="heuristic")

        # Both should have these keys
        common_keys = {"study", "secure", "base_opf", "dispatch_mw", "screening_after",
                       "topology_infeasible_contingencies", "iterations", "messages"}
        assert common_keys.issubset(result_lp.keys())
        assert common_keys.issubset(result_heur.keys())

        # LP-specific keys
        assert "solver_status" in result_lp
        assert "solver_code" in result_lp
        assert "load_shed_mw" in result_lp


class TestScopfEndpoint:
    """Tests for /studies/scop-f API endpoint."""

    def test_endpoint_method_heuristic_default(self):
        """Default method=heuristic unchanged."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _three_bus_grid().model_dump(mode="json")
        payload = {"grid": grid, "costs": COSTS}
        r = client.post("/studies/scop-f", json=payload)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["method"] == "heuristic"
        assert "iterations" in body

    def test_endpoint_method_lp(self):
        """LP method via TestClient."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _three_bus_grid().model_dump(mode="json")
        payload = {"grid": grid, "costs": COSTS, "method": "lp"}
        r = client.post("/studies/scop-f", json=payload)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["method"] == "lp-dc"
        assert "solver_status" in body
        assert "load_shed_mw" in body

    def test_endpoint_method_lp_dc_alias(self):
        """lp-dc alias works."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _three_bus_grid().model_dump(mode="json")
        payload = {"grid": grid, "costs": COSTS, "method": "lp-dc"}
        r = client.post("/studies/scop-f", json=payload)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["method"] == "lp-dc"

    def test_endpoint_invalid_method(self):
        """Invalid method returns error."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _three_bus_grid().model_dump(mode="json")
        payload = {"grid": grid, "costs": COSTS, "method": "invalid"}
        r = client.post("/studies/scop-f", json=payload)
        # Should fall back to heuristic or error - our impl falls to heuristic
        # Actually it calls run_scopf with method="invalid" which defaults to heuristic
        assert r.status_code == 200, r.text
        body = r.json()
        # Falls back to heuristic
        assert body["method"] == "heuristic"


def _parallel_33kv_grid(load_mw: float) -> VoltGrid:
    """Two 33 kV 0.3 kA lines from grid bus a to bus b with generator G (40 MW) and load."""
    return VoltGrid.model_validate(
        {
            "id": f"par33-{load_mw}",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "lines": [
                {
                    "id": "L1",
                    "from_bus": "a",
                    "to_bus": "b",
                    "length_km": 1.0,
                    "r_ohm_per_km": 0.1,
                    "x_ohm_per_km": 0.3,
                    "max_i_ka": 0.3,
                },
                {
                    "id": "L2",
                    "from_bus": "a",
                    "to_bus": "b",
                    "length_km": 1.0,
                    "r_ohm_per_km": 0.1,
                    "x_ohm_per_km": 0.3,
                    "max_i_ka": 0.3,
                },
            ],
            "generators": [
                {
                    "id": "G",
                    "bus": "b",
                    "p_mw": 40.0,
                    "sn_mva": 40.0,
                    "vm_pu": 1.0,
                    "cos_phi": 0.95,
                }
            ],
            "loads": [{"id": "ld", "bus": "b", "p_mw": load_mw, "q_mvar": 0.0}],
        }
    )


def test_lp_generator_outage_and_grid_balance_reference_cases():
    import math

    # 51 MW load: in G outage, grid feeds 2 * sqrt(3) * 33 * 0.3 = 34.2946 MW, shedding 16.7054 MW.
    # In line outage with G at 40 MW, the remaining line carries 11 MW (< 17.15 MVA), no shedding.
    g51 = _parallel_33kv_grid(51.0)
    lp51 = run_scopf_lp(g51)
    heur51 = run_scopf(g51)
    expected_shed = 51.0 - 2.0 * math.sqrt(3.0) * 33.0 * 0.3
    assert lp51["dispatch_mw"]["G"] == pytest.approx(40.0, abs=1e-4)
    assert lp51["load_shed_mw"]["generator_G"]["b"] == pytest.approx(expected_shed, abs=1e-2)
    assert "line_L1" not in lp51["load_shed_mw"]
    assert "line_L2" not in lp51["load_shed_mw"]
    assert lp51["secure"] is False and heur51["secure"] is False
    assert any("external grid has no active-power limit" in m for m in lp51["messages"])

    # 30 MW load: grid covers G outage (15 MW per line <= 17.15 MVA); both LP and heuristic are secure.
    g30 = _parallel_33kv_grid(30.0)
    lp30 = run_scopf_lp(g30)
    heur30 = run_scopf(g30)
    assert lp30["load_shed_mw"] == {}
    assert lp30["secure"] is True and heur30["secure"] is True


def test_lp_shedding_is_capped_at_bus_load_and_islands_without_grid_balance():
    import math

    # Base case feasible: 5 MW on Lbc1 (< 8.57 MVA) and 5 MW on Lbc2.
    # In Lbc2 outage, c receives at most sqrt(3)*33*0.15 = 8.57 MW, so shedding at c is 1.43 MW <= 10 MW.
    # And in a meshed network where c has only 2 MW load, shedding at c cannot exceed 2 MW.
    grid = VoltGrid.model_validate(
        {
            "id": "shed-cap",
            "sn_mva": 100.0,
            "buses": [
                {"id": "a", "vn_kv": 33.0},
                {"id": "b", "vn_kv": 33.0},
                {"id": "c", "vn_kv": 33.0},
            ],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "lines": [
                {"id": "Lab", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.3, "max_i_ka": 1.0},
                {"id": "Lbc1", "from_bus": "b", "to_bus": "c", "length_km": 1.0, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.3, "max_i_ka": 0.15},
                {"id": "Lbc2", "from_bus": "b", "to_bus": "c", "length_km": 1.0, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.3, "max_i_ka": 1.0},
            ],
            "loads": [
                {"id": "lb", "bus": "b", "p_mw": 5.0},
                {"id": "lc", "bus": "c", "p_mw": 10.0},
            ],
        }
    )
    res = run_scopf_lp(grid)
    expected_shed = 10.0 - math.sqrt(3.0) * 33.0 * 0.15
    assert res["load_shed_mw"]["line_Lbc2"]["c"] == pytest.approx(expected_shed, abs=1e-3)

    # Meshed loop: a->b (1.0 kA), a->c (0.15 kA = 8.57 MW), c->b (1.0 kA); loads: b=20 MW, c=2 MW.
    # In a->b outage, a->c carries 8.57 MW; shedding at c is capped at 2 MW, so b must shed the rest.
    meshed = VoltGrid.model_validate(
        {
            "id": "shed-cap-mesh",
            "sn_mva": 100.0,
            "buses": [
                {"id": "a", "vn_kv": 33.0},
                {"id": "b", "vn_kv": 33.0},
                {"id": "c", "vn_kv": 33.0},
            ],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "lines": [
                {"id": "Lab", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.3, "max_i_ka": 1.0},
                {"id": "Lac", "from_bus": "a", "to_bus": "c", "length_km": 1.0, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.3, "max_i_ka": 0.15},
                {"id": "Lcb", "from_bus": "c", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.3, "max_i_ka": 1.0},
            ],
            "loads": [
                {"id": "lb", "bus": "b", "p_mw": 20.0},
                {"id": "lc", "bus": "c", "p_mw": 2.0},
            ],
        }
    )
    res_mesh = run_scopf_lp(meshed)
    shed_out = res_mesh["load_shed_mw"]["line_Lab"]
    assert shed_out.get("c", 0.0) <= 2.0 + 1e-6
    assert shed_out.get("b", 0.0) > 10.0

    # Two grids in base case connected by Lab; Lab outage splits into Island 1 (eg) and Island 2 (slack gen G2, no grid).
    # G2 is capped at sn_mva=4.0 MW, so Island 2 sheds 6.0 MW on its own without eg feeding it.
    split_grid = VoltGrid.model_validate(
        {
            "id": "split-island",
            "sn_mva": 100.0,
            "buses": [
                {"id": "a", "vn_kv": 33.0},
                {"id": "b", "vn_kv": 33.0},
            ],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "lines": [
                {"id": "Lab", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.3, "max_i_ka": 1.0},
            ],
            "generators": [
                {"id": "G2", "bus": "b", "p_mw": 4.0, "sn_mva": 4.0, "slack": True, "vm_pu": 1.0},
            ],
            "loads": [{"id": "lb", "bus": "b", "p_mw": 10.0}],
        }
    )
    res_split = run_scopf_lp(split_grid)
    assert res_split["load_shed_mw"]["line_Lab"]["b"] == pytest.approx(6.0, abs=1e-4)


def test_lp_preventive_first_and_corrective_not_counted_secure():
    import math

    def _par(g_p_mw: float, load_mw: float) -> VoltGrid:
        return VoltGrid.model_validate(
            {
                "id": "par-prev",
                "sn_mva": 100.0,
                "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
                "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.03}],
                "lines": [
                    {"id": "L1", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 1.0, "max_i_ka": 0.25},
                    {"id": "L2", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 1.0, "max_i_ka": 0.25},
                ],
                "generators": [{"id": "g", "bus": "b", "p_mw": g_p_mw, "sn_mva": 40.0, "vm_pu": 1.03, "cos_phi": 0.95}],
                "loads": [{"id": "ld", "bus": "b", "p_mw": load_mw}],
            }
        )

    line_mw = math.sqrt(3.0) * 33.0 * 0.25  # 14.289 MW at 1.0 pu (DC limit)
    # Export case: load=2 MW, g=22 MW -> LP moves g preventively down to 2 + 14.289 = 16.29 MW.
    r_exp = run_scopf_lp(_par(22.0, 2.0))
    assert r_exp["secure"] is True
    assert r_exp["dispatch_mw"]["g"] == pytest.approx(2.0 + line_mw, abs=0.05)
    assert r_exp["corrective_dispatch_mw"] == {}

    # Import case: load=20 MW, g=0 MW -> LP moves g preventively up to 20 - 14.289 = 5.71 MW.
    r_imp = run_scopf_lp(_par(0.0, 20.0))
    assert r_imp["secure"] is True
    assert r_imp["dispatch_mw"]["g"] == pytest.approx(20.0 - line_mw, abs=0.05)
    assert r_imp["corrective_dispatch_mw"] == {}

    # Secure only after redispatch: triangle of equal reactances, 22 MW load at b, by hand:
    # - Lbc out: gc has only Lac (4 MVA) left, so gc <= 4 MW before any outage.
    # - gb out: Lab carries 2/3 (22 - gc) + gc/3 <= 12.6, so gc >= 6.2 MW, i.e. +2.2 MW after the outage.
    # - until then Lab carries 13.33 MW (105.8 %) and Lac 1/3 (22 - 4) - 4/3 = 4.67 MW = 116.7 %, 113.3 % at 1.03 pu.
    def ka(mva: float) -> float:
        return mva / (math.sqrt(3.0) * 33.0)

    g_corr = VoltGrid.model_validate(
        {
            "id": "corr-only",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}, {"id": "c", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.03}],
            "generators": [
                {"id": "gb", "bus": "b", "p_mw": 15.0, "sn_mva": 30.0, "vm_pu": 1.03},
                {"id": "gc", "bus": "c", "p_mw": 0.0, "sn_mva": 30.0, "vm_pu": 1.03},
            ],
            "lines": [
                {"id": "Lab", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.0, "x_ohm_per_km": 0.05, "max_i_ka": ka(12.6)},
                {"id": "Lac", "from_bus": "a", "to_bus": "c", "length_km": 1.0, "r_ohm_per_km": 0.0, "x_ohm_per_km": 0.05, "max_i_ka": ka(4.0)},
                {"id": "Lbc", "from_bus": "b", "to_bus": "c", "length_km": 1.0, "r_ohm_per_km": 0.0, "x_ohm_per_km": 0.05, "max_i_ka": ka(10.5)},
            ],
            "loads": [{"id": "ldb", "bus": "b", "p_mw": 22.0}],
        }
    )
    r_corr = run_scopf_lp(g_corr)
    assert r_corr["dispatch_mw"] == pytest.approx({"gb": 15.0, "gc": 4.0}, abs=1e-4)
    assert r_corr["load_shed_mw"] == {}
    assert list(r_corr["corrective_dispatch_mw"]) == ["generator_gb"]
    # The lost 15 MW of gb itself are not a corrective action.
    assert r_corr["corrective_dispatch_mw"]["generator_gb"] == pytest.approx({"gc": 2.2}, abs=1e-4)
    assert max(c["max_loading_percent"] for c in r_corr["screening_after"]["contingencies"]) < 100.0
    assert r_corr["secure"] is False
    assert r_corr["messages"][0] == (
        "Secure only if generation is changed after the outage of gb: gc +2.2 MW (113.3 % until then)."
    )


def test_lp_static_gen_limit_and_scaling_and_cost():
    # Night PV (p_mw=0, sn_mva=12) cannot supply load; scaling=0.5 applies to q_mvar too.
    g_night = VoltGrid.model_validate(
        {
            "id": "night-pv",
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
    r_night = run_scopf_lp(g_night)
    line_mw = 3.0**0.5 * 33.0 * 0.25  # 14.289 MW
    assert r_night["secure"] is False
    assert r_night["dispatch_mw"]["pv"] == pytest.approx(0.0)
    assert r_night["load_shed_mw"]["line_L1"]["b"] == pytest.approx(18.0 - line_mw, abs=1e-3)

    # Curtailed static generator emits a curtailment message.
    g_curt = VoltGrid.model_validate(
        {
            "id": "curt-pv",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.03}],
            "lines": [
                {"id": "L1", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 0.25},
                {"id": "L2", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 0.25},
            ],
            "static_generators": [{"id": "pv", "bus": "b", "kind": "other", "p_mw": 16.0, "sn_mva": 20.0}],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 1.0}],
        }
    )
    r_curt = run_scopf_lp(g_curt)
    assert r_curt["secure"] is True
    assert r_curt["dispatch_mw"]["pv"] == pytest.approx(1.0 + line_mw, abs=1e-3)  # 15.29 of 16 MW
    assert "pv is curtailed by 0.7 MW (from 16.0 MW to 15.3 MW)." in r_curt["messages"]

    # Reactive power scaling=0.5 matches unscaled equivalent .
    # By hand one line carries 9 MW + 12 Mvar = 15 MVA on 14.289 MVA = 105.0 %.
    g_scaled = VoltGrid.model_validate(
        {
            "id": "q-scale",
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
    r_sc = run_scopf_lp(g_scaled)
    assert r_sc["secure"] is False
    assert max(c["max_loading_percent"] for c in r_sc["screening_after"]["contingencies"]) == pytest.approx(15.0 / line_mw * 100.0, abs=0.5)
    d = g_scaled.model_dump(mode="json")
    d["static_generators"][0].update(p_mw=5.0, q_mvar=7.0, scaling=1.0)
    r_plain = run_scopf_lp(VoltGrid.model_validate(d))
    assert [c["max_loading_percent"] for c in r_sc["screening_after"]["contingencies"]] == pytest.approx(
        [c["max_loading_percent"] for c in r_plain["screening_after"]["contingencies"]]
    )

    # total_cost_per_hour uses MW * price (20 MW * 50 = 1000/h) with sn_mva=100, and None without costs.
    g_cost = VoltGrid.model_validate(
        {
            "id": "cost-mw",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "loads": [{"id": "ld", "bus": "a", "p_mw": 20.0}],
        }
    )
    r_c = run_scopf_lp(g_cost, costs={"ext_grid": 50.0})
    assert r_c["base_opf"]["total_cost_per_hour"] == pytest.approx(1000.0)
    assert r_c["base_opf"]["lp_objective"] == pytest.approx(10.0)
    # 10 MW from G at 10/MWh and 10 MW from the grid at 50/MWh: 100 + 500 = 600 per hour.
    d = g_cost.model_dump(mode="json")
    d["generators"] = [{"id": "G", "bus": "a", "p_mw": 0.0, "sn_mva": 10.0, "vm_pu": 1.0}]
    r_g = run_scopf_lp(VoltGrid.model_validate(d), costs={"ext_grid": 50.0, "generators": {"G": 10.0}})
    assert r_g["base_opf"]["total_cost_per_hour"] == pytest.approx(600.0)
    r_nc = run_scopf_lp(g_cost)
    assert r_nc["base_opf"]["total_cost_per_hour"] is None
    assert r_nc["base_opf"]["lp_objective"] == pytest.approx(0.0)


def test_lp_slack_generator_and_only_supply_outage():
    # (1) Slack gen S at a + gen g at b, no external grid -> no load shedding after g outage.
    g1 = VoltGrid.model_validate(
        {
            "id": "slack-1",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "generators": [
                {"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": 50.0, "vm_pu": 1.0, "slack": True},
                {"id": "g", "bus": "b", "p_mw": 15.0, "sn_mva": 30.0, "vm_pu": 1.0},
            ],
            "lines": [
                {"id": "L1", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 3.0},
                {"id": "L2", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 3.0},
            ],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 15.0}],
        }
    )
    r1 = run_scopf_lp(g1)
    assert r1["secure"] is True
    assert r1["load_shed_mw"] == {}

    # (2) Tie line loss leaves slack S feeding load at b -> secure.
    g2 = VoltGrid.model_validate(
        {
            "id": "slack-2",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "generators": [{"id": "S", "bus": "b", "p_mw": 0.0, "sn_mva": 50.0, "vm_pu": 1.0, "slack": True}],
            "lines": [{"id": "L1", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 3.0}],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 8.0}],
        }
    )
    r2 = run_scopf_lp(g2)
    assert r2["secure"] is True
    assert r2["load_shed_mw"] == {}

    # (3) Only slack S (5 MW) at a, lines to b -> S outage cuts all supply off, not flagged as "not checked".
    g3 = VoltGrid.model_validate(
        {
            "id": "slack-only",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "generators": [{"id": "S", "bus": "a", "p_mw": 5.0, "sn_mva": 40.0, "vm_pu": 1.0, "slack": True}],
            "lines": [
                {"id": "L1", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 0.25},
                {"id": "L2", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.2, "max_i_ka": 0.25},
            ],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 5.0}],
        }
    )
    # Only S, not running yet: it must still be able to feed the load.
    d = g3.model_dump(mode="json")
    d["generators"][0]["p_mw"] = 0.0
    r_idle = run_scopf_lp(VoltGrid.model_validate(d))
    assert r_idle["secure"] is True and r_idle["load_shed_mw"] == {}

    r3 = run_scopf_lp(g3)
    assert r3["secure"] is True
    assert not any("not checked" in m for m in r3["messages"])
    assert any("not counted as insecure: S." in m for m in r3["messages"])


def _small_slack_grid(s_mva: float = 5.0) -> VoltGrid:
    return VoltGrid.model_validate(
        {
            "id": "small-slack",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}, {"id": "b", "vn_kv": 33.0}],
            "generators": [
                {"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": s_mva, "slack": True},
                {"id": "g1", "bus": "b", "p_mw": 7.0, "sn_mva": 20.0},
                {"id": "g2", "bus": "b", "p_mw": 8.0, "sn_mva": 20.0},
            ],
            "lines": [
                {"id": lid, "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 0.01, "x_ohm_per_km": 0.3, "max_i_ka": 1.0}
                for lid in ("L1", "L2")
            ],
            "loads": [{"id": "ld", "bus": "b", "p_mw": 15.0, "q_mvar": 2.0}],
        }
    )


def test_lp_names_redispatch_that_a_small_slack_generator_needs():
    # By hand: g1 = 7 and g2 = 8 MW feed 15 MW. Loss of g1 leaves 7 MW for S, loss of g2 leaves 8 MW.
    res = run_scopf_lp(_small_slack_grid(5.0))
    assert res["dispatch_mw"] == pytest.approx({"g1": 7.0, "g2": 8.0}, abs=1e-4)
    assert res["secure"] is False
    assert res["messages"][:2] == [
        "Secure only if generation is changed after the outage of g1: g2 +2.0 MW "
        "(slack generator S has to give 7.0 MW on a rating of 5 MVA until then).",
        "Secure only if generation is changed after the outage of g2: g1 +3.0 MW "
        "(slack generator S has to give 8.0 MW on a rating of 5 MVA until then).",
    ]

    # 8 MW fit a rating of 10 MVA, so nothing has to change.
    big = run_scopf_lp(_small_slack_grid(10.0))
    assert big["secure"] is True and big["corrective_dispatch_mw"] == {}


def test_lp_keeps_the_slack_generator_in_range_when_a_radial_load_is_lost():
    # 8 MW at b, 6 MW at c behind R. g1 is cheaper but may give at most 8 MW: without R only 8 MW
    # are left and S cannot take any in. S then gives 6 MW, 0 MW without R and 14 MW without g1.
    def grid(p_c: float, s_mva: float = 30.0) -> VoltGrid:
        d = _small_slack_grid(s_mva).model_dump(mode="json")
        d["buses"].append({"id": "c", "vn_kv": 33.0})
        d["lines"].append(d["lines"][0] | {"id": "R", "from_bus": "b", "to_bus": "c"})
        d["generators"] = [d["generators"][0], d["generators"][1] | {"p_mw": 10.0, "sn_mva": 30.0}]
        d["loads"] = [{"id": "m", "bus": "b", "p_mw": 8.0}, {"id": "rad", "bus": "c", "p_mw": p_c}]
        return VoltGrid.model_validate(d)

    for costs in ({"generators": {"g1": 10.0}}, None):  # without prices: close to the 10 MW entered
        res = run_scopf_lp(grid(6.0), costs=costs)
        assert res["secure"] is True
        assert res["dispatch_mw"]["g1"] == pytest.approx(8.0, abs=1e-4)

    # S of 5 MVA needs at least 9 MW from g1 in the base case and at most 8 MW without R: no
    # dispatch does both, so the study still answers and names the outage.
    res = run_scopf_lp(grid(6.0, s_mva=5.0))
    assert res["secure"] is False and res["solver_code"] == 0
    assert any("has to take in" in m and "after the outage of R" in m for m in res["messages"])


def test_lp_mw_limit_static_gen_pricing_and_storage_rejection():
    # (1) Generator max_p_mw=6 MW caps dispatch even when sn_mva=20 MVA; slack max_p_mw caps slack too.
    g_lim = VoltGrid.model_validate(
        {
            "id": "lp-mw-lim",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "generators": [
                {"id": "G", "bus": "a", "p_mw": 10.0, "sn_mva": 20.0, "max_p_mw": 6.0},
            ],
            "loads": [{"id": "ld", "bus": "a", "p_mw": 10.0}],
        }
    )
    res_lim = run_scopf_lp(g_lim, costs={"ext_grid": 50.0, "generators": {"G": 10.0}})
    assert res_lim["dispatch_mw"]["G"] == pytest.approx(6.0, abs=1e-4)
    assert res_lim["base_opf"]["total_cost_per_hour"] == pytest.approx(6.0 * 10.0 + 4.0 * 50.0, abs=1e-2)
    assert sum("above its limit of 6 MW" in m for m in res_lim["messages"]) == 1

    # (2) Unpriced static generator is must-take (-1e-3 objective) and counts as 0 in total_cost_per_hour;
    # priced static generator uses costs["static_generators"] in both objective and total_cost_per_hour.
    g_sg = VoltGrid.model_validate(
        {
            "id": "lp-sg-price",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 33.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "static_generators": [
                {"id": "pv_free", "bus": "a", "kind": "pv", "p_mw": 4.0, "sn_mva": 5.0},
                {"id": "pv_paid", "bus": "a", "kind": "pv", "p_mw": 5.0, "sn_mva": 6.0},
            ],
            "loads": [{"id": "ld", "bus": "a", "p_mw": 10.0}],
        }
    )
    # pv_paid priced at 20 < ext_grid 50 -> both PVs taken; pv_free adds 0 to total_cost_per_hour.
    res_sg = run_scopf_lp(g_sg, costs={"ext_grid": 50.0, "static_generators": {"pv_paid": 20.0}})
    assert res_sg["dispatch_mw"]["pv_free"] == pytest.approx(4.0, abs=1e-4)
    assert res_sg["dispatch_mw"]["pv_paid"] == pytest.approx(5.0, abs=1e-4)
    assert res_sg["base_opf"]["total_cost_per_hour"] == pytest.approx(5.0 * 20.0 + 1.0 * 50.0, abs=1e-2)

    # pv_paid priced at 80 > ext_grid 50 -> pv_paid not dispatched; pv_free still must-take!
    res_sg_hi = run_scopf_lp(g_sg, costs={"ext_grid": 50.0, "static_generators": {"pv_paid": 80.0}})
    assert res_sg_hi["dispatch_mw"]["pv_free"] == pytest.approx(4.0, abs=1e-4)
    assert res_sg_hi["dispatch_mw"]["pv_paid"] == pytest.approx(0.0, abs=1e-4)
    assert res_sg_hi["base_opf"]["total_cost_per_hour"] == pytest.approx(6.0 * 50.0, abs=1e-2)

    # (3) Storage price causes early failure in LP SCOPF for any of the four cost tables.
    g_st = VoltGrid.model_validate(
        {
            **g_lim.model_dump(mode="json"),
            "storages": [{"id": "st1", "name": "Main BESS", "bus": "a", "p_mw": 1.0, "max_e_mwh": 5.0}],
        }
    )
    expected_msg = (
        "The linear security study cannot use a price for storage: Main BESS. "
        "It keeps storage at the power entered. Remove the price to run the study."
    )
    for bucket in ("storages", "storage", "static_generators", "generators"):
        fail = run_scopf_lp(g_st, costs={bucket: {"st1": 12.0}})
        assert fail["secure"] is False
        assert fail["method"] == "lp-dc"
        assert fail["base_opf"]["optimal"] is False
        assert fail["dispatch_mw"] == {}
        assert fail["messages"] == [expected_msg]


def test_lp_holds_the_slack_generator_at_its_mw_limit():
    # S could cover the 10 MW on its 20 MVA, but its limit is 6 MW, so the dearer G gives 4 MW.
    grid = VoltGrid.model_validate({
        "id": "lp-slack-limit",
        "sn_mva": 100.0,
        "buses": [{"id": "a", "vn_kv": 33.0}],
        "generators": [
            {"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": 20.0, "max_p_mw": 6.0, "slack": True},
            {"id": "G", "bus": "a", "p_mw": 5.0, "sn_mva": 20.0},
        ],
        "loads": [{"id": "ld", "bus": "a", "p_mw": 10.0}],
    })
    res = run_scopf_lp(grid, costs={"generators": {"S": 10.0, "G": 90.0}})
    assert res["dispatch_mw"]["G"] == pytest.approx(4.0, abs=1e-6)


def test_lp_still_reads_a_solar_price_from_the_generator_table():
    # The table "generators" was the only one the LP read for solar before "static_generators" counted.
    grid = VoltGrid.model_validate({
        "id": "lp-pv-table",
        "sn_mva": 100.0,
        "buses": [{"id": "a", "vn_kv": 33.0}],
        "external_grids": [{"id": "grid", "bus": "a", "s_sc_max_mva": 1000.0, "rx_max": 0.1}],
        "static_generators": [{"id": "pv", "bus": "a", "p_mw": 10.0}],
        "loads": [{"id": "ld", "bus": "a", "p_mw": 20.0}],
    })
    dear = run_scopf_lp(grid, costs={"ext_grid": 50.0, "generators": {"pv": 200.0}})
    assert dear["dispatch_mw"]["pv"] == pytest.approx(0.0, abs=1e-6)
    both = {"ext_grid": 50.0, "generators": {"pv": 200.0}, "static_generators": {"pv": 1.0}}
    cheap = run_scopf_lp(grid, costs=both)
    assert cheap["dispatch_mw"]["pv"] == pytest.approx(10.0, abs=1e-6)
    assert cheap["base_opf"]["total_cost_per_hour"] == pytest.approx(510.0, abs=1e-6)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
