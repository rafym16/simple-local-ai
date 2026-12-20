"""Uji asisten dokumen dengan 10 pertanyaan terhadap server yang sedang berjalan."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "results/uji_asisten.json"

QUESTIONS = [
    "Berapa target layanan air minum perpipaan yang berlaku?",
    "Apakah D01 masih berlaku?",
    "Apa rumus capaian untuk indikator I1?",
    "Bagaimana aturan data kosong?",
    "Apa arti pembagi nol?",
    "Berapa target I3?",
    "Apakah capaian di atas 100% dipotong?",
    "Apa isi memo D04?",
    "Apa definisi I4?",
    "Berapa suku bunga kredit?",
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Uji 10 pertanyaan ke asisten RAG.")
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--model")
    args = parser.parse_args(argv)

    key = os.getenv("SERVICE_API_KEY") or os.getenv("API_KEY", "")

    if not key:
        print("SERVICE_API_KEY belum diatur di .env")
        return 2

    base = args.url.rstrip("/")
    results = []

    for number, question in enumerate(QUESTIONS, start=1):
        payload = {"question": question}
        if args.model:
            payload["model"] = args.model

        started = time.perf_counter()
        response = requests.post(
            f"{base}/v1/ask",
            headers={"X-API-Key": key},
            json=payload,
            timeout=args.timeout,
        )
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)

        data = response.json()
        results.append(
            {
                "no": number,
                "pertanyaan": question,
                "status_http": response.status_code,
                "total_ms": elapsed_ms,
                "hasil": data,
            }
        )
        print(
            f"[{number}] HTTP {response.status_code} ({elapsed_ms} ms)\n"
            f"Q: {question}\nA: {data.get('jawaban')}\n"
            f"Sumber: {data.get('sumber')}\n"
        )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Laporan: {out}")
    return 0 if all(item["status_http"] == 200 for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
