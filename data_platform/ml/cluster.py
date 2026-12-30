"""Model F: occupational clusters from role vectors. Run: python -m data_platform.ml.cluster

Roles with at least 20 ads (from Phase 4) are grouped by their title vectors. K-means (k from 15 to 60, silhouette on a sample) and HDBSCAN are compared.
Checks: stability (adjusted Rand index between runs on random 80% samples), agreement with the Phase 3 job field (which the clustering never saw), and a readable
label per cluster from its most frequent roles. Clusters are a way to explore, not an official occupation list.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_mutual_info_score, adjusted_rand_score, silhouette_score

from data_platform.ml import track
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
SEED = 42
warnings.filterwarnings("ignore")


def main() -> None:
    track.start("clustering")
    with connect() as c:
        rows = c.execute("""SELECT tr.role_key, count(*) AS ads, mode() WITHIN GROUP (ORDER BY tf.job_field) AS field, min(f.title) AS example, e.embedding::text
            FROM wh.fact_job_ads f JOIN nlp.title_role tr ON tr.title = f.title JOIN wh.title_features tf ON tf.title = f.title JOIN nlp.role_embedding e ON e.role_key = tr.role_key
            WHERE f.record_type <> 'ai_profile' AND f.text_origin = 'employer' GROUP BY tr.role_key, e.embedding HAVING count(*) >= 20""").fetchall()
    d = pd.DataFrame(rows, columns=["role", "ads", "field", "example", "vec"])
    X = np.array([json.loads(v) for v in d.vec], dtype=np.float32); X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
    Xp = PCA(50, random_state=SEED).fit_transform(X)
    print(len(d), "roles", flush=True)
    rng = np.random.default_rng(SEED); samp = rng.choice(len(d), min(6000, len(d)), replace=False)
    out: dict = {"roles": len(d), "ads_covered": int(d.ads.sum()), "kmeans": {}}
    best = (-1.0, 0)
    for k in (15, 25, 40, 60):
        lab = KMeans(k, n_init=3, random_state=SEED).fit_predict(Xp)
        sil = float(silhouette_score(Xp[samp], lab[samp])); ami = float(adjusted_mutual_info_score(d.field, lab))
        out["kmeans"][k] = {"silhouette": round(sil, 3), "agreement_with_job_field_AMI": round(ami, 3)}
        with mlflow.start_run(run_name=f"kmeans k={k}"):
            mlflow.log_params({"k": k}); mlflow.log_metrics({"silhouette": sil, "ami_job_field": ami})
        print(k, out["kmeans"][k], flush=True)
        if ami > best[0]: best = (ami, k)
    k = best[1]  # chosen by agreement with the job field, not by silhouette (silhouette on text vectors is low everywhere and favours tiny k)
    km = KMeans(k, n_init=5, random_state=SEED).fit(Xp); lab = km.labels_
    aris = []
    for s in range(5):
        r = np.random.default_rng(s); a = r.choice(len(d), int(0.8 * len(d)), replace=False)
        l2 = KMeans(k, n_init=3, random_state=100 + s).fit(Xp[a]).predict(Xp[a]); aris.append(adjusted_rand_score(lab[a], l2))
    out["chosen_k"] = k; out["stability_ari_mean"] = round(float(np.mean(aris)), 3); out["stability_ari_min"] = round(float(np.min(aris)), 3)
    import hdbscan
    hd = hdbscan.HDBSCAN(min_cluster_size=40, min_samples=10, metric="euclidean").fit(Xp)
    hl = hd.labels_; out["hdbscan"] = {"clusters": int(hl.max() + 1), "share_of_roles_unassigned": round(float((hl < 0).mean()), 3),
                                       "agreement_with_job_field_AMI": round(float(adjusted_mutual_info_score(d.field, hl)), 3)}
    d["cluster"] = lab
    cl = []
    for c_, g in d.groupby("cluster"):
        top = g.nlargest(6, "ads"); fld = g.groupby("field").ads.sum().sort_values(ascending=False)
        cl.append({"cluster": int(c_), "roles": int(len(g)), "ads": int(g.ads.sum()), "main_field": fld.index[0], "main_field_share_of_ads": round(float(fld.iloc[0] / fld.sum()), 2), "top_roles": top.example.tolist()})
    out["clusters"] = sorted(cl, key=lambda x: -x["ads"])
    out["mean_main_field_share"] = round(float(np.average([c_["main_field_share_of_ads"] for c_ in cl], weights=[c_["ads"] for c_ in cl])), 3)
    with mlflow.start_run(run_name="final"):
        mlflow.log_params({"k": k}); mlflow.log_metrics({"stability_ari_mean": out["stability_ari_mean"], "mean_main_field_share": out["mean_main_field_share"]})
    (ROOT / "reports/ml").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/ml/cluster_eval.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    d[["role", "cluster"]].to_parquet(ROOT / "data/ml/role_clusters.parquet")
    print(json.dumps({k_: out[k_] for k_ in ("chosen_k", "stability_ari_mean", "hdbscan", "mean_main_field_share")}))


if __name__ == "__main__":
    sys.exit(main())
