"""Kompatibilitas client Ollama; implementasi utama ada di src.llm."""

from ..llm import DEFAULT_MODEL, DEFAULT_TEMPERATURE, DEFAULT_TIMEOUT, LLMError, chat

__all__ = [
    "DEFAULT_MODEL",
    "DEFAULT_TEMPERATURE",
    "DEFAULT_TIMEOUT",
    "LLMError",
    "chat",
]
