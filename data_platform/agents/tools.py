"""Typed tools for the agents. Every tool: validated input (pydantic), structured output (ToolOutput), a permission level and documented errors.
Calculations and database work are plain functions; no language model is used. A tool never raises to the caller: failures come back as ok=False with an error text.
Permissions: 'read' tools only read the warehouse or index. 'external' tools would act outside the platform; they never run without an explicit approval step, and none has a real integration (nothing is ever sent or submitted)."""
from __future__ import annotations

import functools
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, Field, ValidationError

from data_platform.nlp import extract as X
from data_platform.rag import copilot as CP
from data_platform.rag import retrieve as R
from data_platform.rag import tools as T
from data_platform.warehouse.load import connect

FRESH_DAYS = 90   # an ad older than this is shown with a stale warning; closed ads are never offered as open


class ToolOutput(BaseModel):
    ok: bool
    tool: str
    data: dict[str, Any] = Field(default_factory=dict)
    evidence: dict[str, Any] = Field(default_factory=dict)   # what supports the numbers/links in data (sample size, coverage, as_of, source rows)
    insufficient: str | None = None                          # reason a number is refused
    error: str | None = None
    seconds: float = 0.0


@dataclass
class ToolSpec:
    name: str
    permission: Literal["read", "external"]
    schema: type[BaseModel]
    fn: Callable[..., ToolOutput]
    doc: str
    errors: str = "invalid input -> ok=False, error='invalid input: ...'; database or timeout error -> ok=False, error=<type>"


REGISTRY: dict[str, ToolSpec] = {}


def tool(name: str, schema: type[BaseModel], doc: str, permission: str = "read"):
    def deco(fn):
        REGISTRY[name] = ToolSpec(name, permission, schema, fn, doc)  # type: ignore[arg-type]
        return fn
    return deco


def call(name: str, args: dict, allowed: set[str] | None = None, approved: bool = False) -> ToolOutput:
    t0 = time.perf_counter(); spec = REGISTRY.get(name)
    if spec is None:
        return ToolOutput(ok=False, tool=name, error="unknown tool")
    if allowed is not None and name not in allowed:
        return ToolOutput(ok=False, tool=name, error="this agent is not allowed to use this tool")
    if spec.permission == "external" and not approved:
        return ToolOutput(ok=False, tool=name, error="needs explicit user approval; nothing was done")
    try:
        a = spec.schema(**args)
    except ValidationError as e:
        return ToolOutput(ok=False, tool=name, error=f"invalid input: {str(e.errors()[0]['msg'])[:120]} ({'.'.join(str(x) for x in e.errors()[0]['loc'])})", seconds=round(time.perf_counter() - t0, 3))
    try:
        out = spec.fn(a)
    except Exception as e:   # noqa: BLE001
        out = ToolOutput(ok=False, tool=name, error=f"{type(e).__name__}: {str(e)[:100]}")
    out.seconds = round(time.perf_counter() - t0, 3)
    return out


def _from(r: T.ToolResult, **extra) -> ToolOutput:
    return ToolOutput(ok=r.insufficient is None, tool=r.tool, data={"rows": r.rows, **extra}, insufficient=r.insufficient,
                      evidence={"sample_size": r.sample_size, "coverage": r.coverage, "as_of": r.as_of, "limits": r.limits, "parameters": r.params})


# ---- inputs ----
class Country(BaseModel):
    country: str | None = Field(default=None, max_length=60)


class SearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    country: str | None = Field(default=None, max_length=60)
    level: Literal["Entry level", "Senior", "Manager or lead", "Intern or trainee", "Director or executive"] | None = None
    remote: bool | None = None
    limit: int = Field(default=8, ge=1, le=20)
    max_age_days: int = Field(default=FRESH_DAYS, ge=1, le=3650)


class AdIn(BaseModel):
    ad_key: int = Field(gt=0)


class CompanyIn(BaseModel):
    employer: str = Field(min_length=2, max_length=120)


class SkillDemandIn(BaseModel):
    country: str | None = Field(default=None, max_length=60)
    job_field: str | None = Field(default=None, max_length=80)
    limit: int = Field(default=10, ge=1, le=25)


