"""ANSI C37.010 with VoltGrid v1.1 elements: hand calculations written out.

Base 100 MVA, prefault 1.0 pu, E/X unless stated. Utility: S''k given, R/X given.
"""

from __future__ import annotations

import math

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.ansi_c37010 import ansi_multiplying_factor, run_c37010_short_circuit

S = 100.0


def _ibase(kv: float) -> float:
    return S / (math.sqrt(3.0) * kv)


def _grid(**extra) -> VoltGrid:
    data = {
        "schema_version": "1.1",
        "id": "ansi-v11",
        "frequency_hz": 60,
        "buses": [{"id": "HV", "vn_kv": 115.0}, {"id": "MV", "vn_kv": 13.8}, {"id": "LV", "vn_kv": 4.16}],
        "external_grids": [{"id": "U", "bus": "HV", "s_sc_max_mva": 2000.0, "rx_max": 0.05}],
    }
    data.update(extra)
    return VoltGrid.model_validate(data)


_T3 = {
    "id": "T3", "hv_bus": "HV", "mv_bus": "MV", "lv_bus": "LV",
    "sn_hv_mva": 50.0, "sn_mv_mva": 30.0, "sn_lv_mva": 20.0,
    "vn_hv_kv": 115.0, "vn_mv_kv": 13.8, "vn_lv_kv": 4.16,
    "vk_hv_percent": 10.0, "vk_mv_percent": 8.0, "vk_lv_percent": 12.0,
    "vkr_hv_percent": 0.4, "vkr_mv_percent": 0.3, "vkr_lv_percent": 0.5,
}


def _star(z_hm: complex, z_ml: complex, z_hl: complex) -> tuple[complex, complex, complex]:
    return ((z_hm + z_hl - z_ml) / 2, (z_hm + z_ml - z_hl) / 2, (z_hl + z_ml - z_hm) / 2)


def _pair(vk: float, vkr: float, s_pair: float) -> complex:
    return complex(vkr / 100 * S / s_pair, math.sqrt(vk**2 - vkr**2) / 100 * S / s_pair)


def test_three_winding_star_series_path_separate_r_and_x():
    """Fault at MV, LV winding unloaded: Z = Z_utility + Z_h + Z_m, R and X reduced separately."""
    g = _grid(transformers3w=[_T3])
    res = run_c37010_short_circuit(g, include_motors=False, decrement_mode="remote")
    z_hm = _pair(10.0, 0.4, 30.0)   # HV-MV on min(50, 30)
    z_ml = _pair(8.0, 0.3, 20.0)    # MV-LV on min(30, 20)
    z_hl = _pair(12.0, 0.5, 20.0)   # HV-LV on min(50, 20)
    zh, zm, _ = _star(z_hm, z_ml, z_hl)
    xu = (S / 2000.0) / math.sqrt(1 + 0.05**2)
    x = xu + zh.imag + zm.imag
    r = 0.05 * xu + zh.real + zm.real
    b = res.buses["MV"]
    assert math.isclose(b.interrupting_x_pu, x, rel_tol=1e-9)
    assert math.isclose(b.interrupting_r_pu, r, rel_tol=1e-9)
    assert math.isclose(b.interrupting_ex_ka, _ibase(13.8) / x, rel_tol=1e-9)
    assert math.isclose(b.interrupting_xr, x / r, rel_tol=1e-9)


def test_open_three_winding_transformer_isolates_mv():
    g = _grid(
        transformers3w=[_T3],
        switches=[{"id": "SW", "bus": "HV", "element_type": "transformer3w", "element": "T3", "closed": False}],
    )
    res = run_c37010_short_circuit(g, include_motors=False)
    assert "MV" not in res.buses and "HV" in res.buses


