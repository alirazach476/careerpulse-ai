"""Real Australian jobs with the employer's own ad text -> reports/australia_jobs/australia_real_ads.csv

Usage: australia_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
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

CITIES = "sydney|melbourne|brisbane|perth|adelaide|canberra|hobart|darwin"
AUSTRALIA = re.compile(rf"(?i)\baustralian?\b|(?-i:\bAUS?\b)|new south wales|(?-i:\b(?:NSW|QLD|TAS|ACT|VIC)\b)|queensland|tasmania|, vic\b|\b(?:{CITIES})\b|gold coast")
ABROAD = re.compile(r"(?i)nova scotia|scotland|ontario|united kingdom|florida|california|kentucky|arkansas|canada|toronto - |united states|netherlands|amsterdam|\blaval\b|omaha|au medical|perth amboy|darwin (?:ct|dr|rd|ave|st)\b|hobart, (?:ny|in)\b|new jersey|sydney ct|brisbane - ca|^ca brisbane|hobart 218|austin|(?-i:^US\b|\bFL\b|[-,] ?US$|\bUSA)|\badelaide st|houston|(?-i:, TX )|"
                    r"(?-i:, (?:A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|NS|ON|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|WI|WV|WY|UK|GB)(?: \d{5})?(?:, (?:US|USA|United States).*)?$)")
ELSEWHERE = {"austintexas", "homedepot"}  # AUS is also Austin airport; Home Depot's Sydney is in Nova Scotia
AU = re.compile(r"(?i)\baustralia\b")
STATES = {"new south wales": "nsw", "queensland": "qld", "victoria": "vic", "tasmania": "tas", "south australia": "sa", "western australia": "wa", "australian capital territory": "act", "northern territory": "nt"}


def in_australia(p):
    return bool(AUSTRALIA.search(p)) and (bool(AU.search(p)) or not ABROAD.search(p))


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and AUSTRALIA.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if in_australia(y.strip())))


def norm(ps):
    """one short form of the places: 'Sydney, New South Wales, Australia' and 'Sydney' match"""
    out = set()
    for p in ps:
        p = p.lower()
        for name, code in STATES.items():
            p = p.replace(name, code)
        words = set(re.sub(r"\b(?:australia|aus?|remote|hybrid|office|hq|greater|area|region|cbd)\b|[^a-z ]", " ", p).split())
        out.add(" ".join(sorted(words if len(words) < 2 else words - set(STATES.values()))))
    return tuple(sorted(out))


def extract(f):
    """Australian rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".australia.json")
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
        for r in json.loads(f.with_suffix(".australia.json").read_text("utf-8")):
            if r["id"] not in last:
                where.update(places(r["locations"]))
            last[r["id"]] = f.stem[:10]
            if len(r["description_html"] or "") > 80:
                text.add(r["id"])
    new = [i for i, d in last.items() if d >= "2026-12-22"]
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & set(new)))
    print(where.most_common(40), [p for p in where if not AU.search(p)][:80])


if __name__ == "__main__":
    if sys.argv[1] == "tidy":
        sys.exit(tidy("australia", in_australia, norm, ELSEWHERE))
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    main(sys.argv[1], "australia", extract, places, norm, None, in_australia, ("india", "usa", "uk", "canada"), titles=True)
    tidy("australia", in_australia, norm, ELSEWHERE)
