"""Stage-0 engine tests (built on examples/factory_substation.volt.json)."""

from __future__ import annotations

import json
import math
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import (
    BranchResult,
    Bus,
    BusResult,
    Generator,
    Switch,
    Transformer2W,
    Transformer3W,
    VoltGrid,
    json_schema,
)
from voltengine.checks.explainer import explain_grid
from voltengine.checks.model_check import check_model
from voltengine.checks.rules import evaluate_load_flow, evaluate_short_circuit
from voltengine.mcp_server import handle_breaker_duty
from voltengine.reporting.compliance import _build_short_circuit_rows
from voltengine.reporting.dashboard import build_dashboard
from voltengine.reporting.duty import breaker_duty_table
from voltengine.reporting.results_export import results_to_rows
from voltengine.packs.loader import load_pack
from voltengine.solvers.opf import run_opf
from voltengine.solvers.pandapower_bridge import to_pandapower
from voltengine.solvers.studies import _missing_zero_sequence, run_load_flow, run_short_circuit

REPO_ROOT = Path(__file__).resolve().parents[2]
FACTORY_PATH = REPO_ROOT / "examples" / "factory_substation.volt.json"
SCHEMA_PATH = REPO_ROOT / "standards" / "schemas" / "voltgrid.v1.schema.json"
_FACTORY_DICT = json.loads(FACTORY_PATH.read_text(encoding="utf-8"))


def _factory_dict() -> dict:
    return deepcopy(_FACTORY_DICT)


def _factory_grid() -> VoltGrid:
    return VoltGrid.model_validate(_factory_dict())


# --------------------------------------------------------------------------- 1. IEC 60909 generators


def test_iec_sc_rejects_in_service_gen_missing_xdss_or_cos_phi():
    grid = _factory_grid()
    grid.generators.append(
        Generator(id="gen-1", bus="bus-04kv", p_mw=0.1, sn_mva=0.5)
    )
    res = run_short_circuit(grid, fault="3ph")
    assert res.converged is False
    assert len(res.messages) == 1
    msg = res.messages[0]
    assert "gen-1" in msg
    assert "subtransient reactance X''d" in msg
    assert "rated power factor" in msg
    assert "xdss_pu" not in msg and "cos_phi" not in msg

    grid2 = _factory_grid()
    grid2.generators.append(
        Generator(id="gen-2", bus="bus-04kv", p_mw=0.1, sn_mva=0.5, xdss_pu=0.15)
    )
    res2 = run_short_circuit(grid2, fault="3ph")
    assert res2.converged is False
    assert "gen-2" in res2.messages[0]
    assert "rated power factor" in res2.messages[0]
    assert "subtransient" not in res2.messages[0]


