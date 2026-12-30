"""Loads the text-reading results into the nlp schema. Usage: python -m data_platform.nlp.load [part ...]

Parts: skills (taxonomy, ad_text, ad_skill), roles, embeddings, dedup. No part: all that have files.
Each part replaces what it loaded before, so a re-run gives the same result.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from data_platform.nlp.taxonomy import SKILLS
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
NLP = ROOT / "data/nlp"


def copy(conn, table: str, cols: list[str], rows) -> int:
    n = 0
    with conn.cursor() as cur, cur.copy(f"COPY {table} ({', '.join(cols)}) FROM STDIN") as cp:
        for r in rows:
            cp.write_row(r)
            n += 1
    return n


def skills(conn) -> None:
    conn.execute("TRUNCATE nlp.ad_skill, nlp.ad_text, nlp.skill CASCADE")
    copy(conn, "nlp.skill", ["skill_id", "name", "category", "often_boilerplate"], [(s.skill_id, s.name, s.category, s.boilerplate) for s in SKILLS])
    conn.execute("CREATE TEMP TABLE _h AS SELECT ad_hash, ad_key FROM wh.fact_job_ads WHERE record_type <> 'ai_profile'")
    conn.execute("CREATE INDEX ON _h (ad_hash)")
    conn.execute("CREATE TEMP TABLE _t (LIKE nlp.ad_text INCLUDING DEFAULTS)")
    conn.execute("ALTER TABLE _t DROP COLUMN ad_key, ADD COLUMN ad_hash text")
    conn.execute("CREATE TEMP TABLE _s (ad_hash text, skill_id smallint, level text, confidence real, span_start int, span_end int, surface text, section text, mentions smallint)")
    n = m = 0
    for f in sorted((NLP / "ads").glob("*/ads-*.parquet")):
        a = pq.read_table(f).to_pandas()
        n += copy(conn, "_t", ["ad_hash", "language", "text_chars", "sentences", "standard_share", "has_requirements", "has_preferred", "skills", "skills_conf"],
                  a[["ad_hash", "language", "text_chars", "sentences", "standard_share", "has_requirements", "has_preferred", "skills", "skills_conf"]].itertuples(index=False, name=None))
        s = pq.read_table(NLP / "skills" / f.parent.name / f.name).to_pandas()
        m += copy(conn, "_s", list(s.columns), s.itertuples(index=False, name=None))
    conn.execute("""INSERT INTO nlp.ad_text SELECT DISTINCT ON (h.ad_key) h.ad_key, t.language, t.text_chars, t.sentences, t.standard_share,
                    t.has_requirements, t.has_preferred, t.skills, t.skills_conf FROM _t t JOIN _h h USING (ad_hash) ORDER BY h.ad_key""")
    conn.execute("""INSERT INTO nlp.ad_skill SELECT DISTINCT ON (h.ad_key, s.skill_id) h.ad_key, s.skill_id, s.level, s.confidence, s.span_start, s.span_end,
                    s.surface, s.section, s.mentions FROM _s s JOIN _h h USING (ad_hash) ORDER BY h.ad_key, s.skill_id""")
    print(f"skills: {n:,} ads read, {m:,} skill rows", flush=True)


def roles(conn) -> None:
    conn.execute("TRUNCATE nlp.role_embedding, nlp.title_role, nlp.role")
    r = pd.read_parquet(NLP / "roles.parquet")
    copy(conn, "nlp.role", ["role_key", "role", "ads"], r[["role_key", "role", "ads"]].itertuples(index=False, name=None))
    t = pd.read_parquet(NLP / "title_role.parquet")
    t = t[t.role != ""]
    copy(conn, "nlp.title_role", ["title", "role_key", "seniority"], t[["title", "role_key", "seniority"]].itertuples(index=False, name=None))
    print(f"roles: {len(r):,} roles, {len(t):,} titles", flush=True)


def vector(v) -> str:
    return "[" + ",".join(f"{x:.5g}" for x in np.asarray(v, dtype=np.float32)) + "]"


def embeddings(conn) -> None:
    role_files = sorted((NLP / "embeddings/roles").glob("*.parquet"))
    if role_files:
        conn.execute("TRUNCATE nlp.role_embedding")
        r = pd.read_parquet(NLP / "roles.parquet").set_index("role")
        total = 0
        for f in role_files:
            t = pq.read_table(f).to_pandas()
            keys = r.loc[t.role].role_key.tolist()
            total += copy(conn, "nlp.role_embedding", ["role_key", "embedding"], ((k, vector(v)) for k, v in zip(keys, t.embedding)))
        print(f"embeddings: {total:,} roles", flush=True)
    ad_files = sorted((NLP / "embeddings/ads").glob("*/*.parquet"))
    if ad_files:
        conn.execute("TRUNCATE nlp.ad_embedding")
        conn.execute("CREATE TEMP TABLE _e (ad_hash text, embedding halfvec(384))")
        total = 0
        for f in ad_files:
            t = pq.read_table(f).to_pandas()
            total += copy(conn, "_e", ["ad_hash", "embedding"], ((h, vector(v)) for h, v in zip(t.ad_hash, t.embedding)))
        conn.execute("""INSERT INTO nlp.ad_embedding SELECT DISTINCT ON (f.ad_key) f.ad_key, e.embedding FROM _e e
                        JOIN wh.fact_job_ads f ON f.ad_hash = e.ad_hash AND f.record_type <> 'ai_profile' ORDER BY f.ad_key""")
        print(f"embeddings: {total:,} ads", flush=True)


def dedup(conn) -> None:
    conn.execute("TRUNCATE nlp.dup")
    d = pd.read_parquet(NLP / "dedup/groups.parquet")
    conn.execute("CREATE TEMP TABLE _d (ad_hash text, group_id text, family_id text, tier text, max_similarity real, group_size int, family_size int, is_kept boolean)")
    copy(conn, "_d", ["ad_hash", "group_id", "family_id", "tier", "max_similarity", "group_size", "family_size", "is_kept"],
         d[["ad_hash", "group_id", "family_id", "tier", "max_similarity", "group_size", "family_size", "is_kept"]].itertuples(index=False, name=None))
    conn.execute("""INSERT INTO nlp.dup SELECT DISTINCT ON (f.ad_key) f.ad_key, d.group_id, d.family_id, d.tier, d.max_similarity, d.group_size, d.family_size,
                           d.is_kept AND row_number() OVER (PARTITION BY d.ad_hash ORDER BY f.ad_key) = 1  -- one ad file listed twice keeps one row
                    FROM _d d JOIN wh.fact_job_ads f ON f.ad_hash = d.ad_hash AND f.record_type <> 'ai_profile' ORDER BY f.ad_key""")
    print(f"dedup: {len(d):,} ads in candidate groups", flush=True)


PARTS = {"skills": (skills, NLP / "ads"), "roles": (roles, NLP / "roles.parquet"), "embeddings": (embeddings, NLP / "embeddings"),
         "dedup": (dedup, NLP / "dedup/groups.parquet")}


def main() -> None:
    want = [a for a in sys.argv[1:] if a in PARTS] or [k for k, (_, p) in PARTS.items() if p.exists()]
    t0 = time.time()
    with connect() as conn:
        for k in want:
            PARTS[k][0](conn)
            conn.commit()
    print(f"loaded {', '.join(want)} in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
