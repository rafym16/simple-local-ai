"""Cek cepat koneksi ke model Ollama lokal."""

from __future__ import annotations

from dotenv import load_dotenv

from . import llm

load_dotenv()


def main() -> int:
    try:
        result = llm.chat(
            [{"role": "user", "content": "Halo, jawab singkat: apa kabar?"}]
        )
    except llm.LLMError as exc:
        print(f"error: {exc}")
        return 1

    print(result["jawaban"])
    print(f"model={result['model']} latency_ms={result['latency_ms']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
