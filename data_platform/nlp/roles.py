"""Maps every different job title in the warehouse to a role name. Usage: python -m data_platform.nlp.roles

Step 1: spelling, brackets, places, codes and seniority words are removed (title_norm); titles whose words
        agree in any order share a role key.
Step 2: role keys that differ by one or two letters (typos, plural forms) are joined to the more common one.
Result: data/nlp/title_role.parquet (title, role_key, role, seniority, ads) and data/nlp/roles.parquet (role, role_key, ads)
"""
from __future__ import annotations

import re
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

from data_platform.nlp.title_norm import normalise
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/nlp"
FUZZY = 94.0


def digits(s: str) -> str:
    return "".join(re.findall(r"\d+", s))


def joinable(k: str) -> bool:
    """Spelling joins only for short Latin-script keys: one changed letter in a place name or a long notice is a different role."""
    return len(k.split()) <= 6 and sum(ord(c) < 0x250 for c in k) >= 0.95 * len(k)


def main() -> None:
    t0 = time.time()
    with connect() as conn:
        rows = conn.execute("SELECT title, count(*)::int FROM wh.fact_job_ads WHERE record_type <> 'ai_profile' GROUP BY title").fetchall()
    d = pd.DataFrame(rows, columns=["title", "ads"])
    norm = [normalise(t) for t in d.title]
    d["role_text"] = [n[0] for n in norm]
    d["seniority"] = [n[1] for n in norm]
    d["role_key"] = [" ".join(sorted(r.split())) for r in d.role_text]
    print(f"{len(d):,} titles -> {d.role_key.nunique():,} role keys ({time.time() - t0:.0f} s)", flush=True)

    # step 2: join near-identical keys to the most common one
    ads = d.groupby("role_key").ads.sum().sort_values(ascending=False)
    keys = [k for k in ads.index if k]
    blocks: dict[str, list[str]] = defaultdict(list)
    for k in keys:
        blocks[k[:4]].append(k)
    merge: dict[str, str] = {}
    for b in blocks.values():
        if len(b) < 2 or len(b) > 4000:
            continue
        sc = process.cdist(b, b, scorer=fuzz.ratio, score_cutoff=FUZZY, workers=4)
        for i, k in enumerate(b):  # b is ordered by ads, most common first
            if len(k) < 8 or k in merge or not joinable(k):
                continue
            for j in range(i):
                if sc[i][j] >= FUZZY and joinable(b[j]) and len(b[j]) >= 8 and b[j] not in merge and digits(k) == digits(b[j]):
                    merge[k] = b[j]  # keys that differ in a number ("level 1", "level 2") are never joined
                    break
    d["role_key"] = d.role_key.map(lambda k: merge.get(k, k))
    print(f"{len(merge):,} keys joined by spelling ({time.time() - t0:.0f} s)", flush=True)

    # the readable role name: the most common written form among the titles of a key
    label: dict[str, str] = {}
    for k, g in d[d.role_text != ""].groupby("role_key"):
        label[k] = g.groupby("role_text").ads.sum().idxmax()
    d["role"] = d.role_key.map(lambda k: label.get(k, ""))
    OUT.mkdir(parents=True, exist_ok=True)
    d[["title", "role_key", "role", "seniority", "ads"]].to_parquet(OUT / "title_role.parquet", compression="zstd")
    roles = d[d.role != ""].groupby(["role_key", "role"], as_index=False).ads.sum().sort_values("ads", ascending=False)
    roles.to_parquet(OUT / "roles.parquet", compression="zstd")
    covered = int(d[d.role != ""].ads.sum())
    print(f"done in {time.time() - t0:.0f} s: {len(roles):,} roles cover {covered:,} of {int(d.ads.sum()):,} ads")


if __name__ == "__main__":
    main()
