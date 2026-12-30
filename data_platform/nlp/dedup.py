"""Finds repeated ads for the same vacancy, in stages. Usage: python -m data_platform.nlp.dedup

1. Exact repeats are already one ad (same ad_hash); nothing to do here.
2. Candidates: same employer, same role name, same country and same place.
3. Text: the share of 5-word groups two ads have in common (Jaccard). 0.90 or more = same vacancy.
4. Meaning: 0.5 to 0.90 in text and an embedding cosine of 0.95 or more = same vacancy (only when embeddings exist).
Ads must also agree on level words (Senior, II, Part time ...) and must not name different cities or markets in the title:
"Tax Analyst" and "Sr. Tax Analyst" share almost all their text but are different vacancies. Ads for the same employer and role in different places are NOT merged. They form a "family" so the
dashboard can say that one post is repeated in many places.
Result: data/nlp/dedup/groups.parquet
"""
from __future__ import annotations

import hashlib
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from data_platform.nlp import text as T
from data_platform.nlp.title_norm import describe, normalise, same_vacancy_possible

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/nlp/dedup"
TEXT_SAME, TEXT_MAYBE, COSINE = 0.90, 0.50, 0.95
MAX_BLOCK = 400
WORD = re.compile(r"\w+", re.UNICODE)


def role_key(title: str, cache: dict[str, str]) -> str:
    r = cache.get(title)
    if r is None:
        r = cache[title] = " ".join(sorted(normalise(title)[0].split()))
    return r


def place_key(loc: str | None) -> str:
    """First part of the place text, letters and digits only (any script), so 'Leeds, West Yorkshire' = 'leeds'."""
    return re.sub(r"[^\w ]", "", (loc if isinstance(loc, str) else "").lower().split(",")[0]).strip()


def shingles(text: str) -> frozenset[int]:
    w = WORD.findall(T.clean(text).lower())
    if len(w) < 5:
        return frozenset(hash(" ".join(w)) for _ in [0]) if w else frozenset()
    return frozenset(hash(" ".join(w[i : i + 5])) for i in range(len(w) - 4))


