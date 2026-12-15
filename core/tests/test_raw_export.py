import pytest
import math
"""D8: VoltGrid -> PSS(R)E RAW export round-trips through the importer and
preserves load-flow behaviour (bus voltages) on the savnw oracle case and
the factory example."""

from pathlib import Path

from voltengine.solvers.raw_export import grid_to_raw_text
from voltengine.solvers.raw_import import load_raw_file, parse_raw_text
from voltengine.solvers.studies import run_load_flow, run_short_circuit
from voltengine.cgm.models import Bus, Transformer3W, VoltGrid

FIXTURES = Path(__file__).parent / "fixtures"


def test_three_winding_transformer_raw_roundtrip():
    grid = VoltGrid(
        id="raw-3w", buses=[Bus(id="bus-101", vn_kv=110), Bus(id="bus-102", vn_kv=20), Bus(id="bus-103", vn_kv=0.4)],
        transformers3w=[Transformer3W(
            id="t3", hv_bus="bus-101", mv_bus="bus-102", lv_bus="bus-103",
            sn_hv_mva=40, sn_mv_mva=25, sn_lv_mva=15,
            vn_hv_kv=110, vn_mv_kv=20, vn_lv_kv=.4,
            vk_hv_percent=10, vk_mv_percent=8, vk_lv_percent=12,
            vkr_hv_percent=.4, vkr_mv_percent=.3, vkr_lv_percent=.5,
            name="3W transformer",
        )],
    )
    raw, notes = grid_to_raw_text(grid)
    assert "BEGIN TRANSFORMER DATA" in raw
    assert not notes
    imported, info = parse_raw_text(raw)
    assert len(imported.transformers3w) == 1
    result = imported.transformers3w[0]
    assert (result.hv_bus, result.mv_bus, result.lv_bus) == ("bus-101", "bus-102", "bus-103")
    assert (result.sn_hv_mva, result.sn_mv_mva, result.sn_lv_mva) == pytest.approx((40, 25, 15))
    # RAW values carry 6 significant figures
    assert (result.vk_hv_percent, result.vk_mv_percent, result.vk_lv_percent) == pytest.approx((10, 8, 12), rel=1e-5)
    assert (result.vkr_hv_percent, result.vkr_mv_percent, result.vkr_lv_percent) == pytest.approx((.4, .3, .5), rel=1e-5)
    assert (result.vn_hv_kv, result.vn_mv_kv, result.vn_lv_kv) == pytest.approx((110, 20, .4))
    assert (result.shift_mv_degree, result.shift_lv_degree) == pytest.approx((0.0, 150.0))