def test_induction_motor_element_bracket_and_30_cycle_omission():
    """1500 hp (1.119 MW) motor at MV: X'' = (1/lrc) * S_base / S_rated; > 1000 hp: 1.0 / 1.5."""
    motor = {"id": "M1", "bus": "MV", "pn_mech_mw": 1.119, "cos_phi": 0.9, "efficiency_percent": 95.0,
             "lrc_pu": 6.0, "rx": 0.05}
    g = _grid(transformers3w=[_T3], motors=[motor])
    res = run_c37010_short_circuit(g, decrement_mode="remote")
    s_m = 1.119 / 0.95 / 0.9
    x_sub = (1 / 6.0) * S / s_m
    z_hm, z_ml, z_hl = _pair(10.0, 0.4, 30.0), _pair(8.0, 0.3, 20.0), _pair(12.0, 0.5, 20.0)
    zh, zm, _ = _star(z_hm, z_ml, z_hl)
    x_sys = (S / 2000.0) / math.sqrt(1 + 0.05**2) + zh.imag + zm.imag
    b = res.buses["MV"]
    par = lambda a, c: a * c / (a + c)  # noqa: E731
    assert math.isclose(b.momentary_x_pu, par(x_sys, 1.0 * x_sub), rel_tol=1e-9)
    assert math.isclose(b.interrupting_x_pu, par(x_sys, 1.5 * x_sub), rel_tol=1e-9)
    assert math.isclose(b.delayed_sym_ka, _ibase(13.8) / x_sys, rel_tol=1e-9)  # motor gone at 30 cycles
    m = [c for c in res.motors if c.load_id == "M1"][0]
    assert m.bracket == ">1000 hp" and math.isclose(m.xr, 20.0)


def test_synchronous_motor_one_and_one_and_a_half_and_machine_nacd():
    smotor = {"id": "SM", "bus": "MV", "kind": "synchronous", "pn_mech_mw": 4.0, "cos_phi": 1.0,
              "efficiency_percent": 100.0, "xdss_pu": 0.2, "rx": 0.025}
    g = _grid(transformers3w=[_T3], motors=[smotor])
    res = run_c37010_short_circuit(g)
    x_m = 0.2 * S / 4.0
    z_hm, z_ml, z_hl = _pair(10.0, 0.4, 30.0), _pair(8.0, 0.3, 20.0), _pair(12.0, 0.5, 20.0)
    zh, zm, _ = _star(z_hm, z_ml, z_hl)
    x_sys = (S / 2000.0) / math.sqrt(1 + 0.05**2) + zh.imag + zm.imag
    par = lambda a, c: a * c / (a + c)  # noqa: E731
    b = res.buses["MV"]
    assert math.isclose(b.momentary_x_pu, par(x_sys, x_m), rel_tol=1e-9)
    assert math.isclose(b.interrupting_x_pu, par(x_sys, 1.5 * x_m), rel_tol=1e-9)
    # Local machine on the faulted bus (no transformation): its share of the current is local.
    share_motor = x_sys / (x_sys + 1.5 * x_m)
    assert math.isclose(b.local_generation_fraction, share_motor, rel_tol=1e-9)


def test_generator_transient_reactance_only_in_30_cycle_network():
    gen = {"id": "G", "bus": "MV", "p_mw": 10.0, "sn_mva": 25.0, "xdss_pu": 0.15, "xdp_pu": 0.25}
    g = _grid(transformers3w=[_T3], generators=[gen])
    res = run_c37010_short_circuit(g)
    z_hm, z_ml, z_hl = _pair(10.0, 0.4, 30.0), _pair(8.0, 0.3, 20.0), _pair(12.0, 0.5, 20.0)
    zh, zm, _ = _star(z_hm, z_ml, z_hl)
    x_sys = (S / 2000.0) / math.sqrt(1 + 0.05**2) + zh.imag + zm.imag
    par = lambda a, c: a * c / (a + c)  # noqa: E731
    b = res.buses["MV"]
    assert math.isclose(b.interrupting_x_pu, par(x_sys, 0.15 * S / 25.0), rel_tol=1e-9)
    assert math.isclose(b.delayed_sym_ka, _ibase(13.8) / par(x_sys, 0.25 * S / 25.0), rel_tol=1e-9)


