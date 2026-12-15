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

    passed = (
        bool(rows)
        and not missing_ve
        and (bool(case.extra.get("allow_extra_buses", False)) or not missing_ref)
        and all(r.passed for r in rows)
    )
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


def _run_short_circuit_ansi_case(case: ValidationCase) -> CaseResult:
    from voltengine.solvers.ansi_c37010 import run_c37010_short_circuit

    tol_summary = "symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003"
    compare_mode = str(case.extra.get("compare", "interrupting"))
    if compare_mode != "interrupting":
        tol_summary += f" [{compare_mode} comparison]"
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
    ref_buses: dict[str, dict[str, Any]] = ref["buses"]
    provenance = ref.get("provenance", {})

    fault = str(case.extra.get("fault", "3ph"))
    prefix = "lg_" if fault == "1ph" else ""
    tol_symm = float(case.tolerances[f"{prefix}symm_ka"]["rel"])
    tol_asym = float(case.tolerances[f"{prefix}asym_ka"]["rel"])
    tol_mf = float(case.tolerances[f"{prefix}mf"]["abs"])
    tol_xr_abs = float(case.tolerances[f"{prefix}xr"]["abs"])
    tol_xr_rel = float(case.tolerances[f"{prefix}xr"]["rel"])

    grid = case.grid_factory()
    res = run_c37010_short_circuit(
        grid,
        fault=fault,  # type: ignore[arg-type]
        prefault_voltage_pu=float(case.extra.get("prefault_voltage_pu", 1.0)),
        contact_parting_s=float(case.extra.get("contact_parting_s", 0.05)),
        impedance_method=case.extra.get("impedance_method", "e_over_z"),
        basis=case.extra.get("basis", "total"),
        decrement_mode=case.extra.get("decrement_mode", "local"),
        include_motors=bool(case.extra.get("include_motors", False)),
        branch_xr_default=float(case.extra.get("branch_xr_default", 40.0)),
        machine_xr_default=float(case.extra.get("machine_xr_default", 80.0)),
    )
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
            diagnosis=case.known_diagnosis or "VoltEngine ANSI C37.010 solver failed.",
            provenance=provenance,
        )

    rows: list[QuantityRow] = []
    missing_ve = sorted(set(ref_buses) - set(res.buses))
    missing_ref = sorted(set(res.buses) - set(ref_buses))
    messages = list(res.messages)
    if missing_ve:
        messages.append(f"Buses missing in VoltEngine: {missing_ve}")
    if missing_ref:
        messages.append(f"Buses missing in reference: {missing_ref}")

    for bus_id in sorted(set(ref_buses) & set(res.buses)):
        r_data = ref_buses[bus_id]
        ve = res.buses[bus_id]
        symm_key = f"{prefix}symm_ka"
        xr_key = f"{prefix}xr"
        mf_key = f"{prefix}mf"
        asym_key = f"{prefix}asym_ka"
        if compare_mode == "delayed":
            # 30-cycle (delayed) network vs PSS/E transient-reactance run:
            # reference keys are delayed_sym_ka / delayed_xr.
            if r_data.get("delayed_sym_ka") is None or ve.delayed_sym_ka is None:
                continue
            tol_dsym = float(case.tolerances.get("delayed_sym_ka", {}).get("rel", tol_symm))
            dxr_tol = case.tolerances.get("delayed_xr", case.tolerances.get(f"{prefix}xr", {}))
            tol_dxr_abs = float(dxr_tol.get("abs", tol_xr_abs))
            tol_dxr_rel = float(dxr_tol.get("rel", tol_xr_rel))
            ref_dxr = abs(float(r_data["delayed_xr"]))
            rows.append(_make_row(bus_id, "delayed_sym_ka", ve.delayed_sym_ka,
                                  float(r_data["delayed_sym_ka"]), tol_dsym, "rel"))
            if tol_dxr_rel * abs(ref_dxr) > tol_dxr_abs:
                rows.append(_make_row(bus_id, "delayed_xr", ve.delayed_xr, ref_dxr, tol_dxr_rel, "rel"))
            else:
                rows.append(_make_row(bus_id, "delayed_xr", ve.delayed_xr, ref_dxr, tol_dxr_abs, "abs"))
            continue

        if r_data.get(symm_key) is None:
            continue

        ref_symm = float(r_data[symm_key])
        ref_asym = float(r_data[asym_key])
        ref_xr = abs(float(r_data[xr_key]))
        ref_mf = float(r_data[mf_key])

        if compare_mode == "momentary":
            # PSS/E ansi_3 interrupting symm uses the first-cycle (1.0xX'')
            # motor network; compare VoltEngine momentary duty + MF.
            rows.append(_make_row(bus_id, symm_key, ve.momentary_sym_ka, ref_symm, tol_symm, "rel"))
            if tol_xr_rel * abs(ref_xr) > tol_xr_abs:
                rows.append(_make_row(bus_id, xr_key, ve.momentary_xr, ref_xr, tol_xr_rel, "rel"))
            else:
                rows.append(_make_row(bus_id, xr_key, ve.momentary_xr, ref_xr, tol_xr_abs, "abs"))
            rows.append(_make_row(bus_id, mf_key, ve.multiplying_factor, ref_mf, tol_mf, "abs"))
            continue

        if fault == "1ph" and ref_symm <= 0.005:
            # Ungrounded zero-sequence islands (or delta LV windings with ZRG=9999 ~ 1 A leakage in PSS/E).
            for qname, ve_v, ref_v in (
                (symm_key, ve.interrupting_sym_ka, ref_symm),
                (asym_key, ve.interrupting_asym_ka, ref_asym),
            ):
                row = _make_row(bus_id, qname, ve_v, ref_v, _NEAR_ZERO_FLOOR_KA, "abs")
                row.tolerance_kind = "abs-floor"
                rows.append(row)
            # X/R is undefined with no zero-sequence path (PSS/E prints a 1.0
            # placeholder, VoltEngine 0.0): not compared. The factor is 1.0 in both.
            rows.append(_make_row(bus_id, mf_key, ve.multiplying_factor, ref_mf, tol_mf, "abs"))
            continue

        rows.append(_make_row(bus_id, symm_key, ve.interrupting_sym_ka, ref_symm, tol_symm, "rel"))
        if tol_xr_rel * abs(ref_xr) > tol_xr_abs:
            rows.append(_make_row(bus_id, xr_key, ve.interrupting_xr, ref_xr, tol_xr_rel, "rel"))
        else:
            rows.append(_make_row(bus_id, xr_key, ve.interrupting_xr, ref_xr, tol_xr_abs, "abs"))
        rows.append(_make_row(bus_id, mf_key, ve.multiplying_factor, ref_mf, tol_mf, "abs"))
        rows.append(_make_row(bus_id, asym_key, ve.interrupting_asym_ka, ref_asym, tol_asym, "rel"))

    cur_rel_rows = [
        r for r in rows
        if r.quantity in (f"{prefix}symm_ka", f"{prefix}asym_ka", "delayed_sym_ka")
        and r.tolerance_kind == "rel"
    ]
    xr_rows = [r for r in rows if r.quantity in (f"{prefix}xr", "delayed_xr")]
    mf_rows = [r for r in rows if r.quantity == f"{prefix}mf"]
    floor_rows = [r for r in rows if r.tolerance_kind == "abs-floor"]

    parts: list[str] = []
    if cur_rel_rows:
        w_cur = max(cur_rel_rows, key=lambda r: r.rel_delta or 0.0)
        parts.append(f"max I |rel| {(w_cur.rel_delta or 0.0) * 100:.3f}% ({w_cur.element})")
    if xr_rows:
        w_xr = max(xr_rows, key=lambda r: r.abs_delta)
        parts.append(f"d(X/R) {w_xr.abs_delta:.4f} ({w_xr.element})")
    if mf_rows:
        w_mf = max(mf_rows, key=lambda r: r.abs_delta)
        parts.append(f"dMF {w_mf.abs_delta:.4f} ({w_mf.element})")
    if floor_rows:
        w_fl = max(floor_rows, key=lambda r: r.abs_delta)
        parts.append(f"{len(floor_rows) // 2} zero-seq island bus(es) max |d| {w_fl.abs_delta * 1000:.1f} A")

    passed = bool(rows) and not missing_ve and not missing_ref and all(r.passed for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if passed else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary="; ".join(parts) if parts else "-",
        tolerance_summary=tol_summary,
        rows=rows,
        messages=messages,
        diagnosis=None if passed else case.known_diagnosis,
        provenance=provenance,
    )


