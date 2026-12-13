"""D8: VoltGrid -> PSS(R)E RAW export round-trips through the importer and
preserves load-flow behaviour (bus voltages) on the savnw oracle case and
the factory example."""

from pathlib import Path

from voltengine.solvers.raw_export import grid_to_raw_text
from voltengine.solvers.raw_import import load_raw_file, parse_raw_text
from voltengine.solvers.studies import run_load_flow, run_short_circuit

FIXTURES = Path(__file__).parent / "fixtures"


def _lf_voltages(grid):
    results = run_load_flow(grid)
    assert results.converged, results.messages
    return {bus_id: (r.vm_pu, r.va_degree) for bus_id, r in results.buses.items()}


def test_export_roundtrip_preserves_load_flow_savnw():
    grid, _info = load_raw_file(FIXTURES / "savnw.raw")
    before = _lf_voltages(grid)

    text, _notes = grid_to_raw_text(grid)
    assert "BEGIN BUS DATA" in text
    assert text.rstrip().endswith("Q")

    roundtripped, _info2 = parse_raw_text(text, grid_id="savnw-rt")
    assert len(roundtripped.buses) == len(grid.buses)
    assert len(roundtripped.lines) == len(grid.lines)
    assert len(roundtripped.transformers) == len(grid.transformers)

    after = _lf_voltages(roundtripped)
    slack_va = before["bus-3011"][1]
    slack_va_after = after["bus-3011"][1]
    for bus_id, (vm, va) in before.items():
        vm2, va2 = after[bus_id]
        assert abs(vm2 - vm) < 1e-3, bus_id
        assert abs((va2 - slack_va_after) - (va - slack_va)) < 0.05, bus_id


def test_export_roundtrip_factory_converges():
    import json

    example = Path(__file__).parents[2] / "examples" / "factory_substation.volt.json"
    from voltengine.cgm.models import VoltGrid

    grid = VoltGrid.model_validate(json.loads(example.read_text(encoding="utf-8")))
    before = _lf_voltages(grid)

    text, notes = grid_to_raw_text(grid)
    roundtripped, _info = parse_raw_text(text, grid_id="factory-rt")
    after = _lf_voltages(roundtripped)
    assert len(roundtripped.buses) == len(grid.buses)
    from voltengine.solvers.raw_export import _bus_numbers

    numbers = _bus_numbers(grid)
    # Transformer nominal mismatch (0.415 kV vs 0.400 kV bus) exports via CW=2/NOMV2
    # so rated voltages and impedance bases round-trip cleanly.
    assert roundtripped.transformers[0].vn_lv_kv == 0.415
    for bus_id, (vm, _va) in before.items():
        assert abs(after[f"bus-{numbers[bus_id]}"][0] - vm) < 3e-3, bus_id
    # Advisory notes must not be errors; just ensure the channel works.
    assert isinstance(notes, list)


def test_bus_numbers_fallback_for_non_numeric_ids():
    from voltengine.cgm.models import Bus, ExternalGrid, Line, VoltGrid

    grid = VoltGrid(
        id="tiny",
        name="Tiny",
        sn_mva=100.0,
        buses=[
            Bus(id="alpha", name="Alpha", vn_kv=11.0),
            Bus(id="beta", name="Beta", vn_kv=11.0),
        ],
        external_grids=[
            ExternalGrid(id="ext", name="Grid", bus="alpha", vm_pu=1.0,
                         s_sc_max_mva=250.0, rx_max=0.1)
        ],
        lines=[
            Line(id="ln", name="L", from_bus="alpha", to_bus="beta",
                 length_km=1.0, r_ohm_per_km=0.1, x_ohm_per_km=0.3,
                 max_i_ka=1.0)
        ],
    )
    text, _notes = grid_to_raw_text(grid)
    roundtripped, _info = parse_raw_text(text, grid_id="tiny-rt")
    assert len(roundtripped.buses) == 2
    numbers = {b.id for b in roundtripped.buses}
    # Fallback numbers start at 1000; ids recover the bus-<n> convention.
    assert numbers == {"bus-1000", "bus-1001"}
    assert _lf_voltages(roundtripped)


