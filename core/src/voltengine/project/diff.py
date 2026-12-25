"""Parameter-level diff between two VoltGrid dicts (B3 diff viewer).

Element lists are matched by ``id``. For elements present on both sides,
every differing field (except ``layout``, reported separately as a move)
is listed as ``{param: {"old": ..., "new": ...}}``. ``results`` payloads
are ignored — they are solver output, not model parameters.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .gitversion import _check_folder, _run, is_repo

ELEMENT_LISTS = (
    "buses",
    "external_grids",
    "lines",
    "transformers",
    "loads",
    "static_generators",
    "generators",
    "storages",
    "shunts",
    "switches",
    "relays",
    "coordination_pairs",
    "annotations",
)

_SCALAR_FIELDS = ("name", "description", "frequency_hz", "sn_mva", "standards_pack")


def _by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(item.get("id")): item for item in items if isinstance(item, dict) and item.get("id")}


def _element_changes(old: dict[str, Any], new: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    changes: dict[str, Any] = {}
    moved = False
    for key in sorted(set(old) | set(new)):
        if key == "id":
            continue
        if key == "layout":
            if old.get(key) != new.get(key):
                moved = True
            continue
        if old.get(key) != new.get(key):
            changes[key] = {"old": old.get(key), "new": new.get(key)}
    return changes, moved


def _item_geom(item: dict[str, Any]) -> tuple[Any, Any, Any, Any]:
    return (
        item.get("x"),
        item.get("y"),
        item.get("width"),
        0 if item.get("rotation") is None else item.get("rotation", 0),
    )


def _note_pos(note: dict[str, Any]) -> tuple[Any, Any]:
    return (note.get("x", 0.0), note.get("y", 0.0))


def _note_label(note: dict[str, Any]) -> str:
    nid = str(note.get("id", ""))
    text = str(note.get("text") or "").strip()
    if not text:
        return nid
    short = text if len(text) <= 40 else f"{text[:37]}..."
    return f"{nid}: {short}"


def _diff_diagram(old_d: dict[str, Any], new_d: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    changes: dict[str, Any] = {}
    if old_d.get("name") != new_d.get("name"):
        changes["name"] = {"old": old_d.get("name"), "new": new_d.get("name")}
    old_items = _by_id(old_d.get("items") or [])
    new_items = _by_id(new_d.get("items") or [])
    added_items = sorted(new_items.keys() - old_items.keys())
    removed_items = sorted(old_items.keys() - new_items.keys())
    if added_items or removed_items:
        changes["items"] = {"old": removed_items, "new": added_items}

    old_notes = _by_id(old_d.get("annotations") or [])
    new_notes = _by_id(new_d.get("annotations") or [])
    added_notes = sorted(new_notes.keys() - old_notes.keys())
    removed_notes = sorted(old_notes.keys() - new_notes.keys())
    if added_notes or removed_notes:
        changes["notes"] = {
            "old": [_note_label(old_notes[nid]) for nid in removed_notes],
            "new": [_note_label(new_notes[nid]) for nid in added_notes],
        }
    for nid in sorted(old_notes.keys() & new_notes.keys()):
        old_text = old_notes[nid].get("text") or ""
        new_text = new_notes[nid].get("text") or ""
        if old_text != new_text:
            changes[f"note.{nid}.text"] = {"old": old_text, "new": new_text}

    moved = any(
        _item_geom(old_items[iid]) != _item_geom(new_items[iid])
        for iid in (old_items.keys() & new_items.keys())
    ) or any(
        _note_pos(old_notes[nid]) != _note_pos(new_notes[nid])
        for nid in (old_notes.keys() & new_notes.keys())
    )
    return changes, moved


def _substation_layout(layout: Any) -> tuple[Any, Any] | None:
    if not isinstance(layout, dict):
        return None
    return (layout.get("x"), layout.get("y"))


def _diff_substation(old_s: dict[str, Any], new_s: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    changes: dict[str, Any] = {}
    if old_s.get("name") != new_s.get("name"):
        changes["name"] = {"old": old_s.get("name"), "new": new_s.get("name")}
    old_buses = set(old_s.get("buses") or [])
    new_buses = set(new_s.get("buses") or [])
    added_buses = sorted(new_buses - old_buses)
    removed_buses = sorted(old_buses - new_buses)
    if added_buses or removed_buses:
        changes["buses"] = {"old": removed_buses, "new": added_buses}
    if old_s.get("diagram_id") != new_s.get("diagram_id"):
        changes["diagram_id"] = {"old": old_s.get("diagram_id"), "new": new_s.get("diagram_id")}
    moved = _substation_layout(old_s.get("layout")) != _substation_layout(new_s.get("layout"))
    return changes, moved


def diff_grids(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Diff two VoltGrid-as-dict payloads. Returns added/removed/changed elements."""
    grid_changes: dict[str, Any] = {}
    for field in _SCALAR_FIELDS:
        if old.get(field) != new.get(field):
            grid_changes[field] = {"old": old.get(field), "new": new.get(field)}

    added: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    changed: list[dict[str, Any]] = []
    for list_name in ELEMENT_LISTS:
        old_by_id = _by_id(old.get(list_name) or [])
        new_by_id = _by_id(new.get(list_name) or [])
        for eid in sorted(new_by_id.keys() - old_by_id.keys()):
            el = new_by_id[eid]
            added.append({"list": list_name, "id": eid, "name": el.get("name", "")})
        for eid in sorted(old_by_id.keys() - new_by_id.keys()):
            el = old_by_id[eid]
            removed.append({"list": list_name, "id": eid, "name": el.get("name", "")})
        for eid in sorted(old_by_id.keys() & new_by_id.keys()):
            changes, moved = _element_changes(old_by_id[eid], new_by_id[eid])
            if changes or moved:
                changed.append(
                    {
                        "list": list_name,
                        "id": eid,
                        "name": new_by_id[eid].get("name", old_by_id[eid].get("name", "")),
                        "changes": changes,
                        "moved": moved,
                    }
                )
    old_diagrams = _by_id(old.get("diagrams") or [])
    new_diagrams = _by_id(new.get("diagrams") or [])
    for did in sorted(new_diagrams.keys() - old_diagrams.keys()):
        el = new_diagrams[did]
        added.append({"list": "diagrams", "id": did, "name": el.get("name", "")})
    for did in sorted(old_diagrams.keys() - new_diagrams.keys()):
        el = old_diagrams[did]
        removed.append({"list": "diagrams", "id": did, "name": el.get("name", "")})
    for did in sorted(old_diagrams.keys() & new_diagrams.keys()):
        old_d = old_diagrams[did]
        new_d = new_diagrams[did]
        changes, moved = _diff_diagram(old_d, new_d)
        if changes or moved:
            changed.append(
                {
                    "list": "diagrams",
                    "id": did,
                    "name": new_d.get("name", old_d.get("name", "")),
                    "changes": changes,
                    "moved": moved,
                }
            )
    old_substations = _by_id(old.get("substations") or [])
    new_substations = _by_id(new.get("substations") or [])
    for sid in sorted(new_substations.keys() - old_substations.keys()):
        el = new_substations[sid]
        added.append({"list": "substations", "id": sid, "name": el.get("name", "")})
    for sid in sorted(old_substations.keys() - new_substations.keys()):
        el = old_substations[sid]
        removed.append({"list": "substations", "id": sid, "name": el.get("name", "")})
    for sid in sorted(old_substations.keys() & new_substations.keys()):
        old_s = old_substations[sid]
        new_s = new_substations[sid]
        changes, moved = _diff_substation(old_s, new_s)
        if changes or moved:
            changed.append(
                {
                    "list": "substations",
                    "id": sid,
                    "name": new_s.get("name", old_s.get("name", "")),
                    "changes": changes,
                    "moved": moved,
                }
            )
    summary = f"{len(added)} added, {len(removed)} removed, {len(changed)} changed"
    if grid_changes:
        summary += f", grid settings changed ({', '.join(sorted(grid_changes))})"
    return {
        "grid_changes": grid_changes,
        "added": added,
        "removed": removed,
        "changed": changed,
        "summary": summary,
        "has_changes": bool(added or removed or changed or grid_changes),
    }