def test_two_phase_hand_calculation_is_sqrt3_over_2_times_three_phase():
    """2ph at MV (same T3 grid as the 3ph hand check): Z2=Z1, so every current
    magnitude is sqrt(3)/2 * the 3ph duty and X/R + MF are unchanged."""
    g = _grid(transformers3w=[_T3])
    res3 = run_c37010_short_circuit(g, fault="3ph", include_motors=False, decrement_mode="remote")
    res2 = run_c37010_short_circuit(g, fault="2ph", include_motors=False, decrement_mode="remote")
    scale = math.sqrt(3.0) / 2.0
    b3, b2 = res3.buses["MV"], res2.buses["MV"]
    # Analytic anchor: interrupting X network is the same series path as 3ph.
    z_hm = _pair(10.0, 0.4, 30.0)
    z_ml = _pair(8.0, 0.3, 20.0)
    z_hl = _pair(12.0, 0.5, 20.0)
    zh, zm, _ = _star(z_hm, z_ml, z_hl)
    xu = (S / 2000.0) / math.sqrt(1 + 0.05**2)
    x = xu + zh.imag + zm.imag
    assert math.isclose(b2.interrupting_ex_ka, scale * _ibase(13.8) / x, rel_tol=1e-9)
    for field in (
        "momentary_sym_ka", "momentary_ex_ka", "momentary_ez_ka",
        "momentary_asym_1_6_ka", "momentary_asym_exact_ka",
        "momentary_peak_exact_ka", "interrupting_sym_ka",
        "interrupting_ex_ka", "interrupting_ez_ka", "interrupting_asym_ka",
        "ith_ka", "delayed_sym_ka",
    ):
        assert math.isclose(getattr(b2, field), scale * getattr(b3, field), rel_tol=1e-12), field
    assert math.isclose(b2.momentary_xr, b3.momentary_xr, rel_tol=1e-12)
    assert math.isclose(b2.interrupting_xr, b3.interrupting_xr, rel_tol=1e-12)
    assert math.isclose(b2.delayed_xr, b3.delayed_xr, rel_tol=1e-12)
    assert math.isclose(b2.multiplying_factor, b3.multiplying_factor, rel_tol=1e-12)
    assert math.isclose(b2.nacd, b3.nacd, rel_tol=1e-12)


def test_two_phase_scaling_holds_for_complex_z_method():
    g = _grid(transformers3w=[_T3])
    kw = dict(include_motors=False, impedance_method="e_over_z_complex")
    res3 = run_c37010_short_circuit(g, fault="3ph", **kw)
    res2 = run_c37010_short_circuit(g, fault="2ph", **kw)
    scale = math.sqrt(3.0) / 2.0
    for bus_id in ("HV", "MV", "LV"):
        assert math.isclose(
            res2.buses[bus_id].interrupting_sym_ka,
            scale * res3.buses[bus_id].interrupting_sym_ka,
            rel_tol=1e-12,
        )
        assert math.isclose(
            res2.buses[bus_id].delayed_sym_ka,
            scale * res3.buses[bus_id].delayed_sym_ka,
            rel_tol=1e-12,
        )


def test_two_phase_multiplying_factor_uses_three_phase_curves():
    for xr in (2.0, 10.0, 40.0, 120.0):
        for cpt in (1.5, 3.0, 8.0):
            assert ansi_multiplying_factor(xr, contact_parting_cycles=cpt, fault="2ph") == \
                ansi_multiplying_factor(xr, contact_parting_cycles=cpt, fault="3ph")
            assert ansi_multiplying_factor(xr, contact_parting_cycles=cpt, fault="2ph", nacd=0.4) == \
                ansi_multiplying_factor(xr, contact_parting_cycles=cpt, fault="3ph", nacd=0.4)
