"""Drift check: has the data the models see changed since they were trained? Run: python -m data_platform.ml.drift

Population Stability Index (PSI) between a reference period and the latest period: under 0.10 steady, 0.10 to 0.25 watch, over 0.25 retrain.
Two groups: (1) the pay model's inputs and its pay values (US ads with stated pay: earlier ads against ads posted in the last 60 days of the data);
(2) the whole corpus mix (country, job field, level, text language, text length) for the classifiers and skill reader.
Only input drift can be measured: with no new true labels, real accuracy over time cannot be.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from data_platform.ml import data as D
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]


def psi(ref: pd.Series, cur: pd.Series, bins: int = 10) -> float:
    if ref.dtype.kind in "fi" and ref.nunique() > 12:
        edges = np.unique(np.quantile(ref.dropna(), np.linspace(0, 1, bins + 1))); edges[0], edges[-1] = -np.inf, np.inf
        a = pd.cut(ref, edges).value_counts(normalize=True, sort=False); b = pd.cut(cur, edges).value_counts(normalize=True, sort=False)
    else:
        cats = sorted(set(ref.astype(str)) | set(cur.astype(str)))
        a = ref.astype(str).value_counts(normalize=True).reindex(cats).fillna(0); b = cur.astype(str).value_counts(normalize=True).reindex(cats).fillna(0)
    a, b = a.clip(lower=1e-4), b.clip(lower=1e-4)
    return float(((b - a) * np.log(b / a)).sum())


def status(v: float) -> str:
    return "steady" if v < 0.10 else "watch" if v < 0.25 else "retrain"


def main() -> None:
    out: dict = {}
    df = D.pay_ads(); df["posted_date"] = pd.to_datetime(df.posted_date)
    cut = df.posted_date.max() - pd.Timedelta(days=60)
    ref, cur = df[df.posted_date <= cut], df[df.posted_date > cut]
    pay = {"reference_ads": len(ref), "current_ads": len(cur), "current_period_starts": str(cut.date())}
    cols = {}
    for c in ("job_field", "job_level", "us_state", "employment_type", "work_mode"):
        v = psi(ref[c], cur[c]); cols[c] = {"psi": round(v, 3), "status": status(v)}
    v = psi(np.log(ref.yearly), np.log(cur.yearly)); cols["pay_value (log)"] = {"psi": round(v, 3), "status": status(v), "median_reference": round(float(ref.yearly.median())), "median_current": round(float(cur.yearly.median()))}
    pay["features"] = cols; out["salary_model_inputs"] = pay
    with connect() as c:
        d = pd.DataFrame(c.execute("""SELECT f.posted_date, k.name AS country, tf.job_field, tf.job_level, t.language, t.text_chars
            FROM nlp.ad_text t JOIN wh.fact_job_ads f USING (ad_key) JOIN wh.dim_country k USING (country_key) JOIN wh.title_features tf ON tf.title = f.title
            WHERE f.posted_date >= '2026-01-01' AND random() < 0.3""").fetchall(), columns=["posted_date", "country", "job_field", "job_level", "language", "text_chars"])
    d["posted_date"] = pd.to_datetime(d.posted_date); cut2 = d.posted_date.max() - pd.Timedelta(days=30)
    r2, c2 = d[d.posted_date <= cut2], d[d.posted_date > cut2]
    mix = {"reference_ads_sampled": len(r2), "current_ads_sampled": len(c2), "current_period_starts": str(cut2.date())}
    f = {}
    for c in ("country", "job_field", "job_level", "language", "text_chars"):
        v = psi(r2[c], c2[c]); f[c] = {"psi": round(v, 3), "status": status(v)}
    mix["features"] = f; out["corpus_mix"] = mix
    worst = max([x["psi"] for x in cols.values()] + [x["psi"] for x in f.values()])
    out["overall"] = status(worst); out["max_psi"] = round(worst, 3)
    out["retrain_rule"] = "retrain the pay model when any pay input or the pay value has PSI over 0.25, or every 3 months; retrain the classifiers when country, field or language mix has PSI over 0.25"
    out["cannot_measure"] = "accuracy over time: no new true labels"
    (ROOT / "reports/ml").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/ml/drift_report.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main())
