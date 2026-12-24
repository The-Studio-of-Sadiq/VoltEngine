import json
from pathlib import Path

from voltengine.cgm.models import Shunt, VoltGrid
from voltengine.solvers.studies import run_load_flow


def example_grid():
    return VoltGrid.model_validate(json.loads((Path(__file__).parents[2] / "examples" / "factory_substation.volt.json").read_text(encoding="utf-8")))


def test_example_load_flow_results_are_keyed_by_grid_ids():
    grid = example_grid()
    result = run_load_flow(grid)
    assert result.converged, result.messages
    assert 0.95 <= result.buses["bus-04kv"].vm_pu <= 1.05
    assert set(result.buses) == {bus.id for bus in grid.buses}
    assert set(result.lines) == {line.id for line in grid.lines}
    assert set(result.transformers) == {trafo.id for trafo in grid.transformers}


def test_shunt_capacitor_raises_bus_voltage():
    grid = example_grid()
    base = run_load_flow(grid)
    assert base.converged, base.messages
    before = base.buses["bus-04kv"].vm_pu
    grid.shunts.append(Shunt(id="sh1", name="Capacitor", bus="bus-04kv", q_mvar=-1.0, vn_kv=0.4))
    result = run_load_flow(grid)
    assert result.converged, result.messages
    assert result.buses["bus-04kv"].vm_pu > before + 0.005


def test_island_without_slack_returns_failure_not_exception():
    grid = VoltGrid.model_validate({"id": "island", "buses": [{"id": "b", "vn_kv": 0.4}], "loads": [{"id": "l", "bus": "b", "p_mw": 0.1}]})
    result = run_load_flow(grid)
    assert not result.converged
    assert result.messages

