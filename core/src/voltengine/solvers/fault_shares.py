"""Source-only short-circuit branch currents for arc-flash relay timing.

Runs pandapower IEC 60909 with ``branch_results=True`` on a copy of the grid
with motors, static generators, storages and loads removed so relays are not
credited with decaying motor/inverter contributions. For ANSI_C37 studies,
circuit currents are scaled by ``min(1, I_ANSI / I_IEC)`` so E/X never inflates
relay currents above the impedance-based current when cable R matters.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandapower.shortcircuit as sc

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.pandapower_bridge import to_pandapower
from voltengine.solvers.studies import (
    _endtemp_message,
    _fill_unused_endtemp,
    _missing_endtemp_lines,
    _power_station_gen_conflicts,
    run_short_circuit,
)


@dataclass(frozen=True)
class SupplyFaultCurrents:
    """Per-fault-bus total and per-circuit terminal currents in primary amperes."""

    total_a: dict[str, float] = field(default_factory=dict)
    branch_a: dict[tuple[str, str], dict[str, float]] = field(default_factory=dict)
    scale: dict[str, float] = field(default_factory=dict)
    error: str | None = None


def supply_fault_currents(
    grid: VoltGrid,
    *,
    standard: str | None = None,
    case: str = "max",
) -> SupplyFaultCurrents:
    """Compute source-only 3-phase fault currents per branch terminal (A/circuit)."""
    update: dict[str, Any] = {
        "motors": [],
        "static_generators": [],
        "storages": [],
        "loads": [],
    }
    if standard == "ANSI_C37" and case == "min":
        # ANSI ignores line end temperature; supply 20 C so pandapower IEC min keeps 20 C resistance.
        update["lines"] = [
            ln if ln.endtemp_degree is not None else ln.model_copy(update={"endtemp_degree": 20.0})
            for ln in grid.lines
        ]
    g0 = grid.model_copy(update=update)
    if not any(src.in_service for src in g0.external_grids):
        return SupplyFaultCurrents(
            error="No in-service external grid for supply fault current calculation."
        )
    missing_sc = [
        src.id
        for src in g0.external_grids
        if src.in_service
        and (src.s_sc_max_mva if case == "max" else src.s_sc_min_mva) is None
    ]
    if missing_sc:
        return SupplyFaultCurrents(
            error=f"External grid(s) missing short-circuit power for {case} case: {', '.join(missing_sc)}."
        )
    missing_gens = []
    for gen in g0.generators:
        if not gen.in_service:
            continue
        fields = [
            label
            for name, label in (
                ("xdss_pu", "subtransient reactance X''d"),
                ("cos_phi", "rated power factor"),
            )
            if getattr(gen, name) is None
        ]
        if fields:
            missing_gens.append(f"generator {gen.id} ({', '.join(fields)})")
    if missing_gens:
        return SupplyFaultCurrents(
            error=f"Supply fault current run needs missing data: {'; '.join(missing_gens)}."
        )
    ps_conflicts = _power_station_gen_conflicts(g0)
    if ps_conflicts:
        return SupplyFaultCurrents(error=" ".join(ps_conflicts))
    if case == "min":
        missing_endtemp = _missing_endtemp_lines(g0)
        if missing_endtemp:
            return SupplyFaultCurrents(error=_endtemp_message(missing_endtemp))

    try:
        net, ids = to_pandapower(g0, mode="short_circuit")
        if case == "min":
            _fill_unused_endtemp(net)
        sc.calc_sc(
            net,
            fault="3ph",
            case=case,
            branch_results=True,
            return_all_currents=True,
        )
    except Exception as exc:
        return SupplyFaultCurrents(error=str(exc))

    tot: dict[str, float] = {}
    for bus in g0.buses:
        if not bus.in_service:
            continue
        idx = ids.pp_ref(bus.id)
        if idx not in net.res_bus_sc.index:
            tot[bus.id] = 0.0
            continue
        val = float(net.res_bus_sc.ikss_ka[idx])
        tot[bus.id] = val * 1e3 if math.isfinite(val) and val > 0.0 else 0.0

    scale = dict.fromkeys(tot, 1.0)
    if standard == "ANSI_C37":
        ansi = run_short_circuit(g0, fault="3ph", case=case, standard="ANSI_C37")
        if not ansi.converged:
            return SupplyFaultCurrents(
                error="; ".join(ansi.messages) or "ANSI short-circuit run failed."
            )
        for bus_id, t_a in tot.items():
            if t_a > 0.0 and bus_id in ansi.short_circuit:
                i_ansi = float(ansi.short_circuit[bus_id].ikss_ka) * 1e3
                # Cap at 1.0 so E/X without cable R cannot speed up LV relays.
                scale[bus_id] = (
                    min(1.0, i_ansi / t_a)
                    if math.isfinite(i_ansi) and i_ansi >= 0.0
                    else 0.0
                )
            else:
                scale[bus_id] = 0.0

    branch_a: dict[tuple[str, str], dict[str, float]] = {}
    fault_buses = list(tot)
    fault_pp_refs = [ids.pp_ref(b) for b in fault_buses]
    scale_arr = np.array([scale[b] for b in fault_buses], dtype=float)
    unstacked_cache: dict[tuple[str, str], Any] = {}

    def _put(el_id: str, bus_id: str, table: str, col: str, parallel: int) -> None:
        cache_key = (table, col)
        if cache_key not in unstacked_cache:
            df = net.get(table)
            if df is None or df.empty or col not in df.columns:
                unstacked_cache[cache_key] = None
            else:
                unstacked_cache[cache_key] = df[col].unstack(level="bus")
        tbl = unstacked_cache[cache_key]
        if tbl is None:
            branch_a[el_id, bus_id] = dict.fromkeys(tot, 0.0)
            return
        pp_idx = ids.pp_ref(el_id)
        if pp_idx not in tbl.index:
            branch_a[el_id, bus_id] = dict.fromkeys(tot, 0.0)
            return
        n = max(int(parallel or 1), 1)
        row = tbl.loc[pp_idx].reindex(fault_pp_refs).to_numpy(dtype=float)
        row = np.where(np.isfinite(row), row, 0.0) * (1e3 / n) * scale_arr
        branch_a[el_id, bus_id] = dict(zip(fault_buses, row.tolist()))

    for ln in g0.lines:
        if ln.in_service:
            _put(ln.id, ln.from_bus, "res_line_sc", "ikss_from_ka", ln.parallel)
            _put(ln.id, ln.to_bus, "res_line_sc", "ikss_to_ka", ln.parallel)
    for tr in g0.transformers:
        if tr.in_service:
            _put(tr.id, tr.hv_bus, "res_trafo_sc", "ikss_hv_ka", tr.parallel)
            _put(tr.id, tr.lv_bus, "res_trafo_sc", "ikss_lv_ka", tr.parallel)
    for t3 in g0.transformers3w:
        if t3.in_service:
            for w in ("hv", "mv", "lv"):
                _put(t3.id, getattr(t3, f"{w}_bus"), "res_trafo3w_sc", f"ikss_{w}_ka", 1)

    total_a = {bus_id: t_a * scale[bus_id] for bus_id, t_a in tot.items()}
    return SupplyFaultCurrents(
        total_a=total_a,
        branch_a=branch_a,
        scale=scale,
        error=None,
    )
