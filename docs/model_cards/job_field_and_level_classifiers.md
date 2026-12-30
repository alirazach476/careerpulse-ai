# Model card: job field and seniority from the description (`job_field_classifier`, `job_level_classifier`)

**What they do.** Guess the job field (22 groups) or the seniority (5 groups) of an ad from its description alone. Guesses are marked `model_inferred` and never shown as stated by the employer.
**Intended use.** Fill the gap where the title rules say "Not classified" (14% of ads) or "Not stated" (58% of ads), and to check the title rules.
**Training data.** A random 25% of employer-written ads (204,721), repeats counted once. Labels are the Phase 3 title rules. The title text is cut out of the description and never used. Split by employer: the test set holds employers the model never saw (job field: 176,531 labelled ads from 22,628 employers; level: 85,324 from 11,869).
**Model.** TF-IDF of words and word pairs (up to 250,000) with a linear SVM, classes balanced; C tuned with Optuna (6 trials). The level model also gets years of experience named in the text (none, 0-1, 2-3, 4-6, 7+).
**Results on test employers:**
| Task | Model | Accuracy | Macro F1 | Weighted F1 |
|---|---|---|---|---|
| Job field | most common class | 0.116 | 0.010 | 0.024 |
| | complement naive Bayes | 0.592 | 0.497 | 0.570 |
| | **linear SVM, balanced** | **0.669** | **0.625** | **0.668** |
| | linear SVM, plain | 0.670 | 0.621 | 0.666 |
| Seniority | most common class | 0.495 | 0.132 | 0.328 |
| | complement naive Bayes | 0.634 | 0.516 | 0.629 |
| | **linear SVM, balanced** | **0.752** | **0.698** | **0.752** |
| | linear SVM, plain | 0.752 | 0.647 | 0.745 |
Best fields by F1: Healthcare 0.85, Human resources 0.79; worst: Social care 0.40, Administration 0.43, Science and farming 0.45. Seniority: Intern 0.84, Manager or lead 0.79, Senior 0.73, Director 0.67, Entry level 0.47 (only 1,828 labelled). Confusion matrices and per-class scores are in `reports/ml/classification_eval.json`.
**Two checks (`reports/ml/classification_checks.json`).**
- Leak test: descriptions repeat the title's level word. With all level words removed the level model falls from macro F1 0.68 to 0.61, so most of the skill stays but the headline number is a little generous.
- Hand check of 30 disagreements per task (one reader): job field: rule clearly right 10, model clearly right 4, both defensible 14, neither 2. Seniority: rule right 16, both defensible 14, model right 0. So the "errors" are partly the title rules being wrong or the text being ambiguous, and the seniority model never beats an explicit title.
**Limits.**
- The score is agreement with rules, not with the truth. In the hand check of 30 job-field disagreements the model was clearly right in 4 (the rules clearly wrong in about 1 of 8), the rules in 10; the rest were open.
- Seniority classes are those of the rules (intern, entry, senior, manager or lead, director); "junior" and "mid-level" as in the spec do not exist in the labels. "Entry level" is weak.
- Non-English ads are read less well (the vocabulary is mostly English).
- Model guesses for the 58% of ads with no level in the title: 50% manager or lead, 30% senior, 8% intern, 7.5% entry, 5% director. Not validated against any truth.
**Files.** `data_platform/ml/classify.py`, `level_check.py`, MLflow experiment `classification`, registered models `job_field_classifier`, `job_level_classifier`.