def test_iec_gen_defaults_vn_kv_and_rdss_ohm_in_bridge_and_keeps_explicit_zero():
    # LV generator (vn_kv <= 1.0 -> k=0.15), HV small (<100 MVA -> k=0.07), HV large (>=100 MVA -> k=0.05)
    grid = _factory_grid()
    grid.buses.append(Bus(id="bus-132kv", vn_kv=132.0))
    grid.transformers.append(
        Transformer2W(
            id="tr-hv",
            hv_bus="bus-132kv",
            lv_bus="bus-11kv",
            sn_mva=50.0,
            vn_hv_kv=132.0,
            vn_lv_kv=11.0,
            vk_percent=10.0,
            vkr_percent=0.5,
            vk0_percent=10.0,
            vkr0_percent=0.5,
        )
    )
    grid.generators.extend(
        [
            Generator(id="gen-lv", bus="bus-04kv", p_mw=0.1, sn_mva=0.5, xdss_pu=0.15, cos_phi=0.85),
            Generator(id="gen-hv-sm", bus="bus-11kv", p_mw=2.0, sn_mva=10.0, xdss_pu=0.18, cos_phi=0.85),
            Generator(id="gen-hv-lg", bus="bus-132kv", p_mw=50.0, sn_mva=120.0, xdss_pu=0.20, cos_phi=0.90),
            Generator(id="gen-zero", bus="bus-04kv", p_mw=0.1, sn_mva=0.5, xdss_pu=0.15, cos_phi=0.85, rdss_ohm=0.0),
        ]
    )

    net, ids = to_pandapower(grid)
    assert net.gen.at[ids.pp_ref("gen-lv"), "vn_kv"] == pytest.approx(0.4)
    assert net.gen.at[ids.pp_ref("gen-lv"), "rdss_ohm"] == pytest.approx(0.15 * (0.15 * 0.4**2 / 0.5))
    assert net.gen.at[ids.pp_ref("gen-hv-sm"), "vn_kv"] == pytest.approx(11.0)
    assert net.gen.at[ids.pp_ref("gen-hv-sm"), "rdss_ohm"] == pytest.approx(0.07 * (0.18 * 11.0**2 / 10.0))
    assert net.gen.at[ids.pp_ref("gen-hv-lg"), "vn_kv"] == pytest.approx(132.0)
    assert net.gen.at[ids.pp_ref("gen-hv-lg"), "rdss_ohm"] == pytest.approx(0.05 * (0.20 * 132.0**2 / 120.0))
    assert net.gen.at[ids.pp_ref("gen-zero"), "rdss_ohm"] == 0.0

    # Without xdss_pu, rdss_ohm must NOT be defaulted
    grid_no_x = _factory_grid()
    grid_no_x.generators.append(Generator(id="gen-nox", bus="bus-04kv", p_mw=0.1, sn_mva=0.5))
    net_nx, ids_nx = to_pandapower(grid_no_x)
    assert "rdss_ohm" not in net_nx.gen.columns or math.isnan(net_nx.gen.at[ids_nx.pp_ref("gen-nox"), "rdss_ohm"])

    # Short-circuit run reports the generators that used default R, excluding gen-zero
    sc_res = run_short_circuit(grid, fault="3ph")
    assert sc_res.converged, sc_res.messages
    joined = " ".join(sc_res.messages)
    assert "gen-lv" in joined
    assert "gen-hv-sm" in joined
    assert "gen-hv-lg" in joined
    assert "gen-zero" not in joined

    # Explicit rdss_ohm=0.0 only -> no default-R message
    grid_z = _factory_grid()
    grid_z.generators.append(
        Generator(id="gen-z", bus="bus-04kv", p_mw=0.1, sn_mva=0.5, xdss_pu=0.15, cos_phi=0.85, rdss_ohm=0.0)
    )
    sc_z = run_short_circuit(grid_z, fault="3ph")
    assert sc_z.converged, sc_z.messages
    assert not any("gen-z" in m for m in sc_z.messages)


def test_out_of_service_gen_missing_sc_data_does_not_block_or_break():
    for fault in ("3ph", "1ph", "2ph"):
        grid = _factory_grid()
        grid.generators.append(
            Generator(id="gen-oos", bus="bus-04kv", p_mw=0.1, sn_mva=0.5, in_service=False)
        )
        res = run_short_circuit(grid, fault=fault)
        assert res.converged, (fault, res.messages)

        grid_mix = _factory_grid()
        grid_mix.generators.extend(
            [
                Generator(id="gen-oos", bus="bus-04kv", p_mw=0.1, sn_mva=0.5, in_service=False),
                Generator(
                    id="gen-in",
                    bus="bus-04kv",
                    p_mw=0.1,
                    sn_mva=0.5,
                    xdss_pu=0.15,
                    cos_phi=0.85,
                    rdss_ohm=0.01,
                    in_service=True,
                ),
            ]
        )
        res_mix = run_short_circuit(grid_mix, fault=fault)
        assert res_mix.converged, (fault, res_mix.messages)


def test_load_flow_unaffected_by_gen_sc_defaults():
    grid_plain = _factory_grid()
    grid_plain.generators.append(
        Generator(id="gen-1", bus="bus-04kv", p_mw=0.1, sn_mva=0.5)
    )
    grid_sc = _factory_grid()
    grid_sc.generators.append(
        Generator(
            id="gen-1",
            bus="bus-04kv",
            p_mw=0.1,
            sn_mva=0.5,
            xdss_pu=0.15,
            cos_phi=0.85,
        )
    )
    lf_plain = run_load_flow(grid_plain)
    lf_sc = run_load_flow(grid_sc)
    assert lf_plain.converged and lf_sc.converged
    for bus_id in lf_plain.buses:
        assert lf_plain.buses[bus_id].vm_pu == pytest.approx(lf_sc.buses[bus_id].vm_pu, abs=1e-12)
        assert lf_plain.buses[bus_id].va_degree == pytest.approx(lf_sc.buses[bus_id].va_degree, abs=1e-12)


# --------------------------------------------------------------------------- 2. Missing peak current