class RelatedSkillsIn(BaseModel):
    skill: str = Field(min_length=1, max_length=60)
    limit: int = Field(default=8, ge=1, le=20)


class SimilarRolesIn(BaseModel):
    role: str = Field(min_length=2, max_length=80, description="role key from the career graph, as given by the role finder")
    limit: int = Field(default=5, ge=1, le=12)


class CompareIn(BaseModel):
    a: str = Field(min_length=2, max_length=80)
    b: str = Field(min_length=2, max_length=80)
    by: Literal["country", "job_field"]
    country: str | None = Field(default=None, max_length=60)   # used when comparing job fields


class PayIn(BaseModel):
    country: str = Field(min_length=2, max_length=60)
    job_field: str | None = Field(default=None, max_length=80)


class SalaryIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    job_field: str = Field(max_length=80)
    job_level: str = "Not stated"
    us_state: str = "unknown"
    skills: list[str] = Field(default_factory=list, max_length=60)


class Empty(BaseModel):
    pass


class ResumeIn(BaseModel):
    text: str = Field(min_length=80, max_length=20000)


class MatchIn(BaseModel):
    skills: list[str] = Field(max_length=100)
    ad_key: int = Field(gt=0)


class RecIn(BaseModel):
    skills: list[str] = Field(min_length=1, max_length=100)
    country: str = Field(min_length=2, max_length=60)
    level: str | None = None
    text: str = Field(default="", max_length=20000)
    limit: int = Field(default=8, ge=1, le=20)


class GapIn(BaseModel):
    skills: list[str] = Field(max_length=100)
    country: str | None = Field(default=None, max_length=60)
    job_field: str | None = Field(default=None, max_length=80)
    limit: int = Field(default=8, ge=1, le=20)


class RoadmapIn(BaseModel):
    gap: list[dict] = Field(min_length=1, max_length=20)


class SqlIn(BaseModel):
    sql: str = Field(min_length=10, max_length=2000)


class ChartIn(BaseModel):
    kind: Literal["bar", "line"] = "bar"
    title: str = Field(max_length=120)
    rows: list[dict] = Field(min_length=1, max_length=60)
    label: str
    value: str


class ReportIn(BaseModel):
    title: str = Field(max_length=120)
    sections: list[dict] = Field(min_length=1, max_length=20)   # {"heading": str, "lines": [str]}


class ApplyIn(BaseModel):
    ad_key: int = Field(gt=0)


# ---- job tools ----
def _ad_rows(keys: list[int]) -> dict[int, dict]:
    if not keys:
        return {}
    with connect() as c:
        rows = c.execute("""SELECT f.ad_key, f.title, e.display_name, k.name, f.location_raw, f.posted_date, f.state, f.job_url, tf.job_level, tf.says_remote
                            FROM wh.fact_job_ads f JOIN wh.dim_employer e USING (employer_key) LEFT JOIN wh.dim_country k USING (country_key) LEFT JOIN wh.title_features tf ON tf.title = f.title
                            WHERE f.ad_key = ANY(%s)""", (keys,)).fetchall()
    return {r[0]: {"ad_key": r[0], "title": r[1], "employer": r[2], "country": r[3], "place": r[4], "posted": str(r[5]) if r[5] else None, "state": r[6], "url": r[7], "level": r[8], "remote": r[9]} for r in rows}


