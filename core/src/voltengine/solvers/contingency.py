"""N-1 contingency analysis for VoltGrid."""

from __future__ import annotations

from types import SimpleNamespace

from voltengine.cgm.models import VoltGrid, StudyResults
from voltengine.solvers.bus_fusion import fuse_buses, supply_buses
from voltengine.solvers.dynamics import generator_powers_from_balance
from voltengine.solvers.motor_loads import motors_as_loads
from voltengine.solvers.studies import _isolated_buses, _without_loading, run_load_flow


KINDS = ("line", "transformer", "transformer3w", "generator", "static_generator")
BRANCH_NAMES = {"line": "Line", "transformer": "Transformer", "transformer3w": "Three-winding transformer"}
SLACK_TOLERANCE = 0.01  # Part of the rating; the LP study leaves out the losses that the slack generator covers.


def _deep_copy_grid(grid: VoltGrid) -> VoltGrid:
    return VoltGrid.model_validate(grid.model_dump())


def _get_element(grid: VoltGrid, kind: str, element_id: str):
    mapping = {
        "line": grid.lines,
        "transformer": grid.transformers,
        "transformer3w": grid.transformers3w,
        "generator": grid.generators,
        "static_generator": grid.static_generators,
        "storage": grid.storages,
    }
    collection = mapping.get(kind)
    if collection is None:
        raise ValueError(f"Unknown kind: {kind}")
    for element in collection:
        if element.id == element_id:
            return element
    raise ValueError(f"Element {element_id!r} of kind {kind!r} not found")


def outage_grid(grid: VoltGrid, kind: str, element_id: str) -> VoltGrid:
    """Return a deep copy of grid with the specified element set to in_service=False."""
    if kind not in ("line", "transformer", "transformer3w", "generator", "static_generator", "storage"):
        raise ValueError(f"Unsupported kind for outage: {kind!r}")
    new_grid = _deep_copy_grid(grid)
    element = _get_element(new_grid, kind, element_id)
    element.in_service = False
    return new_grid


def _slack_outputs(results: StudyResults, grid: VoltGrid) -> dict[str, dict[str, float]]:
    """MW, rating and entered MW limit of each slack generator, except those on a bus with an external grid."""
    slack = {g.id: g for g in grid.generators if g.in_service and g.slack}
    if not slack or not results.converged:
        return {}
    fusion = fuse_buses(motors_as_loads(grid))
    rows = {
        rep: SimpleNamespace(
            p_mw=sum(results.buses[b].p_mw for b in group),
            q_mvar=sum(results.buses[b].q_mvar for b in group),
            vm_pu=results.buses[rep].vm_pu,
        )
        for rep, group in fusion.groups.items()
    }
    powers = generator_powers_from_balance(fusion.reduced_grid, SimpleNamespace(buses=rows))
    return {
        gid: {"p_mw": powers[gid][0], "sn_mva": float(gen.sn_mva)}
        | ({} if gen.max_p_mw is None else {"max_p_mw": float(gen.max_p_mw)})
        for gid, gen in slack.items()
        if gid in powers
    }


def slack_excess(summary: dict) -> tuple[float, str] | None:
    """The slack generator furthest outside its rating, as (excess in parts of the rating, text)."""
    worst = None
    for gid, out in summary.get("slack_generators", {}).items():
        p, sn = out["p_mw"], out["sn_mva"]
        limit = out.get("max_p_mw", sn)
        excess = max(p - limit, -p) / sn
        if excess > SLACK_TOLERANCE and (worst is None or excess > worst[0]):
            need = f"give {p:.1f} MW" if p > 0 else f"take in {-p:.1f} MW"
            against = (
                f"with a limit of {limit:g} MW"
                if p > 0 and "max_p_mw" in out
                else f"on a rating of {sn:g} MVA"
            )
            worst = excess, f"Slack generator {gid} has to {need} {against}"
    return worst


def slack_rating_messages(base: dict, contingencies: list[dict]) -> list[str]:
    """Slack generators outside their rating in the base case and after the worst outage."""
    out = []
    if in_base := slack_excess(base):
        out.append(f"{in_base[1]} in the base case.")
    over = [(*found, c["element_id"]) for c in contingencies if (found := slack_excess(c))]
    if over:
        _, text, outage = max(over)
        out.append(
            f"{text} after the outage of {outage}; {len(over)} outage(s) put a slack generator "
            "outside its rating."
        )
    return out


