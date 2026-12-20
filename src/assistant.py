"""Orkestrasi RAG: muat dokumen, cari konteks, panggil model lokal."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import llm
from .rag.index import BM25Index, chunk_document
from .rag.loader import DEFAULT_DOCS, load_documents
from .rag.prompt import NO_ANSWER, build_messages
from .rag.retriever import DEFAULT_MIN_SCORE, DEFAULT_TOP_K, retrieve


@dataclass(frozen=True)
class AskResult:
    jawaban: str
    sumber: list[str]
    model: str | None
    latency_ms: float
    konteks: list[dict]


class KnowledgeBase:
    def __init__(
        self,
        docs_dir: Path | str | None = None,
        *,
        include_revoked: bool = False,
    ) -> None:
        self.documents = load_documents(docs_dir or DEFAULT_DOCS)
        self.chunks = [
            chunk
            for document in self.documents
            for chunk in chunk_document(document)
        ]
        self.index = BM25Index(self.chunks, include_revoked=include_revoked)

    def ask(
        self,
        question: str,
        *,
        model: str | None = None,
        top_k: int = DEFAULT_TOP_K,
        min_score: float = DEFAULT_MIN_SCORE,
    ) -> AskResult:
        if not question or not question.strip():
            raise ValueError("Pertanyaan tidak boleh kosong")

        hits = retrieve(
            self.index,
            question,
            k=top_k,
            min_score=min_score,
        )

        if not hits:
            return AskResult(
                jawaban=NO_ANSWER,
                sumber=[],
                model=None,
                latency_ms=0.0,
                konteks=[],
            )

        messages = build_messages(question, hits)
        response = llm.chat(messages, model=model)

        sources: list[str] = []
        for hit in hits:
            if hit.chunk.filename not in sources:
                sources.append(hit.chunk.filename)

        return AskResult(
            jawaban=response["jawaban"],
            sumber=sources,
            model=response["model"],
            latency_ms=response["latency_ms"],
            konteks=[
                {
                    "sumber": hit.chunk.filename,
                    "skor": hit.score,
                    "status": hit.chunk.status,
                }
                for hit in hits
            ],
        )
