"""Agent endpoints. The supervisor graph plans, runs typed tools and validates; external actions wait for an explicit decision. No language model is used."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])


class RunRequest(BaseModel):
    question: str = Field(min_length=3, max_length=600)
    resume_text: str | None = Field(default=None, max_length=20000, description="optional; read in memory for this run only, never written to the database or the trace files")


class Decision(BaseModel):
    approve: bool


def _public(r: dict) -> dict:
    r = dict(r)
    r.pop("resume_text", None)
    return r


@router.post("/run")
def run(req: RunRequest) -> dict[str, Any]:
    from data_platform.agents import graph
    return _public(graph.run(req.question, req.resume_text))


@router.post("/{run_id}/decision")
def decide(run_id: str, d: Decision) -> dict[str, Any]:
    from data_platform.agents import graph
    return _public(graph.decide(run_id, d.approve))
