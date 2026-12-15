"""H5: performance/scale baseline — synthetic radial grids at 15/100/1k buses."""

import time

import pytest

from voltengine.benchmarks import load_benchmark
from voltengine.checks.earthing_ieee80 import design_earthing
from voltengine.cgm.models import Bus, EarthingGrid, VoltGrid
from voltengine.solvers.dynamics import simulate_transient_stability
from voltengine.solvers.studies import run_load_flow, run_short_circuit


def _radial_grid(n_buses: int) -> VoltGrid:
    """Slack bus B1 with ~10-bus-deep feeder chains (depth-bounded voltage sag)."""
    buses = [{"id": "B1", "vn_kv": 11.0}]
    lines = []
    loads = []
    counter = 1
    chain_idx = 0
    while counter < n_buses:
        chain_idx += 1
        prev = "B1"
        depth = min(10, n_buses - counter)
        for d in range(depth):
            counter += 1
            bid = f"B{counter}"
            buses.append({"id": bid, "vn_kv": 11.0})
            lines.append(
                {
                    "id": f"L{counter}",
                    "from_bus": prev,
                    "to_bus": bid,
                    "length_km": 0.5,
                    "r_ohm_per_km": 0.1,
                    "x_ohm_per_km": 0.35,
                    "max_i_ka": 1.0,
                }
            )
            loads.append({"id": f"LD{counter}", "bus": bid, "p_mw": 0.2, "q_mvar": 0.06})
            prev = bid
    return VoltGrid.model_validate(
        {
            "id": f"perf{n_buses}",
            "sn_mva": 100.0,
            "buses": buses,
            "external_grids": [
                {"id": "EG", "bus": "B1", "vm_pu": 1.0, "s_sc_max_mva": 500.0, "rx_max": 0.1}
            ],
            "lines": lines,
            "loads": loads,
        }
    )


@pytest.mark.parametrize("n_buses,budget_s", [(15, 5.0), (100, 10.0), (1000, 60.0)])
def test_load_flow_scale(n_buses, budget_s):
    grid = _radial_grid(n_buses)
    assert len(grid.buses) == n_buses
    started = time.perf_counter()
    results = run_load_flow(grid)
    wall = time.perf_counter() - started
    assert results.converged, results.messages
    assert wall < budget_s, f"{n_buses}-bus LF took {wall:.1f}s (budget {budget_s}s)"
    assert results.elapsed_ms < budget_s * 1000
    voltages = [b.vm_pu for b in results.buses.values()]
    assert min(voltages) > 0.9 and max(voltages) <= 1.001


def test_short_circuit_100_bus():
    grid = _radial_grid(100)
    started = time.perf_counter()
    iec = run_short_circuit(grid)
    assert iec.converged, iec.messages
    assert time.perf_counter() - started < 15.0
    assert iec.short_circuit["B1"].ikss_ka > 1.0

    started = time.perf_counter()
    ansi = run_short_circuit(grid, standard="ANSI_C37")
    assert ansi.converged, ansi.messages
    assert time.perf_counter() - started < 15.0
    assert ansi.short_circuit["B1"].ikss_ka > 1.0


def test_short_circuit_1000_bus():
    grid = _radial_grid(1000)
    started = time.perf_counter()
    iec = run_short_circuit(grid)
    wall = time.perf_counter() - started
    assert iec.converged, iec.messages
    assert wall < 120.0, f"1000-bus IEC SC took {wall:.1f}s (budget 120s)"
    assert iec.short_circuit["B1"].ikss_ka > 1.0
    assert len(iec.short_circuit) == 1000


def test_classical_dynamics_ieee39_budget():
    grid = load_benchmark("ieee39")
    gen = grid.generators[0]
    started = time.perf_counter()
    res = simulate_transient_stability(
        grid,
        events=[{"time_s": 0.1, "clear_time_s": 0.25, "bus": gen.bus, "impedance_pu": 0.05}],
        t_end_s=2.0,
        dt_s=0.01,
    )
    wall = time.perf_counter() - started
    assert wall < 30.0, f"IEEE39 classical dynamics took {wall:.1f}s (budget 30s)"
    assert res["machines"], res["messages"]
    assert gen.id in res["machines"]


def test_earthing_design_budget():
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
        soil_resistivity2_ohm_m=100.0,
        soil_layer_depth_m=4.6,
        fault_duration_s=0.5,
    )
    grid = VoltGrid(id="g1", name="b5", buses=[Bus(id="b1", vn_kv=115.0)], earthing_grids=[eg])
    started = time.perf_counter()
    res = design_earthing(grid, {"b1": 10_000.0})
    wall = time.perf_counter() - started
    assert wall < 10.0, f"earthing design took {wall:.1f}s (budget 10s)"
    assert res
