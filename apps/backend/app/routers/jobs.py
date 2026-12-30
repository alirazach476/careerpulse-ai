"""Job explorer and company endpoints: filters, sorting, pagination, details, keyword / semantic / hybrid search. Public (guests may read); closed ads are labelled, never hidden as open."""
from __future__ import annotations

import functools
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .. import db
from .. import security as S

router = APIRouter(prefix="/api/v1", tags=["jobs"], dependencies=[Depends(S.limit("default"))])
FRESH_DAYS = 90
SELECT = """SELECT f.ad_key, f.title, e.display_name AS employer, e.employer_key, k.name AS country, f.location_raw AS place, f.posted_date, f.state, f.job_url AS url, tf.job_field, tf.job_level,
       CASE WHEN tf.says_remote THEN 'Remote' WHEN tf.says_hybrid THEN 'Hybrid' ELSE 'Not stated' END AS work_mode, et.code AS employment_type, ds.name AS source,
       f.salary_min, f.salary_max, f.salary_currency, f.salary_period"""
FROM = """FROM wh.fact_job_ads f JOIN wh.dim_employer e USING (employer_key) LEFT JOIN wh.dim_country k USING (country_key) LEFT JOIN wh.title_features tf ON tf.title = f.title
       JOIN wh.dim_employment_type et ON et.type_key = f.employment_type_key JOIN wh.dim_dataset ds USING (dataset_key) LEFT JOIN nlp.dup d ON d.ad_key = f.ad_key"""


def shape(r: dict) -> dict:
    age = (date.today() - r["posted_date"]).days if r.get("posted_date") else None
    pay = None if r["salary_min"] is None and r["salary_max"] is None else {"min": float(r["salary_min"]) if r["salary_min"] is not None else None, "max": float(r["salary_max"]) if r["salary_max"] is not None else None,
                                                                              "currency": r["salary_currency"], "period": r["salary_period"], "kind": "stated in the ad"}
    return {"ad_key": r["ad_key"], "title": r["title"], "employer": r["employer"], "employer_key": r["employer_key"], "country": r["country"], "place": r["place"], "posted": str(r["posted_date"]) if r["posted_date"] else None,
            "age_days": age, "fresh": age is not None and age <= FRESH_DAYS and r["state"] != "closed", "state": r["state"], "url": r["url"], "job_field": r["job_field"], "job_level": r["job_level"], "work_mode": r["work_mode"],
            "employment_type": r["employment_type"], "source": r["source"], "pay": pay, "field_and_level_note": "job field and level are read from the title by rules"}


class Page(BaseModel):
    page: int
    page_size: int
    has_more: bool
    items: list[dict]
    note: str


@functools.lru_cache(maxsize=1)
def _title_values() -> dict[str, set[str]]:
    """The job fields and levels that exist (small lists, read once): a filter on a value that does not exist answers at once."""
    return {c: {r["v"] for r in db.rows(f"SELECT DISTINCT {c} AS v FROM wh.title_features WHERE {c} IS NOT NULL")} for c in ("job_field", "job_level")}


