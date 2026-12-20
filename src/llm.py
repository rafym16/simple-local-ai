"""Client Ollama lokal untuk server AI pribadi."""

from __future__ import annotations

import os
import time
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:2b")
DEFAULT_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "120"))
DEFAULT_TEMPERATURE = 0.0


class LLMError(RuntimeError):
    """Kegagalan saat memanggil model lokal."""


def chat(
    messages: list[dict[str, str]],
    *,
    model: str | None = None,
    timeout: float | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
) -> dict[str, Any]:
    """Kirim percakapan ke Ollama dan kembalikan jawaban beserta latensinya."""

    if not isinstance(messages, list) or not messages:
        raise LLMError("messages harus berupa list dan tidak boleh kosong")

    model_name = model or DEFAULT_MODEL
    payload = {
        "model": model_name,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"temperature": temperature},
    }

    started = time.perf_counter()

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json=payload,
            timeout=timeout or DEFAULT_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise LLMError(f"gagal menghubungi Ollama: {exc}") from exc

    if response.status_code != 200:
        body = (getattr(response, "text", "") or "")[:300]
        raise LLMError(
            f"Ollama mengembalikan HTTP {response.status_code}: {body}"
        )

    try:
        data = response.json()
        answer = data["message"]["content"]
    except (ValueError, KeyError, TypeError) as exc:
        raise LLMError("response Ollama tidak memiliki message.content") from exc

    latency_ms = round((time.perf_counter() - started) * 1000, 2)

    return {
        "jawaban": answer,
        "model": model_name,
        "latency_ms": latency_ms,
    }
