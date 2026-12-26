"""Translated texts of the engine: one JSON file per language, named by its language tag.

To add a language, copy ``en.json`` to ``<tag>.json`` and translate the values. Keep the keys
and the ``{placeholders}``. A text that is missing falls back to English.
"""

from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

DEFAULT_LANGUAGE = "en"


@lru_cache(maxsize=1)
def languages() -> tuple[str, ...]:
    """Tags of all languages that have a file, English first."""
    tags = {f.name[: -len(".json")] for f in files(__name__).iterdir() if f.name.endswith(".json")}
    return (DEFAULT_LANGUAGE, *sorted(tags - {DEFAULT_LANGUAGE}))


def resolve_language(tag: str) -> str:
    """The language to use for ``tag``; a regional tag such as ``bn-BD`` uses its base language."""
    by_name = {name.lower(): name for name in languages()}
    wanted = str(tag).strip().replace("_", "-").lower()
    found = by_name.get(wanted) or by_name.get(wanted.split("-")[0])
    if found is None:
        raise ValueError(f"unsupported language: {tag!r} (available: {', '.join(languages())})")
    return found


def _merged(base: Any, own: Any) -> Any:
    """``own`` with everything it lacks taken from ``base``."""
    if isinstance(base, dict) and isinstance(own, dict):
        return {k: _merged(v, own[k]) if k in own else v for k, v in base.items()} | {
            k: v for k, v in own.items() if k not in base
        }
    return own


@lru_cache(maxsize=None)
def load_texts(tag: str) -> dict:
    """Texts of a language, completed with English. Do not change the returned dict."""
    name = resolve_language(tag)
    own = json.loads((files(__name__) / f"{name}.json").read_text(encoding="utf-8"))
    return own if name == DEFAULT_LANGUAGE else _merged(load_texts(DEFAULT_LANGUAGE), own)


def plural(forms: dict[str, str], n: int) -> str:
    """The form for ``n``: an exact entry such as ``"2"``, else ``one`` for 1, else ``other``."""
    return forms.get(str(n)) or (forms.get("one") if n == 1 else None) or forms["other"]
