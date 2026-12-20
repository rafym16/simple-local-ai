"""Pemecahan dokumen dan indeks BM25 sederhana tanpa dependensi luar."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .loader import Document

TOKEN_RE = re.compile(r"[a-z0-9]+")

# Kata tanya dan kata fungsi umum agar pertanyaan di luar dokumen tidak
# mendapat skor hanya karena kata seperti "berapa" atau "yang".
STOPWORDS = {
    "ada",
    "adalah",
    "anda",
    "apa",
    "apakah",
    "atau",
    "bagaimana",
    "belum",
    "bisa",
    "bukan",
    "dalam",
    "dan",
    "dapat",
    "dari",
    "dengan",
    "di",
    "dong",
    "hal",
    "harus",
    "ini",
    "itu",
    "jika",
    "juga",
    "kah",
    "kami",
    "kapan",
    "karena",
    "ke",
    "kita",
    "maka",
    "mau",
    "menurut",
    "min",
    "mohon",
    "nya",
    "oleh",
    "pada",
    "saya",
    "secara",
    "sebagai",
    "sesuai",
    "siapa",
    "sudah",
    "tentang",
    "tersebut",
    "tidak",
    "tolong",
    "untuk",
    "ya",
    "yang",
}


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    filename: str
    title: str
    text: str
    status: str


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def chunk_document(document: Document, max_chars: int = 800) -> list[Chunk]:
    """Pecah dokumen per paragraf; dokumen contoh saat ini sangat pendek."""

    paragraphs = [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n", document.text)
        if paragraph.strip()
    ]

    pieces: list[str] = []

    for paragraph in paragraphs:
        if len(paragraph) <= max_chars:
            pieces.append(paragraph)
            continue

        buffer: list[str] = []
        length = 0

        for line in paragraph.splitlines():
            if buffer and length + len(line) + 1 > max_chars:
                pieces.append("\n".join(buffer))
                buffer = []
                length = 0

            buffer.append(line)
            length += len(line) + 1

        if buffer:
            pieces.append("\n".join(buffer))

    return [
        Chunk(
            doc_id=document.id,
            filename=document.filename,
            title=document.title,
            text=piece,
            status=document.status,
        )
        for piece in pieces
    ]


class BM25Index:
    def __init__(
        self,
        chunks: list[Chunk],
        *,
        k1: float = 1.5,
        b: float = 0.75,
        include_revoked: bool = False,
    ) -> None:
        self.k1 = k1
        self.b = b
        self.chunks = [
            chunk
            for chunk in chunks
            if include_revoked or chunk.status != "dicabut"
        ]
        self._tokens = [tokenize(chunk.text) for chunk in self.chunks]
        self._frequencies = [Counter(tokens) for tokens in self._tokens]
        self._lengths = [len(tokens) for tokens in self._tokens]
        self._avg_length = (
            sum(self._lengths) / len(self._lengths) if self._lengths else 0.0
        )
        self._document_frequency: Counter[str] = Counter()

        for tokens in self._tokens:
            self._document_frequency.update(set(tokens))

    def search(self, query: str, k: int = 3) -> list[tuple[Chunk, float]]:
        if not self.chunks or k <= 0:
            return []

        query_terms = {
            token for token in tokenize(query) if token not in STOPWORDS
        }

        if not query_terms:
            return []

        total = len(self.chunks)
        scored: list[tuple[float, int]] = []

        for index, frequencies in enumerate(self._frequencies):
            length = self._lengths[index]
            score = 0.0

            for term in query_terms:
                frequency = frequencies.get(term, 0)

                if frequency == 0:
                    continue

                document_frequency = self._document_frequency[term]
                idf = math.log(
                    1
                    + (total - document_frequency + 0.5)
                    / (document_frequency + 0.5)
                )
                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * length / self._avg_length
                )
                score += idf * (
                    frequency * (self.k1 + 1) / denominator
                )

            if score > 0:
                scored.append((score, index))

        scored.sort(
            key=lambda item: (
                -item[0],
                self.chunks[item[1]].doc_id,
                item[1],
            )
        )

        return [
            (self.chunks[index], round(score, 6))
            for score, index in scored[:k]
        ]
