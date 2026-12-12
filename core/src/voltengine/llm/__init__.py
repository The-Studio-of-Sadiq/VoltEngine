"""VoltEngine LLM core: OpenAI-compatible client, pack RAG, and services."""

from .client import LLMConfig, LLMError, call_chat, extract_json
from .rag import rag_search
from .services import narrate, prompt_to_grid, suggest_autofix

__all__ = [
    "LLMConfig",
    "LLMError",
    "call_chat",
    "extract_json",
    "rag_search",
    "prompt_to_grid",
    "narrate",
    "suggest_autofix",
]