def _run_ansi_mf_sweep_case(case: ValidationCase) -> CaseResult:
    from voltengine.solvers.ansi_c37010 import ansi_multiplying_factor

    tol_abs = float(case.tolerances["mf"]["abs"])
    tol_summary = f"|dMF| <= {tol_abs:g}"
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
    provenance = ref.get("provenance", {})
    rows: list[QuantityRow] = []
    for pt in ref["points"]:
        ve_mf = ansi_multiplying_factor(
            xr=float(pt["xr"]),
            contact_parting_cycles=float(pt["cpt_cycles"]),
            decrement=pt["decrement"],
            basis=pt["basis"],
            fault="3ph",
        )
        label = f"{pt['decrement']}/{pt['basis']}/cpt={pt['cpt_cycles']:g}/xr={pt['xr_in']}"
        rows.append(_make_row(label, "mf", ve_mf, float(pt["mf"]), tol_abs, "abs"))
        if pt.get("lg_mf") is not None:
            ve_lg = ansi_multiplying_factor(
                xr=float(pt["xr"]),
                contact_parting_cycles=float(pt["cpt_cycles"]),
                decrement=pt["decrement"],
                basis=pt["basis"],
                fault="1ph",
            )
            rows.append(_make_row(label, "lg_mf", ve_lg, float(pt["lg_mf"]), tol_abs, "abs"))

    worst = max(rows, key=lambda r: r.abs_delta)
    passed = bool(rows) and all(r.passed for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if passed else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary=f"max |dMF| {worst.abs_delta:.6f} ({worst.element})",
        tolerance_summary=tol_summary,
        rows=rows,
        provenance=provenance,
    )