def _summarize_results(results: StudyResults, grid: VoltGrid, rules: dict | None = None) -> dict:
    converged = results.converged
    worst: dict[str, tuple[float, str]] = {}
    min_vm = float("inf")
    max_vm = float("-inf")
    violation_count = len(results.violations) if rules is not None else 0

    for bus_result in results.buses.values():
        if bus_result.vm_pu < min_vm:
            min_vm = bus_result.vm_pu
        if bus_result.vm_pu > max_vm:
            max_vm = bus_result.vm_pu

    for kind, rows in (
        ("line", results.lines),
        ("transformer", results.transformers),
        ("transformer3w", results.transformers3w),
    ):
        for element_id, row in rows.items():
            if row.loading_percent > worst.get(kind, (0.0, ""))[0]:
                worst[kind] = (row.loading_percent, element_id)
    max_kind = max(worst, key=lambda k: worst[k][0], default=None)
    max_loading, max_element = worst[max_kind] if max_kind else (0.0, None)

    if min_vm == float("inf"):
        min_vm = 0.0
    if max_vm == float("-inf"):
        max_vm = 0.0

    return {
        "converged": converged,
        "isolated_buses": _isolated_buses(grid),
        "max_loading_percent": max_loading,
        "max_loading_element": max_element,
        "min_vm_pu": min_vm,
        "max_vm_pu": max_vm,
        "max_loading_kind": max_kind,
        "max_loading_by_kind": {kind: loading for kind, (loading, _) in worst.items()},
        "not_checked": _without_loading(results, grid),
        "violations": violation_count,
        "no_supply_left": not supply_buses(grid),
        "slack_generators": _slack_outputs(results, grid),
    }


def run_contingencies(
    grid: VoltGrid,
    rules: dict | None = None,
    element_ids: list[str] | None = None,
    kinds: tuple[str, ...] = KINDS,
    max_cases: int = 100,
) -> dict:
    """Run N-1 contingency analysis on the grid.

    Args:
        grid: The base grid to analyze.
        rules: Optional rules dict for violation evaluation.
        element_ids: Optional list of element IDs to test. If None, all in-service elements of the given kinds.
        kinds: Tuple of element kinds to include (default: line, transformer, generator, static_generator).
        max_cases: Maximum number of contingency cases to run (default: 100).

    Returns:
        Dict with 'base' summary and 'contingencies' list of per-case summaries.
    """
    base_results = run_load_flow(grid, rules=rules)
    base_summary = _summarize_results(base_results, grid, rules)

    contingency_elements: list[tuple[str, str]] = []
    if element_ids is not None:
        for element_id in element_ids:
            found = False
            for kind in kinds:
                try:
                    _get_element(grid, kind, element_id)
                    contingency_elements.append((kind, element_id))
                    found = True
                    break
                except ValueError:
                    continue
            if not found:
                raise ValueError(f"Element {element_id!r} not found in kinds {kinds}")
    else:
        for kind in kinds:
            collection = getattr(grid, "transformers3w" if kind == "transformer3w" else f"{kind}s", None)
            if collection:
                for element in collection:
                    if element.in_service:
                        contingency_elements.append((kind, element.id))

    cases_left_out = max(len(contingency_elements) - max_cases, 0)
    contingency_elements = contingency_elements[:max_cases]

    contingencies = []
    for kind, element_id in contingency_elements:
        try:
            outage = outage_grid(grid, kind, element_id)
            results = run_load_flow(outage, rules=rules)
            summary = _summarize_results(results, outage, rules)
            summary.update({
                "violation_count": len(results.violations) if rules is not None else 0,
                "violations": [
                    {
                        "rule": v.rule,
                        "element": v.element,
                        "severity": v.severity,
                        "message": v.message,
                    }
                    for v in results.violations
                ] if rules is not None else [],
            })
        except Exception as exc:
            summary = {
                "converged": False,
                "isolated_buses": [],
                "max_loading_percent": 0.0,
                "max_loading_element": None,
                "min_vm_pu": 0.0,
                "max_vm_pu": 0.0,
                "violation_count": 0,
                "violations": [],
                "error": str(exc),
            }
        contingencies.append({"element_id": element_id, "kind": kind, **summary})

    return {
        "base": base_summary,
        "contingencies": contingencies,
        "cases_left_out": cases_left_out,
        "max_cases": max_cases,
        "messages": screening_gaps(base_summary, contingencies, cases_left_out, max_cases)
        + slack_rating_messages(base_summary, contingencies),
    }


def screening_gaps(
    base: dict,
    contingencies: list[dict],
    cases_left_out: int = 0,
    max_cases: int | None = None,
) -> list[str]:
    """One message for everything the screening could not judge; empty when it judged all."""
    gaps = []
    if not base["converged"]:
        gaps.append("The load flow of the base case did not converge, so the network is not secure.")
    failed = [
        c["element_id"]
        for c in contingencies
        if not c["converged"] and not c.get("no_supply_left")
    ]
    if failed:
        gaps.append(f"No load flow result for {len(failed)} outage(s), not checked: {_some(failed)}.")
    units = sorted({u for s in (base, *contingencies) for u in s.get("not_checked", [])})
    if units:
        gaps.append(f"No loading for three-winding transformer(s), not checked: {_some(units)}.")
    if cases_left_out:
        studied = max_cases if max_cases is not None else len(contingencies)
        gaps.append(f"Only the first {studied} outages were studied; {cases_left_out} were left out.")
    return gaps


def _some(ids: list[str], limit: int = 5) -> str:
    return ", ".join(ids[:limit]) + (f" and {len(ids) - limit} more" if len(ids) > limit else "")
