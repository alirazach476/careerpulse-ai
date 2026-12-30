"""Loads the saved models and answers single requests. Used by the API. Every answer says it is an estimate or a model guess and says why when it refuses."""
from __future__ import annotations

import functools
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import scipy.sparse as sp

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports/ml"


def report(name: str) -> dict | None:
    p = REPORTS / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


@functools.lru_cache(maxsize=1)
def salary_bundle() -> dict | None:
    p = ROOT / "data/ml/salary/model.joblib"
    return joblib.load(p) if p.exists() else None


@functools.lru_cache(maxsize=1)
def classifier_bundle() -> dict | None:
    p = ROOT / "data/ml/classifiers.joblib"
    return joblib.load(p) if p.exists() else None


def role_vector(title: str, conn) -> np.ndarray | None:
    from data_platform.nlp.title_norm import normalise
    key = " ".join(sorted(normalise(title)[0].split()))
    row = conn.execute("SELECT embedding::text FROM nlp.role_embedding WHERE role_key = %s", (key,)).fetchone()
    if not row:
        return None
    val = row[0] if isinstance(row, tuple) else next(iter(row.values()))
    return np.array(json.loads(val), dtype=np.float32)


def estimate_salary(req: dict, conn) -> dict:
    """req: title, job_field, job_level, work_mode, employment_type, us_state, skills (names). Returns an estimate with an 80% range, or a refusal with the reason."""
    b = salary_bundle()
    base = {"label": "estimated advertised pay, USD per year", "model": "salary_us_usd", "not": "not what people earn and not an offer"}
    if b is None:
        return base | {"estimate": None, "reason": "model file not found; run python -m data_platform.ml.salary"}
    why = []
    if b["seen_field"].get(req["job_field"], 0) < b["min_seen"] or req["job_field"] == "Not classified":
        why.append(f"too few training ads for job field '{req['job_field']}'")
    if b["seen_state"].get(req["us_state"], 0) < b["min_seen"]:
        why.append(f"too few training ads for state '{req['us_state']}'")
    v = role_vector(req["title"], conn)
    if v is None:
        why.append("job title not recognised in the 468,440 roles the model knows")
    if why:
        return base | {"estimate": None, "reason": "; ".join(why)}
    row = {c: req[c] for c in ("job_field", "job_level", "work_mode", "employment_type", "us_state")}
    skills = {s for s in req.get("skills", [])}
    row["n_skills"] = len(skills & set(b["skills"]))
    row |= {s: int(s in skills) for s in b["skills"]}
    row |= {f"title_vec_{i}": float(x) for i, x in enumerate(b["pca"].transform(v[None])[0])}
    X = pd.DataFrame([row])[b["columns"]]
    for c, cats in b["categories"].items():
        X[c] = pd.Categorical(X[c], categories=cats)
    mid, lo, hi = float(b["median"].predict(X)[0]), float(b["q10"].predict(X)[0]) - b["widen_log"], float(b["q90"].predict(X)[0]) + b["widen_log"]
    lo, hi = min(lo, mid), max(hi, mid)
    if np.exp(hi - lo) > b["max_width_ratio"]:
        return base | {"estimate": None, "reason": f"range would be wider than {b['max_width_ratio']:.0f} times its low end"}
    return base | {"estimate": round(float(np.exp(mid)), -2), "low": round(float(np.exp(lo)), -2), "high": round(float(np.exp(hi)), -2), "range": "80%",
                   "note": "unseen employers: about 80% of ads fall inside the range; typical miss about 27,500 USD"}


def classify_text(text: str) -> dict:
    b = classifier_bundle()
    if b is None:
        return {"error": "model file not found; run python -m data_platform.ml.classify"}
    from data_platform.ml.classify import years_features
    out = {"label": "model_inferred (never stated by the employer)"}
    vec, m = b["job_field"]; out["job_field"] = str(m.predict(sp.hstack([vec.transform([text])]).tocsr())[0])
    vec, m = b["job_level"]; out["job_level"] = str(m.predict(sp.hstack([vec.transform([text]), years_features([text])]).tocsr())[0])
    return out
