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

        return with_typical_sc_data(load_benchmark(name))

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
)

_CASE_MAP = {case.id: case for case in CASES}


def get_case(case_id: str) -> ValidationCase:
    """Return a registered ValidationCase by id."""
    try:
        return _CASE_MAP[case_id]
    except KeyError as exc:
        raise KeyError(f"Unknown validation case {case_id!r}") from exc
