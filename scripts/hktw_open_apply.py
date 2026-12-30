"""Real jobs in Hong Kong, Macau and Taiwan from employers' own boards -> reports/<tag>_jobs/<tag>_real_ads.csv

Usage: hktw_open_apply.py FOLDER [hongkong macau taiwan]   (china_open_apply.py has already read these places into *.china.json)
"""
import json
import re
import sys

from canada_open_apply import tidy
from china_open_apply import HELD
from chinese_titles import english
from uk_open_apply import main

HELD = (*HELD, "china")
RX = {
    "hongkong": r"hong ?-?kong|香港|\bkowloon\b|(?-i:\bHKG?\b)",
    "macau": r"\bmaca[uo]\b|澳门|澳門|\bcotai\b|\btaipa\b",
    "taiwan": r"taiwan|taipei|台北|台湾|台灣|臺|新竹|高雄|桃園|台中|台南|hsin ?-?chu\b|kaohsiung|taoyuan|taichung|tainan|(?-i:\bTWN\b|^TW ?-|, TW$)",
}
RX = {k: re.compile("(?i)" + v) for k, v in RX.items()}
ABROAD = re.compile(r"(?i)hunt valley|hong kong (?:&|and) macau$|zhuhai|hengqin|united states|\busa\b|\bindia\b|brazil|germany|united kingdom|malaysia|indonesia|philippines|thailand|vietnam|越南|singapore|\bjapan\b|\bkorea\b|\bfrance\b|, (?:ca|ny|tx|nj|il|ky|ga)\b")
NAMES = {"台北": "taipei", "臺北": "taipei", "新竹": "hsinchu", "高雄": "kaohsiung", "桃園": "taoyuan", "台中": "taichung", "臺中": "taichung", "台南": "tainan", "臺南": "tainan", "香港": "hong kong", "台灣": "taiwan", "臺灣": "taiwan", "hsin-chu": "hsinchu", "hsin chu": "hsinchu", "hong-kong": "hong kong", "hongkong": "hong kong"}
DROP = re.compile(r"\b(?:hong|kong|sar|hkg?|china|chn|taiwan|twn?|province|of|republic|roc|maca[uo]|apac|asia|remote|hybrid|office|hq|city|area|county|district)\b|[^a-z0-9 ]")


class Place:
    """the place rules of one territory; an object, so that it can go to a worker process"""

    def __init__(self, tag):
        self.tag = tag

    def here(self, p):
        return bool(RX[self.tag].search(p)) and not (ABROAD.search(p) and not (self.tag == "hongkong" and p.lower().endswith("macau")))

    def places(self, locs):
        return list(dict.fromkeys(y.strip() for x in locs or [] if x and RX[self.tag].search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if self.here(y.strip())))


def norm(ps):
    out = set()
    for p in ps:
        p = p.lower()
        for k, v in NAMES.items():
            p = p.replace(k, f" {v} ")
        out.add(" ".join(sorted(set(DROP.sub(" ", p).split()))))
    return tuple(sorted(out))


def extract(f):
    """sort the rows china_open_apply.py has read into one small file for each territory"""
    if all(f.with_suffix(f".{t}.json").exists() for t in RX):
        return
    rows = json.loads(f.with_suffix(".china.json").read_text("utf-8"))
    for t in RX:
        f.with_suffix(f".{t}.json").write_text(json.dumps([r for r in rows if Place(t).places(r["locations"])], ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    for i, t in enumerate(sys.argv[2:] or RX):
        c = Place(t)
        main(sys.argv[1], t, extract, c.places, norm, None, c.here, (*HELD, *list(RX)[:list(RX).index(t)]), titles=True, english=english)
        tidy(t, c.here, norm)
