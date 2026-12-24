import pytest

from voltengine.cgm.models import Bus, ExternalGrid, Load, Transformer3W, VoltGrid
from voltengine.solvers.studies import run_load_flow


def make_grid() -> VoltGrid:
    return VoltGrid(
        id="t3-results",
        sn_mva=100,
        buses=[
            Bus(id="hv", vn_kv=11),
            Bus(id="mv", vn_kv=0.415),
            Bus(id="lv", vn_kv=0.415),
        ],
        external_grids=[ExternalGrid(id="eg", bus="hv", vm_pu=1.0, s_sc_max_mva=500)],
        transformers3w=[
            Transformer3W(
                id="t3",
                hv_bus="hv",
                mv_bus="mv",
                lv_bus="lv",
                sn_hv_mva=10,
                sn_mv_mva=10,
                sn_lv_mva=5,
                vn_hv_kv=11,
                vn_mv_kv=0.415,
                vn_lv_kv=0.415,
                vk_hv_percent=10,
                vk_mv_percent=8,
                vk_lv_percent=12,
                vkr_hv_percent=0.5,
                vkr_mv_percent=0.4,
                vkr_lv_percent=0.6,
                vector_group="YNyn0d5",
                shift_mv_degree=0,
                shift_lv_degree=150,
            )
        ],
        loads=[Load(id="ld", bus="lv", p_mw=1.0, q_mvar=0.3)],
    )


def test_load_flow_reports_three_winding_results() -> None:
    result = run_load_flow(make_grid())
    assert result.converged
    assert result.transformers3w is not None
    row = result.transformers3w["t3"]
    assert row.loading_percent > 0
    assert row.i_hv_ka > 0
    assert row.i_lv_ka > 0
    assert all(value == value for value in (row.p_hv_mw, row.p_mv_mw, row.p_lv_mw, row.i_mv_ka))
    assert result.transformers == {}