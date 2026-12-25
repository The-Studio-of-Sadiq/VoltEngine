import pytest


def test_missing_module(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def fake(name, *a, **k):
        if name == "opendssdirect":
            raise ImportError("nope")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    import voltengine.solvers.opendss_lf as opendss_lf
    import importlib
    importlib.reload(opendss_lf)
    with pytest.raises(RuntimeError):
        opendss_lf.run_opendss_load_flow(None)


def test_ieee519():
    from voltengine.solvers.ieee519 import ieee519_compliance

    res = ieee519_compliance(60, 1, {5: 3.0, 7: 2.0})
    assert res["overall_pass"] is True
    bad = ieee519_compliance(60, 1, {5: 11.0})
    assert bad["overall_pass"] is False


def _tiny_grid():
    from voltengine.cgm.models import (
        Bus,
        ExternalGrid,
        Load,
        Transformer2W,
        VoltGrid,
    )

    return VoltGrid(
        id="tiny-dss", name="Tiny DSS", sn_mva=100.0,
        buses=[Bus(id="hv", name="HV", vn_kv=11.0), Bus(id="lv", name="LV", vn_kv=0.4)],
        external_grids=[ExternalGrid(id="ext", name="G", bus="hv", vm_pu=1.0,
                                     s_sc_max_mva=250.0, rx_max=0.1)],
        transformers=[Transformer2W(
            id="tr", name="T", hv_bus="hv", lv_bus="lv", sn_mva=1.0, vn_hv_kv=11.0,
            vn_lv_kv=0.4, vk_percent=5.0, vkr_percent=1.1, vector_group="Dyn11",
            shift_degree=-30.0)],
        loads=[Load(id="ld", name="L", bus="lv", p_mw=0.1, q_mvar=0.03)],
    )


def test_opendss_matches_pandapower_on_dyn_case():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow
    from voltengine.solvers.studies import run_load_flow

    grid = _tiny_grid()
    dss_res = run_opendss_load_flow(grid)
    assert dss_res["converged"]
    pp_res = run_load_flow(grid)
    assert pp_res.converged
    lv = dss_res["bus_voltages"]["lv"]["vm_pu"]
    assert set(lv) == {"A", "B", "C"}
    for ph in ("A", "B", "C"):
        assert abs(lv[ph] - pp_res.buses["lv"].vm_pu) < 0.005, ph
    assert dss_res["element_powers"]["tr"]["p_kw"] == pytest.approx(100.0, abs=2.0)


def test_opendss_factory_converges():
    import json
    from pathlib import Path

    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    example = Path(__file__).resolve().parents[2] / "examples" / "factory_substation.volt.json"
    grid = VoltGrid.model_validate(json.loads(example.read_text(encoding="utf-8")))
    res = run_opendss_load_flow(grid)
    assert res["converged"]
    assert res["bus_voltages"]["bus-11kv"]["vm_pu"]["A"] == pytest.approx(1.0, abs=0.01)
    assert "bus-04kv" in res["bus_voltages"]


def test_opendss_holds_slack_voltage_and_angle_under_load():
    """Fault 4: Vsource.source holds external grid vm_pu and va_degree under load."""
    from voltengine.cgm.models import Bus, ExternalGrid, Line, Load, VoltGrid
    from voltengine.solvers.opendss_lf import run_opendss_load_flow
    from voltengine.solvers.studies import run_load_flow

    for vm_set, va_set in ((1.05, 12.0), (0.95, -10.0)):
        grid = VoltGrid(
            id="slack-hold",
            sn_mva=100.0,
            buses=[Bus(id="hv", vn_kv=11.0), Bus(id="lv", vn_kv=11.0)],
            external_grids=[ExternalGrid(id="ext", bus="hv", vm_pu=vm_set, va_degree=va_set)],
            lines=[
                Line(
                    id="ln",
                    from_bus="hv",
                    to_bus="lv",
                    length_km=1.0,
                    r_ohm_per_km=0.1,
                    x_ohm_per_km=0.3,
                    max_i_ka=1.0,
                )
            ],
            loads=[Load(id="ld", bus="lv", p_mw=5.0, q_mvar=2.0)],
        )
        dss_res = run_opendss_load_flow(grid)
        pp_res = run_load_flow(grid)
        assert dss_res["converged"] and pp_res.converged
        for ph, offset in (("A", 0.0), ("B", -120.0), ("C", 120.0)):
            assert dss_res["bus_voltages"]["hv"]["vm_pu"][ph] == pytest.approx(vm_set, abs=1e-4)
            diff = (dss_res["bus_voltages"]["hv"]["va_degree"][ph] - (va_set + offset) + 180.0) % 360.0 - 180.0
            assert abs(diff) < 1e-3
        assert dss_res["bus_voltages"]["lv"]["vm_pu"]["A"] == pytest.approx(
            pp_res.buses["lv"].vm_pu, abs=5e-4
        )

    # Single-phase and subset studies still hold the requested slack phases.
    for ph_arg in ("A", "B", "AB"):
        sub_grid = VoltGrid(
            id=f"slack-{ph_arg}",
            sn_mva=100.0,
            buses=[Bus(id="hv", vn_kv=11.0), Bus(id="lv", vn_kv=11.0)],
            external_grids=[ExternalGrid(id="ext", bus="hv", vm_pu=1.05, va_degree=12.0)],
            lines=[
                Line(
                    id="ln",
                    from_bus="hv",
                    to_bus="lv",
                    length_km=1.0,
                    r_ohm_per_km=0.1,
                    x_ohm_per_km=0.3,
                    max_i_ka=1.0,
                )
            ],
            loads=[Load(id="ld", bus="lv", p_mw=1.0, q_mvar=0.3)],
        )
        sub_res = run_opendss_load_flow(sub_grid, phases=ph_arg)
        assert sub_res["converged"]
        expected_ang = {"A": 12.0, "B": -108.0, "C": 132.0}
        for ph in ph_arg:
            assert sub_res["bus_voltages"]["hv"]["vm_pu"][ph] == pytest.approx(1.05, abs=1e-4)
            diff = (sub_res["bus_voltages"]["hv"]["va_degree"][ph] - expected_ang[ph] + 180.0) % 360.0 - 180.0
            assert abs(diff) < 1e-3


def test_opendss_parallel_transformers_match_double_size_unit():
    """Fault 5: parallel=2 transformer matches one double-MVA unit and pandapower."""
    from voltengine.cgm.models import Bus, ExternalGrid, Load, Transformer2W, VoltGrid
    from voltengine.solvers.opendss_lf import run_opendss_load_flow
    from voltengine.solvers.studies import run_load_flow

    def _make(sn_mva: float, parallel: int) -> VoltGrid:
        return VoltGrid(
            id=f"par-{parallel}",
            sn_mva=100.0,
            buses=[Bus(id="hv", vn_kv=20.0), Bus(id="lv", vn_kv=0.4)],
            external_grids=[ExternalGrid(id="ext", bus="hv", vm_pu=1.0)],
            transformers=[
                Transformer2W(
                    id="tr",
                    hv_bus="hv",
                    lv_bus="lv",
                    sn_mva=sn_mva,
                    vn_hv_kv=20.0,
                    vn_lv_kv=0.4,
                    vk_percent=6.0,
                    vkr_percent=1.0,
                    parallel=parallel,
                )
            ],
            loads=[Load(id="ld", bus="lv", p_mw=1.0, q_mvar=0.5)],
        )

    g_par2 = _make(sn_mva=1.0, parallel=2)
    g_double = _make(sn_mva=2.0, parallel=1)

    dss_par2 = run_opendss_load_flow(g_par2)
    dss_double = run_opendss_load_flow(g_double)
    pp_par2 = run_load_flow(g_par2)
    assert dss_par2["converged"] and dss_double["converged"] and pp_par2.converged

    lv_par2 = dss_par2["bus_voltages"]["lv"]["vm_pu"]["A"]
    lv_double = dss_double["bus_voltages"]["lv"]["vm_pu"]["A"]
    assert lv_par2 == pytest.approx(lv_double, abs=1e-6)
    # With vkr_percent split equally across both windings, OpenDSS matches pandapower within 1e-4 pu.
    assert lv_par2 == pytest.approx(pp_par2.buses["lv"].vm_pu, abs=1e-4)

    # Single 1 MVA unit also matches pandapower within 1e-4 pu.
    g_one = _make(sn_mva=1.0, parallel=1)
    dss_one = run_opendss_load_flow(g_one)
    pp_one = run_load_flow(g_one)
    assert dss_one["converged"] and pp_one.converged
    assert dss_one["bus_voltages"]["lv"]["vm_pu"]["A"] == pytest.approx(
        pp_one.buses["lv"].vm_pu, abs=1e-4
    )


def test_opendss_cable_charging_mvar_at_50_and_60_hz_without_leaking():
    """Cable charging Mvar matches V^2 * 2*pi*f*C at 50 Hz and 60 Hz and never leaks between runs."""
    import math
    import opendssdirect as dss
    from voltengine.cgm.models import Bus, ExternalGrid, Line, VoltGrid
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    def _cable_grid(freq_hz: float) -> VoltGrid:
        return VoltGrid(
            id=f"cable-{int(freq_hz)}",
            frequency_hz=freq_hz,
            sn_mva=100.0,
            buses=[Bus(id="b1", vn_kv=33.0), Bus(id="b2", vn_kv=33.0)],
            external_grids=[ExternalGrid(id="ext", bus="b1", vm_pu=1.0)],
            lines=[
                Line(
                    id="cbl",
                    from_bus="b1",
                    to_bus="b2",
                    length_km=10.0,
                    r_ohm_per_km=0.0,
                    x_ohm_per_km=1e-6,
                    c_nf_per_km=300.0,
                    max_i_ka=1.0,
                )
            ],
        )

    def _hand_charging_mvar(freq_hz: float) -> float:
        c_f = 300.0 * 1e-9 * 10.0
        return -(33.0 ** 2) * (2.0 * math.pi * freq_hz * c_f)

    res_50 = run_opendss_load_flow(_cable_grid(50.0))
    assert res_50["converged"]
    q_50_mvar = res_50["element_powers"]["cbl"]["q_kvar"] / 1000.0
    assert q_50_mvar == pytest.approx(_hand_charging_mvar(50.0), rel=1e-4)

    res_60 = run_opendss_load_flow(_cable_grid(60.0))
    assert res_60["converged"]
    q_60_mvar = res_60["element_powers"]["cbl"]["q_kvar"] / 1000.0
    assert q_60_mvar == pytest.approx(_hand_charging_mvar(60.0), rel=1e-4)

    # Running 50 Hz again after 60 Hz must still give the 50 Hz value, and vice versa.
    res_50_again = run_opendss_load_flow(_cable_grid(50.0))
    assert res_50_again["element_powers"]["cbl"]["q_kvar"] / 1000.0 == pytest.approx(
        _hand_charging_mvar(50.0), rel=1e-4
    )
    # DefaultBaseFrequency must not leak into subsequent direct OpenDSS usage.
    dss.Text.Command("clear")
    dss.Text.Command("new circuit.check_default bus1=b1 basekv=33.0")
    assert dss.Solution.Frequency() == pytest.approx(60.0)


def test_opendss_respects_zero_scaling():
    from voltengine.cgm.models import Bus, ExternalGrid, Load, StaticGenerator, VoltGrid
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    grid = VoltGrid(
        id="zero-scale",
        sn_mva=100.0,
        buses=[Bus(id="b1", vn_kv=11.0)],
        external_grids=[ExternalGrid(id="ext", bus="b1", vm_pu=1.0)],
        loads=[Load(id="ld", bus="b1", p_mw=5.0, q_mvar=2.0, scaling=0.0)],
        static_generators=[StaticGenerator(id="sg", bus="b1", p_mw=3.0, q_mvar=1.0, scaling=0.0)],
    )
    res = run_opendss_load_flow(grid)
    assert res["converged"]
    assert res["losses_kw"] == pytest.approx(0.0, abs=1e-6)


# --------------------------------------------------------------- against the AC load flow and by hand


def _feeder(r: float = 0.0, x: float = 8.0, **elements):
    """20 kV supply at a, one line to b."""
    from voltengine.cgm.models import VoltGrid

    return VoltGrid.model_validate(
        {
            "id": "feeder",
            "buses": [{"id": "a", "vn_kv": 20.0}, {"id": "b", "vn_kv": 20.0}],
            "external_grids": [{"id": "eg", "bus": "a"}],
            "lines": [
                {"id": "l", "from_bus": "a", "to_bus": "b", "length_km": 1.0, "r_ohm_per_km": r,
                 "x_ohm_per_km": x, "max_i_ka": 1.0}
            ],
            **elements,
        }
    )


def _receiving_voltage(r: float, x: float, p: float, q: float, v_send: float = 1.0) -> float:
    """Voltage behind r + jx (ohm, 20 kV) with a constant P and Q (MW, Mvar) at the end."""
    import math

    r, x = r / 400.0, x / 400.0
    b = v_send**2 - 2.0 * (r * p + x * q)
    return math.sqrt((b + math.sqrt(b**2 - 4.0 * (r**2 + x**2) * (p**2 + q**2))) / 2.0)


def test_opendss_shunts_use_their_own_rated_voltage():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    def v_b(r=0.0, x=8.0, **shunt):
        res = run_opendss_load_flow(_feeder(r, x, shunts=[{"id": "sh", "bus": "b", **shunt}]))
        assert res["converged"]
        return res["bus_voltages"]["b"]["vm_pu"]["A"], res["element_powers"]["l"]["p_kw"]

    # Capacitor: 1 / (1 - X * Q / Vn^2)
    assert v_b(q_mvar=-3.0)[0] == pytest.approx(1.0 / (1.0 - 8.0 * 3.0 / 400.0), abs=1e-5)
    assert v_b(q_mvar=-3.0, vn_kv=22.0)[0] == pytest.approx(1.0 / (1.0 - 8.0 * 3.0 / 484.0), abs=1e-5)
    assert v_b(q_mvar=2.0)[0] == pytest.approx(1.0 / (1.0 + 8.0 * 2.0 / 400.0), abs=1e-5)
    # Active power only: 3 MW at 20 kV is 133.33 ohm behind 0.2 + j1 ohm.
    volts, p_kw = v_b(r=0.2, x=1.0, p_mw=3.0, q_mvar=0.0)
    current = 1.0 / abs(complex(400.0 / 3.0 + 0.2, 1.0))
    assert volts == pytest.approx(400.0 / 3.0 * current, abs=1e-5)
    assert p_kw == pytest.approx((400.0 / 3.0 + 0.2) * current**2 * 400.0 * 1000.0, rel=1e-4)


def test_opendss_slack_generator_holds_its_voltage():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    grid = _feeder(
        0.5, 2.0,
        external_grids=[],
        generators=[{"id": "S", "bus": "a", "p_mw": 0.0, "sn_mva": 10.0, "vm_pu": 1.04, "slack": True}],
        loads=[{"id": "ld", "bus": "b", "p_mw": 2.0, "q_mvar": 0.5}],
    )
    volts = run_opendss_load_flow(grid)["bus_voltages"]
    assert volts["a"]["vm_pu"]["A"] == pytest.approx(1.04, abs=1e-5)
    assert volts["b"]["vm_pu"]["A"] == pytest.approx(_receiving_voltage(0.5, 2.0, 2.0, 0.5, 1.04), abs=1e-5)


def test_opendss_sources_and_storages_keep_constant_power():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    # Charging at 2.4 MW on a weak feeder, well below 0.9 pu.
    weak = _feeder(30.0, 20.0, storages=[{"id": "st", "bus": "b", "p_mw": 2.4, "max_e_mwh": 5.0}])
    expected = _receiving_voltage(30.0, 20.0, 2.4, 0.0)
    assert expected < 0.8
    assert run_opendss_load_flow(weak)["bus_voltages"]["b"]["vm_pu"]["A"] == pytest.approx(expected, abs=5e-4)

    # One phase: the element is rated line to neutral and keeps its 0.3 MW.
    for elements, p_kw in (
        ({"loads": [{"id": "x", "bus": "b", "p_mw": 0.3}]}, 300.0),
        ({"storages": [{"id": "x", "bus": "b", "p_mw": 0.3, "max_e_mwh": 1.0}]}, 300.0),
        ({"static_generators": [{"id": "x", "bus": "b", "p_mw": 0.3}]}, -300.0),
    ):
        res = run_opendss_load_flow(_feeder(0.1, 0.3, **elements), phases="A")
        assert res["element_powers"]["l"]["p_kw"] == pytest.approx(p_kw, abs=0.5)
        assert any("Studied phases: A." in m for m in res["messages"])


def test_opendss_generator_gets_reactive_power_and_a_message():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    gen = {"id": "G", "name": "Hydro 1", "bus": "b", "p_mw": 2.0, "sn_mva": 5.0, "vm_pu": 1.0}
    res = run_opendss_load_flow(
        _feeder(4.0, 10.0, loads=[{"id": "ld", "bus": "b", "p_mw": 5.0, "q_mvar": 4.0}], generators=[gen])
    )
    assert res["converged"]
    assert res["bus_voltages"]["b"]["vm_pu"]["A"] == pytest.approx(1.0, abs=1e-4)
    assert any("Hydro 1" in m and "not regulated" in m for m in res["messages"])

    # 60 MW cannot pass this feeder, so there is no reactive power to take over.
    failed = run_opendss_load_flow(
        _feeder(4.0, 10.0, loads=[{"id": "ld", "bus": "b", "p_mw": 60.0}],
                generators=[{**gen, "bus": "c"}], buses=[{"id": i, "vn_kv": 20.0} for i in "abc"],
                transformers=[{"id": "t", "hv_bus": "b", "lv_bus": "c", "sn_mva": 5.0, "vn_hv_kv": 20.0,
                               "vn_lv_kv": 20.0, "vk_percent": 6.0, "vkr_percent": 0.5}])
    )
    assert any("Hydro 1" in m and "did not converge" in m for m in failed["messages"])


def test_opendss_names_a_second_external_grid_it_leaves_out():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    grid = _feeder(external_grids=[{"id": "eg", "bus": "a"}, {"id": "eg2", "name": "North", "bus": "b"}])
    assert any("left out: North." in m for m in run_opendss_load_flow(grid)["messages"])


def test_opendss_single_phase_and_delta_loads():
    """2 MVA Dyn11 unit with equal impedances in all sequences: each LV phase sees only its own current."""
    import cmath
    import math

    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    def volts(studied="ABC", **load):
        grid = VoltGrid.model_validate(
            {
                "id": "lv",
                "buses": [{"id": "hv", "vn_kv": 20.0}, {"id": "lv", "vn_kv": 0.4}],
                "external_grids": [{"id": "eg", "bus": "hv"}],
                "transformers": [
                    {"id": "t", "hv_bus": "hv", "lv_bus": "lv", "sn_mva": 2.0, "vn_hv_kv": 20.0,
                     "vn_lv_kv": 0.4, "vk_percent": 6.0, "vkr_percent": 1.0}
                ],
                "loads": [{"id": "ld", "name": "Welder", "bus": "lv", **load}],
            }
        )
        res = run_opendss_load_flow(grid, phases=studied)
        assert res["converged"]
        return res["bus_voltages"]["lv"]["vm_pu"], res["messages"]

    z = complex(0.01, math.sqrt(0.06**2 - 0.01**2))

    def by_hand(phase_mva=(0, 0, 0), delta_mva=(0, 0, 0)):
        """Fixed-point solution per phase, powers in pu of 2 MVA / 3."""
        source = [cmath.exp(-2j * math.pi * k / 3.0) for k in range(3)]
        v = list(source)
        for _ in range(100):
            i = [(s * 1.5 / u).conjugate() for s, u in zip(phase_mva, v)]
            for k, s in enumerate(delta_mva):
                branch = (s * 1.5 / (v[k] - v[(k + 1) % 3])).conjugate()
                i[k] += branch
                i[(k + 1) % 3] -= branch
            v = [e - z * c for e, c in zip(source, i)]
        return [abs(u) for u in v]

    hand = by_hand((0.4, 0, 0))
    assert hand[0] == pytest.approx(0.99332, abs=1e-5) and hand[1:] == [pytest.approx(1.0)] * 2
    for load in ({"p_mw": 0.4, "p_a_mw": 0.4}, {"p_mw": 0.4, "phases": "a"}, {"p_mw": 0.2, "phases": "a", "scaling": 2}):
        assert list(volts(**load)[0].values()) == pytest.approx(hand, abs=2e-5)

    split = {"p_a_mw": 0.1, "p_b_mw": 0.3, "p_c_mw": 0.0, "q_a_mvar": 0.05, "q_b_mvar": 0.0, "q_c_mvar": 0.1}
    assert list(volts(p_mw=0.4, q_mvar=0.15, **split)[0].values()) == pytest.approx(
        by_hand((0.1 + 0.05j, 0.3, 0.1j)), abs=2e-5
    )
    assert list(volts(p_mw=0.4, q_mvar=0.1, phases="a", connection="delta")[0].values()) == pytest.approx(
        by_hand(delta_mva=(0.4 + 0.1j, 0, 0)), abs=2e-5
    )
    even = by_hand([(0.4 + 0.1j) / 3.0] * 3)
    for connection in ("wye", "delta"):
        assert list(volts(p_mw=0.4, q_mvar=0.1, connection=connection)[0].values()) == pytest.approx(even, abs=2e-5)

    # Only phase A studied: the part on phase B is named as left out.
    only_a, messages = volts(studied="A", p_mw=0.4, p_a_mw=0.1, p_b_mw=0.3)
    assert only_a["A"] == pytest.approx(by_hand((0.1, 0, 0))[0], abs=2e-5)
    assert any("Welder" in m and "left out" in m for m in messages)


# ------------------------------------------------------- vector groups, iron losses, unbalanced loads


def _unit(vector_group="Dyn11", loads=(), km=10.0, **trafo):
    """Stiff 20 kV supply, a line with equal impedances in all sequences, a 2 MVA 6 % unit."""
    from voltengine.cgm.models import VoltGrid

    return VoltGrid.model_validate(
        {
            "id": "unit",
            "buses": [{"id": "s", "vn_kv": 20.0}, {"id": "hv", "vn_kv": 20.0}, {"id": "lv", "name": "Board", "vn_kv": 0.4}],
            "external_grids": [
                {"id": "eg", "bus": "s", "s_sc_max_mva": 1e7, "rx_max": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1}
            ],
            "lines": [
                {"id": "l", "from_bus": "s", "to_bus": "hv", "length_km": km, "r_ohm_per_km": 0.2, "x_ohm_per_km": 0.35,
                 "r0_ohm_per_km": 0.2, "x0_ohm_per_km": 0.35, "c0_nf_per_km": 0.0, "max_i_ka": 1.0}
            ],
            "transformers": [
                {"id": "t", "name": "T1", "hv_bus": "hv", "lv_bus": "lv", "sn_mva": 2.0, "vn_hv_kv": 20.0,
                 "vn_lv_kv": 0.4, "vk_percent": 6.0, "vkr_percent": 1.0, "vk0_percent": 6.0, "vkr0_percent": 1.0,
                 "vector_group": vector_group, **trafo}
            ],
            "loads": [
                {"id": f"d{n}", "bus": bus, "phases": ph, "p_mw": s.real, "q_mvar": s.imag}
                for n, (bus, ph, s) in enumerate(loads)
            ],
        }
    )


def _phasors(row):
    import cmath
    import math

    return [cmath.rect(row["vm_pu"][p], math.radians(row["va_degree"][p])) for p in "ABC"]


# The two HV phases across which the winding of LV phase a lies (None: the neutral).
@pytest.mark.parametrize(
    "vector_group, ends",
    [("Dyn1", (0, 2)), ("Dyn5", (1, 0)), ("Dyn7", (2, 0)), ("Dyn11", (0, 1)), ("Yzn11", (0, 1)),
     ("YNyn0", (0, None)), ("YNyn6", (None, 0))],
)
def test_opendss_and_three_phase_study_load_the_right_hv_phases(vector_group, ends):
    import cmath
    import math

    from voltengine.solvers.opendss_lf import run_opendss_load_flow
    from voltengine.solvers.unbalanced_lf import run_unbalanced_load_flow

    lv_load, hv_load = 0.6 + 0.1j, 0.8 + 0.2j  # on LV phase a and HV phase b
    z_line = 10.0 * (0.2 + 0.35j) / 200.0  # pu of 2 MVA
    z_unit = complex(0.01, math.sqrt(0.06**2 - 0.01**2))
    ratio = 1.0 if None in ends else 1.0 / math.sqrt(3.0)
    source = [cmath.exp(-2j * math.pi * k / 3.0) for k in range(3)]

    def emf(volts, k):
        a, b = (0.0 if e is None else volts[(e + k) % 3] for e in ends)
        return (a - b) * ratio

    hv, lv_a = list(source), emf(source, 0)
    for _ in range(100):
        i_lv = (lv_load * 1.5 / lv_a).conjugate()
        current = [0j, (hv_load * 1.5 / hv[1]).conjugate(), 0j]
        for end, sign in zip(ends, (1.0, -1.0)):
            if end is not None:
                current[end] += sign * ratio * i_lv
        hv = [e - z_line * i for e, i in zip(source, current)]
        lv_a = emf(hv, 0) - z_unit * i_lv
    want = {"hv": hv, "lv": [lv_a, emf(hv, 1), emf(hv, 2)]}

    grid = _unit(vector_group, [("lv", "a", lv_load), ("hv", "b", hv_load)])
    dss, three = run_opendss_load_flow(grid), run_unbalanced_load_flow(grid)
    assert dss["converged"] and three["converged"]
    for bus, volts in want.items():
        row = three["buses"][bus]
        got = [cmath.rect(row[f"vm_{p}_pu"], math.radians(row[f"va_{p}_degree"])) for p in "abc"]
        assert max(abs(g - w) for g, w in zip(got, volts)) < 5e-5
        assert max(abs(g - w) for g, w in zip(_phasors(dss["bus_voltages"][bus]), volts)) < 5e-5


def test_opendss_vector_group_that_does_not_fit_the_phase_shift_is_named():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    loads = [("lv", "a", 0.6 + 0j)]
    odd = run_opendss_load_flow(_unit("Dyn11", loads, shift_degree=0.0))
    fits = run_opendss_load_flow(_unit("Dyn11", loads))
    assert any("does not fit" in m and "T1" in m for m in odd["messages"])
    assert not fits["messages"]
    assert odd["bus_voltages"]["lv"]["vm_pu"] == pytest.approx(fits["bus_voltages"]["lv"]["vm_pu"])


@pytest.mark.parametrize("vector_group", ["Yyn0", "YNy0", "YNd11", "Dy11", "Dzn0"])
def test_opendss_refuses_a_neutral_current_without_a_way_back(vector_group):
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    res = run_opendss_load_flow(_unit(vector_group, [("lv", "a", 0.6 + 0j)]))
    assert res["converged"] is False and res["bus_voltages"] == {}
    if vector_group == "Dzn0":
        # A zigzag winding does carry a neutral current; the study only cannot model it.
        assert any("Board" in m and "T1 (Dzn0)" in m and "zigzag" in m for m in res["messages"])
        assert not any("way back" in m for m in res["messages"])
    else:
        assert any("Board" in m and "neutral current" in m for m in res["messages"])

    balanced = run_opendss_load_flow(_unit(vector_group, [("lv", "abc", 0.6 + 0.1j)]))
    z = 10.0 * (0.2 + 0.35j) / 200.0 + complex(0.01, 0.0035**0.5)
    p, q = 0.3, 0.05
    b = 1.0 - 2.0 * (z.real * p + z.imag * q)
    by_hand = ((b + (b**2 - 4.0 * abs(z) ** 2 * (p**2 + q**2)) ** 0.5) / 2.0) ** 0.5
    assert balanced["converged"]
    assert list(balanced["bus_voltages"]["lv"]["vm_pu"].values()) == pytest.approx([by_hand] * 3, abs=2e-5)


@pytest.mark.parametrize("vector_group", ["YNd11", "Yyn0"])
def test_opendss_no_zero_sequence_voltage_passes_a_delta_or_a_floating_star(vector_group):
    """Only the positive and the negative sequence reach the other side, turned by +30 and -30 degrees."""
    import cmath
    import math

    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    volts = run_opendss_load_flow(_unit(vector_group, [("hv", "a", 0.8 + 0.2j)]))["bus_voltages"]
    hv, lv = _phasors(volts["hv"]), _phasors(volts["lv"])
    a = cmath.exp(2j * math.pi / 3.0)
    v0, v1, v2 = sum(hv) / 3, (hv[0] + a * hv[1] + a**2 * hv[2]) / 3, (hv[0] + a**2 * hv[1] + a * hv[2]) / 3
    turn = cmath.exp(1j * math.pi / 6.0) if vector_group == "YNd11" else 1.0
    v1, v2 = v1 * turn, v2 / turn
    assert abs(v0) > 0.003
    for got, want in zip(lv, (v1 + v2, a**2 * v1 + a * v2, a * v1 + a**2 * v2)):
        assert abs(got - want) < 1e-4


def test_opendss_transformer_iron_losses_and_magnetising_current():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    for parallel in (1, 2):
        grid = _unit(loads=[("lv", "abc", 0.001 + 0j)], km=1e-6, pfe_kw=20.0, i0_percent=3.0, parallel=parallel)
        res = run_opendss_load_flow(grid)
        # 3 % of 2 MVA is 60 kVA, of which 20 kW are losses.
        assert res["losses_kw"] == pytest.approx(20.0 * parallel, rel=0.005)
        assert res["element_powers"]["t"]["p_kw"] == pytest.approx(20.0 * parallel + 1.0, rel=0.005)
        assert res["element_powers"]["t"]["q_kvar"] == pytest.approx((60.0**2 - 20.0**2) ** 0.5 * parallel, rel=0.005)


def test_opendss_one_studied_phase_gives_the_same_result_for_each_phase():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    seen = [
        run_opendss_load_flow(_unit(loads=[("lv", p.lower(), 0.4 + 0j)]), phases=p)["bus_voltages"]["lv"]["vm_pu"][p]
        for p in "ABC"
    ]
    assert seen[0] == pytest.approx(0.989, abs=0.001)
    assert seen[1:] == pytest.approx([seen[0]] * 2, abs=1e-6)


@pytest.mark.parametrize("vector_group", ["YNd11", "Yyn0"])
def test_opendss_balanced_equipment_behind_a_unit_without_neutral_path_under_unbalance(vector_group):
    """Load, motor and PV need no neutral: only positive and negative sequence currents flow behind the unit."""
    import cmath
    import math

    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    grid = _unit(vector_group, [("hv", "a", 0.8 + 0.2j), ("lv", "abc", 1.2 + 0.3j)])
    grid = type(grid).model_validate(
        {
            **grid.model_dump(),
            "schema_version": "1.1",
            "motors": [{"id": "m", "bus": "lv", "pn_mech_mw": 0.38, "cos_phi": 0.8, "efficiency_percent": 95.0}],
            "static_generators": [{"id": "pv", "bus": "lv", "p_mw": 0.5}],
        }
    )
    # Motor: 0.38 / 0.95 = 0.4 MW at power factor 0.8, so 0.3 Mvar.
    total = (1.2 + 0.3j) + (0.4 + 0.3j) - 0.5

    a = cmath.exp(2j * math.pi / 3.0)
    turn = cmath.exp(1j * math.pi / 6.0) if vector_group == "YNd11" else 1.0
    z_line = 10.0 * (0.2 + 0.35j) / 200.0  # pu of 2 MVA
    z_unit = complex(0.01, math.sqrt(0.06**2 - 0.01**2))
    source = [1.0, a**2, a]

    def through(x, angle):
        """Phase quantities on the other side: no zero sequence, the others turned in opposite directions."""
        x1 = (x[0] + a * x[1] + a**2 * x[2]) / 3 * angle
        x2 = (x[0] + a**2 * x[1] + a * x[2]) / 3 / angle
        return [x1 + x2, a**2 * x1 + a * x2, a * x1 + a**2 * x2]

    hv, lv = list(source), through(source, turn)
    for _ in range(200):
        branch = [(total / 3 * 1.5 / (lv[k] - lv[(k + 1) % 3])).conjugate() for k in range(3)]
        i_lv = [branch[k] - branch[k - 1] for k in range(3)]
        i_hv = through(i_lv, 1.0 / turn)
        i_hv[0] += ((0.8 + 0.2j) * 1.5 / hv[0]).conjugate()
        if vector_group == "YNd11":  # the earthed star also takes the zero sequence of the supply side
            i_hv = [i + sum(hv) / 3 / z_unit for i in i_hv]
        hv = [e - z_line * i for e, i in zip(source, i_hv)]
        lv = [e - z_unit * i for e, i in zip(through(hv, turn), i_lv)]

    res = run_opendss_load_flow(grid)
    assert res["converged"]
    for bus, want in (("hv", hv), ("lv", lv)):
        assert max(abs(g - w) for g, w in zip(_phasors(res["bus_voltages"][bus]), want)) < 1e-4
    assert max(map(abs, lv)) - min(map(abs, lv)) > 0.005


def test_opendss_industrial_plant_with_a_single_phase_load():
    """YNd11 main units: the small load on one phase hardly moves the average voltage."""
    import json
    from pathlib import Path

    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    example = Path(__file__).resolve().parents[2] / "examples" / "industrial_plant.volt.json"
    data = json.loads(example.read_text(encoding="utf-8"))
    balanced = run_opendss_load_flow(VoltGrid.model_validate(data))
    load = next(ld for ld in data["loads"] if ld["id"] == "L_SUB1_AUX")
    load["phases"] = "a"
    res = run_opendss_load_flow(VoltGrid.model_validate(data))
    assert balanced["converged"] and res["converged"]
    volts = res["bus_voltages"][load["bus"]]["vm_pu"]
    assert volts["A"] < min(volts["B"], volts["C"]) - 0.001
    for bus, row in res["bus_voltages"].items():
        before = balanced["bus_voltages"][bus]["vm_pu"]
        assert sum(row["vm_pu"].values()) == pytest.approx(sum(before.values()), abs=0.005)


def test_opendss_says_when_it_finds_no_solution():
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    # The most that 20 kV can send through 20 ohm is 400 / (2 * 20) = 10 MW.
    res = run_opendss_load_flow(_feeder(0.0, 20.0, loads=[{"id": "ld", "bus": "b", "p_mw": 14.0}]))
    assert res["converged"] is False
    assert any("no solution" in m for m in res["messages"])
    assert not run_opendss_load_flow(_feeder(0.0, 20.0, loads=[{"id": "ld", "bus": "b", "p_mw": 8.0}]))["messages"]


@pytest.mark.parametrize("vector_group", ["YNd11", "Yd11", "Dd0"])
@pytest.mark.parametrize("balanced_mw", [0.0, 1.0])
def test_opendss_line_to_line_load_behind_a_unit_without_neutral_path(vector_group, balanced_mw):
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    data = _unit(vector_group, [("lv", "abc", complex(balanced_mw, 0.2 * balanced_mw))]).model_dump()
    data["loads"].append(
        {"id": "ll", "bus": "lv", "phases": "ab", "connection": "delta", "p_mw": 0.3, "q_mvar": 0.1}
    )
    res = run_opendss_load_flow(type(_unit()).model_validate(data))
    assert res["converged"], res["messages"]
    v = _phasors(res["bus_voltages"]["lv"])
    # Phase c carries no line-to-line load, so it stays highest; no zero-sequence voltage appears.
    assert max(map(abs, v)) < 1.005 and min(map(abs, v)) > 0.90
    assert abs(sum(v)) / 3 < 1e-3
