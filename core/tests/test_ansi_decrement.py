"""IEEE C37.010 decrement / multiplying-factor / NACD / thermal ith tests."""

import math

import pytest
from fastapi.testclient import TestClient

from voltengine.api.app import app
from voltengine.cgm.models import Bus, ExternalGrid, Line, VoltGrid
from voltengine.solvers.ansi_c37010 import ansi_multiplying_factor
from voltengine.solvers.ansi_sc import run_ansi_short_circuit

client = TestClient(app)


def test_c37010_multiplying_factor_monotonic():
    # Replaces old screening `_machine_decrement` curve fit test with C37.010 curve checks.
    assert ansi_multiplying_factor(40.0, 2.0, "local_ac_dc", "total") < ansi_multiplying_factor(
        40.0, 2.0, "remote_dc_only", "total"
    )
    assert ansi_multiplying_factor(40.0, 4.0, "local_ac_dc", "total") < ansi_multiplying_factor(
        40.0, 2.0, "local_ac_dc", "total"
    )
    assert ansi_multiplying_factor(60.0, 3.0, "remote_dc_only", "total") > ansi_multiplying_factor(
        20.0, 3.0, "remote_dc_only", "total"
    )


def _remote_only():
    return VoltGrid.model_validate(
        {
            "id": "ansi-remote",
            "frequency_hz": 60,
            "buses": [{"id": "B1", "vn_kv": 11.0}],
            "external_grids": [
                {"id": "EG", "bus": "B1", "vm_pu": 1.0, "s_sc_max_mva": 250.0, "rx_max": 0.1}
            ],
        }
    )


def _machine_only():
    return VoltGrid.model_validate(
        {
            "id": "ansi-machine",
            "frequency_hz": 60,
            "buses": [{"id": "B1", "vn_kv": 11.0}],
            "generators": [
                {"id": "G1", "bus": "B1", "p_mw": 10.0, "vm_pu": 1.0, "sn_mva": 12.5, "xdss_pu": 0.15}
            ],
        }
    )


def test_remote_only_no_decrement():
    out = run_ansi_short_circuit(_remote_only())
    row = out.short_circuit["B1"]
    # Old screening expectation used complex E/|Z| = 250/(sqrt(3)*11) and analytic asym fit;
    # true C37.010 uses E/X and C37.010 Fig. 8 remote DC-only total-basis curve.
    expected_ex = (250.0 / (math.sqrt(3.0) * 11.0)) * math.sqrt(1.01)
    assert row.ikss_ka == pytest.approx(expected_ex, rel=1e-6)
    assert row.local_generation_fraction == pytest.approx(0.0, abs=1e-9)
    mf = ansi_multiplying_factor(10.0, 3.0, "remote_dc_only", "total")
    assert row.interrupting_ka == pytest.approx(row.ikss_ka * mf, rel=1e-9)
    assert row.ith_ka > row.ikss_ka  # DC offset adds thermal duty


def test_machine_only_full_decrement():
    out = run_ansi_short_circuit(_machine_only(), contact_parting_cycles=3.0)
    row = out.short_circuit["B1"]
    assert row.local_generation_fraction == pytest.approx(1.0, abs=1e-6)
    # Old screening defaulted R=0 machines to X/R = 10 and used an analytic AC-decay fit;
    # true C37.010 defaults R=0 machines to X/R = 80 (PSS/E aligned) and Fig. 6/7 local curve.
    mf_local = ansi_multiplying_factor(80.0, 3.0, "local_ac_dc", "total")
    mf_remote = ansi_multiplying_factor(80.0, 3.0, "remote_dc_only", "total")
    assert row.interrupting_ka == pytest.approx(row.ikss_ka * mf_local, rel=1e-9)
    assert row.interrupting_ka < row.ikss_ka * mf_remote  # local AC decrement bites
    ta = 80.0 / (2 * math.pi * 60)
    m = ta * (1 - math.exp(-2 / ta))
    assert row.ith_ka == pytest.approx(row.ikss_ka * math.sqrt(1 + m), rel=1e-9)


def test_mixed_sources_split_between_zero_and_one():
    grid = _machine_only()
    grid.buses.append(Bus(id="B2", vn_kv=11.0))
    grid.external_grids.append(
        ExternalGrid(id="EG", bus="B2", vm_pu=1.0, s_sc_max_mva=250.0, rx_max=0.1)
    )
    grid.lines.append(
        Line(
            id="L12",
            from_bus="B1",
            to_bus="B2",
            length_km=5.0,
            r_ohm_per_km=0.1,
            x_ohm_per_km=0.35,
            max_i_ka=0.5,
        )
    )
    out = run_ansi_short_circuit(grid)
    frac_b1 = out.short_circuit["B1"].local_generation_fraction
    frac_b2 = out.short_circuit["B2"].local_generation_fraction
    assert 0.0 < frac_b1 < 1.0
    assert 0.0 <= frac_b2 < frac_b1


def test_slower_contact_parting_lowers_interrupting():
    grid = _machine_only()
    fast = run_ansi_short_circuit(grid, contact_parting_cycles=2.0).short_circuit["B1"]
    slow = run_ansi_short_circuit(grid, contact_parting_cycles=8.0).short_circuit["B1"]
    assert slow.interrupting_ka < fast.interrupting_ka
    assert fast.ikss_ka == pytest.approx(slow.ikss_ka)  # symmetrical duty unchanged


def test_short_circuit_endpoint_threads_ansi_params():
    payload = {
        "grid": _machine_only().model_dump(mode="json"),
        "standard": "ANSI_C37",
        "contact_parting_cycles": 5.0,
        "thermal_time_s": 0.5,
    }
    r = client.post("/studies/short-circuit", json=payload)
    assert r.status_code == 200, r.text
    row = r.json()["short_circuit"]["B1"]
    assert row["interrupting_ka"] is not None and row["ith_ka"] is not None
    assert row["local_generation_fraction"] == pytest.approx(1.0, abs=1e-6)
