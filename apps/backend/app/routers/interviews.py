"""Interview preparation without a language model. It is built from real data and fixed templates, and it says which is which:
- topics to prepare come from the skills an ad (or the market for a field and country) really names, with the share of ads naming each;
- the practice prompts are fixed templates with the skill filled in (they are not written for the job and not "likely questions");
- the answer check applies visible rules (length, a concrete figure, situation/action/result words). It is not a grade of quality or a prediction of the interviewer's view."""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from data_platform.resume import analyze as AN

from .. import appdb, crypto
from .. import security as S

router = APIRouter(prefix="/api/v1/interviews", tags=["interviews"])

TEMPLATES = [
    "Describe a task where you used {skill}. What was the situation, what did you do yourself, and what happened as a result?",
    "What is one mistake or difficulty you had with {skill}, and what did you change afterwards?",
    "How would you explain {skill} to a colleague who has never used it?",
]
GENERAL = ["Tell me about yourself in about one minute, focused on this role.", "Why this employer and this role?", "Describe a time you disagreed with a colleague. What did you do?", "Describe something you finished under time pressure."]
STAR = {"situation": r"\b(situation|context|at the time|we had|the team was|the project)\b", "action": r"\b(i (built|wrote|designed|led|created|decided|analy[sz]ed|fixed|set up|developed|implemented)|i did|my role|i was responsible)\b",
        "result": r"\b(result(ed)?|as a result|outcome|reduced|increased|improved|saved|delivered|led to|so that)\b"}


class PrepReq(BaseModel):
    ad_key: int | None = Field(default=None, gt=0)
    job_field: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=60)
    resume_id: int | None = Field(default=None, gt=0)
    topics: int = Field(default=6, ge=1, le=10)


@router.post("/prep")
def prep(req: PrepReq, u: S.Signed) -> dict[str, Any]:
    t = AN.target_skills(req.ad_key, req.job_field, req.country, limit=req.topics + 6)
    if not t["ok"]: raise HTTPException(422, t["reason"])
    have: set[str] = set()
    if req.resume_id:
        r = appdb.run("SELECT profile_enc FROM app.resume WHERE resume_id=%s AND user_id=%s", (req.resume_id, u.id), "one")
        if not r: raise HTTPException(404, "No such resume.")
        have = {s.lower() for s in crypto.dec(r["profile_enc"])["skills"]}
    skills = t["required"][: req.topics]
    topics = [{"skill": s, "on_your_resume": (s.lower() in have) if req.resume_id else None,
               "advice": ("It is on your resume: be ready to give one real example." if s.lower() in have else "It is not on your resume. Say honestly what you know, and what you would do to learn it.") if req.resume_id else None,
               "practice_prompts": [x.format(skill=s) for x in TEMPLATES]} for s in skills]
    return {"basis": t["label"], "sample_ads": t.get("sample"), "topics": topics, "general_prompts": GENERAL,
            "notes": ["Topics are the skills the ads really name. The practice prompts are fixed templates with the skill filled in: they are not questions this employer will ask.",
                      "There is no mock interviewer and no answer grading: no language model is connected.", "Do not claim skills you do not have."]}


class AnswerReq(BaseModel):
    answer: str = Field(min_length=1, max_length=3000)


@router.post("/check-answer")
def check(req: AnswerReq, _: S.Signed) -> dict[str, Any]:
    a = req.answer.strip(); words = len(a.split()); low = a.lower(); notes = []
    found = {k: bool(re.search(p, low)) for k, p in STAR.items()}
    figs = re.findall(r"\b\d[\d,.]*\s?(%|percent|k|m|hours?|days?|weeks?|months?|users?|people|clients?|customers?)?", a)
    we, i = len(re.findall(r"\bwe\b", low)), len(re.findall(r"\bi\b", low))
    if words < 40: notes.append(f"Only {words} words. An answer to a behavioural prompt is usually 100 to 250 words (about one to two minutes spoken).")
    elif words > 350: notes.append(f"{words} words is long for one answer (over about three minutes spoken). Cut the background.")
    for k, ok in found.items():
        if not ok: notes.append(f"No clear {k} words were found. If your answer has one, make it easier to hear.")
    if not figs: notes.append("No figure (a count, a time, a percentage) was found. Add one only if it is true.")
    if we > 2 * max(i, 1): notes.append("Mostly 'we'. The interviewer wants to know what you personally did.")
    return {"words": words, "has": found, "has_a_figure": bool(figs), "i_count": i, "we_count": we, "notes": notes or ["The simple checks found nothing to flag."],
            "not": "These are visible rules, not a score of how good the answer is. Nothing is stored."}