def test_1ph_missing_ip_ka_stored_as_none_and_reported():
    grid = _factory_grid()
    res = run_short_circuit(grid, fault="1ph")
    assert res.converged, res.messages
    for bus_id, sc_bus in res.short_circuit.items():
        assert math.isfinite(sc_bus.ikss_ka)
        assert sc_bus.ip_ka is None, bus_id
        assert sc_bus.ith_ka is None, bus_id
        assert sc_bus.skss_mw is None, bus_id

    assert (
        "Breaker making duty was not checked: peak current is not calculated for 1ph faults."
        in res.messages
    )

    # Without any CB having rated_making_ka on an in-service bus, no such message is added
    grid_no_making = _factory_grid()
    for sw in grid_no_making.switches:
        sw.rated_making_ka = None
    res_no_making = run_short_circuit(grid_no_making, fault="1ph")
    assert res_no_making.converged
    assert not any("making duty" in m.lower() for m in res_no_making.messages)


def test_breaker_duty_table_and_consumers_handle_missing_ip():
    grid = _factory_grid()
    res_1ph = run_short_circuit(grid, fault="1ph")
    rows = breaker_duty_table(grid, res_1ph)
    by_id = {r["switch_id"]: r for r in rows}

    # factory has rated_making_ka on both CBs and breaking duty is ok -> making-not-checked
    assert by_id["cb-tr1-lv"]["ip_ka"] is None
    assert by_id["cb-tr1-lv"]["making_utilization_percent"] is None
    assert by_id["cb-tr1-lv"]["status"] == "making-not-checked"
    assert by_id["cb-mcc"]["status"] == "making-not-checked"

    # Breaking critical/warning must still win over making-not-checked
    grid_crit = _factory_grid()
    cb_lv = next(s for s in grid_crit.switches if s.id == "cb-tr1-lv")
    cb_lv.rated_breaking_ka = res_1ph.short_circuit["bus-04kv"].ikss_ka - 0.1
    cb_mcc = next(s for s in grid_crit.switches if s.id == "cb-mcc")
    cb_mcc.rated_breaking_ka = res_1ph.short_circuit["bus-04kv"].ikss_ka * 1.05
    rows_cw = {r["switch_id"]: r for r in breaker_duty_table(grid_crit, res_1ph, margin_percent=10.0)}
    assert rows_cw["cb-tr1-lv"]["status"] == "critical"
    assert rows_cw["cb-mcc"]["status"] == "warning"

    # NaN ip_ka passed directly into breaker_duty_table must also yield None and making-not-checked
    res_nan = deepcopy(res_1ph)
    res_nan.short_circuit["bus-04kv"].ip_ka = float("nan")
    rows_nan = {r["switch_id"]: r for r in breaker_duty_table(grid, res_nan)}
    assert rows_nan["cb-tr1-lv"]["ip_ka"] is None
    assert rows_nan["cb-tr1-lv"]["making_utilization_percent"] is None
    assert rows_nan["cb-tr1-lv"]["status"] == "making-not-checked"

    # evaluate_short_circuit safe with None and NaN ip_ka
    assert evaluate_short_circuit(grid, res_1ph, {"short_circuit": {"require_peak_making_check": True}}) == []
    assert evaluate_short_circuit(grid, res_nan, {"short_circuit": {"require_peak_making_check": True}}) == []

    # Reporting / API / MCP consumers
    comp_rows = _build_short_circuit_rows(grid, res_nan)
    assert all(r["ip_ka"] is None for r in comp_rows)
    xlsx_rows = results_to_rows({"short_circuit": res_nan})["buses_SC"]
    assert all(r["ip_ka"] is None for r in xlsx_rows)

    client = TestClient(app)
    api_resp = client.post("/report/duty", json={"grid": _factory_dict(), "fault": "1ph"})
    assert api_resp.status_code == 200, api_resp.text
    api_by_id = {r["switch_id"]: r for r in api_resp.json()["rows"]}
    assert api_by_id["cb-tr1-lv"]["status"] == "making-not-checked"
    assert api_by_id["cb-tr1-lv"]["ip_ka"] is None

    mcp_resp = handle_breaker_duty({"grid": _factory_dict(), "fault": "1ph"})
    mcp_by_id = {r["switch_id"]: r for r in mcp_resp["rows"]}
    assert mcp_by_id["cb-tr1-lv"]["status"] == "making-not-checked"
    assert mcp_by_id["cb-tr1-lv"]["ip_ka"] is None


# --------------------------------------------------------------------------- 3. Vector group vs shift_degree


