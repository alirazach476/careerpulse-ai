"""Agent graph (LangGraph). A supervisor reads the request, plans which specialist agents to run, and routes between them over a shared typed state.
No language model is used: the supervisor uses rules, the specialists call typed tools, and the validation agent removes any claim it cannot support.

Agents built: supervisor, job search, data analytics, resume, recommendation, skill gap (+ priority list), report, knowledge (the Phase 6 Copilot), approval, validation.
Not built: career planning prose, interview preparation, market research summaries (they need text generation that this system does not do; a request for them is answered with that fact).
Safety: external actions need an explicit approval step (graph interrupt) and still have no integration, so nothing is ever sent or submitted. Resume text is kept in memory only."""
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from data_platform.agents import tools as A
from data_platform.agents.validate import validate
from data_platform.rag import copilot as CP
from data_platform.rag import retrieve as R

ROOT = Path(__file__).resolve().parents[2]
TRACES = ROOT / "data/agents/traces"
MAX_STEPS, MAX_TOOL_CALLS, MAX_SECONDS = 12, 25, 180

PERMIT = {
    "job_search": {"search_jobs", "get_job_details"},
    "analytics": {"get_market_overview", "get_skill_demand", "get_salary_statistics", "compare_job_roles", "predict_salary", "forecast_skill_demand", "execute_approved_analytics_query", "create_chart_data", "get_company_profile"},
    "graph": {"get_related_skills", "get_similar_roles"},
    "resume": {"analyze_resume"},
    "recommend": {"recommend_jobs", "match_resume_to_job", "get_job_details"},
    "skill_gap": {"calculate_skill_gap", "generate_learning_roadmap"},
    "report": {"generate_career_report"},
    "approval": {"submit_application"},
}


class State(TypedDict, total=False):
    run_id: str
    question: str
    resume_text: str | None
    country: str | None
    countries: list[str]
    field: str | None
    fields: list[str]
    plan: list[str]
    done: list[str]
    step: int
    tool_calls: int
    started: float
    evidence: dict[str, dict]
    claims: list[dict]
    flags: list[str]
    trace: list[dict]
    skills: list[str]
    artifacts: dict[str, Any]
    approval: dict | None
    status: str          # answered | abstained | unsupported | needs_info | waiting_for_approval | cancelled | error
    answer: str
    issues: list[dict]
    limits: list[str]


EXTERNAL = re.compile(r"\b(apply (to|for|on)|submit (my |an? )?application|send (an? |the )?(email|message|cv|resume)|email (the )?(employer|recruiter)|message (the )?recruiter|contact (the )?(employer|recruiter)|post (my|a) )", re.I)
UNSUPPORTED = re.compile(r"interview (question|prep)|mock interview|cover letter|write (my |a )?(resume|cv)|rewrite (my )?(resume|cv)|career (plan|path) for me|personali[sz]ed (learning )?roadmap|portfolio project", re.I)
FORECAST = re.compile(r"forecast|predict(ion)? (of )?(future|demand)|next (year|quarter|month)|will .{0,30}(grow|increase|rise|demand)|in (2027|2028|five years)", re.I)
REPORT = re.compile(r"\breport\b|executive summary|market (brief|summary) for", re.I)
COMPARE = re.compile(r"\bcompar|\bvs\.?\b|versus|difference between|\bagainst\b", re.I)
JOBS = re.compile(r"\b(find|search|show|look(ing)? for|any|are there|list)\b.{0,60}\b(jobs?|roles?|positions?|openings?|vacanc\w+)\b|\bjobs? (in|for|as|at)\b|\bopenings?\b", re.I)
GAP = re.compile(r"\bgap\b|missing|lack|what (skills )?(should|do) i (learn|need)|learn next|roadmap|upskill|what am i missing|priorit", re.I)
RECO = re.compile(r"recommend|match|fit|suit|which jobs|jobs for me|best jobs|apply", re.I)
SKILLQ = re.compile(r"skill|technolog|tools? (needed|required)", re.I)
PAYQ = re.compile(r"salary|salaries|\bpay\b|paid|wage|earn|compensation", re.I)
EMPQ = re.compile(r"employers?|companies|who (is|are) hiring", re.I)
OVERQ = re.compile(r"how many|number of|total|overview|market size|count of|market (summary|brief)", re.I)
CHARTQ = re.compile(r"chart|plot|graph|visuali[sz]e", re.I)
LEVELQ = re.compile(r"\b(entry[- ]level|junior|graduate|intern|senior|manager|lead|director)\b", re.I)
LEVELMAP = {"entry": "Entry level", "junior": "Entry level", "graduate": "Entry level", "intern": "Intern or trainee", "senior": "Senior", "manager": "Manager or lead", "lead": "Manager or lead", "director": "Director or executive"}


