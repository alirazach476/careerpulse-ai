"""Real South Korea jobs from employers' own boards -> reports/korea_jobs/korea_real_ads.csv

Usage: korea_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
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
from korean_titles import english
from uk_open_apply import main

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia", "indonesia", "philippines", "thailand", "vietnam", "japan")
KR = re.compile(r"(?i)\bkorea\b|한국|대한민국|서울|부산|인천|대구|대전|광주|울산|세종|경기|판교|성남|수원|강남|제주|충청|충북|충남|경상|경북|경남|전라|전북|전남|강원|\bs[eé]oul\b|\bbusan\b|\bincheon\b|\bdaegu\b|\bdaejeon\b|\bgwangju\b|\bulsan\b|\bsejong\b|gyeonggi|gyeongsang|chungcheong|\bpangyo\b|seongnam|\bsuwon\b|hwaseong|pyeongtaek|camp humphreys|usag humphreys|\bosan\b|cheonan|cheongju|\bgumi\b|changwon|\bjeju\b|songdo|\byongin\b|\bicheon\b|gangnam|\bansan\b|\bgimpo\b|\bpohang\b|\basan\b|\banyang\b|\bpaju\b|(?-i:\bKOR\b|^KR ?-|^KR$|, KR$)")
ABROAD = re.compile(r"(?i)united states|\busa\b|\bindia\b|brazil|germany|united kingdom|\bchina\b|\bhenan\b|malaysia|indonesia|philippines|thailand|vietnam|singapore|taiwan|\bjapan\b|norway|\bguam\b|marianas|north korea|democratic people|korea ?town|los angeles|, (?:ca|ny|ga|al|tx|nj)\b")


def here(p):
    return bool(KR.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and KR.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if here(y.strip())))


KANJI = {"대한민국": "korea", "한국": "korea", "서울특별시": "seoul", "서울": "seoul", "부산": "busan", "인천": "incheon", "대구": "daegu", "대전": "daejeon", "광주": "gwangju", "울산": "ulsan", "세종": "sejong", "경기도": "gyeonggi", "경기": "gyeonggi", "판교": "pangyo", "성남": "seongnam", "수원": "suwon", "강남": "gangnam", "제주": "jeju"}


def roman(p):
    """'서울', 'Séoul' and 'Seoul' in one spelling"""
    for k, v in KANJI.items():
        p = p.replace(k, f" {v} ")
    return unicodedata.normalize("NFKD", p.lower()).encode("ascii", "ignore").decode()


def norm(ps):
    """one short form of the places: 'Seoul, South Korea' and '서울' match, two cities do not"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:south|republic|of|korea|kor?|kr|rok|apac|asia|si|gu|do|teukbyeolsi|special|metropolitan|city|area|remote|hybrid|office|hq|head office|region|prefecture|metropolis)\b|[^a-z0-9 ]", " ", roman(p)).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".korea.json")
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
        for r in json.loads(f.with_suffix(".korea.json").read_text("utf-8")):
            if r["id"] not in last:
                where.update(places(r["locations"]))
            last[r["id"]] = f.stem[:10]
            if len(r["description_html"] or "") > 80:
                text.add(r["id"])
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print(where.most_common(40), "| ODD:", [p for p in where if not re.search(r"(?i)korea|seoul|서울", p)][:60])


if __name__ == "__main__":
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    main(sys.argv[1], "korea", extract, places, norm, None, here, HELD, titles=True, english=english)
    tidy("korea", here, norm)
