"""Registry of published validation corpus cases (Corpus v1)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

StudyKind = Literal[
    "load_flow",
    "short_circuit_iec",
    "short_circuit_ansi",
    "ansi_mf_sweep",
    "arc_flash",
    "hand_check",
    "consistency",
    "reliability",
]

VALIDATION_DIR = Path(__file__).resolve().parent
REFERENCES_DIR = VALIDATION_DIR / "references"
FACTORY_PSSE_DEFAULTS_REFERENCE = REFERENCES_DIR / "factory_sc_3ph_psse_defaults.json"
REPO_ROOT = Path(__file__).resolve().parents[4]
SAVNW_RAW_PATH = REPO_ROOT / "core" / "tests" / "fixtures" / "savnw.raw"
FACTORY_GRID_PATH = REPO_ROOT / "examples" / "factory_substation.volt.json"
TRAFO3W_GRID_PATH = REPO_ROOT / "core" / "tests" / "fixtures" / "trafo3w_mini.volt.json"


@dataclass(frozen=True)
class ValidationCase:
    """One registered validation benchmark comparing VoltEngine to an external reference."""

    id: str
    title: str
    study: StudyKind
    grid_factory: Callable[[], Any] | None
    reference_file: Path | None
    reference_source: str
    compared_quantities: tuple[str, ...]
    tolerances: dict[str, dict[str, float]]
    slack_bus: str | None = None
    psse_source_kind: str = "raw_export"
    notes: str = ""
    known_diagnosis: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def has_reference(self) -> bool:
        """True if no external reference file is needed or the reference JSON exists."""
        return self.reference_file is None or self.reference_file.is_file()


def load_savnw_grid():
    """Load the 23-bus PSS(R)E savnw RAW fixture into VoltGrid."""
    from voltengine.solvers.raw_import import load_raw_file

    grid, _info = load_raw_file(SAVNW_RAW_PATH, grid_id="savnw", name="PSS/E savnw")
    return grid


def load_savnw_sc_grid():
    """Load savnw RAW with cos_phi=1.0 on all generators to match PSS/E without .iec data."""
    grid = load_savnw_grid()
    for gen in grid.generators:
        gen.cos_phi = 1.0
    return grid


def load_trafo3w_grid():
    from voltengine.cgm.models import VoltGrid

    return VoltGrid.model_validate(json.loads(TRAFO3W_GRID_PATH.read_text(encoding="utf-8")))


def load_factory_grid():
    """Load the 11/0.4 kV factory substation example into VoltGrid."""
    from voltengine.cgm.models import VoltGrid

    return VoltGrid.model_validate(json.loads(FACTORY_GRID_PATH.read_text(encoding="utf-8")))


def load_factory_sc_grid():
    """Load factory substation with PV out of service for aligned PSS/E SC comparison."""
    grid = load_factory_grid()
    for sg in grid.static_generators:
        sg.in_service = False
    return grid


def with_typical_sc_data(grid):
    """Return a copy of ``grid`` with typical IEC 60909 SC data added where missing.

    Applied identically for VoltEngine and PSS(R)E exports:
    - generators: ``xdss_pu=0.2``, ``cos_phi=0.85``, ``rdss_ohm`` from ``X/R=20``
      (and ``vn_kv`` from connected bus if unset)
    - external grids: ``s_sc_max_mva=1000``, ``s_sc_min_mva=1000``, ``rx_max=0.1``, ``rx_min=0.1``
    """
    copy = grid.model_copy(deep=True)
    bus_vn = {bus.id: float(bus.vn_kv) for bus in copy.buses}
    for ext in copy.external_grids:
        if ext.s_sc_max_mva is None:
            ext.s_sc_max_mva = 1000.0
        if ext.s_sc_min_mva is None:
            ext.s_sc_min_mva = float(ext.s_sc_max_mva)
        if ext.rx_max is None:
            ext.rx_max = 0.1
        if ext.rx_min is None:
            ext.rx_min = float(ext.rx_max)
    for gen in copy.generators:
        if gen.vn_kv is None:
            gen.vn_kv = bus_vn[gen.bus]
        if gen.xdss_pu is None:
            gen.xdss_pu = 0.2
        if gen.cos_phi is None:
            gen.cos_phi = 0.85
        if gen.rdss_ohm is None:
            z_x_ohm = float(gen.xdss_pu) * (float(gen.vn_kv) ** 2) / float(gen.sn_mva)
            gen.rdss_ohm = z_x_ohm / 20.0
    return copy


def _ieee_lf_factory(name: str) -> Callable[[], Any]:
    def factory():
        from voltengine.benchmarks import load_benchmark

        return load_benchmark(name)

    return factory


def _ieee_sc_factory(name: str) -> Callable[[], Any]:
    def factory():
        from voltengine.benchmarks import load_benchmark

        return with_typical_sc_data(load_benchmark(name, ratings=False))

    return factory


def _ieee_unbalanced_factory(name: str) -> Callable[[], Any]:
    """IEEE case with aligned typical positive/zero sequence data."""
    def factory():
        grid = _ieee_sc_factory(name)()
        for line in grid.lines:
            line.r0_ohm_per_km = 3.0 * line.r_ohm_per_km
            line.x0_ohm_per_km = 3.0 * line.x_ohm_per_km
            line.c0_nf_per_km = line.c_nf_per_km
        for trafo in grid.transformers:
            trafo.vk0_percent = trafo.vk_percent
            trafo.vkr0_percent = trafo.vkr_percent
            trafo.vector_group = "YNd11"
        for ext in grid.external_grids:
            ext.x0x_max = 1.0
            ext.r0x0_max = 0.1
        return grid
    return factory


def _savnw_2ph_factory():
    grid = load_savnw_sc_grid()
    # RAW fixture's positive sequence gives pandapower's negative sequence (Z2=Z1).
    return grid


def _factory_unbalanced_factory():
    grid = load_factory_sc_grid()
    return grid


def load_tr60909_4_grid():
    """IEC TR 60909-4 high-voltage test network (2000 ed. clause 6 / 2021 ed. clause 9).

    Equipment data per TR 60909-4 Table 7 as reproduced by DIgSILENT's
    IEC comparison report; topology per the TR circuit diagram (fault
    locations are busbars 1-8; ``bus-h`` is T3's separate 30 kV LV busbar,
    ``bus-hg1``/``bus-hg2`` the generator terminals, ``bus-t5lv``/``bus-t6lv``
    the unused LV windings of T5/T6). Reactor R1 (XR1 = 22 ohm) is the HV
    neutral earthing reactance of T1. Cross-checked against pandapower's
    ``test_iec60909_4`` network build.
    """
    from voltengine.cgm.models import VoltGrid

    sqrt3 = 1.7320508075688772
    q1_s_sc = 38.0 * 380.0 * sqrt3
    q2_s_sc = 16.0 * 110.0 * sqrt3

    def line(ident, from_bus, to_bus, length_km, r, x, r0, x0, kind="overhead"):
        return {
            "id": ident, "from_bus": from_bus, "to_bus": to_bus, "kind": kind,
            "length_km": length_km, "r_ohm_per_km": r, "x_ohm_per_km": x,
            "c_nf_per_km": 0.0, "max_i_ka": 10.0,
            "r0_ohm_per_km": r0, "x0_ohm_per_km": x0, "c0_nf_per_km": 0.0,
        }

    def trafo3w(ident, hv, mv, lv, vector_group, sn=(350.0, 350.0, 50.0),
                vn=(400.0, 120.0, 30.0), vk=(21.0, 7.0, 10.0), vkr=(0.26, 0.16, 0.16),
                vk0=(44.1, 6.299627, 6.299627), vkr0=(0.26, 0.03714286, 0.03714286),
                tap_step_percent=0.0):
        return {
            "id": ident, "hv_bus": hv, "mv_bus": mv, "lv_bus": lv,
            "sn_hv_mva": sn[0], "sn_mv_mva": sn[1], "sn_lv_mva": sn[2],
            "vn_hv_kv": vn[0], "vn_mv_kv": vn[1], "vn_lv_kv": vn[2],
            "vk_hv_percent": vk[0], "vk_mv_percent": vk[1], "vk_lv_percent": vk[2],
            "vkr_hv_percent": vkr[0], "vkr_mv_percent": vkr[1], "vkr_lv_percent": vkr[2],
            "vk0_hv_percent": vk0[0], "vk0_mv_percent": vk0[1], "vk0_lv_percent": vk0[2],
            "vkr0_hv_percent": vkr0[0], "vkr0_mv_percent": vkr0[1], "vkr0_lv_percent": vkr0[2],
            "vector_group": vector_group,
            "tap_min": -10, "tap_max": 10, "tap_pos": 0,
            "tap_step_percent": tap_step_percent,
        }

    return VoltGrid.model_validate({
        "schema_version": "1.1",
        "id": "tr60909-4-test-network",
        "name": "IEC TR 60909-4 HV test network",
        "frequency_hz": 50,
        "sn_mva": 1.0,
        "buses": [
            {"id": "bus-1", "vn_kv": 380.0},
            {"id": "bus-2", "vn_kv": 110.0},
            {"id": "bus-3", "vn_kv": 110.0},
            {"id": "bus-4", "vn_kv": 110.0},
            {"id": "bus-5", "vn_kv": 110.0},
            {"id": "bus-6", "vn_kv": 10.0},
            {"id": "bus-7", "vn_kv": 10.0},
            {"id": "bus-8", "vn_kv": 30.0},
            {"id": "bus-h", "vn_kv": 30.0},
            {"id": "bus-hg1", "vn_kv": 21.0},
            {"id": "bus-hg2", "vn_kv": 10.5},
            {"id": "bus-t5lv", "vn_kv": 10.5},
            {"id": "bus-t6lv", "vn_kv": 10.5},
        ],
        "external_grids": [
            {"id": "q1", "bus": "bus-1", "s_sc_max_mva": q1_s_sc,
             "s_sc_min_mva": q1_s_sc / 10.0, "rx_max": 0.1, "rx_min": 0.1,
             "x0x_max": 3.0, "r0x0_max": 0.15},
            {"id": "q2", "bus": "bus-5", "s_sc_max_mva": q2_s_sc,
             "s_sc_min_mva": q2_s_sc / 10.0, "rx_max": 0.1, "rx_min": 0.1,
             "x0x_max": 3.3, "r0x0_max": 0.2},
        ],
        "generators": [
            {"id": "g1", "bus": "bus-hg1", "p_mw": 127.5, "sn_mva": 150.0,
             "vn_kv": 21.0, "xdss_pu": 0.14, "rdss_ohm": 0.002, "cos_phi": 0.85,
             "tags": {"power_station_trafo": "t1", "pg_percent": "0"}},
            {"id": "g2", "bus": "bus-hg2", "p_mw": 90.0, "sn_mva": 100.0,
             "vn_kv": 10.5, "xdss_pu": 0.16, "rdss_ohm": 0.005, "cos_phi": 0.9,
             "tags": {"power_station_trafo": "t2", "pg_percent": "7.5"}},
            {"id": "g3", "bus": "bus-6", "p_mw": 0.0, "sn_mva": 10.0,
             "vn_kv": 10.5, "xdss_pu": 0.1, "rdss_ohm": 0.018, "cos_phi": 0.8,
             "tags": {"pg_percent": "0"}},
        ],
        "transformers": [
            {"id": "t1", "hv_bus": "bus-4", "lv_bus": "bus-hg1", "sn_mva": 150.0,
             "vn_hv_kv": 115.0, "vn_lv_kv": 21.0, "vk_percent": 16.0, "vkr_percent": 0.5,
             "vk0_percent": 15.2, "vkr0_percent": 0.5, "vector_group": "YNd5",
             "shift_degree": 150.0,
             "tags": {"power_station_unit": "true", "oltc": "true", "pt_percent": "12",
                      "xn_ohm": "22", "mag0_percent": "10000", "si0_hv_partial": "0.5"}},
            {"id": "t2", "hv_bus": "bus-3", "lv_bus": "bus-hg2", "sn_mva": 100.0,
             "vn_hv_kv": 120.0, "vn_lv_kv": 10.5, "vk_percent": 12.0, "vkr_percent": 0.5,
             "vk0_percent": 12.0, "vkr0_percent": 0.5, "vector_group": "Yd5",
             "shift_degree": 150.0,
             "tags": {"power_station_unit": "true", "mag0_percent": "10000",
                      "si0_hv_partial": "0.5"}},
        ],
        "transformers3w": [
            trafo3w("t3", "bus-1", "bus-2", "bus-h", "YNyd", tap_step_percent=0.1),
            trafo3w("t4", "bus-1", "bus-2", "bus-8", "Yynd", tap_step_percent=0.1),
            trafo3w("t5", "bus-5", "bus-6", "bus-t5lv", "Yyd", sn=(31.5, 31.5, 31.5),
                    vn=(115.0, 10.5, 10.5), vk=(12.0, 12.0, 12.0), vkr=(0.5, 0.5, 0.5),
                    vk0=(12.0, 12.0, 12.0), vkr0=(0.5, 0.5, 0.5)),
            trafo3w("t6", "bus-5", "bus-6", "bus-t6lv", "Yynd", sn=(31.5, 31.5, 31.5),
                    vn=(115.0, 10.5, 10.5), vk=(12.0, 12.0, 12.0), vkr=(0.5, 0.5, 0.5),
                    vk0=(12.0, 12.0, 12.0), vkr0=(0.5, 0.5, 0.5)),
        ],
        "motors": [
            {"id": "m1", "bus": "bus-7", "pn_mech_mw": 5.0, "vn_kv": 10.0,
             "cos_phi": 0.88, "efficiency_percent": 97.5, "lrc_pu": 5.0,
             "rx": 0.1, "poles": 2},
            {"id": "m2a", "bus": "bus-7", "pn_mech_mw": 2.0, "vn_kv": 10.0,
             "cos_phi": 0.89, "efficiency_percent": 96.8, "lrc_pu": 5.2,
             "rx": 0.1, "poles": 4},
            {"id": "m2b", "bus": "bus-7", "pn_mech_mw": 2.0, "vn_kv": 10.0,
             "cos_phi": 0.89, "efficiency_percent": 96.8, "lrc_pu": 5.2,
             "rx": 0.1, "poles": 4},
        ],
        "lines": [
            line("l1", "bus-2", "bus-3", 20.0, 0.12, 0.39, 0.32, 1.26),
            line("l2", "bus-3", "bus-4", 10.0, 0.12, 0.39, 0.32, 1.26),
            line("l3a", "bus-2", "bus-5", 5.0, 0.12, 0.39, 0.52, 1.86),
            line("l3b", "bus-2", "bus-5", 5.0, 0.12, 0.39, 0.52, 1.86),
            line("l4", "bus-5", "bus-3", 10.0, 0.096, 0.388, 0.22, 1.1),
            line("l5", "bus-5", "bus-4", 15.0, 0.12, 0.386, 0.22, 1.1),
            line("l6", "bus-6", "bus-7", 1.0, 0.082, 0.086, 0.082, 0.086, kind="cable"),
        ],
    })


def _ansi_3w_transformer() -> dict:
    return {
        "id": "t3", "hv_bus": "bus-hv", "mv_bus": "bus-mv", "lv_bus": "bus-lv",
        "sn_hv_mva": 50.0, "sn_mv_mva": 30.0, "sn_lv_mva": 20.0,
        "vn_hv_kv": 115.0, "vn_mv_kv": 13.8, "vn_lv_kv": 4.16,
        "vk_hv_percent": 10.0, "vk_mv_percent": 8.0, "vk_lv_percent": 12.0,
        "vkr_hv_percent": 0.4, "vkr_mv_percent": 0.3, "vkr_lv_percent": 0.5,
    }


def load_ansi_3w_grid():
    """Three-winding transformer ANSI grid: utility -> 3W trafo (115/13.8/4.16 kV, 60 Hz)."""
    from voltengine.cgm.models import VoltGrid

    return VoltGrid.model_validate({
        "schema_version": "1.1", "id": "ansi-3w", "frequency_hz": 60, "sn_mva": 100.0,
        "buses": [
            {"id": "bus-hv", "vn_kv": 115.0},
            {"id": "bus-mv", "vn_kv": 13.8},
            {"id": "bus-lv", "vn_kv": 4.16},
        ],
        "external_grids": [{
            "id": "u", "bus": "bus-hv", "s_sc_max_mva": 2000.0, "s_sc_min_mva": 2000.0,
            "rx_max": 0.05, "rx_min": 0.05, "x0x_max": 1.0, "r0x0_max": 0.1,
        }],
        "transformers3w": [_ansi_3w_transformer()],
    })


def load_ansi_motor_grid():
    """Motor ANSI grid (all 13.8 kV, 60 Hz): utility + 1500 hp induction motor
    + synchronous motor, the latter two on separate buses joined by lines."""
    from voltengine.cgm.models import VoltGrid

    def line(ident, from_bus, to_bus):
        return {
            "id": ident, "from_bus": from_bus, "to_bus": to_bus, "length_km": 1.0,
            "r_ohm_per_km": 0.009522, "x_ohm_per_km": 0.095220, "c_nf_per_km": 0.0,
            "max_i_ka": 1.0, "r0_ohm_per_km": 0.009522, "x0_ohm_per_km": 0.095220,
            "c0_nf_per_km": 0.0,
        }

    return VoltGrid.model_validate({
        "schema_version": "1.1", "id": "ansi-motors", "frequency_hz": 60, "sn_mva": 100.0,
        "buses": [
            {"id": "bus-utility", "vn_kv": 13.8},
            {"id": "bus-indmt", "vn_kv": 13.8},
            {"id": "bus-synmt", "vn_kv": 13.8},
        ],
        "external_grids": [{
            "id": "u", "bus": "bus-utility", "s_sc_max_mva": 500.0, "s_sc_min_mva": 500.0,
            "rx_max": 1.0 / 15.0, "rx_min": 1.0 / 15.0, "x0x_max": 1.0, "r0x0_max": 0.1,
        }],
        "lines": [
            line("l1", "bus-utility", "bus-indmt"),
            line("l2", "bus-indmt", "bus-synmt"),
        ],
        "motors": [
            {"id": "m-ind", "bus": "bus-indmt", "pn_mech_mw": 1.119, "vn_kv": 13.8,
             "cos_phi": 0.9, "efficiency_percent": 95.0, "lrc_pu": 6.0, "rx": 0.05},
            {"id": "m-syn", "bus": "bus-synmt", "kind": "synchronous", "pn_mech_mw": 3.42,
             "vn_kv": 13.8, "cos_phi": 0.9, "efficiency_percent": 95.0, "xdss_pu": 0.2, "rx": 0.025},
        ],
    })


def load_ansi_30cycle_grid():
    """30-cycle (delayed network) grid: 3W trafo + synchronous generator at MV
    with distinct X''d (0.15) and X'd (0.25)."""
    from voltengine.cgm.models import VoltGrid

    return VoltGrid.model_validate({
        "schema_version": "1.1", "id": "ansi-30cycle", "frequency_hz": 60, "sn_mva": 100.0,
        "buses": [
            {"id": "bus-hv", "vn_kv": 115.0},
            {"id": "bus-mv", "vn_kv": 13.8},
            {"id": "bus-lv", "vn_kv": 4.16},
        ],
        "external_grids": [{
            "id": "u", "bus": "bus-hv", "s_sc_max_mva": 2000.0, "s_sc_min_mva": 2000.0,
            "rx_max": 0.05, "rx_min": 0.05, "x0x_max": 1.0, "r0x0_max": 0.1,
        }],
        "transformers3w": [_ansi_3w_transformer()],
        "generators": [{
            "id": "g", "bus": "bus-mv", "p_mw": 10.0, "sn_mva": 25.0, "vn_kv": 13.8,
            "xdss_pu": 0.15, "xdp_pu": 0.25, "rdss_ohm": 0.014283, "cos_phi": 0.9,
        }],
    })


