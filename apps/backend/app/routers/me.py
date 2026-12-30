"""The signed-in user's own data: saved jobs, feedback, application tracker, matching preferences. Everything is filtered by the session's user id. The application tracker holds
only what the user types in; no employer response is ever invented."""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import appdb, db
from .. import security as S

router = APIRouter(prefix="/api/v1/me", tags=["me"], dependencies=[Depends(S.limit("default"))])


def _ad(ad_key: int) -> dict:
    r = db.rows("SELECT f.title, e.display_name AS employer, f.location_raw AS place, f.job_url AS url FROM wh.fact_job_ads f JOIN wh.dim_employer e USING (employer_key) WHERE f.ad_key=%(k)s AND f.record_type<>'ai_profile'", {"k": ad_key})
    if not r: raise HTTPException(404, "No such job.")
    return r[0]


class SaveReq(BaseModel):
    ad_key: int = Field(gt=0)
    note: str | None = Field(default=None, max_length=500)


@router.get("/saved-jobs")
def saved(u: S.Signed) -> dict[str, Any]:
    return {"items": appdb.run("SELECT * FROM app.saved_job WHERE user_id=%s ORDER BY saved_at DESC", (u.id,))}


@router.post("/saved-jobs")
def save(r: SaveReq, u: S.Signed) -> dict:
    a = _ad(r.ad_key)
    appdb.run("""INSERT INTO app.saved_job (user_id, ad_key, title, employer, place, url, note) VALUES (%s,%s,%s,%s,%s,%s,%s)
                 ON CONFLICT (user_id, ad_key) DO UPDATE SET note = EXCLUDED.note""", (u.id, r.ad_key, a["title"], a["employer"], a["place"], a["url"], r.note), "none")
    return {"status": "saved"}


@router.delete("/saved-jobs/{ad_key}")
def unsave(ad_key: int, u: S.Signed) -> dict:
    appdb.run("DELETE FROM app.saved_job WHERE user_id=%s AND ad_key=%s", (u.id, ad_key), "none")
    return {"status": "removed"}


class FeedbackReq(BaseModel):
    ad_key: int = Field(gt=0)
    kind: Literal["dismiss", "relevant", "not_relevant"]


@router.post("/feedback")
def feedback(r: FeedbackReq, u: S.Signed) -> dict:
    _ad(r.ad_key)
    if r.kind in ("relevant", "not_relevant"):   # a job cannot be both
        appdb.run("DELETE FROM app.feedback WHERE user_id=%s AND ad_key=%s AND kind IN ('relevant','not_relevant')", (u.id, r.ad_key), "none")
    appdb.run("INSERT INTO app.feedback (user_id, ad_key, kind) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (u.id, r.ad_key, r.kind), "none")
    return {"status": "recorded", "note": "Dismissed jobs are hidden from your recommendations. Ratings are kept for you and are not used to retrain any model."}


@router.delete("/feedback/{ad_key}")
def clear_feedback(ad_key: int, u: S.Signed) -> dict:
    appdb.run("DELETE FROM app.feedback WHERE user_id=%s AND ad_key=%s", (u.id, ad_key), "none")
    return {"status": "cleared"}


STATUS = Literal["saved", "applied", "interview", "offer", "rejected", "withdrawn"]


class AppReq(BaseModel):
    ad_key: int | None = Field(default=None, gt=0)
    title: str = Field(min_length=2, max_length=200)
    employer: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=1000, pattern=r"^https?://")
    status: STATUS = "saved"
    applied_on: date | None = None
    interview_on: date | None = None
    follow_up_on: date | None = None
    notes: str | None = Field(default=None, max_length=2000)


@router.get("/applications")
def applications(u: S.Signed) -> dict[str, Any]:
    rows = appdb.run("SELECT * FROM app.application WHERE user_id=%s ORDER BY updated_at DESC", (u.id,))
    funnel = {s: 0 for s in ("saved", "applied", "interview", "offer", "rejected", "withdrawn")}
    for r in rows: funnel[r["status"]] += 1
    due = [r for r in rows if r["follow_up_on"] and r["follow_up_on"] <= date.today() and r["status"] in ("applied", "interview")]
    return {"items": rows, "funnel": funnel, "follow_ups_due": due, "note": "Everything here is what you entered. The platform does not know whether an employer replied."}


@router.post("/applications")
def add_application(r: AppReq, u: S.Signed) -> dict:
    row = appdb.run("""INSERT INTO app.application (user_id, ad_key, title, employer, url, status, applied_on, interview_on, follow_up_on, notes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING application_id""",
                    (u.id, r.ad_key, r.title, r.employer, r.url, r.status, r.applied_on, r.interview_on, r.follow_up_on, r.notes), "one")
    return {"application_id": row["application_id"]}


@router.put("/applications/{application_id}")
def update_application(application_id: int, r: AppReq, u: S.Signed) -> dict:
    row = appdb.run("""UPDATE app.application SET ad_key=%s, title=%s, employer=%s, url=%s, status=%s, applied_on=%s, interview_on=%s, follow_up_on=%s, notes=%s, updated_at=now()
                       WHERE application_id=%s AND user_id=%s RETURNING application_id""", (r.ad_key, r.title, r.employer, r.url, r.status, r.applied_on, r.interview_on, r.follow_up_on, r.notes, application_id, u.id), "one")
    if not row: raise HTTPException(404, "No such application.")
    return {"status": "updated"}


@router.delete("/applications/{application_id}")
def delete_application(application_id: int, u: S.Signed) -> dict:
    appdb.run("DELETE FROM app.application WHERE application_id=%s AND user_id=%s", (application_id, u.id), "none")
    return {"status": "deleted"}


class Prefs(BaseModel):
    weights: dict[str, float] = Field(default_factory=dict)
    country: str | None = Field(default=None, max_length=60)
    work_mode: Literal["any", "Remote", "Hybrid"] = "any"
    cities: list[str] = Field(default_factory=list, max_length=5)
    levels: list[str] = Field(default_factory=list, max_length=6)
    min_pay: float | None = Field(default=None, ge=0)
    pay_currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    exclude_words: list[str] = Field(default_factory=list, max_length=10)


@router.get("/preferences")
def get_prefs(u: S.Signed) -> dict:
    r = appdb.run("SELECT data FROM app.preference WHERE user_id=%s", (u.id,), "one")
    return r["data"] if r else Prefs().model_dump()


@router.put("/preferences")
def put_prefs(p: Prefs, u: S.Signed) -> dict:
    appdb.run("INSERT INTO app.preference (user_id, data) VALUES (%s,%s) ON CONFLICT (user_id) DO UPDATE SET data = EXCLUDED.data", (u.id, json.dumps(p.model_dump())), "none")
    return {"status": "saved"}
