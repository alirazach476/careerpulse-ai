"""Resume analysis with transparent measures. None of these is an ATS score and none says how likely a hiring decision is.
- completeness: checklist share (items present / items checked), the list is shown
- keyword coverage: share of a target's skills (one ad, or the most named skills for a job field and country) that the profile lists
- formatting and achievement hints from counts in the text
Suggestions only point at what is missing; they never write achievements, experience or numbers for the user."""
from __future__ import annotations

from data_platform.rag import tools as T
from data_platform.warehouse.load import connect


def completeness(p: dict) -> dict:
    items = [("contact email", p["has_email"]), ("phone number", p["has_phone"]), ("profile or portfolio link", bool(p["links"])), ("summary section", "summary" in p["sections_found"]),
             ("experience with dates", bool(p["experience_entries"])), ("education", bool(p["education"])), ("skills listed", bool(p["skills"])), ("projects", bool(p["projects"]))]
    got = [n for n, ok in items if ok]
    return {"score": round(len(got) / len(items), 2), "present": got, "missing": [n for n, ok in items if not ok], "method": "share of 8 checklist items found in the resume"}


def target_skills(ad_key: int | None = None, job_field: str | None = None, country: str | None = None, limit: int = 15) -> dict:
    if ad_key:
        with connect() as c:
            rows = c.execute("SELECT n.name, s.level FROM nlp.ad_skill s JOIN nlp.skill n USING (skill_id) WHERE s.ad_key=%s AND s.confidence>=0.6 AND NOT n.often_boilerplate", (ad_key,)).fetchall()
            t = c.execute("SELECT title FROM wh.fact_job_ads WHERE ad_key=%s", (ad_key,)).fetchone()
        if not rows: return {"ok": False, "reason": "no skills were read from this ad"}
        return {"ok": True, "label": f"ad: {t[0]}" if t else "ad", "required": [n for n, lv in rows if lv == "required"], "other": [n for n, lv in rows if lv != "required"]}
    r = T.top_skills(country, job_field, None, limit)
    if r.insufficient: return {"ok": False, "reason": r.insufficient}
    tech = [x["skill"] for x in r.rows if x["category"] != "Soft skill"]
    return {"ok": True, "label": f"most named skills, {country or 'all countries'}, {job_field or 'all job fields'}", "required": tech, "other": [x["skill"] for x in r.rows if x["category"] == "Soft skill"], "sample": r.sample_size}


def coverage(p: dict, target: dict) -> dict:
    have = {s.lower() for s in p["skills"]}
    if not target["ok"]: return {"available": False, "reason": target["reason"]}
    req, oth = target["required"], target["other"]
    pick = lambda xs: ([x for x in xs if x.lower() in have], [x for x in xs if x.lower() not in have])   # noqa: E731
    (mr, xr), (mo, xo) = pick(req), pick(oth)
    return {"available": True, "target": target["label"], "required_or_technical": {"coverage": round(len(mr) / len(req), 2) if req else None, "matched": mr, "missing": xr},
            "other_skills": {"coverage": round(len(mo) / len(oth), 2) if oth else None, "matched": mo, "missing": xo},
            "method": "matched skills / skills in the target. Add a missing skill only if you really have it.", "not": "This is keyword coverage. It is not an ATS score and not a hiring probability."}


def hints(p: dict) -> list[str]:
    out = []
    if p["words"] < 150: out.append(f"The resume has only {p['words']} words; most resumes that describe real work are longer.")
    if p["words"] > 1200: out.append(f"The resume has {p['words']} words; consider keeping it to one or two pages.")
    for n in completeness(p)["missing"]: out.append(f"No {n} was found. Add it if it exists.")
    if p["achievement_lines"] and p["achievement_lines_with_numbers"] / p["achievement_lines"] < 0.25:
        out.append(f"Only {p['achievement_lines_with_numbers']} of {p['achievement_lines']} bullet lines contain a number. If you know real figures (size, time, volume), state them; do not estimate.")
    if not p["achievement_lines"]: out.append("No bullet lines describing what you did were found. Short lines starting with a verb are easier to read.")
    if p["estimated_years_from_dates"] is None and p["experience_entries"] == []: out.append("No date ranges were found, so experience length cannot be worked out.")
    if len(p["skills"]) < 5: out.append(f"Only {len(p['skills'])} skills were read. List the tools you use by their usual names.")
    return out


def occupations(text: str) -> dict:
    from data_platform.ml import serve
    r = serve.classify_text(text)
    return {"model_guess": True, "job_field": r.get("job_field"), "note": "A model guess from the resume text (macro F1 0.63 on ad titles and text); check it yourself."} if "error" not in r else {"model_guess": True, "error": r["error"]}
