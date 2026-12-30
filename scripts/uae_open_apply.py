"""Real UAE jobs from employers' own boards -> reports/uae_jobs/uae_real_ads.csv

Usage: uae_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
"""
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from canada_open_apply import tidy
from uk_open_apply import main

UAE = re.compile(r"(?i)\bu\.?a\.?e\b|united arab emirates|\bdubai\b|\babu ?dhabi\b|\bsharjah\b|\bajman\b|ras al[ -]?khaimah|\bfujairah\b|umm al[ -]?qu?wain|\bal ain\b|jebel ali|(?-i:\bARE\b|^AE\b|, AE\b)")
ABROAD = re.compile(r"(?i)landstuhl|barueri|brazil|hospital building e|united states|germany|\bwe are\b|\bare (?:you|we)\b")


def in_uae(p):
    return bool(UAE.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and UAE.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if in_uae(y.strip())))


def norm(ps):
    """one short form of the places: 'Dubai, Dubai, United Arab Emirates' and 'Dubai' match"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"united arab emirates|\b(?:uae|are|ae|remote|hybrid|office|hq|emirate of|city|area|region)\b|[^a-z ]", " ", p.lower().replace("abudhabi", "abu dhabi")).split()))) for p in ps}))


def extract(f):
    """UAE rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".uae.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if places(x)]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def count(folder):
    files, last, text, where = sorted(Path(folder).glob("*.parquet")), {}, set(), Counter()
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(extract, files))
    for f in files:
        for r in json.loads(f.with_suffix(".uae.json").read_text("utf-8")):
            if r["id"] not in last:
                where.update(places(r["locations"]))
            last[r["id"]] = f.stem[:10]
            if len(r["description_html"] or "") > 80:
                text.add(r["id"])
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print(where.most_common(60), [p for p in where if not re.search(r"(?i)dubai|emirates|uae|abu dhabi", p)][:60])


if __name__ == "__main__":
    if sys.argv[1] == "tidy":
        sys.exit(tidy("uae", in_uae, norm))
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    main(sys.argv[1], "uae", extract, places, norm, None, in_uae, ("india", "usa", "uk", "canada", "australia", "germany"), titles=True)
    tidy("uae", in_uae, norm)
