"""LLM-backed services built on the deterministic VoltEngine solvers.

- :func:`prompt_to_grid` turns a natural-language prompt into a validated
  :class:`~voltengine.cgm.models.VoltGrid`, lays it out, and runs a load
  flow (non-convergence is reported, never raised).
- :func:`narrate` renders the deterministic explainer output, optionally
  polished by an LLM (numbers must be kept).
- :func:`suggest_autofix` proposes preview-only fixes; it never mutates
  the grid (``G4`` is preview-only).
"""

from __future__ import annotations

import json

from pydantic import ValidationError

from voltengine.cgm.models import VoltGrid

from .client import LLMConfig, LLMError, call_chat, extract_json

__all__ = ["prompt_to_grid", "narrate", "suggest_autofix"]


_SYSTEM_PROMPT = """You are VoltEngine's grid modeller. Reply ONLY JSON: a single JSON object matching the VoltGrid v1.0 schema, with no markdown fences, no commentary, and no trailing text.

The JSON must match the VoltGrid v1.0 schema exactly (unknown fields are rejected). Every element id must be unique across the whole grid, and every bus reference must point to a bus id in "buses". Units are encoded in field names (vn_kv, sn_mva, p_mw, q_mvar, length_km, r_ohm_per_km, x_ohm_per_km, max_i_ka, vk_percent, vkr_percent).

Minimal complete example shape (copy this structure and adapt the values):

{
  "schema_version": "1.0",
  "id": "my-grid",
  "name": "My grid",
  "frequency_hz": 50,
  "sn_mva": 1.0,
  "standards_pack": {"id": "pack-iec-global", "version": "1.0.0"},
  "buses": [
    {"id": "bus-11kv", "name": "11 kV busbar", "vn_kv": 11.0},
    {"id": "bus-04kv", "name": "0.4 kV busbar", "vn_kv": 0.4}
  ],
  "external_grids": [
    {"id": "grid", "name": "Utility infeed", "bus": "bus-11kv", "vm_pu": 1.0,
     "s_sc_max_mva": 250, "s_sc_min_mva": 150, "rx_max": 0.1, "rx_min": 0.1}
  ],
  "transformers": [
    {"id": "tr-1", "name": "Transformer", "hv_bus": "bus-11kv", "lv_bus": "bus-04kv",
     "sn_mva": 1.0, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
     "vk_percent": 5.0, "vkr_percent": 1.0, "vector_group": "Dyn11", "shift_degree": 330}
  ],
  "lines": [
    {"id": "ln-1", "name": "Feeder", "kind": "cable", "from_bus": "bus-11kv", "to_bus": "bus-04kv",
     "length_km": 0.5, "r_ohm_per_km": 0.1, "x_ohm_per_km": 0.08, "c_nf_per_km": 0, "max_i_ka": 0.5}
  ],
  "loads": [
    {"id": "load-1", "name": "Load", "bus": "bus-04kv", "p_mw": 0.5, "q_mvar": 0.2}
  ],
  "static_generators": [],
  "generators": [],
  "storages": [],
  "shunts": [],
  "switches": []
}

Include at least one in-service external grid (or slack generator) on a bus, transformers connecting the voltage levels, and loads attached to buses. Use "lines" only between existing buses, with length_km > 0 and max_i_ka > 0. Omit layout and results; the server lays the grid out automatically."""


def _system_prompt(pack_id: str | None) -> str:
    if pack_id:
        return _SYSTEM_PROMPT + f'\nUse standards pack "{pack_id}" as standards_pack.id.'
    return _SYSTEM_PROMPT


def _error_text(exc: BaseException) -> str:
    text = str(exc)
    if isinstance(exc, ValidationError):
        return f"ValidationError: {text}"[:4000]
    return f"{type(exc).__name__}: {text}"[:4000]