def _run_reliability_case(case: ValidationCase) -> CaseResult:
    """RBTS Bus 2: compare system/feeder SAIFI, SAIDI, ENS and load-point
    failure rates with Allan et al. (1991) published C3-configuration values."""
    from voltengine.solvers.reliability import run_reliability

    tol_summary = "saifi<=3%, saidi<=4%, ens<=6%, lambda<=3%, lp1 U<=5%"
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
    provenance = ref.get("provenance", {})
    tol = {k: float(v["rel"]) for k, v in case.tolerances.items() if "rel" in v}
    grid = case.grid_factory()
    res = run_reliability(grid)
    loads = {ld.id: ld for ld in grid.loads}
    rows: list[QuantityRow] = [
        _make_row("system", "saifi", float(res["saifi"]), float(ref["system"]["saifi"]), tol["saifi"], "rel"),
        _make_row("system", "saidi", float(res["saidi"]), float(ref["system"]["saidi"]), tol["saidi"], "rel"),
        _make_row("system", "ens_mwh", float(res["ens_mwh"]), float(ref["system"]["ens_mwh"]), tol["ens_mwh"], "rel"),
    ]
    feeders = {
        "f1": [f"lp{i}" for i in range(1, 8)],
        "f2": ["lp8", "lp9"],
        "f3": [f"lp{i}" for i in range(10, 16)],
        "f4": [f"lp{i}" for i in range(16, 23)],
    }
    for fname, lp_ids in feeders.items():
        ref_f = ref["feeders"][fname]
        cust = sum(loads[i].customers or 0 for i in lp_ids)
        saifi = sum(res["load_points"][i]["lambda_per_year"] * (loads[i].customers or 0) for i in lp_ids) / cust
        saidi = sum(res["load_points"][i]["u_h_per_year"] * (loads[i].customers or 0) for i in lp_ids) / cust
        ens = sum(res["load_points"][i]["ens_mwh_per_year"] for i in lp_ids)
        rows.append(_make_row(fname, "saifi", saifi, float(ref_f["saifi"]), tol["saifi"], "rel"))
        if "saidi" in ref_f:
            rows.append(_make_row(fname, "saidi", saidi, float(ref_f["saidi"]), tol["saidi"], "rel"))
        if "ens_mwh" in ref_f:
            rows.append(_make_row(fname, "ens_mwh", ens, float(ref_f["ens_mwh"]), tol["ens_mwh"], "rel"))
    for lp_id, ref_lp in ref["load_points"].items():
        rows.append(_make_row(lp_id, "lambda_per_year",
                              float(res["load_points"][lp_id]["lambda_per_year"]),
                              float(ref_lp["lambda_per_year"]), tol["lambda_per_year"], "rel"))
        if "u_h_per_year" in ref_lp:
            rows.append(_make_row(lp_id, "u_h_per_year",
                                  float(res["load_points"][lp_id]["u_h_per_year"]),
                                  float(ref_lp["u_h_per_year"]), tol["u_h_per_year"], "rel"))

    worst = max(rows, key=lambda r: (r.rel_delta or 0.0))
    passed = bool(rows) and all(r.passed for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if passed else "FAIL",
        converged=True,
        n_compared=len(rows),
        worst_summary=f"max rel dev {(worst.rel_delta or 0.0) * 100:.2f}% ({worst.element} {worst.quantity})",
        tolerance_summary=tol_summary,
        rows=rows,
        messages=[
            "F2 SAIDI/ENS not compared: Allan's FMEA counts LP9's immediately upstream "
            "section at repair; VoltEngine credits tie backfeed at the feeder-end node "
            "(F2 has 2 of 1908 customers; system effect <0.5%).",
            "Busbar failures (Allan 0.001/yr per load point) are not modelled; "
            "effect <0.5% on load-point lambda.",
            "LP8/LP9 are small users without load-point transformers in Allan's data, "
            "matching the published lambda of 0.140/yr.",
            "ENS reference 38.4 MWh/yr is Allan's published value; recomputation from "
            "his per-feeder table gives 37.7 MWh/yr (1.8% spread, inside tolerance).",
        ],
        provenance=provenance,
    )


