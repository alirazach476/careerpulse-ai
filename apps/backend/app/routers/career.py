"""Personalised recommendations, skill gap and roadmap, for signed-in candidates."""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from data_platform.resume import match as MA

from .. import appdb, crypto
from .. import security as S

router = APIRouter(prefix="/api/v1", tags=["career"], dependencies=[Depends(S.limit("default"))])


def _resume(u: S.User, resume_id: int) -> tuple[dict, str]:
    r = appdb.run("SELECT profile_enc, text_enc FROM app.resume WHERE resume_id=%s AND user_id=%s", (resume_id, u.id), "one")
    if not r: raise HTTPException(404, "No such resume.")
    return crypto.dec(r["profile_enc"]), crypto.dec(r["text_enc"])


class RecReq(BaseModel):
    resume_id: int = Field(gt=0)
    country: str | None = Field(default=None, max_length=60)
    weights: dict[str, float] | None = None
    work_mode: Annotated[str, Field(pattern="^(any|Remote|Hybrid)$")] = "any"
    cities: list[str] = Field(default_factory=list, max_length=5)
    levels: list[str] = Field(default_factory=list, max_length=6)
    min_pay: float | None = Field(default=None, ge=0)
    pay_currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    exclude_words: list[str] = Field(default_factory=list, max_length=10)
    limit: int = Field(default=10, ge=1, le=20)


@router.post("/recommendations/jobs")
def recommend_jobs(req: RecReq, u: S.Signed) -> dict[str, Any]:
    prof, text = _resume(u, req.resume_id)
    saved = appdb.run("SELECT data FROM app.preference WHERE user_id=%s", (u.id,), "one")
    prefs = {**(saved["data"] if saved else {}), **{k: v for k, v in req.model_dump().items() if k not in ("resume_id", "weights", "limit") and v not in (None, [], "")}}
    hidden = {r["ad_key"] for r in appdb.run("SELECT ad_key FROM app.feedback WHERE user_id=%s AND kind IN ('dismiss','not_relevant')", (u.id,))}
    out = MA.recommend(prof, text, prefs, req.weights or (saved["data"].get("weights") if saved else None), hidden, req.limit)
    if not out["ok"]: raise HTTPException(422, out["reason"])
    return out


class GapReq(BaseModel):
    resume_id: int = Field(gt=0)
    country: str | None = Field(default=None, max_length=60)
    job_field: str | None = Field(default=None, max_length=80)


@router.post("/career/skill-gap")
def skill_gap(req: GapReq, u: S.Signed) -> dict[str, Any]:
    from data_platform.agents import tools as A
    prof, _ = _resume(u, req.resume_id)
    o = A.call("calculate_skill_gap", {"skills": list(prof["skills"]), "country": req.country, "job_field": req.job_field, "limit": 12})
    if not o.ok: raise HTTPException(422, o.insufficient or o.error or "no gap could be computed")
    return {**o.data, "evidence": o.evidence, "skills_used": list(prof["skills"]), "note": "Gap = skills the ads name most that your profile does not list. It is what ads ask for, not what you need."}


@router.post("/career/roadmap")
def roadmap(req: GapReq, u: S.Signed) -> dict[str, Any]:
    from data_platform.agents import tools as A
    prof, _ = _resume(u, req.resume_id)
    g = A.call("calculate_skill_gap", {"skills": list(prof["skills"]), "country": req.country, "job_field": req.job_field, "limit": 8})
    if not g.ok or not g.data["gap"]: raise HTTPException(422, g.insufficient or g.error or "no gap found")
    r = A.call("generate_learning_roadmap", {"gap": g.data["gap"]})
    return {"target": {"country": req.country, "job_field": req.job_field}, "steps": r.data["steps"], "evidence": g.evidence,
            "not_included": ["learning resources (none are collected)", "a weekly schedule (it needs your time and goals)", "suggested portfolio projects (they need written text)"],
            "note": "An ordering by how many ads name each skill, with skills often named together. It is not a course plan. Tick off progress in the page; it is kept in your browser only."}
