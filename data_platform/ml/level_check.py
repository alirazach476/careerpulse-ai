"""Checks two things about the seniority model. Run: python -m data_platform.ml.level_check
1. Leak test: the description often repeats the level word of the title ("As a Senior Engineer ..."). Retrain with all level words removed from the text and see what is left.
2. Hand check: 30 test ads where the rules and the model disagree were read by one person (the assistant) and sorted by who is right (written in HAND below, from reading data/ml/disagreements.json)."""
import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

from data_platform.ml import data as D
from data_platform.ml.classify import SEED, scores, years_features

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
LEVEL_WORDS = re.compile(r"(?i)\b(senior|sr|junior|jr|entry[- ]level|intern(ship)?s?|trainee|apprentice|graduate|director|head of|vice president|vp|avp|chief|president|principal|lead|manager|supervisor|executive|associate|staff|officer)\b")
HAND = {"job_field": {"rule_clearly_right": 10, "model_clearly_right": 4, "both_defensible": 14, "neither": 2},
        "job_level": {"rule_clearly_right": 16, "model_clearly_right": 0, "both_defensible": 14, "neither": 0}}


def main() -> None:
    d = pd.read_parquet(ROOT / "data/ml/cls_set.parquet"); d = d[d.job_level != "Not stated"].reset_index(drop=True)
    side = D.group_split(d.employer, SEED); tr, te = side == 0, side == 2
    res = {}
    for name, txt in (("description as is", d.text), ("level words removed", d.text.map(lambda t: LEVEL_WORDS.sub(" ", t)))):
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_df=0.6, max_features=250000, sublinear_tf=True, dtype=np.float32)
        X = sp.hstack([vec.fit_transform(txt), years_features(txt)]).tocsr()
        m = LinearSVC(C=0.168, class_weight="balanced").fit(X[tr], d.job_level[tr]); res[name] = scores(d.job_level[te], m.predict(X[te]), sorted(set(d.job_level)))
        print(name, res[name], flush=True)
    out = {"leak_test_job_level": res, "hand_check_of_30_disagreements": HAND, "note": "one reader; sorted from title, rule label, model label and the first 300 characters of the text"}
    (ROOT / "reports/ml/classification_checks.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
