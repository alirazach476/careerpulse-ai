"""Fine-tunes the multilingual MiniLM transformer to read the job field from the description. Run: python -m data_platform.ml.finetune

Same data, labels, title removal and employer split as classify.py, so the score is comparable to the linear SVM. Training uses 50,000 ads and one pass
(a 4 GB laptop GPU in full precision: half precision was 4 times slower on this card, see Phase 4). The first 128 tokens of the description are read.
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from data_platform.ml import data as D
from data_platform.ml import track
from data_platform.ml.classify import SEED, scores

ROOT = Path(__file__).resolve().parents[2]
BASE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
N_TRAIN, BATCH, LR, MAXLEN = 50000, 32, 5e-5, 128
warnings.filterwarnings("ignore")


def encode(tok, texts):
    return tok(list(texts), truncation=True, max_length=MAXLEN, padding=True, return_tensors="pt")


def predict(model, tok, texts, dev, bs=128):
    model.eval(); out = []
    with torch.no_grad():
        for i in range(0, len(texts), bs):
            b = {k: v.to(dev) for k, v in encode(tok, texts[i:i + bs]).items()}
            out.append(model(**b).logits.argmax(-1).cpu().numpy())
    return np.concatenate(out)


def main() -> None:
    track.start("classification")
    d = pd.read_parquet(ROOT / "data/ml/cls_set.parquet").reset_index(drop=True)
    side_all = D.group_split(d.employer, SEED); f = (d.job_field != "Not classified").to_numpy()
    df = d[f].reset_index(drop=True); side = side_all[f]
    labels = sorted(df.job_field.unique()); idx = {c: i for i, c in enumerate(labels)}
    y = df.job_field.map(idx).to_numpy()
    tr = np.flatnonzero(side == 0); te = np.flatnonzero(side == 2)
    rng = np.random.default_rng(SEED); tr = rng.choice(tr, N_TRAIN, replace=False)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(BASE); model = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=len(labels)).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    steps = len(tr) // BATCH; sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 100) * max(0.0, 1 - s / steps))
    w = torch.tensor(len(y[tr]) / (len(labels) * np.bincount(y[tr], minlength=len(labels))), dtype=torch.float32, device=dev).clamp(max=5)  # balanced classes, as in the SVM
    lossf = torch.nn.CrossEntropyLoss(weight=w); t0 = time.time(); model.train()
    txt = df.text.to_numpy()
    with mlflow.start_run(run_name="transformer: multilingual MiniLM fine-tuned (job_field)"):
        mlflow.log_params({"base": BASE, "train_ads": N_TRAIN, "batch": BATCH, "lr": LR, "max_tokens": MAXLEN, "epochs": 1, "device": dev})
        order = rng.permutation(tr)
        for s in range(steps):
            ii = order[s * BATCH:(s + 1) * BATCH]; b = {k: v.to(dev) for k, v in encode(tok, txt[ii]).items()}
            loss = lossf(model(**b).logits, torch.tensor(y[ii], device=dev)); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step(); opt.zero_grad()
            if s % 100 == 0:
                print(f"step {s}/{steps} loss {loss.item():.3f} ({time.time() - t0:.0f}s)", flush=True); mlflow.log_metric("train_loss", float(loss.item()), step=s)
        pred = predict(model, tok, txt[te], dev)
        r = scores(df.job_field.to_numpy()[te], np.array(labels)[pred], labels)
        mlflow.log_metrics(r)
    pr, rc, f1, sup = precision_recall_fscore_support(y[te], pred, labels=range(len(labels)), zero_division=0)
    svm = json.loads((ROOT / "reports/ml/classification_eval.json").read_text())["job_field"]["models"]["linear SVM, balanced classes (tuned C)"]
    out = {"model": BASE, "train_ads": N_TRAIN, "epochs": 1, "test_ads": int(len(te)), "minutes": round((time.time() - t0) / 60, 1), "transformer": r,
           "linear_svm_same_test": {k: v for k, v in svm.items() if k != "params"}, "accuracy_check": round(float(accuracy_score(y[te], pred)), 3),
           "per_class_f1": {c: round(float(v), 3) for c, v in zip(labels, f1)}}
    (ROOT / "reports/ml/transformer_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    model.save_pretrained(ROOT / "data/ml/transformer_field"); tok.save_pretrained(ROOT / "data/ml/transformer_field")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main())