def jaccard(a: frozenset[int], b: frozenset[int]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


class Groups:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def load_frame() -> pd.DataFrame:
    fr = []
    for f in sorted((ROOT / "data/silver_master").glob("*/ads-*.parquet")):
        d = pd.read_parquet(f, columns=["ad_hash", "company_norm", "title", "location_raw", "country", "posted_date", "record_type", "text_origin"])
        d["file"] = f"{f.parent.name}/{f.name}"
        fr.append(d[(d.record_type != "ai_profile") & (d.text_origin == "employer")])
    d = pd.concat(fr, ignore_index=True).drop_duplicates("ad_hash")  # the same ad file can appear in two datasets
    cache: dict[str, str] = {}
    d["role"] = d.title.map(lambda t: role_key(t, cache))
    d["place"] = d.location_raw.map(place_key)
    d["country"] = d.country.fillna("")
    return d


def texts_for(d: pd.DataFrame) -> dict[str, str]:
    need = set(d.ad_hash)
    out: dict[str, str] = {}
    for f in d.file.unique():
        s = pd.read_parquet(ROOT / "data/silver_master" / f, columns=["ad_hash", "description"])
        s = s[s.ad_hash.isin(need)]
        out.update(zip(s.ad_hash, s.description))
    return out


def load_embeddings(hashes: set[str]) -> dict[str, np.ndarray]:
    emb: dict[str, np.ndarray] = {}
    for f in sorted((ROOT / "data/nlp/embeddings/ads").glob("*/*.parquet")) if (ROOT / "data/nlp/embeddings/ads").exists() else []:
        t = pd.read_parquet(f)
        for h, v in zip(t.ad_hash, t.embedding):
            if h in hashes:
                emb[h] = np.asarray(v, dtype=np.float32)
    return emb


def main() -> None:
    t0 = time.time()
    d = load_frame()
    print(f"{len(d):,} ads with employer text ({time.time() - t0:.0f} s)", flush=True)
    keys = ["company_norm", "role", "country"]
    cand = d[d.role != ""].groupby(keys + ["place"], dropna=False).ad_hash.transform("size") >= 2
    famsize = d[d.role != ""].groupby(keys, dropna=False).ad_hash.transform("size") >= 2
    work = d[d.role != ""][cand | famsize]
    print(f"{len(work):,} ads share employer, role and country with another ad ({time.time() - t0:.0f} s)", flush=True)
    txt = texts_for(work)
    emb = load_embeddings(set(work.ad_hash))
    print(f"texts read, {len(emb):,} embeddings ({time.time() - t0:.0f} s)", flush=True)

    desc_cache: dict[str, tuple] = {}
    desc = {h: desc_cache.setdefault(t, describe(t)) for h, t in zip(work.ad_hash, work.title)}
    same, family = Groups(), Groups()
    best: dict[str, float] = defaultdict(float)
    tier: dict[str, str] = {}
    pairs = 0
    for _, g in work.groupby(keys, dropna=False):
        if len(g) > MAX_BLOCK:
            g = g.head(MAX_BLOCK)
        hs, places = g.ad_hash.tolist(), g.place.tolist()
        sh = [shingles(txt.get(h) or "") for h in hs]
        for i in range(len(hs)):
            for j in range(i + 1, len(hs)):
                sim = jaccard(sh[i], sh[j])
                pairs += 1
                da, db = desc[hs[i]], desc[hs[j]]
                if da[0] != db[0] or da[1] != db[1]:
                    continue  # different role words or level / work-type words: different vacancies
                if sim >= TEXT_SAME:
                    family.union(hs[i], hs[j])
                    if places[i] == places[j] and same_vacancy_possible(da, db, text_identical=sim >= 0.99):
                        same.union(hs[i], hs[j])
                        tier[hs[i]] = tier[hs[j]] = "text"
                    best[hs[i]] = max(best[hs[i]], sim)
                    best[hs[j]] = max(best[hs[j]], sim)
                elif sim >= TEXT_MAYBE and places[i] == places[j] and same_vacancy_possible(da, db) and hs[i] in emb and hs[j] in emb:
                    if float(emb[hs[i]] @ emb[hs[j]]) >= COSINE:
                        same.union(hs[i], hs[j])
                        tier.setdefault(hs[i], "meaning")
                        tier.setdefault(hs[j], "meaning")
    print(f"{pairs:,} pairs compared ({time.time() - t0:.0f} s)", flush=True)

    posted = dict(zip(d.ad_hash, d.posted_date))
    rows = []
    for h in work.ad_hash:
        rows.append((h, same.find(h), family.find(h), tier.get(h, ""), round(best.get(h, 0.0), 3)))
    r = pd.DataFrame(rows, columns=["ad_hash", "group_id", "family_id", "tier", "max_similarity"])
    r["posted"] = r.ad_hash.map(posted)
    r["group_size"] = r.groupby("group_id").ad_hash.transform("size")
    r["family_size"] = r.groupby("family_id").ad_hash.transform("size")
    # the kept ad of a group is the earliest posted one (smallest hash when dates tie or are missing)
    r = r.sort_values(["group_id", "posted", "ad_hash"], na_position="last")
    r["is_kept"] = ~r.duplicated("group_id")
    r["group_id"] = r.group_id.map(lambda x: hashlib.sha1(x.encode(), usedforsecurity=False).hexdigest()[:12])
    r["family_id"] = r.family_id.map(lambda x: hashlib.sha1(x.encode(), usedforsecurity=False).hexdigest()[:12])
    OUT.mkdir(parents=True, exist_ok=True)
    r.drop(columns="posted").to_parquet(OUT / "groups.parquet", compression="zstd")
    dup = int((~r.is_kept).sum())
    print(f"done in {time.time() - t0:.0f} s: {dup:,} repeated ads in {r[r.group_size > 1].group_id.nunique():,} groups; "
          f"{int((r.family_size > 1).sum()):,} ads belong to a family")


if __name__ == "__main__":
    sys.exit(main())
