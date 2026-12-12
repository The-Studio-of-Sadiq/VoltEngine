"""OpenAI-compatible chat client used by the VoltEngine LLM services.

The provider is a plain HTTP chat-completions endpoint (OpenAI, Ollama,
vLLM, llama.cpp server, ...).  No third-party HTTP dependency is required:
the default transport uses :mod:`urllib.request`, and tests can inject a
fake transport with the signature
``transport(url, headers, body, timeout) -> bytes``.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

__all__ = ["LLMConfig", "LLMError", "call_chat", "extract_json"]

# transport(url: str, headers: dict, body: bytes, timeout: float) -> bytes
Transport = Callable[[str, dict, bytes, float], bytes]


class LLMError(RuntimeError):
    """Raised when the LLM provider is unconfigured, unreachable, or
    returns a response that cannot be understood."""


@dataclass
class LLMConfig:
    """Connection settings for an OpenAI-compatible chat endpoint."""

    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout_s: float = 60.0

    @property
    def configured(self) -> bool:
        """True when a request can be attempted.

        ``api_key`` is optional (local Ollama/vLLM endpoints usually need
        none); ``base_url`` and ``model`` are required.
        """
        return bool((self.base_url or "").strip() and (self.model or "").strip())

    @classmethod
    def from_env(cls) -> "LLMConfig":
        """Build a config from ``VOLTENGINE_LLM_*`` environment variables."""
        timeout_s = 60.0
        raw_timeout = os.getenv("VOLTENGINE_LLM_TIMEOUT_S")
        if raw_timeout not in (None, ""):
            try:
                timeout_s = float(raw_timeout)
            except (TypeError, ValueError):
                timeout_s = 60.0
        return cls(
            base_url=os.getenv("VOLTENGINE_LLM_BASE_URL", "") or "",
            api_key=os.getenv("VOLTENGINE_LLM_API_KEY", "") or "",
            model=os.getenv("VOLTENGINE_LLM_MODEL", "") or "",
            timeout_s=timeout_s,
        )

    def merged(self, overrides: dict | None) -> "LLMConfig":
        """Return a new config preferring non-empty ``overrides`` values.

        Recognised keys are ``base_url``, ``api_key``, ``model`` and
        ``timeout_s``; unknown keys are ignored, and ``None``/empty-string
        values keep the current setting.  ``self`` is not mutated.
        """
        overrides = overrides or {}
        values: dict[str, Any] = {
            "base_url": self.base_url,
            "api_key": self.api_key,
            "model": self.model,
            "timeout_s": self.timeout_s,
        }
        for key in values:
            if key not in overrides:
                continue
            value = overrides[key]
            if value is None:
                continue
            if isinstance(value, str) and not value.strip():
                continue
            if key == "timeout_s":
                try:
                    value = float(value)  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    continue
            elif not isinstance(value, str):
                value = str(value)
            values[key] = value
        return LLMConfig(**values)


def _default_transport(url: str, headers: dict, body: bytes, timeout: float) -> bytes:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            detail = ""
        raise LLMError(
            f"LLM request failed with HTTP {exc.code}: {detail or exc.reason}"
        ) from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"LLM request failed: {exc.reason}") from exc
    except (TimeoutError, OSError) as exc:
        raise LLMError(f"LLM request failed: {exc}") from exc


def _http_error_to_llm_error(exc: BaseException) -> LLMError:
    if isinstance(exc, urllib.error.HTTPError):
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            detail = ""
        return LLMError(
            f"LLM request failed with HTTP {exc.code}: {detail or exc.reason}"
        )
    if isinstance(exc, urllib.error.URLError):
        return LLMError(f"LLM request failed: {exc.reason}")
    return LLMError(f"LLM request failed: {exc}")


def _content_from_choice(choice: Any) -> str:
    if not isinstance(choice, dict):
        raise LLMError("malformed LLM response: choices[0] is not an object")
    message = choice.get("message")
    if isinstance(message, dict):
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for part in content:
                if isinstance(part, dict):
                    text = part.get("text") or part.get("content")
                    if isinstance(text, str):
                        parts.append(text)
                elif isinstance(part, str):
                    parts.append(part)
            joined = "".join(parts)
            if joined.strip():
                return joined
    text = choice.get("text")
    if isinstance(text, str) and text.strip():
        return text
    raise LLMError(
        "malformed LLM response: missing choices[0].message.content"
    )


def call_chat(
    config: LLMConfig,
    messages,
    *,
    transport: Transport | None = None,
    temperature: float = 0.2,
) -> str:
    """POST a chat-completion request and return the assistant text.

    ``messages`` is a sequence of ``{"role": ..., "content": ...}`` dicts.
    ``transport`` is injectable for tests; the default transport uses
    :func:`urllib.request.urlopen`.  Raises :class:`LLMError` when the
    config is incomplete, the request fails, or the response is malformed.
    """
    if config is None or not config.configured:
        raise LLMError(
            "LLM provider is not configured: set base_url and model "
            "(or VOLTENGINE_LLM_BASE_URL / VOLTENGINE_LLM_MODEL)"
        )
    url = config.base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    body = json.dumps(
        {"model": config.model, "messages": list(messages), "temperature": temperature},
        ensure_ascii=False,
    ).encode("utf-8")

    send = transport if transport is not None else _default_transport
    try:
        raw = send(url, headers, body, float(config.timeout_s))
    except LLMError:
        raise
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
        raise _http_error_to_llm_error(exc) from exc

    if isinstance(raw, str):
        raw_bytes = raw.encode("utf-8")
    elif isinstance(raw, (bytes, bytearray)):
        raw_bytes = bytes(raw)
    else:
        raise LLMError(
            f"malformed LLM response: transport returned {type(raw).__name__}, expected bytes"
        )

    excerpt = raw_bytes.decode("utf-8", errors="replace")[:500]
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LLMError(f"malformed LLM response (not JSON): {excerpt}") from exc
    if not isinstance(payload, dict):
        raise LLMError(f"malformed LLM response (expected object): {excerpt}")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LLMError(f"malformed LLM response: no choices: {excerpt}")
    try:
        return _content_from_choice(choices[0])
    except LLMError:
        raise LLMError(
            "malformed LLM response: missing choices[0].message.content"
        ) from None


def extract_json(text) -> Any:
    """Extract the first JSON object/array from an LLM reply.

    Markdown ```json fences and surrounding prose are tolerated: the
    substring from the first ``{`` or ``[`` to the last matching ``}`` or
    ``]`` is parsed.  Raises :class:`LLMError` when there is nothing
    parseable.
    """
    if not isinstance(text, str) or not text.strip():
        raise LLMError("no JSON found in LLM response: empty response")
    stripped = text.strip()
    starts = [index for index in (stripped.find("{"), stripped.find("[")) if index != -1]
    if not starts:
        raise LLMError("no JSON found in LLM response: no '{' or '[' present")
    start = min(starts)
    closer = "}" if stripped[start] == "{" else "]"
    end = stripped.rfind(closer)
    if end == -1 or end < start:
        raise LLMError("no JSON found in LLM response: unterminated JSON value")
    candidate = stripped[start : end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise LLMError(f"failed to parse JSON from LLM response: {exc}") from exc