def load_rbts_grid():
    """RBTS Bus 2 distribution system (Allan et al. 1991), configuration C3.

    11 kV source bus with four radial feeders (22 load points, 1908 customers,
    12.291 MW average). Laterals are fused, main sections separated by
    disconnectors, and normally-open ties join the F1-F2 and F3-F4 ends.
    LP8/LP9 are small users without load-point transformers, per Allan et al.
    Fuses are modelled as CBs: the reliability solver has no fuse kind, and a
    CB at the lateral head gives the same protection zone.
    """
    from voltengine.cgm.models import VoltGrid

    # Allan et al. section lengths (km), sections numbered 1..36 in diagram
    # order (per feeder: main section, then that node's laterals, ...).
    sec_len = {
        1: 0.75, 2: 0.60, 3: 0.80, 4: 0.75, 5: 0.80, 6: 0.60, 7: 0.75, 8: 0.80,
        9: 0.75, 10: 0.60, 11: 0.80, 12: 0.75, 13: 0.80, 14: 0.60, 15: 0.80, 16: 0.75,
        17: 0.60, 18: 0.80, 19: 0.75, 20: 0.80, 21: 0.60, 22: 0.75, 23: 0.80, 24: 0.75,
        25: 0.60, 26: 0.80, 27: 0.75, 28: 0.60, 29: 0.75, 30: 0.60, 31: 0.80, 32: 0.75,
        33: 0.80, 34: 0.60, 35: 0.75, 36: 0.80,
    }
    line_rel = {"failure_rate_per_km_year": 0.065, "repair_time_h": 5.0, "switching_time_h": 1.0}

    def line(eid, a, b, sec):
        return {"id": eid, "from_bus": a, "to_bus": b, "length_km": sec_len[sec],
                "r_ohm_per_km": 0.14, "x_ohm_per_km": 0.412, "max_i_ka": 10.0,
                "reliability": dict(line_rel)}

    # (main sections [(id, from, to, sec)], laterals [(lp, node, sec)]) per feeder
    feeders = {
        "f1": ([("ml1", "bus-src", "n1", 1), ("ml2", "n1", "n2", 4),
                ("ml3", "n2", "n3", 7), ("ml4", "n3", "n4", 10)],
               [(1, "n1", 2), (2, "n1", 3), (3, "n2", 5), (4, "n2", 6),
                (5, "n3", 8), (6, "n3", 9), (7, "n4", 11)]),
        "f2": ([("ml5", "bus-src", "g1", 12), ("ml6", "g1", "g2", 14)],
               [(8, "g1", 13), (9, "g2", 15)]),
        "f3": ([("ml7", "bus-src", "m1", 16), ("ml8", "m1", "m2", 18),
                ("ml9", "m2", "m3", 21), ("ml10", "m3", "m4", 24)],
               [(10, "m1", 17), (11, "m2", 19), (12, "m2", 20), (13, "m3", 22),
                (14, "m3", 23), (15, "m4", 25)]),
        "f4": ([("ml11", "bus-src", "k1", 26), ("ml12", "k1", "k2", 29),
                ("ml13", "k2", "k3", 32), ("ml14", "k3", "k4", 34)],
               [(16, "k1", 27), (17, "k1", 28), (18, "k2", 30), (19, "k2", 31),
                (20, "k3", 33), (21, "k4", 35), (22, "k4", 36)]),
    }
    # (average load MW, customers) per load point, Allan et al.
    lp_data = {
        1: (0.535, 210), 2: (0.535, 210), 3: (0.535, 210), 4: (0.566, 1),
        5: (0.566, 1), 6: (0.454, 10), 7: (0.454, 10), 8: (1.0, 1), 9: (1.15, 1),
        10: (0.535, 210), 11: (0.535, 210), 12: (0.45, 200), 13: (0.566, 1),
        14: (0.566, 1), 15: (0.454, 10), 16: (0.454, 10), 17: (0.45, 200),
        18: (0.45, 200), 19: (0.45, 200), 20: (0.566, 1), 21: (0.566, 1),
        22: (0.454, 10),
    }

    buses = [{"id": "bus-src", "vn_kv": 11.0}]
    for mains, _lats in feeders.values():
        for _eid, a, b, _sec in mains:
            for n in (a, b):
                if n != "bus-src" and all(x["id"] != n for x in buses):
                    buses.append({"id": n, "vn_kv": 11.0})
    for i in range(1, 23):
        buses.append({"id": f"bus-lp{i}", "vn_kv": 11.0 if i in (8, 9) else 0.415})
        if i not in (8, 9):
            buses.append({"id": f"bus-dt{i}", "vn_kv": 11.0})

    lines: list[dict] = []
    transformers: list[dict] = []
    loads: list[dict] = []
    switches: list[dict] = []
    for _f, (mains, laterals) in feeders.items():
        for eid, a, b, sec in mains:
            lines.append(line(eid, a, b, sec))
        for lp_no, node_bus, sec in laterals:
            dt_bus = f"bus-dt{lp_no}" if lp_no not in (8, 9) else f"bus-lp{lp_no}"
            lines.append(line(f"lat{lp_no}", node_bus, dt_bus, sec))
            switches.append({"id": f"fuse{lp_no}", "kind": "CB", "bus": node_bus,
                             "element_type": "line", "element": f"lat{lp_no}"})
            if lp_no not in (8, 9):
                transformers.append({
                    "id": f"dt{lp_no}", "hv_bus": dt_bus, "lv_bus": f"bus-lp{lp_no}",
                    "sn_mva": 2.0, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
                    "vk_percent": 4.0, "vkr_percent": 1.0,
                    "reliability": {"failure_rate_per_year": 0.015,
                                    "repair_time_h": 200.0, "switching_time_h": 1.0},
                })
            avg_mw, cust = lp_data[lp_no]
            loads.append({"id": f"lp{lp_no}", "bus": f"bus-lp{lp_no}", "p_mw": avg_mw,
                          "q_mvar": avg_mw * 0.4843, "customers": cust})
    # Feeder-head breakers and main-feeder disconnectors (C3).
    for eid, a, _b, _sec in [m for mains, _l in feeders.values() for m in mains]:
        if a == "bus-src":
            switches.append({"id": f"cb-{eid}", "kind": "CB", "bus": a,
                             "element_type": "line", "element": eid})
        else:
            switches.append({"id": f"ds-{eid}", "kind": "DS", "bus": a,
                             "element_type": "line", "element": eid})
    # Normally-open ties between feeder ends (failure rate zero: switch only).
    for eid, a, b in (("tie12", "n4", "g2"), ("tie34", "m4", "k4")):
        lines.append({"id": eid, "from_bus": a, "to_bus": b, "length_km": 0.6,
                      "r_ohm_per_km": 0.14, "x_ohm_per_km": 0.412, "max_i_ka": 10.0,
                      "reliability": {"failure_rate_per_year": 0.0,
                                      "repair_time_h": 5.0, "switching_time_h": 1.0}})
        switches.append({"id": f"ts-{eid}", "kind": "DS", "bus": a,
                         "element_type": "line", "element": eid, "closed": False})

    return VoltGrid.model_validate({
        "schema_version": "1.1", "id": "rbts-bus2", "frequency_hz": 50, "sn_mva": 20.0,
        "buses": buses,
        "external_grids": [{
            "id": "src", "bus": "bus-src", "s_sc_max_mva": 1000.0, "s_sc_min_mva": 1000.0,
            "rx_max": 0.1, "rx_min": 0.1, "x0x_max": 1.0, "r0x0_max": 0.1,
        }],
        "lines": lines,
        "transformers": transformers,
        "loads": loads,
        "switches": switches,
    })