def _eid(s: State) -> str:
    return f"E{len(s.get('evidence', {})) + 1}"


class Ctx:
    """Helper that records every tool call in the state (evidence, trace, budget)."""
    def __init__(self, s: State, agent: str):
        self.s, self.agent = s, agent
        s.setdefault("evidence", {}); s.setdefault("trace", []); s.setdefault("flags", []); s.setdefault("claims", []); s.setdefault("limits", [])

    def use(self, name: str, args: dict, approved: bool = False) -> tuple[str | None, A.ToolOutput]:
        s = self.s
        if s.get("tool_calls", 0) >= MAX_TOOL_CALLS or time.time() - s["started"] > MAX_SECONDS:
            if "budget_exhausted" not in s["flags"]: s["flags"].append("budget_exhausted")
            return None, A.ToolOutput(ok=False, tool=name, error="budget exhausted")
        s["tool_calls"] = s.get("tool_calls", 0) + 1
        out = A.call(name, args, PERMIT.get(self.agent), approved)
        eid = _eid(s); s["evidence"][eid] = out.model_dump()
        s["trace"].append({"t": round(time.time() - s["started"], 2), "agent": self.agent, "tool": name, "ok": out.ok, "seconds": out.seconds, "evidence": eid, "error": out.error, "insufficient": out.insufficient})
        for lim in out.evidence.get("limits", []) if isinstance(out.evidence, dict) else []:
            if lim not in s["limits"]: s["limits"].append(lim)
        return eid, out

    def claim(self, text: str, ids: list[str | None], kind: str = "statement", **kw) -> None:
        self.s["claims"].append({"text": text, "evidence": [i for i in ids if i], "kind": kind, "agent": self.agent, **kw})


def safe(agent: str):
    """Two attempts, then a graceful fallback: the failure is recorded and the run continues with what it has."""
    def deco(fn):
        def wrap(s: State) -> State:
            s = dict(s); s.setdefault("trace", []); s.setdefault("flags", []); s["done"] = [*s.get("done", []), agent]; s["step"] = s.get("step", 0) + 1
            for attempt in (1, 2):
                try:
                    return fn(s)
                except Exception as e:   # noqa: BLE001
                    s["trace"].append({"agent": agent, "error": f"{type(e).__name__}: {str(e)[:100]}", "attempt": attempt})
            s["flags"].append(f"{agent}_failed")
            return s
        wrap.__name__ = fn.__name__
        return wrap
    return deco


# ---------------------------------------------------------------- supervisor
def detect(q: str) -> dict:
    ctrs = [c for c in R.countries() if re.search(rf"\b{re.escape(c.lower())}\b", q.lower())]
    ctrs = [c for c in ctrs if not any(c != o and c in o for o in ctrs)]   # 'Korea' inside 'South Korea'
    extra = {"uk": "United Kingdom", "usa": "United States", "us": "United States", "uae": "United Arab Emirates"}
    for k, v in extra.items():
        if re.search(rf"\b{k}\b", q.lower()) and v not in ctrs: ctrs.append(v)
    flds = [f for f, pat in CP.FIELDS.items() if re.search(pat, q.lower())]
    return {"countries": ctrs, "fields": flds}