@tool("search_jobs", SearchIn, "Searches the job-ad index (hybrid + rerank), then checks each hit against the warehouse: closed ads are dropped, age is checked, level and remote filters use the ad's own title features.")
def search_jobs(a: SearchIn) -> ToolOutput:
    hits = R.rerank(a.query, R.hybrid(a.query, 60, ["job_ad"], a.country), 40)
    dropped_injection = 0; seen: set[int] = set(); keys = []; order = {}
    for h in hits:
        if CP.screen(h.text):
            dropped_injection += 1; continue
        if h.doc_id in seen: continue
        seen.add(h.doc_id); ad = h.uri.split("/")[-1]
        if ad.isdigit(): keys.append(int(ad)); order[int(ad)] = h
    rows = _ad_rows(keys); out = []; stale = closed = 0
    for k in keys:
        r = rows.get(k)
        if not r: continue
        if r["state"] == "closed": closed += 1; continue
        if a.level and r["level"] != a.level: continue
        if a.remote is True and not r["remote"]: continue
        age = (date.today() - date.fromisoformat(r["posted"])).days if r["posted"] else None
        r["age_days"] = age; r["fresh"] = age is not None and age <= a.max_age_days
        if not r["fresh"]: stale += 1
        r["relevance_score"] = round(order[k].score, 2); out.append(r)
    out = out[: a.limit]
    return ToolOutput(ok=True, tool="search_jobs", data={"jobs": out}, insufficient=None if out else "no matching open ads in the searchable sample",
                      evidence={"coverage": a.country or "all countries", "sample_size": len(out), "as_of": str(date.today()), "dropped_closed": closed, "stale_in_results": stale, "dropped_instruction_like": dropped_injection,
                                "limits": ["Only a sample of ads is searchable (most recent per country); links go to the original posting, which may have changed."]})


@tool("get_job_details", AdIn, "One ad from the warehouse: title, employer, place, dates, state, link, pay if stated, skills read from its text (required / preferred) and the first 700 characters of its employer-written text.")
def get_job_details(a: AdIn) -> ToolOutput:
    r = _ad_rows([a.ad_key]).get(a.ad_key)
    if not r:
        return ToolOutput(ok=False, tool="get_job_details", error="no such ad")
    with connect() as c:
        sk = c.execute("SELECT n.name, s.level FROM nlp.ad_skill s JOIN nlp.skill n USING (skill_id) WHERE s.ad_key=%s AND s.confidence>=0.6 AND NOT n.often_boilerplate ORDER BY s.confidence DESC", (a.ad_key,)).fetchall()
        tx = c.execute("SELECT left(description, 700) FROM wh.job_ad_texts t JOIN wh.fact_job_ads f USING (ad_key) WHERE ad_key=%s AND f.text_origin='employer'", (a.ad_key,)).fetchone()
        pay = c.execute("SELECT salary_min, salary_max, salary_currency, salary_period FROM wh.fact_job_ads WHERE ad_key=%s", (a.ad_key,)).fetchone()
        src = c.execute("SELECT d.name FROM wh.fact_job_ads f JOIN wh.dim_dataset d USING (dataset_key) WHERE f.ad_key=%s", (a.ad_key,)).fetchone()
    r["source"] = src[0] if src else None
    r["skills_required"] = [n for n, lv in sk if lv == "required"]; r["skills_preferred"] = [n for n, lv in sk if lv != "required"]
    r["pay"] = None if pay[0] is None and pay[1] is None else {"min": float(pay[0]) if pay[0] is not None else None, "max": float(pay[1]) if pay[1] is not None else None, "currency": pay[2], "period": pay[3]}
    r["text_start"] = tx[0] if tx and not CP.screen(tx[0]) else None
    return ToolOutput(ok=True, tool="get_job_details", data=r, evidence={"source": "wh.fact_job_ads", "as_of": str(date.today())})


@tool("get_company_profile", CompanyIn, "Employer name search in the employer report table: ads by country and job field (ads not known to be closed).")
def get_company_profile(a: CompanyIn) -> ToolOutput:
    with connect() as c:
        rows = c.execute("""SELECT employer, country, job_field, sum(ads)::bigint FROM marts.mart_employer_cube WHERE employer ILIKE %s AND state = ANY(%s) GROUP BY 1,2,3 ORDER BY 4 DESC LIMIT 15""",
                         (f"%{a.employer}%", T.STATUS["current"])).fetchall()
    if not rows:
        return ToolOutput(ok=False, tool="get_company_profile", insufficient=f"no employer matching '{a.employer}'")
    names = sorted({r[0] for r in rows})
    return ToolOutput(ok=True, tool="get_company_profile", data={"employers_matched": names[:5], "rows": [{"employer": r[0], "country": r[1], "job_field": r[2], "ads": r[3]} for r in rows]},
                      evidence={"sample_size": int(sum(r[3] for r in rows)), "coverage": "ads not known to be closed", "as_of": str(date.today()), "limits": [T.LIMITS]})


