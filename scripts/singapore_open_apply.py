"""Real Singapore jobs from employers' own boards -> reports/singapore_jobs/singapore_real_ads.csv

Usage: singapore_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
"""
import csv
import json
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from canada_open_apply import tidy
from uk_open_apply import AI_NOTE, main, write_up
from user_list_companies import ROOT

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman")
SG = re.compile(r"(?i)singapore|(?-i:\bSGP\b|^SG\b|, SG$|\bSG-)")
ABROAD = re.compile(r"(?i)united states|\busa\b|\bindia\b|brazil|germany|united kingdom|vietnam|ho chi minh|sungai petani|malaysia|china|suzhou")


def here(p):
    return bool(SG.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and SG.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if here(y.strip())))


def norm(ps):
    """one short form of the places: 'Singapore, SGP' and 'Singapore' match, two named branches do not"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:city of|singapore|sgp?|apac|asia|remote|hybrid|office|hq|head office|central|region|city area)\b|[^a-z0-9 ]", " ", p.lower()).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".singapore.json")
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
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(extract, files))
    for f in files:
        for r in json.loads(f.with_suffix(".singapore.json").read_text("utf-8")):
            if r["id"] not in last:
                where.update(places(r["locations"]))
            last[r["id"]] = f.stem[:10]
            if len(r["description_html"] or "") > 80:
                text.add(r["id"])
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print(where.most_common(40), "| ODD:", [p for p in where if not re.search(r"(?i)singapore", p)][:60])


def facts_only():
    """The Public Service Division bans copying the text of its careers site, so its jobs keep title, place and link, and get a labelled AI-written description"""
    csv.field_size_limit(10**9)
    f, n = ROOT / "reports/singapore_jobs/singapore_real_ads.csv", 0
    with f.open(encoding="utf-8-sig", newline="") as src:
        rd = csv.DictReader(src)
        cols, rows = rd.fieldnames, list(rd)
    for r in rows:
        if "://sggovterp." in r["job_url"] and "AI-written" not in r["data_type"]:
            d, r["skills"], r["skills_source"] = write_up(r["job_title"])
            r["description"], n = AI_NOTE + d, n + 1
            r["data_type"] = "real job title, no longer listed (closed), AI-written description" if "closed" in r["data_type"] else "real job title, AI-written description"
    new = f.with_suffix(".tmp")
    with new.open("w", encoding="utf-8-sig", newline="") as dst:
        w = csv.DictWriter(dst, cols)
        w.writeheader()
        w.writerows(rows)
    os.replace(new, f)
    print("ad text left out for", n, "public service jobs")


if __name__ == "__main__":
    if sys.argv[1] == "facts":
        sys.exit(facts_only())
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    main(sys.argv[1], "singapore", extract, places, norm, None, here, HELD, titles=True)
    tidy("singapore", here, norm)
    facts_only()