def _git_show_grid(folder, ref: str, rel_path: str) -> dict[str, Any] | None:
    result = _run(folder, "show", f"{ref}:{rel_path}")
    if result.returncode != 0:
        return None
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) and "buses" in data else None


def diff_against_ref(folder: str | Path, ref: str = "HEAD") -> dict[str, Any]:
    """Per-file grid diffs of the working tree against *ref* (default HEAD).

    Only ``*.volt.json`` files that exist in *ref* and differ on disk are
    included; brand-new files are reported under ``new_files``.
    """
    path = _check_folder(folder)
    if not is_repo(path):
        raise ValueError("Project folder is not a Git repository yet.")
    tracked = _run(path, "ls-tree", "-r", "--name-only", ref)
    if tracked.returncode != 0:
        raise ValueError(f"Cannot list files at {ref}: {tracked.stderr.strip()}")
    files: list[dict[str, Any]] = []
    new_files: list[str] = []
    for rel in tracked.stdout.splitlines():
        if not rel.endswith(".volt.json"):
            continue
        committed = _git_show_grid(path, ref, rel)
        worktree_file = path / rel
        if not worktree_file.is_file():
            files.append({"file": rel, "deleted": True, "diff": None})
            continue
        try:
            worktree = json.loads(worktree_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if committed is None:
            new_files.append(rel)
            continue
        diff = diff_grids(committed, worktree)
        if diff["has_changes"]:
            files.append({"file": rel, "deleted": False, "diff": diff})
    status = _run(path, "status", "--porcelain")
    for line in status.stdout.splitlines():
        if line.startswith("?? ") and line[3:].endswith(".volt.json"):
            new_files.append(line[3:])
    return {"ref": ref, "files": files, "new_files": sorted(set(new_files))}