# ---- analytics tools ----
@tool("get_market_overview", Country, "Counts of real ads (open, not known closed, closed), employers and ads with pay, for one country or the top countries.")
def get_market_overview(a: Country) -> ToolOutput:
    return _from(T.ads_overview(a.country))


@tool("get_skill_demand", SkillDemandIn, "Most named skills (share of ads read) for a country and/or job field; refuses under 100 ads with readable text.")
def get_skill_demand(a: SkillDemandIn) -> ToolOutput:
    return _from(T.top_skills(a.country, a.job_field, None, a.limit))


@tool("get_related_skills", RelatedSkillsIn, "Skills most often named in the same ads as a skill (skill graph); says nothing about career moves.")
def get_related_skills(a: RelatedSkillsIn) -> ToolOutput:
    return _from(T.related_skills(a.skill, a.limit))


@tool("get_similar_roles", SimilarRolesIn, "Roles whose ads ask for the most similar skills, with the skills each adds (role graph); not observed career moves.")
def get_similar_roles(a: SimilarRolesIn) -> ToolOutput:
    return _from(T.similar_roles(a.role, a.limit))


@tool("get_salary_statistics", PayIn, "Median and middle-half advertised pay (yearly, one currency) for a country and optional job field; refuses under 30 ads or 5 employers.")
def get_salary_statistics(a: PayIn) -> ToolOutput:
    return _from(T.pay_summary(a.country, a.job_field))


@tool("compare_job_roles", CompareIn, "Side-by-side skill demand and pay for two countries or two job fields.")
def compare_job_roles(a: CompareIn) -> ToolOutput:
    sides = {}
    for name in (a.a, a.b):
        ctry = name if a.by == "country" else a.country; fld = name if a.by == "job_field" else None
        sk = T.top_skills(ctry, fld, None, 8); py = T.pay_summary(ctry, fld) if ctry else None
        sides[name] = {"skills": sk.rows if not sk.insufficient else [], "skills_refused": sk.insufficient, "skill_sample": sk.sample_size,
                       "pay": py.rows[0] if py and py.rows and not py.insufficient else None, "pay_refused": py.insufficient if py else "needs a country"}
    shared = sorted({r["skill"] for r in sides[a.a]["skills"]} & {r["skill"] for r in sides[a.b]["skills"]})
    ok = any(s["skills"] or s["pay"] for s in sides.values())
    return ToolOutput(ok=ok, tool="compare_job_roles", data={"by": a.by, "sides": sides, "shared_top_skills": shared}, insufficient=None if ok else "neither side has enough data",
                      evidence={"coverage": f"{a.a} vs {a.b}", "as_of": str(date.today()), "limits": [T.LIMITS]})


@tool("predict_salary", SalaryIn, "Phase 5 pay model (US only). Refuses when the title is unknown or training data is thin.")
def predict_salary(a: SalaryIn) -> ToolOutput:
    return _from(T.salary_estimate(title=a.title, job_field=a.job_field, job_level=a.job_level, us_state=a.us_state, skills=a.skills))


@tool("forecast_skill_demand", Empty, "Always reports whether a forecast may be shown; today it refuses because there are too few months of history.")
def forecast_skill_demand(a: Empty) -> ToolOutput:
    r = T.forecast_status()
    return ToolOutput(ok=False, tool="forecast_skill_demand", insufficient=r.insufficient or "forecast not available", evidence={"as_of": str(date.today())})


@tool("execute_approved_analytics_query", SqlIn, "Runs one SELECT on the `marts` schema only, after the SQL guard (single statement, allow-list, row limit 200, read-only, time limit).")
def execute_approved_analytics_query(a: SqlIn) -> ToolOutput:
    try:
        rows = T.run_sql(a.sql)
    except T.SQLRejected as e:
        return ToolOutput(ok=False, tool="execute_approved_analytics_query", error=f"rejected by the SQL guard: {e}")
    return ToolOutput(ok=True, tool="execute_approved_analytics_query", data={"rows": rows}, evidence={"sample_size": len(rows), "as_of": str(date.today())})


