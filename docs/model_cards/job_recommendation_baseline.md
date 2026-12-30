# Model card: job recommendation baseline (content based)

**What it does.** Ranks open ads for a profile (skills, country, level, work mode) by: share of the ad's required skills the profile has (0.45), preferred skills (0.10), text meaning similarity (0.30), level fit (0.10), work-mode fit (0.05); other countries are filtered out. Each result lists matched skills and missing required skills.
**Not built.** Collaborative filtering and learned ranking (no click or saved-job data exist), cross-encoder re-ranking (needs relevance labels), education and experience-years fit (the text parser does not give them reliably).
**Evaluation (proxy, no user data).** 400 queries from a pool of 120,000 open US ads. The profile is the skill list of one real ad; "relevant" is another employer's ad with the same job field (broad) or the same role (strict). It shows whether similar work is found, not what a person would choose. Weights were fixed before the run.
| System | Same field: P@10 | NDCG@10 | MRR | Same role: P@10 | Distinct roles in top 10 |
|---|---|---|---|---|---|
| Random | 0.075 | 0.079 | 0.199 | 0.000 | 0.997 |
| Skills only | 0.196 | 0.200 | 0.345 | 0.002 | 0.947 |
| Meaning only | 0.215 | 0.221 | 0.345 | 0.003 | 0.881 |
| Skills + meaning | 0.230 | 0.232 | 0.370 | 0.003 | 0.935 |
| **All signals** | **0.238** | **0.238** | **0.375** | **0.004** | 0.919 |
About 3 times better than random at landing in the right field, but only about 1 in 4 of the top 10 is in the same field, and the strict same-role score is near zero. Coverage: the top 10 lists reach 2.5% of the pool over 400 queries. Treat it as a baseline to beat, not a product.
**Limits.** Skills read from text are often generic ("communication"), which blurs matches; English only; "same role" uses fine-grained role names, so almost no pair matches; the proxy rewards field, not fit.
**Files.** `data_platform/ml/recommend.py`, `reports/ml/recommendation_eval.json` (includes 3 worked examples), MLflow experiment `recommendation`.
