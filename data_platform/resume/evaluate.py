"""What can be measured about the matching weights without hiring outcomes (none exist).
1. Sensitivity: how much do the top 10 change when the weights change? (profiles are SYNTHETIC: built from the skills of real ads)
2. Source-ad recovery: does a synthetic profile built from part of one real ad's skills bring that ad into the top 20? This is circular for the skills
   component (the profile comes from the ad), so it says whether each component can find a known target, NOT which weights predict hiring or relevance.
3. Real judgments: how many relevant / not relevant marks real users have given (needed before any weight can be checked against people).
Run: python -m data_platform.resume.evaluate [country] [n_profiles]"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import numpy as np

from apps.backend.app import appdb
from data_platform.resume import match as MA

VARIANTS = {"default 45/25/15/10": None, "skills only": {"required_skills": 100, "semantic": 0, "experience": 0, "location_and_mode": 0},
            "text similarity only": {"required_skills": 0, "semantic": 100, "experience": 0, "location_and_mode": 0},
            "equal weights": {"required_skills": 25, "semantic": 25, "experience": 25, "location_and_mode": 25},
            "no experience": {"required_skills": 45, "semantic": 25, "experience": 0, "location_and_mode": 10}}


def main(country: str = "United States", n: int = 40, shrink: float | None = None) -> dict:
    if shrink is not None: MA.REQ_SHRINK = shrink
    rng = random.Random(11); m = MA.pool(country).meta
    ok = m[m.required.map(len) >= 4]; sample = ok.iloc[[rng.randrange(len(ok)) for _ in range(n)]]
    tops: dict[str, list[list[int]]] = {k: [] for k in VARIANTS}; rank: dict[str, list[int | None]] = {k: [] for k in VARIANTS}
    for _, r in sample.iterrows():
        pool_sk = sorted(r.required | r.preferred); keep = rng.sample(pool_sk, max(3, int(len(pool_sk) * 0.7)))
        prof = {"skills": {s: {"surface": s, "source": "synthetic"} for s in keep}, "estimated_years_from_dates": None, "years_stated_in_text": []}
        for name, w in VARIANTS.items():
            out = MA.recommend(prof, f"{r.title}. " + ", ".join(keep), {"country": country}, w, set(), 20)
            keys = [x["ad_key"] for x in out["items"]] if out["ok"] else []
            tops[name].append(keys[:10]); rank[name].append(keys.index(int(r.ad_key)) + 1 if int(r.ad_key) in keys else None)
    base = tops["default 45/25/15/10"]; res = {}
    for name in VARIANTS:
        ov = [len(set(a) & set(b)) / max(len(set(a) | set(b)), 1) for a, b in zip(base, tops[name], strict=True)]
        rk = rank[name]; hit = sum(1 for x in rk if x is not None) / len(rk)
        res[name] = {"top10_overlap_with_default_jaccard": round(float(np.mean(ov)), 3), "source_ad_in_top20": round(hit, 3), "mrr_top20": round(float(np.mean([1 / x if x else 0 for x in rk])), 3)}
    appdb.open_pool()
    try: fb = {r["kind"]: r["n"] for r in appdb.run("SELECT kind, count(*)::int AS n FROM app.feedback GROUP BY kind")}
    finally: appdb.close_pool()
    out = {"profiles": "SYNTHETIC: 70% of the skills of a real ad, plus its title as text", "country": country, "n_profiles": n, "req_shrink": MA.REQ_SHRINK, "variants": res, "real_user_judgments": fb,
           "reading": ["Overlap near 1 means the weights barely matter for these profiles; near 0 means the ranking depends on them.",
                       "Source-ad recovery is circular for skills: it shows each component can find a known target, not that it predicts relevance or hiring.",
                       "No hiring outcomes exist, so no weight setting is shown to be right. The real-judgment counts show how much user feedback exists to check against; a check needs hundreds."]}
    Path("reports/resume").mkdir(parents=True, exist_ok=True); Path(f"reports/resume/matching_eval_shrink{MA.REQ_SHRINK:g}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    print(json.dumps(main(a[0] if a else "United States", int(a[1]) if len(a) > 1 else 40, float(a[2]) if len(a) > 2 else None), indent=1))