def test_export_roundtrip_preserves_short_circuit_savnw():
    grid, _info = load_raw_file(FIXTURES / "savnw.raw")
    before = run_short_circuit(grid, fault="3ph", case="max")
    assert before.converged, before.messages

    text, _notes = grid_to_raw_text(grid)
    roundtripped, _info2 = parse_raw_text(text, grid_id="savnw-sc-rt")
    after = run_short_circuit(roundtripped, fault="3ph", case="max")
    assert after.converged, after.messages

    for bus_id, res in before.short_circuit.items():
        got = after.short_circuit[bus_id]
        rel_diff = abs(got.ikss_ka - res.ikss_ka) / res.ikss_ka
        assert rel_diff <= 1e-3, (bus_id, res.ikss_ka, got.ikss_ka)


def test_export_roundtrip_preserves_short_circuit_ext_and_gen():
    from voltengine.cgm.models import Bus, ExternalGrid, Generator, Line, Transformer2W, VoltGrid

    grid = VoltGrid(
        id="sc-rt",
        name="SC roundtrip",
        sn_mva=100.0,
        frequency_hz=50,
        buses=[
            Bus(id="bus-1", vn_kv=110.0),
            Bus(id="bus-2", vn_kv=20.0),
            Bus(id="bus-3", vn_kv=20.0),
        ],
        external_grids=[
            ExternalGrid(
                id="ext-1",
                bus="bus-1",
                vm_pu=1.0,
                s_sc_max_mva=500.0,
                s_sc_min_mva=500.0,
                rx_max=0.1,
                rx_min=0.1,
            )
        ],
        transformers=[
            Transformer2W(
                id="tr-1",
                hv_bus="bus-1",
                lv_bus="bus-2",
                sn_mva=40.0,
                vn_hv_kv=110.0,
                vn_lv_kv=20.0,
                vk_percent=10.0,
                vkr_percent=0.5,
            )
        ],
        lines=[
            Line(
                id="ln-1",
                from_bus="bus-2",
                to_bus="bus-3",
                length_km=5.0,
                r_ohm_per_km=0.12,
                x_ohm_per_km=0.35,
                c_nf_per_km=10.0,
                max_i_ka=0.5,
            )
        ],
        generators=[
            Generator(
                id="gen-1",
                bus="bus-3",
                p_mw=10.0,
                vm_pu=1.0,
                sn_mva=25.0,
                vn_kv=20.0,
                xdss_pu=0.18,
                rdss_ohm=0.18 * (20.0 ** 2) / 25.0 / 20.0,
                cos_phi=0.85,
            )
        ],
    )
    before = run_short_circuit(grid, fault="3ph", case="max")
    assert before.converged, before.messages

    text, _notes = grid_to_raw_text(grid)
    roundtripped, _info = parse_raw_text(text, grid_id="sc-rt-2")
    after = run_short_circuit(roundtripped, fault="3ph", case="max")
    assert after.converged, after.messages

    for bus_id, res in before.short_circuit.items():
        got = after.short_circuit[bus_id]
        rel_diff = abs(got.ikss_ka - res.ikss_ka) / res.ikss_ka
        assert rel_diff <= 1e-3, (bus_id, res.ikss_ka, got.ikss_ka)


def test_export_roundtrip_preserves_short_circuit_factory_nominal_mismatch():
    import json
    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.raw_export import _bus_numbers

    example = Path(__file__).parents[2] / "examples" / "factory_substation.volt.json"
    grid = VoltGrid.model_validate(json.loads(example.read_text(encoding="utf-8")))
    for sg in grid.static_generators:
        sg.in_service = False
    before = run_short_circuit(grid, fault="3ph", case="max", lv_tol_percent=6)
    assert before.converged, before.messages

    text, _notes = grid_to_raw_text(grid)
    roundtripped, _info = parse_raw_text(text, grid_id="factory-sc-rt")
    after = run_short_circuit(roundtripped, fault="3ph", case="max", lv_tol_percent=6)
    assert after.converged, after.messages

    numbers = _bus_numbers(grid)
    for bus_id, res in before.short_circuit.items():
        got = after.short_circuit[f"bus-{numbers[bus_id]}"]
        rel_diff = abs(got.ikss_ka - res.ikss_ka) / res.ikss_ka
        assert rel_diff <= 1e-3, (bus_id, res.ikss_ka, got.ikss_ka)
