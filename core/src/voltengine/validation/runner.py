"""Execute validation cases and compute per-quantity comparison rows."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

from voltengine.validation.cases import (
    CASES,
    FACTORY_PSSE_DEFAULTS_REFERENCE,
    ValidationCase,
    get_case,
    load_factory_grid,
    load_savnw_grid,
)

StatusKind = Literal["PASS", "FAIL", "NO REFERENCE"]


@dataclass
class QuantityRow:
    """One compared scalar quantity between VoltEngine and an external reference."""

    element: str
    quantity: str
    voltengine_value: float
    reference_value: float
    abs_delta: float
    rel_delta: float | None
    tolerance: float
    tolerance_kind: Literal["abs", "rel", "abs-floor"]
    passed: bool


@dataclass
class CaseResult:
    """Validation result for one ValidationCase."""

    case_id: str
    title: str
    study: str
    reference_source: str
    status: StatusKind
    converged: bool
    n_compared: int
    worst_summary: str
    tolerance_summary: str
    rows: list[QuantityRow] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    diagnosis: str | None = None
    provenance: dict[str, Any] = field(default_factory=dict)


# Absolute floor for short-circuit rows whose reference is exactly 0 kA
# (bus without a zero-sequence path in a 1ph fault): 10 A.
_NEAR_ZERO_FLOOR_KA = 0.01


def _make_row(
    element: str,
    quantity: str,
    ve_val: float,
    ref_val: float,
    tol: float,
    tol_kind: Literal["abs", "rel"],
    abs_delta: float | None = None,
) -> QuantityRow:
    delta = abs(ve_val - ref_val) if abs_delta is None else abs_delta
    if ref_val != 0.0:
        rel_delta: float | None = delta / abs(ref_val)
    elif delta == 0.0:
        rel_delta = 0.0
    else:
        rel_delta = None
    if tol_kind == "abs":
        passed = delta <= tol
    else:
        passed = rel_delta is not None and rel_delta <= tol
    return QuantityRow(
        element=element,
        quantity=quantity,
        voltengine_value=float(ve_val),
        reference_value=float(ref_val),
        abs_delta=float(delta),
        rel_delta=float(rel_delta) if rel_delta is not None else None,
        tolerance=float(tol),
        tolerance_kind=tol_kind,
        passed=bool(passed),
    )


def _wrapped_angle_diff(a_deg: float, b_deg: float) -> float:
    return abs(((a_deg - b_deg + 180.0) % 360.0) - 180.0)


def _run_load_flow_case(case: ValidationCase) -> CaseResult:
    from voltengine.solvers.studies import run_load_flow

    if case.reference_file is None or not case.reference_file.is_file():
        return CaseResult(
            case_id=case.id,
            title=case.title,
            study=case.study,
            reference_source=case.reference_source,
            status="NO REFERENCE",
            converged=False,
            n_compared=0,
            worst_summary="-",
            tolerance_summary="|dV|<=1e-3 pu, |dA|<=0.05 deg",
            messages=[f"Reference file not found: {case.reference_file}"],
        )

    ref = json.loads(case.reference_file.read_text(encoding="utf-8"))
    ref_buses: dict[str, dict[str, float]] = ref["buses"]
    provenance = ref.get("provenance", {})

    grid = case.grid_factory()
    res = run_load_flow(grid)
    tol_v = case.tolerances["vm_pu"]["abs"]
    tol_a = case.tolerances["va_degree"]["abs"]
    tol_summary = f"|dV|<={tol_v:g} pu, |dA|<={tol_a:g} deg"

    if not res.converged:
        return CaseResult(
            case_id=case.id,
            title=case.title,
            study=case.study,
            reference_source=case.reference_source,
            status="FAIL",
            converged=False,
            n_compared=0,
            worst_summary="did not converge",
            tolerance_summary=tol_summary,
            messages=list(res.messages),
            diagnosis="VoltEngine load flow failed to converge.",
            provenance=provenance,
        )

    slack_bus = ref.get("slack_bus") or case.slack_bus
    if slack_bus is None and grid.external_grids:
        slack_bus = grid.external_grids[0].bus
    ve_slack = res.buses[slack_bus].va_degree if slack_bus in res.buses else 0.0
    ref_slack = ref_buses[slack_bus]["va_degree"] if slack_bus in ref_buses else 0.0

    rows: list[QuantityRow] = []
    missing_ve = sorted(set(ref_buses) - set(res.buses))
    missing_ref = sorted(set(res.buses) - set(ref_buses))
    messages = list(res.messages)
    if missing_ve:
        messages.append(f"Buses missing in VoltEngine: {missing_ve}")
    if missing_ref:
        messages.append(f"Buses missing in reference: {missing_ref}")

    for bus_id in sorted(set(ref_buses) & set(res.buses)):
        ve_bus = res.buses[bus_id]
        ref_bus = ref_buses[bus_id]
        rows.append(_make_row(bus_id, "vm_pu", ve_bus.vm_pu, ref_bus["vm_pu"], tol_v, "abs"))
        ve_ang = ve_bus.va_degree - ve_slack
        ref_ang = ref_bus["va_degree"] - ref_slack
        da = _wrapped_angle_diff(ve_ang, ref_ang)
        rows.append(_make_row(bus_id, "va_degree", ve_ang, ref_ang, tol_a, "abs", abs_delta=da))

    dv_rows = [r for r in rows if r.quantity == "vm_pu"]
    da_rows = [r for r in rows if r.quantity == "va_degree"]
    worst_dv = max((r.abs_delta for r in dv_rows), default=0.0)
    worst_da = max((r.abs_delta for r in da_rows), default=0.0)
    worst_summary = f"|dV| {worst_dv:.2e} pu, |dA| {worst_da:.2e} deg"
    passed = bool(rows) and not missing_ve and not missing_ref and all(r.passed for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if passed else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary=worst_summary,
        tolerance_summary=tol_summary,
        rows=rows,
        messages=messages,
        diagnosis=None if passed else case.known_diagnosis,
        provenance=provenance,
    )


def _run_short_circuit_iec_case(case: ValidationCase) -> CaseResult:
    from voltengine.solvers.studies import run_short_circuit

    tol_rel = case.tolerances["ikss_ka"]["rel"]
    tol_summary = f"|rel dIk''|<={tol_rel * 100:.1f}%"

    if case.reference_file is None or not case.reference_file.is_file():
        return CaseResult(
            case_id=case.id,
            title=case.title,
            study=case.study,
            reference_source=case.reference_source,
            status="NO REFERENCE",
            converged=False,
            n_compared=0,
            worst_summary="-",
            tolerance_summary=tol_summary,
            messages=[f"Reference file not found: {case.reference_file}"],
        )

    ref = json.loads(case.reference_file.read_text(encoding="utf-8"))
    ref_buses: dict[str, dict[str, float]] = ref["buses"]
    provenance = ref.get("provenance", {})

    grid = case.grid_factory()
    lv_tol_percent = int(case.extra.get("lv_tol_percent", 10))
    fault = str(case.extra.get("fault", "3ph"))
    res = run_short_circuit(grid, fault=fault, case="max", lv_tol_percent=lv_tol_percent)
    if not res.converged:
        return CaseResult(
            case_id=case.id,
            title=case.title,
            study=case.study,
            reference_source=case.reference_source,
            status="FAIL",
            converged=False,
            n_compared=0,
            worst_summary="did not converge",
            tolerance_summary=tol_summary,
            messages=list(res.messages),
            diagnosis="VoltEngine IEC 60909 short-circuit failed to converge.",
            provenance=provenance,
        )

    rows: list[QuantityRow] = []
    missing_ve = sorted(set(ref_buses) - set(res.short_circuit))
    missing_ref = sorted(set(res.short_circuit) - set(ref_buses))
    messages = list(res.messages)
    if missing_ve:
        messages.append(f"Buses missing in VoltEngine: {missing_ve}")
    if missing_ref:
        messages.append(f"Buses missing in reference: {missing_ref}")

    for bus_id in sorted(set(ref_buses) & set(res.short_circuit)):
        ve_ik = res.short_circuit[bus_id].ikss_ka
        ref_key = {"3ph": "ik3_ka", "2ph": "ik2_ka", "1ph": "ik1_ka"}[fault]
        if ref_buses[bus_id].get(ref_key) is None:
            continue
        ref_ik = ref_buses[bus_id][ref_key]
        if ref_ik == 0.0:
            # No zero-sequence path at this bus (e.g. delta side of YNd): the
            # reference is exactly 0 and a relative error is undefined.
            # pandapower stamps generators with a finite 1/(1000+j1000)
            # zero-sequence shunt, so it reports a few amperes instead of 0.
            # Judge these rows on an explicit absolute floor.
            row = _make_row(bus_id, "ikss_ka", ve_ik, ref_ik, _NEAR_ZERO_FLOOR_KA, "abs")
            row.tolerance_kind = "abs-floor"
            rows.append(row)
            continue
        rows.append(_make_row(bus_id, "ikss_ka", ve_ik, ref_ik, tol_rel, "rel"))

    rel_rows = [r for r in rows if r.tolerance_kind == "rel"]
    floor_rows = [r for r in rows if r.tolerance_kind == "abs-floor"]
    worst_row = max(rel_rows, key=lambda r: r.rel_delta if r.rel_delta is not None else float("inf"), default=None)
    if worst_row is not None and worst_row.rel_delta is not None:
        worst_summary = f"|rel| {worst_row.rel_delta * 100:.3f}% ({worst_row.element})"
    else:
        worst_summary = "-"
    if floor_rows:
        worst_floor = max(floor_rows, key=lambda r: r.abs_delta)
        worst_summary += (
            f"; {len(floor_rows)} bus(es) with no zero-seq path: max |d| "
            f"{worst_floor.abs_delta * 1000:.1f} A (floor {_NEAR_ZERO_FLOOR_KA * 1000:.0f} A)"
        )

    passed = bool(rows) and not missing_ve and not missing_ref and all(r.passed for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if passed else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary=worst_summary,
        tolerance_summary=tol_summary,
        rows=rows,
        messages=messages,
        diagnosis=None if passed else case.known_diagnosis,
        provenance=provenance,
    )


def _run_hand_check_case(case: ValidationCase) -> CaseResult:
    from voltengine.cgm.models import VoltGrid
    from voltengine.solvers.studies import run_short_circuit

    hand_grid = VoltGrid.model_validate(
        {
            "id": "hand-11kv",
            "buses": [{"id": "b", "vn_kv": 11.0}],
            "external_grids": [{"id": "source", "bus": "b", "s_sc_max_mva": 250.0, "rx_max": 0.1}],
        }
    )
    hand_3ph = run_short_circuit(hand_grid, fault="3ph", case="max")

    factory = case.grid_factory()
    f_3ph_max = run_short_circuit(factory, fault="3ph", case="max")
    f_3ph_min = run_short_circuit(factory, fault="3ph", case="min")
    f_2ph_max = run_short_circuit(factory, fault="2ph", case="max")
    f_1ph_max = run_short_circuit(factory, fault="1ph", case="max")

    all_res = (hand_3ph, f_3ph_max, f_3ph_min, f_2ph_max, f_1ph_max)
    if not all(r.converged for r in all_res):
        msgs = [m for r in all_res for m in r.messages]
        return CaseResult(
            case_id=case.id,
            title=case.title,
            study=case.study,
            reference_source=case.reference_source,
            status="FAIL",
            converged=False,
            n_compared=0,
            worst_summary="did not converge",
            tolerance_summary="per existing SC tests",
            messages=msgs,
        )

    rows = [
        _make_row(
            "hand-11kv (3ph max)",
            "ikss_ka",
            hand_3ph.short_circuit["b"].ikss_ka,
            250.0 / (math.sqrt(3.0) * 11.0),
            1e-3,
            "abs",
        ),
        _make_row(
            "factory bus-11kv (3ph min)",
            "ikss_ka",
            f_3ph_min.short_circuit["bus-11kv"].ikss_ka,
            150.0 / (math.sqrt(3.0) * 11.0),
            1e-2,
            "abs",
        ),
        _make_row(
            "factory bus-11kv (2ph max)",
            "ikss_ka",
            f_2ph_max.short_circuit["bus-11kv"].ikss_ka,
            (math.sqrt(3.0) / 2.0) * f_3ph_max.short_circuit["bus-11kv"].ikss_ka,
            1e-2,
            "abs",
        ),
        _make_row(
            "factory bus-04kv (2ph max)",
            "ikss_ka",
            f_2ph_max.short_circuit["bus-04kv"].ikss_ka,
            (math.sqrt(3.0) / 2.0) * f_3ph_max.short_circuit["bus-04kv"].ikss_ka,
            0.005,
            "rel",
        ),
        _make_row(
            "factory bus-mcc (2ph max)",
            "ikss_ka",
            f_2ph_max.short_circuit["bus-mcc"].ikss_ka,
            (math.sqrt(3.0) / 2.0) * f_3ph_max.short_circuit["bus-mcc"].ikss_ka,
            0.005,
            "rel",
        ),
        _make_row(
            "factory bus-11kv (1ph max)",
            "ikss_ka",
            f_1ph_max.short_circuit["bus-11kv"].ikss_ka,
            f_3ph_max.short_circuit["bus-11kv"].ikss_ka,
            1e-2,
            "abs",
        ),
    ]
    worst_rel = max((r.rel_delta or 0.0) for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if all(r.passed for r in rows) else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary=f"max rel {worst_rel * 100:.3f}%",
        tolerance_summary="abs <= 1e-3..1e-2 kA / rel <= 0.5%",
        rows=rows,
    )


def _run_arc_flash_case(case: ValidationCase) -> CaseResult:
    from voltengine.checks.arc_flash_2018 import arc_flash_2018, intermediate_arcing_current

    i600 = intermediate_arcing_current("VCB", 0.6, 45.0, 32.0)
    res = arc_flash_2018(
        voc_kv=0.48,
        bolted_fault_ka=45.0,
        gap_mm=32.0,
        working_distance_mm=609.6,
        electrode_configuration="VCB",
        enclosure_mm=(610.0, 610.0, 254.0),
        clearing_time_s=0.0613,
        clearing_time_min_s=0.319,
    )
    expected = (
        ("Annex D.2", "intermediate_arcing_current_600v_ka", i600, 32.449, 0.002),
        ("Annex D.2", "arcing_current_ka", res["arcing_current_ka"], 28.793, 0.002),
        ("Annex D.2", "reduced_arcing_current_ka", res["reduced_arcing_current_ka"], 25.244, 0.002),
        ("Annex D.2", "enclosure_correction_factor", res["enclosure_correction_factor"], 1.085, 0.002),
        ("Annex D.2", "incident_energy_average_cal_cm2", res["incident_energy_average_cal_cm2"], 11.585 / 4.184, 0.01),
        ("Annex D.2", "incident_energy_reduced_cal_cm2", res["incident_energy_reduced_cal_cm2"], 53.156 / 4.184, 0.01),
        ("Annex D.2", "arc_flash_boundary_average_mm", res["arc_flash_boundary_average_mm"], 1029.0, 0.01),
        ("Annex D.2", "arc_flash_boundary_reduced_mm", res["arc_flash_boundary_reduced_mm"], 2669.0, 0.01),
    )
    rows = [_make_row(el, qty, got, ref, tol, "rel") for el, qty, got, ref, tol in expected]
    worst_rel = max((r.rel_delta or 0.0) for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if all(r.passed for r in rows) else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary=f"max rel {worst_rel * 100:.3f}%",
        tolerance_summary="rel <= 0.2% (I/CF), <= 1.0% (E/AFB)",
        rows=rows,
    )


def _run_consistency_case(case: ValidationCase) -> CaseResult:
    import pandapower as pp
    import pandapower.networks as pn

    from voltengine.benchmarks import _NAMES
    from voltengine.solvers.import_pandapower import from_pandapower
    from voltengine.solvers.pandapower_bridge import to_pandapower

    names = case.extra.get("benchmarks", ("ieee9", "ieee14", "ieee30", "ieee33bw", "ieee39"))
    tol_v = case.tolerances["vm_pu"]["abs"]
    tol_a = case.tolerances["va_degree"]["abs"]
    tol_l = case.tolerances["loading_percent"]["abs"]
    rows: list[QuantityRow] = []

    for name in names:
        orig = getattr(pn, _NAMES[name])()
        pp.runpp(orig)
        grid = from_pandapower(orig, grid_id=name, name=name)
        rebuilt, _ = to_pandapower(grid)
        pp.runpp(rebuilt)

        max_vm = float((orig.res_bus.vm_pu - rebuilt.res_bus.vm_pu).abs().max())
        max_va = float((orig.res_bus.va_degree - rebuilt.res_bus.va_degree).abs().max())
        rows.append(_make_row(name, "max_dvm_pu", max_vm, 0.0, tol_v, "abs", abs_delta=max_vm))
        rows.append(_make_row(name, "max_dva_degree", max_va, 0.0, tol_a, "abs", abs_delta=max_va))
        for table in ("line", "trafo"):
            if len(orig[table]):
                max_ld = float(
                    (orig[f"res_{table}"].loading_percent - rebuilt[f"res_{table}"].loading_percent)
                    .abs()
                    .max()
                )
                rows.append(
                    _make_row(
                        name,
                        f"max_{table}_dloading_pct",
                        max_ld,
                        0.0,
                        tol_l,
                        "abs",
                        abs_delta=max_ld,
                    )
                )

    worst_abs = max((r.abs_delta for r in rows), default=0.0)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if all(r.passed for r in rows) else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary=f"max |d| {worst_abs:.2e}",
        tolerance_summary=f"|dV|<={tol_v:g}, |dA|<={tol_a:g}, |dL%|<={tol_l:g}",
        rows=rows,
    )


def run_case(case: ValidationCase) -> CaseResult:
    """Execute one ValidationCase and return its CaseResult."""
    if case.study == "load_flow":
        return _run_load_flow_case(case)
    if case.study == "short_circuit_iec":
        return _run_short_circuit_iec_case(case)
    if case.study == "hand_check":
        return _run_hand_check_case(case)
    if case.study == "arc_flash":
        return _run_arc_flash_case(case)
    if case.study == "consistency":
        return _run_consistency_case(case)
    raise ValueError(f"Unsupported validation study: {case.study!r}")


def run_all(cases: tuple[ValidationCase, ...] | list[ValidationCase] = CASES) -> list[CaseResult]:
    """Run all provided validation cases and return their results."""
    return [run_case(case) for case in cases]


@dataclass
class ConventionDifferenceRow:
    """Live comparison of VoltEngine defaults vs PSS(R)E defaults (informational only)."""

    id: str
    case_id: str
    difference: str
    worst_rel_delta: float | None
    worst_element: str
    voltengine_value: float | None
    reference_value: float | None
    status: Literal["INFO", "NO REFERENCE"]
    iec_60909_note: str


@dataclass(frozen=True)
class _ConventionDifferenceSpec:
    id: str
    case_id: str
    difference: str
    grid_factory: Callable[[], Any]
    reference_file: Path | None
    iec_60909_note: str


def _convention_difference_specs() -> tuple[_ConventionDifferenceSpec, ...]:
    return (
        _ConventionDifferenceSpec(
            id="savnw_cos_phi",
            case_id="savnw_sc_3ph",
            difference=(
                "Rated cos_phi=0.85 assumed when RAW lacks it (VoltEngine default) "
                "vs cos_phi=1.0 (PSS/E without .iec)"
            ),
            grid_factory=load_savnw_grid,
            reference_file=get_case("savnw_sc_3ph").reference_file,
            iec_60909_note=(
                "IEC 60909-0 requires each generator's rated cos(phi_rG) in K_G "
                "(typically ~0.85, so VoltEngine's 0.85 default is physically representative "
                "when RAW omits it, though exact compliance needs nameplate cos(phi_rG) "
                "via a PSS/E .iec file rather than implicit cos(phi_rG)=1.0)."
            ),
        ),
        _ConventionDifferenceSpec(
            id="ieee14_lv_cmax",
            case_id="ieee14_sc_3ph",
            difference=(
                "LV (<1 kV) c_max=1.10 (VoltEngine lv_tol_percent=10) "
                "vs c_max=1.05 (PSS/E cfactor=0) on 0.208 kV buses"
            ),
            grid_factory=get_case("ieee14_sc_3ph").grid_factory,
            reference_file=get_case("ieee14_sc_3ph").reference_file,
            iec_60909_note=(
                "IEC 60909-0 Table 1 specifies c_max=1.10 for +10% LV systems "
                "(IEC 60038 230/400 V grids, VoltEngine's default) and c_max=1.05 for +6% "
                "LV systems (PSS/E's fixed <1 kV default)."
            ),
        ),
        _ConventionDifferenceSpec(
            id="factory_pv_ratio_cmax",
            case_id="factory_sc_3ph",
            difference=(
                "Factory defaults: PV in service, 11/0.415 kV ratio, c_max=1.10 (VoltEngine) "
                "vs loadop=2, tpunty=1, c_max=1.05 (PSS/E defaults)"
            ),
            grid_factory=load_factory_grid,
            reference_file=FACTORY_PSSE_DEFAULTS_REFERENCE,
            iec_60909_note=(
                "For a 400 V IEC 60038 grid, VoltEngine is IEC 60909-correct on all three "
                "points: keeping the rated 11/0.415 kV ratio with K_T (tpunty=0), including "
                "PV fault contribution (IEC 60909-0:2016 treats full-converter units as current sources) (not dropped by loadop=2), "
                "and applying c_max=1.10."
            ),
        ),
    )


def _run_convention_difference(spec: _ConventionDifferenceSpec) -> ConventionDifferenceRow:
    from voltengine.solvers.studies import run_short_circuit

    if spec.reference_file is None or not spec.reference_file.is_file():
        return ConventionDifferenceRow(
            id=spec.id,
            case_id=spec.case_id,
            difference=spec.difference,
            worst_rel_delta=None,
            worst_element="-",
            voltengine_value=None,
            reference_value=None,
            status="NO REFERENCE",
            iec_60909_note=spec.iec_60909_note,
        )

    ref_buses: dict[str, dict[str, float]] = json.loads(
        spec.reference_file.read_text(encoding="utf-8")
    )["buses"]
    grid = spec.grid_factory()
    res = run_short_circuit(grid, fault="3ph", case="max")
    if not res.converged:
        return ConventionDifferenceRow(
            id=spec.id,
            case_id=spec.case_id,
            difference=spec.difference,
            worst_rel_delta=None,
            worst_element="did not converge",
            voltengine_value=None,
            reference_value=None,
            status="INFO",
            iec_60909_note=spec.iec_60909_note,
        )

    comparisons: list[tuple[float, str, float, float]] = []
    for bus_id in sorted(set(ref_buses) & set(res.short_circuit)):
        ve_val = float(res.short_circuit[bus_id].ikss_ka)
        ref_val = float(ref_buses[bus_id]["ik3_ka"])
        rel = abs(ve_val - ref_val) / abs(ref_val) if ref_val != 0.0 else 0.0
        comparisons.append((rel, bus_id, ve_val, ref_val))

    if not comparisons:
        return ConventionDifferenceRow(
            id=spec.id,
            case_id=spec.case_id,
            difference=spec.difference,
            worst_rel_delta=None,
            worst_element="-",
            voltengine_value=None,
            reference_value=None,
            status="INFO",
            iec_60909_note=spec.iec_60909_note,
        )

    worst_rel, worst_bus, ve_val, ref_val = max(comparisons, key=lambda item: item[0])
    return ConventionDifferenceRow(
        id=spec.id,
        case_id=spec.case_id,
        difference=spec.difference,
        worst_rel_delta=float(worst_rel),
        worst_element=worst_bus,
        voltengine_value=ve_val,
        reference_value=ref_val,
        status="INFO",
        iec_60909_note=spec.iec_60909_note,
    )


def run_convention_differences(
    case_ids: set[str] | list[str] | tuple[str, ...] | None = None,
) -> list[ConventionDifferenceRow]:
    """Run live VoltEngine-default vs PSS(R)E-default comparisons for known convention differences."""
    allowed = set(case_ids) if case_ids is not None else None
    specs = _convention_difference_specs()
    if allowed is not None:
        specs = tuple(spec for spec in specs if spec.case_id in allowed)
    return [_run_convention_difference(spec) for spec in specs]
