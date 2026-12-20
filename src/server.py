"""Server API pribadi: FastAPI + API key + asisten dokumen RAG."""

from __future__ import annotations

import os
import secrets
from dataclasses import asdict

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import llm
from .assistant import AskResult, KnowledgeBase

load_dotenv()

SERVICE_API_KEY = os.getenv("SERVICE_API_KEY") or os.getenv("API_KEY", "")
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8080"))

app = FastAPI(title="Private AI Server", version="1.0.0")

_knowledge_base: KnowledgeBase | None = None


def get_knowledge_base() -> KnowledgeBase:
    global _knowledge_base

    if _knowledge_base is None:
        _knowledge_base = KnowledgeBase()

    return _knowledge_base


def verify_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> None:
    key = x_api_key

    if not key and authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "bearer":
            key = value.strip()

    if (
        not SERVICE_API_KEY
        or not key
        or not secrets.compare_digest(key, SERVICE_API_KEY)
    ):
        raise HTTPException(status_code=401, detail="API key tidak valid")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)
    model: str | None = None
    temperature: float = llm.DEFAULT_TEMPERATURE


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    model: str | None = None
    top_k: int = Field(default=3, ge=1, le=10)


@app.get("/health")
def health(_: None = Depends(verify_api_key)) -> dict:
    return {
        "status": "ok",
        "model_default": llm.DEFAULT_MODEL,
        "dokumen": len(get_knowledge_base().documents),
    }


@app.post("/v1/chat")
def chat_endpoint(
    request: ChatRequest,
    _: None = Depends(verify_api_key),
) -> dict:
    try:
        return llm.chat(
            [message.model_dump() for message in request.messages],
            model=request.model,
            temperature=request.temperature,
        )
    except llm.LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/v1/ask")
def ask_endpoint(
    request: AskRequest,
    _: None = Depends(verify_api_key),
) -> dict:
    try:
        result: AskResult = get_knowledge_base().ask(
            request.question,
            model=request.model,
            top_k=request.top_k,
        )
        return asdict(result)
    except llm.LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT)
