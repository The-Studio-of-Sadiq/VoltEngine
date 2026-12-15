"""Two-layer soil earthing (task_now Step 5, EN 50522 Annex L / IEEE 80).

Validation target: IEEE Std 80 Annex B.5 / B.6 "Exhibit 1" — 61 m x 61 m grid,
4 meshes per side, 9 rods of 9.2 m, wire diameter 0.01 m buried 0.5 m, upper
layer 300 ohm·m to 4.6 m over 100 ohm·m. The EPRI TR-100622 BEM result printed
in the standard: Rg = 1.353 ohm, corner-mesh voltage 49.66 % of GPR, maximum
step voltage 18.33 % of GPR. Independent tools (ETAP, CSM) land within roughly
±15 % of those numbers; the assertions below use comparable bands.
"""

import pytest

from voltengine.cgm.models import Bus, EarthingGrid, VoltGrid
from voltengine.checks.earthing import EarthingRequest, earthing_screening
from voltengine.checks.earthing_ieee80 import (
    design_earthing,
    equivalent_resistivity,
    reflection_coefficient,
    wenner_apparent_resistivity,
)


def _b5_grid(two_layer: bool) -> VoltGrid:
    eg = EarthingGrid(
        id="eg1",
        bus="b1",
        length_m=61.0,
        width_m=61.0,
        spacing_m=15.25,
        burial_depth_m=0.5,
        conductor_mm2=78.54,
        conductor_diameter_m=0.01,
        rods=9,
        rod_length_m=9.2,
        soil_resistivity_ohm_m=300.0,
        soil_resistivity2_ohm_m=100.0 if two_layer else None,
        soil_layer_depth_m=4.6 if two_layer else None,
        fault_duration_s=0.5,
    )
    return VoltGrid(id="g1", name="b5", buses=[Bus(id="b1", vn_kv=115.0)], earthing_grids=[eg])


def test_ieee80_annex_b5_two_layer_values():
    res = design_earthing(_b5_grid(True), {"b1": 10_000.0})["grids"]["eg1"]
    assert res["soil_model"] == "two-layer"
    assert res["reflection_k"] == pytest.approx(-0.5)
    assert 100.0 < res["rho_eq_ohm_m"] < 300.0
    # Published BEM values (IEEE Std 80 Annex B.5).
    assert res["rg_ohm"] == pytest.approx(1.353, rel=0.10)
    assert res["em_v"] / res["gpr_v"] * 100 == pytest.approx(49.66, rel=0.20)
    assert res["es_v"] / res["gpr_v"] * 100 == pytest.approx(18.33, rel=0.25)


def test_uniform_soil_path_unchanged_and_higher():
    res_u = design_earthing(_b5_grid(False), {"b1": 10_000.0})["grids"]["eg1"]
    res_t = design_earthing(_b5_grid(True), {"b1": 10_000.0})["grids"]["eg1"]
    assert res_u["soil_model"] == "uniform"
    assert res_u["rho_eq_ohm_m"] is None
    # Two-layer credit only lowers grid resistance; mesh/step keep rho1, so equal.
    assert res_t["rg_ohm"] < res_u["rg_ohm"]
    assert res_t["rg_ohm"] / res_u["rg_ohm"] == pytest.approx(res_t["rho_eq_ohm_m"] / 300.0)
    assert res_t["em_v"] == pytest.approx(res_u["em_v"])


def test_equivalent_resistivity_limits():
    assert reflection_coefficient(300.0, 100.0) == pytest.approx(-0.5)
    assert equivalent_resistivity(200.0, 200.0, 4.6, 0.5) == pytest.approx(200.0)  # K = 0
    # Thick upper layer: tends to the harmonic mean 2*rho1*rho2/(rho1+rho2).
    assert equivalent_resistivity(300.0, 100.0, 100.0, 0.5) == pytest.approx(150.0)
    # Thin upper layer: stays close to rho1, below it for rho2 < rho1.
    thin = equivalent_resistivity(300.0, 100.0, 0.5, 0.5)
    assert 150.0 < thin < 300.0
    # rho2 > rho1 (K > 0): equivalent resistivity between the layers.
    assert 100.0 < equivalent_resistivity(100.0, 300.0, 4.6, 0.5) < 300.0


def test_wenner_apparent_resistivity_limits():
    assert wenner_apparent_resistivity(300.0, 100.0, 4.6, 0.2) == pytest.approx(300.0, rel=0.02)
    assert wenner_apparent_resistivity(300.0, 100.0, 4.6, 500.0) == pytest.approx(100.0, rel=0.05)
    mid = wenner_apparent_resistivity(300.0, 100.0, 4.6, 4.6)
    assert 100.0 < mid < 300.0
    assert wenner_apparent_resistivity(200.0, 200.0, 4.6, 10.0) == pytest.approx(200.0)


def test_two_layer_fields_must_be_paired():
    with pytest.raises(Exception, match="Two-layer soil needs both"):
        EarthingGrid(
            id="eg1",
            bus="b1",
            length_m=10.0,
            width_m=10.0,
            spacing_m=5.0,
            conductor_mm2=50.0,
            soil_resistivity_ohm_m=300.0,
            soil_resistivity2_ohm_m=100.0,
        )


def test_screening_two_layer():
    uniform = earthing_screening(
        EarthingRequest(
            soil_resistivity_ohm_m=300.0,
            grid_length_m=610.0,
            grid_area_m2=3721.0,
            burial_depth_m=0.5,
        )
    )
    two = earthing_screening(
        EarthingRequest(
            soil_resistivity_ohm_m=300.0,
            soil_resistivity2_ohm_m=100.0,
            soil_layer_depth_m=4.6,
            grid_length_m=610.0,
            grid_area_m2=3721.0,
            burial_depth_m=0.5,
        )
    )
    assert two["soil_model"] == "two-layer"
    assert 100.0 < two["rho_eq_ohm_m"] < 300.0
    assert two["grid_resistance_ohm"] < uniform["grid_resistance_ohm"]
    with pytest.raises(Exception, match="needs both"):
        earthing_screening(
            EarthingRequest(
                soil_resistivity_ohm_m=300.0,
                soil_layer_depth_m=4.6,
                grid_area_m2=100.0,
                grid_length_m=100.0,
            )
        )
