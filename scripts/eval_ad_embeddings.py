"""Checks whether ad embeddings (title plus the start of the text) place similar ads close together. Usage: python scripts/eval_ad_embeddings.py
Test: 30,000 random ads with a job field (read from the title by the Phase 3 rules; the embeddings never saw it). For 1,000 query ads, the share of the
5 nearest other ads that have the same field, against picking at random. The embedding sees title and text, so it is partly an easy test; read it as a
sanity check, not as a ranking of models. Adds the result to reports/nlp/embedding_eval.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from data_platform.warehouse.load import connect  # noqa: E402

with connect() as c:
    rows = c.execute("""SELECT f.ad_key, tf.job_field, e.embedding::text FROM nlp.ad_embedding e TABLESAMPLE SYSTEM (6)
        JOIN wh.fact_job_ads f USING (ad_key) JOIN wh.title_features tf ON tf.title = f.title
        WHERE tf.job_field <> 'Not classified' LIMIT 30000""").fetchall()
df = pd.DataFrame(rows, columns=["ad_key", "field", "emb"])
X = np.array([json.loads(s) for s in df.emb], dtype=np.float32); X /= np.linalg.norm(X, axis=1, keepdims=True)
rng = np.random.default_rng(1); q = rng.choice(len(df), 1000, replace=False)
S = X[q] @ X.T; S[np.arange(len(q)), q] = -1
nn = np.argsort(-S, axis=1)[:, :5]; f = df.field.to_numpy()
same = float(np.mean([(f[nn[i]] == f[q[i]]).mean() for i in range(len(q))]))
rand = float(np.mean([(f[rng.choice(len(f), 5)] == f[q[i]]).mean() for i in range(len(q))]))
out = {"ads_in_pool": len(df), "queries": len(q), "same_field_nearest5": round(same, 3), "same_field_random": round(rand, 3)}
p = ROOT / "reports/nlp/ad_embedding_eval.json"; p.write_text(json.dumps(out, indent=1), encoding="utf-8"); print(out)
