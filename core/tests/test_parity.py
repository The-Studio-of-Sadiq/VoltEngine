import pandapower as pp
import pandapower.networks as pn
import pytest

from voltengine.benchmarks import load_benchmark
from voltengine.solvers.import_pandapower import from_pandapower
from voltengine.solvers.pandapower_bridge import to_pandapower


@pytest.mark.parametrize("name, factory", [("ieee9", pn.case9), ("ieee14", pn.case14), ("ieee30", pn.case30), ("ieee33bw", pn.case33bw)])
def test_round_trip_matches_pandapower(name, factory, record_property):
    original = factory()
    pp.runpp(original)
    grid = from_pandapower(original, grid_id=name, name=name)
    rebuilt, _ = to_pandapower(grid)
    pp.runpp(rebuilt)

    vm = (original.res_bus.vm_pu - rebuilt.res_bus.vm_pu).abs().max()
    va = (original.res_bus.va_degree - rebuilt.res_bus.va_degree).abs().max()
    record_property("max_abs_dvm_pu", float(vm))
    record_property("max_abs_dva_degree", float(va))
    assert vm <= 1e-5
    assert va <= 1e-4
    for table in ("line", "trafo"):
        if len(original[table]):
            delta = (original[f"res_{table}"].loading_percent - rebuilt[f"res_{table}"].loading_percent).abs().max()
            record_property(f"max_abs_{table}_loading_percent", float(delta))
            assert delta <= 1e-4


@pytest.mark.parametrize(
    "kwargs, expected_group, expected_tags",
    [
        ({"shift_degree": 0.0}, "Yy0", {"vector_group_assumed": "Yy0"}),
        ({"shift_degree": 180.0}, "Yy6", {"vector_group_assumed": "Yy6"}),
        ({"shift_degree": 150.0}, "Dyn5", {"vector_group_assumed": "Dyn5"}),
        ({"shift_degree": 330.0}, "Dyn11", {"vector_group_assumed": "Dyn11"}),
        ({"shift_degree": 0.0, "vector_group": "YNyn0"}, "YNyn0", {}),
        ({"shift_degree": 150.0, "vector_group": ""}, "Dyn5", {"vector_group_assumed": "Dyn5"}),
    ],
)
def test_from_pandapower_assumed_vector_group_and_tag(kwargs, expected_group, expected_tags):
    net = pp.create_empty_network(sn_mva=100.0)
    hv = pp.create_bus(net, vn_kv=20.0)
    lv = pp.create_bus(net, vn_kv=0.4)
    pp.create_transformer_from_parameters(
        net,
        hv_bus=hv,
        lv_bus=lv,
        sn_mva=1.0,
        vn_hv_kv=20.0,
        vn_lv_kv=0.4,
        vkr_percent=1.0,
        vk_percent=6.0,
        pfe_kw=0.0,
        i0_percent=0.0,
        **kwargs,
    )
    if "vector_group" not in kwargs and "vector_group" in net.trafo:
        net.trafo = net.trafo.drop(columns=["vector_group"])
    tr = from_pandapower(net).transformers[0]
    assert tr.vector_group == expected_group
    assert tr.tags == expected_tags


def test_real_mw_limit_and_vector_group_3w():
    import math
    from voltengine.solvers.import_pandapower import _vector_group_3w, real_mw_limit

    assert real_mw_limit(None, 50.0) is None
    assert real_mw_limit(float("nan"), 50.0) is None
    assert real_mw_limit(-1.0, 50.0) is None
    assert real_mw_limit(0.0, 50.0) == 0.0
    assert real_mw_limit(45.0, 50.0) == 45.0
    assert real_mw_limit(999.0, 50.0) is None
    assert real_mw_limit(9999.0, 50.0) is None
    assert real_mw_limit(99999.0, 50.0) is None
    assert real_mw_limit(999.0, 1000.0) == 999.0

    net = pp.create_empty_network(sn_mva=100.0)
    b = pp.create_bus(net, vn_kv=20.0)
    pp.create_gen(net, b, p_mw=5.0, sn_mva=20.0, max_p_mw=15.0)
    pp.create_gen(net, b, p_mw=5.0, sn_mva=20.0, max_p_mw=9999.0)
    grid = from_pandapower(net)
    assert [g.max_p_mw for g in grid.generators] == [15.0, None]

    assert _vector_group_3w(0.0, 150.0) == {
        "vector_group": "Yy0d5",
        "tags": {"vector_group_assumed": "Yy0d5"},
    }
    assert _vector_group_3w(330.0, 0.0) == {
        "vector_group": "Yd11y0",
        "tags": {"vector_group_assumed": "Yd11y0"},
    }
    assert math.isfinite(grid.generators[0].mw_limit())

