# Model card: skill demand forecast (NOT PUBLISHED)

**Decision: no forecast is shown.** The check in `data_platform/ml/forecast.py` refuses, and the dashboard must not show one.
**Why (measured).**
- Only 12 months have 8,000 or more ads read; two yearly cycles (24) are needed for seasonal models.
- Ads per month grew 19.6 times from March to December 2026 because collection was expanded and older ads have expired, not because the market grew. Shares of ads that name a skill therefore describe a changing mix of sources.
- One-month-ahead backtest on the 30 most named skills (240 forecasts per model; rolling origin; error in share points, MASE below 1 means better than the average one-step change):
| Model | MAE | WAPE | MASE |
|---|---|---|---|
| Naive (last month) | 1.14 | 0.074 | 1.38 |
| Mean of last 3 months | 1.44 | 0.093 | 1.72 |
| Exponential smoothing | 1.26 | 0.082 | 1.47 |
| ARIMA(1,1,0) | 1.23 | 0.080 | 1.43 |
No model beats the naive guess. The naive guess is itself no better than the average monthly change (MASE above 1).
**Bayesian version (Phase 10, `data_platform/ml/forecast_bayes.py`, report `reports/ml/forecast_bayes_eval.json`).** A local-level model on the logit of each skill's share, with the drift and noise variances given a prior and the posterior found exactly on a 13 x 13 grid with a Kalman filter. Two versions: each skill alone, and one shared across the 30 skills (learned only from months before the forecast month). Same 240 forecasts, same protocol:
| Model | MAE | MASE | 80% interval holds | Interval score (lower is better) |
|---|---|---|---|---|
| Naive (last month; interval from the skill's own past changes) | 1.14 | 1.38 | 52% | 6.98 |
| Bayesian, each skill alone | 1.26 | 1.50 | 78% | 5.89 |
| Bayesian, shared variances | 1.24 | 1.48 | 74% | 5.58 |
The Bayesian point forecast is slightly worse than naive (MASE ratio 1.08), so it does not pass the rule "beat naive by 10%". What it does better is the uncertainty: its 80% interval holds 74 to 78% of real values, while the naive guess's interval holds only 52%. That is a measured gain in honesty about the range, not a better forecast, and with 12 months it does not change the decision: still no forecast is shown.

**Not run:** SARIMA, Prophet, seasonal naive (need 24 months), gradient boosting with lags and LSTM (too few points).
**When to retry.** After at least 24 months of steady collection (same sources, steady volume), using the same script; it will publish only if the checks pass.
