"""Every language file has the keys and placeholders of the English one, and new languages need no code."""

from __future__ import annotations

import json
import re

import pytest

from voltengine import locales
from voltengine.checks.explainer import _headline


def _flat(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _flat(value, (*path, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _flat(value, (*path, index))
    else:
        yield path, node


def _own(tag: str) -> dict:
    return json.loads((locales.files(locales.__name__) / f"{tag}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("tag", locales.languages())
def test_language_file_matches_english(tag):
    english, own = dict(_flat(_own("en"))), dict(_flat(_own(tag)))
    # A language chooses its own plural forms, so those are compared by the text they belong to.
    assert {p for p in own if p[0] != "headline"} == {p for p in english if p[0] != "headline"}
    assert set(_own(tag)["headline"]) == set(_own("en")["headline"])
    for path, text in own.items():
        assert isinstance(text, str) and text.strip(), path
        reference = english.get(path) or english[(*path[:-1], "other")]
        assert sorted(re.findall(r"\{\w+\}", text)) == sorted(re.findall(r"\{\w+\}", reference)), path


@pytest.mark.parametrize(
    ("tag", "counts", "expected"),
    [
        ("en", (1, 1, 0), "2 issues need attention (1 critical, 1 warning)."),
        ("en", (0, 1, 0), "1 issue needs attention (0 critical, 1 warning)."),
        ("en", (0, 2, 3), "5 issues need attention (0 critical, 2 warnings, 3 info)."),
        ("bn", (1, 2, 3), "6টি সমস্যার দিকে মনোযোগ দিন (1টি গুরুতর, 2টি সতর্কতা, 3টি তথ্য)।"),
    ],
)
def test_headline_counts(tag, counts, expected):
    numbers = dict(zip(("critical", "warning", "info"), counts), total=sum(counts))
    assert _headline(numbers, locales.load_texts(tag)["headline"]) == expected


def test_regional_tags_and_unknown_languages():
    assert locales.resolve_language("bn-BD") == locales.resolve_language("bn_BD") == "bn"
    with pytest.raises(ValueError, match="available: en, bn"):
        locales.resolve_language("xx")


def test_a_new_file_is_enough_for_a_new_language(tmp_path, monkeypatch):
    (tmp_path / "en.json").write_text(json.dumps(_own("en")), encoding="utf-8")
    (tmp_path / "pt-BR.json").write_text(json.dumps({"na": "n/d"}), encoding="utf-8")
    monkeypatch.setattr(locales, "files", lambda _name: tmp_path)
    locales.languages.cache_clear()
    locales.load_texts.cache_clear()
    try:
        assert locales.languages() == ("en", "pt-BR")
        texts = locales.load_texts("pt-br")
        assert texts["na"] == "n/d"
        assert texts["notes"] == _own("en")["notes"]  # not translated yet: English
    finally:
        monkeypatch.undo()
        locales.languages.cache_clear()
        locales.load_texts.cache_clear()
