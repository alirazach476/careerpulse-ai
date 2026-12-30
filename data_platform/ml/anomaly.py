"""Model G: ads that need a second look. Run: python -m data_platform.ml.anomaly

Everything here is "needs review", never "scam" or "fake". Four checks:
 1. Pay that is unusual for its field and level (robust z-score of log pay inside each group, and an Isolation Forest on pay features).
 2. Employers whose ads are mostly repeats (Phase 4 groups).
 3. Incomplete ads (very short text, no skill read).
 4. Months where one dataset suddenly adds far more ads than before (collection behaviour).
No labelled anomalies exist, so there is no accuracy number; the report gives counts and a small hand read of flagged pay ads.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from data_platform.ml import data as D
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
warnings.filterwarnings("ignore")


def pay() -> dict:
    df = D.pay_ads(); df["lp"] = np.log(df.yearly)
    g = df.groupby(["job_field", "job_level"]).lp
    med = g.transform("median"); mad = g.transform(lambda s: (s - s.median()).abs().median()) * 1.4826
    n = g.transform("size"); df["z"] = (df.lp - med) / mad.clip(lower=0.1)
    ok = n >= 30; df["z_flag"] = ok & (df.z.abs() > 4)
    with connect() as c:
        rng = pd.DataFrame(c.execute("SELECT ad_key, (high / nullif(low, 0))::float8 FROM marts.mart_pay_ads WHERE currency = 'USD' AND country = 'United States'").fetchall(), columns=["ad_key", "ratio"])
    df = df.merge(rng, on="ad_key", how="left"); df["ratio"] = df.ratio.fillna(1.0)
    F = pd.DataFrame({"lp": df.lp, "ratio": np.log(df.ratio)}); iso = IsolationForest(n_estimators=300, contamination=0.01, random_state=42).fit(F)
    df["iso_flag"] = iso.predict(F) == -1
    both = df[df.z_flag & df.iso_flag]
    ex = df[df.z_flag].assign(abs_z=lambda x: x.z.abs()).nlargest(15, "abs_z")[["title", "job_field", "job_level", "yearly", "z"]]
    return {"ads_checked": len(df), "robust_z_over_4": int(df.z_flag.sum()), "isolation_forest_1pct": int(df.iso_flag.sum()), "flagged_by_both": int(len(both)),
            "examples_most_extreme": ex.round(1).to_dict("records"), "groups_too_small_to_judge": int((~ok).sum())}


def repeats_and_incomplete() -> dict:
    with connect() as c:
        r = pd.DataFrame(c.execute("""SELECT e.display_name, count(*) AS ads, avg((NOT coalesce(d.is_kept, true))::int)::float8 AS repeat_share
              FROM wh.fact_job_ads f JOIN wh.dim_employer e USING (employer_key) JOIN nlp.dup d ON d.ad_key = f.ad_key
              WHERE f.record_type <> 'ai_profile' AND f.text_origin = 'employer' GROUP BY e.display_name HAVING count(*) >= 50 ORDER BY 3 DESC LIMIT 15""").fetchall(), columns=["employer", "ads_in_dup_table", "repeat_share"])
        inc = c.execute("""SELECT count(*), count(*) FILTER (WHERE text_chars < 300), count(*) FILTER (WHERE skills_conf = 0 AND language = 'en'), count(*) FILTER (WHERE text_chars < 300 AND skills_conf = 0)
                           FROM nlp.ad_text""").fetchone()
        spikes = pd.DataFrame(c.execute("""WITH m AS (SELECT dataset_key, date_trunc('month', posted_date)::date AS mo, count(*) n FROM wh.fact_job_ads WHERE posted_date >= '2025-06-01' AND record_type <> 'ai_profile' GROUP BY 1, 2),
              s AS (SELECT dataset_key, mo, n, avg(n) OVER (PARTITION BY dataset_key ORDER BY mo ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING) prev FROM m)
              SELECT ds.name, mo, n, round(prev) FROM s JOIN wh.dim_dataset ds USING (dataset_key) WHERE prev >= 100 AND n > 5 * prev ORDER BY n DESC LIMIT 10""").fetchall(), columns=["dataset", "month", "ads", "avg_previous_3_months"])
    return {"employers_with_most_repeated_ads_min_50_ads": r.round(3).to_dict("records"),
            "incomplete": {"ads_read": inc[0], "text_under_300_chars": inc[1], "english_ads_with_no_skill_read": inc[2], "both_short_and_no_skill": inc[3]},
            "dataset_months_with_over_5x_jump": json.loads(spikes.to_json(orient="records", date_format="iso"))}


def main() -> None:
    out = {"meaning": "records needing review, not confirmed problems", "pay": pay(), **repeats_and_incomplete()}
    (ROOT / "reports/ml").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/ml/anomaly_report.json").write_text(json.dumps(out, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("pay", "incomplete")}, indent=1, default=str)[:2500])


if __name__ == "__main__":
    sys.exit(main())
