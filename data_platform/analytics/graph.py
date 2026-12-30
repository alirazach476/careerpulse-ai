"""Skill graph and career-transition graph. Usage: python -m data_platform.analytics.graph

Skill graph: skills that appear in the same ads, scored with lift and normalised pointwise mutual information (NPMI), grouped into clusters by modularity.
Role graph: roles whose skill profiles are alike (cosine on skill shares, down-weighting skills that nearly every ad names).
Important: a neighbour role means "asks for a similar set of skills". It is NOT an observed career move: the data holds no records of people changing jobs.
Writes wh.skill_edge, wh.skill_cluster, wh.role_neighbor and reports/graph/graph_eval.json.
"""
from __future__ import annotations

import json
import math
import time
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
from scipy import sparse

from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
MIN_TOGETHER, MIN_NPMI, PER_SKILL, K_NEIGHBORS = 100, 0.05, 30, 12


def load_ads(conn) -> tuple[sparse.csr_matrix, np.ndarray]:
    """ads x skills (0/1) for unique, employer-written ads
    skill ids in column order"""
    rows, cols, ad_index = [], [], {}
    with conn.cursor(name="adskills") as cur:   # server-side cursor: millions of rows never sit in memory twice
        cur.itersize = 200_000
        cur.execute("""SELECT s.ad_key, s.skill_id FROM nlp.ad_skill s JOIN wh.fact_job_ads f USING (ad_key) LEFT JOIN nlp.dup d USING (ad_key)
                       WHERE f.record_type <> 'ai_profile' AND f.text_origin = 'employer' AND coalesce(d.is_kept, true)""")
        for ad, sk in cur:
            rows.append(ad_index.setdefault(ad, len(ad_index)))
            cols.append(sk)
    ids = np.array(sorted(set(cols)))
    col_of = {s: i for i, s in enumerate(ids)}
    X = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, [col_of[c] for c in cols])), shape=(len(ad_index), len(ids)))
    X.data[:] = 1
    return X, ids


def skill_graph(X: sparse.csr_matrix, ids: np.ndarray, names: dict[int, str], cats: dict[int, str]) -> tuple[list[tuple], dict[int, int], dict]:
    n = X.shape[0]
    df = np.asarray(X.sum(axis=0)).ravel()
    C = (X.T @ X).toarray()
    edges = []
    for i in range(len(ids)):
        cand = []
        for j in range(len(ids)):
            t = C[i, j]
            if i == j or t < MIN_TOGETHER:
                continue
            p_ij, p_i, p_j = t / n, df[i] / n, df[j] / n
            lift = p_ij / (p_i * p_j)
            npmi = math.log(lift) / -math.log(p_ij)
            if npmi >= MIN_NPMI:
                cand.append((npmi, j, int(t), lift))
        for npmi, j, t, lift in sorted(cand, reverse=True)[:PER_SKILL]:
            a, b = sorted((int(ids[i]), int(ids[j])))
            edges.append((a, b, t, float(lift), float(npmi)))
    edges = list({(a, b): (a, b, t, lift, npmi) for a, b, t, lift, npmi in edges}.values())
    G = nx.Graph()
    G.add_nodes_from(int(s) for s in ids)
    G.add_weighted_edges_from((a, b, npmi) for a, b, _, _, npmi in edges)
    parts = nx.community.louvain_communities(G, weight="weight", resolution=1.0, seed=7)
    cluster = {s: k for k, part in enumerate(sorted(parts, key=len, reverse=True)) for s in part}
    # how well do clusters line up with the hand-made skill categories? purity = share of skills in the majority category of their cluster
    pur = sum(Counter(cats[s] for s in part).most_common(1)[0][1] for part in parts) / len(ids)
    base = Counter(cats[int(s)] for s in ids).most_common(1)[0][1] / len(ids)
    return edges, cluster, {"skills": len(ids), "edges": len(edges), "clusters": len(parts), "category_purity": round(pur, 3), "purity_if_one_big_cluster": round(base, 3),
                            "modularity": round(nx.community.modularity(G, parts, weight="weight"), 3)}


