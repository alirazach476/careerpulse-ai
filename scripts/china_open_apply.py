"""Real mainland China jobs from employers' own boards -> reports/china_jobs/china_real_ads.csv

Usage: china_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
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
from chinese_titles import english
from uk_open_apply import main

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia", "indonesia", "philippines", "thailand", "vietnam", "japan", "korea")
CITY = {"beijing": "北京", "shanghai": "上海", "shenzhen": "深圳", "guangzhou": "广州", "suzhou": "苏州", "hangzhou": "杭州", "chengdu": "成都", "nanjing": "南京", "wuhan": "武汉", "tianjin": "天津", "dalian": "大连", "xian": "西安", "qingdao": "青岛", "wuxi": "无锡", "chongqing": "重庆", "dongguan": "东莞", "ningbo": "宁波", "xiamen": "厦门", "zhuhai": "珠海", "foshan": "佛山",
        "changzhou": "常州", "kunshan": "昆山", "jiaxing": "嘉兴", "hefei": "合肥", "shenyang": "沈阳", "jinan": "济南", "zhengzhou": "郑州", "changsha": "长沙", "fuzhou": "福州", "kunming": "昆明", "taicang": "太仓", "nantong": "南通", "yantai": "烟台", "harbin": "哈尔滨", "changchun": "长春", "guiyang": "贵阳", "nanchang": "南昌", "nanning": "南宁", "wenzhou": "温州", "huizhou": "惠州", "zhongshan": "中山", "sanya": "三亚", "haikou": "海口",
        "guangdong": "广东", "jiangsu": "江苏", "zhejiang": "浙江", "sichuan": "四川", "shandong": "山东", "hubei": "湖北", "hunan": "湖南", "fujian": "福建", "anhui": "安徽", "liaoning": "辽宁", "hebei": "河北", "henan": "河南", "shaanxi": "陕西", "hainan": "海南", "jiangxi": "江西", "yunnan": "云南"}
CN = re.compile(r"(?i)\bchina\b|中国|\bprc\b|xi['’ ]an\b|\bzhangjiagang\b|\bzhenjiang\b|\byangzhou\b|\bshaoxing\b|\bhuzhou\b|\btaizhou\b|\bjinhua\b|\bchangshu\b|\bweifang\b|\blanzhou\b|\burumqi\b|\btaiyuan\b|shijiazhuang|\b(?:" + "|".join(c for c in CITY if c != "xian") + r")\b|" + "|".join(CITY.values()) + r"|(?-i:\bCHN\b|^CN ?-|^CN$|, CN$)")
WIDE = re.compile(r"(?i)hong ?kong|香港|macau|macao|澳门|taiwan|taipei|台北|台湾|臺|(?-i:\bHKG?\b|\bTWN?\b|\bMAC\b)")  # read once, kept in the cache; not part of this file
ABROAD = re.compile(r"(?i)united states|\busa\b|\bu\.s\.|\bindia\b|brazil|germany|united kingdom|malaysia|indonesia|philippines|thailand|vietnam|singapore|taiwan|taipei|台湾|台北|hong ?kong|香港|maca[uo]|澳门|\bjapan\b|\bkorea\b|china ?town|china (?:lake|grove|spring|basin|hat)|south china(?: sea|,)|越南|kowloon|basement|kindercare|puchong|san antonio|indochina|, (?:me|maine|ca|ny|ga|al|tx|nj|nc|mi)\b|(?-i:\bHKG?\b|\bTWN?\b)")


WRONG_LAND = re.compile(r"(?i)^((?:" + "|".join(CITY) + r"|xi['’]an), china), united states.*")


def here(p):
    return bool(CN.search(p)) and not ABROAD.search(p)


def places(locs):
    locs = [WRONG_LAND.sub(r"\1", x) for x in locs or [] if x]  # one board adds the USA to every place
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and CN.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if here(y.strip())))


KANJI = {"中国": "china", **{v: k for k, v in CITY.items()}}


def roman(p):
    """'上海' and 'Shanghai' in one spelling"""
    for k, v in KANJI.items():
        p = p.replace(k, f" {v} ")
    return unicodedata.normalize("NFKD", re.sub(r"xi['’ ]an\b", "xian", p.lower())).encode("ascii", "ignore").decode()


def norm(ps):
    """one short form of the places: 'Shanghai, China' and '上海市' match, two cities do not"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:peoples?|people s|republic|of|china|chn?|cn|prc|mainland|apac|asia|sheng|shi|qu|district|province|municipality|city|area|remote|hybrid|office|hq|head office|region|prefecture|metropolis)\b|[^a-z0-9 ]", " ", roman(p)).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".china.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if any(y and (CN.search(y) or WIDE.search(y)) for y in x or [])]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def count(folder):
    files, last, text, where = sorted(Path(folder).glob("*.parquet")), {}, set(), Counter()
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(extract, files))
    for f in files:
        for r in json.loads(f.with_suffix(".china.json").read_text("utf-8")):
            if not places(r["locations"]):
                continue
            if r["id"] not in last:
                where.update(places(r["locations"]))
            last[r["id"]] = f.stem[:10]
            if len(r["description_html"] or "") > 80:
                text.add(r["id"])
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print(where.most_common(40), "| ODD:", [p for p in where if not re.search(r"(?i)china|CN|shanghai|beijing|shenzhen", p)][:60])


if __name__ == "__main__":
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    main(sys.argv[1], "china", extract, places, norm, None, here, HELD, titles=True, english=english)
    tidy("china", here, norm)
