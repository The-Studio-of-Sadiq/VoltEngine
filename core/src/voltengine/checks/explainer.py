"""Deterministic, template-based explanations for study/model violations."""

from __future__ import annotations

from collections import defaultdict

from voltengine.checks.model_check import check_model
from voltengine.checks.rules import evaluate_load_flow, evaluate_short_circuit
from voltengine.locales import load_texts, plural, resolve_language

__all__ = ["explain_grid"]

_MAX_EXPLANATIONS = 25
_SEVERITY_RANK = {"critical": 0, "warning": 1, "info": 2}


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _numeric(value):
    return float(value) if _is_number(value) else None


def _format_number(value, decimals: int, na: str) -> str:
    if not _is_number(value):
        return na
    return f"{float(value):.{decimals}f}"


def _format_generic(value, na: str) -> str:
    if not _is_number(value):
        return na
    text = f"{float(value):.3f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def _safe_format(text: str, context: dict) -> str:
    try:
        return text.format_map(defaultdict(str, context))
    except Exception:
        return text


def _classify(violation) -> str:
    rule = str(getattr(violation, "rule", "") or "")
    if rule == "load_flow.bus_voltage_pu":
        value = _numeric(getattr(violation, "value", None))
        limit = _numeric(getattr(violation, "limit", None))
        if value is not None and limit is not None and value > limit:
            return "high_voltage"
        return "low_voltage"
    if rule == "load_flow.thermal_loading_percent":
        return "thermal_overload"
    if rule == "load_flow.breaker_loading_percent":
        return "breaker_overload"
    if rule == "load_flow.generator_q_limit":
        return "generator_q_limit"
    if rule == "load_flow.voltage_drop_percent":
        return "voltage_drop"
    if rule == "short_circuit.breaker_duty":
        return "breaker_duty"
    if rule == "short_circuit.peak_making":
        return "peak_making"
    if rule.startswith("model_check."):
        return "topology"
    return "generic"


def _formatted_values(kind: str, value, limit, na: str) -> tuple[str, str, str, str]:
    numeric_value = _numeric(value)
    numeric_limit = _numeric(limit)
    if kind in ("low_voltage", "high_voltage"):
        value_text = _format_number(numeric_value, 3, na)
        limit_text = _format_number(numeric_limit, 3, na)
        value_pct = (
            f"{numeric_value * 100.0:.1f}%" if numeric_value is not None else na
        )
        limit_pct = (
            f"{numeric_limit * 100.0:.1f}%" if numeric_limit is not None else na
        )
        return value_text, limit_text, value_pct, limit_pct
    if kind in ("thermal_overload", "voltage_drop", "breaker_overload"):
        return (
            _format_number(numeric_value, 1, na),
            _format_number(numeric_limit, 1, na),
            na,
            na,
        )
    if kind in ("breaker_duty", "peak_making", "generator_q_limit"):
        return (
            _format_number(numeric_value, 2, na),
            _format_number(numeric_limit, 2, na),
            na,
            na,
        )
    return (
        _format_generic(numeric_value, na),
        _format_generic(numeric_limit, na),
        na,
        na,
    )


def _build_explanation(
    kind: str,
    violation,
    templates: dict,
    *,
    switches_by_id: dict | None = None,
) -> dict:
    element = str(getattr(violation, "element", "") or "")
    rule = str(getattr(violation, "rule", "") or "")
    message = str(getattr(violation, "message", "") or "")
    severity = str(getattr(violation, "severity", "info") or "info")
    if severity not in _SEVERITY_RANK:
        severity = "info"
    value = _numeric(getattr(violation, "value", None))
    limit = _numeric(getattr(violation, "limit", None))

    if kind == "topology":
        template = templates["topology"].get(
            rule, templates["topology"]["default"]
        )
    elif kind == "generic":
        template = templates["kinds"]["generic"]
    elif kind == "breaker_duty":
        sw = (switches_by_id or {}).get(element)
        is_fuse = (
            getattr(sw, "kind", None) == "FUSE"
            if sw is not None
            else ("fuse" in message.lower())
        )
        if is_fuse:
            tkey = "fuse_duty_warning" if severity == "warning" else "fuse_duty"
        else:
            tkey = "breaker_duty_warning" if severity == "warning" else "breaker_duty"
        template = templates["kinds"][tkey]
    else:
        template = templates["kinds"][kind]

    na = templates["na"]
    value_text, limit_text, value_pct, limit_pct = _formatted_values(
        kind, value, limit, na
    )
    context = {
        "element": element,
        "rule": rule,
        "message": message,
        "message_suffix": f" {message}" if message else "",
        "value": value_text,
        "limit": limit_text,
        "value_pct": value_pct,
        "limit_pct": limit_pct,
    }
    title = _safe_format(str(template["title"]), context)
    if kind == "generic":
        title = rule or title
    return {
        "element": element,
        "kind": kind,
        "severity": severity,
        "title": title,
        "detail": _safe_format(str(template["detail"]), context),
        "likely_causes": [
            _safe_format(str(item), context) for item in template["causes"]
        ],
        "suggested_actions": [
            _safe_format(str(item), context) for item in template["actions"]
        ],
        "value": value,
        "limit": limit,
    }


