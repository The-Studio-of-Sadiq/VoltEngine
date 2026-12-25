"""Shared IEEE 1584 arc-flash study runner for API, MCP and reports."""

from __future__ import annotations

from typing import Any

from voltengine.cgm.models import VoltGrid
from voltengine.checks.arc_flash import (
    NO_FAULT_CURRENT,
    arc_flash_at_buses,
    arcing_current_2002,
    has_fault_current,
)
from voltengine.checks.arc_flash_2018 import (
    CONFIGS,
    arc_flash_2018,
    arcing_currents_2018,
    typical_geometry,
)
from voltengine.checks.tcc import clearing_times_from_relays
from voltengine.solvers.bus_fusion import name_some
from voltengine.solvers.studies import run_short_circuit


class ShortCircuitConvergenceError(ValueError):
    """Raised when the underlying short-circuit study does not converge."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__(f"Short circuit did not converge: {self.errors}")


def _positive_float(value: Any, name: str) -> float:
    val = float(value)
    if val <= 0.0:
        raise ValueError(f"{name} must be positive")
    return val


def arc_flash_study(grid: VoltGrid, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run an IEEE 1584 (2002 or 2018) arc-flash study on ``grid``.

    Order: short circuit, arcing currents, relay clearing times (when
    ``clearing_from_tcc`` is true), then incident-energy calculation.
    Raises ``ValueError`` for invalid options or a non-converged short-circuit
    study (``ShortCircuitConvergenceError`` carries ``.errors``).
    """
    opts = options or {}
    case = opts.get("case", "max")
    standard = opts.get("standard")
    edition = str(opts.get("edition", "2002")).lower()
    if edition not in ("2002", "2018"):
        raise ValueError(f"Unsupported arc-flash edition: {edition!r} (expected '2002' or '2018')")

    default_time_s = _positive_float(opts.get("default_time_s", 0.2), "default_time_s")
    clearing = {k: _positive_float(v, f"clearing_times[{k}]") for k, v in (opts.get("clearing_times") or {}).items()}
    clearing_min = {
        k: _positive_float(v, f"clearing_times_min[{k}]")
        for k, v in (opts.get("clearing_times_min") or {}).items()
    }
    clearing_from_tcc = bool(opts.get("clearing_from_tcc"))

    raw_brk = opts.get("tcc_breaker_time_s")
    breaker_time_assumed = "tcc_breaker_time_s" not in opts or raw_brk is None
    breaker_time_s = 0.05 if breaker_time_assumed else float(raw_brk)
    if breaker_time_s < 0.0:
        raise ValueError("tcc_breaker_time_s must be non-negative")

    raw_exp = opts.get("max_exposure_s")
    max_exposure_s = _positive_float(raw_exp, "max_exposure_s") if raw_exp is not None else None

    gap_mm = _positive_float(opts["gap_mm"], "gap_mm") if opts.get("gap_mm") is not None else None
    working_distance_mm = (
        _positive_float(opts["working_distance_mm"], "working_distance_mm")
        if opts.get("working_distance_mm") is not None
        else None
    )

    config = str(opts.get("electrode_configuration", "VCB")).upper()
    enclosure = opts.get("enclosure_mm")
    enclosure_tuple: tuple[float, float, float] | None = None
    if edition == "2018":
        if config not in CONFIGS:
            raise ValueError(f"Unknown electrode configuration: {config!r} (expected one of {CONFIGS})")
        if enclosure is not None:
            vals = tuple(float(v) for v in enclosure)
            if len(vals) != 3 or any(v <= 0.0 for v in vals):
                raise ValueError("enclosure_mm must contain 3 positive dimensions [h, w, d]")
            enclosure_tuple = vals  # type: ignore[assignment]

    kw2002: dict[str, Any] = {}
    if edition == "2002":
        if gap_mm is not None:
            kw2002["gap_mm"] = gap_mm
        if working_distance_mm is not None:
            kw2002["working_distance_mm"] = working_distance_mm
        if opts.get("electrode_config") is not None:
            kw2002["electrode_config"] = str(opts["electrode_config"])
        if opts.get("grounded") is not None:
            kw2002["grounded"] = bool(opts["grounded"])

    sc = run_short_circuit(grid, fault="3ph", case=case, standard=standard)
    if not sc.converged:
        raise ShortCircuitConvergenceError(sc.messages)

    buses = {bus.id: bus for bus in grid.buses}
    sc_map = sc.short_circuit or {}

    bolted_a: dict[str, float] = {}
    arcing_a: dict[str, tuple[float, ...]] = {}
    for bus_id, sc_row in sorted(sc_map.items()):
        bus = buses.get(bus_id)
        voc_kv = float(getattr(bus, "vn_kv", 0.0) or 0.0)
        if voc_kv <= 0.0 or not has_fault_current(sc_row):
            continue
        ik_ka = float(sc_row.ikss_ka)
        bolted_a[bus_id] = ik_ka * 1000.0
        if edition == "2018":
            typical = typical_geometry(voc_kv)
            bus_gap = gap_mm if gap_mm is not None else typical["gap_mm"]
            iarc, iarc_min = arcing_currents_2018(voc_kv, ik_ka, bus_gap, config)
            arcing_a[bus_id] = (iarc * 1000.0, iarc_min * 1000.0)
        else:
            ias = arcing_current_2002(
                voc_kv,
                ik_ka,
                gap_mm=gap_mm,
                electrode_config=kw2002.get("electrode_config", "box"),
            )
            arcing_a[bus_id] = tuple(ia * 1000.0 for ia in ias)

    derived_clearing: dict[str, list[dict]] = {}
    messages: list[str] = []
    if clearing_from_tcc:
        derived_clearing = clearing_times_from_relays(
            grid,
            bolted_a,
            arcing_a,
            breaker_time_s=breaker_time_s,
            default_time_s=default_time_s,
            max_exposure_s=max_exposure_s,
            entered=clearing,
            messages=messages,
            standard=standard,
            case=case,
            breaker_time_assumed=breaker_time_assumed,
        )

    default_limited_buses: list[str] = []
    if max_exposure_s is not None and default_time_s > max_exposure_s:
        for bus_id in arcing_a:
            if bus_id not in clearing and bus_id not in derived_clearing:
                default_limited_buses.append(bus_id)

    if edition == "2018":
        rows: list[dict[str, Any]] = []
        for bus_id, sc_row in sorted(sc_map.items()):
            bus = buses.get(bus_id)
            voc_kv = float(getattr(bus, "vn_kv", 0.0) or 0.0)
            if voc_kv <= 0.0 or not has_fault_current(sc_row):
                rows.append({"bus_id": bus_id, "edition": "2018", "error": NO_FAULT_CURRENT})
                continue
            typical = typical_geometry(voc_kv)
            derived = None if bus_id in clearing else derived_clearing.get(bus_id)

            avg_limited = False
            min_limited = False
            if bus_id in clearing:
                clearing_s, source = clearing[bus_id], "entered"
            elif derived:
                clearing_s, source = float(derived[0]["time_s"]), derived[0]["source"]
                avg_limited = bool(derived[0].get("exposure_limited", False))
            else:
                clearing_s, source = default_time_s, "default"
                if max_exposure_s is not None and clearing_s > max_exposure_s:
                    clearing_s = max_exposure_s
                    avg_limited = True

            if bus_id in clearing_min:
                clearing_min_s, source_min = clearing_min[bus_id], "entered"
            elif bus_id in clearing:
                clearing_min_s, source_min = clearing[bus_id], "entered"
            elif derived:
                reduced_entry = derived[1] if len(derived) > 1 else derived[0]
                clearing_min_s, source_min = float(reduced_entry["time_s"]), reduced_entry["source"]
                min_limited = bool(reduced_entry.get("exposure_limited", False))
            else:
                clearing_min_s, source_min = clearing_s, source
                min_limited = avg_limited

            result = arc_flash_2018(
                voc_kv=voc_kv,
                bolted_fault_ka=float(sc_row.ikss_ka),
                gap_mm=gap_mm if gap_mm is not None else typical["gap_mm"],
                working_distance_mm=(
                    working_distance_mm
                    if working_distance_mm is not None
                    else typical["working_distance_mm"]
                ),
                electrode_configuration=config,
                enclosure_mm=enclosure_tuple if enclosure_tuple is not None else typical["enclosure_mm"],
                clearing_time_s=clearing_s,
                clearing_time_min_s=clearing_min_s,
            )
            governing = result.get("governing_case", "average")
            row_limited = (
                min_limited
                if governing == "reduced" and "clearing_time_min_s" in result
                else avg_limited
            )
            row_out: dict[str, Any] = {
                "bus_id": bus_id,
                **result,
                "clearing_time_s": clearing_s,
                "clearing_source": source,
                "exposure_limited": row_limited,
            }
            if "clearing_time_min_s" in result:
                row_out["clearing_source_min"] = source_min
            if derived:
                reduced_entry = derived[1] if len(derived) > 1 else derived[0]
                gov_entry = reduced_entry if governing == "reduced" else derived[0]
                row_out["protecting_relay"] = gov_entry["relay_id"]
                row_out["relay_operating_time_s"] = derived[0]["relay_time_s"]
                row_out["relay_current_a"] = derived[0]["relay_current_a"]
                if "clearing_time_min_s" in result:
                    row_out["relay_operating_time_min_s"] = reduced_entry["relay_time_s"]
                    row_out["relay_current_min_a"] = reduced_entry["relay_current_a"]
            rows.append(row_out)
    else:
        rows = arc_flash_at_buses(
            grid,
            sc,
            clearing_times=clearing or None,
            default_time_s=default_time_s,
            derived=derived_clearing if clearing_from_tcc else None,
            max_exposure_s=max_exposure_s,
            **kw2002,
        )

    if default_limited_buses:
        messages.insert(
            0,
            f"{name_some(grid, default_limited_buses)}: clearing time of {default_time_s:g} s "
            f"was limited to the exposure limit of {max_exposure_s:g} s.",
        )

    resp: dict[str, Any] = {"rows": rows, "edition": edition, "solver": sc.solver}
    if messages:
        resp["messages"] = messages
    return resp
