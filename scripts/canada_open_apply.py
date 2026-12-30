"""Real Canadian jobs with the employer's own ad text -> reports/canada_jobs/canada_real_ads.csv

Usage: canada_open_apply.py FOLDER   (Open-Apply snapshots, see uk_open_apply.py)
Job Bank's open data (data/reference/canada/) is not mixed in: it names no employers and holds no ad text.
"""
import csv
import html
import json
import re
import sys
from collections import Counter

import pyarrow.parquet as pq
from india_open_apply import squash
from uk_open_apply import COLS, SISTERS, main
from usa_tidy import NOT_A_JOB, TEST_BOARD
from user_list_companies import ROOT, key

PROVINCES = dict(x.split("=") for x in "ontario=ON|québec=QC|quebec=QC|british columbia=BC|alberta=AB|manitoba=MB|saskatchewan=SK|nova scotia=NS|new brunswick=NB|newfoundland and labrador=NL|newfoundland=NL|prince edward island=PE".split("|"))
CITIES = "toronto|montr[eé]al|calgary|edmonton|winnipeg|mississauga|saskatoon"
# NL, PE and SK are also the Netherlands, Peru and Slovakia, so these codes need a known town
CANADA = re.compile(rf"(?i)\bcanada\b|\bcanadian\b|(?-i:\bCAN\b)|(?-i:[,-] ?(?:ON|QC|BC|AB|MB|NS|NB)\b)|(?:st\.? john'?s|mount pearl|corner brook|gander), nl\b|(?:charlottetown|summerside), pe\b|(?:regina|moose jaw|prince albert|swift current|yorkton), sk\b|"
                    rf"[,-]\s*ontario\b|^\W*(?:remote\W+)?ontario\W*(?:remote\W*)?$|qu[eé]bec|british columbia|\balberta\b(?!, va)|manitoba|saskatchewan|nova scotia|newfoundland|prince edward island|\b(?:{CITIES})\b|^\W*(?:vancouver|ottawa)\W*(?:office|hq|hybrid|remote)?\W*$")
ABROAD = re.compile(r"(?i)canada (?:square|water|street|st\b|dr|rd|road|blvd|ave)|la canada|tijuana|mexicali|ensenada|tecate|baja california|, mexico$|alberta drive|\bus-ca-ontario|ontario, (?:california|oregon|ohio|new york)|"
                    r"(?-i:, (?:A[KLRZ]|CO|CT|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY])(?: \d{5})?(?:, (?:US|USA|United States).*)?$)")


def in_canada(p):
    return bool(CANADA.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and CANADA.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if in_canada(y.strip())))


def norm(ps):
    """one short form of the places: 'Toronto, Ontario, Canada' and 'Toronto, ON' match"""
    out = set()
    for p in ps:
        p = re.sub(r"\b[A-Z]\d[A-Z] ?\d[A-Z]\d\b", " ", p).lower().replace("é", "e")
        for name, code in PROVINCES.items():
            p = p.replace(name, code.lower())
        words = set(re.sub(r"\b(?:canada|can|ca|remote|hybrid|office|hq|greater|area|region)\b|[^a-z ]", " ", p).split())
        out.add(" ".join(sorted(words if len(words) < 2 else words - {c.lower() for c in PROVINCES.values()})))
    return tuple(sorted(out))


def extract(f):
    """Canadian rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".canada.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if places(x)]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def words(s):
    """letters and digits of any script: squash() drops Japanese and Thai letters, so different jobs would look alike"""
    return re.sub(r"[\W_]+", "", s.lower())


def tidy(tag="canada", here=in_canada, norm=norm, abroad=()):
    """last pass over the finished file: readable names, places abroad, the same full ad text on two boards"""
    csv.field_size_limit(10**9)
    f, c, seen, rows = ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv", Counter(), set(), []
    fix = dict(x.split("=", 1) for x in (ROOT / "data/reference/usa_company_names.txt").read_text("utf-8").strip().split("|"))
    every = sorted(csv.DictReader(f.open(encoding="utf-8-sig")), key=lambda r: ("closed" in r["data_type"], "not rechecked" in r["may_be_closed"]))
    for r in every:
        q, title = squash(r["company"]), words(r["job_title"])
        ps = [p for p in r["location"].split("; ") if here(p)]
        if not ps or q in abroad:
            c["place abroad"] += 1
            continue
        if NOT_A_JOB.search(r["job_title"]) or q in TEST_BOARD or r["description"].lower().startswith("dear vendor"):
            c["not a vacancy"] += 1
            continue
        r["company"], r["location"] = fix.get(q, r["company"]), "; ".join(ps)
        r["description"] = html.unescape(r["description"])
        if q in SISTERS:  # one events firm, the same ads on each board
            r["company"] = "Private Equity Insights"
        same_ad, same_job = (title, words(r["description"]) if "AI-written" not in r["data_type"] else r["job_url"]), (key(r["company"]), title, norm(ps))
        if same_ad in seen or same_job in seen:
            c["repeat"] += 1
            continue
        seen |= {same_ad, same_job}
        rows.append(r)
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with f.open("w", newline="", encoding="utf-8-sig") as out:
        w = csv.DictWriter(out, COLS)
        w.writeheader()
        w.writerows(rows)
    print("tidy:", dict(c), "|", len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers")


if __name__ == "__main__":
    if sys.argv[1] == "tidy":
        sys.exit(tidy())
    main(sys.argv[1], "canada", extract, places, norm, None, in_canada, "india usa uk australia germany uae saudi qatar kuwait bahrain oman singapore malaysia indonesia philippines thailand vietnam japan korea china hongkong macau taiwan france pakistan italy".split(), titles=True)
    tidy()
