"""Models B and C: job field and seniority read from the ad DESCRIPTION. Run: python -m data_platform.ml.classify

The labels are the Phase 3 title rules (job field, level). A model that also saw the title would only learn those rules back, so the title text
is taken out of the description and not used. What the score means: how well the description alone agrees with the title rules, on employers the
model never saw. It is agreement with rules, not proof of correct labels; the hand check in the report says who is right when they disagree.
Level labels exist only for ads whose title states a level ("Not stated" is 58%); model guesses for the others are marked model_inferred.
"""
from __future__ import annotations

import json
import re
import sys
import warnings
from pathlib import Path

import joblib
import mlflow
import numpy as np
import optuna
import pandas as pd
import scipy.sparse as sp
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.naive_bayes import ComplementNB
from sklearn.svm import LinearSVC

from data_platform.ml import data as D
from data_platform.ml import track

ROOT = Path(__file__).resolve().parents[2]
SEED = 42
warnings.filterwarnings("ignore")
optuna.logging.set_verbosity(optuna.logging.WARNING)
YEARS = re.compile(r"(?i)(\d{1,2})\s*(?:\+|-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b")


def years_features(texts) -> sp.csr_matrix:
    """Years of experience asked for in the text (lowest number named): none, 0-1, 2-3, 4-6, 7+."""
    rows = []
    for t in texts:
        ys = [int(m.group(1)) for m in YEARS.finditer(t) if int(m.group(1)) <= 30]
        y = min(ys) if ys else None
        rows.append([y is None, y is not None and y <= 1, y is not None and 2 <= y <= 3, y is not None and 4 <= y <= 6, y is not None and y >= 7])
    return sp.csr_matrix(np.array(rows, dtype=np.float32))


def scores(y, p, labels) -> dict:
    pr, rc, f1, _ = precision_recall_fscore_support(y, p, labels=labels, average="macro", zero_division=0)
    _, _, wf, _ = precision_recall_fscore_support(y, p, labels=labels, average="weighted", zero_division=0)
    return {"accuracy": round(float(accuracy_score(y, p)), 3), "macro_precision": round(float(pr), 3), "macro_recall": round(float(rc), 3), "macro_f1": round(float(f1), 3), "weighted_f1": round(float(wf), 3)}


def run_task(name, df, target, extra, side, out, keep):
    """df rows with a label; side 0/1/2 = train/validation/test by employer."""
    y = df[target].to_numpy(); labels = sorted(set(y)); tr, va, te = side == 0, side == 1, side == 2
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_df=0.6, max_features=250000, sublinear_tf=True, dtype=np.float32, lowercase=True)
    Xt = vec.fit_transform(df.text[tr]); X = sp.hstack([vec.transform(df.text), extra]).tocsr(); Xt = X[tr]
    res = {}
    def record(label, params, model):
        p = model.predict(X[te]); r = scores(y[te], p, labels); res[label] = r | {"params": params}
        with mlflow.start_run(run_name=f"{name}: {label}"):
            mlflow.log_params({k: str(v) for k, v in params.items()}); mlflow.log_metrics(r)
        print(name, label, r, flush=True); return p
    record("majority class", {}, DummyClassifier(strategy="most_frequent").fit(Xt, y[tr]))
    record("complement naive Bayes", {"alpha": 0.3}, ComplementNB(alpha=0.3).fit(Xt, y[tr]))
    sub = np.flatnonzero(tr)[:60000]
    def objective(t):
        m = LinearSVC(C=t.suggest_float("C", 0.03, 3.0, log=True), class_weight="balanced").fit(X[sub], y[sub])
        return scores(y[va], m.predict(X[va]), labels)["macro_f1"]
    st = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=SEED)); st.optimize(objective, n_trials=6)
    C = st.best_params["C"]
    m = LinearSVC(C=C, class_weight="balanced").fit(Xt, y[tr]); p = record("linear SVM, balanced classes (tuned C)", {"C": round(C, 3), "optuna_trials": 6}, m)
    m_plain = LinearSVC(C=C).fit(Xt, y[tr]); record("linear SVM, plain classes", {"C": round(C, 3)}, m_plain)
    cm = confusion_matrix(y[te], p, labels=labels)
    pr, rc, f1, sup = precision_recall_fscore_support(y[te], p, labels=labels, zero_division=0)
    out[name] = {"rows": int(len(df)), "employers": int(df.employer.nunique()), "split_rows": {"train": int(tr.sum()), "validation": int(va.sum()), "test": int(te.sum())}, "classes": labels,
                 "models": res, "chosen": "linear SVM, balanced classes (tuned C)",
                 "per_class_test": {c: {"precision": round(float(a), 3), "recall": round(float(b), 3), "f1": round(float(c_), 3), "support": int(s)} for c, a, b, c_, s in zip(labels, pr, rc, f1, sup)},
                 "confusion_matrix_test": {"rows_are_rule_labels": labels, "columns_are_predictions": labels, "counts": cm.tolist()}}
    # top words per class, for explaining the model
    names = np.array(list(vec.get_feature_names_out()) + ["years:none", "years:0-1", "years:2-3", "years:4-6", "years:7+"])
    out[name]["top_words"] = {c: names[np.argsort(-m.coef_[i])[:12]].tolist() for i, c in enumerate(m.classes_)} if len(labels) > 2 else {}
    # test rows where model and rule disagree (for the hand check)
    dis = df[te].assign(pred=p)[p != y[te]]
    keep[name] = (vec, m, dis)
    return vec, m