# IEEE Std 80 Annex B, Example 1 (square grid, no rods): published results.
# Es is the exception: the example prints 548.9 V, which its own printed factors
# do not give (400 * 0.406 * 2.272 * 1908 / 1155 = 609.6 V), so Es is checked
# against that arithmetic instead.
IEEE80_B1_INPUT = {
    "id": "B1", "bus": "b", "length_m": 70.0, "width_m": 70.0, "spacing_m": 7.0,
    "burial_depth_m": 0.5, "conductor_mm2": 67.4, "conductor_diameter_m": 0.01,
    "soil_resistivity_ohm_m": 400.0, "surface_layer_ohm_m": 2500.0, "surface_layer_m": 0.102,
    "fault_duration_s": 0.5, "body_weight_kg": 70, "split_factor": 0.6,
}
IEEE80_B1_3I0_A = 3180.0
IEEE80_B1_EXPECTED: tuple[tuple[str, float, float, str], ...] = (
    ("cs", 0.74, 0.005, "abs"),
    ("e_touch_tolerable_v", 838.2, 0.005, "rel"),
    ("e_step_tolerable_v", 2686.6, 0.005, "rel"),
    ("rg_ohm", 2.78, 0.005, "rel"),
    ("gpr_v", 5304.0, 0.005, "rel"),
    ("n", 11.0, 1e-9, "abs"),
    ("km", 0.89, 0.005, "abs"),
    ("kii", 0.57, 0.005, "abs"),
    ("kh", 1.225, 0.001, "abs"),
    ("ki", 2.272, 0.001, "abs"),
    ("em_v", 1002.1, 0.005, "rel"),
    ("ks", 0.406, 0.0005, "abs"),
    ("es_v", 400.0 * 0.406 * 2.272 * 1908.0 / 1155.0, 0.002, "rel"),
)