@tool("create_chart_data", ChartIn, "Turns result rows into chart data (labels and values). Only numbers present in the rows are used.")
def create_chart_data(a: ChartIn) -> ToolOutput:
    try:
        labels = [str(r[a.label]) for r in a.rows]; vals = [float(r[a.value]) for r in a.rows]
    except (KeyError, TypeError, ValueError) as e:
        return ToolOutput(ok=False, tool="create_chart_data", error=f"rows do not have numeric '{a.value}' and '{a.label}': {type(e).__name__}")
    return ToolOutput(ok=True, tool="create_chart_data", data={"type": a.kind, "title": a.title, "labels": labels, "values": vals}, evidence={"sample_size": len(vals)})


@tool("generate_career_report", ReportIn, "Assembles a Markdown report from sections that already carry evidence. It writes no new facts.")
def generate_career_report(a: ReportIn) -> ToolOutput:
    md = [f"# {a.title}", f"_Generated {date.today()} from the CareerPulse AI warehouse. Numbers come from database queries; see the evidence notes._", ""]
    for s in a.sections:
        md.append(f"## {s.get('heading', '')}"); md += [f"- {x}" for x in s.get("lines", [])]; md.append("")
    return ToolOutput(ok=True, tool="generate_career_report", data={"markdown": "\n".join(md), "format": "markdown"}, evidence={"sample_size": len(a.sections)})


# ---- resume tools ----
@functools.lru_cache(maxsize=1)
def _skill_names() -> dict[int, str]:
    with connect() as c:
        return {r[0]: r[1] for r in c.execute("SELECT skill_id, name FROM nlp.skill").fetchall()}


YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.I)


@tool("analyze_resume", ResumeIn, "Reads a resume the user supplied (kept in memory only, never stored): skills from the same rule-based reader as the ads, with the text each came from, and years-of-experience mentions.")
def analyze_resume(a: ResumeIn) -> ToolOutput:
    if CP.screen(a.text):
        a_text = re.sub(CP.INJECTION.pattern, " ", a.text, flags=re.I); flagged = True
    else:
        a_text, flagged = a.text, False
    res = X.extract(a_text); names = _skill_names(); skills = {}
    for f in res.found:
        n = names.get(f.skill_id)
        if n and a_text[f.start:f.end].lower() == f.surface.lower() and f.confidence >= 0.5:
            skills[n] = {"surface": f.surface, "confidence": f.confidence}
    yrs = sorted({int(y) for y in YEARS.findall(a_text) if 0 < int(y) < 50})
    return ToolOutput(ok=bool(skills), tool="analyze_resume", data={"skills": skills, "n_skills": len(skills), "years_mentioned": yrs, "instruction_like_text_removed": flagged},
                      insufficient=None if skills else "no skills could be read from this text",
                      evidence={"method": "rule-based skill reader (about 6 in 10 skills found in ads are right; resume text may differ)", "characters": len(a_text)})


@tool("match_resume_to_job", MatchIn, "Share of one ad's required and preferred skills that the candidate has, with the lists that matched and are missing.")
def match_resume_to_job(a: MatchIn) -> ToolOutput:
    with connect() as c:
        sk = c.execute("SELECT n.name, s.level FROM nlp.ad_skill s JOIN nlp.skill n USING (skill_id) WHERE s.ad_key=%s AND s.confidence>=0.6 AND NOT n.often_boilerplate", (a.ad_key,)).fetchall()
    req = {n for n, lv in sk if lv == "required"}; pre = {n for n, lv in sk if lv != "required"}; have = set(a.skills)
    if not req and not pre:
        return ToolOutput(ok=False, tool="match_resume_to_job", insufficient="no skills were read from this ad's text")
    f = lambda s: round(len(s & have) / len(s), 3) if s else None   # noqa: E731
    return ToolOutput(ok=True, tool="match_resume_to_job", data={"required_share": f(req), "preferred_share": f(pre), "matched_required": sorted(req & have), "missing_required": sorted(req - have), "missing_preferred": sorted(pre - have)},
                      evidence={"ad_key": a.ad_key, "n_required": len(req), "n_preferred": len(pre)})


@functools.lru_cache(maxsize=4)
def _pool(country: str):
    from data_platform.ml import recommend as RC
    return RC.load_pool(country, limit=40000)


