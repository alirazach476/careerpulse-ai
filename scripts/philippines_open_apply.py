"""Real Philippines jobs from employers' own boards -> reports/philippines_jobs/philippines_real_ads.csv

Usage: philippines_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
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

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia", "indonesia")
PH = re.compile(r"(?i)philippines|\bmanila\b|\bmakati\b|\btaguig\b|quezon city|\bcebu\b|\bdavao\b|\bpasig\b|mandaluyong|bonifacio global|\bBGC\b|\bcavite\b|batangas|\biloilo\b|\bbacolod\b|\bbaguio\b|muntinlupa|\balabang\b|\bpasay\b|para[nñ]aque|pampanga|\btarlac\b|cagayan de oro|\bbulacan\b|dumaguete|zamboanga|\bcalamba\b|\bortigas\b|clark freeport|\bsubic\b|(?-i:\bPHL\b|^PH\b|, PH$)")
ABROAD = re.compile(r"(?i)united states|\busa\b|\bindia\b|brazil|germany|united kingdom|vietnam|\bchina\b|malaysia|indonesia|arkansas|manila, (?:ar|ut|ca)\b|manila township|philadelphia|walnut|rittenhouse|hunting park|\bPA PHL\b|\bpa\b, phl")


def here(p):
    return bool(PH.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and PH.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if here(y.strip())))


def norm(ps):
    """one short form of the places: 'Makati, Philippines' and 'Makati' match, two cities do not"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:philippines|the|phl?|apac|asia|metro|metropolitan|national capital region|ncr|city|area|remote|hybrid|office|hq|head office|region|province)\b|[^a-z0-9 ]", " ", p.lower()).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".philippines.json")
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
        for r in json.loads(f.with_suffix(".philippines.json").read_text("utf-8")):
            if r["id"] not in last:
                where.update(places(r["locations"]))
            last[r["id"]] = f.stem[:10]
            if len(r["description_html"] or "") > 80:
                text.add(r["id"])
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print(where.most_common(40), "| ODD:", [p for p in where if not re.search(r"(?i)singapore", p)][:60])


if __name__ == "__main__":
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    main(sys.argv[1], "philippines", extract, places, norm, None, here, HELD, titles=True)
    tidy("philippines", here, norm)