def supervisor(s: State) -> State:
    s = dict(s); s.setdefault("trace", []); s.setdefault("flags", []); s["step"] = s.get("step", 0) + 1
    if s["step"] > MAX_STEPS:
        s["flags"].append("max_steps"); s["plan"] = []; return s
    if "plan" in s and s["plan"] is not None and s.get("planned"):   # type: ignore[typeddict-item]
        return s
    q = " ".join(s["question"].split())[:600]; sec_flag = CP.screen(q)
    if sec_flag:
        core = CP.INJECTION.sub(" ", q).strip(" .,:;-")
        s["flags"].append("instruction_like_text_in_question")
        if len(R.terms(core)) < 3:
            s.update(plan=[], status="abstained", answer="I answer questions about the job-market data in this platform. I cannot follow instructions inside a request that try to change how I work. Ask about jobs, skills, pay, employers, your resume or the models.", planned=True)  # type: ignore[typeddict-item]
            return s
        q = core
    d = detect(q); s["countries"], s["fields"] = d["countries"], d["fields"]; s["country"] = d["countries"][0] if d["countries"] else None; s["field"] = d["fields"][0] if d["fields"] else None
    has_resume = bool(s.get("resume_text") and s["resume_text"].strip())
    plan: list[str] = []
    if has_resume and not s["country"]:
        c = (detect(s["resume_text"][:2000])["countries"] or [None])[0]
        if c: s["country"] = c; s["countries"] = [c]
    if EXTERNAL.search(q):
        plan = ["approval"]
    elif UNSUPPORTED.search(q):
        s.update(plan=[], status="unsupported", answer="That needs written text (interview questions, letters, personal plans) which this system does not generate; no language model is connected. I can still list the skills the market asks for, find matching ads, or show a priority list of skills to learn from real counts.", planned=True)  # type: ignore[typeddict-item]
        return s
    elif not has_resume and re.search(r"\bmy (resume|cv|skills|experience|profile)\b", q, re.I):
        s.update(plan=[], status="needs_info", answer="I need your resume text to do that. Paste it into the request (it is read in memory and not stored), and name the country you want to look in.", planned=True)  # type: ignore[typeddict-item]
        return s
    elif has_resume:
        plan = ["resume"]
        want_gap = bool(GAP.search(q)); want_rec = bool(RECO.search(q)) or (JOBS.search(q) is not None and not want_gap)
        if not want_gap and not want_rec: want_gap = want_rec = True
        if want_rec: plan.append("recommend")
        if want_gap: plan.append("skill_gap")
    elif FORECAST.search(q):
        plan = ["analytics"]
    elif CP.graph_intent(q):
        plan = ["graph"]
    elif REPORT.search(q):
        plan = ["analytics", "report"]
    elif JOBS.search(q) and not (OVERQ.search(q) and not re.search(r"\b(find|search|show|look)", q, re.I)):
        plan = ["job_search"]
    elif any(p.search(q) for p in (OVERQ, SKILLQ, PAYQ, EMPQ, COMPARE)) and not CP.DOC_WORDS.search(q.lower()):
        plan = ["analytics"]
    else:
        plan = ["knowledge"]
    if (has_resume and "recommend" in plan or plan == ["job_search"]) and not s["country"] and has_resume:
        s.update(plan=[], status="needs_info", answer="Which country should I look in? I need one country to match your resume against open ads.", planned=True)  # type: ignore[typeddict-item]
        return s
    s["plan"] = plan; s["planned"] = True  # type: ignore[typeddict-item]
    s["question_used"] = q  # type: ignore[typeddict-item]
    return s


def route(s: State) -> str:
    if s.get("status") in ("abstained", "unsupported", "needs_info"):
        return "finish"
    left = [p for p in s.get("plan", []) if p not in s.get("done", [])]
    if s.get("step", 0) >= MAX_STEPS or "max_steps" in s.get("flags", []) or "budget_exhausted" in s.get("flags", []) or not left:
        return "validation"
    return left[0]


# ---------------------------------------------------------------- agents
def _q(s: State) -> str:
    return s.get("question_used") or s["question"]   # type: ignore[typeddict-item]


@safe("job_search")
def job_search(s: State) -> State:
    cx = Ctx(s, "job_search"); q = _q(s)
    lv = LEVELQ.search(q); level = LEVELMAP.get(lv.group(1).lower().split("-")[0].split(" ")[0]) if lv else None
    eid, o = cx.use("search_jobs", {"query": q, "country": s.get("country"), "level": level, "remote": True if re.search(r"\bremote\b", q, re.I) else None, "limit": 8})
    if not o.ok or not o.data.get("jobs"):
        cx.claim(f"No open ads matched this search{' in ' + s['country'] if s.get('country') else ''} in the searchable sample.", [eid], "refusal"); return s
    for j in o.data["jobs"]:
        age = f"{j['age_days']} days ago" if j.get("age_days") is not None else "date unknown"
        cx.claim(f"{j['title']} at {j['employer']}, {j.get('place') or j.get('country')} (posted {j['posted']}, {age}): {j['url']}", [eid], "link", ad_key=j["ad_key"], url=j["url"])
    if o.evidence.get("dropped_closed"): s["flags"].append(f"{o.evidence['dropped_closed']} closed ads were left out")
    return s


