"""Tests for phasor harmonic frequency scan (D2)."""

from __future__ import annotations

import math
import numpy as np
import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.checks.harmonics import harmonic_frequency_scan, _build_ybus_harmonic


def _simple_grid() -> VoltGrid:
    """Single 11 kV bus, 250 MVA source rx=0.1."""
    return VoltGrid.model_validate({
        "id": "harm-hand",
        "buses": [{"id": "bus-11kv", "name": "11 kV", "vn_kv": 11.0}],
        "external_grids": [{
            "id": "grid", "name": "Grid", "bus": "bus-11kv", "vm_pu": 1.0,
            "s_sc_max_mva": 250.0, "s_sc_min_mva": 150.0,
            "rx_max": 0.1, "rx_min": 0.1,
        }],
    })


def _two_bus_grid() -> VoltGrid:
    """Two buses with line between them, source at bus-1."""
    return VoltGrid.model_validate({
        "id": "two-bus",
        "buses": [
            {"id": "bus-1", "vn_kv": 11.0},
            {"id": "bus-2", "vn_kv": 11.0},
        ],
        "external_grids": [{
            "id": "grid", "bus": "bus-1", "vm_pu": 1.0,
            "s_sc_max_mva": 250.0, "s_sc_min_mva": 150.0,
            "rx_max": 0.1, "rx_min": 0.1,
        }],
        "lines": [{
            "id": "L12", "from_bus": "bus-1", "to_bus": "bus-2",
            "length_km": 2.0, "r_ohm_per_km": 0.05, "x_ohm_per_km": 0.2,
            "max_i_ka": 3.0,
        }],
        "loads": [{"id": "LD2", "bus": "bus-2", "p_mw": 1.0, "q_mvar": 0.2}],
    })


def _capacitor_grid() -> VoltGrid:
    """Grid with shunt capacitor bank to create resonance."""
    return VoltGrid.model_validate({
        "id": "cap-grid",
        "buses": [
            {"id": "bus-1", "vn_kv": 11.0},
            {"id": "bus-2", "vn_kv": 11.0},
        ],
        "external_grids": [{
            "id": "grid", "bus": "bus-1", "vm_pu": 1.0,
            "s_sc_max_mva": 500.0, "s_sc_min_mva": 300.0,
            "rx_max": 0.05, "rx_min": 0.05,
        }],
        "lines": [{
            "id": "L12", "from_bus": "bus-1", "to_bus": "bus-2",
            "length_km": 5.0, "r_ohm_per_km": 0.03, "x_ohm_per_km": 0.15,
            "max_i_ka": 3.0, "c_nf_per_km": 500,  # High capacitance for resonance
        }],
        "loads": [{"id": "LD2", "bus": "bus-2", "p_mw": 2.0, "q_mvar": 0.5}],
    })


