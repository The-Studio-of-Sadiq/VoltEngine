"""Tests for VoltGrid v1.1 schema compatibility, models, and validators."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from voltengine.cgm.models import (
    Battery,
    BranchResult,
    Bus,
    BusResult3Ph,
    Charger,
    DcBus,
    DcBusResult,
    DcLine,
    DcLoad,
    DcResults,
    DutyStep,
    EarthingGrid,
    EarthingGridResult,
    EarthingResults,
    ExternalGrid,
    Generator,
    Line,
    Load,
    LoadPointReliabilityResult,
    Motor,
    ReliabilityData,
    ReliabilityResults,
    StudyResults,
    Switch,
    Transformer2W,
    Transformer3W,
    VoltGrid,
    json_schema,
)
from voltengine.solvers.studies import run_load_flow, run_short_circuit

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "standards" / "schemas" / "voltgrid.v1.schema.json"


def _minimal_v11_grid() -> VoltGrid:
    return VoltGrid(
        id="v11-full",
        name="VoltGrid v1.1 Test",
        buses=[
            Bus(id="b_hv", vn_kv=110.0),
            Bus(id="b_mv", vn_kv=20.0),
            Bus(id="b_lv", vn_kv=0.4),
        ],
        external_grids=[
            ExternalGrid(
                id="eg1",
                bus="b_hv",
                s_sc_max_mva=1000.0,
                rx_max=0.1,
                x0x_max=1.0,
                r0x0_max=0.1,
            )
        ],
        lines=[
            Line(
                id="ln1",
                from_bus="b_mv",
                to_bus="b_lv",
                length_km=0.5,
                r_ohm_per_km=0.1,
                x_ohm_per_km=0.08,
                max_i_ka=0.5,
                reliability=ReliabilityData(
                    failure_rate_per_km_year=0.12,
                    repair_time_h=4.0,
                    switching_time_h=0.5,
                ),
            )
        ],
        transformers3w=[
            Transformer3W(
                id="t3w1",
                hv_bus="b_hv",
                mv_bus="b_mv",
                lv_bus="b_lv",
                sn_hv_mva=40.0,
                sn_mv_mva=25.0,
                sn_lv_mva=15.0,
                vn_hv_kv=110.0,
                vn_mv_kv=20.0,
                vn_lv_kv=0.4,
                vk_hv_percent=10.0,
                vk_mv_percent=8.0,
                vk_lv_percent=12.0,
                vkr_hv_percent=0.4,
                vkr_mv_percent=0.4,
                vkr_lv_percent=0.5,
                vk0_hv_percent=9.0,
                vk0_mv_percent=7.5,
                vk0_lv_percent=11.0,
                vkr0_hv_percent=0.35,
                vkr0_mv_percent=0.35,
                vkr0_lv_percent=0.45,
                vector_group="YNyn0d5",
            )
        ],
        generators=[
            Generator(
                id="g1",
                bus="b_mv",
                p_mw=5.0,
                sn_mva=10.0,
                xdss_pu=0.14,
                xdp_pu=0.22,
                xd_pu=1.8,
                x2_pu=0.16,
                r2_pu=0.01,
                x0_pu=0.08,
                r0_pu=0.005,
                neutral_earthing="impedance",
                earthing_r_ohm=0.5,
                earthing_x_ohm=1.5,
                h_s=4.5,
                d_pu=2.0,
                t_dp0_s=5.0,
                t_dpp0_s=0.04,
            )
        ],
        motors=[
            Motor(
                id="m_ind",
                bus="b_lv",
                kind="induction",
                pn_mech_mw=0.5,
                cos_phi=0.88,
                efficiency_percent=94.0,
                lrc_pu=6.5,
                rx=0.15,
                poles=4,
            ),
            Motor(
                id="m_sync",
                bus="b_mv",
                kind="synchronous",
                pn_mech_mw=2.0,
                xdss_pu=0.15,
                xdp_pu=0.25,
                xd_pu=1.6,
                hp_override=2500.0,
            ),
        ],
        loads=[
            Load(
                id="ld_unbal",
                bus="b_lv",
                p_mw=0.6,
                q_mvar=0.3,
                phases="abc",
                connection="wye",
                p_a_mw=0.3,
                p_b_mw=0.2,
                p_c_mw=0.1,
                q_a_mvar=0.15,
                q_b_mvar=0.1,
                q_c_mvar=0.05,
                customers=42,
            )
        ],
        switches=[
            Switch(
                id="sw_t3_mv",
                bus="b_mv",
                element_type="transformer3w",
                element="t3w1",
                closed=True,
            )
        ],
        dc_buses=[
            DcBus(id="dcb_main", vn_v=125.0),
            DcBus(id="dcb_sub", vn_v=125.0),
        ],
        batteries=[
            Battery(
                id="bat1",
                dc_bus="dcb_main",
                chemistry="lead_acid_vla",
                cells=60,
                capacity_ah=400.0,
                v_cell_float=2.25,
                v_cell_end=1.75,
                internal_r_mohm=0.8,
            )
        ],
        chargers=[
            Charger(
                id="chg1",
                ac_bus="b_lv",
                dc_bus="dcb_main",
                rated_a=100.0,
                efficiency_percent=92.0,
                current_limit_percent=110.0,
            )
        ],
        dc_loads=[
            DcLoad(
                id="dcl1",
                dc_bus="dcb_sub",
                kind="continuous",
                duty_cycle=[
                    DutyStep(start_min=0.0, duration_min=60.0, current_a=25.0),
                    DutyStep(start_min=0.0, duration_min=1.0, power_w=5000.0),
                ],
            )
        ],
        dc_lines=[
            DcLine(
                id="dcln1",
                from_dc_bus="dcb_main",
                to_dc_bus="dcb_sub",
                length_m=35.0,
                r_ohm_per_km=0.5,
                max_i_a=150.0,
            )
        ],
        earthing_grids=[
            EarthingGrid(
                id="eg_sub",
                bus="b_hv",
                length_m=70.0,
                width_m=70.0,
                spacing_m=7.0,
                burial_depth_m=0.5,
                conductor_mm2=120.0,
                conductor_material="copper_annealed",
                rods=20,
                rod_length_m=3.0,
                soil_resistivity_ohm_m=100.0,
                surface_layer_ohm_m=2500.0,
                surface_layer_m=0.1,
                fault_duration_s=0.5,
                body_weight_kg=70,
                split_factor=0.6,
            )
        ],
        results={
            "load_flow": StudyResults(
                study="load_flow",
                converged=True,
                solver="pandapower",
                solver_version="3.5.6",
                transformers={"t3w1": BranchResult(loading_percent=12.0, i_ka=0.1, p_from_mw=1.0, q_from_mvar=0.2, p_to_mw=-0.99, q_to_mvar=-0.19)},
                bus_results_3ph={
                    "b_lv": BusResult3Ph(
                        vm_a_pu=0.99, va_a_degree=-1.0,
                        vm_b_pu=1.00, va_b_degree=-120.0,
                        vm_c_pu=1.01, va_c_degree=120.0,
                        vuf_percent=0.8,
                    )
                },
                dc_results=DcResults(
                    buses={"dcb_main": DcBusResult(vn_v=125.0, v_min_v=110.0)},
                    battery_required_ah={"bat1": 320.0},
                ),
                reliability_results=ReliabilityResults(
                    saifi=0.2,
                    saidi=0.8,
                    load_points={"ld_unbal": LoadPointReliabilityResult(lambda_per_year=0.06, r_h=4.0, u_h_per_year=0.24)},
                ),
                earthing_results=EarthingResults(
                    grids={
                        "eg_sub": EarthingGridResult(
                            rg_ohm=0.68, gpr_v=3200.0, em_v=600.0, es_v=350.0,
                            e_touch_tolerable_v=800.0, e_step_tolerable_v=2600.0,
                            min_conductor_mm2=50.0, passed=True,
                        )
                    }
                ),
            )
        },
    )


def test_examples_keep_their_version_and_results():
    examples = sorted((REPO_ROOT / "examples").glob("*.volt.json"))
    assert examples
    for path in examples:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        version = raw["schema_version"]
        grid = VoltGrid.model_validate(raw)
        assert grid.schema_version == version

        lf = run_load_flow(grid)
        sc = run_short_circuit(grid)
        assert lf.converged
        assert sc.converged

        reloaded = VoltGrid.model_validate_json(grid.model_dump_json())
        assert reloaded.schema_version == version
        lf2 = run_load_flow(reloaded)
        sc2 = run_short_circuit(reloaded)
        for bid, bres in lf.buses.items():
            assert lf2.buses[bid].vm_pu == pytest.approx(bres.vm_pu, abs=1e-12)
            assert lf2.buses[bid].va_degree == pytest.approx(bres.va_degree, abs=1e-12)
        for bid, sres in sc.short_circuit.items():
            assert sc2.short_circuit[bid].ikss_ka == pytest.approx(sres.ikss_ka, abs=1e-12)


def test_schema_file_matches_model_and_v11_roundtrip():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["title"] == "VoltGrid v1.2"
    assert schema == json_schema()

    grid = _minimal_v11_grid()
    assert grid.schema_version == "1.2"
    dumped = grid.model_dump(mode="json")
    jsonschema.Draft202012Validator(schema).validate(dumped)

    reloaded = VoltGrid.model_validate_json(grid.model_dump_json())
    assert reloaded == grid


@pytest.mark.parametrize(
    ("mutator", "expected_field"),
    [
        (lambda d: d.__setitem__("transformers3w", _minimal_v11_grid().model_dump(mode="json")["transformers3w"]), "transformers3w"),
        (lambda d: d.__setitem__("motors", _minimal_v11_grid().model_dump(mode="json")["motors"][:1]), "motors"),
        (lambda d: d.__setitem__("dc_buses", [{"id": "dcb1", "vn_v": 48.0}]), "dc_buses"),
        (lambda d: d.__setitem__("earthing_grids", _minimal_v11_grid().model_dump(mode="json")["earthing_grids"]), "earthing_grids"),
        (lambda d: d["lines"][0].__setitem__("reliability", {"failure_rate_per_km_year": 0.1}), "reliability"),
        (lambda d: d["generators"][0].__setitem__("xd_pu", 1.8), "xd_pu"),
        (lambda d: d["generators"][0].__setitem__("neutral_earthing", "solid"), "neutral_earthing"),
        (lambda d: d["loads"][0].__setitem__("phases", "a"), "phases"),
        (lambda d: d["loads"][0].__setitem__("connection", "delta"), "connection"),
        (lambda d: d["loads"][0].update({"p_a_mw": 0.6}), "p_a_mw"),
        (lambda d: d["loads"][0].__setitem__("customers", 10), "customers"),
        (lambda d: d.__setitem__("results", _minimal_v11_grid().model_dump(mode="json")["results"]), "bus_results_3ph"),
    ],
)
def test_v10_rejects_v11_fields_naming_field(mutator, expected_field):
    base = VoltGrid(
        schema_version="1.0",
        id="legacy",
        buses=[Bus(id="b_hv", vn_kv=110.0), Bus(id="b_mv", vn_kv=20.0), Bus(id="b_lv", vn_kv=0.4)],
        lines=[Line(id="ln1", from_bus="b_mv", to_bus="b_lv", length_km=0.5, r_ohm_per_km=0.1, x_ohm_per_km=0.08, max_i_ka=0.5)],
        generators=[Generator(id="g1", bus="b_mv", p_mw=1.0, sn_mva=2.0)],
        loads=[Load(id="ld1", bus="b_lv", p_mw=0.6, q_mvar=0.0)],
    ).model_dump(mode="json")
    mutator(base)
    with pytest.raises(ValidationError, match=expected_field):
        VoltGrid.model_validate(base)


def test_validator_errors_v11():
    base_data = _minimal_v11_grid().model_dump(mode="json")

    # 1. Three distinct buses required on Transformer3W
    bad_t3 = json.loads(json.dumps(base_data))
    bad_t3["transformers3w"][0]["lv_bus"] = "b_mv"
    with pytest.raises(ValidationError, match="distinct buses"):
        VoltGrid.model_validate(bad_t3)

    # 2. Transformer3W unknown bus
    bad_t3_ref = json.loads(json.dumps(base_data))
    bad_t3_ref["transformers3w"][0]["mv_bus"] = "no_such_bus"
    with pytest.raises(ValidationError, match="unknown bus"):
        VoltGrid.model_validate(bad_t3_ref)

    # 3. Switch on transformer3w: unknown element and wrong terminal bus
    bad_sw_el = json.loads(json.dumps(base_data))
    bad_sw_el["switches"][0]["element"] = "missing_t3"
    with pytest.raises(ValidationError, match="unknown transformer3w"):
        VoltGrid.model_validate(bad_sw_el)

    bad_sw_bus = json.loads(json.dumps(base_data))
    bad_sw_bus["buses"].append({"id": "b_other", "vn_kv": 11.0})
    bad_sw_bus["switches"][0]["bus"] = "b_other"
    with pytest.raises(ValidationError, match="not a terminal of transformer3w"):
        VoltGrid.model_validate(bad_sw_bus)

    # 4. Load per-phase sum mismatches (P and Q)
    with pytest.raises(ValidationError, match="p_mw"):
        Load(id="lbad", bus="b_lv", p_mw=1.0, q_mvar=0.0, p_a_mw=0.5, p_b_mw=0.2, p_c_mw=0.2)
    with pytest.raises(ValidationError, match="q_mvar"):
        Load(id="lbadq", bus="b_lv", p_mw=0.5, q_mvar=0.3, p_a_mw=0.5, q_a_mvar=0.1)

    # Partial per-phase P-only load where unset phases default to 0.0 passes cleanly
    ok_partial = Load(id="lok", bus="b_lv", p_mw=0.5, q_mvar=0.0, phases="a", p_a_mw=0.5)
    assert ok_partial.p_a_mw == 0.5

    # 5. DC bus isolation & Charger AC/DC link checks
    bad_charger_ac = json.loads(json.dumps(base_data))
    bad_charger_ac["chargers"][0]["ac_bus"] = "dcb_main"
    with pytest.raises(ValidationError, match="unknown bus"):
        VoltGrid.model_validate(bad_charger_ac)

    bad_charger_dc = json.loads(json.dumps(base_data))
    bad_charger_dc["chargers"][0]["dc_bus"] = "b_lv"
    with pytest.raises(ValidationError, match="unknown DC bus"):
        VoltGrid.model_validate(bad_charger_dc)

    bad_bat = json.loads(json.dumps(base_data))
    bad_bat["batteries"][0]["dc_bus"] = "b_lv"
    with pytest.raises(ValidationError, match="unknown DC bus"):
        VoltGrid.model_validate(bad_bat)

    # 6. DcLine self-loop and unknown DC bus
    bad_dcline = json.loads(json.dumps(base_data))
    bad_dcline["dc_lines"][0]["to_dc_bus"] = "dcb_main"
    with pytest.raises(ValidationError, match="connects a DC bus to itself"):
        VoltGrid.model_validate(bad_dcline)

    # 7. failure_rate_per_km_year restricted to lines/cables
    bad_rel = json.loads(json.dumps(base_data))
    bad_rel["motors"][0]["reliability"] = {"failure_rate_per_km_year": 0.05}
    with pytest.raises(ValidationError, match="only allowed on lines and cables"):
        VoltGrid.model_validate(bad_rel)

    # 8. DutyStep requires current_a or power_w
    with pytest.raises(ValidationError, match="current_a or power_w"):
        DutyStep(start_min=0.0, duration_min=5.0)