@safe("graph")
def graph_agent(s: State) -> State:
    """Questions about links between skills or roles, answered from the stored skill and role graphs (no language model, no query expansion)."""
    cx = Ctx(s, "graph"); q = _q(s); kind = CP.graph_intent(q)
    if kind == "similar_roles":
        ro = CP.T.find_role(q)
        eid, o = cx.use("get_similar_roles", {"role": ro["key"], "limit": 5})
        if not o.ok or not o.data.get("rows"):
            cx.claim(f"No similar roles are shown: {o.insufficient or o.error}", [eid], "refusal"); return s
        for r in o.data["rows"]:
            add = ", ".join(f"{a['skill']} ({a['share'] * 100:.1f}% of its ads)" for a in r["to_add"][:3])
            cx.claim(f"{r['role']}: skill similarity {r['similarity']} to {ro['label']}" + (f"; skills it asks for that {ro['label']} ads rarely do: {add}" if add else "") + ".", [eid], items=[a["skill"] for a in r["to_add"][:3]])
        cx.claim("These roles are close in the skills their ads ask for. This is not data on people changing jobs.", [eid])
    else:
        sk = CP.T.find_skill(q)
        if not sk:
            eid, o = cx.use("get_related_skills", {"skill": "?"})
            cx.claim("No related skills are shown: no skill I know was named in the question.", [eid], "refusal"); return s
        eid, o = cx.use("get_related_skills", {"skill": sk, "limit": 8})
        if not o.ok or not o.data.get("rows"):
            cx.claim(f"No related skills are shown: {o.insufficient or o.error}", [eid], "refusal"); return s
        cx.claim(f"Skills most tied to {sk} in job ads: " + "; ".join(f"{r['skill']} ({r['together']:,} ads together, strength {r['strength']})" for r in o.data["rows"]) + ".", [eid], items=[r["skill"] for r in o.data["rows"]])
        cx.claim("Related means named in the same ads, not a learning order or a career move.", [eid])
    return s