def prompt_to_grid(
    config: LLMConfig,
    prompt,
    *,
    transport=None,
    pack_id: str | None = None,
) -> dict:
    """Generate a VoltGrid from a natural-language ``prompt``.

    Returns ``{"grid": <VoltGrid dump dict>, "converged": bool | None,
    "messages": [...], "warnings": [...]}``.  One repair round is attempted
    when the first reply is unparseable or fails VoltGrid validation; if
    the repair also fails, ``ValueError`` carrying both errors is raised.
    A load flow that does not converge (or cannot run) is reported via
    ``converged``/``messages``/``warnings`` and never raised.
    """
    warnings: list[str] = []
    messages = [
        {"role": "system", "content": _system_prompt(pack_id)},
        {"role": "user", "content": str(prompt)},
    ]

    raw = call_chat(config, messages, transport=transport)

    grid: VoltGrid | None = None
    first_error: str | None = None
    try:
        data = extract_json(raw)
        grid = VoltGrid.model_validate(data)
    except LLMError as exc:
        first_error = _error_text(exc)
    except Exception as exc:
        first_error = _error_text(exc)

    if grid is None:
        repair_messages = [
            *messages,
            {"role": "assistant", "content": raw},
            {
                "role": "user",
                "content": (
                    "Your previous reply was invalid as a VoltGrid v1.0 JSON "
                    f"document. Validation error: {first_error}\n"
                    "Reply with ONLY a corrected JSON object matching the "
                    "VoltGrid v1.0 schema described in the system message. "
                    "Fix every error; do not repeat the invalid reply."
                ),
            },
        ]
        try:
            raw_repair = call_chat(config, repair_messages, transport=transport)
            repaired = extract_json(raw_repair)
            grid = VoltGrid.model_validate(repaired)
        except Exception as second_exc:
            raise ValueError(
                "LLM grid generation failed: "
                f"first error: {first_error}; "
                f"repair error: {_error_text(second_exc)}"
            ) from second_exc
        warnings.append("LLM response required one repair round to pass VoltGrid validation.")

    if pack_id:
        try:
            grid.standards_pack.id = str(pack_id)
        except Exception as exc:
            warnings.append(f"could not set standards_pack.id to {pack_id!r}: {exc}")

    try:
        from voltengine.solvers.layout import apply_layout, auto_layout

        apply_layout(grid, auto_layout(grid))
    except Exception as exc:
        warnings.append(f"auto-layout failed: {exc}")

    converged: bool | None = None
    solver_messages: list[str] = []
    try:
        from voltengine.solvers.studies import run_load_flow

        result = run_load_flow(grid)
        converged = bool(result.converged)
        solver_messages = list(result.messages or [])
    except Exception as exc:
        converged = None
        solver_messages = [f"Load flow failed: {exc}"]
        warnings.append(f"load flow could not be run: {exc}")
    if converged is False:
        warnings.append("Load flow did not converge.")

    return {
        "grid": grid.model_dump(mode="json"),
        "converged": converged,
        "messages": solver_messages,
        "warnings": warnings,
    }


def _explain(grid: VoltGrid, *, lang: str = "en") -> dict:
    """Explain a grid using its own standards pack's rules when available."""
    from voltengine.checks.explainer import explain_grid

    rules = None
    pack_id = getattr(getattr(grid, "standards_pack", None), "id", None)
    if pack_id:
        try:
            from voltengine.packs.loader import load_pack

            rules = load_pack(str(pack_id)).rules
        except Exception:
            rules = None
    return explain_grid(grid, rules=rules, lang=lang)


def _rule_based_text(explanation: dict) -> str:
    headline = str(explanation.get("headline") or "")
    lines: list[str] = [headline] if headline else []
    for item in explanation.get("explanations") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("kind") or "Issue")
        element = str(item.get("element") or "")
        detail = str(item.get("detail") or "")
        header = f"{title} ({element})" if element else title
        line = f"- {header}: {detail}".rstrip()
        actions = [str(a) for a in (item.get("suggested_actions") or []) if str(a)]
        if actions:
            line += " Suggested actions: " + "; ".join(actions)
        lines.append(line)
    return "\n".join(lines).strip() or headline


def narrate(
    config: LLMConfig,
    grid: VoltGrid,
    *,
    lang: str = "en",
    transport=None,
) -> dict:
    """Narrate a grid's explainer findings.

    Builds deterministic rule-based text from ``explain_grid``; when the
    LLM is configured it is asked to polish that text (keeping every
    number and element id unchanged).  Returns ``{"text", "mode"}`` where
    mode is ``"llm"`` for polished text and ``"rule-based"`` otherwise
    (including the LLMError fallback, which appends a note to the text).
    """
    explanation = _explain(grid, lang=lang)
    rule_text = _rule_based_text(explanation)

    if config is not None and getattr(config, "configured", False):
        messages = [
            {
                "role": "system",
                "content": (
                    "Rewrite the user's engineering explanation in clearer prose "
                    f"in the language with code {lang!r}. Keep numbers, units, "
                    "percentages, element ids and limits exactly unchanged, "
                    "do not invent new issues or values, and return only the "
                    "rewritten text."
                ),
            },
            {"role": "user", "content": rule_text},
        ]
        try:
            polished = call_chat(config, messages, transport=transport)
        except LLMError as exc:
            return {
                "text": (
                    f"{rule_text}\n"
                    f"Note: LLM narration unavailable ({exc}); showing rule-based text."
                ).strip(),
                "mode": "rule-based",
            }
        polished = (polished or "").strip()
        if polished:
            return {"text": polished, "mode": "llm"}

    return {"text": rule_text, "mode": "rule-based"}


