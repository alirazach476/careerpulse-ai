"""Model D2: a Bayesian forecast of skill demand, tested against the same naive guess. Run: python -m data_platform.ml.forecast_bayes

Model (written out, no black box): for one skill, y_t = logit of its share of ads read in month t.
    y_t = x_t + e_t,  e_t ~ N(0, r)         (what a month shows = the true level + sampling noise)
    x_t = x_{t-1} + u_t,  u_t ~ N(0, q)     (the true level drifts like a random walk)
q and r are unknown. They get a prior (flat on a log grid from 1e-4 to 1) and the posterior over the grid is found exactly with a Kalman filter,
so there is no sampler to converge. The forecast for the next month is the mixture of the grid's one-step predictive normals, weighted by the posterior.
Two versions: "per skill" (each skill learns its own q and r) and "pooled" (q and r are shared by all 30 skills, learned from all months before the forecast month).
Protocol is the same as forecast.py: rolling origin, one month ahead, nothing after the forecast month is used. Judged by error against the naive guess and by
whether the 80% interval holds 80% of the real values. The same publishing rule applies: a forecast is shown only if the data rules pass AND the model beats naive by 10%.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np

from data_platform.ml import forecast as F

ROOT = Path(__file__).resolve().parents[2]
warnings.filterwarnings("ignore")
GRID = np.logspace(-4, 0, 13)                     # candidate values for q and r (13 x 13 = 169 pairs)
QQ, RR = np.meshgrid(GRID, GRID, indexing="ij")
QQ, RR = QQ.ravel(), RR.ravel()
LEVELS = (0.1, 0.9)                               # 80% interval


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))


def expit(x):
    return 1 / (1 + np.exp(-x))


def kalman(y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Local-level filter for every (q, r) pair at once. Returns log-likelihood per pair and the one-step-ahead predictive mean and variance for the next month."""
    m = np.full(QQ.shape, y[0]); P = np.full(QQ.shape, 1.0); ll = np.zeros(QQ.shape)   # first month sets the level, with a wide (variance 1) prior around it
    for v in y[1:]:
        Pp = P + QQ; S = Pp + RR
        ll += -0.5 * (np.log(2 * np.pi * S) + (v - m) ** 2 / S)
        K = Pp / S; m = m + K * (v - m); P = (1 - K) * Pp
    return ll, m, P + QQ + RR


def mixture(ll: np.ndarray, m: np.ndarray, var: np.ndarray, draws: int = 1500, seed: int = 0):
    w = np.exp(ll - ll.max()); w /= w.sum()
    rng = np.random.default_rng(seed); idx = rng.choice(len(w), size=draws, p=w)
    s = rng.normal(m[idx], np.sqrt(var[idx]))
    return float(np.sum(w * m)), expit(s)           # point forecast in logit space, draws on the share scale


def main() -> None:
    base, sk = F.load(); usable = base[base.read_ads >= F.MIN_ADS].month.tolist()
    ser = sk.merge(base[["month", "read_ads"]], on="month"); ser["share"] = ser.ads / ser.read_ads
    top = sk.groupby("skill").ads.sum().nlargest(30).index
    P = ser[ser.skill.isin(top) & ser.month.isin(usable)].pivot(index="month", columns="skill", values="share").sort_index()
    Y = P.to_numpy().T; Ylog = logit(Y)                # skills x months
    out: dict = {"months_with_at_least_8000_ads": len(usable), "months_needed_for_yearly_pattern": F.MIN_MONTHS, "model": "Bayesian local level on logit(share); grid posterior over drift and noise variance (169 pairs); Kalman filter"}
    start = 4; rec = {k: [] for k in ("naive", "per_skill", "pooled")}; actual = []; scale = []; cover = {k: [] for k in rec}; width = {k: [] for k in rec}; wis = {k: [] for k in rec}
    for t in range(start, Y.shape[1]):
        pooled_ll = sum(kalman(Ylog[i, :t])[0] for i in range(Y.shape[0]))   # shared q, r: product of all skills' likelihoods, months before t only
        for i in range(Y.shape[0]):
            h = Y[i, :t]; a = Y[i, t]; actual.append(a); scale.append(np.mean(np.abs(np.diff(h))) or 1e-9)
            # naive: last month, interval from the past one-month changes of this same skill (empirical, fair baseline)
            d = np.diff(h); lo_n, hi_n = h[-1] + np.quantile(d, LEVELS[0]), h[-1] + np.quantile(d, LEVELS[1])
            rec["naive"].append(h[-1] - a); cover["naive"].append(lo_n <= a <= hi_n); width["naive"].append(hi_n - lo_n)
            wis["naive"].append((hi_n - lo_n) + (2 / 0.2) * (max(lo_n - a, 0) + max(a - hi_n, 0)))
            ll_i, m, var = kalman(Ylog[i, :t])
            for name, ll in (("per_skill", ll_i), ("pooled", pooled_ll)):
                pm, dr = mixture(ll, m, var, seed=i * 100 + t)
                lo, hi = np.quantile(dr, LEVELS)
                rec[name].append(float(expit(pm)) - a); cover[name].append(bool(lo <= a <= hi)); width[name].append(float(hi - lo))
                wis[name].append(float((hi - lo) + (2 / 0.2) * (max(lo - a, 0) + max(a - hi, 0))))
    a = np.array(actual); sc = np.array(scale); res = {}
    for k, e in rec.items():
        e = np.array(e)
        res[k] = {"forecasts": int(len(e)), "mae_share_points": round(float(np.abs(e).mean() * 100), 3), "rmse_share_points": round(float(np.sqrt((e ** 2).mean()) * 100), 3), "mase": round(float((np.abs(e) / sc).mean()), 3),
                  "interval_80_coverage": round(float(np.mean(cover[k])), 3), "interval_80_mean_width_share_points": round(float(np.mean(width[k]) * 100), 3), "interval_score": round(float(np.mean(wis[k]) * 100), 3)}
    out["backtest_one_month_ahead"] = res
    out["notes"] = ["'naive' interval: last month plus the 10th and 90th percentile of that skill's own past one-month changes.", "Interval score: width plus a penalty for misses (lower is better).",
                    "Coverage is judged on 240 forecasts that overlap in time and skills, so the figure is rough (about +-0.05)."]
    reasons = []
    if len(usable) < F.MIN_MONTHS: reasons.append(f"only {len(usable)} months with {F.MIN_ADS}+ ads read; {F.MIN_MONTHS} needed")
    old = json.loads((ROOT / "reports/ml/forecast_eval.json").read_text(encoding="utf-8"))
    if old.get("volume_growth_first_to_last_usable_month", 0) > 3: reasons.append(f"ads per month grew {old['volume_growth_first_to_last_usable_month']} times because collection was expanded and older ads have expired, not because the market grew")
    best = min(("per_skill", "pooled"), key=lambda k: res[k]["mase"])
    out["best_bayesian_version"] = best
    out["mase_vs_naive_ratio"] = round(res[best]["mase"] / res["naive"]["mase"], 3)
    if res[best]["mase"] >= res["naive"]["mase"] * 0.9: reasons.append("the Bayesian model does not beat the naive guess by 10% or more")
    if not 0.7 <= res[best]["interval_80_coverage"] <= 0.9: reasons.append(f"its 80% interval holds {res[best]['interval_80_coverage'] * 100:.0f}% of real values, not about 80%")
    out["publishable"] = not reasons; out["reasons_not_publishable"] = reasons
    (ROOT / "reports/ml/forecast_bayes_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main())
