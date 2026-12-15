"""ANSI/IEEE C37.010 short-circuit study adapter for VoltEngine ``StudyResults``.

Delegates the full ANSI/IEEE C37.010 (and C37.13 LV) E/X calculation to
:mod:`voltengine.solvers.ansi_c37010` and maps the per-bus result into
:class:`~voltengine.cgm.models.StudyResults`:

- ``ikss_ka`` <- interrupting symmetrical E/X (kA rms)
- ``interrupting_ka`` <- MF * interrupting symmetrical E/X (kA rms)
- ``momentary_sym_ka`` <- first-cycle symmetrical duty (kA rms)
- ``delayed_sym_ka`` <- 30-cycle (time-delayed) symmetrical duty (kA rms; 3ph/2ph only)
- ``ip_ka`` <- first-cycle momentary peak (kA peak) for ``3ph``/``2ph``, or SLG peak for ``1ph``
- ``ith_ka`` <- thermal-equivalent interrupting current over ``thermal_time_s`` (kA rms)
- ``skss_mw`` <- ``sqrt(3) * vn_kv * ikss_ka`` (MVA)
- ``local_generation_fraction`` <- ``1 - NACD``
"""

from __future__ import annotations

import math
import time

from voltengine.cgm.models import ShortCircuitBusResult, StudyResults, VoltGrid
from voltengine.solvers.ansi_c37010 import run_c37010_short_circuit


def run_ansi_short_circuit(
    grid: VoltGrid,
    rules: dict | None = None,
    fault: str = "3ph",
    case: str = "max",
    write_back: bool = False,
    started: float | None = None,
    contact_parting_cycles: float = 3.0,
    thermal_time_s: float = 1.0,
) -> StudyResults:
    """Run ANSI/IEEE C37.010 E/X short-circuit study and map into ``StudyResults``."""
    started = started if started is not None else time.perf_counter()
    results = StudyResults(
        study="short_circuit",
        converged=False,
        solver="ANSI/IEEE C37.010 E/X",
        solver_version="ansi-c37010-2.0",
        fault=fault,
        case=case,
    )

    if fault not in ("3ph", "2ph", "1ph") or case not in ("max", "min"):
        results.messages.append(
            "ANSI C37.010 supports '3ph', '2ph' and '1ph' faults only "
            f"(requested fault={fault!r}, case={case!r})."
        )
        results.elapsed_ms = (time.perf_counter() - started) * 1000.0
        return results

    c37 = run_c37010_short_circuit(
        grid,
        fault=fault,  # type: ignore[arg-type]
        case=case,  # type: ignore[arg-type]
        prefault_voltage_pu=1.0,
        contact_parting_cycles=contact_parting_cycles,
        thermal_time_s=thermal_time_s,
        impedance_method="e_over_x",
        basis="total",
        decrement_mode="auto",
        include_motors=True,
    )
    results.messages.extend(c37.messages)
    results.messages.extend(c37.assumptions)
    results.converged = c37.converged

    for bus_id, bus_res in c37.buses.items():
        ik_ka = float(bus_res.interrupting_ex_ka)
        if fault == "1ph":
            if ik_ka <= 0.0:
                ip_ka = 0.0
            elif math.isfinite(bus_res.interrupting_xr) and bus_res.interrupting_xr > 0.0:
                ip_ka = math.sqrt(2.0) * ik_ka * (1.0 + math.exp(-math.pi / bus_res.interrupting_xr))
            else:
                ip_ka = 2.0 * math.sqrt(2.0) * ik_ka
        else:
            ip_ka = float(bus_res.momentary_peak_exact_ka)

        results.short_circuit[bus_id] = ShortCircuitBusResult(
            ikss_ka=ik_ka,
            ip_ka=float(ip_ka),
            ith_ka=float(bus_res.ith_ka),
            skss_mw=float(math.sqrt(3.0) * bus_res.vn_kv * ik_ka),
            interrupting_ka=float(bus_res.interrupting_asym_ka),
            local_generation_fraction=float(bus_res.local_generation_fraction),
            momentary_sym_ka=float(bus_res.momentary_sym_ka),
            delayed_sym_ka=(float(bus_res.delayed_sym_ka) if bus_res.delayed_sym_ka is not None else None),
        )

    results.elapsed_ms = (time.perf_counter() - started) * 1000.0
    if rules is not None and results.converged:
        from voltengine.checks.rules import evaluate_short_circuit

        results.violations = evaluate_short_circuit(grid, results, rules)
    if write_back:
        grid.results["short_circuit"] = results
    return results
