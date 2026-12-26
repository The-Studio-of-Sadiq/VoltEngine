"""Tests for OPF and curve solvers."""

import json
from pathlib import Path

from voltengine.cgm.models import VoltGrid
import pytest
from voltengine.solvers.curves import pv_curve, qv_curve
from voltengine.solvers.opf import run_opf


def example_grid():
    return VoltGrid.model_validate(json.loads((Path(__file__).parents[2] / "examples" / "factory_substation.volt.json").read_text(encoding="utf-8")))


def test_opf_synthetic_dispatch():
    """OPF on a minimal grid with ext_grid (cost 50) + gen-A (cost 10)."""
    grid = VoltGrid.model_validate(
        {
            "id": "opf-test",
            "buses": [
                {"id": "bus-slack", "vn_kv": 11.0},
                {"id": "bus-load", "vn_kv": 11.0},
            ],
            "external_grids": [
                {"id": "grid", "bus": "bus-slack", "vm_pu": 1.0, "s_sc_max_mva": 1000, "s_sc_min_mva": 500}
            ],
            "generators": [
                {
                    "id": "gen-A",
                    "bus": "bus-load",
                    "p_mw": 0.0,
                    "vm_pu": 1.0,
                    "sn_mva": 1.0,
                    "min_q_mvar": -0.5,
                    "max_q_mvar": 0.5,
                }
            ],
            "loads": [
                {"id": "load-1", "bus": "bus-load", "p_mw": 0.5, "q_mvar": 0.1}
            ],
            "lines": [
                {
                    "id": "line-1",
                    "from_bus": "bus-slack",
                    "to_bus": "bus-load",
                    "length_km": 1.0,
                    "r_ohm_per_km": 0.1,
                    "x_ohm_per_km": 0.2,
                    "c_nf_per_km": 0,
                    "max_i_ka": 1.0,
                }
            ],
        }
    )
    result = run_opf(grid)
    print(f"OPF synthetic dispatch: {result['dispatch_mw']}")
    print(f"OPF converged: {result['converged']}, optimal: {result['optimal']}")
    assert result["converged"], result["messages"]
    assert result["optimal"], "OPF should be optimal"
    assert "gen-A" in result["dispatch_mw"]
    assert "grid" in result["dispatch_mw"]
    total_dispatch = sum(result["dispatch_mw"].values())
    assert abs(total_dispatch - 0.5) < 0.02, f"Dispatch {total_dispatch} should match load 0.5"


def test_opf_factory_converges():
    """Factory grid with cheap PV (must-take) should converge and be optimal."""
    grid = example_grid()
    result = run_opf(grid)
    print(f"OPF factory dispatch: {result['dispatch_mw']}")
    print(f"OPF factory converged: {result['converged']}, optimal: {result['optimal']}")
    assert result["converged"], result["messages"]
    assert result["optimal"], "Factory OPF should be optimal"
    assert result["load_flow"] is not None
    assert "grid" in result["dispatch_mw"]
    assert "pv-1" in result["dispatch_mw"]
    pv_dispatch = result["dispatch_mw"]["pv-1"]
    assert abs(pv_dispatch - 0.12) < 0.01, f"PV should stay near 0.12 MW (must-take), got {pv_dispatch}"


def test_pv_curve_factory():
    """PV curve on factory grid: min_vm should drop monotonically with load factor."""
    grid = example_grid()
    result = pv_curve(grid, start=1.0, step=0.2, max_factor=2.0)
    print(f"PV curve points: {result['points']}")
    print(f"PV nose_factor: {result['nose_factor']}")

    converged_points = [p for p in result["points"] if p["converged"]]
    assert len(converged_points) >= 2, "At least two converged points expected"

    min_vms = [p["min_vm_pu"] for p in converged_points]
    for i in range(1, len(min_vms)):
        assert min_vms[i] <= min_vms[i - 1] + 1e-3, "min_vm_pu should not increase with load factor"

    if result["nose_factor"] is not None:
        assert result["nose_factor"] > 1.0, "Nose factor should be > 1"


def test_qv_curve_factory():
    """QV curve at bus-mcc: voltage should rise with capacitive injection."""
    grid = example_grid()
    q_points = [-0.1, 0.0, 0.1, 0.2]
    result = qv_curve(grid, "bus-mcc", q_points)
    print(f"QV curve points: {result['points']}")

    assert result["bus"] == "bus-mcc"
    converged = [p for p in result["points"] if p["converged"]]
    assert len(converged) >= 3, "Most QV points should converge"

    vms = [p["vm_pu"] for p in converged]
    for i in range(1, len(vms)):
        assert vms[i] >= vms[i - 1] - 1e-3, "vm_pu should not decrease with capacitive injection"


if __name__ == "__main__":
    test_opf_synthetic_dispatch()
    test_opf_factory_converges()
    test_pv_curve_factory()
    test_qv_curve_factory()
    print("All tests passed!")


