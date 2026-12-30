# Card: role clusters and records to review

## Role clusters (`data_platform/ml/cluster.py`, `reports/ml/cluster_eval.json`)
**What.** The 3,938 roles with at least 20 ads (365,216 ads) grouped by title vector (50 numbers after PCA). For exploring only, not an occupation list.
**Compared.** K-means with 15, 25, 40 and 60 clusters; HDBSCAN.
| Method | Agreement with job field (AMI) | Silhouette | Note |
|---|---|---|---|
| K-means 15 / 25 / 40 / 60 | 0.39 / 0.41 / 0.43 / 0.43 | 0.08 to 0.11 | AMI still rises at 60, so the best k was not found; silhouette is low for all (clusters overlap) |
| HDBSCAN | 0.04 | | 2 clusters and 58% of roles unassigned: not usable on these vectors |
**Chosen:** k-means with 60 clusters (highest agreement with the job field, which the clustering never saw; the largest tried, so a bigger k might do better). Stability: adjusted Rand index between runs on random 80% samples averages 0.58 (lowest 0.56), which is moderate. The average cluster is 69% one job field.
**Readable examples.** Cluster 1: software engineers (94% Software and IT); cluster 2: account executives (97% Sales). Weak examples: a cluster of generic "manager" titles (39% unclassified), a cluster of interns and seasonal roles (65% unclassified), and a cluster mixing housekeepers and caregivers in several languages.
**Not done.** BERTopic, hierarchical clustering. "Emerging categories" need history over time, which we do not have (see the forecast card).

## Records to review (`data_platform/ml/anomaly.py`, `reports/ml/anomaly_report.json`)
**Meaning.** Each flag says "look at this". None is a verdict that an ad is fake, a scam or wrong. No labelled anomalies exist, so there is no accuracy figure.
**Pay.** Of 12,020 US pay ads: 159 are over 4 robust standard deviations from the median of their field and level (groups under 30 ads are skipped: 733 ads); an Isolation Forest flags 104 (1%); 13 are flagged by both. Most extreme examples I looked at are likely pay-period or commission quirks (for example 8,100 USD a year for an audio engineer, 165,000 for a car sales associate), which is why they are for review, not removal.
**Repeats.** Employers with the highest repeat share (50+ ads): Private Equity Insights 64% (687 ads), Intelcom 51%, Eastern Cape Department of Health 51%.
**Incomplete.** 26,608 of 824,620 ads read have under 300 characters of text; 27,337 English ads have no skill read; 25,777 are both short and without skills.
**Collection.** Datasets whose month jumped to over 5 times the average of the three months before: France open data (12,356 against 1,112), Taiwan open data, Global, France employer ads. They probably reflect our own collection expansions rather than market behaviour; I did not check this against the ingestion logs.
