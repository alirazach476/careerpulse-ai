"""Personalised job matching with the configurable baseline formula: required-skill compatibility 45, semantic similarity 25, experience 15, location and work preferences 10, education 5.
These weights are starting heuristics, not validated. Education is NOT scored: ads carry no reliable education requirement (the text parser does not give one), so its weight is spread over
the components that can be measured, and the result says so. Scores are compatibility measures, never hiring probabilities. Protected characteristics are never inputs: only skills, the resume text,
years of experience and the user's own preferences are used."""
from __future__ import annotations

import functools
import re
from datetime import date
from pathlib import Path

import numpy as np

DEFAULT_WEIGHTS = {"required_skills": 45.0, "semantic": 25.0, "experience": 15.0, "location_and_mode": 10.0, "education": 5.0}
LEVEL_YEARS = {"Intern or trainee": (0, 1), "Entry level": (0, 2), "Senior": (5, 30), "Manager or lead": (5, 30), "Director or executive": (10, 40)}
FRESH_DAYS = 90


CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache"
CACHE_HOURS = 12
REQ_SHRINK = 2.0   # skill coverage = matched / (skills named + REQ_SHRINK); measured in reports/resume/matching_eval.json


@functools.lru_cache(maxsize=3)
def pool(country: str):
    """The ads to match against: kept in memory and on disk (data/cache, written by this code only), so an API restart does not repeat the one-minute load.
    The disk copy is reused for 12 hours, so ads that closed in that time can still be in it; closed ads are checked again when results are built."""
    import pickle
    import re
    import time

    from data_platform.ml import recommend as RC
    f = CACHE_DIR / f"pool_{re.sub(r'[^A-Za-z0-9]+', '_', country)}.pkl"
    if f.exists() and time.time() - f.stat().st_mtime < CACHE_HOURS * 3600:
        try:
            with f.open("rb") as h: return pickle.load(h)  # noqa: S301 - a file this module wrote
        except Exception: pass  # noqa: BLE001,S110 - a damaged cache is rebuilt
    p = RC.load_pool(country, limit=40000)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True); tmp = f.with_suffix(".tmp")
        with tmp.open("wb") as h: pickle.dump(p, h, protocol=4)
        tmp.replace(f)
    except Exception: pass  # noqa: BLE001,S110 - caching is optional
    return p


def normalise_weights(w: dict | None) -> dict[str, float]:
    out = dict(DEFAULT_WEIGHTS)
    for k, v in (w or {}).items():
        if k in out and isinstance(v, (int, float)) and 0 <= v <= 100: out[k] = float(v)
    if sum(out.values()) <= 0: return dict(DEFAULT_WEIGHTS)
    return out


def years_of(profile: dict) -> float | None:
    y = profile.get("estimated_years_from_dates")
    if y is not None: return float(y)
    st = profile.get("years_stated_in_text") or []
    return float(max(st)) if st else None


def experience_fit(years: float | None, level: str | None) -> float | None:
    if years is None or level not in LEVEL_YEARS: return None
    lo, hi = LEVEL_YEARS[level]
    if years < lo: return max(0.0, years / lo) if lo else 1.0
    if years <= hi: return 1.0
    return max(0.5, 1 - (years - hi) / 10)


def location_fit(row, prefs: dict) -> float | None:
    parts = []
    mode = prefs.get("work_mode", "any")
    if mode != "any": parts.append(1.0 if row["work_mode"] == mode else (0.5 if row["work_mode"] == "Not stated" else 0.0))
    cities = [c.lower() for c in prefs.get("cities", []) if c.strip()]
    if cities: parts.append(1.0 if any(c in (row.get("place") or "").lower() for c in cities) else 0.0)
    return float(np.mean(parts)) if parts else None


