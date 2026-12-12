"""Tiny retrieval over a standards pack: catalog records plus rules.yaml.

Citations are plain dicts::

    {"source": "catalog" | "rules", "pack_id": str,
     "record_id": str | None, "kind": str, "name": str, "snippet": str}

``rag_search`` raises ``ValueError("pack not found: ...")`` when
``pack_dir`` does not exist (callers in the API layer map that to a 404).
A directory that exists but is not a full pack simply contributes no
catalog hits; its ``rules.yaml`` (if any) is still searched.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from voltengine.packs.cli import search_catalog

__all__ = ["rag_search"]


def _pack_id(pack_path: Path) -> str:
    manifest_path = pack_path / "pack.volt.json"
    try:
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            pack_id = manifest.get("id")
            if isinstance(pack_id, str) and pack_id.strip():
                return pack_id
    except Exception:
        pass
    return pack_path.name


def rag_search(pack_dir, query, *, limit: int = 10) -> list[dict]:
    """Search a standards pack's catalog and ``rules.yaml`` for ``query``.

    Catalog citations come from
    :func:`voltengine.packs.cli.search_catalog`; rules citations are the
    lines of ``pack_dir/rules.yaml`` containing any query term (words of
    length > 2, case-insensitive).  Results are de-duplicated and capped
    at ``limit`` (catalog hits first).

    Raises:
        ValueError: ``pack not found: ...`` if ``pack_dir`` is missing.
    """
    pack_path = Path(pack_dir)
    if not pack_path.is_dir():
        raise ValueError(f"pack not found: {pack_dir}")
    if limit is None or int(limit) <= 0:
        return []
    limit = int(limit)
    query_text = "" if query is None else str(query)
    if not query_text.strip():
        return []

    pack_id = _pack_id(pack_path)
    citations: list[dict] = []
    seen: set[tuple] = set()

    def add(citation: dict) -> None:
        key = (
            citation.get("source"),
            citation.get("pack_id"),
            citation.get("record_id"),
            citation.get("kind"),
            citation.get("name"),
        )
        if key in seen:
            return
        seen.add(key)
        citations.append(citation)

    try:
        hits = search_catalog(pack_path, query_text, limit=limit)
    except Exception:
        hits = []
    for hit in hits or []:
        if not isinstance(hit, dict):
            continue
        name = str(hit.get("name") or hit.get("id") or "")
        add(
            {
                "source": "catalog",
                "pack_id": str(hit.get("pack") or pack_id),
                "record_id": hit.get("id"),
                "kind": str(hit.get("kind") or hit.get("type") or ""),
                "name": name,
                "snippet": name,
            }
        )

    terms = [term for term in re.findall(r"[a-z0-9_]+", query_text.lower()) if len(term) > 2]
    rules_path = pack_path / "rules.yaml"
    if terms and rules_path.is_file():
        try:
            lines = rules_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except OSError:
            lines = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            lowered = line.lower()
            if any(term in lowered for term in terms):
                snippet = stripped[:160]
                add(
                    {
                        "source": "rules",
                        "pack_id": pack_id,
                        "record_id": None,
                        "kind": "rules",
                        "name": snippet,
                        "snippet": snippet,
                    }
                )

    return citations[:limit]