_LF_TOLERANCES = {"vm_pu": {"abs": 1e-3}, "va_degree": {"abs": 0.05}}
_SC_TOLERANCES = {"ikss_ka": {"rel": 0.02}}
_ANSI_TOLERANCES = {
    "symm_ka": {"rel": 0.005},
    "xr": {"abs": 0.02, "rel": 0.005},
    "mf": {"abs": 0.003},
    "asym_ka": {"rel": 0.005},
}
_ANSI_1PH_TOLERANCES = {
    "lg_symm_ka": {"rel": 0.005},
    "lg_xr": {"abs": 0.02, "rel": 0.005},
    "lg_mf": {"abs": 0.003},
    "lg_asym_ka": {"rel": 0.005},
}
_ANSI_PSSE_SETTINGS = {
    "fault": "3ph",
    "impedance_method": "e_over_z",
    "decrement_mode": "local",
    "basis": "total",
    "contact_parting_s": 0.05,
    "prefault_voltage_pu": 1.0,
    "include_motors": False,
    "branch_xr_default": 40.0,
    "machine_xr_default": 80.0,
}

CASES: tuple[ValidationCase, ...] = (
    ValidationCase(
        id="savnw_lf",
        title="PSS/E savnw 23-bus AC load flow",
        study="load_flow",
        grid_factory=load_savnw_grid,
        reference_file=REFERENCES_DIR / "savnw_lf.json",
        reference_source="PSS/E Xplore 36.7.1 FNSL on savnw.sav (23 buses, slack bus-3011)",
        compared_quantities=("vm_pu", "va_degree"),
        tolerances=_LF_TOLERANCES,
        slack_bus="bus-3011",
        psse_source_kind="savnw",
    ),
    ValidationCase(
        id="ieee14_psse_lf",
        title="IEEE 14-bus AC load flow vs PSS/E (RAW round-trip)",
        study="load_flow",
        grid_factory=_ieee_lf_factory("ieee14"),
        reference_file=REFERENCES_DIR / "ieee14_psse_lf.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 FNSL on RAW v36 exported by VoltEngine from pandapower ieee14 "
            "(tools/psse_oracle/psse_run.py --raw-in --flows); second PSS/E LF network after savnw"
        ),
        compared_quantities=("vm_pu", "va_degree"),
        tolerances=_LF_TOLERANCES,
        slack_bus="bus-0",
        psse_source_kind="ieee14",
    ),
    ValidationCase(
        id="savnw_sc_3ph",
        title="PSS/E savnw 23-bus IEC 60909 3ph SC (max)",
        study="short_circuit_iec",
        grid_factory=load_savnw_sc_grid,
        reference_file=REFERENCES_DIR / "savnw_sc_3ph.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 IECS on savnw.sav "
            "(cfactor=0, genxop=0, tpunty=1, lnchrg=1, shntop=1, loadop=2); "
            "VoltEngine uses cos_phi=1.0 for all generators (matching PSS/E without .iec machine data)"
        ),
        compared_quantities=("ikss_ka",),
        tolerances=_SC_TOLERANCES,
        psse_source_kind="savnw",
        extra={"psse_iecs_options": {"tpunty": 1}},
    ),
    ValidationCase(
        id="trafo3w_lf",
        title="Three-winding transformer (150 deg LV winding) AC load flow",
        study="load_flow",
        grid_factory=load_trafo3w_grid,
        reference_file=REFERENCES_DIR / "trafo3w_lf.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 FNSL on RAW exported by VoltEngine (CZ=2 pair impedances, "
            "CW=2 winding kV, ANG3=-150); started from the exported shift-consistent angles "
            "because a flat start does not converge across the 150 deg winding"
        ),
        compared_quantities=("vm_pu", "va_degree"),
        tolerances=_LF_TOLERANCES,
        slack_bus="HV",
        extra={"psse_no_flat": True},
    ),
    ValidationCase(
        id="ieee14_lf",
        title="IEEE 14-bus AC load flow",
        study="load_flow",
        grid_factory=_ieee_lf_factory("ieee14"),
        reference_file=REFERENCES_DIR / "ieee14_lf.json",
        reference_source="PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case14",
        compared_quantities=("vm_pu", "va_degree"),
        tolerances=_LF_TOLERANCES,
        slack_bus="bus-0",
    ),
    ValidationCase(
        id="ieee14_sc_3ph",
        title="IEEE 14-bus IEC 60909 3ph SC (max)",
        study="short_circuit_iec",
        grid_factory=_ieee_sc_factory("ieee14"),
        reference_file=REFERENCES_DIR / "ieee14_sc_3ph.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 IECS on RAW from case14 with typical SC data "
            "(gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); "
            "VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E"
        ),
        compared_quantities=("ikss_ka",),
        tolerances=_SC_TOLERANCES,
        extra={"lv_tol_percent": 6, "psse_iecs_options": {"tpunty": 1}},
    ),
    ValidationCase(
        id="ieee30_lf",
        title="IEEE 30-bus AC load flow",
        study="load_flow",
        grid_factory=_ieee_lf_factory("ieee30"),
        reference_file=REFERENCES_DIR / "ieee30_lf.json",
        reference_source="PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case30",
        compared_quantities=("vm_pu", "va_degree"),
        tolerances=_LF_TOLERANCES,
        slack_bus="bus-0",
    ),
    ValidationCase(
        id="ieee30_sc_3ph",
        title="IEEE 30-bus IEC 60909 3ph SC (max)",
        study="short_circuit_iec",
        grid_factory=_ieee_sc_factory("ieee30"),
        reference_file=REFERENCES_DIR / "ieee30_sc_3ph.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 IECS on RAW from case30 with typical SC data "
            "(gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); "
            "VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E"
        ),
        compared_quantities=("ikss_ka",),
        tolerances=_SC_TOLERANCES,
        extra={"lv_tol_percent": 6, "psse_iecs_options": {"tpunty": 1}},
    ),
    ValidationCase(
        id="ieee39_lf",
        title="IEEE 39-bus AC load flow",
        study="load_flow",
        grid_factory=_ieee_lf_factory("ieee39"),
        reference_file=REFERENCES_DIR / "ieee39_lf.json",
        reference_source="PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case39",
        compared_quantities=("vm_pu", "va_degree"),
        tolerances=_LF_TOLERANCES,
        slack_bus="bus-30",
    ),
    ValidationCase(
        id="ieee39_sc_3ph",
        title="IEEE 39-bus IEC 60909 3ph SC (max)",
        study="short_circuit_iec",
        grid_factory=_ieee_sc_factory("ieee39"),
        reference_file=REFERENCES_DIR / "ieee39_sc_3ph.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 IECS on RAW from case39 with typical SC data "
            "(gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); "
            "VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E"
        ),
        compared_quantities=("ikss_ka",),
        tolerances=_SC_TOLERANCES,
        extra={"lv_tol_percent": 6, "psse_iecs_options": {"tpunty": 1}},
    ),
    ValidationCase(
        id="factory_sc_3ph",
        title="Factory substation IEC 60909 3ph SC (max)",
        study="short_circuit_iec",
        grid_factory=load_factory_sc_grid,
        reference_file=REFERENCES_DIR / "factory_sc_3ph.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 IECS on RAW exported from examples/factory_substation.volt.json "
            "(cfactor=0, tpunty=0 keeping rated 11/0.415 kV winding ratio, loadop=2); "
            "PV (pv-1) out of service in both tools; VoltEngine uses lv_tol_percent=6 (LV c_max=1.05)"
        ),
        compared_quantities=("ikss_ka",),
        tolerances=_SC_TOLERANCES,
        extra={"lv_tol_percent": 6, "psse_iecs_options": {"tpunty": 0}},
    ),
    *tuple(
        ValidationCase(
            id=f"{net}_sc_2ph", title=f"{title} IEC 60909 2ph SC (max)", study="short_circuit_iec",
            grid_factory=factory, reference_file=REFERENCES_DIR / f"{net}_sc_2ph.json",
            reference_source=source, compared_quantities=("ikss_ka",), tolerances=_SC_TOLERANCES,
            extra={"fault": "2ph", "lv_tol_percent": lv_tol, "psse_iecs_options": {"tpunty": tpunty}},
        ) for net, title, factory, source, lv_tol, tpunty in (
            ("savnw", "PSS/E savnw 23-bus", _savnw_2ph_factory, "PSS/E IECS fltll on matching savnw case; VoltEngine RAW fixture, cos_phi=1.0; Z2=Z1.", 10, 1),
            ("ieee14", "IEEE 14-bus", _ieee_unbalanced_factory("ieee14"), "PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.", 6, 1),
            ("ieee30", "IEEE 30-bus", _ieee_unbalanced_factory("ieee30"), "PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.", 6, 1),
            ("ieee39", "IEEE 39-bus", _ieee_unbalanced_factory("ieee39"), "PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.", 6, 1),
            ("factory", "Factory substation", load_factory_sc_grid, "PSS/E IECS fltll; factory example, PV out of service in both tools, transformer tpunty=0.", 6, 0),
        )
    ),
    *tuple(
        ValidationCase(
            id=f"{net}_sc_1ph", title=f"{title} IEC 60909 1ph SC (max)", study="short_circuit_iec",
            grid_factory=factory, reference_file=REFERENCES_DIR / f"{net}_sc_1ph.json",
            reference_source=source, compared_quantities=("ikss_ka",), tolerances=_SC_TOLERANCES,
            extra={"fault": "1ph", "lv_tol_percent": lv_tol, "psse_iecs_options": {"tpunty": tpunty}},
        ) for net, title, factory, source, lv_tol, tpunty in (
            ("factory", "Factory substation", _factory_unbalanced_factory, "PSS/E IECS fltlg with factory data, PV out of service in both tools; transformer tpunty=0.", 6, 0),
            ("ieee14", "IEEE 14-bus", _ieee_unbalanced_factory("ieee14"), "PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.", 6, 1),
            ("ieee30", "IEEE 30-bus", _ieee_unbalanced_factory("ieee30"), "PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.", 6, 1),
            ("ieee39", "IEEE 39-bus", _ieee_unbalanced_factory("ieee39"), "PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.", 6, 1),
        )
    ),
    ValidationCase(
        id="factory_sc_hand",
        title="Factory IEC 60909 analytical hand checks",
        study="hand_check",
        grid_factory=load_factory_grid,
        reference_file=None,
        reference_source=(
            "IEC 60909-0 hand calculations (250/150 MVA @ 11 kV; Z2=Z1; Z0=Z1)"
        ),
        compared_quantities=("ikss_ka",),
        tolerances={
            "ikss_11kv_3ph_max": {"abs": 1e-3},
            "ikss_11kv_3ph_min": {"abs": 1e-2},
            "ikss_11kv_2ph_max": {"abs": 1e-2},
            "ikss_lv_2ph_rel": {"rel": 0.005},
            "ikss_11kv_1ph_max": {"abs": 1e-2},
        },
    ),
    ValidationCase(
        id="ieee1584_2018_annex_d2",
        title="IEEE 1584-2018 Annex D.2 arc flash",
        study="arc_flash",
        grid_factory=None,
        reference_file=None,
        reference_source="IEEE Std 1584-2018 Annex D.2 worked example (480 V, 45 kA, VCB)",
        compared_quantities=(
            "intermediate_arcing_current_600v_ka",
            "arcing_current_ka",
            "reduced_arcing_current_ka",
            "enclosure_correction_factor",
            "incident_energy_average_cal_cm2",
            "incident_energy_reduced_cal_cm2",
            "arc_flash_boundary_average_mm",
            "arc_flash_boundary_reduced_mm",
        ),
        tolerances={
            "intermediate_arcing_current_600v_ka": {"rel": 0.002},
            "arcing_current_ka": {"rel": 0.002},
            "reduced_arcing_current_ka": {"rel": 0.002},
            "enclosure_correction_factor": {"rel": 0.002},
            "incident_energy_average_cal_cm2": {"rel": 0.01},
            "incident_energy_reduced_cal_cm2": {"rel": 0.01},
            "arc_flash_boundary_average_mm": {"rel": 0.01},
            "arc_flash_boundary_reduced_mm": {"rel": 0.01},
        },
    ),
    ValidationCase(
        id="ieee_roundtrip_consistency",
        title="IEEE 9/14/30/33bw/39 pandapower round-trip",
        study="consistency",
        grid_factory=None,
        reference_file=None,
        reference_source="pandapower 3.5.6 native networks (ieee9, ieee14, ieee30, ieee33bw, ieee39)",
        compared_quantities=("vm_pu", "va_degree", "loading_percent"),
        tolerances={
            "vm_pu": {"abs": 1e-5},
            "va_degree": {"abs": 1e-4},
            "loading_percent": {"abs": 1e-4},
        },
        extra={"benchmarks": ("ieee9", "ieee14", "ieee30", "ieee33bw", "ieee39")},
    ),
    *tuple(
        ValidationCase(
            id=f"{net}_ansi_3ph",
            title=f"{title} ANSI C37.010 3ph SC",
            study="short_circuit_ansi",
            grid_factory=factory,
            reference_file=REFERENCES_DIR / f"{net}_ansi_3ph.json",
            reference_source=source,
            compared_quantities=("symm_ka", "xr", "mf", "asym_ka"),
            tolerances=_ANSI_TOLERANCES,
            psse_source_kind="savnw" if net == "savnw" else "raw_export",
            extra=dict(_ANSI_PSSE_SETTINGS),
        )
        for net, title, factory, source in (
            (
                "savnw",
                "PSS/E savnw 23-bus",
                load_savnw_sc_grid,
                "PSS/E Xplore 36.7.1 ANSI (ansi_3) on savnw.sav; VoltEngine aligned: "
                "decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
            (
                "ieee14",
                "IEEE 14-bus",
                _ieee_unbalanced_factory("ieee14"),
                "PSS/E Xplore 36.7.1 ANSI (ansi_3) on case14 RAW+SEQ with typical SC data; "
                "VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
            (
                "ieee30",
                "IEEE 30-bus",
                _ieee_unbalanced_factory("ieee30"),
                "PSS/E Xplore 36.7.1 ANSI (ansi_3) on case30 RAW+SEQ with typical SC data; "
                "VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
            (
                "ieee39",
                "IEEE 39-bus",
                _ieee_unbalanced_factory("ieee39"),
                "PSS/E Xplore 36.7.1 ANSI (ansi_3) on case39 RAW+SEQ with typical SC data; "
                "VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
            (
                "factory",
                "Factory substation",
                load_factory_sc_grid,
                "PSS/E Xplore 36.7.1 ANSI (ansi_3) on factory RAW+SEQ (50 Hz, PV out of service); "
                "VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (2.5 cyc @ 50 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
        )
    ),
    ValidationCase(
        id="ansi_mf_sweep",
        title="ANSI C37.010 multiplying factor sweep (1,132 pts, 600 off-grid incl. SLG)",
        study="ansi_mf_sweep",
        grid_factory=None,
        reference_file=REFERENCES_DIR / "ansi_mf_sweep.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 ANSI (ansi_3) 532-point sweep over X/R 2..120, CPT 1.5..8 cyc @ 60 Hz, "
            "remote_dc_only/local_ac_dc, total/symmetrical basis, plus 600 random off-grid points "
            "(3ph and SLG factors) that the interpolation grid was not built from"
        ),
        compared_quantities=("mf", "lg_mf"),
        tolerances={"mf": {"abs": 0.003}},
    ),
    ValidationCase(
        id="ieee80_annex_b1",
        title="IEEE 80 earthing grid, Annex B example 1 (70 m square, no rods)",
        study="hand_check",
        grid_factory=None,
        reference_file=None,
        reference_source=(
            "IEEE Std 80-2000/2013 Annex B Example 1 published results (Cs, touch/step limits, Rg, GPR, "
            "n, Km, Kii, Kh, Ki, Em, Ks); Es against the example's own factors (published 548.9 V does not "
            "reconcile: 400*0.406*2.272*1908/1155 = 609.6 V)"
        ),
        compared_quantities=("cs", "e_touch_tolerable_v", "e_step_tolerable_v", "rg_ohm", "gpr_v", "n", "km", "kii", "kh", "ki", "em_v", "ks", "es_v"),
        tolerances={"published": {"rel": 0.005}},
        extra={"hand_kind": "ieee80_annex_b1"},
    ),
    ValidationCase(
        id="ansi_motor_hand",
        title="ANSI C37.010 induction motor hand check",
        study="hand_check",
        grid_factory=None,
        reference_file=None,
        reference_source=(
            "IEEE C37.010 hand calculation: 13.8 kV, 60 Hz, 500 MVA X/R=15 utility + "
            "1500 hp (>1000: 1.0/1.5) + 300 hp (50-1000: 1.2/3.0) + 30 hp (<50: 1.67/neglected) motors"
        ),
        compared_quantities=("momentary_ex_ka", "interrupting_ex_ka", "interrupting_xr", "mf", "interrupting_asym_ka"),
        tolerances={
            "momentary_ex_ka": {"rel": 1e-6},
            "interrupting_ex_ka": {"rel": 1e-6},
            "interrupting_xr": {"rel": 1e-6},
            "mf": {"abs": 1e-9},
            "interrupting_asym_ka": {"rel": 1e-6},
        },
        extra={"hand_kind": "ansi_motor"},
    ),
    *tuple(
        ValidationCase(
            id=f"{net}_ansi_1ph",
            title=f"{title} ANSI C37.010 1ph (SLG) SC",
            study="short_circuit_ansi",
            grid_factory=factory,
            reference_file=REFERENCES_DIR / f"{net}_ansi_3ph.json",
            reference_source=source,
            compared_quantities=("lg_symm_ka", "lg_xr", "lg_mf", "lg_asym_ka"),
            tolerances=_ANSI_1PH_TOLERANCES,
            extra={**_ANSI_PSSE_SETTINGS, "fault": "1ph"},
        )
        for net, title, factory, source in (
            (
                "factory",
                "Factory substation",
                _factory_unbalanced_factory,
                "PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on factory RAW+SEQ (50 Hz, PV out of service); "
                "VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (2.5 cyc @ 50 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
            (
                "ieee14",
                "IEEE 14-bus",
                _ieee_unbalanced_factory("ieee14"),
                "PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case14 RAW+SEQ with typical SC data; "
                "VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
            (
                "ieee30",
                "IEEE 30-bus",
                _ieee_unbalanced_factory("ieee30"),
                "PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case30 RAW+SEQ with typical SC data; "
                "VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
            (
                "ieee39",
                "IEEE 39-bus",
                _ieee_unbalanced_factory("ieee39"),
                "PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case39 RAW+SEQ with typical SC data; "
                "VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), "
                "E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.",
            ),
        )
    ),
    ValidationCase(
        id="tr60909_4_sc_3ph",
        title="IEC TR 60909-4 HV test network 3ph SC (max)",
        study="short_circuit_iec",
        grid_factory=load_tr60909_4_grid,
        reference_file=REFERENCES_DIR / "tr60909_4_sc_3ph.json",
        reference_source=(
            "IEC TR 60909-4 (2000 ed. clause 6 / 2021 ed. clause 9) Table 1 published "
            "Ik'' at busbars 1-8 (380/110/30/10 kV network with power-station units, "
            "three-winding transformers and asynchronous motors)"
        ),
        compared_quantities=("ikss_ka",),
        tolerances={"ikss_ka": {"rel": 0.005}},
        extra={"allow_extra_buses": True},
    ),
    ValidationCase(
        id="tr60909_4_sc_1ph",
        title="IEC TR 60909-4 HV test network 1ph SC (max)",
        study="short_circuit_iec",
        grid_factory=load_tr60909_4_grid,
        reference_file=REFERENCES_DIR / "tr60909_4_sc_1ph.json",
        reference_source=(
            "IEC TR 60909-4 Table 3 published Ik'' (line-to-earth) at busbars 2-5; "
            "earthing points: T4 MV star, T1 HV star via 22 ohm reactor R1, Q2 feeder"
        ),
        compared_quantities=("ikss_ka",),
        tolerances={"ikss_ka": {"rel": 0.005}},
        extra={"fault": "1ph", "allow_extra_buses": True},
    ),
    ValidationCase(
        id="tr60909_4_sc_2ph",
        title="IEC TR 60909-4 HV test network 2ph SC (max)",
        study="short_circuit_iec",
        grid_factory=load_tr60909_4_grid,
        reference_file=REFERENCES_DIR / "tr60909_4_sc_2ph.json",
        reference_source=(
            "TR 60909-4 publishes no 2ph results; reference values computed with "
            "DIgSILENT PowerFactory IEC 60909 (as recorded in pandapower's "
            "test_iec60909_4) on the identical network"
        ),
        compared_quantities=("ikss_ka",),
        tolerances={"ikss_ka": {"rel": 0.005}},
        extra={"fault": "2ph", "allow_extra_buses": True},
    ),
    ValidationCase(
        id="ansi_3w_3ph",
        title="Three-winding transformer ANSI C37.010 3ph SC",
        study="short_circuit_ansi",
        grid_factory=load_ansi_3w_grid,
        reference_file=REFERENCES_DIR / "ansi_3w_3ph.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 ANSI (ansi_3) on RAW+SEQ exported from the same grid; "
            "3W star-point model check at all three windings (115/13.8/4.16 kV)"
        ),
        compared_quantities=("symm_ka", "xr", "mf", "asym_ka"),
        tolerances=_ANSI_TOLERANCES,
        psse_source_kind="raw_export",
        extra={**_ANSI_PSSE_SETTINGS, "psse_no_flat": True},
    ),
    ValidationCase(
        id="ansi_motors_momentary",
        title="ANSI motors (induction + synchronous) momentary duty vs PSS/E",
        study="short_circuit_ansi",
        grid_factory=load_ansi_motor_grid,
        reference_file=REFERENCES_DIR / "ansi_motors_momentary.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 ANSI (ansi_3) on RAW+SEQ with CIMIND induction machine "
            "(1500 hp, LRC 6) and synchronous motor (X''d 0.2). PSS/E interrupting symm "
            "uses the 1.0xX'' (first-cycle) motor network, so this case compares "
            "VoltEngine momentary symm/XR and the multiplying factor; VoltEngine's "
            "interrupting network applies the C37.010 bracket multipliers (1.5x here), "
            "a documented convention difference of 1.7-2.8% on this grid."
        ),
        compared_quantities=("symm_ka", "xr", "mf"),
        tolerances={**_ANSI_TOLERANCES, "mf": {"abs": 0.01}},
        psse_source_kind="raw_export",
        extra={**_ANSI_PSSE_SETTINGS, "include_motors": True, "compare": "momentary"},
        known_diagnosis=(
            "If this case fails on symm/XR, check the CIMIND/SEQ motor export "
            "(ILR2IR=LRC, RTOX=rx) before the solver brackets."
        ),
    ),
    ValidationCase(
        id="ansi_30cycle_delayed",
        title="ANSI 30-cycle delayed network vs PSS/E transient reactance",
        study="short_circuit_ansi",
        grid_factory=load_ansi_30cycle_grid,
        reference_file=REFERENCES_DIR / "ansi_30cycle_delayed.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 ANSI (ansi_3, OPTIONS(1)=transient) at CPT 30 cycles on "
            "RAW+SEQ exported from the same grid with generator X'd written into SEQ "
            "ZXPPDV (PSS/E builds its symmetrical network from ZXPPDV regardless of "
            "OPTIONS(1)). PSS/E has no separate 30-cycle network; X'd in place of X''d "
            "is its equivalent of VoltEngine's delayed network (generators at X'd, "
            "motors omitted)."
        ),
        compared_quantities=("delayed_sym_ka", "delayed_xr"),
        tolerances={
            **_ANSI_TOLERANCES,
            "delayed_sym_ka": {"rel": 0.005},
            "delayed_xr": {"abs": 0.02, "rel": 0.005},
        },
        psse_source_kind="raw_export",
        extra={
            **_ANSI_PSSE_SETTINGS,
            "compare": "delayed",
            "contact_parting_s": 0.5,
            "psse_no_flat": True,
            "psse_ansi_reactance": "transient",
        },
        known_diagnosis=(
            "If this case fails, check that SEQ carries X'd in ZXPPDV "
            "(transient_machine_reactance=True in build_references.prepare) and that "
            "the PSS/E run used OPTIONS(1)=transient (meta ansi_options.reactance)."
        ),
    ),
    ValidationCase(
        id="factory_ansi_2ph",
        title="Factory substation ANSI C37.010 2ph (line-to-line) SC",
        study="short_circuit_ansi",
        grid_factory=load_factory_sc_grid,
        reference_file=REFERENCES_DIR / "factory_ansi_2ph.json",
        reference_source=(
            "PSS/E Xplore 36.7.1 ANSI (ansi_3) on factory RAW+SEQ (50 Hz, PV out of service); "
            "ansi_3 has no line-to-line output columns (its report is fixed 3ph / LG / LLG), so "
            "the reference scales PSS/E's 3ph symm/asym/MVA by sqrt(3)/2 with X/R and factor "
            "unchanged — exact for Z2=Z1. VoltEngine aligned as in factory_ansi_3ph "
            "(decrement_mode=local, basis=total, contact_parting_s=0.05, E=1.0 pu, "
            "impedance_method=e_over_z, include_motors=False) with fault=2ph (Z2=Z1, 3ph MF curves)."
        ),
        compared_quantities=("symm_ka", "xr", "mf", "asym_ka"),
        tolerances=_ANSI_TOLERANCES,
        psse_source_kind="raw_export",
        extra={**_ANSI_PSSE_SETTINGS, "fault": "2ph", "psse_ll_from_3ph": True},
        known_diagnosis=(
            "If this case fails, check the sqrt(3)/2 LL scaling in ansi_c37010.py "
            "(ll_scale) and the psse_ll_from_3ph transform in "
            "tools/psse_oracle/build_references.py assemble()."
        ),
    ),
    ValidationCase(
        id="rbts_bus2_reliability",
        title="RBTS Bus 2 distribution reliability (Allan et al. 1991, C3)",
        study="reliability",
        grid_factory=load_rbts_grid,
        reference_file=REFERENCES_DIR / "rbts_bus2_reliability.json",
        reference_source=(
            "Allan, Billinton, Sjarief, Goel & So, 'A reliability test system for "
            "educational purposes — basic distribution system data and results', "
            "IEEE Trans. Power Systems 6(2), 1991 (RBTS Bus 2, configuration C3: "
            "lateral fuses, main disconnectors, alternate supply, load-point "
            "transformers repaired). System SAIFI 0.248, SAIDI 3.61 h, ENS "
            "38.4 MWh/yr and per-feeder indices as published; load-point failure "
            "rates from Allan's FMEA component sums (LP1 0.240/yr, LP8/LP9 "
            "0.140/yr published; LP1 U = 3.58 h/yr published)"
        ),
        compared_quantities=("saifi", "saidi", "ens_mwh", "lambda_per_year", "u_h_per_year"),
        tolerances={
            "saifi": {"rel": 0.03},
            "saidi": {"rel": 0.04},
            "ens_mwh": {"rel": 0.06},
            "lambda_per_year": {"rel": 0.03},
            "u_h_per_year": {"rel": 0.05},
        },
        known_diagnosis=(
            "If SAIDI/ENS drift, check the disconnect-isolation restoration model "
            "(solvers/reliability.py restored_energized) and the DS placement in "
            "load_rbts_grid; if SAIFI drifts, check section lengths and DT data."
        ),
    ),
)

_CASE_MAP = {case.id: case for case in CASES}


def get_case(case_id: str) -> ValidationCase:
    """Return a registered ValidationCase by id."""
    try:
        return _CASE_MAP[case_id]
    except KeyError as exc:
        raise KeyError(f"Unknown validation case {case_id!r}") from exc
