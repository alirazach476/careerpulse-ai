"""Reads the text of every real ad with employer-written text and writes its skills and text facts.

Usage: python -m data_platform.nlp.run [--limit-files N]
Output: data/nlp/ads/<dataset>/ads-NNN.parquet and data/nlp/skills/<dataset>/ads-NNN.parquet
Files whose input and code did not change are skipped. AI-written text is never read here.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from data_platform.nlp import extract as X
from data_platform.nlp import text as T

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data/silver_master"
OUT = ROOT / "data/nlp"
WORKERS = int(os.environ.get("SILVER_WORKERS", "6"))

S, INT, F = pa.string(), pa.int32(), pa.float32()
ADS = pa.schema([("ad_hash", S), ("language", S), ("text_chars", INT), ("sentences", INT), ("standard_share", F),
                 ("has_requirements", pa.bool_()), ("has_preferred", pa.bool_()), ("skills", INT), ("skills_conf", INT)])
SKILLS = pa.schema([("ad_hash", S), ("skill_id", pa.int16()), ("level", S), ("confidence", F), ("span_start", INT),
                    ("span_end", INT), ("surface", S), ("section", S), ("mentions", pa.int16())])


def code_hash() -> str:
    h = hashlib.sha256()
    for p in (Path(X.__file__), Path(T.__file__), ROOT / "data_platform/nlp/taxonomy.py"):  # only what changes the result
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


def one(item: tuple[str, str]) -> tuple[str, int, int]:
    src, code = item
    p = Path(src)
    ds = p.parent.name
    tag = f"{ds}/{p.stem}"
    import pandas as pd

    d = pd.read_parquet(p, columns=["ad_hash", "record_type", "text_origin", "description"])
    d = d[(d.record_type != "ai_profile") & (d.text_origin == "employer") & d.description.notna()]
    ads, skills = [], []
    for h, raw in zip(d.ad_hash, d.description):
        t = T.clean(raw)
        if len(t) < 40:
            continue
        sents = T.split(t)
        res = X.finalize(t, X.match_dictionary(t), sents)
        std = sum(s.end - s.start for s in sents if s.standard) / max(len(t), 1)
        ads.append((h, T.language(t), len(t), len(sents), round(std, 3), any(s.section == "required" for s in sents),
                    any(s.section == "preferred" for s in sents), len(res.found), sum(f.confidence >= 0.6 for f in res.found)))
        skills += [(h, f.skill_id, f.level, f.confidence, f.start, f.end, f.surface[:60], f.section, f.mentions) for f in res.found]
    for kind, rows, schema in (("ads", ads, ADS), ("skills", skills, SKILLS)):
        target = OUT / kind / ds / f"{p.stem}.parquet"
        target.parent.mkdir(parents=True, exist_ok=True)
        cols = list(zip(*rows)) if rows else [[] for _ in schema]
        pq.write_table(pa.table({n: pa.array(c, type=t) for (n, t), c in zip(zip(schema.names, schema.types), cols)}), target, compression="zstd")
    (OUT / "done").mkdir(parents=True, exist_ok=True)
    fp = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    (OUT / "done" / f"{ds}__{p.stem}.json").write_text(json.dumps({"input": fp, "code": code, "ads": len(ads), "skills": len(skills)}))
    return tag, len(ads), len(skills)


def todo(limit: int | None) -> list[tuple[str, str]]:
    code = code_hash()
    out = []
    for p in sorted(SRC.glob("*/ads-*.parquet")):
        mark = OUT / "done" / f"{p.parent.name}__{p.stem}.json"
        if mark.exists():
            m = json.loads(mark.read_text())
            if m["code"] == code and m["input"] == hashlib.sha256(p.read_bytes()).hexdigest()[:16]:
                continue
        out.append((str(p), code))
    return out[:limit] if limit else out


def main() -> None:
    limit = int(sys.argv[sys.argv.index("--limit-files") + 1]) if "--limit-files" in sys.argv else None
    work = todo(limit)
    print(f"{len(work)} files to read", flush=True)
    t0 = time.time()
    ads = sk = 0
    with ProcessPoolExecutor(WORKERS) as pool:
        for i, (tag, a, s) in enumerate(pool.map(one, work), 1):
            ads += a
            sk += s
            print(f"[{i}/{len(work)}] {tag}: {a:,} ads, {s:,} skills ({time.time() - t0:.0f} s)", flush=True)
    print(f"done in {time.time() - t0:.0f} s: {ads:,} ads, {sk:,} skills")


if __name__ == "__main__":
    main()