def role_graph(conn, ids: np.ndarray) -> tuple[list[tuple], dict, dict]:
    roles = [r[0] for r in conn.execute("SELECT name FROM wh.career_path WHERE kind = 'role' AND ads_with_skills >= 30 ORDER BY name")]
    ridx = {r: i for i, r in enumerate(roles)}
    col = {int(s): i for i, s in enumerate(ids)}
    S = np.zeros((len(roles), len(ids)), dtype=np.float64)
    tot = {r[0]: r[1] for r in conn.execute("SELECT name, ads_with_skills FROM wh.career_path WHERE kind = 'role'")}
    for name, sk, ads in conn.execute("SELECT name, skill_id, ads FROM wh.career_path_skill WHERE kind = 'role'"):
        if name in ridx and sk in col:
            S[ridx[name], col[sk]] = ads / max(tot[name], 1)
    fshare = np.zeros(len(ids))
    ftot = sum(r[0] for r in conn.execute("SELECT ads_with_skills FROM wh.career_path WHERE kind = 'field'"))
    for sk, ads in conn.execute("SELECT skill_id, sum(ads) FROM wh.career_path_skill WHERE kind = 'field' GROUP BY 1"):
        if sk in col:
            fshare[col[sk]] = ads / ftot
    w = -np.log(np.clip(fshare, 1e-4, 1))             # skills nearly every ad names count for little
    V = S * w
    V /= np.linalg.norm(V, axis=1, keepdims=True).clip(1e-9)
    sim = V @ V.T
    np.fill_diagonal(sim, -1)
    out, names = [], {int(s): n for s, n in conn.execute("SELECT skill_id, name FROM nlp.skill")}
    for i, r in enumerate(roles):
        for j in np.argsort(-sim[i])[:K_NEIGHBORS]:
            sh = np.minimum(S[i], S[j]) * w
            top = [{"skill": names[int(ids[k])], "mine": round(float(S[i, k]), 3), "theirs": round(float(S[j, k]), 3)} for k in np.argsort(-sh)[:6] if sh[k] > 0]
            out.append((r, roles[j], float(sim[i, j]), json.dumps(top)))
    # check: do neighbours come from the same job field more often than chance? (field of a role = its most common title field)
    field = dict(conn.execute("""SELECT tr.role_key, mode() WITHIN GROUP (ORDER BY tf.job_field) FROM nlp.title_role tr JOIN wh.title_features tf USING (title)
                                 WHERE tf.job_field <> 'Not classified' GROUP BY 1""").fetchall())
    ok = [r for r in roles if r in field]
    top5 = [(r, [roles[j] for j in np.argsort(-sim[ridx[r]])[:5]]) for r in ok]
    hit = np.mean([np.mean([field.get(n) == field[r] for n in ns if n in field]) for r, ns in top5 if any(n in field for n in ns)])
    fc = Counter(field[r] for r in ok)
    chance = sum((c / len(ok)) ** 2 for c in fc.values())
    return out, {r: field[r] for r in roles if r in field}, {"roles": len(roles), "neighbours_per_role": K_NEIGHBORS, "top5_same_field": round(float(hit), 3), "same_field_by_chance": round(float(chance), 3)}


def main() -> None:
    t0 = time.time()
    with connect() as conn:
        X, ids = load_ads(conn)
        print("ads", X.shape, f"{time.time() - t0:.0f}s", flush=True)
        names = {int(s): n for s, n in conn.execute("SELECT skill_id, name FROM nlp.skill")}
        cats = {int(s): c for s, c in conn.execute("SELECT skill_id, category FROM nlp.skill")}
        edges, cluster, skill_eval = skill_graph(X, ids, names, cats)
        df = np.asarray(X.sum(axis=0)).ravel()
        dfm = {int(s): int(df[i]) for i, s in enumerate(ids)}
        label = {}
        for k in set(cluster.values()):
            top = sorted((s for s, c in cluster.items() if c == k), key=lambda s: -dfm.get(s, 0))[:3]
            label[k] = ", ".join(names[s] for s in top)
        nb, field, role_eval = role_graph(conn, ids)
    with connect() as w:   # a fresh connection for the writes: the computation above can take longer than an idle connection is kept
        w.execute("CREATE TABLE IF NOT EXISTS wh.role_field (role_key text PRIMARY KEY, field text NOT NULL)")
        w.execute("TRUNCATE wh.skill_edge, wh.skill_cluster, wh.role_neighbor, wh.role_field")
        with w.cursor() as cur:
            cur.executemany("INSERT INTO wh.skill_edge VALUES (%s,%s,%s,%s,%s)", edges)
            cur.executemany("INSERT INTO wh.skill_cluster VALUES (%s,%s,%s)", [(s, k, label[k]) for s, k in cluster.items()])
            cur.executemany("INSERT INTO wh.role_field VALUES (%s,%s)", list(field.items()))
            cur.executemany("INSERT INTO wh.role_neighbor VALUES (%s,%s,%s,%s::jsonb)", nb)
    rep = {"ads_used": X.shape[0], "skill_graph": skill_eval, "role_graph": role_eval, "seconds": round(time.time() - t0),
           "note": "Edges describe skills named in the same ads and roles with alike skill profiles. They are not observed career moves."}
    (ROOT / "reports/graph").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/graph/graph_eval.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