def test_load_scaling_reaches_loads_entered_per_phase():
    from voltengine.solvers.scaling import scale_grid
    from voltengine.solvers.studies import run_load_flow
    from voltengine.solvers.timeseries import run_time_series

    def grid(**load):
        return VoltGrid.model_validate(
            {
                "id": "phases",
                "buses": [{"id": "a", "vn_kv": 20.0}, {"id": "b", "vn_kv": 20.0}],
                "external_grids": [{"id": "eg", "bus": "a"}],
                "lines": [
                    {"id": "l", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": 1.0,
                     "x_ohm_per_km": 2.0, "max_i_ka": 1.0}
                ],
                "loads": [{"id": "ld", "bus": "b", "p_mw": 6.0, "q_mvar": 1.5, **load}],
            }
        )

    total = grid()
    phases = grid(p_a_mw=1.0, p_b_mw=2.0, p_c_mw=3.0, q_a_mvar=1.5)
    for factor in (0.0, 1.0, 2.0, 3.0):
        # Constant power behind 1 + j2 ohm at 20 kV
        p, q = 6.0 * factor / 400.0, 1.5 * factor / 400.0
        b = 1.0 - 2.0 * (p + 2.0 * q)
        by_hand = ((b + (b**2 - 20.0 * (p**2 + q**2)) ** 0.5) / 2.0) ** 0.5
        for base in (total, phases):
            scaled = scale_grid(base, factor)
            VoltGrid.model_validate(scaled.model_dump())  # phase values still add up to the total
            assert abs(run_load_flow(scaled).buses["b"].vm_pu - by_hand) < 1e-6
    steps = [{"load_scale": 1.0}, {"load_scale": 3.0}]
    assert run_time_series(phases, steps)["max_loading_percent"] == run_time_series(total, steps)["max_loading_percent"]
    nose = [pv_curve(g, step=0.5, max_factor=40.0)["nose_factor"] for g in (total, phases)]
    assert nose[0] == nose[1] and nose[0] > 1.0

    # An injection entered as a negative load is scaled as well, not set to zero.
    assert scale_grid(grid(p_mw=-6.0), 2.0).loads[0].p_mw == -12.0


def test_generator_mw_limit_serialization_and_opf_behavior():
    from voltengine.cgm.models import Generator

    g_none = Generator(id="g1", bus="b", p_mw=5.0, sn_mva=10.0)
    assert g_none.mw_limit() == 10.0
    assert "max_p_mw" not in g_none.model_dump()
    assert "max_p_mw" not in g_none.model_dump(mode="json")
    g_zero = Generator(id="g2", bus="b", p_mw=0.0, sn_mva=10.0, max_p_mw=0.0)
    assert g_zero.mw_limit() == 0.0
    assert g_zero.model_dump()["max_p_mw"] == 0.0

    # Generator sn_mva=20 MVA, max_p_mw=8 MW, entered p_mw=12 MW, load=15 MW -> OPF caps gen at 8 MW.
    grid = VoltGrid.model_validate(
        {
            "id": "opf-mw-limit",
            "buses": [{"id": "a", "vn_kv": 11.0}],
            "external_grids": [{"id": "eg", "bus": "a", "vm_pu": 1.0}],
            "generators": [
                {"id": "G", "name": "Unit G", "bus": "a", "p_mw": 12.0, "sn_mva": 20.0, "max_p_mw": 8.0}
            ],
            "loads": [{"id": "ld", "bus": "a", "p_mw": 15.0}],
        }
    )
    res = run_opf(grid, costs={"ext_grid": 50.0, "generators": {"G": 10.0}})
    assert res["optimal"] is True
    assert res["dispatch_mw"]["G"] == pytest.approx(8.0, abs=1e-4)
    assert res["dispatch_mw"]["eg"] == pytest.approx(7.0, abs=1e-3)
    assert (
        "Generator Unit G is entered at 12 MW, above its limit of 8 MW. This study keeps it at or below the limit."
        in res["messages"]
    )

    # No-solution reason uses mw_limit() for MW (8 + 5 = 13 MW < 15 MW load), while Q fallback stays sn_mva.
    island_mw = VoltGrid.model_validate(
        {
            "id": "opf-mw-short",
            "buses": [{"id": "a", "vn_kv": 11.0}],
            "generators": [
                {"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": 5.0, "slack": True},
                {"id": "G", "bus": "a", "p_mw": 0.0, "sn_mva": 20.0, "max_p_mw": 8.0},
            ],
            "loads": [{"id": "ld", "bus": "a", "p_mw": 15.0}],
        }
    )
    fail_mw = run_opf(island_mw)
    assert fail_mw["optimal"] is False
    assert fail_mw["messages"][0] == "The load needs 15 MW but the generators can give only 13 MW."

    # Storage price emits a warning and OPF still runs.
    with_store = VoltGrid.model_validate(
        {
            **grid.model_dump(mode="json"),
            "storages": [{"id": "st1", "name": "BESS", "bus": "a", "p_mw": 2.0, "max_e_mwh": 10.0}],
        }
    )
    res_st = run_opf(with_store, costs={"storages": {"st1": 25.0}})
    assert res_st["optimal"] is True
    assert "The price for storage is not used: BESS. Storage stays at the power entered." in res_st["messages"]