def test_transformer2w_derives_shift_degree_without_mutating_or_changing_schema():
    base_kw = dict(
        id="tr-x",
        hv_bus="bus-11kv",
        lv_bus="bus-04kv",
        sn_mva=1.0,
        vn_hv_kv=11.0,
        vn_lv_kv=0.4,
        vk_percent=5.0,
        vkr_percent=1.0,
    )
    assert Transformer2W(**base_kw, vector_group="Dyn1").shift_degree == 30.0
    assert Transformer2W(**base_kw, vector_group="YNd5").shift_degree == 150.0
    assert Transformer2W(**base_kw, vector_group="Yyn0").shift_degree == 0.0
    assert Transformer2W(**base_kw).shift_degree == 330.0
    assert Transformer2W(**base_kw, vector_group="Dyn").shift_degree == 330.0
    assert Transformer2W(**base_kw, vector_group="Dyn12").shift_degree == 330.0
    # Explicit shift_degree is never overridden
    assert Transformer2W(**base_kw, vector_group="Dyn1", shift_degree=330.0).shift_degree == 330.0

    payload = {**base_kw, "vector_group": "Dyn1"}
    payload_copy = deepcopy(payload)
    tr = Transformer2W.model_validate(payload)
    assert tr.shift_degree == 30.0
    assert payload == payload_copy  # caller dict not mutated

    # JSON schema must remain identical to standards/schemas/voltgrid.v1.schema.json
    expected_schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert json_schema() == expected_schema


def test_check_model_transformer_vector_group_warning():
    grid = _factory_grid()
    assert check_model(grid) == []

    # -30 deg agrees with Dyn11 (330 deg) modulo 360
    grid.transformers[0].shift_degree = -30.0
    assert [v for v in check_model(grid) if v.rule == "model_check.transformer_vector_group"] == []

    # Disagreement > 0.5 deg -> warning
    grid.transformers[0].shift_degree = 0.0  # vector_group is Dyn11 -> expected 330
    found = [v for v in check_model(grid) if v.rule == "model_check.transformer_vector_group"]
    assert len(found) == 1
    v = found[0]
    assert v.element == "tr-1"
    assert v.severity == "warning"
    assert v.value == 0.0
    assert v.limit == 330.0
    assert "load flow" in v.message.lower()
    assert "earth-fault" in v.message.lower()


# --------------------------------------------------------------------------- 4. Generator reactive limits


def test_generator_q_limits_reported_without_enforcing_or_changing_voltages():
    base = _factory_grid()
    base.generators.append(
        Generator(id="gen-q", bus="bus-04kv", p_mw=0.1, vm_pu=1.02, sn_mva=1.0)
    )
    lf_nolim = run_load_flow(base, enforce_q_lims=False)
    assert lf_nolim.converged

    # Over max_q_mvar
    grid_max = deepcopy(base)
    grid_max.generators[0].max_q_mvar = 0.01
    grid_max.generators[0].min_q_mvar = -1.0
    lf_no_rules = run_load_flow(grid_max, rules=None, enforce_q_lims=False)
    assert lf_no_rules.converged
    q_viols = [v for v in lf_no_rules.violations if v.rule == "load_flow.generator_q_limit"]
    assert len(q_viols) == 1
    assert q_viols[0].element == "gen-q"
    assert q_viols[0].severity == "warning"
    assert q_viols[0].limit == pytest.approx(0.01)
    assert q_viols[0].value > 0.01
    assert "voltage" in q_viols[0].message.lower()

    # Voltages must not change
    for bus_id in lf_nolim.buses:
        assert lf_no_rules.buses[bus_id].vm_pu == pytest.approx(lf_nolim.buses[bus_id].vm_pu, abs=1e-12)

    # Also appended after evaluate_load_flow when rules are passed
    lf_with_rules = run_load_flow(
        grid_max,
        rules={"load_flow": {"bus_voltage_pu": {"normal_min": 1.05, "normal_max": 1.10}}},
        enforce_q_lims=False,
    )
    assert any(v.rule == "load_flow.bus_voltage_pu" for v in lf_with_rules.violations)
    assert lf_with_rules.violations[-1].rule == "load_flow.generator_q_limit"

    # Under min_q_mvar
    grid_min = deepcopy(base)
    grid_min.generators[0].vm_pu = 0.96
    grid_min.generators[0].min_q_mvar = 0.0
    grid_min.generators[0].max_q_mvar = 1.0
    lf_min = run_load_flow(grid_min, enforce_q_lims=False)
    q_min_viols = [v for v in lf_min.violations if v.rule == "load_flow.generator_q_limit"]
    assert len(q_min_viols) == 1
    assert q_min_viols[0].limit == pytest.approx(0.0)
    assert q_min_viols[0].value < 0.0

    # enforce_q_lims=True does not emit the un-enforced warning
    lf_enforced = run_load_flow(grid_max, enforce_q_lims=True)
    assert not any(v.rule == "load_flow.generator_q_limit" for v in lf_enforced.violations)