@tool("recommend_jobs", RecIn, "Phase 5 content-based recommender over open ads in one country: required/preferred skill share, text meaning similarity, level and work-mode fit; each result is explained. Links are checked against the warehouse.")
def recommend_jobs(a: RecIn) -> ToolOutput:
    from data_platform.ml import recommend as RC
    pool = _pool(a.country)
    if len(pool.meta) < 200:
        return ToolOutput(ok=False, tool="recommend_jobs", insufficient=f"too few ads with skills in {a.country} to recommend from")
    vec = R.embed([a.text[:3000]])[0] if a.text.strip() else None
    prof = RC.Profile(skills=set(a.skills), country=a.country, level=a.level, vector=vec)
    s = RC.score(prof, pool); idx = np.argsort(-s)[: a.limit * 3]
    keys = [int(pool.meta.iloc[i].ad_key) for i in idx]; rows = _ad_rows(keys); out = []
    for i in idx:
        k = int(pool.meta.iloc[i].ad_key); r = rows.get(k)
        if not r or r["state"] == "closed" or s[i] <= 0: continue
        out.append({**r, "score": round(float(s[i]), 3), **{kk: v for kk, v in RC.explain(prof, pool, i).items() if kk != "title"}})
        if len(out) == a.limit: break
    return ToolOutput(ok=bool(out), tool="recommend_jobs", data={"jobs": out}, insufficient=None if out else "no ad scored above zero for this profile",
                      evidence={"sample_size": len(pool.meta), "coverage": f"{a.country}, open ads with skills read (a random half sample)", "as_of": str(date.today()),
                                "limits": ["Baseline recommender: about 3 times better than random at landing in the right job field (Phase 5 model card); no click data exists to learn from."]})


@tool("calculate_skill_gap", GapIn, "Market skills (most named in the chosen country/field) that the candidate does not list, ordered by share of ads naming them.")
def calculate_skill_gap(a: GapIn) -> ToolOutput:
    r = T.top_skills(a.country, a.job_field, None, 25)
    if r.insufficient:
        return ToolOutput(ok=False, tool="calculate_skill_gap", insufficient=r.insufficient)
    have = {s.lower() for s in a.skills}
    miss = [x for x in r.rows if x["skill"].lower() not in have]
    gap = [{"skill": x["skill"], "category": x["category"], "share_of_ads": x["share_of_ads_read"], "ads": x["ads"]} for x in miss if x["category"] != "Soft skill"][: a.limit]   # technical and domain skills first
    soft = [{"skill": x["skill"], "share_of_ads": x["share_of_ads_read"]} for x in miss if x["category"] == "Soft skill"][:3]
    have_top = [x["skill"] for x in r.rows if x["skill"].lower() in have]
    return ToolOutput(ok=True, tool="calculate_skill_gap", data={"gap": gap, "soft_skills_not_listed": soft, "already_have_among_top": have_top},
                      evidence={"sample_size": r.sample_size, "coverage": r.coverage, "as_of": r.as_of, "limits": r.limits + ["Demand is what ads name, not what a person needs. Soft skills are listed separately because they dominate the top of every list."]})


@tool("generate_learning_roadmap", RoadmapIn, "Priority list built from a skill gap: demand share and the skills most often named together with it. It is an ordering of real counts, not a course plan.")
def generate_learning_roadmap(a: RoadmapIn) -> ToolOutput:
    steps = []
    for i, g in enumerate(a.gap, 1):
        pr = T.skill_pairs(g["skill"], 3)
        steps.append({"order": i, "skill": g["skill"], "share_of_ads": g.get("share_of_ads"), "often_named_with": [r["other"] for r in pr.rows]})
    return ToolOutput(ok=True, tool="generate_learning_roadmap", data={"steps": steps}, evidence={"sample_size": len(steps), "limits": ["An ordering by market demand. It does not say how to learn a skill or how long it takes."]})


@tool("submit_application", ApplyIn, "EXTERNAL ACTION. Would submit an application. No integration exists, so even with approval it only records the request; nothing is ever sent.", permission="external")
def submit_application(a: ApplyIn) -> ToolOutput:
    return ToolOutput(ok=True, tool="submit_application", data={"performed": False, "ad_key": a.ad_key, "note": "approved, but no application integration exists; open the ad link and apply yourself"})
