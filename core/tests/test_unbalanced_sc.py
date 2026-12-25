"""Unbalanced short-circuit (1ph / 2ph) verification and breaker-duty table tests."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.reporting import breaker_duty_table
from voltengine.solvers.studies import run_short_circuit

FACTORY_PATH = Path(__file__).parents[2] / "examples" / "factory_substation.volt.json"


def _load_factory() -> VoltGrid:
    return VoltGrid.model_validate(
        json.loads(FACTORY_PATH.read_text(encoding="utf-8"))
    )


def _synthetic_grid() -> VoltGrid:
    """Grid with complete zero-sequence data: source x0x_max/r0x0_max, line
    r0/x0/c0, transformer vk0_percent/vkr0_percent."""
    return VoltGrid.model_validate(
        {
            "id": "synthetic-unbalanced",
            "frequency_hz": 50,
            "buses": [
                {"id": "bus-hv", "vn_kv": 11.0},
                {"id": "bus-lv", "vn_kv": 0.415},
                {"id": "bus-mcc", "vn_kv": 0.415},
                {"id": "bus-spare", "vn_kv": 0.415},
            ],
            "external_grids": [
                {
                    "id": "source",
                    "bus": "bus-hv",
                    "s_sc_max_mva": 250,
                    "rx_max": 0.1,
                    "x0x_max": 1.0,
                    "r0x0_max": 0.1,
                }
            ],
            "transformers": [
                {
                    "id": "tr-1",
                    "hv_bus": "bus-hv",
                    "lv_bus": "bus-lv",
                    "sn_mva": 1.0,
                    "vn_hv_kv": 11.0,
                    "vn_lv_kv": 0.415,
                    "vk_percent": 5.0,
                    "vkr_percent": 1.1,
                    "vk0_percent": 6.0,
                    "vkr0_percent": 1.5,
                }
            ],
            "lines": [
                {
                    "id": "cbl-lv",
                    "from_bus": "bus-lv",
                    "to_bus": "bus-mcc",
                    "length_km": 0.08,
                    "r_ohm_per_km": 0.098,
                    "x_ohm_per_km": 0.072,
                    "c_nf_per_km": 0.0,
                    "r0_ohm_per_km": 0.15,
                    "x0_ohm_per_km": 0.35,
                    "c0_nf_per_km": 0.0,
                    "max_i_ka": 1.0,
                }
            ],
            "switches": [
                {
                    "id": "cb-tr1-lv",
                    "kind": "CB",
                    "bus": "bus-lv",
                    "element_type": "transformer",
                    "element": "tr-1",
                    "rated_breaking_ka": 50.0,
                    "rated_making_ka": 105.0,
                },
                {
                    "id": "cb-hv-warn",
                    "kind": "CB",
                    "bus": "bus-hv",
                    "element_type": "transformer",
                    "element": "tr-1",
                    "rated_breaking_ka": 14.0,
                },
                {
                    "id": "cb-line",
                    "kind": "CB",
                    "bus": "bus-mcc",
                    "element_type": "line",
                    "element": "cbl-lv",
                    "rated_breaking_ka": 0.001,
                },
                {
                    "id": "cb-no-rating",
                    "kind": "CB",
                    "bus": "bus-hv",
                    "element_type": "transformer",
                    "element": "tr-1",
                },
                {
                    "id": "cb-spare",
                    "kind": "CB",
                    "bus": "bus-spare",
                    "element_type": "bus",
                    "element": "bus-spare",
                    "rated_breaking_ka": 40.0,
                },
                {
                    "id": "lbs-spare",
                    "kind": "LBS",
                    "bus": "bus-hv",
                    "element_type": "transformer",
                    "element": "tr-1",
                },
            ],
        }
    )


def _bus_duty(result, bus_id: str):
    return result.short_circuit[bus_id]


def test_three_one_two_phase_converge_with_plausible_duties():
    grid = _synthetic_grid()
    r3 = run_short_circuit(grid, fault="3ph")
    r1 = run_short_circuit(grid, fault="1ph")
    r2 = run_short_circuit(grid, fault="2ph")
    assert r3.converged, r3.messages
    assert r1.converged, r1.messages
    assert r2.converged, r2.messages
    for result in (r3, r1, r2):
        for bus_id, duty in result.short_circuit.items():
            if bus_id == "bus-spare":
                # isolated bus: no electrical duty
                continue
            assert duty.ikss_ka > 0, (result.fault, bus_id)
    ikss3_hv = r3.short_circuit["bus-hv"].ikss_ka
    # bus-hv is fed straight from the source: Z0 = Z1 (x0x_max = 1.0), so the SLG
    # duty equals the 3ph duty and the 2ph duty is sqrt(3)/2 of 3ph.
    assert abs(r1.short_circuit["bus-hv"].ikss_ka - ikss3_hv) < 1e-6
    assert abs(
        r2.short_circuit["bus-hv"].ikss_ka / ikss3_hv - math.sqrt(3) / 2
    ) < 1e-3
    # bus-lv is behind the transformer whose zero-sequence impedance
    # (vk0 6%) exceeds its positive-sequence impedance (vk 5%), so SLG stays
    # below 3ph: 3ph > 1ph > 2ph.
    ikss3_lv = r3.short_circuit["bus-lv"].ikss_ka
    assert ikss3_lv > r1.short_circuit["bus-lv"].ikss_ka > r2.short_circuit["bus-lv"].ikss_ka
    assert r2.short_circuit["bus-lv"].ikss_ka > 0


def test_factory_1ph_missing_zero_sequence_no_exception():
    # A grid without zero-sequence data: a 1ph request must degrade gracefully
    # (converged=False + message naming the missing fields) instead of raising
    # a raw pandapower traceback. The factory example now carries zero-sequence
    # data, so strip it here.
    grid = _load_factory()
    for source in grid.external_grids:
        source.x0x_max = source.r0x0_max = None
    for line in grid.lines:
        line.r0_ohm_per_km = line.x0_ohm_per_km = line.c0_nf_per_km = None
    for trafo in grid.transformers:
        trafo.vk0_percent = trafo.vkr0_percent = None
    result = run_short_circuit(grid, fault="1ph")
    assert not result.converged
    assert result.messages
    text = " ".join(result.messages)
    assert "1ph" in text
    assert "external grid grid: x0x_max, r0x0_max" in text
    assert "line cbl-mcc: r0_ohm_per_km, x0_ohm_per_km, c0_nf_per_km" in text
    assert "transformer tr-1: vk0_percent, vkr0_percent" in text


def test_duty_table_factory():
    grid = _load_factory()
    sc = run_short_circuit(grid, fault="3ph")
    assert sc.converged, sc.messages
    table = breaker_duty_table(grid, sc)
    # sorted by switch id, CBs only
    ids = [row["switch_id"] for row in table]
    assert ids == sorted(ids)
    assert ids == ["cb-mcc", "cb-tr1-lv"]
    ikss_lv = sc.short_circuit["bus-04kv"].ikss_ka
    tr1 = next(row for row in table if row["switch_id"] == "cb-tr1-lv")
    assert tr1["bus"] == "bus-04kv"
    assert tr1["element"] == "tr-1"
    assert tr1["rated_breaking_ka"] == 50
    assert tr1["rated_making_ka"] == 105
    assert abs(tr1["breaking_utilization_percent"] - ikss_lv / 50.0 * 100.0) < 1e-6
    assert tr1["making_utilization_percent"] is not None
    assert tr1["status"] == "ok"
    mcc = next(row for row in table if row["switch_id"] == "cb-mcc")
    assert mcc["rated_breaking_ka"] == 36
    assert abs(mcc["breaking_utilization_percent"] - ikss_lv / 36.0 * 100.0) < 1e-6
    assert mcc["status"] == "ok"


def test_duty_table_synthetic_statuses():
    grid = _synthetic_grid()
    sc = run_short_circuit(grid, fault="3ph")
    assert sc.converged, sc.messages
    table = breaker_duty_table(grid, sc)
    ids = [row["switch_id"] for row in table]
    assert ids == sorted(ids)
    # LBS switches are excluded
    assert "lbs-spare" not in ids
    by_id = {row["switch_id"]: row for row in table}
    # tiny rating -> ikss far above rating -> critical
    assert by_id["cb-line"]["status"] == "critical"
    assert by_id["cb-line"]["breaking_utilization_percent"] > 100
    # 13.12 kA on a 14 kA breaker = 93.7% -> within the 10% margin -> warning
    assert by_id["cb-hv-warn"]["status"] == "warning"
    assert 90 < by_id["cb-hv-warn"]["breaking_utilization_percent"] < 100
    # no rated breaking current -> no-rating (duty value still reported)
    assert by_id["cb-no-rating"]["status"] == "no-rating"
    assert by_id["cb-no-rating"]["breaking_utilization_percent"] is None
    # isolated bus (no usable duty) -> no-duty
    assert by_id["cb-spare"]["status"] == "no-duty"
    # normally loaded breaker -> ok
    assert by_id["cb-tr1-lv"]["status"] == "ok"


def test_factory_example_unbalanced_faults_hand_checked():
    # The example grid carries typical zero-sequence data (Dyn11 TR-1: Z0 = Z1;
    # grid X0/X1 = 1, R0/X0 = 0.1; 4-core cable R0 = 4*R1, X0 = 4*X1) and an
    # XLPE end temperature, so every IEC 60909 fault type and case must solve.
    grid = _load_factory()
    results = {
        (fault, case): run_short_circuit(grid, fault=fault, case=case)
        for fault in ("3ph", "1ph", "2ph")
        for case in ("max", "min")
    }
    for key, result in results.items():
        assert result.converged, (key, result.messages)
    three = results[("3ph", "max")].short_circuit
    one = results[("1ph", "max")].short_circuit
    two = results[("2ph", "max")].short_circuit
    # 2ph = sqrt(3)/2 * 3ph (Z2 = Z1). Exact at 11 kV; on the LV side the PV
    # inverter is a current source that does not scale by sqrt(3)/2 (~0.15 %).
    assert abs(two["bus-11kv"].ikss_ka - 0.8660254 * three["bus-11kv"].ikss_ka) < 0.01
    for bus in ("bus-04kv", "bus-mcc"):
        expected = 0.8660254 * three[bus].ikss_ka
        assert abs(two[bus].ikss_ka - expected) / expected < 0.005
    # Grid Z0 = Z1 at 11 kV -> 1ph equals 3ph there.
    assert abs(one["bus-11kv"].ikss_ka - three["bus-11kv"].ikss_ka) < 0.01
    # Dyn11 LV terminals: 1ph slightly above 3ph (hand calc ~28 kA).
    assert three["bus-04kv"].ikss_ka < one["bus-04kv"].ikss_ka < 30.0
    # Cable zero-sequence impedance pulls the MCC earth fault below 3ph.
    assert one["bus-mcc"].ikss_ka < three["bus-mcc"].ikss_ka
    # Minimum case at 11 kV: S''k min / (sqrt(3) * Un) = 150 / (sqrt(3) * 11).
    assert abs(results[("3ph", "min")].short_circuit["bus-11kv"].ikss_ka - 7.873) < 0.01


def _lv_earth_fault(vector_group: str, feeder_group: str | None = None, **trafo):
    """2 MVA unit with 6 % in all sequences on a stiff supply, or behind a second unit."""
    unit = {"sn_mva": 2.0, "vk_percent": 6.0, "vkr_percent": 0.0, "vk0_percent": 6.0, "vkr0_percent": 0.0}
    source, trafos = "hv", []
    if feeder_group:
        source = "s"
        trafos = [{**unit, "id": "g", "hv_bus": "s", "lv_bus": "hv", "vn_hv_kv": 110.0, "vn_lv_kv": 20.0,
                   "vector_group": feeder_group}]
    trafos.append({**unit, "id": "t", "name": "T1", "hv_bus": "hv", "lv_bus": "lv", "vn_hv_kv": 20.0, "vn_lv_kv": 0.4,
                   "vector_group": vector_group, **trafo})
    grid = VoltGrid.model_validate(
        {
            "id": "lv-earth-fault",
            "buses": [{"id": "s", "vn_kv": 110.0}, {"id": "hv", "vn_kv": 20.0}, {"id": "lv", "vn_kv": 0.4}],
            "external_grids": [
                {"id": "eg", "bus": source, "s_sc_max_mva": 1e7, "rx_max": 0.0, "x0x_max": 1.0, "r0x0_max": 0.0}
            ],
            "transformers": trafos,
        }
    )
    result = run_short_circuit(grid, fault="1ph")
    assert result.converged, result.messages
    return result.short_circuit["lv"].ikss_ka, result.messages


def _by_hand(z0_over_z1: float) -> float:
    c = 1.1  # LV with +10 % tolerance
    k_t = 0.95 * 1.1 / (1.0 + 0.6 * 0.06)
    z1 = k_t * 0.06 * 0.4**2 / 2.0
    return math.sqrt(3.0) * c * 0.4 / (z1 * (2.0 + z0_over_z1))


@pytest.mark.parametrize("vector_group", ["Dyn11", "YNyn0"])
def test_earth_fault_behind_an_earthed_star_star_unit_equals_the_hand_value(vector_group):
    ikss, messages = _lv_earth_fault(vector_group)
    assert ikss == pytest.approx(_by_hand(1.0), rel=1e-3)
    assert not messages


def test_earth_fault_that_magnetises_the_core_is_named_unless_the_value_was_entered():
    _, messages = _lv_earth_fault("Yyn0")
    assert any("T1 (Yyn0)" in m and "far lower" in m for m in messages)

    # Entered: 10 times the 6 %. The correction factor applies to the 6 % only.
    ikss, messages = _lv_earth_fault("Yyn0", tags={"mag0_percent": "1000"})
    k_t = 0.95 * 1.1 / (1.0 + 0.6 * 0.06)
    assert ikss == pytest.approx(_by_hand(1.0 + 10.0 / k_t), rel=2e-3)
    assert not messages

    # Fed from a delta winding, the neutral on the 20 kV side leads nowhere, so a YNyn unit acts like a Yyn.
    ikss, messages = _lv_earth_fault("YNyn0", feeder_group="YNd11")
    assert ikss > 0.0
    assert any("T1 (YNyn0)" in m and "far lower" in m for m in messages)
    assert not _lv_earth_fault("YNyn0", feeder_group="YNyn0")[1]
