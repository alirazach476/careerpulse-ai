"""Analytics tools for the Career Copilot. Every number the Copilot states comes from one of these functions, never from a language model.

- Each tool runs a fixed, parameterised, read-only query on the report tables (schema marts) and returns rows plus how it was made:
  tool name, parameters, sample size, as-of date and the limits that apply.
- validate_sql() is the guard for any free-form SQL: one SELECT only, only the marts schema, no system tables or functions, a row limit is forced,
  and it runs in a read-only transaction with a 5 second timeout.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import psycopg
import sqlglot
from sqlglot import exp

from data_platform.ml import serve
from data_platform.warehouse.load import connect

ALLOWED_SCHEMAS = {"marts"}
MAX_ROWS = 200
STATUS = {"current": ["open", "unknown"], "all": ["open", "unknown", "closed"]}
LIMITS = "Counts describe the ads in our collection from the sources we may use; they are not the whole job market."


class SQLRejected(ValueError):
    pass


def validate_sql(sql: str) -> str:
    """Returns the SQL to run (with a row limit) or raises SQLRejected with the reason."""
    try:
        trees = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.ParseError as e:
        raise SQLRejected(f"cannot parse: {str(e)[:80]}") from e
    if len(trees) != 1 or trees[0] is None:
        raise SQLRejected("exactly one statement is allowed")
    t = trees[0]
    if not isinstance(t, (exp.Select, exp.Union, exp.With)) and not t.find(exp.Select):
        raise SQLRejected("only SELECT is allowed")
    if any(t.find(n) for n in (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command, exp.Into, exp.Set)):
        raise SQLRejected("statement type not allowed")
    ctes = {c.alias_or_name.lower() for c in t.find_all(exp.CTE)}
    for tb in t.find_all(exp.Table):
        if tb.name.lower() in ctes and not tb.db:
            continue
        if (tb.db or "").lower() not in ALLOWED_SCHEMAS:
            raise SQLRejected(f"table '{tb.sql()}' is outside the allowed schemas {sorted(ALLOWED_SCHEMAS)}")
    for f in t.find_all(exp.Func):
        n = (f.name or "").lower()
        if re.match(r"(pg_|lo_|dblink|copy|current_setting|set_config)", n):
            raise SQLRejected(f"function '{n}' is not allowed")
    if re.search(r"(?i)\bpg_\w+|information_schema", sql):
        raise SQLRejected("system tables are not allowed")
    lim = t.args.get("limit")
    if lim is None:
        t = t.limit(MAX_ROWS)
    else:
        try:
            if int(lim.expression.name) > MAX_ROWS:
                t = t.limit(MAX_ROWS)
        except (ValueError, AttributeError):
            t = t.limit(MAX_ROWS)
    return t.sql(dialect="postgres")


def run_sql(sql: str, params: dict | None = None) -> list[dict]:
    q = validate_sql(sql)
    with connect() as c:
        c.execute("SET TRANSACTION READ ONLY"); c.execute("SET LOCAL statement_timeout = 5000")
        cur = c.execute(q, params or {}); cols = [d.name for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@dataclass
class ToolResult:
    tool: str
    params: dict
    rows: list[dict]
    sample_size: int | None = None
    as_of: str = field(default_factory=lambda: str(date.today()))
    coverage: str = ""
    limits: list[str] = field(default_factory=lambda: [LIMITS])
    insufficient: str | None = None   # reason, when the tool refuses to give a number


def _q(sql: str, a: dict | None = None) -> list[dict]:
    for ms in (8000, 30000):   # one retry with a longer limit: a slow moment on a busy laptop should not turn into a wrong answer
        try:
            with connect() as c:
                c.execute("SET TRANSACTION READ ONLY"); c.execute(f"SET LOCAL statement_timeout = {ms}")
                cur = c.execute(sql, a or {}); cols = [d.name for d in cur.description]
                return [dict(zip(cols, r)) for r in cur.fetchall()]
        except psycopg.errors.QueryCanceled:
            if ms == 30000:
                raise
    return []


def ads_overview(country: str | None = None) -> ToolResult:
    rows = _q("""SELECT country, real_ads, open_ads, not_known_closed_ads, closed_ads, employers, ads_with_pay, first_posted::text, last_posted::text
                 FROM marts.mart_ads_by_country WHERE (%(c)s::text IS NULL OR country = %(c)s) ORDER BY real_ads DESC LIMIT 60""", {"c": country})
    if country and not rows:
        return ToolResult("ads_overview", {"country": country}, [], None, insufficient=f"no ads for '{country}' in the collection")
    tot = sum(r["real_ads"] for r in rows)
    return ToolResult("ads_overview", {"country": country}, rows if country else rows[:10], tot, coverage=country or f"{len(rows)} countries")


def top_skills(country: str | None = None, field_: str | None = None, level: str | None = None, limit: int = 10) -> ToolResult:
    p = {"c": country, "f": field_, "l": level, "n": min(limit, 25)}
    base = _q("""SELECT coalesce(sum(ads_read), 0)::bigint AS read, coalesce(sum(ads_with_skill), 0)::bigint AS named FROM marts.mart_text_skill_base
                 WHERE state = ANY(%(s)s) AND (%(c)s::text IS NULL OR country = %(c)s) AND (%(f)s::text IS NULL OR job_field = %(f)s)""", p | {"s": STATUS["current"]})[0]
    if base["read"] < 100:
        return ToolResult("top_skills", p, [], int(base["read"]), insufficient=f"only {base['read']} ads with readable text for this selection (at least 100 needed)")
    rows = _q("""SELECT skill, category, sum(ads)::bigint AS ads FROM marts.mart_text_skill_cube
                 WHERE state = ANY(%(s)s) AND NOT often_boilerplate AND (%(c)s::text IS NULL OR country = %(c)s) AND (%(f)s::text IS NULL OR job_field = %(f)s) AND (%(l)s::text IS NULL OR level = %(l)s)
                 GROUP BY 1, 2 ORDER BY 3 DESC LIMIT %(n)s""", p | {"s": STATUS["current"]})
    for r in rows:
        r["share_of_ads_read"] = round(r["ads"] / base["read"], 4)
    return ToolResult("top_skills", p, rows, int(base["read"]), coverage=(country or "all countries") + ", " + (field_ or "all job fields") + ", ads not known to be closed",
                      limits=[LIMITS, "Skills are read from English ad text with a rule-based reader (about 6 in 10 found skills are right); ads in other languages give few skills."])


def pay_summary(country: str, field_: str | None = None, currency: str | None = None) -> ToolResult:
    p = {"c": country, "f": field_, "cur": currency}
    cur = currency or (_q("SELECT currency FROM marts.mart_pay_ads WHERE is_plausible AND country = %(c)s GROUP BY 1 ORDER BY count(*) DESC LIMIT 1", p) or [{"currency": None}])[0]["currency"]
    if cur is None:
        return ToolResult("pay_summary", p, [], 0, insufficient=f"no ads with stated pay for '{country}'")
    p["cur"] = cur
    r = _q("""SELECT count(*)::int AS n, count(DISTINCT employer_key)::int AS employers, percentile_cont(0.25) WITHIN GROUP (ORDER BY yearly)::float8 AS p25,
              percentile_cont(0.5) WITHIN GROUP (ORDER BY yearly)::float8 AS median, percentile_cont(0.75) WITHIN GROUP (ORDER BY yearly)::float8 AS p75
              FROM marts.mart_pay_ads WHERE is_plausible AND country = %(c)s AND currency = %(cur)s AND (%(f)s::text IS NULL OR job_field = %(f)s)""", p)[0]
    lim = [LIMITS, "Only ads that state pay are counted (about 3% of US ads); pay is advertised pay, hourly and monthly pay made yearly with fixed factors; no currency conversion."]
    if r["n"] < 30 or r["employers"] < 5:
        return ToolResult("pay_summary", p, [r], r["n"], limits=lim, insufficient=f"only {r['n']} ads with pay from {r['employers']} employers (need 30 ads from 5 employers)")
    return ToolResult("pay_summary", p, [r | {"currency": cur}], r["n"], coverage=f"{country}, {field_ or 'all job fields'}, {cur} per year", limits=lim)


def top_employers(country: str | None = None, field_: str | None = None, limit: int = 10) -> ToolResult:
    p = {"c": country, "f": field_, "n": min(limit, 25)}
    rows = _q("""SELECT employer, sum(ads)::bigint AS ads FROM marts.mart_employer_cube WHERE state = ANY(%(s)s) AND (%(c)s::text IS NULL OR country = %(c)s) AND (%(f)s::text IS NULL OR job_field = %(f)s)
                 GROUP BY 1 ORDER BY 2 DESC LIMIT %(n)s""", p | {"s": STATUS["current"]})
    if not rows:
        return ToolResult("top_employers", p, [], 0, insufficient="no employers for this selection")
    return ToolResult("top_employers", p, rows, sum(r["ads"] for r in rows), coverage=f"{country or 'all countries'}, ads not known to be closed",
                      limits=[LIMITS, "Employers with many ads are those our sources list most; this is not a ranking of who hires most in reality."])


def skill_pairs(skill: str, limit: int = 8) -> ToolResult:
    rows = _q("""SELECT CASE WHEN skill_a = %(s)s THEN skill_b ELSE skill_a END AS other, sum(together)::bigint AS together FROM marts.mart_text_skill_pairs
                 WHERE %(s)s IN (skill_a, skill_b) GROUP BY 1 ORDER BY 2 DESC LIMIT %(n)s""", {"s": skill, "n": limit})
    return ToolResult("skill_pairs", {"skill": skill}, rows, sum(r["together"] for r in rows) if rows else 0, coverage="all countries, closed ads included",
                      insufficient=None if rows else f"no pair counts for '{skill}' (needs at least 100 ads with both skills)")


def salary_estimate(**req: Any) -> ToolResult:
    with connect() as c:
        out = serve.estimate_salary(req, c)
    return ToolResult("salary_estimate", {k: v for k, v in req.items() if k != "skills"} | {"skills": req.get("skills", [])}, [out] if out.get("estimate") else [], None,
                      coverage="United States, advertised pay in USD per year", limits=["An estimate from a model, not a market statistic; typical miss about 27,500 USD; about 80% of ads fall inside the range."],
                      insufficient=out.get("reason"))


def forecast_status() -> ToolResult:
    fc = serve.report("forecast_eval") or {}
    return ToolResult("forecast_status", {}, [], None, insufficient="; ".join(fc.get("reasons_not_publishable", ["the forecast check has not been run"])) if not fc.get("publishable") else None)


GRAPH_NOTE = "Links come from skills named in the same ads and from roles whose ads ask for alike skills. They are not observed career moves: no data on people changing jobs is held."


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", t.lower()).strip()


def find_skill(text: str) -> str | None:
    """The longest skill name or alias found in the text at word boundaries (taxonomy dictionary). Names that are also ordinary words (Go, R, C) need exact capitals."""
    from data_platform.nlp.taxonomy import SKILLS
    low = " " + _norm(text) + " "; raw = " " + re.sub(r"[^A-Za-z0-9+#.]+", " ", text).strip() + " "; best = None
    for sk in SKILLS:
        terms = ([sk.name] if sk.name_matches else []) + list(sk.aliases)
        for a in terms:
            k = _norm(a)
            if not k: continue
            hit = (f" {a} " in raw) if (sk.case_sensitive or sk.needs_context) else (f" {k} " in low)
            if hit and (best is None or len(k) > best[0]):
                best = (len(k), sk.name)
    return best[1] if best else None


def find_role(text: str) -> dict | None:
    """The role (with a similarity list) whose label is found in the text; the longest label wins."""
    t = " " + _norm(text) + " "; best = None
    for r in _q("SELECT p.name AS key, p.label FROM wh.career_path p WHERE p.kind = 'role' AND EXISTS (SELECT 1 FROM wh.role_neighbor n WHERE n.role_key = p.name)"):
        k = _norm(r["label"])
        if len(k) >= 4 and (f" {k} " in t or f" {k}s " in t) and (best is None or len(k) > len(best[0])):
            best = (k, r)
    return best[1] if best else None


def related_skills(skill: str, limit: int = 8) -> ToolResult:
    p = {"skill": skill, "n": min(limit, 20)}
    me = _q("SELECT skill_id, name FROM nlp.skill WHERE name = %(s)s", {"s": skill})
    if not me:
        return ToolResult("related_skills", p, [], 0, insufficient=f"'{skill}' is not one of the {_q('SELECT count(*) AS n FROM nlp.skill')[0]['n']} skills the reader knows")
    rows = _q("""SELECT k.name AS skill, k.category, e.together::bigint AS together, round(e.lift::numeric, 1)::float8 AS lift, round(e.npmi::numeric, 2)::float8 AS strength
                 FROM wh.skill_edge e JOIN nlp.skill k ON k.skill_id = CASE WHEN e.skill_a = %(i)s THEN e.skill_b ELSE e.skill_a END
                 WHERE %(i)s IN (e.skill_a, e.skill_b) ORDER BY e.npmi DESC LIMIT %(n)s""", {"i": me[0]["skill_id"], "n": p["n"]})
    if not rows:
        return ToolResult("related_skills", p, [], 0, insufficient=f"'{skill}' has no skill that shares ads with it often enough to count (at least 100 ads together)")
    return ToolResult("related_skills", p, rows, sum(r["together"] for r in rows), coverage="all countries, ads with readable text",
                      limits=[LIMITS, GRAPH_NOTE, "Strength is normalised pointwise mutual information: 0 is no link, 1 is always together."])


def similar_roles(role: str, limit: int = 5) -> ToolResult:
    p = {"role": role, "n": min(limit, 12)}
    me = _q("SELECT name, label, ads_with_skills FROM wh.career_path WHERE kind = 'role' AND name = %(k)s", {"k": role})
    if not me:
        return ToolResult("similar_roles", p, [], 0, insufficient="that role is not one of the roles with enough ads to compare (300 or more ads, 30 naming skills)")
    rows = _q("""SELECT p.label AS role, p.ads_with_skills AS ads, round(x.cosine::numeric, 2)::float8 AS similarity, x.neighbor_key AS key FROM wh.role_neighbor x
                 JOIN wh.career_path p ON p.kind = 'role' AND p.name = x.neighbor_key WHERE x.role_key = %(k)s ORDER BY x.cosine DESC LIMIT %(n)s""", {"k": role, "n": p["n"]})
    mine = {r["skill"]: r["share"] for r in _q("""SELECT n.name AS skill, s.ads::float8 / p.ads_with_skills AS share FROM wh.career_path_skill s JOIN wh.career_path p USING (kind, name)
                                                    JOIN nlp.skill n USING (skill_id) WHERE s.kind = 'role' AND s.name = %(k)s""", {"k": role})}
    for r in rows:
        theirs = _q("""SELECT n.name AS skill, s.ads::float8 / p.ads_with_skills AS share FROM wh.career_path_skill s JOIN wh.career_path p USING (kind, name)
                       JOIN nlp.skill n USING (skill_id) WHERE s.kind = 'role' AND s.name = %(k)s""", {"k": r["key"]})
        add = sorted(((x["skill"], x["share"]) for x in theirs if x["share"] >= 0.07 and mine.get(x["skill"], 0) < 0.03), key=lambda y: -y[1])[:4]
        r["to_add"] = [{"skill": s, "share": round(v, 4)} for s, v in add]
        r.pop("key")
    return ToolResult("similar_roles", {"role": me[0]["label"], "n": p["n"]}, rows, me[0]["ads_with_skills"], coverage="roles with 300 or more ads, all countries",
                      limits=[LIMITS, GRAPH_NOTE, "Skills to add are named by 7% or more of the other role's ads and under 3% of this role's ads; a difference between two skill profiles, not a hiring requirement."])


TOOLS = {"ads_overview": ads_overview, "top_skills": top_skills, "pay_summary": pay_summary, "top_employers": top_employers, "skill_pairs": skill_pairs, "salary_estimate": salary_estimate, "forecast_status": forecast_status, "related_skills": related_skills, "similar_roles": similar_roles}
