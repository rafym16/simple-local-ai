"""Pengambilan potongan dokumen yang relevan untuk sebuah pertanyaan."""

from __future__ import annotations

from dataclasses import dataclass

from .index import BM25Index, Chunk

DEFAULT_TOP_K = 3
DEFAULT_MIN_SCORE = 0.4


@dataclass(frozen=True)
class RetrievalHit:
    chunk: Chunk
    score: float


def retrieve(
    index: BM25Index,
    question: str,
    *,
    k: int = DEFAULT_TOP_K,
    min_score: float = DEFAULT_MIN_SCORE,
) -> list[RetrievalHit]:
    """Ambil potongan dengan skor BM25 di atas ambang batas."""

    if not question or not question.strip():
        return []

    hits = [
        RetrievalHit(chunk=chunk, score=score)
        for chunk, score in index.search(question, k=k)
        if score >= min_score
    ]
    return hits
