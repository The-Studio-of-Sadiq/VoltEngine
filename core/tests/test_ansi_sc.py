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


def test_ansi_supports_single_phase_and_two_phase():
    # Full C37.010 supports SLG (1ph) and line-to-line (2ph, Z2=Z1 scaling).
    res_1ph = run_short_circuit(_single_bus_grid(), standard="ANSI_C37", fault="1ph")
    assert res_1ph.converged, res_1ph.messages
    assert res_1ph.short_circuit["bus-11kv"].ikss_ka > 10.0

    res_3ph = run_short_circuit(_single_bus_grid(), standard="ANSI_C37", fault="3ph")
    res_2ph = run_short_circuit(_single_bus_grid(), standard="ANSI_C37", fault="2ph")
    assert res_2ph.converged, res_2ph.messages
    scale = math.sqrt(3.0) / 2.0
    duty_3ph = res_3ph.short_circuit["bus-11kv"]
    duty_2ph = res_2ph.short_circuit["bus-11kv"]
    # Hand check: 3ph E/X = S''k/(sqrt(3)*Un) * sqrt(1+rx^2); 2ph = sqrt(3)/2 of it.
    expected_2ph_ex_ka = scale * (250.0 / (math.sqrt(3.0) * 11.0)) * math.sqrt(1.01)
    assert duty_2ph.ikss_ka == pytest.approx(expected_2ph_ex_ka, abs=0.005)
    assert duty_2ph.ikss_ka == pytest.approx(scale * duty_3ph.ikss_ka, rel=1e-12)
    assert duty_2ph.ip_ka == pytest.approx(scale * duty_3ph.ip_ka, rel=1e-12)
    assert duty_2ph.interrupting_ka == pytest.approx(scale * duty_3ph.interrupting_ka, rel=1e-12)
    assert duty_2ph.ith_ka == pytest.approx(scale * duty_3ph.ith_ka, rel=1e-12)
    assert duty_2ph.skss_mw == pytest.approx(scale * duty_3ph.skss_mw, rel=1e-12)
    # ANSI view fields: first-cycle and 30-cycle symmetrical duties.
    assert duty_3ph.momentary_sym_ka is not None and duty_3ph.momentary_sym_ka > 0
    assert duty_2ph.momentary_sym_ka == pytest.approx(scale * duty_3ph.momentary_sym_ka, rel=1e-12)
    assert duty_3ph.delayed_sym_ka is not None and duty_3ph.delayed_sym_ka > 0
    assert duty_2ph.delayed_sym_ka == pytest.approx(scale * duty_3ph.delayed_sym_ka, rel=1e-12)


def test_ansi_requires_source_data():
    grid = VoltGrid.model_validate({
        "id": "ansi-nosource",
        "buses": [{"id": "bus-11kv", "name": "11 kV", "vn_kv": 11.0}],
        "external_grids": [{"id": "grid", "name": "Grid", "bus": "bus-11kv"}],
    })
    result = run_short_circuit(grid, standard="ANSI_C37")
    assert not result.converged
    assert any("s_sc_max_mva" in message for message in result.messages)