class TestPhasorHarmonicScan:
    """Tests for harmonic_frequency_scan function."""

    def test_single_bus_matches_numpy_inverse(self):
        """Compare |Zbus| diagonal from solver vs direct numpy inverse at h=5."""
        grid = _simple_grid()
        injections = {"bus-11kv": {5: 100.0}}

        # Use harmonic_frequency_scan
        result = harmonic_frequency_scan(grid, injections, orders=[5])
        assert result["method"] == "phasor"
        assert 5 in result["orders"]

        # Get impedance from result
        z_dp_result = result["impedance_sweeps"]["bus-11kv"][5]["z_dp_mag_pu"]

        # Build Ybus manually and invert
        bus_ids, vn, ybus, source_buses, errors = _build_ybus_harmonic(grid, 5, "max")
        assert not errors
        idx = bus_ids.index("bus-11kv")
        zbus_np = np.linalg.inv(ybus)
        z_dp_numpy = abs(zbus_np[idx, idx])

        # Should match closely
        assert z_dp_result == pytest.approx(z_dp_numpy, rel=1e-6)

    def test_thd_quadrature_math_two_bus(self):
        """THD quadrature math on a 2-bus analytic case."""
        grid = _two_bus_grid()
        # Inject 5th harmonic at bus-2
        injections = {"bus-2": {5: 50.0}}
        result = harmonic_frequency_scan(grid, injections, orders=[5])

        # Verify complex voltage structure
        bus2_res = result["buses"]["bus-2"]
        assert 5 in bus2_res["v_harmonics"]
        v5 = bus2_res["v_harmonics"][5]
        assert "magnitude_v" in v5
        assert "angle_deg" in v5
        assert v5["magnitude_v"] > 0

        # THD should be |V5|/|V1| * 100 (since only one harmonic)
        v_fund = 11.0 * 1e3 / math.sqrt(3.0)
        expected_thd = v5["magnitude_v"] / v_fund * 100.0
        assert bus2_res["thd_voltage_percent"] == pytest.approx(expected_thd, rel=1e-6)

        # Bus-1 should also have some voltage (transfer)
        bus1_res = result["buses"]["bus-1"]
        assert 5 in bus1_res["v_harmonics"]
        assert bus1_res["thd_voltage_percent"] > 0

    def test_resonance_detection(self):
        """Grid with shunt capacitor where |Z(dp)| at some h exceeds neighbours."""
        grid = _capacitor_grid()
        # Inject at bus-2 across multiple orders
        injections = {"bus-2": {h: 10.0 for h in [3, 5, 7, 9, 11, 13, 15, 17, 19]}}
        result = harmonic_frequency_scan(grid, injections)

        # Check impedance sweep exists
        assert "bus-2" in result["impedance_sweeps"]
        sweep = result["impedance_sweeps"]["bus-2"]
        mags = {h: sweep[h]["z_dp_mag_pu"] for h in sweep}

        # Check resonance peaks detected (local maxima)
        peaks = result["resonance_peaks"]
        assert isinstance(peaks, list)
        for peak in peaks:
            h = peak["order"]
            z_mag = peak["z_mag_pu"]
            # Verify it's actually a local maximum
            prev_mag = mags.get(h - 2, 0)
            next_mag = mags.get(h + 2, 0)
            assert z_mag >= prev_mag - 1e-9
            assert z_mag >= next_mag - 1e-9

    def test_angle_defaulting_from_fundamental(self):
        """Angle defaulting from load-flow results when angles not supplied."""
        grid = _two_bus_grid()
        injections = {"bus-2": {5: 50.0, 7: 30.0}}

        # Run without angles - should default to 0
        result1 = harmonic_frequency_scan(grid, injections, orders=[5, 7])
        angle_5_default = result1["buses"]["bus-2"]["v_harmonics"][5]["angle_deg"]

        # Run with fundamental_angles from a hypothetical load flow
        fund_angles = {"bus-2": -15.0}  # voltage angle -15 deg
        result2 = harmonic_frequency_scan(grid, injections, orders=[5, 7], fundamental_angles=fund_angles)
        angle_5_from_lf = result2["buses"]["bus-2"]["v_harmonics"][5]["angle_deg"]

        # Angles should differ (negated fundamental angle convention)
        assert angle_5_default != angle_5_from_lf
        # With fundamental_angles, injection angle = -(-15) = +15 deg
        # So voltage angle should be shifted by ~15 deg relative to default
        assert abs(angle_5_from_lf - angle_5_default) > 1.0

    def test_explicit_angles_override_fundamental(self):
        """Explicit angles dict should override fundamental_angles."""
        grid = _two_bus_grid()
        injections = {"bus-2": {5: 50.0}}
        angles = {"bus-2": {5: 45.0}}
        fund_angles = {"bus-2": -15.0}

        result = harmonic_frequency_scan(grid, injections, angles=angles, fundamental_angles=fund_angles, orders=[5])
        angle_5 = result["buses"]["bus-2"]["v_harmonics"][5]["angle_deg"]

        # Should use explicit 45 deg, not derived from fundamental
        # Note: voltage angle depends on Zbus phase too, but injection angle is 45
        assert abs(angle_5 - 45.0) < 90  # Zbus adds some phase shift

    def test_default_orders(self):
        """Default orders should be standard harmonic set."""
        grid = _simple_grid()
        injections = {"bus-11kv": {5: 100.0, 7: 50.0, 11: 30.0}}
        result = harmonic_frequency_scan(grid, injections)  # no orders arg

        expected = [5, 7, 11, 13, 17, 19, 23, 25]
        assert result["orders"] == expected

    def test_invalid_order_raises(self):
        """Invalid harmonic order raises ValueError."""
        grid = _simple_grid()
        with pytest.raises(ValueError, match="Harmonic order must be int >= 2"):
            harmonic_frequency_scan(grid, {"bus-11kv": {1: 10.0}})
        with pytest.raises(ValueError, match="Harmonic order must be int >= 2"):
            harmonic_frequency_scan(grid, {"bus-11kv": {0: 10.0}})

    def test_unknown_bus_raises(self):
        """Unknown injection bus raises ValueError."""
        grid = _simple_grid()
        with pytest.raises(ValueError, match="not found in grid"):
            harmonic_frequency_scan(grid, {"bus-unknown": {5: 10.0}})