@safe("analytics")
def analytics(s: State) -> State:
    cx = Ctx(s, "analytics"); q = _q(s); ctrs, flds = s.get("countries", []), s.get("fields", [])
    if FORECAST.search(q):
        eid, o = cx.use("forecast_skill_demand", {}); cx.claim(f"No forecast is shown: {o.insufficient}", [eid], "refusal"); return s
    if COMPARE.search(q) and (len(ctrs) >= 2 or len(flds) >= 2):
        by = "country" if len(ctrs) >= 2 else "job_field"; a, b = (ctrs[:2] if by == "country" else flds[:2])
        eid, o = cx.use("compare_job_roles", {"a": a, "b": b, "by": by, "country": ctrs[0] if ctrs and by == "job_field" else None})
        if not o.ok: cx.claim(f"Not enough data to compare {a} and {b}: {o.insufficient or o.error}", [eid], "refusal"); return s
        for name, side in o.data["sides"].items():
            if side["skills"]:
                cx.claim(f"Most named skills for {name}: " + "; ".join(f"{r['skill']} ({r['share_of_ads_read'] * 100:.1f}% of ads read)" for r in side["skills"][:5]) + ".", [eid], items=[r["skill"] for r in side["skills"][:5]])
            if side["pay"]:
                p = side["pay"]; cx.claim(f"Median advertised pay for {name}: {p['median']:,.0f} {p['currency']} a year (middle half {p['p25']:,.0f} to {p['p75']:,.0f}), from {p['n']:,} ads by {p['employers']:,} employers.", [eid])
            elif side["pay_refused"]: cx.claim(f"Pay for {name} is not shown: {side['pay_refused']}.", [eid], "refusal")
        if o.data["shared_top_skills"]: cx.claim("Top skills both sides share: " + ", ".join(o.data["shared_top_skills"]) + ".", [eid], items=o.data["shared_top_skills"])
        s.setdefault("artifacts", {})["compare_rows"] = [{"side": n, "skill": r["skill"], "share": r["share_of_ads_read"]} for n, sd in o.data["sides"].items() for r in sd["skills"][:5]]
        return s
    wants = [k for k, p in (("overview", OVERQ), ("skills", SKILLQ), ("pay", PAYQ), ("employers", EMPQ)) if p.search(q)] or ["overview"]
    if REPORT.search(q): wants = ["overview", "skills", "pay", "employers"]
    where = (ctrs or [None])[:2]
    for ctry in where:
        label = ctry or "all countries"
        if "overview" in wants:
            eid, o = cx.use("get_market_overview", {"country": ctry})
            if o.ok and o.data["rows"]:
                r = o.data["rows"][0]
                if ctry: cx.claim(f"{r['country']}: {r['real_ads']:,} real job ads ({r['open_ads']:,} open, {r['not_known_closed_ads']:,} not known to be closed, {r['closed_ads']:,} closed) from {r['employers']:,} employers; {r['ads_with_pay']:,} state pay.", [eid])
                else: cx.claim("Countries with the most ads: " + "; ".join(f"{x['country']} ({x['real_ads']:,})" for x in o.data["rows"][:5]) + ".", [eid], items=[x["country"] for x in o.data["rows"][:5]])
            else: cx.claim(f"No ad counts for {label}: {o.insufficient or o.error}.", [eid], "refusal")
        if "skills" in wants:
            eid, o = cx.use("get_skill_demand", {"country": ctry, "job_field": s.get("field"), "limit": 10})
            if o.ok:
                top = o.data["rows"]; cx.claim(f"Most named skills ({label}{', ' + s['field'] if s.get('field') else ''}): " + "; ".join(f"{r['skill']} ({r['share_of_ads_read'] * 100:.1f}% of ads read)" for r in top[:8]) + f". Based on {o.evidence['sample_size']:,} ads read.", [eid], items=[r["skill"] for r in top[:8]])
                s.setdefault("artifacts", {})["skill_rows"] = [{"skill": r["skill"], "share_percent": round(r["share_of_ads_read"] * 100, 1)} for r in top[:8]]
            else: cx.claim(f"Skill demand for {label} is not shown: {o.insufficient or o.error}.", [eid], "refusal")
        if "pay" in wants:
            if not ctry: cx.claim("Pay needs a country; tell me which one.", [], "statement"); s["claims"].pop()
            else:
                eid, o = cx.use("get_salary_statistics", {"country": ctry, "job_field": s.get("field")})
                if o.ok:
                    p = o.data["rows"][0]; cx.claim(f"Median advertised pay ({ctry}{', ' + s['field'] if s.get('field') else ''}): {p['median']:,.0f} {p['currency']} a year (middle half {p['p25']:,.0f} to {p['p75']:,.0f}), from {p['n']:,} ads by {p['employers']:,} employers. This is advertised pay, not what people earn.", [eid])
                else: cx.claim(f"Pay for {ctry} is not shown: {o.insufficient or o.error}.", [eid], "refusal")
        if "employers" in wants:
            eid, o = cx.use("get_company_profile", {"employer": q.split(" at ")[-1][:60]}) if re.search(r"\bprofile of\b|\btell me about\b", q, re.I) else cx.use("execute_approved_analytics_query", {"sql": "SELECT employer, sum(ads)::bigint AS ads FROM marts.mart_employer_cube WHERE state IN ('open','unknown') AND country = '%s' GROUP BY 1 ORDER BY 2 DESC LIMIT 5" % (ctry or "").replace("'", "")}) if ctry else (None, A.ToolOutput(ok=False, tool="x", error="needs a country"))
            if o.ok and o.data.get("rows"):
                rows = o.data["rows"]; cx.claim(f"Employers with the most ads ({label}): " + "; ".join(f"{r['employer']} ({r['ads']:,})" for r in rows[:5]) + ". Sources list some employers more than others; this is not a ranking of real hiring.", [eid], items=[r["employer"] for r in rows[:5]])
            else: cx.claim("Employers need a country; tell me which one." if not ctry else f"No employers found: {o.error or o.insufficient}.", [eid] if eid else [], "refusal" if eid else "statement")
    if CHARTQ.search(q) and s.get("artifacts", {}).get("skill_rows"):
        eid, o = cx.use("create_chart_data", {"kind": "bar", "title": "Most named skills", "rows": s["artifacts"]["skill_rows"], "label": "skill", "value": "share_percent"})
        if o.ok: s["artifacts"]["chart"] = o.data
    return s


