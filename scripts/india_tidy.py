"""Last pass over reports/india_jobs/india_real_ads.csv, after fix_employer_names.py: drops non-vacancies, demo and internal boards, jobs already kept
under another country (same link) and repeats that appear once employer names are corrected."""
import csv
import os
import re
from collections import Counter

from india_open_apply import city, squash
from usa_tidy import NOT_A_JOB, TEST_BOARD
from user_list_companies import ROOT, key

INTERNAL = TEST_BOARD | {"demouipathcom", "remotereferralboardinternaluseonly"}
words = lambda s: re.sub(r"\W+", " ", s.lower()).strip()  # noqa: E731


def main():
    csv.field_size_limit(10**9)
    f, c, abroad, seen, out = ROOT / "reports/india_jobs/india_real_ads.csv", Counter(), set(), set(), []
    for p in (ROOT / "reports").glob("*_jobs/*_real_ads.csv"):
        if p != f:
            with p.open(encoding="utf-8-sig") as src:
                abroad |= {r["job_url"] for r in csv.DictReader(src)}
    with f.open(encoding="utf-8-sig") as src:
        rd = csv.DictReader(src)
        cols, rows = rd.fieldnames, list(rd)
    rows.sort(key=lambda r: ("closed" in r["data_type"], "not rechecked" in r["may_be_closed"], "AI-written" in r["data_type"]))
    for r in rows:
        title = words(r["job_title"])
        job, ad = (key(r["company"]), title, city([r["location"]]) or words(r["location"])), (title, r["job_url"] if "AI-written" in r["data_type"] else words(r["description"]))
        if NOT_A_JOB.search(r["job_title"]) or squash(r["company"]) in INTERNAL:
            c["not a vacancy, or a demo or internal board"] += 1
        elif r["job_url"] in abroad:
            c["kept under another country"] += 1
        elif job in seen or ad in seen or r["job_url"] in seen:
            c["repeat"] += 1
        else:
            seen |= {job, ad, r["job_url"]}
            c["closed" if "closed" in r["data_type"] else "not rechecked" if "not rechecked" in r["may_be_closed"] else "listed"] += 1
            c["AI-written description" if "AI-written" in r["data_type"] else "ad text"] += 1
            out.append(r)
    out.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    tmp = f.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8-sig") as dst:
        w = csv.DictWriter(dst, cols)
        w.writeheader()
        w.writerows(out)
    os.replace(tmp, f)
    print(len(out), "jobs", len({key(r["company"]) for r in out}), "companies", dict(c), "| blank", sum(not (r["skills"] and r["description"] and r["company"]) for r in out))


if __name__ == "__main__":
    main()
