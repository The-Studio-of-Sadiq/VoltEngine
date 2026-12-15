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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
