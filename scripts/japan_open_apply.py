"""Real Japan jobs from employers' own boards -> reports/japan_jobs/japan_real_ads.csv

Usage: japan_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from canada_open_apply import tidy
from japanese_titles import english
from uk_open_apply import main

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia", "indonesia", "philippines", "thailand", "vietnam")
JP = re.compile(r"(?i)japan|日本|東京|大阪|横浜|名古屋|福岡|京都|神戸|札幌|広島|仙台|千葉|埼玉|神奈川|\bt[oō]ky[oō]\b|\b[oō]saka\b|yokohama|nagoya|\bkyoto\b|fukuoka|\bkobe\b|sapporo|hiroshima|\bsendai\b|\bchiba\b|saitama|kanagawa|shizuoka|\bokinawa\b|hokkaido|tsukuba|ibaraki|tochigi|\bgunma\b|\bhyogo\b|\baichi\b|yokosuka|iwakuni|\bmisawa\b|sasebo|\batsugi\b|\bkadena\b|\bkumamoto\b|\bniigata\b|\bnagano\b|(?-i:\bJPN\b|^JP ?-|^JP$|, JP$)")
ABROAD = re.compile(r"(?i)united states|\busa\b|\bindia\b|brazil|germany|united kingdom|\bchina\b|malaysia|indonesia|philippines|thailand|vietnam|singapore|taiwan|\bkorea\b|manila|makati|taguig|muntinlupa|cebu|cavite|japan ?town|little tokyo|los angeles|, ca\b")


def here(p):
    return bool(JP.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and JP.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if here(y.strip())))


KANJI = {"日本": "japan", "東京都": "tokyo", "東京": "tokyo", "大阪府": "osaka", "大阪": "osaka", "横浜": "yokohama", "名古屋": "nagoya", "福岡": "fukuoka", "京都": "kyoto", "神戸": "kobe", "札幌": "sapporo", "広島": "hiroshima", "仙台": "sendai", "千葉": "chiba", "埼玉": "saitama", "神奈川": "kanagawa"}


def roman(p):
    """'東京', 'Tōkyō' and 'Tokyo' in one spelling"""
    for k, v in KANJI.items():
        p = p.replace(k, f" {v} ")
    return unicodedata.normalize("NFKD", p.lower()).encode("ascii", "ignore").decode()


def norm(ps):
    """one short form of the places: 'Tokyo, Japan' and '東京' match, two cities do not"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:japan|jpn?|apac|asia|to|fu|shi|ku|city|area|remote|hybrid|office|hq|head office|region|prefecture|metropolis)\b|[^a-z0-9 ]", " ", roman(p)).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".japan.json")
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
        for r in json.loads(f.with_suffix(".japan.json").read_text("utf-8")):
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
    main(sys.argv[1], "japan", extract, places, norm, None, here, HELD, titles=True, english=english)
    tidy("japan", here, norm)
