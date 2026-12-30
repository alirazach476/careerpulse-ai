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
**Not run:** SARIMA, Prophet, seasonal naive (need 24 months), gradient boosting with lags and LSTM (too few points).
**When to retry.** After at least 24 months of steady collection (same sources, steady volume), using the same script; it will publish only if the checks pass.