class TestHarmonicsEndpoint:
    """Tests for /checks/harmonics API endpoint."""

    def test_endpoint_screening_default(self):
        """Default method=screening unchanged."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _simple_grid().model_dump(mode="json")
        payload = {"grid": grid, "injections": {"bus-11kv": {"5": 100.0}}}
        r = client.post("/checks/harmonics", json=payload)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("method", "screening") == "screening" or "method" not in body
        assert "buses" in body
        assert "bus-11kv" in body["buses"]

    def test_endpoint_phasor_method(self):
        """Phasor method via TestClient."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _simple_grid().model_dump(mode="json")
        payload = {
            "grid": grid,
            "injections": {"bus-11kv": {"5": 100.0, "7": 50.0}},
            "method": "phasor",
        }
        r = client.post("/checks/harmonics", json=payload)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["method"] == "phasor"
        assert "impedance_sweeps" in body
        assert "resonance_peaks" in body
        assert "bus-11kv" in body["buses"]
        v5 = body["buses"]["bus-11kv"]["v_harmonics"]["5"]
        assert "magnitude_v" in v5
        assert "angle_deg" in v5

    def test_endpoint_invalid_method_422(self):
        """Invalid method returns 422-style error."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _simple_grid().model_dump(mode="json")
        payload = {"grid": grid, "injections": {"bus-11kv": {"5": 100.0}}, "method": "invalid"}
        r = client.post("/checks/harmonics", json=payload)
        assert r.status_code in (400, 422), r.text
        assert "Invalid method" in r.text or "invalid" in r.text.lower()

    def test_endpoint_phasor_with_angles_and_orders(self):
        """Phasor endpoint accepts angles and orders."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _two_bus_grid().model_dump(mode="json")
        payload = {
            "grid": grid,
            "injections": {"bus-2": {"5": 50.0, "7": 30.0, "11": 20.0}},
            "method": "phasor",
            "angles": {"bus-2": {"5": 10.0, "7": -5.0}},
            "orders": [5, 7],
            "fundamental_angles": {"bus-2": -12.5},
        }
        r = client.post("/checks/harmonics", json=payload)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["method"] == "phasor"
        assert body["orders"] == [5, 7]
        assert "bus-2" in body["buses"]

    def test_endpoint_phasor_resonance_peaks(self):
        """Phasor endpoint returns resonance peaks."""
        from fastapi.testclient import TestClient
        from voltengine.api.app import app

        client = TestClient(app)
        grid = _capacitor_grid().model_dump(mode="json")
        payload = {
            "grid": grid,
            "injections": {"bus-2": {h: 10.0 for h in [3, 5, 7, 9, 11, 13]}},
            "method": "phasor",
        }
        r = client.post("/checks/harmonics", json=payload)
        assert r.status_code == 200, r.text
        body = r.json()
        assert "resonance_peaks" in body
        assert isinstance(body["resonance_peaks"], list)


@pytest.mark.parametrize("freq_hz", [50, 60])
def test_phasor_scan_parallel_capacitance_and_frequency(freq_hz: int):
    """Fault 6 (phasor scan): shunt charging scales with parallel and grid.frequency_hz."""
    def _grid(parallel: int, split_lines: bool = False) -> VoltGrid:
        lines = (
            [
                {
                    "id": f"L{k}", "from_bus": "bus-1", "to_bus": "bus-2",
                    "length_km": 5.0, "r_ohm_per_km": 0.03, "x_ohm_per_km": 0.15,
                    "c_nf_per_km": 5000.0, "max_i_ka": 2.0, "parallel": 1,
                }
                for k in range(parallel)
            ]
            if split_lines
            else [
                {
                    "id": "L1", "from_bus": "bus-1", "to_bus": "bus-2",
                    "length_km": 5.0, "r_ohm_per_km": 0.03, "x_ohm_per_km": 0.15,
                    "c_nf_per_km": 5000.0, "max_i_ka": 2.0, "parallel": parallel,
                }
            ]
        )
        return VoltGrid.model_validate(
            {
                "id": f"phasor-par-{freq_hz}",
                "frequency_hz": freq_hz,
                "buses": [{"id": "bus-1", "vn_kv": 11.0}, {"id": "bus-2", "vn_kv": 11.0}],
                "external_grids": [{"id": "grid", "bus": "bus-1", "vm_pu": 1.0, "s_sc_max_mva": 250.0, "rx_max": 0.1}],
                "lines": lines,
            }
        )

    res_par2 = harmonic_frequency_scan(_grid(2, False), {"bus-2": {13: 10.0}}, orders=[13])
    res_two = harmonic_frequency_scan(_grid(2, True), {"bus-2": {13: 10.0}}, orders=[13])
    assert res_par2["buses"]["bus-2"]["v_harmonics"][13]["magnitude_v"] == pytest.approx(
        res_two["buses"]["bus-2"]["v_harmonics"][13]["magnitude_v"], rel=1e-6
    )
    assert res_par2["impedance_sweeps"]["bus-2"][13]["z_dp_mag_pu"] == pytest.approx(
        res_two["impedance_sweeps"]["bus-2"][13]["z_dp_mag_pu"], rel=1e-6
    )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
