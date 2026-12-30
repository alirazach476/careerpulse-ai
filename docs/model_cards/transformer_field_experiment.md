# Experiment card: fine-tuned transformer for job field (NOT USED)

**Question.** Does fine-tuning the multilingual MiniLM transformer (the same model used for the Phase 4 vectors) read the job field from the description better than the linear SVM on word counts?
**Setup.** Same data, labels, title removal and test employers as the SVM (`data_platform/ml/finetune.py`). Trained on 50,000 ads, one pass, first 128 tokens, batch 32, learning rate 5e-5, balanced class weights, full precision on a 4 GB laptop GPU (18 minutes). 26,756 test ads from employers never seen.
**Result.** No.
| Model | Accuracy | Macro F1 | Weighted F1 |
|---|---|---|---|
| Linear SVM on 250,000 word features | 0.669 | 0.625 | 0.668 |
| Fine-tuned MiniLM, 1 pass over 50,000 ads | 0.443 | 0.398 | 0.431 |
Worst class: Management and consulting (F1 0.05). Best: Healthcare 0.80.
**Reading.** This is one small run, not the best a transformer can do: more passes, all 124,000 training ads, 256 tokens or a larger model would likely close part of the gap, but each costs hours on this GPU, and the SVM is already at a level the label noise (the title rules) limits. The SVM stays in use. Nothing from this run is served; the weights are in `data/ml/transformer_field/` and the run is in MLflow experiment `classification`.
