"""F3 generic protection presets + F5 datasheet convention tests."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from voltengine.packs.cli import validate_pack
from voltengine.packs.loader import load_pack

PACKS_ROOT = Path(__file__).resolve().parents[2] / "standards" / "packs"


def test_generic_protection_presets_load_with_quality_label():
    iec = load_pack("pack-iec-global")
    presets = {r["id"]: r for r in iec.catalog.values() if r.get("type") in ("relay_curve_preset", "mccb_curve_preset")}
    assert {"preset-iec-si", "preset-iec-vi", "preset-iec-ei", "preset-mccb-b"} <= set(presets)
    assert all(r["data_quality"] == "generic_typical" for r in presets.values())
    assert all(r["curve_family"] for r in presets.values())

    ansi = load_pack("pack-ansi-us")
    ansi_presets = [r for r in ansi.catalog.values() if r.get("type") == "relay_curve_preset"]
    assert {r["curve_family"] for r in ansi_presets} == {
        "ieee_moderately_inverse", "ieee_very_inverse", "ieee_extremely_inverse"
    }


def test_validate_pack_rejects_bad_datasheet_url(tmp_path):
    src = PACKS_ROOT / "pack-ansi-us"
    dst = tmp_path / "standards" / "packs" / "pack-ansi-us"
    shutil.copytree(src, dst)
    cat = dst / "catalog" / "protection_presets.json"
    records = json.loads(cat.read_text(encoding="utf-8"))
    records[0]["datasheet_url"] = "ftp://example.invalid/sheet.pdf"
    cat.write_text(json.dumps(records), encoding="utf-8")
    with pytest.raises(ValueError, match="datasheet_url"):
        validate_pack(dst, root=tmp_path / "standards")


def test_validate_pack_rejects_missing_datasheet_ref(tmp_path):
    src = PACKS_ROOT / "pack-ansi-us"
    dst = tmp_path / "standards" / "packs" / "pack-ansi-us"
    shutil.copytree(src, dst)
    cat = dst / "catalog" / "protection_presets.json"
    records = json.loads(cat.read_text(encoding="utf-8"))
    records[0]["datasheet_ref"] = "missing-sheet.pdf"
    cat.write_text(json.dumps(records), encoding="utf-8")
    with pytest.raises(ValueError, match="datasheet_ref"):
        validate_pack(dst, root=tmp_path / "standards")
