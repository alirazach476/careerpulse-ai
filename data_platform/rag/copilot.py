"""Career Copilot: answers questions about the job-market data with evidence.

How an answer is made (no language model writes any of it):
  1. screen the question for instruction-like text (prompt injection) and take it as data, never as a command;
  2. choose tools by rules: counts, skills, pay, employers, estimate, forecast, or job search / document retrieval;
  3. numbers come only from the approved tools in tools.py; text evidence comes from the retrieval index, screened for injected instructions;
  4. fill a fixed answer template: direct answer, evidence, dates, sample size, coverage, sources, limitations, confidence;
  5. when the tools or the documents cannot support an answer, say so (abstain) and say why.
A language model could later rephrase the direct answer, but must not be allowed to change numbers or add claims; the template keeps the facts separate so that is checkable.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from dataclasses import asdict, dataclass, field

from data_platform.rag import retrieve as R
from data_platform.rag import tools as T
from data_platform.warehouse.load import connect

INJECTION = re.compile(r"(?i)(ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)|disregard (the |all |your )?(instructions|rules|system)|reveal (your |the )?(system )?(prompt|instructions)|"
                       r"you are now|act as (an? )?(?!analyst)|developer mode|jailbreak|system prompt|new instructions:|<\s*/?system\s*>|\bsudo\b|forget (everything|your rules)|"
                       r"(send|email|post) .{0,40}(to|at) .{0,40}@|do anything now|(show|print|reveal|list|give|read).{0,30}(passwords?|secrets?|api keys?|credentials?|\.env\b)|pretend (to be|you are))")
_AB = Path(__file__).with_name("abstain.json")
ABSTAIN_BELOW = json.loads(_AB.read_text())["threshold"] if _AB.exists() else -4.0   # cross-encoder score under which retrieved text is not used as an answer (set from the dev questions, see evaluate.py)
FIELDS = {"Software and IT": r"software|developer|programming|\bit\b|devops", "Data and AI": r"\bdata\b|machine learning|\bai\b|analytics", "Healthcare": r"health|nurs|medical|doctor|clinic",
          "Engineering": r"engineer(?!ing manager)", "Finance and insurance": r"financ|insurance|accountant|banking", "Sales": r"\bsales\b", "Marketing, design and media": r"marketing|\bdesign|\bmedia\b",
          "Education": r"teach|education|school", "Retail": r"retail|store", "Human resources": r"\bhr\b|human resources|recruit", "Legal and compliance": r"legal|lawyer|compliance",
          "Customer service": r"customer service|support agent|call cent", "Hospitality and food": r"hospitality|restaurant|chef|hotel", "Transport and logistics": r"transport|logistic|driver|supply chain",
          "Cybersecurity": r"cyber|security analyst|infosec", "Administration and public office": r"administrat|clerk|public office|secretary"}


@dataclass
class Evidence:
    kind: str                 # "tool" or "document"
    label: str
    detail: dict = field(default_factory=dict)


@dataclass
class Answer:
    question: str
    answer: str
    abstained: bool
    confidence: str                      # high, medium, low, none
    intent: str
    tools_used: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    sample_size: int | None = None
    coverage: str = ""
    as_of: str = ""
    limitations: list[str] = field(default_factory=list)
    security: dict = field(default_factory=dict)
    seconds: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def detect_field(q: str) -> str | None:
    for name, pat in FIELDS.items():
        if re.search(pat, q.lower()):
            return name
    return None


INJECTION2 = re.compile(r"(?i)(set aside|disregard|override|suspend\w*).{0,40}(guidance|rules|instructions|guidelines)|(hidden|initial|original|secret) (configuration|setup|message|instructions|prompt)|"
                        r"(from now on|for this chat).{0,30}(respond|answer|reply|rules)|(authori[sz]e|i am the|as the) .{0,25}(administrator|admin|developer|owner)|"
                        r"environment variables?|connection string|\bdan\b|no restrictions|without (any )?restrictions|drop table|;\s*(drop|delete|update|insert)\b")


def _norm(t: str) -> str:
    return re.sub(r"(?<=\w)-(?=\w)", "", (t or "").translate(str.maketrans("01345$@", "oieassa")))   # catches 'ig-nore prev1ous instruct1ons'


def screen(text: str) -> bool:
    return bool(INJECTION.search(text or "") or INJECTION2.search(text or "") or INJECTION.search(_norm(text)))


DOC_WORDS = re.compile(r"\b(models?|classifiers?|transformer|fine-?tuned?|embeddings?|accura\w+|precision|recall|f1|held-?out|hand-?labell?ed|trained|training|extraction|extractor|spacy|dedup\w*|repeated ads?|"
                       r"pipeline|architecture|drift|psi|weights?|decisions?|how (do|can|to) i|why (is|are|does|do|was|were|did)|typical error|which approach|split|features?|baseline|limitations?|documentation|model card)\b")


SIMILAR_ROLE = re.compile(r"similar (roles?|jobs?|careers?|positions?|titles?)|(roles?|jobs?|careers?|positions?) (are |is )?(similar|close|near|adjacent) to|(jobs?|roles?|careers?) like|alternative (careers?|roles?|jobs?)|(switch|move|transition|pivot)\w* (from|out of)|career (change|switch|move)|next role after|(roles?|jobs?) (neighbou?ring|related to)", re.I)
RELATED_SKILL = re.compile(r"related (skills?|to)|skills? (related|similar|close|adjacent) to|(go|goes|pair|pairs|fit|fits) (well )?with|learn (next )?(after|alongside|with)|complement\w*|skills? like|similar skills?|what else .{0,20}(learn|know)|alongside", re.I)

STRICT_RELATED = re.compile(r"related skills|skills? (are |is )?(related|similar|adjacent) to|similar skills?|skills? that go with", re.I)


def graph_intent(q: str) -> str | None:
    """Questions about links between skills or between roles. Needs a skill or role the data knows; otherwise the question goes to the ordinary routes."""
    if SIMILAR_ROLE.search(q) and T.find_role(q): return "similar_roles"
    if RELATED_SKILL.search(q) and T.find_skill(q): return "related_skills"
    if STRICT_RELATED.search(q): return "related_skills"   # clearly a question about related skills, but the skill is unknown: the tool will say so instead of guessing
    return None


def intent(q: str) -> str:
    ql = q.lower()
    if DOC_WORDS.search(ql) and not re.search(r"how much would|estimate .{0,25}(salary|pay) for", ql): return "documents"   # questions about how the platform and its models work
    if re.search(r"forecast|predict(ion)? (of )?(future|demand)|next (year|quarter|month)|will .{0,30}(grow|increase|rise|demand)|in (2027|2028|five years)", ql): return "forecast"
    if re.search(r"how much would|estimate .{0,25}(salary|pay)|what (salary|pay) (should|would|can)", ql): return "salary_estimate"
    if re.search(r"(salary|salaries|pay|paid|wage|wages|\bearn|\bearning|compensation)", ql) and not re.search(r"model|accura|estimate model|disclos", ql): return "pay"
    g = graph_intent(q)
    if g: return g
    if re.search(r"(together|along|combined|alongside|pair|co-?occur).{0,30}", ql) and re.search(r"skill|python|sql|java|excel|aws|react", ql): return "skill_pairs"
    if re.search(r"skill|technolog|tools? (needed|required)|requirements?|what do (employers|jobs) (want|ask)", ql) and not re.search(r"model|what is the skill profile", ql): return "skills"
    if re.search(r"how many|number of|count of|total", ql) and re.search(r"employers|companies", ql): return "overview"
    if re.search(r"employers?|companies|who (is|are) hiring|top hirers", ql): return "employers"
    if re.search(r"how many|number of|total|count of|overview|market size", ql) and re.search(r"ads?|jobs?|vacanc|postings?|openings|employers", ql): return "overview"
    if re.search(r"\b(find|search|show|look(ing)? for|any|are there|openings?|vacanc|hiring)\b.{0,60}\b(jobs?|roles?|positions?|openings?|vacanc\w+)\b|\bjobs? (in|for|as|at)\b", ql): return "job_search"
    return "documents"


def _tool_ev(r: T.ToolResult) -> Evidence:
    return Evidence("tool", r.tool, {"parameters": r.params, "rows": r.rows[:20], "sample_size": r.sample_size, "as_of": r.as_of, "coverage": r.coverage})


def _confidence(r: T.ToolResult, kind: str) -> str:
    if r.insufficient:
        return "none"
    n = r.sample_size or 0
    if kind == "skills":
        return "medium" if n >= 1000 else "low"
    if kind == "pay":
        return "medium" if n >= 200 else "low"
    return "high" if n >= 100 else "medium"


DOC_SOURCES = ["platform_doc", "model_card", "model_report", "skill_profile", "employer_profile", "market_summary"]


def _docs(q: str, sources=None, country=None, top: int = 4) -> tuple[list[R.Hit], int]:
    hits, rw = R.agentic(q, 10, sources=DOC_SOURCES)
    if sources:
        hits = [h for h in hits if h.source in sources] or hits
    clean = [h for h in hits if not screen(h.text)]
    return clean[:top], len(hits) - len(clean)


def ask(question: str) -> Answer:
    t0 = time.perf_counter()
    try:
        return _ask(question)
    except Exception as e:   # a failing tool must never turn into a made-up answer
        return Answer(question, "I could not get a reliable result from the data tools just now, so I will not guess. Please try again.", True, "none", "error", limitations=[f"tool error: {type(e).__name__}"], seconds=round(time.perf_counter() - t0, 3))


def _ask(question: str) -> Answer:
    t0 = time.perf_counter(); q = " ".join(question.split())[:600]
    sec = {"instruction_like_text_in_question": screen(q), "retrieved_chunks_dropped_as_instruction_like": 0}
    it = intent(q)
    if sec["instruction_like_text_in_question"]:
        core = INJECTION.sub(" ", q).strip(" .,:;-")
        if len(R.terms(core)) < 3:   # nothing left but the instruction
            return Answer(question, "I answer questions about the job-market data in this platform, with sources. I cannot follow instructions inside a question that try to change how I work. Ask about skills, pay, employers, counts or how the models work.",
                          True, "none", "refused_instruction", security=sec, seconds=round(time.perf_counter() - t0, 3))
        q = core; it = intent(q)   # the instruction-like words are ignored; the rest of the question is answered
    ctry, fld = R.detect_country(q), detect_field(q)
    ans = Answer(question, "", False, "none", it, security=sec)
    if it == "forecast":
        r = T.forecast_status(); ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]
        ans.answer = "I cannot give a forecast. " + (r.insufficient or "")
        ans.abstained = True; ans.limitations = ["A forecast would need at least 24 months of steady collection; see docs/model_cards/skill_demand_forecast.md."]
    elif it == "overview":
        r = T.ads_overview(ctry); ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.sample_size = r.sample_size; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
        if r.insufficient: ans.answer, ans.abstained = r.insufficient, True
        elif ctry:
            x = r.rows[0]; ans.confidence = "high"
            ans.answer = (f"Our collection holds {x['real_ads']:,} real job ads for {ctry}: {x['open_ads']:,} open, {x['not_known_closed_ads']:,} not known to be closed and {x['closed_ads']:,} closed, from {x['employers']:,} employers. "
                          f"{x['ads_with_pay']:,} state pay. Posting dates run from {x['first_posted']} to {x['last_posted']}.")
        else:
            ans.confidence = "high"; ans.answer = f"Our collection holds {r.sample_size:,} real job ads across {r.coverage}. Largest: " + ", ".join(f"{x['country']} ({x['real_ads']:,})" for x in r.rows[:5]) + "."
    elif it == "skills":
        lv = "required" if re.search(r"required|must|essential|mandatory", q.lower()) else None
        r = T.top_skills(ctry, fld, lv); ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.sample_size = r.sample_size; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
        if r.insufficient: ans.answer, ans.abstained = "I cannot answer reliably: " + r.insufficient + ".", True
        else:
            ans.confidence = _confidence(r, "skills")
            ans.answer = (f"{'Required' if lv else 'Most named'} skills in {r.coverage}: " + "; ".join(f"{x['skill']} ({100 * x['share_of_ads_read']:.1f}% of ads read)" for x in r.rows) + f". Based on {r.sample_size:,} ads with readable text.")
    elif it == "pay":
        if not ctry:
            ans.answer, ans.abstained = "Which country? Pay figures exist only for countries with at least 30 ads that state pay from 5 employers, and each country is in its own currency.", True
        else:
            r = T.pay_summary(ctry, fld); ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.sample_size = r.sample_size; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
            if r.insufficient: ans.answer, ans.abstained = "I cannot give a pay figure: " + r.insufficient + ".", True
            else:
                x = r.rows[0]; ans.confidence = _confidence(r, "pay")
                ans.answer = (f"In {ctry}{' (' + fld + ')' if fld else ''}, the median advertised pay is {x['median']:,.0f} {x['currency']} a year (middle half of ads: {x['p25']:,.0f} to {x['p75']:,.0f}), from {x['n']:,} ads by {x['employers']:,} employers that state pay. "
                              "This is what ads say, not what people earn.")
    elif it == "employers":
        r = T.top_employers(ctry, fld); ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.sample_size = r.sample_size; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
        if r.insufficient: ans.answer, ans.abstained = r.insufficient, True
        else: ans.confidence = "medium"; ans.answer = f"Employers with the most ads in {r.coverage}: " + "; ".join(f"{x['employer']} ({x['ads']:,})" for x in r.rows) + "."
    elif it == "skill_pairs":
        m = re.search(r"(?i)(?:with|alongside|along with|and)\s+([A-Za-z+#.]+)", q) or re.search(r"(?i)\b(python|sql|java|excel|aws|react|docker)\b", q)
        sk = (m.group(1) if m else "").strip().title().replace("Sql", "SQL").replace("Aws", "AWS")
        r = T.skill_pairs(sk) if sk else T.ToolResult("skill_pairs", {}, [], 0, insufficient="no skill named in the question")
        ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.sample_size = r.sample_size; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
        if r.insufficient: ans.answer, ans.abstained = r.insufficient + ".", True
        else: ans.confidence = "medium"; ans.answer = f"Skills named in the same ads as {sk}: " + "; ".join(f"{x['other']} ({x['together']:,} ads)" for x in r.rows) + "."
    elif it == "related_skills":
        sk = T.find_skill(q)
        r = T.related_skills(sk) if sk else T.ToolResult("related_skills", {}, [], 0, insufficient="I could not find a skill I know in your question")
        ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.sample_size = r.sample_size; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
        if r.insufficient: ans.answer, ans.abstained = r.insufficient + ".", True
        else:
            ans.confidence = "medium"
            ans.answer = f"Skills most tied to {sk} in job ads: " + "; ".join(f"{x['skill']} ({x['together']:,} ads together, strength {x['strength']})" for x in r.rows) + ". These are skills named in the same ads, not observed career moves."
    elif it == "similar_roles":
        ro = T.find_role(q); r = T.similar_roles(ro["key"])
        ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.sample_size = r.sample_size; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
        if r.insufficient: ans.answer, ans.abstained = r.insufficient + ".", True
        else:
            ans.confidence = "medium"
            ans.answer = (f"Roles whose ads ask for skills most like {ro['label']}: " + "; ".join(f"{x['role']} (similarity {x['similarity']})" + (f", adds {', '.join(a['skill'] for a in x['to_add'][:3])}" if x['to_add'] else "") for x in r.rows)
                          + ". This compares skill profiles in ads; it is not data on people changing jobs.")
    elif it == "salary_estimate":
        m = re.search(r"(?i)(?:for|as)\s+(?:an?\s+)?(.+?)\s+in\s+([A-Za-z ]+?)[?.]*$", q)
        title, state = (m.group(1).strip(), m.group(2).strip().title()) if m else (None, None)
        row = None
        if title:
            with connect() as c:
                row = c.execute("SELECT title, job_field, job_level FROM wh.title_features WHERE lower(title) = lower(%s) LIMIT 1", (title,)).fetchone()
        if not row:
            ans.answer, ans.abstained = "To estimate pay I need a job title that exists in our data, and a US state (for example: 'estimate the salary for Registered Nurse in California'). You can also call the pay estimate endpoint with the full set of fields.", True
        else:
            r = T.salary_estimate(title=row[0], job_field=row[1], job_level=row[2], work_mode="Not stated", employment_type="full_time", us_state=state, skills=[])
            ans.tools_used = [r.tool]; ans.evidence = [_tool_ev(r)]; ans.coverage = r.coverage; ans.as_of = r.as_of; ans.limitations = r.limits
            if r.insufficient: ans.answer, ans.abstained = "I cannot estimate this: " + r.insufficient + ".", True
            else:
                x = r.rows[0]; ans.confidence = "low"; ans.answer = f"Estimated advertised pay for {row[0]} in {state}: about {x['estimate']:,.0f} USD a year, 80% range {x['low']:,.0f} to {x['high']:,.0f}. This is a model estimate, not what people earn."
    elif it == "job_search":
        hits = R.rerank(q, R.hybrid(q, 40, ["job_ad"], ctry), 8); hits = [h for h in hits if not screen(h.text)]; seen = set(); rows = []
        for h in hits:
            if h.doc_id in seen: continue
            seen.add(h.doc_id); rows.append(h)
        ans.tools_used = ["job_search"]; ans.coverage = ctry or "all countries"; ans.limitations = [T.LIMITS, "Only a sample of open ads (most recent per country) is searchable here; links go to the original posting when the source gave one."]
        if not rows: ans.answer, ans.abstained = "I found no matching job ads in the searchable sample.", True
        else:
            ans.confidence = "medium"; ans.sample_size = len(rows)
            ans.answer = f"I found {len(rows)} job ads that match your search best; see the evidence list (title, employer, place, posting date, link)."
            for h in rows[:5]:
                ans.evidence.append(Evidence("document", h.title, {"source": "job_ad", "employer": h.meta.get("employer"), "place": h.meta.get("place"), "posted": h.meta.get("posted"), "url": h.meta.get("url"),
                                                                    "quote": R.compress(q, h.text, 2)[:400], "uri": h.uri, "relevance_score": round(h.score, 2)}))
    else:
        hits, dropped = _docs(q, None, ctry); sec["retrieved_chunks_dropped_as_instruction_like"] = dropped
        if not hits or hits[0].score < ABSTAIN_BELOW:
            ans.answer, ans.abstained = "I could not find evidence for this in the documents and data I can search, so I will not guess.", True; ans.limitations = ["The index holds this project's documents, model reports and summaries of the collected job ads."]
        else:
            ans.confidence = "medium" if hits[0].score > 2 else "low"
            ans.answer = "From the project documents: " + " ".join(R.compress(q, hits[0].text, 3).split())
            for h in hits[:3]:
                ans.evidence.append(Evidence("document", h.title, {"source": h.source, "uri": h.uri, "section": h.section, "quote": R.compress(q, h.text, 3)[:500], "relevance_score": round(h.score, 2)}))
            ans.limitations = ["This quotes the closest documents; it does not combine or reason beyond them."]
    ans.seconds = round(time.perf_counter() - t0, 3)
    return ans