def _run_ieee80_annex_b1_case(case: ValidationCase) -> CaseResult:
    from voltengine.cgm.models import VoltGrid
    from voltengine.checks.earthing_ieee80 import design_earthing

    grid = VoltGrid.model_validate({
        "schema_version": "1.1", "id": "ieee80-b1", "frequency_hz": 60,
        "buses": [{"id": "b", "vn_kv": 115.0}],
        "earthing_grids": [IEEE80_B1_INPUT],
    })
    res = design_earthing(grid, {"b": IEEE80_B1_3I0_A})["grids"]["B1"]
    rows = [
        _make_row("grid B1", key, float(res[key]), ref, tol, kind)  # type: ignore[arg-type]
        for key, ref, tol, kind in IEEE80_B1_EXPECTED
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
        tolerance_summary="published rounding: rel <= 0.5% (V, ohm), abs on factors",
        rows=rows,
        messages=["Es compared with 609.6 V: the published 548.9 V does not follow from the example's own Ks, Ki, IG, LS"],
    )


def _run_ansi_motor_hand_case(case: ValidationCase) -> CaseResult:
    """Analytical IEEE C37.010 hand check on a 13.8 kV bus with utility + 3 motor brackets."""
    from voltengine.cgm.models import Bus, ExternalGrid, Load, VoltGrid
    from voltengine.solvers.ansi_c37010 import ansi_multiplying_factor, run_c37010_short_circuit

    # 13.8 kV, 60 Hz bus fed by:
    # - Utility: S_sc = 500 MVA, X/R = 15 (rx = 1/15) -> Z = 100/500 = 0.20 pu,
    #   X_u = 0.20 / sqrt(1 + (1/15)^2), R_u = X_u / 15.
    # - Motor 1 (>1000 hp, bracket 1.0/1.5): tags={"ansi_hp": "1500"}, P=1.2 MW, Q=0 -> S=1.2/0.85,
    #   X''1 = (1/6)*(100/S), X/R = 30.
    # - Motor 2 (50-1000 hp, bracket 1.2/3.0): tags={"ansi_hp": "300"}, P=0.25 MW, Q=0.15 Mvar -> S=hypot(0.25,0.15),
    #   X''2 = (1/6)*(100/S), X/R = 20.
    # - Motor 3 (<50 hp, bracket 1.67/neglected): tags={"ansi_hp": "30"}, P=0.025 MW, Q=0.018 Mvar -> S=hypot(0.025,0.018),
    #   X''3 = (1/6)*(100/S), X/R = 5.
    grid = VoltGrid(
        id="ansi-motor-hand",
        frequency_hz=60,
        buses=[Bus(id="B1", vn_kv=13.8)],
        external_grids=[ExternalGrid(id="EG", bus="B1", vm_pu=1.0, s_sc_max_mva=500.0, rx_max=1.0 / 15.0)],
        loads=[
            Load(id="M_1500", bus="B1", p_mw=1.2, q_mvar=0.0, kind="motor", tags={"ansi_hp": "1500"}),
            Load(id="M_300", bus="B1", p_mw=0.25, q_mvar=0.15, kind="motor", tags={"ansi_hp": "300"}),
            Load(id="M_30", bus="B1", p_mw=0.025, q_mvar=0.018, kind="motor", tags={"ansi_hp": "30"}),
        ],
    )
    res = run_c37010_short_circuit(grid, contact_parting_cycles=3.0, basis="total", decrement_mode="auto")
    b = res.buses["B1"]

    i_base = 100.0 / (math.sqrt(3.0) * 13.8)
    x_u = (100.0 / 500.0) / math.sqrt(1.0 + (1.0 / 15.0) ** 2)
    r_u = x_u / 15.0

    s1 = 1.2 / 0.85
    x1_sub = (1.0 / 6.0) * (100.0 / s1)
    x1_m, r1_m = 1.0 * x1_sub, (1.0 * x1_sub) / 30.0
    x1_i, r1_i = 1.5 * x1_sub, (1.5 * x1_sub) / 30.0

    s2 = math.hypot(0.25, 0.15)
    x2_sub = (1.0 / 6.0) * (100.0 / s2)
    x2_m, r2_m = 1.2 * x2_sub, (1.2 * x2_sub) / 20.0
    x2_i, r2_i = 3.0 * x2_sub, (3.0 * x2_sub) / 20.0

    s3 = math.hypot(0.025, 0.018)
    x3_sub = (1.0 / 6.0) * (100.0 / s3)
    x3_m, r3_m = 1.67 * x3_sub, (1.67 * x3_sub) / 5.0

    # Separate X-only and R-only parallel equivalents per duty
    x_m = 1.0 / (1.0 / x_u + 1.0 / x1_m + 1.0 / x2_m + 1.0 / x3_m)
    r_m = 1.0 / (1.0 / r_u + 1.0 / r1_m + 1.0 / r2_m + 1.0 / r3_m)
    x_int = 1.0 / (1.0 / x_u + 1.0 / x1_i + 1.0 / x2_i)  # <50 hp neglected
    r_int = 1.0 / (1.0 / r_u + 1.0 / r1_i + 1.0 / r2_i)

    i_m_ex = i_base / x_m
    xr_m = x_m / r_m
    i_m_1_6 = 1.6 * i_m_ex
    i_m_peak = math.sqrt(2.0) * i_m_ex * (1.0 + math.exp(-math.pi / xr_m))

    i_int_ex = i_base / x_int
    xr_int = x_int / r_int
    # Utility + induction motors have no synchronous local AC-decay sources -> NACD = 1.0 -> remote MF
    mf_ref = ansi_multiplying_factor(xr_int, 3.0, "remote_dc_only", "total")
    i_int_asym = mf_ref * i_int_ex

    rows = [
        _make_row("B1 (momentary E/X)", "momentary_ex_ka", b.momentary_ex_ka, i_m_ex, 1e-6, "rel"),
        _make_row("B1 (momentary 1.6x)", "momentary_asym_1_6_ka", b.momentary_asym_1_6_ka, i_m_1_6, 1e-6, "rel"),
        _make_row("B1 (momentary peak exact)", "momentary_peak_exact_ka", b.momentary_peak_exact_ka, i_m_peak, 1e-6, "rel"),
        _make_row("B1 (interrupting E/X)", "interrupting_ex_ka", b.interrupting_ex_ka, i_int_ex, 1e-6, "rel"),
        _make_row("B1 (interrupting X/R)", "interrupting_xr", b.interrupting_xr, xr_int, 1e-6, "rel"),
        _make_row("B1 (interrupting MF)", "mf", b.multiplying_factor, mf_ref, 1e-9, "abs"),
        _make_row("B1 (interrupting asym)", "interrupting_asym_ka", b.interrupting_asym_ka, i_int_asym, 1e-6, "rel"),
    ]
    worst_rel = max((r.rel_delta or 0.0) for r in rows)
    return CaseResult(
        case_id=case.id,
        title=case.title,
        study=case.study,
        reference_source=case.reference_source,
        status="PASS" if res.converged and all(r.passed for r in rows) else "FAIL",
        converged=res.converged,
        n_compared=len(rows),
        worst_summary=f"max rel {worst_rel * 100:.6f}%",
        tolerance_summary="rel <= 1e-6 / MF abs <= 1e-9",
        rows=rows,
        messages=list(res.messages),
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
        if case.extra.get("hand_kind") == "ansi_motor":
            return _run_ansi_motor_hand_case(case)
        if case.extra.get("hand_kind") == "ieee80_annex_b1":
            return _run_ieee80_annex_b1_case(case)
        return _run_hand_check_case(case)
    if case.study == "short_circuit_ansi":
        return _run_short_circuit_ansi_case(case)
    if case.study == "ansi_mf_sweep":
        return _run_ansi_mf_sweep_case(case)
    if case.study == "arc_flash":
        return _run_arc_flash_case(case)
    if case.study == "consistency":
        return _run_consistency_case(case)
    if case.study == "reliability":
        return _run_reliability_case(case)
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
