"""Career Copilot endpoints. Answers come from approved analytics tools and quoted passages; no language model writes text."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/copilot", tags=["copilot"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=600)


@router.post("/ask")
def ask(req: AskRequest) -> dict[str, Any]:
    from data_platform.rag import copilot
    return copilot.ask(req.question).to_dict()


@router.get("/search")
def search(q: str = Query(min_length=2, max_length=300), mode: Literal["dense", "lexical", "hybrid", "hybrid+rerank", "agentic"] = "hybrid",
           top: int = 8, country: str | None = None) -> dict[str, Any]:
    from data_platform.rag import retrieve
    if not 1 <= top <= 25:
        raise HTTPException(422, "top must be 1..25")
    hits = retrieve.search(q, mode, top, None, country)
    return {"query": q, "mode": mode, "hits": [{"source": h.source, "title": h.title, "uri": h.uri, "country": h.country, "text": h.text[:600], "score": round(float(h.score), 4)} for h in hits]}
