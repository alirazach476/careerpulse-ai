"""Real jobs in Saudi Arabia, Qatar, Kuwait, Bahrain and Oman from employers' own boards -> reports/<country>_jobs/<country>_real_ads.csv

Usage: gulf_open_apply.py FOLDER count | FOLDER COUNTRY ... | once
FOLDER holds the Open-Apply snapshots (see uk_open_apply.py). "count" only reads and counts;
"once" runs last and keeps a job that is offered in several of these countries in one file only.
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
from uk_open_apply import main
from user_list_companies import ROOT, key

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae")
RX = {
    "saudi": r"saudi|\briyadh\b|\bjedd?ah?\b|\bdammam\b|\bkhobar\b|\bdhahran\b|\bjubail\b|\byanbu\b|\bmakkah\b|\bmadinah\b|\bneom\b|\btabuk\b|\babha\b|\bqassim\b|\bjazan\b|\brabigh\b|(?-i:\bKSA\b|\bSAU\b)",
    "qatar": r"\bqatar\b|\bdoha\b|\blusail\b|ras laffan|\bmesaieed\b|al udeid|(?-i:\bQAT\b)",
    "kuwait": r"\bkuwait\b|camp arifjan|camp buehring|ali al salem|(?-i:\bKWT\b)",
    "bahrain": r"\bbahrain\b(?! tower)|\bmanama\b|\bmuharraq\b|(?-i:\bBHR\b)",
    "oman": r"\boman\b|\bmuscat\b|\bsalalah\b|\bduqm\b|\bsohar\b|\bsuhar\b|\bnizwa\b|(?-i:\bOMN\b)",
}
RX = {k: re.compile("(?i)" + v) for k, v in RX.items()}
ABROAD = re.compile(r"(?i)united states|\busa\b|\bindia\b|brazil|germany|united kingdom")
DROP = re.compile(r"(?i)kingdom of|saudi arabia|\b(?:saudi|ksa|sau|sa|qatar|qat|qa|kuwait|kwt|kw|bahrain|bhr|bh|oman|omn|om|remote|hybrid|office|hq|city|area|region|province|al|state of|sultanate of)\b|[^a-z ]")


class Country:
    """the place rules of one country; an object rather than a closure, so that it can go to a worker process"""

    def __init__(self, tag):
        self.tag = tag

    def here(self, p):
        return bool(RX[self.tag].search(p)) and not ABROAD.search(p)

    def places(self, locs):
        return list(dict.fromkeys(y.strip() for x in locs or [] if x and RX[self.tag].search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if self.here(y.strip())))


def norm(ps):
    """one short form of the places: 'Riyadh, Riyadh, Saudi Arabia' and 'Riyadh' match"""
    return tuple(sorted({" ".join(sorted(set(DROP.sub(" ", p.lower()).split()))) for p in ps}))


def extract(f):
    """rows of one file for each of the five countries, kept beside it so that a second run is quick"""
    if all(f.with_suffix(f".{t}.json").exists() for t in RX):
        return
    pf, out = pq.ParquetFile(f), {t: [] for t in RX}
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        locs = pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()
        keep = [i for i, x in enumerate(locs) if any(Country(t).places(x) for t in RX)]
        if keep:
            for r in pf.read_row_group(g, columns=cols).take(keep).to_pylist():
                for t in RX:
                    if Country(t).places(r["locations"]):
                        out[t].append(r)
    for t, rows in out.items():
        f.with_suffix(f".{t}.json").write_text(json.dumps(rows, ensure_ascii=False, default=str), "utf-8")


def count(folder):
    files = sorted(Path(folder).glob("*.parquet"))
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(extract, files))
    for t in RX:
        last, text, where = {}, set(), Counter()
        for f in files:
            for r in json.loads(f.with_suffix(f".{t}.json").read_text("utf-8")):
                if r["id"] not in last:
                    where.update(Country(t).places(r["locations"]))
                last[r["id"]] = f.stem[:10]
                if len(r["description_html"] or "") > 80:
                    text.add(r["id"])
        new = {i for i, d in last.items() if d >= "2026-12-22"}
        print("==", t, len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
        print(where.most_common(25), "| ODD:", [p for p in where if not re.search(rf"(?i){t}", p)][:45])


def once():
    csv.field_size_limit(10**9)
    seen = set()
    for t in RX:
        f = ROOT / f"reports/{t}_jobs/{t}_real_ads.csv"
        with f.open(encoding="utf-8-sig", newline="") as src:
            rd = csv.DictReader(src)
            cols, rows = rd.fieldnames, list(rd)
        keep = [r for r in rows if r["job_url"] not in seen]
        seen |= {r["job_url"] for r in rows}
        new = f.with_suffix(".tmp")
        with new.open("w", encoding="utf-8-sig", newline="") as dst:
            w = csv.DictWriter(dst, cols)
            w.writeheader()
            w.writerows(keep)
        os.replace(new, f)
        print(t, len(keep), "jobs,", len({key(r["company"]) for r in keep}), "employers; in an earlier Gulf file:", len(rows) - len(keep))


if __name__ == "__main__":
    if sys.argv[1] == "once":
        sys.exit(once())
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    for t in sys.argv[2:]:
        c = Country(t)
        main(sys.argv[1], t, extract, c.places, norm, None, c.here, HELD, titles=True)
        tidy(t, c.here, norm)
