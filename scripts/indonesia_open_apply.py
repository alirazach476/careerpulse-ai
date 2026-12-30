"""Real Indonesia jobs from employers' own boards -> reports/indonesia_jobs/indonesia_real_ads.csv

Usage: indonesia_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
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

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia")
ID = re.compile(r"(?i)indonesia|\bjakarta\b|surabaya|\bbandung\b|\bbali\b|denpasar|\bbatam\b|\bmedan\b|semarang|tangerang|\bbekasi\b|cikarang|\bbogor\b|\bdepok\b|yogyakarta|makassar|balikpapan|samarinda|karawang|palembang|pekanbaru|sidoarjo|\bgresik\b|\bcilegon\b|\blombok\b|morowali|(?:west|east|central) java\b|jawa (?:barat|timur|tengah)|sumatra|sumatera|kalimantan|sulawesi|(?-i:\bIDN\b)")
ABROAD = re.compile(r"(?i)united states|\busa\b|\bindia\b|brazil|germany|united kingdom|vietnam|\bchina\b|malaysia|kuala lumpur|timor-leste|bali hai|medan pasar|hawaii")


def here(p):
    return bool(ID.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and ID.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if here(y.strip())))


def norm(ps):
    """one short form of the places: 'Surabaya, Indonesia' and 'Surabaya' match, two cities do not"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:indonesia|idn?|apac|asia|dki|raya|daerah khusus ibukota|special capital region of|kota|city|area|remote|hybrid|office|hq|head office|region|province|jawa barat|jawa timur|jawa tengah|west java|east java|central java)\b|[^a-z0-9 ]", " ", p.lower()).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".indonesia.json")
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
        for r in json.loads(f.with_suffix(".indonesia.json").read_text("utf-8")):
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
    main(sys.argv[1], "indonesia", extract, places, norm, None, here, HELD, titles=True)
    tidy("indonesia", here, norm)
