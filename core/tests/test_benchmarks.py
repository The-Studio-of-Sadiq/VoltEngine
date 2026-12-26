"""Benchmark grid ratings, metadata, load flow, and ieee9 stability."""

from __future__ import annotations

import pytest

from voltengine.benchmarks import list_benchmarks, load_benchmark
from voltengine.solvers.dynamics import simulate_transient_stability
from voltengine.solvers.studies import run_load_flow


def test_benchmark_ratings_tags_and_descriptions():
    ieee9 = load_benchmark("ieee9")
    ratings9 = {g.id: g.sn_mva for g in ieee9.generators}
    assert ratings9 == {"gen-0": 192.0, "gen-1": 128.0}
    assert all("estimated_sn_mva" not in g.tags for g in ieee9.generators)
    assert "Anderson and Fouad" in ieee9.description

    for name in list_benchmarks():
        rated = load_benchmark(name)
        raw = load_benchmark(name, ratings=False)
        assert rated.description
        assert raw.description == ""
        for g_rated, g_raw in zip(rated.generators, raw.generators):
            assert g_raw.sn_mva == 1.0
            assert "estimated_sn_mva" not in g_raw.tags
            assert g_rated.sn_mva >= g_rated.p_mw
            if name == "ieee9":
                assert rated.annotations == []
            else:
                assert [a.text for a in rated.annotations] == [
                    "Generator ratings (MVA) are estimates. The source case gives none."
                ]
                assert g_rated.tags.get("estimated_sn_mva") == format(g_rated.sn_mva, "g")


def test_estimated_ratings_of_ieee14():
    # 140 MW at 0.9, then three condensers with 40, 24 and 24 Mvar.
    assert [g.sn_mva for g in load_benchmark("ieee14").generators] == [155.6, 40.0, 24.0, 24.0]


def test_benchmark_load_flow_unchanged_by_ratings():
    for name in list_benchmarks():
        lf_rated = run_load_flow(load_benchmark(name, ratings=True))
        lf_raw = run_load_flow(load_benchmark(name, ratings=False))
        assert lf_rated.converged and lf_raw.converged
        assert set(lf_rated.buses) == set(lf_raw.buses)
        for bid in lf_rated.buses:
            a, b = lf_rated.buses[bid], lf_raw.buses[bid]
            assert a.vm_pu == pytest.approx(b.vm_pu, abs=1e-9)
            assert a.va_degree == pytest.approx(b.va_degree, abs=1e-9)
            assert a.p_mw == pytest.approx(b.p_mw, abs=1e-9)
            assert a.q_mvar == pytest.approx(b.q_mvar, abs=1e-9)


def test_ieee9_bolted_fault_at_bus_1():
    grid = load_benchmark("ieee9")
    brief = simulate_transient_stability(
        grid,
        events=[{"bus": "bus-1", "time_s": 0.1, "clear_time_s": 0.15, "impedance_pu": 0.0}],
        t_end_s=2.0,
    )
    assert brief["stable"] is True
    assert brief["loss_of_synchronism"] == []

    long = simulate_transient_stability(
        grid,
        events=[{"bus": "bus-1", "time_s": 0.1, "clear_time_s": 0.6, "impedance_pu": 0.0}],
        t_end_s=2.0,
    )
    assert long["stable"] is False
    assert "gen-0" in long["loss_of_synchronism"]


def test_estimated_rating_message_disappears_when_rating_is_edited():
    grid = load_benchmark("ieee14")
    res = simulate_transient_stability(grid, events=[], t_end_s=0.1)
    assert any("estimate, not a published value" in m for m in res["messages"])

    edited = grid.model_copy(
        update={
            "generators": [
                g.model_copy(update={"sn_mva": g.sn_mva + 10.0}) for g in grid.generators
            ]
        }
    )
    res_edited = simulate_transient_stability(edited, events=[], t_end_s=0.1)
    assert not any("estimate, not a published value" in m for m in res_edited["messages"])


def test_benchmark_generator_mw_limits():
    # ieee9 published ratings (192/128 MVA) are below the case max_p_mw (300/270 MW), so max_p_mw is dropped.
    ieee9_rated = load_benchmark("ieee9", ratings=True)
    assert [g.max_p_mw for g in ieee9_rated.generators] == [None, None]
    ieee9_raw = load_benchmark("ieee9", ratings=False)
    assert [g.max_p_mw for g in ieee9_raw.generators] == [300.0, 270.0]

    # ieee14: gen-0 gives 40 MW (limit 140 <= 155.6 MVA), gen-1..3 have p_mw == 0 (condensers -> 0 MW limit).
    ieee14_rated = load_benchmark("ieee14", ratings=True)
    assert [g.max_p_mw for g in ieee14_rated.generators] == [140.0, 0.0, 0.0, 0.0]
    ieee14_raw = load_benchmark("ieee14", ratings=False)
    assert [g.max_p_mw for g in ieee14_raw.generators] == [140.0, 0.0, 0.0, 0.0]
