"""Draws ad pairs to label by hand for the repeated-ad check. Usage: python scripts/dedup_eval_sample.py [seed]"""
import json, random, re, sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT)]
from data_platform.nlp import dedup as D, text as T

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 5
random.seed(seed)
d = D.load_frame(); g = pd.read_parquet(ROOT / "data/nlp/dedup/groups.parquet")
d = d.merge(g[["ad_hash", "group_id", "family_id", "tier"]], on="ad_hash", how="left")
pairs = []
def add(kind, a, b): pairs.append({"kind": kind, "a": a, "b": b})
d = d.drop_duplicates("ad_hash"); rows = d.set_index("ad_hash")
grp = g[g.group_size > 1].groupby("group_id").ad_hash.apply(list)
for gid in random.sample(list(grp.index), 20):
    a, b = random.sample(grp[gid], 2); add("merged", a, b)
fam = g[(g.family_size > 1)].groupby("family_id").ad_hash.apply(list)
n = 0
for fid in random.sample(list(fam.index), 400):
    xs = fam[fid]; random.shuffle(xs)
    for a in xs[:6]:
        b = next((b for b in xs if b != a and rows.place[a] != rows.place[b] and rows.group_id[a] != rows.group_id[b]), None)
        if b: add("family_other_place", a, b); n += 1; break
    if n == 15: break
blocks = d[(d.role != "")].groupby(["company_norm", "role", "country", "place"], dropna=False).ad_hash.apply(list)
blocks = blocks[blocks.map(len).between(2, 30)]
cand = []
for k in random.sample(list(blocks.index), 3000):
    xs = blocks[k]; a, b = random.sample(xs, 2)
    if rows.group_id[a] != rows.group_id[b] or pd.isna(rows.group_id[a]): cand.append((a, b))
pairs_c = []
need = {a for ab in cand for a in ab}
txt = {}
for f in d[d.ad_hash.isin(need)].file.unique():
    s = pd.read_parquet(ROOT / "data/silver_master" / f, columns=["ad_hash", "description"]); s = s[s.ad_hash.isin(need)]; txt.update(zip(s.ad_hash, s.description))
c15 = c0 = 0
for a, b in cand:
    j = D.jaccard(D.shingles(txt[a] or ""), D.shingles(txt[b] or ""))
    if 0.5 <= j < 0.85 and c15 < 15: add("same_place_not_merged_0.5-0.85", a, b); c15 += 1
    elif j < 0.5 and c0 < 10: add("same_place_low_similarity", a, b); c0 += 1
need = {x for p in pairs for x in (p["a"], p["b"])} - set(txt)
for f in d[d.ad_hash.isin(need)].file.unique():
    s = pd.read_parquet(ROOT / "data/silver_master" / f, columns=["ad_hash", "description"]); s = s[s.ad_hash.isin(need)]; txt.update(zip(s.ad_hash, s.description))
random.shuffle(pairs)
out = []
for i, p in enumerate(pairs):
    a, b = p["a"], p["b"]; ta, tb = T.clean(txt[a]), T.clean(txt[b])
    sa, sb = D.shingles(ta), D.shingles(tb)
    p.update(i=i, jaccard=round(D.jaccard(sa, sb), 2), title_a=rows.title[a], title_b=rows.title[b], place_a=rows.place[a], place_b=rows.place[b], employer=rows.company_norm[a],
             posted_a=str(rows.posted_date[a]), posted_b=str(rows.posted_date[b]), len_a=len(ta), len_b=len(tb))
    wa = [x for x in re.split(r"(?<=[.!?\n])\s+", ta) if len(x) > 30]; wb = [x for x in re.split(r"(?<=[.!?\n])\s+", tb) if len(x) > 30]
    p["only_a"] = [x[:130] for x in wa if x not in set(wb)][:2]; p["only_b"] = [x[:130] for x in wb if x not in set(wa)][:2]
    p["start_a"] = ta[:120].replace("\n", " ")
    out.append(p)
(ROOT / (sys.argv[2] if len(sys.argv) > 2 else "data/nlp_eval/dedup_pairs.json")).write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
for p in out:
    print(f"[{p['i']}] {p['employer'][:30]} | A: {p['title_a'][:60]} @{p['place_a'][:20]} {p['posted_a']} ({p['len_a']}) | B: {p['title_b'][:60]} @{p['place_b'][:20]} {p['posted_b']} ({p['len_b']}) | J={p['jaccard']}")
    print("   start:", p["start_a"][:100]); print("   onlyA:", p["only_a"]); print("   onlyB:", p["only_b"])