def _non_convergence_explanation(grid, templates: dict) -> dict:
    element = str(getattr(grid, "id", "") or "grid")
    template = templates["kinds"]["non_convergence"]
    context = {
        "element": element,
        "rule": "",
        "message": "",
        "value": templates["na"],
        "limit": templates["na"],
        "value_pct": templates["na"],
        "limit_pct": templates["na"],
    }
    return {
        "element": element,
        "kind": "non_convergence",
        "severity": "critical",
        "title": _safe_format(str(template["title"]), context),
        "detail": _safe_format(str(template["detail"]), context),
        "likely_causes": [
            _safe_format(str(item), context) for item in template["causes"]
        ],
        "suggested_actions": [
            _safe_format(str(item), context) for item in template["actions"]
        ],
        "value": None,
        "limit": None,
    }


def _headline(counts: dict, texts: dict) -> str:
    if counts["total"] == 0:
        return texts["none"]
    parts = [
        plural(texts[severity], counts[severity]).format(n=counts[severity])
        for severity in ("critical", "warning", "info")
        if severity != "info" or counts["info"]
    ]
    return plural(texts["some"], counts["total"]).format(total=counts["total"], parts=", ".join(parts))


def _stored_violations(results) -> list:
    stored = getattr(results, "violations", None)
    return list(stored) if isinstance(stored, (list, tuple)) else []


def explain_grid(grid, *, lf=None, sc=None, rules=None, lang="en") -> dict:
    lang = resolve_language(lang)
    templates = load_texts(lang)
    notes: list[str] = []
    effective_rules = rules if isinstance(rules, dict) else {}

    if lf is None:
        try:
            from voltengine.solvers.studies import run_load_flow

            lf = run_load_flow(grid, rules=rules)
        except Exception:
            lf = None

    converged = bool(getattr(lf, "converged", False)) if lf is not None else False

    violations = []
    if lf is not None:
        try:
            evaluated = evaluate_load_flow(grid, lf, effective_rules)
        except Exception:
            violations.extend(_stored_violations(lf))
        else:
            violations.extend(evaluated)
            # Reactive limits are checked by the solver, not by evaluate_load_flow.
            violations.extend(
                v for v in _stored_violations(lf)
                if not effective_rules or getattr(v, "rule", None) == "load_flow.generator_q_limit"
            )
    if sc is not None:
        try:
            evaluated_sc = evaluate_short_circuit(grid, sc, effective_rules)
        except Exception:
            violations.extend(_stored_violations(sc))
        else:
            violations.extend(evaluated_sc)
            if not effective_rules:
                violations.extend(_stored_violations(sc))
    else:
        notes.append(templates["notes"]["sc_not_provided"])
    try:
        violations.extend(check_model(grid))
    except Exception:
        pass

    switches_by_id = {sw.id: sw for sw in getattr(grid, "switches", []) or []}
    raw_explanations = [
        _build_explanation(
            _classify(violation),
            violation,
            templates,
            switches_by_id=switches_by_id,
        )
        for violation in violations
    ]
    if not converged:
        raw_explanations.append(_non_convergence_explanation(grid, templates))

    deduped: dict[tuple[str, str], dict] = {}
    for explanation in raw_explanations:
        key = (explanation["kind"], explanation["element"])
        existing = deduped.get(key)
        if existing is None:
            deduped[key] = explanation
            continue
        new_rank = _SEVERITY_RANK.get(explanation["severity"], 3)
        existing_rank = _SEVERITY_RANK.get(existing["severity"], 3)
        if new_rank < existing_rank:
            deduped[key] = explanation

    explanations = sorted(
        deduped.values(),
        key=lambda item: (
            _SEVERITY_RANK.get(item["severity"], 3),
            item["element"],
            item["kind"],
        ),
    )
    total_before_cap = len(explanations)
    if total_before_cap > _MAX_EXPLANATIONS:
        explanations = explanations[:_MAX_EXPLANATIONS]
        notes.append(
            _safe_format(
                templates["notes"]["truncated"],
                {
                    "total": str(total_before_cap),
                    "shown": str(_MAX_EXPLANATIONS),
                    "hidden": str(total_before_cap - _MAX_EXPLANATIONS),
                },
            )
        )

    counts = {
        "critical": sum(1 for item in explanations if item["severity"] == "critical"),
        "warning": sum(1 for item in explanations if item["severity"] == "warning"),
        "info": sum(1 for item in explanations if item["severity"] == "info"),
        "total": len(explanations),
    }
    return {
        "lang": lang,
        "converged": converged,
        "headline": _headline(counts, templates["headline"]),
        "counts": counts,
        "explanations": explanations,
        "notes": notes,
    }