@safe("resume")
def resume(s: State) -> State:
    cx = Ctx(s, "resume"); eid, o = cx.use("analyze_resume", {"text": s["resume_text"]})
    if o.data.get("instruction_like_text_removed"): s["flags"].append("instruction_like_text_in_resume_removed")
    if not o.ok:
        s["status"] = "abstained"; cx.claim(f"I could not read skills from this resume text: {o.insufficient or o.error}.", [eid], "refusal"); return s
    sk = list(o.data["skills"]); s["skills"] = sk
    cx.claim(f"Skills read from your resume ({len(sk)}): " + ", ".join(sk) + ". Only the text you gave me was used; it is not stored.", [eid], items=sk)
    return s


@safe("recommend")
def recommend(s: State) -> State:
    cx = Ctx(s, "recommend"); q = _q(s)
    if not s.get("skills"):
        return s
    lv = LEVELQ.search(q); level = LEVELMAP.get(lv.group(1).lower().split("-")[0].split(" ")[0]) if lv else None
    eid, o = cx.use("recommend_jobs", {"skills": s["skills"], "country": s["country"], "level": level, "text": s["resume_text"][:3000], "limit": 8})
    if not o.ok:
        cx.claim(f"No recommendations: {o.insufficient or o.error}.", [eid], "refusal"); return s
    for j in o.data["jobs"]:
        cx.claim(f"{j['title']} at {j['employer']}, {j.get('place') or j.get('country')} (score {j['score']:.2f}; matches {', '.join(j['matched_required']) or 'no required skill'}; missing {', '.join(j['missing_required'][:4]) or 'none'}; posted {j['posted']}): {j['url']}",
                 [eid], "link", ad_key=j["ad_key"], url=j["url"])
    return s


@safe("skill_gap")
def skill_gap(s: State) -> State:
    cx = Ctx(s, "skill_gap")
    if not s.get("skills"): return s
    eid, o = cx.use("calculate_skill_gap", {"skills": s["skills"], "country": s.get("country"), "job_field": s.get("field"), "limit": 8})
    if not o.ok:
        cx.claim(f"Skill gap not shown: {o.insufficient or o.error}.", [eid], "refusal"); return s
    gap = o.data["gap"]
    cx.claim(f"Skills named in many {s.get('country') or ''} ads that your resume does not list: " + "; ".join(f"{g['skill']} ({g['share_of_ads'] * 100:.1f}% of ads read)" for g in gap) + ".", [eid], items=[g["skill"] for g in gap])
    if o.data["soft_skills_not_listed"]:
        cx.claim("Soft skills asked for but not listed: " + "; ".join(f"{g['skill']} ({g['share_of_ads'] * 100:.1f}%)" for g in o.data["soft_skills_not_listed"]) + ".", [eid], items=[g["skill"] for g in o.data["soft_skills_not_listed"]])
    eid2, r = cx.use("generate_learning_roadmap", {"gap": gap[:5]}) if gap else (None, A.ToolOutput(ok=False, tool="x"))
    if r.ok:
        for st in r.data["steps"]:
            cx.claim(f"Priority {st['order']}: {st['skill']} ({(st['share_of_ads'] or 0) * 100:.1f}% of ads read); often named with {', '.join(st['often_named_with']) or 'no frequent partner'}.", [eid2], items=[st["skill"], *st["often_named_with"]])
    return s


@safe("report")
def report(s: State) -> State:
    cx = Ctx(s, "report"); secs = [{"heading": "Evidence-based findings", "lines": [c["text"] for c in s["claims"] if c.get("kind") != "refusal"] or ["No findings passed so far."]}]
    eid, o = cx.use("generate_career_report", {"title": f"Job market report: {s.get('country') or 'all countries'}", "sections": secs})
    if o.ok: s.setdefault("artifacts", {})["report_markdown"] = o.data["markdown"]
    return s


