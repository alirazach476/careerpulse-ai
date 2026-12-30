"""Sentence embeddings for roles and ads (multilingual MiniLM, 384 numbers each, stored as 16-bit floats).

Usage: python -m data_platform.nlp.embed roles | ads [--limit-files N]
Roles: the normalised role name of each title.  Ads: the job title plus the first part of the text that is
about the job (company introductions and standard paragraphs are left out).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from data_platform.nlp import text as T

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/nlp/embeddings"
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384
WORDS_PER_AD = 110


def model():
    import torch
    from sentence_transformers import SentenceTransformer

    m = SentenceTransformer(MODEL, device="cuda" if torch.cuda.is_available() else "cpu")
    m.max_seq_length = 128  # full precision: this graphics card is 4 times slower with 16-bit numbers
    return m


def job_text(title: str, raw: str) -> str:
    """Title plus the first words that speak about the job."""
    t = T.clean(raw)
    keep = [s.text for s in T.split(t) if s.section not in ("about", "benefits", "legal") and not s.standard]
    body = " ".join(" ".join(keep).split()[:WORDS_PER_AD])
    return f"{title}. {body}"


def encode(m, texts: list[str], batch: int = 128) -> np.ndarray:
    # longest texts last inside a batch keeps padding small: sort by length and restore the order
    order = np.argsort([len(x) for x in texts])
    vec = m.encode([texts[i] for i in order], batch_size=batch, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
    out = np.empty_like(vec)
    out[order] = vec
    return out.astype(np.float16)


def write(path: Path, keys: list, vecs: np.ndarray, key_name: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = pa.FixedSizeListArray.from_arrays(pa.array(vecs.reshape(-1), type=pa.float16()), DIM)
    pq.write_table(pa.table({key_name: pa.array(keys), "embedding": arr}), path, compression="zstd")


def roles() -> None:
    import pandas as pd

    src = ROOT / "data/nlp/roles.parquet"
    d = pd.read_parquet(src)
    m = model()
    t0 = time.time()
    done = 0
    for i in range(0, len(d), 100_000):
        part = d.iloc[i : i + 100_000]
        write(OUT / "roles" / f"roles-{i // 100_000:03d}.parquet", part.role.tolist(), encode(m, part.role.tolist(), 512), "role")
        done += len(part)
        print(f"roles {done:,}/{len(d):,} ({time.time() - t0:.0f} s)", flush=True)


def ads(limit: int | None) -> None:
    import pandas as pd

    m = model()
    files = sorted((ROOT / "data/nlp/ads").glob("*/ads-*.parquet"))
    t0 = time.time()
    n = 0
    for k, f in enumerate(files[:limit] if limit else files, 1):
        target = OUT / "ads" / f.parent.name / f.name
        if target.exists():
            continue
        keep = set(pd.read_parquet(f, columns=["ad_hash"]).ad_hash)
        if not keep:
            continue
        s = pd.read_parquet(ROOT / "data/silver_master" / f.parent.name / f.name, columns=["ad_hash", "title", "description"])
        s = s[s.ad_hash.isin(keep)]
        texts = [job_text(a, b) for a, b in zip(s.title, s.description)]
        write(target, s.ad_hash.tolist(), encode(m, texts), "ad_hash")
        n += len(s)
        print(f"[{k}/{len(files)}] {f.parent.name}/{f.stem}: {len(s):,} ads, {n:,} total ({time.time() - t0:.0f} s)", flush=True)


if __name__ == "__main__":
    limit = int(sys.argv[sys.argv.index("--limit-files") + 1]) if "--limit-files" in sys.argv else None
    {"roles": roles, "ads": lambda: ads(limit)}[sys.argv[1]]()
