"""Master job list -> typed Parquet files, one folder per dataset (Silver layer).

Usage: python -m data_platform.master.silver
Output: data/silver_master/<dataset>/ads-000.parquet, rejected.parquet and manifest.json (rows, rejects, fingerprint of the source file).
A dataset whose source file and cleaning rules did not change is skipped, so a daily run only does the changed ones.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from build_all_jobs import FILES, R, rows  # noqa: E402

from data_platform.master import clean as C  # noqa: E402

OUT = ROOT / "data/silver_master"
S, D, F = pa.string(), pa.date32(), pa.float64()
SCHEMA = pa.schema(
    [
        ("ad_hash", S),
        ("dataset", S),
        ("record_type", S),
        ("state", S),
        ("text_origin", S),
        ("company", S),
        ("company_norm", S),
        ("title", S),
        ("description", S),
        ("location_raw", S),
        ("country", S),
        ("employment_type", S),
        ("posted_date", D),
        ("last_seen_date", D),
        ("status_note", S),
        ("pay_text", S),
        ("salary_min", F),
        ("salary_max", F),
        ("salary_currency", S),
        ("salary_period", S),
        ("job_url", S),
        ("source", S),
        ("skills", pa.list_(S)),
        ("skill_origins", pa.list_(S)),
        ("long_phrases", pa.int32()),
    ]
)
REJECT = pa.schema([("dataset", S), ("reason", S), ("company", S), ("title", S), ("job_url", S)])
CHUNK = 20_000


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def fingerprint(path: Path) -> str:
    h = hashlib.sha256()
    for p in (path, Path(C.__file__), ROOT / "scripts/build_all_jobs.py"):
        with p.open("rb") as f:
            while b := f.read(1 << 20):
                h.update(b)
    return h.hexdigest()


def one(item: tuple[str, str]) -> dict:
    """cleans one dataset; written beside the old version and swapped in when complete"""
    import csv

    csv.field_size_limit(10**9)
    label, file = item
    folder, mark = OUT / slug(label), fingerprint(R / file)
    old = folder / "manifest.json"
    if old.exists() and json.loads(old.read_text("utf-8"))["fingerprint"] == mark:
        return json.loads(old.read_text("utf-8")) | {"skipped": True}
    tmp = OUT / f"_{slug(label)}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    today, good, bad, seen, n, part = datetime.date.today(), [], [], Counter(), Counter(), 0

    def flush() -> None:
        nonlocal part
        if good:
            pq.write_table(
                pa.Table.from_pylist(good, SCHEMA), tmp / f"ads-{part:03}.parquet", compression="zstd"
            )
            part += 1
            good.clear()

    for _, own, row in rows(((label, file),)):
        n["read"] += 1
        r, why = C.clean(label, own, row, today)
        if why:
            bad.append({k: r[k] for k in ("dataset", "company", "title", "job_url")} | {"reason": why})
            continue
        base = C.ad_hash(r, 0)
        r["ad_hash"] = C.ad_hash(r, seen[base]) if seen[base] else base
        seen[base] += 1
        n["rows"] += 1
        n[r["record_type"]] += 1
        good.append(r)
        if len(good) >= CHUNK:
            flush()
    flush()
    pq.write_table(pa.Table.from_pylist(bad, REJECT), tmp / "rejected.parquet")
    content = hashlib.sha256()  # the loader reloads a dataset only when the cleaned data itself changed
    for f in sorted(tmp.glob("ads-*.parquet")):
        content.update(f.read_bytes())
    m = dict(
        dataset=label,
        file=file,
        fingerprint=mark,
        content=content.hexdigest(),
        read=n["read"],
        rows=n["rows"],
        rejected=len(bad),
        real=n["real"],
        real_closed=n["real_closed"],
        ai_profile=n["ai_profile"],
        made=today.isoformat(),
    )
    (tmp / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), "utf-8")
    shutil.rmtree(folder, ignore_errors=True)
    tmp.rename(folder)
    return m


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    order = sorted(
        FILES, key=lambda x: -(R / x[1]).stat().st_size
    )  # big files first, so the workers finish together
    with ProcessPoolExecutor(int(os.environ.get("SILVER_WORKERS", "4"))) as pool:
        done = list(pool.map(one, order))
    keep = {slug(a) for a, _ in FILES}
    for d in OUT.iterdir():  # datasets taken out of the list
        if d.is_dir() and d.name not in keep and not d.name.startswith("_"):
            print("no longer in the list, left on disk:", d.name)
    print(
        len(done),
        "datasets,",
        sum(bool(m.get("skipped")) for m in done),
        "unchanged | read",
        sum(m["read"] for m in done),
        "kept",
        sum(m["rows"] for m in done),
        "rejected",
        sum(m["rejected"] for m in done),
    )


if __name__ == "__main__":
    main()