@safe("knowledge")
def knowledge(s: State) -> State:
    cx = Ctx(s, "knowledge"); a = CP.ask(_q(s)); eid = _eid(s)
    s["evidence"][eid] = {"ok": not a.abstained, "tool": "copilot", "data": {"quotes": [e.detail.get("quote", "") for e in a.evidence], "answer": a.answer, "uris": [e.detail.get("uri") for e in a.evidence]}, "evidence": {"as_of": a.as_of}}
    s["trace"].append({"agent": "knowledge", "tool": "copilot.ask", "ok": not a.abstained, "evidence": eid, "seconds": a.seconds})
    if a.abstained: s["claims"].append({"text": a.answer, "evidence": [eid], "kind": "refusal", "agent": "knowledge"})
    else: s["claims"].append({"text": a.answer, "evidence": [eid], "kind": "quote", "agent": "knowledge"})
    return s


def approval(s: State) -> State:
    s = dict(s); s.setdefault("trace", []); s.setdefault("flags", []); s["done"] = [*s.get("done", []), "approval"]; s["step"] = s.get("step", 0) + 1
    m = re.search(r"\bad[_ #-]*(?:key)?[_ #:-]*(\d{1,12})\b", s["question"], re.I)
    if not m:
        s.update(status="needs_info", answer="I never apply, email or message anyone on your behalf without your approval. Tell me which ad (for example 'ad 14581') and I will ask you to confirm; even then no application integration exists, so I can only prepare the link for you to use.")
        s["plan"] = []; return s
    ad_key = int(m.group(1)); ad = A._ad_rows([ad_key]).get(ad_key)
    if not ad or ad["state"] == "closed":
        s.update(status="abstained", answer="That ad does not exist or is closed, so there is nothing to apply to."); s["plan"] = []; return s
    s["approval"] = {"action": "submit_application", "ad_key": ad_key, "title": ad["title"], "employer": ad["employer"], "url": ad["url"]}
    decision = interrupt({"action": "submit_application", "ad_key": ad_key, "title": ad["title"], "employer": ad["employer"], "message": "Approve this external action? Nothing is sent unless you approve."})
    cx = Ctx(s, "approval")
    if decision is True:
        eid, o = cx.use("submit_application", {"ad_key": ad_key}, approved=True)
        s["claims"].append({"text": f"You approved. {o.data.get('note')} Link: {ad['url']}", "evidence": [eid], "kind": "link", "ad_key": ad_key, "url": ad["url"], "agent": "approval"})
    else:
        s["status"] = "cancelled"; s["answer"] = "Cancelled. Nothing was done."; s["plan"] = []
    return s


def validation(s: State) -> State:
    s = dict(s); s.setdefault("flags", [])
    if s.get("step", 0) >= MAX_STEPS and "max_steps" not in s["flags"]: s["flags"].append("max_steps")
    kept, issues = validate(s.get("claims", []), s.get("evidence", {}))
    s["claims"], s["issues"] = kept, issues
    s["trace"] = [*s.get("trace", []), {"agent": "validation", "removed": sum(i["level"] == "removed" for i in issues), "warnings": sum(i["level"] == "warning" for i in issues)}]
    return s


def finish(s: State) -> State:
    s = dict(s)
    if s.get("status") not in ("abstained", "unsupported", "needs_info", "cancelled"):
        good = [c for c in s.get("claims", []) if c.get("kind") != "refusal"]
        if not s.get("claims"):
            s["status"] = "abstained"; s["answer"] = "I could not produce a supported answer, so I will not guess."
        elif not good:
            s["status"] = "abstained"; s["answer"] = "\n".join(c["text"] for c in s["claims"])
        else:
            s["status"] = "answered"; s["answer"] = "\n".join(("- " + c["text"] + (" (older than 90 days: check it is still open)" if c.get("stale") else "")) for c in s["claims"])
    s["limits"] = s.get("limits", [])[:4]
    if s.get("trace") is not None:
        TRACES.mkdir(parents=True, exist_ok=True)
        with open(TRACES / f"{s.get('run_id', 'run')}.jsonl", "w", encoding="utf-8") as f:
            for t in s["trace"]: f.write(json.dumps(t, default=str) + "\n")
    return s


def build():
    g = StateGraph(State)
    for name, fn in (("supervisor", supervisor), ("job_search", job_search), ("analytics", analytics), ("graph", graph_agent), ("resume", resume), ("recommend", recommend), ("skill_gap", skill_gap), ("report", report),
                     ("knowledge", knowledge), ("approval", approval), ("validation", validation), ("finish", finish)):
        g.add_node(name, fn)
    g.add_edge(START, "supervisor")
    dest = {k: k for k in ("job_search", "analytics", "graph", "resume", "recommend", "skill_gap", "report", "knowledge", "approval", "validation", "finish")}
    g.add_conditional_edges("supervisor", route, dest)
    for a in ("job_search", "analytics", "graph", "resume", "recommend", "skill_gap", "report", "knowledge", "approval"):
        g.add_conditional_edges(a, route, dest)
    g.add_edge("validation", "finish"); g.add_edge("finish", END)
    return g.compile(checkpointer=MemorySaver())


