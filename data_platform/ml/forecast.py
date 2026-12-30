"""Model D: can we forecast skill demand? Run: python -m data_platform.ml.forecast

Series: for each of the 30 most named skills, the share of ads read per posting month. Before any model is tried, the data is checked for the three things
a forecast needs: enough months, steady volume and a steady mix of sources. When they fail, the backtest is still run and reported, but the report says
"not publishable" and the dashboard must not show a forecast. Rolling-origin backtest, one month ahead, models fitted only on earlier months.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import SimpleExpSmoothing

from data_platform.ml import track
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
warnings.filterwarnings("ignore")
MIN_ADS = 8000        # a month needs at least this many ads read to count
MIN_MONTHS = 24       # months needed to learn a yearly pattern (2 full years)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    with connect() as c:
        base = pd.DataFrame(c.execute("""SELECT date_trunc('month', f.posted_date)::date AS month, count(*) AS read_ads, count(DISTINCT f.dataset_key) AS datasets,
               avg((k.name = 'United States')::int)::float8 AS us_share FROM nlp.ad_text t JOIN wh.fact_job_ads f USING (ad_key) JOIN wh.dim_country k USING (country_key)
               WHERE f.posted_date BETWEEN '2025-01-01' AND '2026-12-31' GROUP BY 1 ORDER BY 1""").fetchall(), columns=["month", "read_ads", "datasets", "us_share"])
        sk = pd.DataFrame(c.execute("""SELECT date_trunc('month', f.posted_date)::date AS month, n.name AS skill, count(DISTINCT s.ad_key) AS ads
               FROM nlp.ad_skill s JOIN wh.fact_job_ads f USING (ad_key) JOIN nlp.skill n USING (skill_id)
               WHERE f.posted_date BETWEEN '2025-01-01' AND '2026-12-31' AND s.confidence >= 0.6 AND NOT n.often_boilerplate GROUP BY 1, 2""").fetchall(), columns=["month", "skill", "ads"])
    return base, sk


def main() -> None:
    track.start("forecasting")
    base, sk = load()
    usable = base[base.read_ads >= MIN_ADS].month.tolist()
    out: dict = {"months_with_any_ads": int(len(base)), f"months_with_at_least_{MIN_ADS}_ads": len(usable), "months_needed_for_yearly_pattern": MIN_MONTHS,
                 "ads_read_per_month": {str(m): int(n) for m, n in zip(base.month, base.read_ads)},
                 "volume_growth_first_to_last_usable_month": round(float(base[base.month == usable[-1]].read_ads.iloc[0] / base[base.month == usable[0]].read_ads.iloc[0]), 1)}
    ser = sk.merge(base[["month", "read_ads"]], on="month"); ser["share"] = ser.ads / ser.read_ads
    top = sk.groupby("skill").ads.sum().nlargest(30).index
    P = ser[ser.skill.isin(top) & ser.month.isin(usable)].pivot(index="month", columns="skill", values="share").sort_index()
    out["backtest_months"] = [str(m) for m in P.index]
    # does the share move with the source mix?
    mix = base.set_index("month").loc[P.index, "us_share"]
    corr = {s: float(np.corrcoef(P[s].to_numpy(), mix.to_numpy())[0, 1]) for s in P.columns}
    out["skills_whose_share_tracks_the_us_share_of_ads_corr_above_0.7"] = int(sum(abs(v) > 0.7 for v in corr.values()))
    start = 4  # first forecast origin: needs at least 4 earlier months
    models = {"naive (last month)": lambda h: h[-1], "mean of last 3 months": lambda h: float(np.mean(h[-3:])),
              "exponential smoothing": lambda h: float(SimpleExpSmoothing(h, initialization_method="estimated").fit().forecast(1)[0]),
              "ARIMA(1,1,0)": lambda h: float(ARIMA(h, order=(1, 1, 0)).fit().forecast(1)[0])}
    errs = {k: [] for k in models}; actual = []; scale = []
    for s in P.columns:
        y = P[s].to_numpy()
        for t in range(start, len(y)):
            h = y[:t]; actual.append(y[t]); scale.append(np.mean(np.abs(np.diff(h))) or 1e-9)
            for k, f in models.items():
                try: errs[k].append(f(h) - y[t])
                except Exception: errs[k].append(np.nan)  # noqa: BLE001
    a = np.array(actual); sc = np.array(scale); res = {}
    for k, e in errs.items():
        e = np.array(e, dtype=float); ok = ~np.isnan(e)
        res[k] = {"forecasts": int(ok.sum()), "mae_share_points": round(float(np.abs(e[ok]).mean() * 100), 3), "rmse_share_points": round(float(np.sqrt((e[ok] ** 2).mean()) * 100), 3),
                  "wape": round(float(np.abs(e[ok]).sum() / a[ok].sum()), 3), "mase": round(float((np.abs(e[ok]) / sc[ok]).mean()), 3)}
        with mlflow.start_run(run_name=k):
            mlflow.log_metrics({m: v for m, v in res[k].items() if m != "forecasts"})
    out["backtest_one_month_ahead"] = res
    out["not_run"] = {"SARIMA, Prophet, seasonal naive": f"need at least 24 months (two yearly cycles); only {len(usable)} usable",
                      "gradient boosting with lags, LSTM": f"too few points per series ({len(P)})"}
    reasons = []
    if len(usable) < MIN_MONTHS: reasons.append(f"only {len(usable)} months with {MIN_ADS}+ ads read; {MIN_MONTHS} needed")
    if out["volume_growth_first_to_last_usable_month"] > 3: reasons.append(f"ads per month grew {out['volume_growth_first_to_last_usable_month']} times because collection was expanded and older ads have expired, not because the market grew")
    if out["skills_whose_share_tracks_the_us_share_of_ads_corr_above_0.7"] > 5: reasons.append("skill shares move with the mix of sources")
    best = min(res.values(), key=lambda r: r["mase"]); naive = res["naive (last month)"]
    if best["mase"] >= naive["mase"] * 0.9: reasons.append("no model beats the naive guess by 10% or more")
    out["publishable"] = not reasons; out["reasons_not_publishable"] = reasons
    (ROOT / "reports/ml").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/ml/forecast_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("backtest_one_month_ahead", "publishable", "reasons_not_publishable", f"months_with_at_least_{MIN_ADS}_ads")}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