def test_new_load_flow_warnings_reach_the_explainer_and_dashboard():
    grid = _factory_grid()
    grid.generators.append(
        Generator(id="gen-q", bus="bus-04kv", p_mw=0.1, vm_pu=1.05, sn_mva=1.0, min_q_mvar=-0.01, max_q_mvar=0.01)
    )
    next(s for s in grid.switches if s.id == "cb-tr1-lv").rated_current_a = 100.0
    pack = load_pack("pack-iec-global", REPO_ROOT / "standards")
    rules = pack.rules
    lf = run_load_flow(grid, rules=rules)
    for lang in ("en", "bn"):
        found = {(e["kind"], e["element"]) for e in explain_grid(grid, lf=lf, rules=rules, lang=lang)["explanations"]}
        assert {("generator_q_limit", "gen-q"), ("breaker_overload", "cb-tr1-lv")} <= found
    checks = {c["id"]: c for c in build_dashboard(grid, pack, lf=lf, run_sc=False)["checks"]}
    assert checks["load_flow.breaker_loading"]["status"] == "fail"
    assert checks["load_flow.generator_q_limit"]["status"] == "warning"


# --------------------------------------------------------------------------- 5. Breaker overload


def test_breaker_overload_uses_switch_bus_side_power_and_skips_3w_couplers_zero_v():
    grid = _factory_grid()
    # cb-tr1-lv is on bus-04kv (LV side ~840 A, whereas BranchResult.i_ka is HV side ~38 A).
    # Setting rated_current_a=500 must trigger even though BranchResult.i_ka * 1000 < 500!
    cb_lv = next(s for s in grid.switches if s.id == "cb-tr1-lv")
    cb_lv.rated_current_a = 500.0
    lf = run_load_flow(grid, rules={})
    assert lf.converged
    overloads = [v for v in lf.violations if v.rule == "load_flow.breaker_loading_percent"]
    assert [v.element for v in overloads] == ["cb-tr1-lv"]
    v = overloads[0]
    assert v.severity == "critical"
    assert v.limit == 100.0
    assert v.value > 100.0
    assert "500" in v.message

    # Open switch or non-CB must not trigger
    grid_open = deepcopy(grid)
    next(s for s in grid_open.switches if s.id == "cb-tr1-lv").closed = False
    lf_open = evaluate_load_flow(grid_open, lf, {})
    assert not any(x.rule == "load_flow.breaker_loading_percent" for x in lf_open)

    # Line switch on lower-current end vs higher-current end (BranchResult.i_ka = max of both ends)
    synth = VoltGrid(
        id="line-ends",
        buses=[Bus(id="b1", vn_kv=11.0), Bus(id="b2", vn_kv=11.0)],
        lines=[
            {
                "id": "ln1",
                "from_bus": "b1",
                "to_bus": "b2",
                "length_km": 1.0,
                "r_ohm_per_km": 0.1,
                "x_ohm_per_km": 0.1,
                "max_i_ka": 1.0,
            }
        ],
        switches=[
            Switch(id="cb-b1", kind="CB", bus="b1", element_type="line", element="ln1", rated_current_a=500.0),
            Switch(id="cb-b2", kind="CB", bus="b2", element_type="line", element="ln1", rated_current_a=500.0),
        ],
    )
    # Construct results where b1 is 600 A (11.43 MVA) and b2 is 400 A (7.62 MVA), i_ka=0.6
    res = type(
        "Res",
        (),
        {
            "buses": {"b1": BusResult(vm_pu=1.0, va_degree=0.0), "b2": BusResult(vm_pu=1.0, va_degree=0.0)},
            "lines": {
                "ln1": BranchResult(
                    loading_percent=60.0,
                    i_ka=0.6,
                    p_from_mw=11.4315,
                    q_from_mvar=0.0,
                    p_to_mw=7.6210,
                    q_to_mvar=0.0,
                )
            },
            "transformers": {},
        },
    )()
    found = [x for x in evaluate_load_flow(synth, res, {}) if x.rule == "load_flow.breaker_loading_percent"]
    assert [x.element for x in found] == ["cb-b1"]

    # Zero voltage guard, bus coupler, and 3W transformer switches must not crash
    synth.buses.append(Bus(id="b3", vn_kv=0.4))
    synth.transformers3w.append(
        Transformer3W(
            id="t3",
            hv_bus="b1",
            mv_bus="b2",
            lv_bus="b3",
            sn_hv_mva=1.0,
            sn_mv_mva=1.0,
            sn_lv_mva=1.0,
            vn_hv_kv=11.0,
            vn_mv_kv=11.0,
            vn_lv_kv=0.4,
            vk_hv_percent=5.0,
            vk_mv_percent=5.0,
            vk_lv_percent=5.0,
            vkr_hv_percent=0.5,
            vkr_mv_percent=0.5,
            vkr_lv_percent=0.5,
        )
    )
    synth.switches.extend(
        [
            Switch(id="cb-coupler", kind="CB", bus="b1", element_type="bus", element="b2", rated_current_a=10.0),
            Switch(id="cb-3w", kind="CB", bus="b1", element_type="transformer3w", element="t3", rated_current_a=10.0),
        ]
    )
    res.buses["b1"] = BusResult(vm_pu=0.0, va_degree=0.0)
    assert evaluate_load_flow(synth, res, {}) == []