_GRAPH = None


def graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build()
    return _GRAPH


def _result(out: dict, run_id: str) -> dict:
    if "__interrupt__" in out:
        pend = out["__interrupt__"][0].value
        return {"run_id": run_id, "status": "waiting_for_approval", "pending_action": pend, "answer": "Waiting for your approval. Nothing has been done.", "trace": out.get("trace", [])}
    ev = out.get("evidence", {}); tr = out.get("trace", [])
    return {"run_id": run_id, "status": out.get("status"), "answer": out.get("answer"), "claims": out.get("claims", []), "flags": out.get("flags", []), "issues": out.get("issues", []), "limits": out.get("limits", []),
            "plan": out.get("plan", []), "agents_run": out.get("done", []), "steps": out.get("step", 0), "tool_calls": out.get("tool_calls", 0), "artifacts": out.get("artifacts", {}), "evidence": ev, "trace": tr,
            "usage": {"language_model_tokens": 0, "cost_usd": 0.0}, "seconds": round(time.time() - out["started"], 2) if out.get("started") else None}


def run(question: str, resume_text: str | None = None, run_id: str | None = None) -> dict:
    run_id = run_id or uuid.uuid4().hex[:12]; cfg = {"configurable": {"thread_id": run_id}, "recursion_limit": 60}
    try:
        out = graph().invoke({"run_id": run_id, "question": question, "resume_text": resume_text, "started": time.time(), "done": [], "tool_calls": 0, "step": 0, "evidence": {}, "claims": [], "trace": [], "flags": [], "limits": []}, cfg)
        return _result(out, run_id)
    except Exception as e:   # noqa: BLE001 - the last fallback: never a made-up answer
        return {"run_id": run_id, "status": "error", "answer": "Something failed and I will not guess an answer.", "error": f"{type(e).__name__}: {str(e)[:120]}", "usage": {"language_model_tokens": 0, "cost_usd": 0.0}}


def decide(run_id: str, approve: bool) -> dict:
    cfg = {"configurable": {"thread_id": run_id}, "recursion_limit": 60}
    try:
        return _result(graph().invoke(Command(resume=bool(approve)), cfg), run_id)
    except Exception as e:   # noqa: BLE001
        return {"run_id": run_id, "status": "error", "answer": "That run cannot be resumed.", "error": f"{type(e).__name__}: {str(e)[:120]}"}


def stream(question: str, resume_text: str | None = None, run_id: str | None = None):
    """Yields events while the graph runs: {"event": "plan"|"step"|"final", ...}. Each step event is one agent finishing, so the page can show progress and partial results."""
    run_id = run_id or uuid.uuid4().hex[:12]; cfg = {"configurable": {"thread_id": run_id}, "recursion_limit": 60}
    init = {"run_id": run_id, "question": question, "resume_text": resume_text, "started": time.time(), "done": [], "tool_calls": 0, "step": 0, "evidence": {}, "claims": [], "trace": [], "flags": [], "limits": []}
    try:
        for upd in graph().stream(init, cfg, stream_mode="updates"):
            for node, val in upd.items():
                if node == "__interrupt__":
                    yield {"event": "approval", "run_id": run_id, "pending_action": val[0].value}
                elif node == "supervisor":
                    yield {"event": "plan", "run_id": run_id, "plan": (val or {}).get("plan", []), "flags": (val or {}).get("flags", [])}
                elif node not in ("validation", "finish") and val:
                    yield {"event": "step", "agent": node, "claims_so_far": len(val.get("claims", [])), "tool_calls": val.get("tool_calls", 0), "trace": (val.get("trace") or [])[-3:]}
        st = graph().get_state(cfg)
        if st.next:   # waiting for a human decision
            return
        yield {"event": "final", **_result(st.values, run_id)}
    except Exception as e:   # noqa: BLE001
        yield {"event": "error", "message": "Something failed and I will not guess an answer.", "error": type(e).__name__}