def recommend(profile: dict, text: str, prefs: dict, weights: dict | None, excluded: set[int], limit: int = 12) -> dict:
    from data_platform.agents import tools as A
    from data_platform.rag import retrieve as R
    country = prefs.get("country")
    if not country: return {"ok": False, "reason": "Choose a country first: matching is done within one country."}
    p = pool(country)
    if len(p.meta) < 200: return {"ok": False, "reason": f"Too few ads with readable skills in {country} to match against."}
    w = normalise_weights(weights); w_used = {k: v for k, v in w.items() if k != "education"}   # education cannot be scored
    skills = {s for s in profile.get("skills", {})}; m = p.meta
    k = REQ_SHRINK   # an ad that names 3 skills must not beat an ad that names 8 just because a short list is easy to cover
    req = np.array([len(a & skills) / (len(a) + k) if a else (len(b & skills) / (len(b) + k) if b else np.nan) for a, b in zip(m.required, m.preferred)], dtype=np.float32)
    vec = R.embed([text[:3000]])[0]; sem = np.clip(p.vectors @ vec, 0, 1)
    years = years_of(profile)
    exp = np.array([np.nan if (f := experience_fit(years, lv)) is None else f for lv in m.job_level], dtype=np.float32)
    loc = np.array([np.nan if (f := location_fit({"work_mode": wm, "place": ""}, prefs)) is None else f for wm in m.work_mode], dtype=np.float32)
    comp = {"required_skills": req, "semantic": sem, "experience": exp, "location_and_mode": loc}
    total = np.zeros(len(m)); wsum = np.zeros(len(m))
    for k, arr in comp.items():
        ok = ~np.isnan(arr); total[ok] += w_used[k] * arr[ok]; wsum[ok] += w_used[k]
    score = np.where(wsum > 0, total / np.maximum(wsum, 1e-9), 0.0)
    levels = set(prefs.get("levels", [])); bad = [x.lower() for x in prefs.get("exclude_words", []) if x.strip()]
    if levels: score = np.where(m.job_level.isin(levels).to_numpy(), score, -1)
    order = np.argsort(-score)[: limit * 6]; keys = [int(m.iloc[i].ad_key) for i in order]
    rows = A._ad_rows(keys); out = []; dropped = {"closed": 0, "pay": 0, "words": 0, "city": 0, "feedback": 0}
    for i in order:
        k = int(m.iloc[i].ad_key); r = rows.get(k)
        if not r or score[i] < 0: continue
        if r["state"] == "closed": dropped["closed"] += 1; continue
        if k in excluded: dropped["feedback"] += 1; continue
        if any(re.search(rf"\b{re.escape(b)}\b", r["title"].lower()) for b in bad): dropped["words"] += 1; continue
        if prefs.get("work_mode", "any") != "any" and m.iloc[i].work_mode not in (prefs["work_mode"],): dropped["pay"] += 0; continue   # a hard constraint, not a preference
        cities = [c.lower() for c in prefs.get("cities", []) if c.strip()]
        if cities and not any(c in (r.get("place") or "").lower() for c in cities): dropped["city"] += 1; continue
        extra = A.call("get_job_details", {"ad_key": k}).data   # pay and skills from the ad itself
        pay = extra.get("pay")
        if prefs.get("min_pay") and not (pay and pay.get("currency") == prefs.get("pay_currency") and max(x for x in (pay.get("min"), pay.get("max")) if x is not None) >= prefs["min_pay"]): dropped["pay"] += 1; continue
        age = (date.today() - date.fromisoformat(r["posted"])).days if r["posted"] else None
        comps = {k2: (None if np.isnan(v[i]) else round(float(v[i]), 3)) for k2, v in comp.items()}
        matched = sorted(m.iloc[i].required & skills); miss = sorted(m.iloc[i].required - skills)
        out.append({"ad_key": k, "title": r["title"], "employer": r["employer"], "country": r["country"], "place": r["place"], "url": r["url"], "posted": r["posted"], "age_days": age, "fresh": age is not None and age <= FRESH_DAYS,
                    "source": extra.get("source") or None, "compatibility": round(float(score[i]), 3), "components": comps, "education_compatibility": None,
                    "matched_required": matched, "missing_required": miss, "matched_preferred": sorted(m.iloc[i].preferred & skills), "missing_preferred": sorted(m.iloc[i].preferred - skills)[:6],
                    "pay": pay, "job_level": m.iloc[i].job_level, "work_mode": m.iloc[i].work_mode,
                    "explanation": f"Compatibility {score[i]:.0%}: you list {len(matched)} of {len(m.iloc[i].required)} required skills" + (f" ({', '.join(matched[:4])})" if matched else "")
                                   + f"; text similarity {comps['semantic']:.0%}" + (f"; experience fit {comps['experience']:.0%}" if comps["experience"] is not None else "; experience not scored (no years or level)")
                                   + (f"; location and mode fit {comps['location_and_mode']:.0%}" if comps["location_and_mode"] is not None else "") + "."})
        if len(out) == limit: break
    return {"ok": True, "items": out, "weights_used": w_used, "weights_requested": w, "dropped_by_constraints": dropped, "years_of_experience_used": years,
            "notes": ["Compatibility is a measure of how well your listed skills and text fit an ad. It is not the chance of being hired.", "Education is not scored: ads carry no reliable education requirement.",
                      "Weights are starting heuristics (45/25/15/10/5) and have not been validated against hiring outcomes.", f"Matched against a random half of the open ads with readable skills in {country} ({len(m):,} ads)."]}
