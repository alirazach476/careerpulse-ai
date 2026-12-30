"""Real Pakistan jobs from employers' own boards -> reports/pakistan_jobs/pakistan_real_ads.csv   (jobs already in reports/pk_jobs/pakistan_jobs_combined.csv are left out)

Usage: pakistan_open_apply.py FOLDER   (Open-Apply snapshots, see uk_open_apply.py)
"""
import csv
import json
import re
import sys

import pyarrow.parquet as pq
from canada_open_apply import tidy, words
from uk_open_apply import COLS, main
from user_list_companies import ROOT, key

CITIES = "karachi|lahore|islamabad|rawalpindi|faisalabad|peshawar|multan|sialkot|gujranwala|quetta|sukkur|bahawalpur|abbottabad"
PAKISTAN = re.compile(rf"(?i)pakistan|(?-i:\bPAK\b)|\b(?:{CITIES})\b|(?-i:^PK\b|, ?PK$)")


def in_pakistan(p):
    return bool(PAKISTAN.search(p)) and not re.search(r"(?i)(?:^|, )(?:india|bangladesh)$|united states", p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and PAKISTAN.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if in_pakistan(y.strip())))


def norm(ps):
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:pakistan|pak|pk|per|remote|hybrid|on ?site|office|hq|hub|sindh|punjab|capital|territory|federal|area|city)\b|[^a-z ]", " ", p.lower()).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".pakistan.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if any(y and PAKISTAN.search(y) for y in x or [])]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def held():
    """(company, title) and links of the main Pakistan file"""
    csv.field_size_limit(10**9)
    pairs, urls = set(), set()
    with (ROOT / "reports/pk_jobs/pakistan_jobs_combined.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["data_type"].startswith("real"):
                pairs.add((key(r["company"]), words(r["job_title"])))
                urls.add(r["job_url"])
    return pairs, urls


def drop_held():
    f = ROOT / "reports/pakistan_jobs/pakistan_real_ads.csv"
    pairs, urls = held()
    with f.open(encoding="utf-8-sig") as src:
        every = list(csv.DictReader(src))
    rows = [r for r in every if r["job_url"] not in urls and (key(r["company"]), words(r["job_title"])) not in pairs]
    with f.open("w", newline="", encoding="utf-8-sig") as out:
        w = csv.DictWriter(out, COLS)
        w.writeheader()
        w.writerows(rows)
    print("already in the main Pakistan file:", len(every) - len(rows), "| left:", len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers")


if __name__ == "__main__":
    if sys.argv[1] != "tidy":
        others = "india usa uk canada australia germany uae saudi qatar kuwait bahrain oman singapore malaysia indonesia philippines thailand vietnam japan korea china hongkong macau taiwan france".split()
        main(sys.argv[1], "pakistan", extract, places, norm, None, in_pakistan, others, titles=True)
    tidy("pakistan", in_pakistan, norm)
    drop_held()
