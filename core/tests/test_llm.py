"""Tests for the LLM core package. Fake transport only -- no network."""

import json
from pathlib import Path

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.llm import (
    LLMConfig,
    LLMError,
    call_chat,
    extract_json,
    narrate,
    prompt_to_grid,
    rag_search,
    suggest_autofix,
)
from voltengine.packs.loader import _root

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "examples"


class FakeTransport:
    """Captures requests and returns canned chat-completion bytes.

    Each queued content string is used for one call; once a single content
    remains it is repeated for any further calls (handy for repair rounds).
    """

    def __init__(self, *contents: str):
        self.contents = list(contents)
        self.requests: list[dict] = []

    def __call__(self, url, headers, body, timeout):
        self.requests.append(
            {"url": url, "headers": dict(headers), "body": body, "timeout": timeout}
        )
        if len(self.contents) > 1:
            content = self.contents.pop(0)
        elif self.contents:
            content = self.contents[0]
        else:
            content = ""
        payload = {"choices": [{"message": {"role": "assistant", "content": content}}]}
        return json.dumps(payload).encode("utf-8")


TINY_GRID = {
    "schema_version": "1.0",
    "id": "tiny-grid",
    "name": "Tiny 11/0.4 kV grid",
    "frequency_hz": 50,
    "sn_mva": 1.0,
    "standards_pack": {"id": "pack-iec-global", "version": "1.0.0"},
    "buses": [
        {"id": "bus-11kv", "name": "11 kV bus", "vn_kv": 11.0},
        {"id": "bus-04kv", "name": "0.4 kV bus", "vn_kv": 0.4},
    ],
    "external_grids": [
        {
            "id": "grid",
            "name": "Utility infeed",
            "bus": "bus-11kv",
            "vm_pu": 1.0,
            "s_sc_max_mva": 250,
            "s_sc_min_mva": 150,
            "rx_max": 0.1,
            "rx_min": 0.1,
        }
    ],
    "transformers": [
        {
            "id": "tr-1",
            "name": "TR-1",
            "hv_bus": "bus-11kv",
            "lv_bus": "bus-04kv",
            "sn_mva": 1.0,
            "vn_hv_kv": 11.0,
            "vn_lv_kv": 0.415,
            "vk_percent": 5.0,
            "vkr_percent": 1.0,
            "vector_group": "Dyn11",
            "shift_degree": 330,
        }
    ],
    "loads": [
        {"id": "load-1", "name": "Load", "bus": "bus-04kv", "p_mw": 0.4, "q_mvar": 0.15}
    ],
}


@pytest.fixture()
def factory_grid() -> VoltGrid:
    return VoltGrid.model_validate_json(
        (EXAMPLES / "factory_substation.volt.json").read_text(encoding="utf-8")
    )


@pytest.fixture()
def overloaded_grid() -> VoltGrid:
    return VoltGrid.model_validate_json(
        (EXAMPLES / "overloaded_feeder.volt.json").read_text(encoding="utf-8")
    )


def _configured(**overrides) -> LLMConfig:
    values = {"base_url": "http://fake-llm/v1", "model": "fake-model"}
    values.update(overrides)
    return LLMConfig(**values)


# --------------------------------------------------------------------- config


