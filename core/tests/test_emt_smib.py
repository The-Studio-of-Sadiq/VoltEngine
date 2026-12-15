"""EMT SMIB validation (task_now Step 5): analytic δ0/period, steady-state
invariance, waveform checks, fault response with DC offset."""

import math

import numpy as np
import pytest

from voltengine.solvers.emt_smib import simulate_emt_smib

BASE = {
    "p0_pu": 0.8,
    "v_term_pu": 1.05,
    "v_inf_pu": 1.0,
    "x_pu": 0.4,
    "r_pu": 0.0,
    "xd": 1.8,
    "x_prime_pu": 0.3,
    "H": 5.0,
    "D": 1.0,
    "frequency_hz": 50.0,
}


def _arr(res, key):
    return np.asarray(res[key], dtype=float)


def test_steady_state_is_exact_equilibrium():
    res = simulate_emt_smib({**BASE, "r_pu": 0.01, "tf": 0.4, "dt": 0.00025})
    d = _arr(res, "delta_deg")
    o = _arr(res, "omega_pu")
    v = _arr(res, "v_term_pu")
    assert d.max() - d.min() < 0.05
    assert np.max(np.abs(o - 1.0)) < 1e-3
    assert np.max(np.abs(v - 1.05)) < 0.002


def test_delta0_matches_analytic_round_rotor():
    res = simulate_emt_smib({**BASE, "tf": 0.1, "dt": 0.00025})
    e_prime = res["initial"]["e_prime_pu"]
    x_tot = BASE["x_prime_pu"] + BASE["x_pu"]
    delta0_analytic = math.degrees(math.asin(BASE["p0_pu"] * x_tot / (e_prime * BASE["v_inf_pu"])))
    assert res["initial"]["delta0_deg"] == pytest.approx(delta0_analytic, abs=1.0)


def test_waveform_rms_and_peak():
    res = simulate_emt_smib({**BASE, "r_pu": 0.01, "tf": 0.5, "dt": 0.00025})
    t = _arr(res, "t")
    va = _arr(res, "va_pu")
    tail = va[t > 0.3]
    assert np.sqrt(np.mean(tail**2)) == pytest.approx(1.05, rel=0.02)
    assert np.max(np.abs(tail)) == pytest.approx(math.sqrt(2.0) * 1.05, rel=0.03)


def test_fault_response_matches_analytic_period():
    res = simulate_emt_smib(
        {
            **BASE,
            "tf": 2.0,
            "dt": 0.00025,
            "fault": {"t_on_s": 0.3, "t_off_s": 0.45, "rf_pu": 0.02},
        }
    )
    assert res["converged"]
    t = _arr(res, "t")
    d = _arr(res, "delta_deg")
    o = _arr(res, "omega_pu")
    v = _arr(res, "v_term_pu")
    ia = _arr(res, "ia_pu")

    during = (t >= 0.32) & (t <= 0.44)
    assert np.min(v[during]) < 0.35  # fault voltage dip
    # DC offset: first-cycle fault current peaks are asymmetric.
    window = ia[(t >= 0.3) & (t <= 0.34)]
    pos, neg = window.max(), -window.min()
    assert abs(pos - neg) / max(pos, neg) > 0.05

    assert d.max() - d[0] > 5.0  # accelerating swing
    assert np.max(np.abs(o[-50:])) > 0  # series present
    assert abs(o[-1] - 1.0) < 0.01  # resynchronised

    # Small-signal period after clearing (analytic, round rotor, E' const).
    e_prime = res["initial"]["e_prime_pu"]
    x_tot = BASE["x_prime_pu"] + BASE["x_pu"]
    delta0 = math.radians(res["initial"]["delta0_deg"])
    synchronising = e_prime * BASE["v_inf_pu"] / x_tot * math.cos(delta0)  # dPe/dδ (pu/rad)
    omega_n = math.sqrt(2 * math.pi * BASE["frequency_hz"] * synchronising / (2 * BASE["H"]))
    period_analytic = 2 * math.pi / omega_n
    seg_t, seg_d = t[t > 0.55], d[t > 0.55]
    # Smooth out the ~8 ms stator-transient ripple, then take local maxima
    # that dominate a ±0.2 s window (true swing peaks).
    kernel = np.ones(81) / 81.0
    sm = np.convolve(seg_d, kernel, mode="same")
    half = int(0.2 / 0.00025)
    peaks = [
        seg_t[k]
        for k in range(1, len(sm) - 1)
        if sm[k] > sm[k - 1] and sm[k] >= sm[k + 1] and sm[k] >= np.max(sm[max(0, k - half): k + half + 1])
    ]
    assert len(peaks) >= 2
    period_measured = float(np.mean(np.diff(peaks)))
    assert period_measured == pytest.approx(period_analytic, rel=0.25)


def test_input_validation():
    with pytest.raises(ValueError, match="cannot exceed"):
        simulate_emt_smib({**BASE, "x_prime_pu": 2.0, "xd": 1.8})
    with pytest.raises(ValueError, match="rf_pu"):
        simulate_emt_smib({**BASE, "fault": {"t_on_s": 0.1, "t_off_s": 0.2, "rf_pu": -0.1}})
    with pytest.raises(ValueError, match="steps"):
        simulate_emt_smib({**BASE, "tf": 1.0, "dt": 1e-6})


def test_emt_via_api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from voltengine.api.app import app

    body = TestClient(app).post(
        "/studies/emt-smib",
        json={"params": {**BASE, "tf": 0.3, "dt": 0.00025,
                         "fault": {"t_on_s": 0.1, "t_off_s": 0.2, "rf_pu": 0.05}}},
    ).json()
    assert body["study"] == "emt_smib"
    assert body["converged"]
    assert len(body["t"]) == len(body["va_pu"]) > 100