# --------------------------------------------------------------------------- 6. _missing_zero_sequence


def test_missing_zero_sequence_includes_transformers3w():
    grid = _factory_grid()
    grid.buses.append(Bus(id="bus-mv", vn_kv=3.3))
    grid.transformers3w.append(
        Transformer3W(
            id="tr3-1",
            hv_bus="bus-11kv",
            mv_bus="bus-mv",
            lv_bus="bus-04kv",
            sn_hv_mva=2.0,
            sn_mv_mva=1.0,
            sn_lv_mva=1.0,
            vn_hv_kv=11.0,
            vn_mv_kv=3.3,
            vn_lv_kv=0.4,
            vk_hv_percent=6.0,
            vk_mv_percent=6.0,
            vk_lv_percent=6.0,
            vkr_hv_percent=0.5,
            vkr_mv_percent=0.5,
            vkr_lv_percent=0.5,
        )
    )
    missing = _missing_zero_sequence(grid)
    assert len(missing) == 1
    for field in (
        "vk0_hv_percent",
        "vk0_mv_percent",
        "vk0_lv_percent",
        "vkr0_hv_percent",
        "vkr0_mv_percent",
        "vkr0_lv_percent",
    ):
        assert field in missing[0]

    sc = run_short_circuit(grid, fault="1ph")
    assert sc.converged is False
    assert any("tr3-1" in m for m in sc.messages)


# --------------------------------------------------------------------------- 7. OpenDSS tap_neutral & OPF message


def test_opendss_uses_tap_pos_minus_tap_neutral():
    pytest.importorskip("opendssdirect")
    from voltengine.solvers.opendss_lf import run_opendss_load_flow

    grid_a = _factory_grid()
    grid_a.transformers[0].tap_pos = 2
    grid_a.transformers[0].tap_neutral = 0
    grid_a.transformers[0].tap_max = 4

    grid_b = _factory_grid()
    grid_b.transformers[0].tap_pos = 3
    grid_b.transformers[0].tap_neutral = 1
    grid_b.transformers[0].tap_max = 4

    res_a = run_opendss_load_flow(grid_a)
    res_b = run_opendss_load_flow(grid_b)
    assert res_a["converged"] and res_b["converged"]
    for ph in ("A", "B", "C"):
        assert res_a["bus_voltages"]["bus-04kv"]["vm_pu"][ph] == pytest.approx(
            res_b["bus_voltages"]["bus-04kv"]["vm_pu"][ph], abs=1e-9
        )


def test_opf_reports_ignored_tap_changers_and_phase_shift():
    grid = _factory_grid()
    grid.transformers[0].tap_pos = 1
    grid.transformers[0].tap_step_percent = 2.5
    res = run_opf(grid)
    assert res["converged"] and res["optimal"]
    assert any(
        "tap" in m.lower() and "phase shift" in m.lower() and "final load flow" in m.lower()
        for m in res["messages"]
    )

    # A tap changer in its neutral position has nothing to ignore, so no message
    grid_flat = _factory_grid()
    grid_flat.transformers[0].tap_pos = grid_flat.transformers[0].tap_neutral
    grid_flat.transformers[0].tap_step_percent = 2.5
    res_flat = run_opf(grid_flat)
    assert res_flat["converged"] and res_flat["optimal"]
    assert not any("tap" in m.lower() for m in res_flat["messages"])
