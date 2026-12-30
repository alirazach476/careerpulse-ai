"""Career roadmaps for every job field and common role, counted from the stored ads (table wh.career_path, rebuilt by data_platform.analytics.career_paths)."""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query

from .. import db

router = APIRouter(prefix="/api/v1", tags=["roadmaps"])
# display bands, not statistics: how many of the ads that name skills also name this one
FOUNDATION, CORE, SPECIAL, DISTINCT = 0.20, 0.07, 0.02, 2.0


@router.get("/roadmaps")
def list_paths(search: Annotated[str | None, Query(min_length=2, max_length=60)] = None, kind: Literal["field", "role"] | None = None) -> dict[str, Any]:
    return _list(search, kind)


@db.cached
def _list(search: str | None, kind: str | None) -> dict[str, Any]:
    w, a = ["ads_with_skills >= 30"], {}
    if kind: w.append("kind = %(k)s"); a["k"] = kind
    if search: w.append("label ILIKE %(s)s"); a["s"] = f"%{search}%"
    rows = db.rows(f"SELECT kind, name, label, ads, ads_with_skills, pay FROM wh.career_path WHERE {' AND '.join(w)} ORDER BY kind, ads DESC", a)
    return {"items": rows, "note": "Fields are read from titles; roles are common normalised titles with at least 300 ads. Counts are unique ads that name at least one skill."}


@router.get("/roadmaps/{kind}/{name}")
def path(kind: Literal["field", "role"], name: str) -> dict[str, Any]:
    return _path(kind, name)


@db.cached
def _path(kind: str, name: str) -> dict[str, Any]:
    head = db.rows("SELECT * FROM wh.career_path WHERE kind = %(k)s AND name = %(n)s", {"k": kind, "n": name})
    if not head: raise HTTPException(404, "No roadmap for that name.")
    h = head[0]
    tot = db.rows("SELECT sum(ads_with_skills) AS n FROM wh.career_path WHERE kind = 'field'")[0]["n"] or 1
    base = {r["skill_id"]: r["n"] / tot for r in db.rows("SELECT skill_id, sum(ads) AS n FROM wh.career_path_skill WHERE kind = 'field' GROUP BY 1")}
    skills = db.rows("""SELECT s.skill_id, k.name AS skill, k.category, s.ads, s.required_ads FROM wh.career_path_skill s JOIN nlp.skill k USING (skill_id)
                        WHERE s.kind = %(k)s AND s.name = %(n)s AND s.ads >= 10 ORDER BY s.ads DESC""", {"k": kind, "n": name})
    n = max(h["ads_with_skills"], 1)
    out = []
    for r in skills:
        share, lift = r["ads"] / n, (r["ads"] / n) / base[r["skill_id"]] if base.get(r["skill_id"]) else None
        stage = "foundation" if share >= FOUNDATION else "core" if share >= CORE else "specialist" if share >= SPECIAL and (lift or 0) >= DISTINCT else None
        if stage: out.append({"skill": r["skill"], "category": r["category"], "ads": r["ads"], "share": share, "required_share": r["required_ads"] / r["ads"], "lift": lift, "stage": stage, "skill_id": r["skill_id"]})
    stages = {s: [x for x in out if x["stage"] == s][:14] for s in ("foundation", "core", "specialist")}
    ids = {x["skill_id"] for v in stages.values() for x in v}
    names = {x["skill_id"]: x["skill"] for v in stages.values() for x in v}
    pairs = [{"a": names[p["skill_a"]], "b": names[p["skill_b"]], "together": p["together"]} for p in
             db.rows("SELECT skill_a, skill_b, together FROM wh.career_path_pair WHERE kind = %(k)s AND name = %(n)s ORDER BY together DESC LIMIT 400", {"k": kind, "n": name})
             if p["skill_a"] in ids and p["skill_b"] in ids][:60]
    for v in stages.values():
        for x in v: del x["skill_id"]
    return {"kind": kind, "name": name, "label": h["label"], "ads": h["ads"], "ads_with_skills": h["ads_with_skills"], "stages": stages, "pairs": pairs, "levels": h["levels"],
            "countries": h["countries"], "employers": h["employers"], "pay": h["pay"],
            "notes": [f"Shares are of the {h['ads_with_skills']:,} unique ads in this path that name at least one skill.",
                      f"Stages are display bands: foundation = named in {FOUNDATION:.0%} or more of those ads, core = {CORE:.0%} to {FOUNDATION:.0%}, specialist = {SPECIAL:.0%} to {CORE:.0%} and at least {DISTINCT:g} times as common as across all fields.",
                      "This is what ads ask for, in the order of how common it is. It is not a course plan and does not promise a job. No learning resources are collected.",
                      "Pay is shown only when at least 30 ads state a yearly amount in one currency."]}
