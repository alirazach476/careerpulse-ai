"""One list of every sports and live-entertainment job in the project -> reports/sports_jobs/all_sports_jobs.csv

Takes the new sports ads, the jobs of the same boards already kept in the country files, and the AI-written profiles.
Usage: sports_list.py FOLDER      FOLDER holds the snapshots (many employers link to their own website, so jobs are found by link, not by board address).
It is a view for reading: every row is also in the master list, so never add this file to the master.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from build_all_jobs import COLS, FILES, R, record_type
from sports_open_apply import TAG, board_of, boards
from user_list_companies import any_key

csv.field_size_limit(10**9)
OUT = R / "sports_jobs/all_sports_jobs.csv"


def by_link(folder):
    return {r["apply_url"]: boards()[r["source_slug"].lower()] for f in Path(folder).glob(f"*.{TAG}.json") for r in json.loads(f.read_text("utf-8"))}


def sports_rows(links, files=FILES):
    """(dataset, kind of organisation, row) for each sports job, each job link once"""
    seen = set()
    for label, f in files:
        own = f.startswith("sports_jobs/")
        if not own and not f.endswith("_real_ads.csv"):
            continue
        with (R / f).open(encoding="utf-8-sig", newline="") as src:
            for r in csv.DictReader(src):
                link = r.get("job_url") or ""
                name, kind = links.get(link) or board_of(link) or ("", "")
                if not (own or name):
                    continue
                if link and link in seen:  # the same job, listed in two countries
                    continue
                seen.add(link)
                yield label, kind or "sports body (AI-written profile)", r | {"company": name or r["company"]}


def main(folder):
    n, real, ai = Counter(), {}, {}
    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, ["kind_of_organisation", *COLS], extrasaction="ignore", restval="")
        w.writeheader()
        for label, kind, r in sports_rows(by_link(folder)):
            t = record_type(r["data_type"])
            n[t] += 1
            (ai if t.startswith("AI") else real).setdefault(any_key(r["company"]), r["company"])
            w.writerow(r | dict(kind_of_organisation=kind, dataset=label, record_type=t, closed_or_date_note=r.get("may_be_closed") or ""))
    print(sum(n.values()), "sports jobs", dict(n), "| employers with real ads", len(real), "| bodies with AI profiles", len(ai), "| both:", [ai[k] for k in ai.keys() & real.keys()])


if __name__ == "__main__":
    main(sys.argv[1])