def _rule_based_suggestions(explanation: dict) -> list[dict]:
    suggestions: list[dict] = []
    for item in explanation.get("explanations") or []:
        if not isinstance(item, dict):
            continue
        detail = str(item.get("detail") or "")
        actions = [str(a) for a in (item.get("suggested_actions") or []) if str(a)]
        suggestions.append(
            {
                "element_id": str(item.get("element") or ""),
                "issue": str(item.get("title") or ""),
                "proposed_change": actions[0] if actions else detail,
                "rationale": detail,
            }
        )
    return suggestions


def suggest_autofix(
    config: LLMConfig,
    grid: VoltGrid,
    *,
    transport=None,
) -> dict:
    """Suggest preview-only fixes for a grid's explainer findings.

    Rule-based mode maps each explanation to a suggestion.  When the LLM
    is configured it is asked for a JSON list of suggestions; entries
    whose ``element_id`` does not exist in the grid are dropped (with a
    ``notes`` entry).  The grid is never mutated.

    Returns ``{"suggestions": [...], "mode": "llm" | "rule-based"}``,
    plus ``"notes"`` when LLM suggestions were dropped or the LLM fell
    back to rule-based suggestions.
    """
    explanation = _explain(grid, lang="en")
    rule_suggestions = _rule_based_suggestions(explanation)

    if config is None or not getattr(config, "configured", False):
        return {"suggestions": rule_suggestions, "mode": "rule-based"}

    valid_ids = {element.id for element in grid.all_elements()}
    messages = [
        {
            "role": "system",
            "content": (
                "You suggest preview-only fixes for an electrical grid study. "
                "Reply with ONLY a JSON list of objects, each with string fields "
                '"element_id", "issue", "proposed_change" and "rationale" '
                "(and optionally \"element_kind\"). Every element_id must be one "
                "of the existing element ids supplied by the user. Do not "
                "invent elements, numbers or ratings, and do not claim a "
                "change has been applied: these are previews for a human to review."
            ),
        },
        {
            "role": "user",
            "content": (
                "Existing element ids: "
                + json.dumps(sorted(valid_ids))
                + "\n\nExplainer findings (headline, title, detail and "
                "suggested actions):\n"
                + json.dumps(explanation, default=str)
                + "\n\nReply with ONLY a JSON list of suggestion objects."
            ),
        },
    ]
    try:
        raw = call_chat(config, messages, transport=transport)
        parsed = extract_json(raw)
        if isinstance(parsed, dict):
            items = parsed.get("suggestions")
            if not isinstance(items, list):
                raise LLMError("LLM autofix response is not a JSON list of suggestions")
        elif isinstance(parsed, list):
            items = parsed
        else:
            raise LLMError("LLM autofix response is not a JSON list of suggestions")
    except LLMError as exc:
        return {
            "suggestions": rule_suggestions,
            "mode": "rule-based",
            "notes": [f"LLM autofix unavailable ({exc}); showing rule-based suggestions."],
        }

    suggestions: list[dict] = []
    notes: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            notes.append(f"dropped invalid suggestion (not an object): {item!r}")
            continue
        element_id = item.get("element_id") or item.get("element") or ""
        if not isinstance(element_id, str) or element_id not in valid_ids:
            notes.append(f"dropped suggestion for unknown element_id: {element_id!r}")
            continue
        suggestion: dict = {"element_id": element_id}
        if isinstance(item.get("element_kind"), str) and item.get("element_kind"):
            suggestion["element_kind"] = item["element_kind"]
        suggestion["issue"] = str(item.get("issue") or item.get("title") or "")
        suggestion["proposed_change"] = str(
            item.get("proposed_change")
            or item.get("suggested_action")
            or item.get("detail")
            or ""
        )
        suggestion["rationale"] = str(
            item.get("rationale") or item.get("detail") or ""
        )
        suggestions.append(suggestion)

    result: dict = {"suggestions": suggestions, "mode": "llm"}
    if notes:
        result["notes"] = notes
    return result
