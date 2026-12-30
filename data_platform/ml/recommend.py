"""Model E: job recommendation baseline (content based). Run the evaluation: python -m data_platform.ml.recommend

There are no user clicks or saved relevance labels, so no collaborative filtering or learned ranking. The score of an ad for a profile is a weighted sum of
 - skill match: share of the ad's REQUIRED skills the profile has (and, smaller, of the preferred ones),
 - meaning match: cosine similarity of the profile text and the ad vector (multilingual MiniLM, from Phase 4),
 - place, level and work-mode fit.
Every recommendation carries its reasons (matched skills, missing required skills). A cross-encoder re-ranker is not built: it needs relevance labels to be worth its cost.
Evaluation uses a PROXY: the profile is the skill list of one real ad; the "relevant" ads are other employers' ads for the same role family in the same country. This
measures whether the ranker finds similar work, not what a person would click. Weights were set before looking at test results and not tuned on them.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from data_platform.ml import track
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
W = {"required": 0.45, "preferred": 0.10, "meaning": 0.30, "level": 0.10, "mode": 0.05}  # place is a filter, not a weight


@dataclass
class Profile:
    skills: set[str]
    country: str | None = None
    level: str | None = None          # a job_level value from Phase 3, e.g. "Senior"
    work_mode: str | None = None      # "Remote", "Hybrid"
    vector: np.ndarray | None = None  # embedding of the profile text
    text: str = field(default="")


@dataclass
class Pool:
    meta: pd.DataFrame      # ad_key, title, employer_key, role_key, country, job_level, work_mode, required(set), preferred(set)
    vectors: np.ndarray     # normalised, one row per ad


def load_pool(country: str | None = None, limit: int = 120000, seed: int = 3) -> Pool:
    where = "AND k.name = %(c)s" if country else ""
    with connect() as c:
        rows = c.execute(f"""SELECT f.ad_key, f.title, f.employer_key, tr.role_key, k.name, tf.job_level, tf.job_field, e.embedding::text,
                    coalesce(array_agg(n.name) FILTER (WHERE s.level = 'required'), '{{}}'), coalesce(array_agg(n.name) FILTER (WHERE s.level <> 'required'), '{{}}'),
                    CASE WHEN tf.says_remote THEN 'Remote' WHEN tf.says_hybrid THEN 'Hybrid' ELSE 'Not stated' END
             FROM wh.fact_job_ads f JOIN wh.dim_country k USING (country_key) JOIN nlp.ad_embedding e USING (ad_key) JOIN wh.title_features tf ON tf.title = f.title
             JOIN nlp.title_role tr ON tr.title = f.title JOIN nlp.ad_skill s ON s.ad_key = f.ad_key AND s.confidence >= 0.6
             JOIN nlp.skill n USING (skill_id) LEFT JOIN nlp.dup d ON d.ad_key = f.ad_key
             WHERE f.record_type <> 'ai_profile' AND f.text_origin = 'employer' AND f.state <> 'closed' AND coalesce(d.is_kept, true) AND NOT n.often_boilerplate {where}
               AND random() < 0.5
             GROUP BY f.ad_key, f.title, f.employer_key, tr.role_key, k.name, tf.job_level, tf.job_field, e.embedding, tf.says_remote, tf.says_hybrid
             HAVING count(*) >= 3 LIMIT %(n)s""", {"c": country, "n": limit}).fetchall()
    m = pd.DataFrame(rows, columns=["ad_key", "title", "employer_key", "role_key", "country", "job_level", "job_field", "vec", "required", "preferred", "work_mode"])
    v = np.array([json.loads(x) for x in m.pop("vec")], dtype=np.float32); v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
    m["required"] = m.required.map(set); m["preferred"] = m.preferred.map(set)
    return Pool(m.reset_index(drop=True), v)


def score(p: Profile, pool: Pool, use=("required", "preferred", "meaning", "level", "mode")) -> np.ndarray:
    m = pool.meta; n = len(m); s = np.zeros(n, dtype=np.float32)
    if "required" in use or "preferred" in use:
        req = np.array([len(a & p.skills) / len(a) if a else 0.0 for a in m.required], dtype=np.float32)
        pre = np.array([len(a & p.skills) / len(a) if a else 0.0 for a in m.preferred], dtype=np.float32)
        s += (W["required"] * req if "required" in use else 0) + (W["preferred"] * pre if "preferred" in use else 0)
    if "meaning" in use and p.vector is not None:
        s += W["meaning"] * np.clip(pool.vectors @ p.vector, 0, 1)
    if "level" in use and p.level:
        s += W["level"] * (m.job_level.to_numpy() == p.level)
    if "mode" in use and p.work_mode:
        s += W["mode"] * (m.work_mode.to_numpy() == p.work_mode)
    if p.country:
        s[m.country.to_numpy() != p.country] = -1.0
    return s


def explain(p: Profile, pool: Pool, i: int) -> dict:
    r = pool.meta.iloc[i]
    return {"title": r.title, "matched_required": sorted(r.required & p.skills), "missing_required": sorted(r.required - p.skills), "matched_preferred": sorted(r.preferred & p.skills)}


def dcg(rel): return float(sum(r / np.log2(i + 2) for i, r in enumerate(rel)))


def evaluate(n_queries: int = 400, k: int = 10, seed: int = 11) -> dict:
    from sentence_transformers import SentenceTransformer
    track.start("recommendation")
    pool = load_pool("United States"); m = pool.meta
    print(len(m), "ads in the pool", flush=True)
    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2", device="cpu")
    rng = np.random.default_rng(seed)
    g = m.groupby("role_key").agg(n=("ad_key", "size"), emps=("employer_key", "nunique"))
    roles = g[(g.n >= 5) & (g.emps >= 3)].index.to_numpy()
    q = []
    for r in rng.choice(roles, min(n_queries, len(roles)), replace=False):
        idx = np.flatnonzero(m.role_key.to_numpy() == r); q.append(int(rng.choice(idx)))
    texts = ["skills: " + ", ".join(sorted(m.required[i] | m.preferred[i])) for i in q]
    vecs = model.encode(texts, normalize_embeddings=True, batch_size=64, show_progress_bar=False)
    systems = {"random (US pool)": None, "skill match only": ("required", "preferred"), "meaning match only": ("meaning",), "skills + meaning": ("required", "preferred", "meaning"), "all signals": ("required", "preferred", "meaning", "level", "mode")}
    res = {}; shown = {k_: set() for k_ in systems}
    keys = {"same_role": m.role_key.to_numpy(), "same_field": m.job_field.to_numpy()}; emp = m.employer_key.to_numpy()
    import mlflow
    for name, use in systems.items():
        acc = {pk: {"p": [], "r": [], "n": [], "mrr": []} for pk in keys}; div = []
        for i, v in zip(q, vecs):
            prof = Profile(skills=m.required[i] | m.preferred[i], country="United States", level=m.job_level[i], work_mode=m.work_mode[i], vector=v)
            sc = rng.random(len(m)) if use is None else score(prof, pool, use)
            sc = sc.copy(); sc[i] = -9; sc[emp == emp[i]] = -9  # the source ad and its employer's other ads are not allowed
            top = np.argpartition(-sc, k)[:k]; top = top[np.argsort(-sc[top])]
            div.append(len(set(keys["same_role"][top])) / k); shown[name].update(top.tolist())
            for pk, arr in keys.items():
                rel = (arr[top] == arr[i]).astype(int); total = int(((arr == arr[i]) & (emp != emp[i])).sum())
                acc[pk]["p"].append(rel.mean()); acc[pk]["r"].append(rel.sum() / max(total, 1)); acc[pk]["n"].append(dcg(rel) / max(dcg([1] * min(total, k)), 1e-9))
                acc[pk]["mrr"].append(next((1 / (j + 1) for j, r_ in enumerate(rel) if r_), 0.0))
        res[name] = {pk: {"precision_at_10": round(float(np.mean(a["p"])), 3), "recall_at_10": round(float(np.mean(a["r"])), 4), "ndcg_at_10": round(float(np.mean(a["n"])), 3), "mrr": round(float(np.mean(a["mrr"])), 3)} for pk, a in acc.items()}
        res[name] |= {"diversity_distinct_roles_in_top_10": round(float(np.mean(div)), 3), "coverage_share_of_pool_shown": round(len(shown[name]) / len(m), 3)}
        with mlflow.start_run(run_name=name):
            mlflow.log_metrics({f"{pk}_{kk}": v_ for pk in keys for kk, v_ in res[name][pk].items()} | {"diversity": res[name]["diversity_distinct_roles_in_top_10"], "coverage": res[name]["coverage_share_of_pool_shown"]})
            mlflow.log_params({"weights": json.dumps(W), "queries": len(q)})
        print(name, res[name], flush=True)
    ex = []
    for i, v in list(zip(q, vecs))[:3]:
        prof = Profile(skills=m.required[i] | m.preferred[i], country="United States", level=m.job_level[i], work_mode=m.work_mode[i], vector=v)
        sc = score(prof, pool); sc[i] = -9; sc[emp == emp[i]] = -9; t = np.argsort(-sc)[:3]
        ex.append({"profile_skills": sorted(prof.skills)[:12], "profile_source_title": m.title[i], "top3": [explain(prof, pool, j) | {"score": round(float(sc[j]), 3)} for j in t]})
    out = {"proxy": "relevant = other employers' ads with the same role (strict) or the same job field (broad), in the US; not user relevance", "pool_ads": len(m), "queries": len(q), "k": 10, "weights": W, "systems": res, "examples": ex}
    (ROOT / "reports/ml").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/ml/recommendation_eval.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    evaluate(); sys.exit(0)