def test_config_from_env_and_merged(monkeypatch):
    monkeypatch.setenv("VOLTENGINE_LLM_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("VOLTENGINE_LLM_API_KEY", "secret-from-env")
    monkeypatch.setenv("VOLTENGINE_LLM_MODEL", "env-model")
    monkeypatch.setenv("VOLTENGINE_LLM_TIMEOUT_S", "12.5")

    config = LLMConfig.from_env()
    assert config.base_url == "http://localhost:11434/v1"
    assert config.api_key == "secret-from-env"
    assert config.model == "env-model"
    assert config.timeout_s == 12.5
    assert config.configured is True

    # api_key is optional for local endpoints.
    assert LLMConfig(base_url="http://localhost:11434/v1", model="m").configured is True
    assert LLMConfig(base_url="http://x").configured is False
    assert LLMConfig(model="m").configured is False

    base = LLMConfig(base_url="http://a", api_key="", model="m1", timeout_s=30.0)
    merged = base.merged(
        {"base_url": "", "model": "m2", "api_key": "key-2", "timeout_s": 45.0, "bogus": "x"}
    )
    assert merged.base_url == "http://a"  # empty override keeps the old value
    assert merged.model == "m2"
    assert merged.api_key == "key-2"
    assert merged.timeout_s == 45.0
    assert merged.merged({"timeout_s": None}).timeout_s == 45.0
    # merged() does not mutate the original.
    assert base.model == "m1"
    assert base.api_key == ""
    assert base.timeout_s == 30.0


# --------------------------------------------------------------------- client


def test_call_chat_unconfigured_raises():
    with pytest.raises(LLMError, match="not configured"):
        call_chat(LLMConfig(), [{"role": "user", "content": "hi"}])


def test_call_chat_sends_model_and_parses():
    transport = FakeTransport("hello from the llm")
    config = LLMConfig(
        base_url="http://fake-llm/v1/", api_key="secret123", model="test-model"
    )
    result = call_chat(
        config,
        [{"role": "user", "content": "hi"}],
        transport=transport,
        temperature=0.7,
    )
    assert result == "hello from the llm"

    request = transport.requests[0]
    assert request["url"].endswith("/chat/completions")
    assert request["url"] == "http://fake-llm/v1/chat/completions"
    assert request["headers"]["Authorization"] == "Bearer secret123"
    body = json.loads(request["body"].decode("utf-8"))
    assert body["model"] == "test-model"
    assert body["messages"] == [{"role": "user", "content": "hi"}]
    assert body["temperature"] == 0.7

    # No api_key -> no Authorization header.
    transport2 = FakeTransport("ok")
    call_chat(_configured(), [{"role": "user", "content": "hi"}], transport=transport2)
    assert "Authorization" not in transport2.requests[0]["headers"]


def test_extract_json_fenced():
    text = 'Here is the grid:\n```json\n{"a": 1, "b": [2, 3]}\n```\nDone.'
    assert extract_json(text) == {"a": 1, "b": [2, 3]}
    assert extract_json('prefix [1, 2, 3] suffix') == [1, 2, 3]
    with pytest.raises(LLMError):
        extract_json("sorry no")


# ------------------------------------------------------------------ services


def test_prompt_to_grid_with_fake_llm():
    transport = FakeTransport(json.dumps(TINY_GRID))
    result = prompt_to_grid(
        _configured(), "Build a tiny 11/0.4 kV substation", transport=transport
    )

    assert result["converged"] is True
    assert isinstance(result["messages"], list)
    assert isinstance(result["warnings"], list)
    assert len(result["grid"]["buses"]) == 2

    grid = VoltGrid.model_validate(result["grid"])
    assert len(grid.buses) == 2
    # auto_layout + apply_layout were applied.
    assert any(bus.layout.x != 0 or bus.layout.y != 0 for bus in grid.buses)
    assert grid.transformers[0].layout.x != 0 or grid.transformers[0].layout.y != 0


def test_prompt_to_grid_invalid_json_raises_valueerror():
    transport = FakeTransport("sorry no")
    with pytest.raises(ValueError):
        prompt_to_grid(_configured(), "Build anything", transport=transport)


def test_prompt_to_grid_repairs_invalid_schema_once():
    transport = FakeTransport(json.dumps({"bogus": True}), json.dumps(TINY_GRID))
    result = prompt_to_grid(_configured(), "Build a tiny grid", transport=transport)

    assert len(transport.requests) == 2
    assert result["converged"] is True
    assert len(result["grid"]["buses"]) == 2
    assert any("repair" in warning for warning in result["warnings"])


def test_narrate_rule_based_fallback(factory_grid):
    result = narrate(LLMConfig(), factory_grid)

    assert result["mode"] == "rule-based"
    assert result["text"]
    assert "No issues found" in result["text"]


def test_narrate_llm_polish(factory_grid):
    transport = FakeTransport("Polished narration of a healthy grid.")
    result = narrate(_configured(), factory_grid, transport=transport)

    assert result["mode"] == "llm"
    assert result["text"] == "Polished narration of a healthy grid."


def test_autofix_rule_based_and_no_mutation(overloaded_grid):
    before = overloaded_grid.model_dump(mode="json")

    result = suggest_autofix(LLMConfig(), overloaded_grid)

    assert result["mode"] == "rule-based"
    assert result["suggestions"]
    for suggestion in result["suggestions"]:
        assert suggestion["element_id"]
        assert suggestion["issue"]
        assert suggestion["proposed_change"]
        assert suggestion["rationale"]
    assert overloaded_grid.model_dump(mode="json") == before


def test_autofix_llm_drops_unknown_element_ids(overloaded_grid):
    before = overloaded_grid.model_dump(mode="json")
    llm_suggestions = [
        {
            "element_id": "cbl-mcc",
            "issue": "Thermal overload at cbl-mcc",
            "proposed_change": "Upsize the cable",
            "rationale": "Loading exceeds its limit.",
        },
        {
            "element_id": "no-such-element",
            "issue": "Invented",
            "proposed_change": "Invented fix",
            "rationale": "Invented reason.",
        },
    ]
    transport = FakeTransport(json.dumps(llm_suggestions))

    result = suggest_autofix(_configured(), overloaded_grid, transport=transport)

    assert result["mode"] == "llm"
    assert [s["element_id"] for s in result["suggestions"]] == ["cbl-mcc"]
    assert overloaded_grid.model_dump(mode="json") == before


# ------------------------------------------------------------------------ rag


def _iec_pack_dir() -> Path:
    # _root(None) resolves to <repo>/standards/packs (verified against
    # voltengine.packs.loader); fall back to the in-tree layout.
    candidate = _root(None) / "pack-iec-global"
    if candidate.is_dir():
        return candidate
    return REPO / "standards" / "packs" / "pack-iec-global"


def test_rag_search_catalog_and_rules():
    pack_dir = _iec_pack_dir()
    assert (pack_dir / "rules.yaml").is_file()

    catalog_hits = rag_search(pack_dir, "mccb")
    assert any(hit["source"] == "catalog" for hit in catalog_hits)
    catalog_ids = [str(hit["record_id"] or "").lower() for hit in catalog_hits]
    assert any("mccb" in record_id for record_id in catalog_ids)
    for hit in catalog_hits:
        assert hit["pack_id"] == "pack-iec-global"
        assert hit["snippet"] == hit["name"]

    rule_hits = rag_search(pack_dir, "voltage")
    assert any(hit["source"] == "rules" for hit in rule_hits)
    for hit in rule_hits:
        if hit["source"] == "rules":
            assert "voltage" in hit["snippet"].lower()
            assert hit["record_id"] is None
            assert hit["kind"] == "rules"

    assert len(rag_search(pack_dir, "voltage", limit=2)) <= 2

    with pytest.raises(ValueError, match="pack not found"):
        rag_search(REPO / "standards" / "packs" / "pack-does-not-exist", "mccb")


# --- endpoint wiring (lead): 501 unconfigured, narrate/autofix rule-based, RAG 404 ---


def test_llm_endpoints_unconfigured_and_fallbacks(monkeypatch):
    from fastapi.testclient import TestClient

    from voltengine.api.app import app

    for var in ("VOLTENGINE_LLM_BASE_URL", "VOLTENGINE_LLM_MODEL"):
        monkeypatch.delenv(var, raising=False)
    client = TestClient(app)

    status = client.post("/llm/status", json={})
    assert status.status_code == 200 and status.json()["configured"] is False

    chat = client.post("/llm/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    assert chat.status_code == 501

    p2g = client.post("/llm/prompt-to-grid", json={"prompt": "a factory"})
    assert p2g.status_code == 501

    grid = json.loads((REPO / "examples" / "factory_substation.volt.json").read_text(encoding="utf-8"))
    narr = client.post("/llm/narrate", json={"grid": grid})
    assert narr.status_code == 200, narr.text
    assert narr.json()["mode"] == "rule-based"

    fix = client.post("/llm/autofix", json={"grid": grid})
    assert fix.status_code == 200, fix.text
    assert fix.json()["mode"] == "rule-based"

    rag = client.post("/llm/rag", json={"query": "mccb", "pack_id": "pack-iec-global"})
    assert rag.status_code == 200 and rag.json()["citations"]

    assert client.post("/llm/rag", json={"query": "x", "pack_id": "pack-nope"}).status_code == 404