def test_sequence_export_records_and_impedance_conversion():
    from voltengine.cgm.models import Bus, ExternalGrid, Line, Transformer2W, VoltGrid
    from voltengine.solvers.raw_export import grid_to_seq_text

    grid = VoltGrid(
        id="seq", sn_mva=100,
        buses=[Bus(id="bus-1", vn_kv=110), Bus(id="bus-2", vn_kv=11), Bus(id="bus-3", vn_kv=11)],
        external_grids=[ExternalGrid(id="ext", bus="bus-1", s_sc_max_mva=500, rx_max=.1,
                                     x0x_max=1, r0x0_max=.1)],
        transformers=[
            Transformer2W(id="dyn", hv_bus="bus-1", lv_bus="bus-2", sn_mva=10, vn_hv_kv=110,
                          vn_lv_kv=11, vk_percent=10, vkr_percent=.5, vector_group="Dyn11",
                          vk0_percent=12, vkr0_percent=.6),
            Transformer2W(id="ynd", hv_bus="bus-2", lv_bus="bus-3", sn_mva=10, vn_hv_kv=11,
                          vn_lv_kv=11, vk_percent=10, vkr_percent=.5, vector_group="YNd11"),
        ],
        lines=[Line(id="line", from_bus="bus-2", to_bus="bus-3", length_km=2, r_ohm_per_km=.2,
                    x_ohm_per_km=.4, c_nf_per_km=10, max_i_ka=1, r0_ohm_per_km=.6,
                    x0_ohm_per_km=1.2, c0_nf_per_km=10)],
    )
    text = grid_to_seq_text(grid)
    assert text.rstrip().endswith("Q")
    sections = text.split("0 / END OF")
    # 11 section terminators, PSS/E v36 order.
    assert len(sections) == 12

    def records(block):
        return [
            [f.strip() for f in ln.split(",")]
            for ln in block.splitlines()
            if ln.strip() and not ln.lstrip().startswith(("@", "0 ", "Q"))
            and not ln.startswith(" SYSTEM") and "BEGIN" not in ln
        ]

    machines = records(sections[1])
    assert len(machines) == 1  # external grid equivalent machine, bus 1
    m = [float(x) for x in machines[0][2:10]]
    x1 = 1 / math.sqrt(1.01)  # rx 0.1 on MBASE = 500 MVA
    assert m[0] == pytest.approx(0.1 * x1) and m[1] == pytest.approx(x1)
    assert m[7] == pytest.approx(x1) and m[6] == pytest.approx(0.1 * x1)  # X0 = x0x*X1, R0 = r0x0*X0

    lines = records(sections[3])
    assert len(lines) == 1
    # 2*0.6 ohm / (11^2/100) = 0.99174 pu; 2*1.2 ohm = 1.98347 pu.
    assert float(lines[0][3]) == pytest.approx(0.99173554)
    assert float(lines[0][4]) == pytest.approx(1.9834711)

    trafos = {(r[0], r[1]): r for r in records(sections[5])}
    dyn = trafos[("1", "2")]
    ynd = trafos[("2", "3")]
    assert dyn[6] == "3"  # Dyn11: delta HV, earthed star LV -> path at J
    assert ynd[6] == "2"  # YNd11: earthed star HV -> path at I
    # vk0 12 %, vkr0 0.6 % on 10 MVA -> x10 on 100 MVA system base.
    assert float(dyn[9]) == pytest.approx(0.06)
    assert float(dyn[10]) == pytest.approx(math.sqrt(144 - 0.36) / 10)


@pytest.mark.parametrize(
    "group, cc",
    [("YNyn0", 1), ("YNd11", 2), ("YNd5", 2), ("Dyn11", 3), ("Dyn5", 3), ("Yyn0", 4), ("Yd11", 4), ("Dd0", 4)],
)
def test_zero_sequence_connection_codes(group, cc):
    from voltengine.solvers.raw_export import _zero_seq_cc

    assert _zero_seq_cc(group) == cc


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


@pytest.mark.parametrize(
    "group, cc",
    [("YNyn0d5", 224), ("YNyd11", 214), ("Yynd11", 124), ("Yyd0", 114), ("YNynyn0", 222)],
)
def test_zero_sequence_connection_codes_3w(group, cc):
    from voltengine.solvers.raw_export import _zero_seq_cc_3w

    assert _zero_seq_cc_3w(group) == cc


def test_sequence_export_3w_star_and_cc():
    from voltengine.solvers.raw_export import grid_to_seq_text

    grid = VoltGrid(
        id="seq3w", sn_mva=100,
        buses=[Bus(id="bus-1", vn_kv=115), Bus(id="bus-2", vn_kv=13.8), Bus(id="bus-3", vn_kv=4.16)],
        transformers3w=[Transformer3W(
            id="t3", hv_bus="bus-1", mv_bus="bus-2", lv_bus="bus-3",
            sn_hv_mva=50, sn_mv_mva=30, sn_lv_mva=20,
            vn_hv_kv=115, vn_mv_kv=13.8, vn_lv_kv=4.16,
            vk_hv_percent=10, vk_mv_percent=8, vk_lv_percent=12,
            vkr_hv_percent=.4, vkr_mv_percent=.3, vkr_lv_percent=.5,
            vector_group="YNyn0d5",
        )],
    )
    text = grid_to_seq_text(grid)

    def pair(z_pct, r_pct, s_pair):
        return complex(r_pct / 100 * 100 / s_pair, math.sqrt(z_pct**2 - r_pct**2) / 100 * 100 / s_pair)

    z12 = pair(10, .4, 30)   # HV-MV on min(50, 30)
    z23 = pair(8, .3, 20)    # MV-LV on min(30, 20)
    z31 = pair(12, .5, 20)   # HV-LV on min(50, 20)
    z1, z2, z3 = (z12 + z31 - z23) / 2, (z12 + z23 - z31) / 2, (z23 + z31 - z12) / 2

    record = None
    for ln in text.splitlines():
        fields = [f.strip() for f in ln.split(",")]
        if fields[:3] == ["1", "2", "3"] and len(fields) == 21:
            record = fields
    assert record is not None
    assert record[6] == "224"  # YN=2, yn=2, d=4
    assert float(record[9]) == pytest.approx(z1.real)
    assert float(record[10]) == pytest.approx(z1.imag)
    assert float(record[13]) == pytest.approx(z2.real)
    assert float(record[14]) == pytest.approx(z2.imag)
    assert float(record[17]) == pytest.approx(z3.real)
    assert float(record[18]) == pytest.approx(z3.imag)