@router.get("/jobs")
def list_jobs(q: Annotated[str | None, Query(min_length=2, max_length=100)] = None, country: Annotated[str | None, Query(max_length=60)] = None, city: Annotated[str | None, Query(max_length=60)] = None,
              company: Annotated[str | None, Query(max_length=80)] = None, job_field: Annotated[str | None, Query(max_length=80)] = None, level: Annotated[str | None, Query(max_length=40)] = None,
              work_mode: Literal["Remote", "Hybrid"] | None = None, employment_type: Annotated[str | None, Query(max_length=30)] = None,
              skills: Annotated[list[str] | None, Query(max_length=5)] = None, salary_currency: Annotated[str | None, Query(pattern="^[A-Z]{3}$")] = None, min_pay: Annotated[float | None, Query(ge=0)] = None,
              posted_after: date | None = None, posted_before: date | None = None, status: Literal["current", "open", "closed", "all"] = "current",
              sort: Literal["newest", "oldest", "title", "relevance"] = "newest", page: Annotated[int, Query(ge=1, le=500)] = 1, page_size: Annotated[int, Query(ge=1, le=50)] = 20) -> dict[str, Any]:
    w, a = ["f.record_type <> 'ai_profile'", "coalesce(d.is_kept, true)"], {}
    w.append({"current": "f.state IN ('open','unknown')", "open": "f.state = 'open'", "closed": "f.state = 'closed'", "all": "true"}[status])
    if q: w.append("f.title_tsv @@ plainto_tsquery('simple', %(q)s)"); a["q"] = q
    if country:
        ck = db.rows("SELECT country_key FROM wh.dim_country WHERE name = %(c)s", {"c": country})
        if not ck: return {"page": page, "page_size": page_size, "has_more": False, "items": [], "note": f"No ads are held for the country '{country[:40]}'."}   # an unknown name must not make the database scan every ad
        w.append("f.country_key = %(ck)s"); a["ck"] = ck[0]["country_key"]
    if city: w.append("f.location_raw ILIKE %(city)s"); a["city"] = f"%{city}%"
    if company: w.append("e.display_name ILIKE %(company)s"); a["company"] = f"%{company}%"
    if job_field or level:
        known = _title_values()
        if (job_field and job_field not in known["job_field"]) or (level and level not in known["job_level"]):
            return {"page": page, "page_size": page_size, "has_more": False, "items": [], "note": "No ads have that job field or level."}
    if job_field: w.append("tf.job_field = %(jf)s"); a["jf"] = job_field
    if level: w.append("tf.job_level = %(lv)s"); a["lv"] = level
    if work_mode == "Remote": w.append("tf.says_remote")
    if work_mode == "Hybrid": w.append("tf.says_hybrid")
    if employment_type: w.append("et.code = %(et)s"); a["et"] = employment_type
    if posted_after: w.append("f.posted_date >= %(pa)s"); a["pa"] = posted_after
    if posted_before: w.append("f.posted_date <= %(pb)s"); a["pb"] = posted_before
    if min_pay is not None:
        if not salary_currency: raise HTTPException(422, "Give the currency (salary_currency) together with min_pay: pay in different currencies cannot be compared.")
        w.append("f.salary_currency = %(cur)s AND coalesce(f.salary_max, f.salary_min) >= %(mp)s"); a["cur"] = salary_currency; a["mp"] = min_pay
    for i, s in enumerate(skills or []):
        w.append(f"EXISTS (SELECT 1 FROM nlp.ad_skill s WHERE s.ad_key = f.ad_key AND s.confidence >= 0.6 AND s.skill_id = (SELECT skill_id FROM nlp.skill WHERE name = %(sk{i})s))"); a[f"sk{i}"] = s
    order = {"newest": "f.posted_date DESC NULLS LAST, f.ad_key DESC", "oldest": "f.posted_date ASC NULLS LAST", "title": "f.title ASC, f.ad_key",
             "relevance": "ts_rank(f.title_tsv, plainto_tsquery('simple', %(q)s)) DESC, f.posted_date DESC NULLS LAST" if q else "f.posted_date DESC NULLS LAST"}[sort]
    a["lim"], a["off"] = page_size + 1, (page - 1) * page_size
    rows = db.rows(f"{SELECT} {FROM} WHERE {' AND '.join(w)} ORDER BY {order} LIMIT %(lim)s OFFSET %(off)s", a)
    return {"page": page, "page_size": page_size, "has_more": len(rows) > page_size, "items": [shape(r) for r in rows[:page_size]],
            "note": "Ads we collected, not the whole market. Job field, level and work mode are read from the title by rules. Pay is shown only when the ad states it."}


@router.get("/jobs/{ad_key}")
def job_detail(ad_key: int) -> dict[str, Any]:
    r = db.rows(f"{SELECT}, f.status_note, f.last_seen_date {FROM} WHERE f.ad_key = %(k)s AND f.record_type <> 'ai_profile'", {"k": ad_key})
    if not r: raise HTTPException(404, "No such job.")
    out = shape(r[0]); out["last_seen"] = str(r[0]["last_seen_date"]) if r[0]["last_seen_date"] else None; out["status_note"] = r[0]["status_note"]
    sk = db.rows("SELECT n.name, s.level FROM nlp.ad_skill s JOIN nlp.skill n USING (skill_id) WHERE s.ad_key=%(k)s AND s.confidence>=0.6 AND NOT n.often_boilerplate ORDER BY s.confidence DESC", {"k": ad_key})
    out["skills_required"] = [x["name"] for x in sk if x["level"] == "required"]; out["skills_preferred"] = [x["name"] for x in sk if x["level"] != "required"]
    t = db.rows("SELECT left(description, 3000) AS d FROM wh.job_ad_texts t JOIN wh.fact_job_ads f USING (ad_key) WHERE ad_key=%(k)s AND f.text_origin='employer'", {"k": ad_key})
    out["description"] = t[0]["d"] if t else None
    out["description_note"] = "Employer-written text, shown as plain text." if t else "No employer-written text is held for this ad."
    return out