def main() -> None:
    track.start("classification")
    cache = ROOT / "data/ml/cls_set.parquet"; cache.parent.mkdir(parents=True, exist_ok=True)
    if cache.exists():
        d = pd.read_parquet(cache)
    else:
        d = D.classification_set(); d.to_parquet(cache)
    d = d.reset_index(drop=True); side_all = D.group_split(d.employer, SEED)
    out: dict = {"ads_in_sample": len(d), "note": "description only, title text removed; labels are the Phase 3 title rules; employers in the test set never appear in training"}
    keep: dict = {}
    # Model B: job field (rows the rules could classify)
    f = d.job_field != "Not classified"
    dfF = d[f].reset_index(drop=True); run_task("job_field", dfF, "job_field", sp.csr_matrix((len(dfF), 0), dtype=np.float32), side_all[f.to_numpy()], out, keep)
    # Model C: seniority (rows whose title states a level)
    g = d.job_level != "Not stated"
    dfL = d[g].reset_index(drop=True); run_task("job_level", dfL, "job_level", years_features(dfL.text), side_all[g.to_numpy()], out, keep)
    # disagreements for a hand check
    rng = np.random.default_rng(SEED); samples = {}
    for k, (_, _, dis) in keep.items():
        idx = rng.choice(len(dis), min(30, len(dis)), replace=False); samples[k] = dis.iloc[idx][["title", "pred", "text"]].assign(rule=dis.iloc[idx][k]).assign(text=lambda x: x.text.str[:300]).to_dict("records")
    (ROOT / "data/ml").mkdir(exist_ok=True); (ROOT / "data/ml/disagreements.json").write_text(json.dumps(samples, ensure_ascii=False, indent=1), encoding="utf-8")
    # model-inferred levels for ads whose title states no level: share by predicted class
    vec, m, _ = keep["job_level"]; ns = d[~g]
    Xn = sp.hstack([vec.transform(ns.text), years_features(ns.text)]).tocsr(); pn = m.predict(Xn)
    out["job_level"]["model_inferred_for_unstated"] = {"ads": int(len(ns)), "share_by_predicted_level": {k: round(float(v), 3) for k, v in pd.Series(pn).value_counts(normalize=True).items()}, "label": "model_inferred, never shown as stated"}
    joblib.dump({k: (v[0], v[1]) for k, v in keep.items()}, ROOT / "data/ml/classifiers.joblib")
    with mlflow.start_run(run_name="classifiers final"):
        mlflow.log_artifact(str(ROOT / "data/ml/classifiers.joblib")); run = mlflow.active_run().info
    out["registered_models"] = {n: track.register(n, run.run_id, run.artifact_uri + "/classifiers.joblib") for n in ("job_field_classifier", "job_level_classifier")}
    (ROOT / "reports/ml").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/ml/classification_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("written reports/ml/classification_eval.json")


if __name__ == "__main__":
    sys.exit(main())
