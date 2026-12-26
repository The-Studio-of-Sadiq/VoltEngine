"""Shared IEEE 1584 arc-flash study runner for API, MCP and reports."""

from __future__ import annotations

from typing import Any

from voltengine.cgm.models import VoltGrid
from voltengine.checks.arc_flash import (
    NO_FAULT_CURRENT,
    _range_error_2002,
    arc_flash_at_buses,
    arcing_current_2002,
    has_fault_current,
    normalise_equipment_type,
    resolve_2002_bus_options,
)
from voltengine.checks.arc_flash_2018 import (
    CONFIGS,
    _range_error_2018,
    arc_flash_2018,
    arcing_currents_2018,
    typical_geometry,
)
from voltengine.checks.tcc import clearing_times_from_relays
from voltengine.solvers.bus_fusion import fuse_buses, name_some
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


def _spread_clearing_times(
    grid: VoltGrid,
    groups: dict[str, tuple[str, ...]],
    times: dict[str, float],
    *,
    reduced: bool,
) -> tuple[dict[str, float], dict[str, str], list[str]]:
    """Give the time entered for one bus to all buses that closed bus switches join to it.

    Returns the times, for each bus that took its time from another the bus it came
    from, and a message for each group with different times.
    """
    spread = dict(times)
    inherited: dict[str, str] = {}
    msgs: list[str] = []
    for group in groups.values():
        if len(group) < 2:
            continue
        entered = [bid for bid in group if bid in times]
        if not entered:
            continue
        values = [times[bid] for bid in entered]
        max_val = max(values)
        donor = next(bid for bid in entered if times[bid] == max_val)
        if len(set(values)) > 1:
            label = name_some(grid, entered)
            kind = "clearing times for the reduced arcing current" if reduced else "clearing times"
            msgs.append(
                f"{label}: different {kind} are entered for busbars joined by closed bus switches. "
                f"The longest, {max_val:g} s, is used for all of them."
            )
        for bid in group:
            spread[bid] = max_val
            if bid not in times or times[bid] != max_val:
                inherited[bid] = donor
    return spread, inherited, msgs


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
    spread_messages: list[str] = []
    inherited_avg: dict[str, str] = {}
    inherited_min: dict[str, str] = {}
    if clearing or clearing_min:
        fusion = fuse_buses(grid)
        if fusion.merged_switch_count > 0:
            clearing, inherited_avg, msgs_avg = _spread_clearing_times(
                grid, fusion.groups, clearing, reduced=False
            )
            clearing_min, inherited_min, msgs_min = _spread_clearing_times(
                grid, fusion.groups, clearing_min, reduced=True
            )
            spread_messages.extend(msgs_avg)
            spread_messages.extend(msgs_min)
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

    raw_eq_type = opts.get("equipment_type")
    study_eq_type = normalise_equipment_type(raw_eq_type) if raw_eq_type is not None else None
    raw_eq_types = opts.get("equipment_types")
    if raw_eq_types is None:
        eq_types: dict[str, str] = {}
    elif not isinstance(raw_eq_types, dict):
        raise ValueError("equipment_types must be a mapping of bus id to equipment type")
    else:
        eq_types = {k: normalise_equipment_type(v) for k, v in raw_eq_types.items()}
    bus_ids = {bus.id for bus in grid.buses}
    unknown_eq_buses = [bid for bid in eq_types if bid not in bus_ids]

    study_cfg = opts.get("electrode_config")
    raw_grounded = opts.get("grounded")
    kw2002: dict[str, Any] = {}
    if edition == "2002":
        if raw_grounded is not None and not isinstance(raw_grounded, bool):
            raise ValueError("grounded must be a boolean")
        resolve_2002_bus_options(1.0, equipment_type=study_eq_type, electrode_config=study_cfg)
        if gap_mm is not None:
            kw2002["gap_mm"] = gap_mm
        if working_distance_mm is not None:
            kw2002["working_distance_mm"] = working_distance_mm
        if study_cfg is not None:
            kw2002["electrode_config"] = study_cfg
        if raw_grounded is not None:
            kw2002["grounded"] = raw_grounded
        if study_eq_type is not None:
            kw2002["equipment_type"] = study_eq_type
        if eq_types:
            kw2002["equipment_types"] = eq_types

    sc = run_short_circuit(grid, fault="3ph", case=case, standard=standard)
    if not sc.converged:
        raise ShortCircuitConvergenceError(sc.messages)

    buses = {bus.id: bus for bus in grid.buses}
    sc_map = sc.short_circuit or {}

    range_errors: dict[str, str] = {}
    bolted_a: dict[str, float] = {}
    arcing_a: dict[str, tuple[float, ...]] = {}
    for bus_id, sc_row in sorted(sc_map.items()):
        bus = buses.get(bus_id)
        voc_kv = float(getattr(bus, "vn_kv", 0.0) or 0.0)
        if voc_kv <= 0.0 or not has_fault_current(sc_row):
            continue
        ik_ka = float(sc_row.ikss_ka)
        bus_name = bus.name or bus_id
        if edition == "2018":
            typical = typical_geometry(voc_kv)
            bus_gap = gap_mm if gap_mm is not None else typical["gap_mm"]
            bus_dist = (
                working_distance_mm
                if working_distance_mm is not None
                else typical["working_distance_mm"]
            )
            range_err = _range_error_2018(
                voc_kv, ik_ka, bus_gap, bus_dist, bus_name=bus_name
            )
            if range_err is not None:
                range_errors[bus_id] = range_err
                continue
            bolted_a[bus_id] = ik_ka * 1000.0
            iarc, iarc_min = arcing_currents_2018(voc_kv, ik_ka, bus_gap, config)
            arcing_a[bus_id] = (iarc * 1000.0, iarc_min * 1000.0)
        else:
            _, bus_cfg, bus_gap, _ = resolve_2002_bus_options(
                voc_kv,
                equipment_type=study_eq_type,
                electrode_config=study_cfg,
                gap_mm=gap_mm,
                working_distance_mm=working_distance_mm,
                bus_equipment_type=eq_types.get(bus_id),
            )
            range_err = _range_error_2002(voc_kv, ik_ka, bus_gap, bus_name=bus_name)
            if range_err is not None:
                range_errors[bus_id] = range_err
                continue
            bolted_a[bus_id] = ik_ka * 1000.0
            ias = arcing_current_2002(
                voc_kv,
                ik_ka,
                gap_mm=bus_gap,
                electrode_config=bus_cfg,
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

    unused_min_buses: list[str] = []
    lv_high_band_buses: list[str] = []
    if edition == "2018":
        rows: list[dict[str, Any]] = []
        for bus_id, sc_row in sorted(sc_map.items()):
            bus = buses.get(bus_id)
            bus_name_raw = bus.name if bus is not None else ""
            voc_kv = float(getattr(bus, "vn_kv", 0.0) or 0.0)
            if voc_kv <= 0.0 or not has_fault_current(sc_row):
                rows.append({
                    "bus_id": bus_id,
                    "bus_name": bus_name_raw,
                    "edition": "2018",
                    "error": NO_FAULT_CURRENT,
                })
                continue
            if bus_id in range_errors:
                rows.append({
                    "bus_id": bus_id,
                    "bus_name": bus_name_raw,
                    "edition": "2018",
                    "error": range_errors[bus_id],
                })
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

            bus_gap = gap_mm if gap_mm is not None else typical["gap_mm"]
            bus_dist = (
                working_distance_mm
                if working_distance_mm is not None
                else typical["working_distance_mm"]
            )
            bus_enc = enclosure_tuple if enclosure_tuple is not None else typical["enclosure_mm"]

            result = arc_flash_2018(
                voc_kv=voc_kv,
                bolted_fault_ka=float(sc_row.ikss_ka),
                gap_mm=bus_gap,
                working_distance_mm=bus_dist,
                electrode_configuration=config,
                enclosure_mm=bus_enc,
                clearing_time_s=clearing_s,
                clearing_time_min_s=clearing_min_s,
                bus_name=bus.name or bus_id,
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
            if "incident_energy_cal_cm2" in result:
                assumptions: list[str] = []
                if voc_kv <= 15.0:
                    gap_src = "entered" if gap_mm is not None else "typical value"
                    assumptions.append(f"electrode gap {bus_gap:g} mm ({gap_src})")
                dist_src = "entered" if working_distance_mm is not None else "typical value"
                assumptions.append(f"working distance {bus_dist:g} mm ({dist_src})")
                if config not in ("VOA", "HOA") and voc_kv <= 15.0:
                    h, w, enc_d = bus_enc
                    enc_src = "entered" if enclosure_tuple is not None else "typical value"
                    assumptions.append(f"enclosure {h:g} x {w:g} x {enc_d:g} mm ({enc_src})")
                if 0.6 < voc_kv <= 1.0 and (gap_mm is None or working_distance_mm is None):
                    used = []
                    if working_distance_mm is None:
                        used.append("the shorter typical distance (panel, 457.2 mm)")
                    if gap_mm is None:
                        used.append("the wider typical gap (low voltage switchgear, 32 mm)")
                    assumptions.append(
                        f"601 V to 1 kV is taken as low voltage equipment: {' and '.join(used)}. "
                        "Enter the real values for other equipment, such as 5 kV class switchgear."
                    )
                    lv_high_band_buses.append(bus_id)
                row_out["assumptions"] = assumptions
                if voc_kv > 15.0 and bus_id in clearing_min:
                    unused_min_buses.append(bus_id)
            if "clearing_time_min_s" in result:
                row_out["clearing_source_min"] = source_min
            if derived:
                reduced_entry = (
                    None
                    if bus_id in clearing_min
                    else (derived[1] if len(derived) > 1 else derived[0])
                )
                gov_entry = reduced_entry if governing == "reduced" else derived[0]
                if gov_entry is not None:
                    row_out["protecting_relay"] = gov_entry["relay_id"]
                row_out["relay_operating_time_s"] = derived[0]["relay_time_s"]
                row_out["relay_current_a"] = derived[0]["relay_current_a"]
                if "clearing_time_min_s" in result and reduced_entry is not None:
                    row_out["relay_operating_time_min_s"] = reduced_entry["relay_time_s"]
                    row_out["relay_current_min_a"] = reduced_entry["relay_current_a"]
            rows.append(row_out)
    else:
        rows = arc_flash_at_buses(
            grid,
            sc,
            clearing_times=clearing or None,
            clearing_times_min=clearing_min or None,
            default_time_s=default_time_s,
            derived=derived_clearing if clearing_from_tcc else None,
            max_exposure_s=max_exposure_s,
            **kw2002,
        )
        for row in rows:
            if (
                "incident_energy_cal_cm2" in row
                and row["bus_id"] in clearing_min
                and float(row.get("v_kv", 0.0)) >= 1.0
            ):
                unused_min_buses.append(row["bus_id"])

    for row in rows:
        if "assumptions" not in row:
            continue
        bid = row["bus_id"]
        if bid in inherited_avg:
            donor = inherited_avg[bid]
            donor_label = (buses[donor].name or "").strip() or donor
            row["assumptions"].append(
                f"clearing time entered for {donor_label}, joined by a closed bus switch"
            )
        if bid in inherited_min:
            v_bus = float(getattr(buses.get(bid), "vn_kv", 0.0) or 0.0)
            has_reduced = (edition == "2002" and v_bus < 1.0) or (edition == "2018" and v_bus <= 15.0)
            if has_reduced and inherited_min[bid] != inherited_avg.get(bid):
                donor_min = inherited_min[bid]
                donor_min_label = (buses[donor_min].name or "").strip() or donor_min
                row["assumptions"].append(
                    f"clearing time for the reduced arcing current entered for {donor_min_label}, "
                    "joined by a closed bus switch"
                )

    prefix_messages: list[str] = []
    if range_errors:
        range_items = list(range_errors.items())
        prefix_messages.extend(text for _, text in range_items[:5])
        if len(range_items) > 5:
            rest = [bid for bid, _ in range_items[5:]]
            prefix_messages.append(
                f"{name_some(grid, rest)}: also outside the range of the "
                f"IEEE 1584-{edition} model, so no arc energy is given."
            )
    prefix_messages.extend(spread_messages)
    if unknown_eq_buses:
        prefix_messages.append(
            f"Equipment type given for a busbar that is not in the project: {', '.join(unknown_eq_buses)}."
        )
    if unused_min_buses:
        prefix_messages.append(
            f"{name_some(grid, unused_min_buses)}: the clearing time entered for the reduced "
            "arcing current is not used, because the calculation at this voltage has one "
            "arcing current only. Enter the longer time as the clearing time."
        )
    if default_limited_buses:
        messages.insert(
            0,
            f"{name_some(grid, default_limited_buses)}: clearing time of {default_time_s:g} s "
            f"was limited to the exposure limit of {max_exposure_s:g} s.",
        )
    if prefix_messages:
        messages = [*prefix_messages, *messages]
    # Last: the web status line shows only the first message, and the ones above matter more.
    if lv_high_band_buses:
        messages.append(
            f"{name_some(grid, lv_high_band_buses)}: above 600 V and up to 1 kV the typical "
            "values of low voltage equipment are used where none are entered (gap 32 mm, "
            "working distance 457.2 mm). Enter the real values for other equipment."
        )
    if edition == "2018" and (study_eq_type is not None or eq_types):
        messages.append(
            "The IEEE 1584-2018 edition does not use the equipment type. "
            "Enter electrode configuration, gap, working distance and enclosure instead."
        )

    resp: dict[str, Any] = {"rows": rows, "edition": edition, "solver": sc.solver}
    if messages:
        resp["messages"] = messages
    return resp
