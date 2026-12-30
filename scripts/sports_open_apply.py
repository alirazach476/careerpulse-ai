"""Real jobs at sports bodies, teams, venues, media, brands and clubs of every country -> reports/sports_jobs/sports_real_ads.csv

Usage: sports_open_apply.py FOLDER      FOLDER holds the Open-Apply snapshots (see uk_open_apply.py).
The boards were picked by hand (data/reference/sports_boards.txt), because names mislead: "icc" is Illinois Central College and "ajax" an alarm maker.
A job already held in a country file is not repeated here; sports_list.py lists all of them together.
"""
import csv
import json
import os
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import pyarrow.parquet as pq
from build_all_jobs import FILES
from uk_open_apply import COLS, main
from user_list_companies import ROOT

csv.field_size_limit(10**9)
TAG = "sports"


@lru_cache(None)
def boards():
    """{board address: (name, kind of organisation)}"""
    out, kind = {}, ""
    for ln in (ROOT / "data/reference/sports_boards.txt").read_text("utf-8").splitlines():
        if ln.startswith("["):
            kind = ln[1:-1]
        elif ln:
            slug, name = ln.split("=", 1)
            out[slug] = name, kind
    return out


def board_of(url):
    """the (name, kind) of a job link, or None"""
    if m := re.match(r"https?://([^./]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([^/]+)/", url):
        return boards().get(f"{m[1]}/{m[2]}/{m[3]}".lower())
    if m := re.match(r"https?://(?:jobs\.(?:eu\.)?lever\.co|jobs\.ashbyhq\.com|(?:job-)?boards\.(?:eu\.)?greenhouse\.io|ats\.rippling\.com)/([^/?]+)", url):
        return boards().get(re.sub(r"-jobs$", "", m[1].lower())) or boards().get(m[1].lower())
    return None


def extract(f):
    out = f.with_suffix(f".{TAG}.json")
    if out.exists():
        return
    pf, rows, want = pq.ParquetFile(f), [], set(boards())
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        slugs = pf.read_row_group(g, columns=["source_slug"]).column(0).to_pylist()
        keep = [i for i, s in enumerate(slugs) if s and s.lower() in want]
        if keep:
            rows += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    out.write_text(json.dumps(rows, ensure_ascii=False, default=str), "utf-8")


def places(locs):
    """every place counts; a job without one keeps an empty place"""
    return list(dict.fromkeys(y.strip()[:150] for x in locs or [] if x for y in re.split(r"\s*[;|]\s*", x) if y.strip())) or ["Place not stated"]


def norm(ps):
    return tuple(sorted({re.sub(r"[^a-z]+", " ", p.lower()).strip() for p in ps}))


def nowhere(_):
    return False


def rename(folder):
    """the right name for each board, found by job link"""
    by_url = {}
    for f in Path(folder).glob(f"*.{TAG}.json"):
        for r in json.loads(f.read_text("utf-8")):
            by_url[r["apply_url"]] = boards()[r["source_slug"].lower()][0]
    path = ROOT / "reports/sports_jobs/sports_real_ads.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    seen, out = set(), []
    for r in rows:
        r["company"] = by_url[r["job_url"]]
        k = r["company"], r["job_title"].lower(), r["location"].lower(), r["description"][:3000]
        if k not in seen:
            seen.add(k)
            out.append(r)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(out)
    os.replace(tmp, path)
    print(len(out), "jobs after renaming,", len(rows) - len(out), "repeats dropped;", len({r["company"] for r in out}), "employers", Counter(r["company"] for r in out).most_common(60))


if __name__ == "__main__":
    held = [m[1] for _, f in FILES if (m := re.fullmatch(r"(\w+)_jobs/\1_real_ads\.csv", f)) and m[1] != TAG]
    main(sys.argv[1], TAG, extract, places, norm, None, nowhere, held, titles=True)
    rename(sys.argv[1])