class SearchReq(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    mode: Literal["keyword", "semantic", "hybrid"] = "hybrid"
    country: str | None = Field(default=None, max_length=60)
    limit: int = Field(default=10, ge=1, le=25)


@router.post("/jobs/search")
def search(req: SearchReq) -> dict[str, Any]:
    from data_platform.agents import tools as A
    from data_platform.rag import retrieve as R
    fn = {"keyword": R.lexical, "semantic": R.dense, "hybrid": lambda q, k, s, c: R.rerank(q, R.hybrid(q, 60, s, c), k)}[req.mode]
    hits = fn(req.query, req.limit * 3, ["job_ad"], req.country)
    keys = []
    for h in hits:
        last = h.uri.split("/")[-1]
        if last.isdigit() and int(last) not in keys: keys.append(int(last))
    rows = A._ad_rows(keys); out = []
    for k in keys:
        r = rows.get(k)
        if r and r["state"] != "closed":
            age = (date.today() - date.fromisoformat(r["posted"])).days if r["posted"] else None
            out.append({**r, "age_days": age, "fresh": age is not None and age <= FRESH_DAYS})
        if len(out) == req.limit: break
    return {"mode": req.mode, "items": out, "note": "Searches a sample of ads (the most recent per country). Closed ads are left out."}


@router.get("/companies")
def companies(search: Annotated[str | None, Query(min_length=2, max_length=80)] = None, country: Annotated[str | None, Query(max_length=60)] = None,
              page: Annotated[int, Query(ge=1, le=500)] = 1, page_size: Annotated[int, Query(ge=1, le=50)] = 20) -> dict[str, Any]:
    rows = db.rows("""SELECT employer_key, max(employer) AS employer, sum(ads)::int AS ads, count(DISTINCT country)::int AS countries FROM marts.mart_employer_cube
                      WHERE state IN ('open','unknown') AND (%(s)s::text IS NULL OR employer ILIKE %(s2)s) AND (%(c)s::text IS NULL OR country = %(c)s) GROUP BY employer_key ORDER BY 3 DESC LIMIT %(l)s OFFSET %(o)s""",
                   {"s": search, "s2": f"%{search}%", "c": country, "l": page_size + 1, "o": (page - 1) * page_size})
    return {"page": page, "page_size": page_size, "has_more": len(rows) > page_size, "items": rows[:page_size], "note": "Employers with the most ads we hold are those our sources list most; this is not a ranking of real hiring."}


@router.get("/companies/{employer_key}")
def company(employer_key: int) -> dict[str, Any]:
    head = db.rows("SELECT display_name FROM wh.dim_employer WHERE employer_key=%(k)s", {"k": employer_key})
    if not head: raise HTTPException(404, "No such company.")
    g = lambda col: db.rows(f"SELECT {col} AS name, sum(ads)::int AS ads FROM marts.mart_employer_cube WHERE employer_key=%(k)s AND state IN ('open','unknown') GROUP BY 1 ORDER BY 2 DESC LIMIT 10", {"k": employer_key})   # noqa: E731
    tot = db.rows("SELECT coalesce(sum(ads) FILTER (WHERE state IN ('open','unknown')),0)::int AS active, coalesce(sum(ads) FILTER (WHERE state='closed'),0)::int AS closed, coalesce(sum(ads_with_pay),0)::int AS with_pay FROM marts.mart_employer_cube WHERE employer_key=%(k)s", {"k": employer_key})[0]
    months = db.rows("SELECT to_char(posted_date,'YYYY-MM') AS month, count(*)::int AS ads FROM wh.fact_job_ads WHERE employer_key=%(k)s AND record_type<>'ai_profile' AND posted_date IS NOT NULL GROUP BY 1 ORDER BY 1 DESC LIMIT 24", {"k": employer_key})
    skills = db.rows("""SELECT n.name AS skill, count(*)::int AS ads FROM nlp.ad_skill s JOIN nlp.skill n USING (skill_id) JOIN wh.fact_job_ads f USING (ad_key) WHERE f.employer_key=%(k)s AND s.confidence>=0.6 AND NOT n.often_boilerplate
                        AND f.state<>'closed' GROUP BY 1 ORDER BY 2 DESC LIMIT 10""", {"k": employer_key})
    modes = db.rows("""SELECT CASE WHEN tf.says_remote THEN 'Remote' WHEN tf.says_hybrid THEN 'Hybrid' ELSE 'Not stated' END AS name, count(*)::int AS ads FROM wh.fact_job_ads f LEFT JOIN wh.title_features tf ON tf.title=f.title
                      WHERE f.employer_key=%(k)s AND f.state<>'closed' AND f.record_type<>'ai_profile' GROUP BY 1 ORDER BY 2 DESC""", {"k": employer_key})
    levels = db.rows("""SELECT tf.job_level AS name, count(*)::int AS ads FROM wh.fact_job_ads f JOIN wh.title_features tf ON tf.title=f.title WHERE f.employer_key=%(k)s AND f.state<>'closed' AND f.record_type<>'ai_profile' GROUP BY 1 ORDER BY 2 DESC""", {"k": employer_key})
    main = (g("job_field") or [{"name": None}])[0]["name"]; mc = (g("country") or [{"name": None}])[0]["name"]
    similar = db.rows("""SELECT employer_key, max(employer) AS employer, sum(ads)::int AS ads FROM marts.mart_employer_cube WHERE job_field=%(f)s AND country=%(c)s AND employer_key<>%(k)s AND state IN ('open','unknown')
                         GROUP BY employer_key ORDER BY 3 DESC LIMIT 6""", {"f": main, "c": mc, "k": employer_key}) if main and mc else []
    return {"employer_key": employer_key, "name": head[0]["display_name"], "totals": tot, "by_country": g("country"), "by_job_field": g("job_field"), "work_mode": modes, "levels": levels, "top_skills": skills, "hiring_by_month": months[::-1],
            "similar_employers": similar, "similar_basis": f"employers with the most ads in {main} in {mc}" if main else None,
            "verified_company_information": None, "career_page": None,
            "notes": ["No verified company information or career-page link is collected, so none is shown.", "Counts are ads we hold. Missing months are missing collection, not missing hiring."]}
