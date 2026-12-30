"""Checks how well role embeddings group similar jobs. Usage: python scripts/eval_embeddings.py

Test: for each sampled role, take its 5 nearest other roles. How often do they share the query role's job field
(read from the title by the Phase 3 rules, which the embeddings never saw)? Compared with TF-IDF on letter groups
and with picking at random. Writes reports/nlp/embedding_eval.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from data_platform.warehouse.load import connect  # noqa: E402


def main() -> None:
    roles = pd.read_parquet(ROOT / "data/nlp/roles.parquet")
    emb = pd.concat(pd.read_parquet(f) for f in sorted((ROOT / "data/nlp/embeddings/roles").glob("*.parquet")))
    r = roles.merge(emb, on="role")
    with connect() as c:
        f = pd.DataFrame(c.execute("""SELECT tr.role_key, tf.job_field, sum(n.ads) AS ads FROM nlp.title_role tr JOIN wh.title_features tf USING (title)
            JOIN (SELECT title, count(*) AS ads FROM wh.fact_job_ads GROUP BY 1) n USING (title) GROUP BY 1, 2""").fetchall(), columns=["role_key", "job_field", "ads"])
    top = f.sort_values("ads", ascending=False).drop_duplicates("role_key")
    r = r.merge(top[["role_key", "job_field"]], on="role_key")
    r = r[(r.job_field != "Not classified") & (r.ads >= 20)].reset_index(drop=True)
    pool = r.head(60_000).reset_index(drop=True)  # the 60,000 most common labelled roles
    vec = np.stack(pool.embedding.to_numpy()).astype(np.float32)
    rng = np.random.default_rng(7)
    q = rng.choice(len(pool), 1000, replace=False)
    field = pool.job_field.to_numpy()

    def purity(sim: np.ndarray) -> float:
        sim[np.arange(len(q)), q] = -1
        nn = np.argsort(-sim, axis=1)[:, :5]
        return float((field[nn] == field[q][:, None]).mean())

    emb_p = purity(vec[q] @ vec.T)
    from sklearn.feature_extraction.text import TfidfVectorizer

    tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=2, sublinear_tf=True).fit_transform(pool.role)
    tf_p = purity((tf[q] @ tf.T).toarray())
    share = pool.job_field.value_counts(normalize=True)
    out = {"roles_in_pool": len(pool), "queries": len(q), "same_field_embedding": round(emb_p, 3), "same_field_tfidf": round(tf_p, 3),
           "same_field_random": round(float((share**2).sum()), 3), "model": "paraphrase-multilingual-MiniLM-L12-v2"}
    (ROOT / "reports/nlp").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/nlp/embedding_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(out)
    for role in ("registered nurse", "software engineer", "accountant", "electrician", "data scientist"):
        i = pool.index[pool.role == role]
        if len(i):
            s = vec @ vec[i[0]]
            print(role, "->", [pool.role[j] for j in np.argsort(-s)[1:6]])


if __name__ == "__main__":
    main()
