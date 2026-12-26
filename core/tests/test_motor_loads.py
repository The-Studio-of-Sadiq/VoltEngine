"""Tests for motor handling across VoltEngine studies (F41)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
import yaml

from voltengine.cgm.models import VoltGrid
from voltengine.checks.harmonics import harmonic_frequency_scan, harmonic_scan
from voltengine.packs.loader import load_pack
from voltengine.reporting.dashboard import build_dashboard
from voltengine.solvers.areas import area_summary
from voltengine.solvers.curves import pv_curve
from voltengine.solvers.dc_load_flow import run_dc_load_flow
from voltengine.solvers.dynamics import simulate_transient_stability
from voltengine.solvers.motor_loads import motors_as_loads
from voltengine.solvers.opendss_lf import run_opendss_load_flow
from voltengine.solvers.reliability import run_reliability
from voltengine.solvers.scaling import scale_grid
from voltengine.solvers.scopf import run_scopf_lp
from voltengine.solvers.sensitivities import flow_sensitivities, voltage_sensitivities
from voltengine.solvers.studies import run_load_flow
from voltengine.solvers.timeseries import run_time_series
from voltengine.solvers.unbalanced_lf import run_unbalanced_load_flow

REPO = Path(__file__).resolve().parents[2]
INDUSTRIAL_PATH = REPO / "examples" / "industrial_plant.volt.json"
IEC_RULES_PATH = REPO / "standards" / "packs" / "pack-iec-global" / "rules.yaml"


def _hand_grid(
    *,
    kind: str = "induction",
    vm_pu: float = 1.0,
    pn_mech_mw: float = 1.9,
    cos_phi: float = 0.8,
    loading_percent: float = 100.0,
    line_in_service: bool = True,
    zero_seq: bool = False,
    generators: list[dict] | None = None,
    loads: list[dict] | None = None,
    storages: list[dict] | None = None,
    extra_lines: list[dict] | None = None,
) -> VoltGrid:
    ext = {
        "id": "eg",
        "name": "Grid",
        "bus": "a",
        "vm_pu": vm_pu,
        "s_sc_max_mva": 1000.0,
        "s_sc_min_mva": 800.0,
        "rx_max": 0.1,
        "rx_min": 0.1,
    }
    line = {
        "id": "l1",
        "from_bus": "a",
        "to_bus": "b",
        "length_km": 1.0,
        "r_ohm_per_km": 0.2,
        "x_ohm_per_km": 0.4,
        "c_nf_per_km": 0.0,
        "max_i_ka": 0.5,
        "in_service": line_in_service,
    }
    if zero_seq:
        ext.update({"x0x_max": 1.0, "r0x0_max": 0.1})
        line.update({"r0_ohm_per_km": 0.6, "x0_ohm_per_km": 1.2, "c0_nf_per_km": 0.0})
    motor = {
        "id": "m",
        "name": "m",
        "bus": "b",
        "kind": kind,
        "pn_mech_mw": pn_mech_mw,
        "efficiency_percent": 95.0,
        "cos_phi": cos_phi,
        "loading_percent": loading_percent,
        "xdss_pu": 0.25,
    }
    return VoltGrid.model_validate(
        {
            "id": "hand-h",
            "schema_version": "1.1",
            "sn_mva": 100.0,
            "buses": [{"id": "a", "vn_kv": 10.0}, {"id": "b", "vn_kv": 10.0}],
            "external_grids": [ext],
            "lines": [line, *(extra_lines or [])],
            "motors": [motor],
            "generators": generators or [],
            "loads": loads or [],
            "storages": storages or [],
        }
    )


@pytest.mark.parametrize("kind", ["induction", "synchronous"])
def test_motor_electrical_power_and_conversion(kind):
    g = _hand_grid(kind=kind)
    p, q = g.motors[0].electrical_power()
    assert (p, q) == pytest.approx((2.0, 1.5))

    p0, q0 = g.motors[0].model_copy(update={"loading_percent": 0.0}).electrical_power()
    assert (p0, q0) == (0.0, 0.0)

    p50, q50 = g.motors[0].model_copy(update={"loading_percent": 50.0}).electrical_power()
    assert (p50, q50) == pytest.approx((1.0, 0.75))

    p1, q1 = g.motors[0].model_copy(update={"cos_phi": 1.0}).electrical_power()
    assert (p1, q1) == pytest.approx((2.0, 0.0))

    off = g.model_copy(update={"motors": [g.motors[0].model_copy(update={"in_service": False})]})
    conv = motors_as_loads(off)
    assert conv.motors == []
    assert len(conv.loads) == 1
    assert conv.loads[0].id == "m"
    assert conv.loads[0].in_service is False


@pytest.mark.parametrize("kind", ["induction", "synchronous"])
@pytest.mark.parametrize(
    "vm_pu, expected_vb",
    [(1.0, 0.989885), (0.95, 0.939339), (1.05, 1.040377)],
)
def test_ac_load_flow_both_motor_kinds(kind, vm_pu, expected_vb):
    res = run_load_flow(_hand_grid(kind=kind, vm_pu=vm_pu))
    assert res.converged
    assert res.buses["b"].vm_pu == pytest.approx(expected_vb, abs=1e-6)
    assert res.buses["b"].q_mvar == pytest.approx(1.5, abs=1e-6)


def test_ac_load_flow_synchronous_motor_with_generator_on_same_bus():
    gen = {
        "id": "g",
        "bus": "b",
        "p_mw": 1.0,
        "vm_pu": 1.02,
        "sn_mva": 5.0,
        "xdss_pu": 0.25,
        "cos_phi": 0.9,
    }
    res = run_load_flow(_hand_grid(kind="synchronous", generators=[gen]))
    assert res.converged
    assert res.buses["b"].vm_pu == pytest.approx(1.02, abs=1e-6)


@pytest.mark.parametrize("kind", ["induction", "synchronous"])
def test_dc_load_flow_models_motors(kind):
    res = run_dc_load_flow(_hand_grid(kind=kind))
    assert res["converged"]
    assert res["branch_flows"][0]["flow_mw"] == pytest.approx(2.0, abs=1e-6)
    assert res["bus_angles_deg"]["b"] == pytest.approx(-0.458366, abs=1e-5)
    assert res["bus_injections_mw"]["b"] == pytest.approx(-2.0, abs=1e-6)


def test_dead_motor_bus_is_named_in_all_studies():
    dead = _hand_grid(line_in_service=False)
    expected = "Loads without supply (1): m."
    assert expected in " ".join(run_dc_load_flow(dead)["notes"])
    pytest.importorskip("opendssdirect")
    assert expected in " ".join(run_opendss_load_flow(dead)["messages"])
    pytest.importorskip("pypsa")
    from voltengine.solvers.pypsa_opt import run_der_optimization

    assert expected in " ".join(run_der_optimization(dead, hours=1)["messages"])
    with_gen = _hand_grid(
        line_in_service=False,
        generators=[{"id": "ga", "bus": "a", "p_mw": 1.0, "sn_mva": 5.0, "vm_pu": 1.0}],
    )
    assert expected in " ".join(simulate_transient_stability(with_gen, t_end_s=0.2)["messages"])


def test_opendss_motors_and_collapse():
    pytest.importorskip("opendssdirect")
    for kind in ("induction", "synchronous"):
        res = run_opendss_load_flow(_hand_grid(kind=kind))
        assert res["converged"]
        assert res["bus_voltages"]["b"]["vm_pu"]["A"] == pytest.approx(0.989885, abs=1e-5)

    large = run_opendss_load_flow(_hand_grid(pn_mech_mw=14.25))
    assert large["converged"]
    assert large["bus_voltages"]["b"]["vm_pu"]["A"] == pytest.approx(0.91742, abs=1e-4)

    # 40 MW + j30 Mvar: exact hand voltage 0.707107 pu
    heavy = run_opendss_load_flow(_hand_grid(pn_mech_mw=38.0))
    assert heavy["converged"]
    assert heavy["bus_voltages"]["b"]["vm_pu"]["A"] == pytest.approx(0.707107, abs=5e-4)

    # Above collapse (48 MW + j36 Mvar): must not report converged
    collapsed = run_opendss_load_flow(_hand_grid(pn_mech_mw=45.6))
    assert collapsed["converged"] is False


@pytest.mark.parametrize("kind", ["induction", "synchronous"])
def test_unbalanced_load_flow_models_motors(kind):
    res = run_unbalanced_load_flow(_hand_grid(kind=kind, zero_seq=True))
    assert res["converged"]
    for ph in ("a", "b", "c"):
        assert res["buses"]["b"][f"vm_{ph}_pu"] == pytest.approx(0.989885, abs=1e-5)
    assert res["buses"]["b"]["vuf_percent"] == pytest.approx(0.0, abs=1e-5)


def test_unbalanced_load_flow_refuses_generators_and_includes_storages():
    with_gen = _hand_grid(
        zero_seq=True,
        generators=[{"id": "G", "name": "GenG", "bus": "b", "p_mw": 1.0, "vm_pu": 1.0, "sn_mva": 5.0}],
    )
    gen_res = run_unbalanced_load_flow(with_gen)
    assert gen_res["converged"] is False
    assert any("voltage-controlled generators" in m and "GenG" in m for m in gen_res["messages"])

    with_storage = _hand_grid(
        zero_seq=True,
        storages=[{"id": "st1", "name": "BESS1", "bus": "b", "p_mw": 2.0, "max_e_mwh": 4.0}],
    )
    st_res = run_unbalanced_load_flow(with_storage)
    assert st_res["converged"] is True
    # 4 MW + j1.5 Mvar behind 0.2 + j0.4 ohm at 10 kV
    b = 1.0 - 2.0 * (0.2 * 0.04 + 0.4 * 0.015)
    by_hand = math.sqrt((b + math.sqrt(b**2 - 4.0 * 0.2 * (0.04**2 + 0.015**2))) / 2.0)
    assert st_res["buses"]["b"]["vm_a_pu"] == pytest.approx(by_hand, abs=1e-5)
    assert not any("left out" in m for m in st_res["messages"])


def test_pypsa_and_hosting_capacity_with_motors():
    pytest.importorskip("pypsa")
    from voltengine.solvers.pypsa_opt import hosting_capacity, run_der_optimization

    g = _hand_grid()
    der = run_der_optimization(g, hours=1, load_profile=[1.0], pv_profile=[1.0], wind_profile=[0.0])
    assert der["optimal"]
    assert der["dispatched_mw_by_generator"]["eg"] == pytest.approx(2.0, abs=1e-5)
    assert der["load_mwh"] == pytest.approx(2.0, abs=1e-5)
    assert der["peak_line_loading_percent"] == pytest.approx(23.0940, abs=1e-3)
    assert any("follow the load profile" in m and "m" in m for m in der["messages"])

    hc = hosting_capacity(g, "b", hours=1, load_profile=[1.0], pv_profile=[1.0], wind_profile=[0.0])
    assert hc["hosting_mw"] == pytest.approx(2.0, abs=0.01)
    assert hc["hosting_mw_motors_off"] == pytest.approx(0.0, abs=0.01)
    notes_text = " ".join(hc["notes"])
    assert "with motors running" in notes_text and "with motors out of service" in notes_text
    assert "m" in notes_text


def test_lp_security_study_sheds_motor_load():
    g = _hand_grid(
        extra_lines=[
            {
                "id": "l2",
                "from_bus": "a",
                "to_bus": "b",
                "length_km": 1.0,
                "r_ohm_per_km": 0.2,
                "x_ohm_per_km": 0.4,
                "c_nf_per_km": 0.0,
                "max_i_ka": 0.07,
            }
        ],
        generators=[{"id": "G", "bus": "a", "p_mw": 0.5, "sn_mva": 5.0, "vm_pu": 1.0}],
    )
    res = run_scopf_lp(g)
    assert res["base_opf"]["optimal"] is True
    assert res["dispatch_mw"]["G"] == pytest.approx(0.5, abs=1e-5)
    expected_shed = 2.0 - math.sqrt(3.0) * 10.0 * 0.07
    assert res["load_shed_mw"]["line_l1"]["b"] == pytest.approx(expected_shed, abs=1e-4)
    assert res["secure"] is False


@pytest.mark.parametrize("kind", ["induction", "synchronous"])
def test_stability_starts_in_equilibrium_with_motor(kind):
    g = _hand_grid(
        kind=kind,
        generators=[
            {
                "id": "G",
                "bus": "b",
                "p_mw": 2.0,
                "sn_mva": 5.0,
                "xdss_pu": 0.25,
                "cos_phi": 1.0,
                "vm_pu": 0.993959,
            }
        ],
    )
    classical = simulate_transient_stability(g, t_end_s=2.0)
    assert classical["stable"] is True
    deltas = classical["machines"]["G"]["delta_deg"]
    assert deltas[0] == pytest.approx(5.9527, abs=1e-3)
    assert max(abs(d - 5.9527) for d in deltas) < 1e-3
    msg_text = " ".join(classical["messages"])
    assert "Motors (1) are modelled as constant impedance: m." in msg_text
    assert ("Synchronous motors (1) are not simulated as machines" in msg_text) is (
        kind == "synchronous"
    )

    andes = pytest.importorskip("andes")
    assert andes is not None
    from voltengine.solvers.dynamics_andes import run_andes

    dyn = run_andes(g, tf=2.0)
    assert dyn["converged"] and dyn["stable"]
    a_deltas = dyn["gen_angle_deg"]["G"]
    assert a_deltas[0] == pytest.approx(5.9527, abs=1e-3)
    assert max(abs(d - 5.9527) for d in a_deltas) < 1e-3
    a_text = " ".join(dyn["messages"])
    assert "Motors (1) are modelled as constant impedance: m." in a_text
    assert ("Synchronous motors (1) are not simulated as machines" in a_text) is (
        kind == "synchronous"
    )


def test_reliability_with_motors_only_and_with_loads():
    g1 = _hand_grid()
    r1 = run_reliability(g1)
    assert r1["ens_mwh"] == pytest.approx(1.0)
    assert r1["load_points"]["m"]["lambda_per_year"] == pytest.approx(0.1)
    assert r1["load_points"]["m"]["u_h_per_year"] == pytest.approx(0.5)
    assert r1["saifi"] is None and r1["saidi"] is None and r1["aens_mwh"] is None
    msgs1 = " ".join(r1["messages"])
    assert "SAIFI and SAIDI are not available: the network has motors but no loads with customers." in msgs1
    assert "entered loading all year" in msgs1
    assert "each load counted as one customer" not in msgs1

    g2 = _hand_grid(loads=[{"id": "ld", "bus": "b", "p_mw": 1.0, "customers": 10}])
    r2 = run_reliability(g2)
    assert r2["ens_mwh"] == pytest.approx(1.5)
    assert r2["saifi"] == pytest.approx(0.1)
    assert r2["saidi"] == pytest.approx(0.5)


def test_scaling_timeseries_and_pv_curve_include_motors():
    g = _hand_grid()
    s1 = scale_grid(g, 1.5)
    assert s1.motors[0].loading_percent == pytest.approx(150.0)
    assert s1.motors[0].electrical_power()[0] == pytest.approx(3.0)
    assert g.motors[0].loading_percent == pytest.approx(100.0)

    s2 = scale_grid(g, 1.5, element_ids=["m"])
    assert s2.motors[0].loading_percent == pytest.approx(150.0)

    ts = run_time_series(g, [{"load_scales": {"m": 1.5}}])
    assert ts["all_converged"] is True
    assert ts["max_loading_percent"] > 30.0

    pv = pv_curve(g, step=5.0, max_factor=60.0)
    assert pv["nose_factor"] == pytest.approx(23.6, abs=0.2)


def test_voltage_sensitivity_and_ptdf_with_motors():
    g = _hand_grid()
    vs = voltage_sensitivities(g)
    assert vs["injection_buses"] == ["b"]
    assert vs["dv_dp_pu_per_pu"]["b"]["b"] == pytest.approx(0.20494, abs=1e-4)
    assert vs["dv_dq_pu_per_pu"]["b"]["b"] == pytest.approx(0.40535, abs=1e-4)

    without = g.model_copy(update={"motors": []})
    assert flow_sensitivities(g)["ptdf"] == flow_sensitivities(without)["ptdf"]


def test_industrial_plant_matches_manual_load_equivalent_and_ac():
    plant = VoltGrid.model_validate(json.loads(INDUSTRIAL_PATH.read_text(encoding="utf-8")))
    raw = plant.model_dump(mode="json")
    for m in raw["motors"]:
        p_el = m["pn_mech_mw"] * (m["loading_percent"] / 100.0) / (m["efficiency_percent"] / 100.0)
        q_el = p_el * math.tan(math.acos(m["cos_phi"]))
        raw["loads"].append(
            {
                "id": m["id"],
                "name": m["name"],
                "in_service": m["in_service"],
                "bus": m["bus"],
                "p_mw": p_el,
                "q_mvar": q_el,
                "scaling": 1.0,
                "kind": "motor",
            }
        )
    raw["motors"] = []
    manual = VoltGrid.model_validate(raw)

    # DC
    dc_m = run_dc_load_flow(plant)
    dc_l = run_dc_load_flow(manual)
    assert dc_m["bus_angles_deg"] == pytest.approx(dc_l["bus_angles_deg"], abs=1e-9)
    assert {f["id"]: f["flow_mw"] for f in dc_m["branch_flows"]} == pytest.approx(
        {f["id"]: f["flow_mw"] for f in dc_l["branch_flows"]}, abs=1e-9
    )

    # DC against AC on industrial_plant
    flows = {f["id"]: f["flow_mw"] for f in dc_m["branch_flows"]}
    assert flows["T1"] == pytest.approx(8.4684, abs=1e-3)
    assert flows["T2"] == pytest.approx(7.7216, abs=1e-3)
    ac = run_load_flow(plant)
    for eid, br in (*ac.lines.items(), *ac.transformers.items()):
        assert abs(flows[eid] - br.p_from_mw) <= 0.15

    # OpenDSS
    if pytest.importorskip("opendssdirect", reason="optional"):
        dss_m = run_opendss_load_flow(plant)
        dss_l = run_opendss_load_flow(manual)
        assert dss_m["losses_kw"] == pytest.approx(dss_l["losses_kw"], abs=1e-9)
        for bid in dss_m["bus_voltages"]:
            assert dss_m["bus_voltages"][bid]["vm_pu"] == pytest.approx(
                dss_l["bus_voltages"][bid]["vm_pu"], abs=1e-9
            )

    # PyPSA
    if pytest.importorskip("pypsa", reason="optional"):
        from voltengine.solvers.pypsa_opt import run_der_optimization

        py_m = run_der_optimization(plant, hours=1, load_profile=[1.0], pv_profile=[0.0], wind_profile=[0.0])
        py_l = run_der_optimization(manual, hours=1, load_profile=[1.0], pv_profile=[0.0], wind_profile=[0.0])
        assert py_m["load_mwh"] == pytest.approx(py_l["load_mwh"], abs=1e-9)
        assert py_m["dispatched_mw_by_generator"] == pytest.approx(
            py_l["dispatched_mw_by_generator"], abs=1e-6
        )

    # Reliability ENS
    rel_m = run_reliability(plant)
    rel_l = run_reliability(manual)
    assert rel_m["ens_mwh"] == pytest.approx(rel_l["ens_mwh"], abs=1e-9)

    # Areas
    areas = {"all": [b.id for b in plant.buses]}
    ar_m = area_summary(plant, ac, areas)["all"]
    ar_l = area_summary(manual, ac, areas)["all"]
    assert ar_m["load_mw"] == pytest.approx(16.7100, abs=1e-4)
    assert ar_m["load_mw"] == pytest.approx(ar_l["load_mw"], abs=1e-9)
    assert ar_m["load_mvar"] == pytest.approx(ar_l["load_mvar"], abs=1e-9)


def test_dashboard_trigger_dict_grid_lv_drop_and_harmonics():
    pack = load_pack("pack-iec-global")
    rules = yaml.safe_load(IEC_RULES_PATH.read_text(encoding="utf-8"))

    # Dashboard 50 kW trigger with 60 kW motor and no Load (63.16 kW at 95% efficiency)
    g60 = VoltGrid.model_validate(
        {
            "id": "dash-m",
            "schema_version": "1.1",
            "buses": [{"id": "hv", "vn_kv": 11.0}, {"id": "b", "vn_kv": 0.4}],
            "external_grids": [{"id": "eg", "bus": "hv"}],
            "transformers": [
                {
                    "id": "t",
                    "hv_bus": "hv",
                    "lv_bus": "b",
                    "sn_mva": 0.08,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_percent": 4.0,
                    "vkr_percent": 1.0,
                }
            ],
            "motors": [{"id": "m", "bus": "b", "pn_mech_mw": 0.06}],
        }
    )
    board = build_dashboard(g60, pack, run_sc=False)
    trig = next(c for c in board["checks"] if c["id"] == "trigger.substation_sizing_reserve")
    assert trig["status"] == "warning" and "63.1579 kW" in trig["detail"]
    # Dict grid test: missing defaults use 100% loading and 95% efficiency; loading_percent=0 gives 0 kW
    lf60 = run_load_flow(g60, rules=rules)
    dict_grid = g60.model_dump(mode="json")
    dict_grid["motors"] = [{"id": "m", "bus": "b", "pn_mech_mw": 0.06}]
    board_dict = build_dashboard(dict_grid, pack, lf=lf60, run_sc=False)
    trig_dict = next(c for c in board_dict["checks"] if c["id"] == "trigger.substation_sizing_reserve")
    assert trig_dict["status"] == "warning" and "63.1579 kW" in trig_dict["detail"]
    dict_zero = {**dict_grid, "motors": [{"id": "m", "bus": "b", "pn_mech_mw": 0.06, "loading_percent": 0.0}]}
    board_zero = build_dashboard(dict_zero, pack, lf=lf60, run_sc=False)
    trig_zero = next(c for c in board_zero["checks"] if c["id"] == "trigger.substation_sizing_reserve")
    assert trig_zero["status"] == "pass" and "0 kW" in trig_zero["detail"]

    # LV voltage drop violation names the motor id
    lv_grid = VoltGrid.model_validate(
        {
            "id": "lv-drop",
            "schema_version": "1.1",
            "buses": [
                {"id": "hv", "vn_kv": 11.0},
                {"id": "lv", "vn_kv": 0.4},
                {"id": "end", "vn_kv": 0.4},
            ],
            "external_grids": [{"id": "eg", "bus": "hv"}],
            "transformers": [
                {
                    "id": "t",
                    "hv_bus": "hv",
                    "lv_bus": "lv",
                    "sn_mva": 0.63,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.4,
                    "vk_percent": 4.0,
                    "vkr_percent": 1.0,
                }
            ],
            "lines": [
                {
                    "id": "cbl",
                    "from_bus": "lv",
                    "to_bus": "end",
                    "length_km": 0.5,
                    "r_ohm_per_km": 0.2,
                    "x_ohm_per_km": 0.1,
                    "max_i_ka": 0.5,
                }
            ],
            "motors": [{"id": "m_lv", "bus": "end", "pn_mech_mw": 0.12}],
        }
    )
    lf = run_load_flow(lv_grid, rules=rules)
    assert any(
        v.rule == "load_flow.voltage_drop_percent" and v.element == "m_lv" for v in lf.violations
    )

    # Harmonics messages in both functions
    h = _hand_grid()
    hs = harmonic_scan(h, {"b": {5: 10.0}})
    hf = harmonic_frequency_scan(h, {"b": {5: 10.0}})
    expected_harm = (
        "Motors count as their locked-rotor or subtransient reactance times the harmonic order: m. "
        "A motor fed by a frequency converter does not act like this: take it out of service in this study. "
        "With motors switched off the distortion can be higher."
    )
    assert expected_harm in hs["messages"]
    assert expected_harm in hf["messages"]
