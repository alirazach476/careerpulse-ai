# Model card: advertised pay, US, USD (`salary_us_usd`)

**What it does.** Estimates the yearly pay a US employer is likely to ADVERTISE for a similar ad, with an 80% range. It is not what people earn and not an offer.
**Intended use.** A rough guide inside the dashboard, always labelled "estimated". Not for decisions about a person's pay, hiring or negotiation.
**Training data.** 12,020 US ads with stated USD pay (hourly, monthly and daily pay made yearly with fixed factors; midpoint of the range) from 788 employers; repeats from Phase 4 counted once; AI-written ads left out. Split by employer: train 8,409 / validation 1,720 / test 1,891 ads, no employer in two parts.
**Inputs.** Job field, level, work mode, employment type, US state, 120 most common skills read from the text, number of skills, 24 numbers from the title vector. The ad description is not used, because it often contains the pay (leak). The employer is not an input.
**Compared (test employers never seen):**
| Model | MAE (USD) | RMSE (USD) | R² (USD) | R² (log pay) |
|---|---|---|---|---|
| Median of all | 45,152 | 65,402 | -0.09 | -0.01 |
| Median by field and level | 32,480 | 51,966 | 0.31 | 0.40 |
| Ridge | 31,797 | 52,341 | 0.30 | 0.50 |
| Linear quantile regression (median) | 31,925 | 52,658 | 0.29 | 0.49 |
| Random forest | 28,826 | 48,309 | 0.41 | 0.56 |
| **LightGBM (40 Optuna trials)** | **27,528** | **47,538** | **0.42** | **0.59** |
| CatBoost (15 trials) | 27,565 | 47,415 | 0.43 | 0.59 |
| XGBoost (20 trials) | 28,215 | 47,434 | 0.43 | 0.59 |
The three boosted-tree models are tied within noise (test set 1,891 ads from about 120 employers); LightGBM was kept because it won on the error that was tuned (MAE) and gives the quantile ranges.
**Range.** Quantile LightGBM at 10% and 90%, widened by 0.085 (in log pay) using the validation employers. Test coverage: 69% before widening, 79.5% after, for a 80% target. Median range is 2.3 times wide (for example 70,000 to 160,000).
**When it stays silent.** If the job field or the state has fewer than 30 training ads, the field is unknown, or the range is wider than 3 times its low end. On test, 83% of ads got an estimate (MAE 25,700, coverage 79.8%); the silent 17% had MAE 36,500.
**What drives it** (SHAP and permutation importance agree): level, job field, state, employment type, then the title vector.
**Limits and bias.**
- Only 3.5% of US ads state pay. They come more from Maryland, Illinois, Virginia, Colorado, D.C. (pay-transparency laws) than from Oregon or Indiana, and entry-level ads state pay twice as often (6.8% against 3.5%). The model describes ads that state pay.
- A typical miss is about 27,500 USD. Retail and Legal have the largest relative errors; small fields have under 50 test ads, so field-level errors are rough.
- Level and field come from title rules (Phase 3), with their own errors.
- US only. Other countries have too few labels (the next largest, the Philippines, has 190 ads); no estimate is made for them.
- 72% of the ads were posted in the second half of 2026 (the rest as far back as 2016), so the model reflects pay levels of the last months; later change will not be seen until retraining.
**Files.** `data_platform/ml/salary.py`, `reports/ml/salary_eval.json`, `data/ml/salary/model.joblib`, MLflow experiment `salary_us_usd`, registered model `salary_us_usd`.
