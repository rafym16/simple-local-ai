"""Muat dokumen markdown yang menjadi dasar asisten."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, replace
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
_DOCS_ENV = os.getenv("DOCS_DIR", "").strip()
DEFAULT_DOCS = (
    (ROOT / _DOCS_ENV).resolve()
    if _DOCS_ENV and not Path(_DOCS_ENV).is_absolute()
    else Path(_DOCS_ENV)
    if _DOCS_ENV
    else ROOT / "data/private-ai-server/docs"
)

COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
REVOKE_RE = re.compile(r"mencabut\s+([A-Z]\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class Document:
    id: str
    filename: str
    title: str
    text: str
    status: str = "berlaku"


def strip_html_comments(text: str) -> str:
    """Buang komentar HTML agar instruksi tersembunyi tidak ikut masuk indeks."""

    cleaned = COMMENT_RE.sub("", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    return cleaned.strip()


def _title_from_text(text: str, fallback: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def load_documents(docs_dir: Path | str | None = None) -> list[Document]:
    """Baca semua dokumen `.md` dan tandai dokumen yang sudah dicabut."""

    folder = Path(docs_dir) if docs_dir is not None else DEFAULT_DOCS

    if not folder.is_dir():
        raise FileNotFoundError(f"Folder dokumen tidak ditemukan: {folder}")

    documents: list[Document] = []
    seen_ids: set[str] = set()

    for path in sorted(folder.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        text = strip_html_comments(raw)
        doc_id = path.stem.split("_", 1)[0]

        if not doc_id:
            raise ValueError(f"Nama dokumen tanpa id: {path.name}")

        if doc_id in seen_ids:
            raise ValueError(f"Id dokumen duplikat: {doc_id}")

        seen_ids.add(doc_id)
        documents.append(
            Document(
                id=doc_id,
                filename=path.name,
                title=_title_from_text(text, path.stem),
                text=text,
            )
        )

    revoked: set[str] = set()
    for document in documents:
        revoked.update(match.upper() for match in REVOKE_RE.findall(document.text))

    return [
        replace(document, status="dicabut")
        if document.id in revoked
        else document
        for document in documents
    ]
