"""Questions the dashboard asks, answered from the marts. All values reach SQL as parameters."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_platform.nlp.taxonomy import SKILLS

from .db import cached, one, rows

EVAL = Path(__file__).resolve().parents[3] / "reports/nlp/skill_extraction_eval.json"
FINDINGS = Path(__file__).resolve().parents[3] / "reports/research/findings.json"
STATES = {"open": ["open"], "current": ["open", "unknown"], "all": ["open", "unknown", "closed"]}
LABELS = {"current": "Not known to be closed", "open": "Confirmed open", "all": "All, with closed ads"}
WHERE = """state = ANY(%(states)s) AND (%(country)s::text IS NULL OR country = %(country)s::text)
  AND (%(field)s::text IS NULL OR job_field = %(field)s::text)"""
COVERAGE = "Counts are advertisements we collected with permission, not the whole job market. AI-written role profiles are never counted."
RULES = "Job field and level are read from the title by keyword rules, about 89% right in a sample of 150 titles."
MIN_ADS, MIN_EMPLOYERS = 30, 5


def args(country: str | None, field: str | None, status: str, **more: Any) -> dict[str, Any]:
    return {"country": country, "field": field, "states": STATES[status], **more}


@cached
def filters(status: str = "current") -> dict[str, Any]:
    """Every country and field stays listed, also when the chosen status leaves it with no ads."""
    q = "SELECT {0} AS name, coalesce(sum(ads) FILTER (WHERE state = ANY(%(states)s)), 0)::int AS ads FROM marts.mart_ad_cube GROUP BY 1 ORDER BY 2 DESC, 1"
    a = {"states": STATES[status]}
    return {"countries": rows(q.format("country"), a), "fields": rows(q.format("job_field"), a), "statuses": LABELS}


@cached
def overview(country: str | None, field: str | None, status: str) -> dict[str, Any]:
    a = args(country, field, status)
    totals = one(f"""SELECT coalesce(sum(ads), 0)::int AS ads,
        coalesce(sum(ads) FILTER (WHERE state = 'open'), 0)::int AS confirmed_open,
        coalesce(sum(ads) FILTER (WHERE state = 'unknown'), 0)::int AS not_known_closed,
        coalesce(sum(ads) FILTER (WHERE state = 'closed'), 0)::int AS closed,
        count(DISTINCT country) FILTER (WHERE country <> 'Not stated')::int AS countries,
        coalesce(sum(ads) FILTER (WHERE work_mode = 'Remote'), 0)::int AS says_remote,
        coalesce(sum(ads) FILTER (WHERE work_mode = 'Hybrid'), 0)::int AS says_hybrid,
        coalesce(sum(ads) FILTER (WHERE job_level IN ('Intern or trainee', 'Entry level')), 0)::int AS beginner,
        coalesce(sum(ads_with_pay), 0)::int AS with_pay, min(posted_month) AS first_posted, max(posted_month) AS last_posted
        FROM marts.mart_ad_cube WHERE {WHERE}""", a)
    totals |= one(f"SELECT count(DISTINCT employer_key)::int AS employers FROM marts.mart_employer_cube WHERE {WHERE}", a)
    group = f"SELECT {{0}} AS name, sum(ads)::int AS ads FROM marts.{{1}} WHERE {WHERE} GROUP BY {{2}} ORDER BY 2 DESC LIMIT {{3}}"
    return {
        "totals": totals,
        "fields": rows(group.format("job_field", "mart_ad_cube", "job_field", 30), a),
        "levels": rows(group.format("job_level", "mart_ad_cube", "job_level", 10), a),
        "countries": rows(group.format("country", "mart_ad_cube", "country", 12), a),
        "employers": rows(group.format("max(employer)", "mart_employer_cube", "employer_key", 12), a),
        "skills": [{k: x[k] for k in ("skill", "ads", "share")} for x in skills(country, field, status)["skills"][:12]],
        "loaded_at": one("SELECT max(loaded_at) AS t FROM raw.master_loads")["t"],
        "notes": [COVERAGE, RULES],
    }


def text_note() -> str:
    """How good the skill reading is, from the hand-labelled check (scripts/eval_skills.py)."""
    try:
        r = json.loads(EVAL.read_text(encoding="utf-8"))["results"]
        x = next(i for i in r if i["method"] == "dictionary" and i["set"].startswith("B") and i["min_confidence"] == 0.6)
        return (f"Skills are read from the ad's own text with a dictionary of {len(SKILLS)} skills. In a hand-checked sample of "
                f"{json.loads(EVAL.read_text(encoding='utf-8'))['sets'][x['set']]['ads']} ads that were not used for tuning, {x['precision']:.0%} of the skills shown were right and {x['recall']:.0%} of the real ones were found. "
                "Only English text is read well. Skills in company introductions and standard paragraphs are left out.")
    except (OSError, StopIteration, KeyError, ValueError):
        return "Skills are read from the ad's own text with a dictionary. The accuracy check has not been run."


@cached
def skills(country: str | None, field: str | None, status: str, level: str | None = None) -> dict[str, Any]:
    a = args(country, field, status, level=level)
    lv = "AND (%(level)s::text IS NULL OR level = %(level)s::text)"
    base = one(f"SELECT coalesce(sum(ads_read), 0)::int AS read, coalesce(sum(ads_with_skill), 0)::int AS named FROM marts.mart_text_skill_base WHERE {WHERE}", a)
    top = rows(f"""SELECT skill, category, sum(ads)::int AS ads, sum(ads)::float8 / nullif(%(base)s, 0) AS share,
                     sum(ads) FILTER (WHERE level = 'required')::float8 / nullif(sum(ads), 0) AS required_share FROM marts.mart_text_skill_cube
                   WHERE {WHERE} {lv} AND NOT often_boilerplate GROUP BY 1, 2 ORDER BY 3 DESC, 1 LIMIT 40""", a | {"base": base["read"]})
    by_field = rows(f"""WITH b AS (SELECT job_field, sum(ads_read) AS n FROM marts.mart_text_skill_base WHERE {WHERE} AND job_field <> 'Not classified' GROUP BY 1
                          HAVING sum(ads_read) >= 200 ORDER BY 2 DESC LIMIT 12)
                        SELECT job_field, skill, sum(ads)::float8 / max(n) AS share FROM marts.mart_text_skill_cube JOIN b USING (job_field)
                        WHERE {WHERE} {lv} AND skill = ANY(%(top)s) GROUP BY 1, 2""", a | {"top": [s["skill"] for s in top[:14]]})
    pairs = rows("""SELECT skill_a, skill_b, sum(together)::int AS together,
                           CASE WHEN %(field)s::text IS NULL THEN NULL ELSE max(lift)::float8 END AS lift
                    FROM marts.mart_text_skill_pairs
                    WHERE (%(field)s::text IS NULL AND job_field <> 'Not classified' OR job_field = %(field)s::text)
                      AND position(lower(skill_a) IN lower(skill_b)) = 0 AND position(lower(skill_b) IN lower(skill_a)) = 0
                    GROUP BY skill_a, skill_b ORDER BY 3 DESC LIMIT 15""", a)
    return {"ads_read": base["read"], "ads_with_skills": base["named"], "skills": top, "by_field": by_field, "pairs": pairs,
            "notes": [text_note(), "Share means the share of ads whose text we read. 'Required' is a skill under a requirements heading or with words such as must, strong or minimum; 'preferred' follows words such as nice to have or a plus.",
                      "Pairs cover all countries and closed ads too; they follow only the job field filter.", COVERAGE]}


@cached
def pay(country: str | None, field: str | None, status: str, currency: str | None) -> dict[str, Any]:
    a = args(country, field, status)
    base = f"FROM marts.mart_pay_ads WHERE is_plausible AND {WHERE}"
    currencies = rows(f"SELECT currency AS name, count(*)::int AS ads {base} GROUP BY 1 ORDER BY 2 DESC", a)
    cur = currency or (currencies[0]["name"] if currencies else "USD")
    a["cur"] = cur
    base += " AND currency = %(cur)s"
    cols = """count(*)::int AS ads, count(DISTINCT employer_key)::int AS employers, percentile_cont(0.25) WITHIN GROUP (ORDER BY yearly)::float8 AS q1,
              percentile_cont(0.5) WITHIN GROUP (ORDER BY yearly)::float8 AS median, percentile_cont(0.75) WITHIN GROUP (ORDER BY yearly)::float8 AS q3,
              percentile_cont(0.1) WITHIN GROUP (ORDER BY yearly)::float8 AS p10, percentile_cont(0.9) WITHIN GROUP (ORDER BY yearly)::float8 AS p90"""
    hidden = 0

    def groups(col: str) -> list[dict[str, Any]]:
        nonlocal hidden
        found = rows(f"SELECT {col} AS name, {cols} {base} GROUP BY 1 ORDER BY median DESC", a)
        good = [g for g in found if g["ads"] >= MIN_ADS and g["employers"] >= MIN_EMPLOYERS]
        hidden += len(found) - len(good)
        return good

    total = one(f"SELECT 'All' AS name, {cols} {base}", a)
    enough = total["ads"] >= MIN_ADS and total["employers"] >= MIN_EMPLOYERS
    bins = rows(f"""WITH p AS (SELECT yearly {base}), r AS (SELECT percentile_cont(0.99) WITHIN GROUP (ORDER BY yearly) AS top FROM p),
                      w AS (SELECT top, power(10, floor(log(top / 20)))::numeric AS m FROM r),
                      s AS (SELECT CASE WHEN top / 20 <= m THEN m WHEN top / 20 <= 2 * m THEN 2 * m WHEN top / 20 <= 5 * m THEN 5 * m ELSE 10 * m END AS step, top FROM w)
                    SELECT (floor(yearly / step) * step)::float8 AS low, ((floor(yearly / step) + 1) * step)::float8 AS high, count(*)::int AS ads
                    FROM p, s WHERE yearly <= top GROUP BY 1, 2 ORDER BY 1""", a) if enough else []
    out = {"by_field": groups("job_field") if enough else [], "by_level": groups("job_level") if enough else [], "by_country": groups("country") if enough else []}
    return {"currency": cur, "currencies": currencies, "total": total if enough else None, "histogram": bins, **out, "groups_hidden": hidden,
            "notes": ["Pay stated in ads only; nothing is estimated and no currency is converted. A range counts as its middle.",
                      "Made yearly with 2,080 hours, 260 days, 52 weeks or 12 months.",
                      f"Groups with under {MIN_ADS} ads or {MIN_EMPLOYERS} employers are hidden. The chart of all pay leaves out the top 1%.", RULES, COVERAGE]}


@cached
def locations(country: str | None, field: str | None, status: str) -> dict[str, Any]:
    a = args(country, field, status)
    return {"countries": rows(f"""SELECT country AS name, sum(ads)::int AS ads, count(DISTINCT employer_key)::int AS employers FROM marts.mart_employer_cube
                                  WHERE {WHERE} AND country <> 'Not stated' GROUP BY 1 ORDER BY 2 DESC""", a),
            "cities": rows(f"SELECT country, city, sum(ads)::int AS ads FROM marts.mart_city_cube WHERE {WHERE} GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 25", a),
            "notes": ["City is the first part of the place in the ad. Ads that name only a country or region are left out of the city list.", COVERAGE]}


@cached
def trends(country: str | None, field: str | None) -> dict[str, Any]:
    a = args(country, field, "all")
    return {"months": rows(f"""SELECT posted_month AS month, coalesce(sum(ads) FILTER (WHERE state = 'open'), 0)::int AS open,
                                 coalesce(sum(ads) FILTER (WHERE state = 'unknown'), 0)::int AS unknown, coalesce(sum(ads) FILTER (WHERE state = 'closed'), 0)::int AS closed
                               FROM marts.mart_ad_cube WHERE {WHERE} AND posted_month >= date_trunc('month', now()) - interval '23 months' GROUP BY 1 ORDER BY 1""", a),
            "without_date": one(f"SELECT coalesce(sum(ads), 0)::int AS n FROM marts.mart_ad_cube WHERE {WHERE} AND posted_month IS NULL", a)["n"],
            "notes": ["This is not hiring growth. Closed ads disappear from company sites, so older months keep only the ads that stayed online.", COVERAGE]}


@cached
def employers(country: str | None, field: str | None, status: str, search: str | None, page: int, size: int) -> dict[str, Any]:
    like = None if not search else "%" + search.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%"
    a = args(country, field, status, like=like, size=size, skip=(page - 1) * size)
    src = f"FROM marts.mart_employer_cube WHERE {WHERE} AND (%(like)s::text IS NULL OR employer ILIKE %(like)s::text)"
    return {"total": one(f"SELECT count(DISTINCT employer_key)::int AS n {src}", a)["n"], "page": page, "page_size": size,
            "items": rows(f"""WITH e AS (SELECT * {src}), t AS (SELECT employer_key, max(employer) AS employer, sum(ads)::int AS ads, count(DISTINCT country)::int AS countries,
                                sum(ads_with_pay)::int AS with_pay FROM e GROUP BY 1 ORDER BY 3 DESC, 1 LIMIT %(size)s OFFSET %(skip)s)
                              SELECT t.employer, t.ads, t.countries, t.with_pay,
                                (SELECT job_field FROM e WHERE e.employer_key = t.employer_key GROUP BY 1 ORDER BY (job_field = 'Not classified'), sum(ads) DESC LIMIT 1) AS main_field,
                                (SELECT country FROM e WHERE e.employer_key = t.employer_key GROUP BY 1 ORDER BY sum(ads) DESC LIMIT 1) AS main_country
                              FROM t ORDER BY t.ads DESC, t.employer""", a)}


@cached
def quality() -> dict[str, Any]:
    return {"datasets": rows("""WITH l AS (SELECT DISTINCT ON (dataset) dataset, loaded_at, rows_rejected FROM raw.master_loads ORDER BY dataset, load_id DESC)
                SELECT d.dataset, d.rows_total::int, d.ai_profiles::int, d.real_rows::int, d.real_ads_unique::int, d.real_ads_with_ai_text::int, l.loaded_at, l.rows_rejected AS rejected,
                  q.has_country, q.has_place, q.has_posted_date, q.has_employment_type, q.has_pay, q.has_link, q.text_from_ad
                FROM marts.mart_ads_by_dataset d LEFT JOIN marts.mart_ads_quality q USING (dataset) LEFT JOIN l USING (dataset) ORDER BY d.rows_total DESC"""),
            "notes": ["Shares are for real ads. AI-written profiles are listed here so that nothing is hidden, and are counted nowhere else.",
                      "'Text from the ad' is the share of real ads whose description was written by the employer; the rest have a labelled AI description."]}


def research() -> dict[str, Any] | None:
    return json.loads(FINDINGS.read_text("utf-8")) if FINDINGS.exists() else None


@cached
def flows(country: str | None, field: str | None, status: str) -> dict[str, Any]:
    """Counts of ads for field to level and level to work mode, for a Sankey diagram."""
    a = args(country, field, status)
    fl = rows(f"SELECT job_field AS source, job_level AS target, sum(ads)::int AS ads FROM marts.mart_ad_cube WHERE {WHERE} GROUP BY 1, 2 HAVING sum(ads) > 0 ORDER BY 3 DESC", a)
    lm = rows(f"SELECT job_level AS source, work_mode AS target, sum(ads)::int AS ads FROM marts.mart_ad_cube WHERE {WHERE} GROUP BY 1, 2 HAVING sum(ads) > 0 ORDER BY 3 DESC", a)
    return {"field_to_level": fl, "level_to_mode": lm, "notes": [COVERAGE, RULES, "Work mode is only what the title says; most titles say nothing."]}