def test_motor_export_raw_seq():
    from voltengine.cgm.models import Motor
    from voltengine.solvers.raw_export import grid_to_raw_text, grid_to_seq_text

    grid = VoltGrid(
        id="motors", sn_mva=100, frequency_hz=60,
        buses=[Bus(id="bus-101", vn_kv=13.8), Bus(id="bus-102", vn_kv=13.8), Bus(id="bus-103", vn_kv=13.8)],
        motors=[
            Motor(id="m-ind", bus="bus-102", pn_mech_mw=1.119, vn_kv=13.8, cos_phi=0.9,
                  efficiency_percent=95.0, lrc_pu=6.0, rx=0.05),
            Motor(id="m-syn", bus="bus-103", kind="synchronous", pn_mech_mw=3.42, vn_kv=13.8,
                  cos_phi=0.9, efficiency_percent=95.0, xdss_pu=0.2, rx=0.025),
        ],
    )
    raw, _notes = grid_to_raw_text(grid)
    assert "0 / END OF GNE DATA, BEGIN INDUCTION MACHINE DATA" in raw
    assert "0 / END OF INDUCTION MACHINE DATA, BEGIN LOAD TYPE DATA" in raw
    cimind = [ln for ln in raw.splitlines() if ln.startswith('   102,"')]
    assert len(cimind) == 1 and "1.309" in cimind[0] and "1.1779" in cimind[0]
    syn = [ln for ln in raw.splitlines() if ln.startswith("   103,'1 '")]
    assert len(syn) == 1 and "-3.600" in syn[0]  # negative PG synchronous motor

    seq = grid_to_seq_text(grid)
    ind = [ln for ln in seq.splitlines() if ln.strip().startswith("102,")]
    assert len(ind) == 1
    fields = [f.strip() for f in ind[0].split(",")]
    assert float(fields[4]) == pytest.approx(6.0)    # ILR2IR = LRC
    assert float(fields[5]) == pytest.approx(0.05)   # RTOX = rx
    machine = [ln for ln in seq.splitlines() if ln.strip().startswith("103,")]
    assert len(machine) == 1
    mfields = [f.strip() for f in machine[0].split(",")]
    assert float(mfields[3]) == pytest.approx(0.2)   # ZXPPDV = xdss

    roundtripped, _info = parse_raw_text(raw)
    assert len(roundtripped.buses) == 3


def test_generator_seq_transient_reactance():
    from voltengine.cgm.models import Generator
    from voltengine.solvers.raw_export import grid_to_seq_text

    grid = VoltGrid(
        id="genxdp", sn_mva=100,
        buses=[Bus(id="bus-1", vn_kv=13.8)],
        generators=[Generator(id="g", bus="bus-1", p_mw=10, sn_mva=25, vn_kv=13.8,
                              xdss_pu=0.15, xdp_pu=0.25, rdss_ohm=0.014283, cos_phi=0.9)],
    )
    text = grid_to_seq_text(grid)
    machine = [ln for ln in text.splitlines() if ln.strip().startswith("1,")]
    assert len(machine) == 1
    fields = [f.strip() for f in machine[0].split(",")]
    assert float(fields[3]) == pytest.approx(0.15)  # ZXPPDV = X''d
    assert float(fields[4]) == pytest.approx(0.25)  # ZXPDV = X'd

    transient = grid_to_seq_text(grid, transient_machine_reactance=True)
    tfields = [f.strip() for f in
               [ln for ln in transient.splitlines() if ln.strip().startswith("1,")][0].split(",")]
    assert float(tfields[3]) == pytest.approx(0.25)  # ZXPPDV carries X'd (delayed network)
    assert float(tfields[4]) == pytest.approx(0.25)  # ZXPDV = X'd unchanged
    assert float(tfields[5]) == pytest.approx(0.15)  # ZXSDV untouched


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
