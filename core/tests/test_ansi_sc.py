"""ANSI C37.010 E/X fault path via run_short_circuit (solvers/ansi_sc.py)."""

import json
import math
from pathlib import Path

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.packs.loader import load_pack
from voltengine.solvers.studies import run_short_circuit

REPO = Path(__file__).resolve().parents[2]
FACTORY = REPO / "examples" / "factory_substation.volt.json"


def _single_bus_grid() -> VoltGrid:
    return VoltGrid.model_validate({
        "id": "ansi-hand",
        "name": "ANSI hand calc",
        "buses": [{"id": "bus-11kv", "name": "11 kV", "vn_kv": 11.0}],
        "external_grids": [{
            "id": "grid", "name": "Grid", "bus": "bus-11kv", "vm_pu": 1.0,
            "s_sc_max_mva": 250.0, "s_sc_min_mva": 150.0,
            "rx_max": 0.1, "rx_min": 0.1,
        }],
    })


def test_ansi_hand_calculation():
    # Old screening expectation (13.122 kA) was complex E/|Z| = S''k / (sqrt(3)*Un).
    # True IEEE C37.010 uses E/X on the X-only network:
    # Z_Q = 0.40 pu with R/X = 0.1 -> X_Q = 0.40 / sqrt(1.01) = 0.39801 pu -> Ik = 13.187 kA.
    result = run_short_circuit(_single_bus_grid(), standard="ANSI_C37")
    assert result.converged, result.messages
    assert result.solver.startswith("ANSI")
    duty = result.short_circuit["bus-11kv"]
    expected_ex_ka = (250.0 / (math.sqrt(3.0) * 11.0)) * math.sqrt(1.01)
    assert duty.ikss_ka == pytest.approx(expected_ex_ka, abs=0.005)
    assert duty.ip_ka is not None and duty.ip_ka > duty.ikss_ka
    assert duty.ith_ka is not None and duty.ith_ka > duty.ikss_ka  # thermal duty with DC decay
    assert duty.interrupting_ka is not None and duty.interrupting_ka > 0
    assert duty.local_generation_fraction == pytest.approx(0.0, abs=1e-9)  # remote source only


def test_ansi_dispatch_via_pack_rules():
    grid = VoltGrid.model_validate(json.loads(FACTORY.read_text(encoding="utf-8")))
    pack = load_pack("pack-ansi-us", REPO / "standards")
    assert pack.rules["short_circuit"]["standard"] == "ANSI_C37"
    result = run_short_circuit(grid, rules=pack.rules)
    assert result.converged, result.messages
    assert result.solver.startswith("ANSI")
    # Old screening neglected load-mcc motor contribution (giving 13.122 kA).
    # True C37.010 includes motor contribution on the interrupting X network (~13.228 kA).
    assert result.short_circuit["bus-11kv"].ikss_ka == pytest.approx(13.228, abs=0.02)


def test_ansi_lv_duty_below_iec_max():
    grid = VoltGrid.model_validate(json.loads(FACTORY.read_text(encoding="utf-8")))
    ansi = run_short_circuit(grid, standard="ANSI_C37")
    iec = run_short_circuit(grid)  # IEC 60909 max case (cmax raises LV duty)
    assert ansi.converged and iec.converged
    assert ansi.short_circuit["bus-04kv"].ikss_ka < iec.short_circuit["bus-04kv"].ikss_ka
    assert ansi.short_circuit["bus-04kv"].ikss_ka > 10.0  # still plausible


def test_ansi_supports_single_phase_and_rejects_two_phase():
    # Old screening rejected 1ph; full C37.010 supports SLG (1ph) and rejects 2ph.
    res_1ph = run_short_circuit(_single_bus_grid(), standard="ANSI_C37", fault="1ph")
    assert res_1ph.converged, res_1ph.messages
    assert res_1ph.short_circuit["bus-11kv"].ikss_ka > 10.0

    res_2ph = run_short_circuit(_single_bus_grid(), standard="ANSI_C37", fault="2ph")
    assert not res_2ph.converged
    assert any("2ph" in message for message in res_2ph.messages)


def test_ansi_requires_source_data():
    grid = VoltGrid.model_validate({
        "id": "ansi-nosource",
        "buses": [{"id": "bus-11kv", "name": "11 kV", "vn_kv": 11.0}],
        "external_grids": [{"id": "grid", "name": "Grid", "bus": "bus-11kv"}],
    })
    result = run_short_circuit(grid, standard="ANSI_C37")
    assert not result.converged
    assert any("s_sc_max_mva" in message for message in result.messages)
