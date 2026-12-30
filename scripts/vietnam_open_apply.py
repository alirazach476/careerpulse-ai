"""Real Vietnam jobs from employers' own boards -> reports/vietnam_jobs/vietnam_real_ads.csv

Usage: vietnam_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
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
from uk_open_apply import main

HELD = ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia", "indonesia", "philippines", "thailand")
VN = re.compile(r"(?i)vi[eệ]t ?nam|\bh(?:a|à) ?n(?:o|ộ)i\b|h(?:o|ồ) ch(?:i|í) minh|\bhcmc?\b|\bsai ?gon\b|(?:\bda|đà) ?n(?:a|ẵ)ng\b|\bhai ?phong\b|binh duong|b(?:ì)nh d(?:ư)(?:ơ)ng|dong nai|bac ninh|bac giang|\bcan tho\b|nha trang|vung tau|quang ninh|\blong an\b|hai duong|hung yen|thai nguyen|phu quoc|hoi an\b|\b[dđ][aà] l[aạ]t\b|\bbien hoa\b|vinh phuc|(?-i:\bVNM\b|^VN ?-|^VN$|, VN$)")
ABROAD = re.compile(r"(?i)united states|\busa\b|\bindia\b|brazil|germany|united kingdom|\bchina\b|malaysia|indonesia|philippines|\blaos\b|cambodia|singapore|westminster|, ca\b|health center")


TITLES = [(re.compile(k), v) for k, v in (x.split(" ~ ") for x in """giam sat (?:kinh doanh|ban hang) ~ Sales Supervisor
trinh duoc vien ~ Medical Sales Representative
^(?:\\[.*?\\]\\s*)?(?:senior )?key account\\b ~ Key Account Manager
kinh doanh|ban hang|\\btsr\\b ~ Sales Representative
hai quan ~ Customs Clearance Agent
khai thac|giao nhan ~ Warehouse Assistant
dan decal ~ Production Operator
cham soc khach hang|cskh ~ Customer Service Representative
ke toan ~ Accountant
nhan su|tuyen dung ~ HR Officer
giang vien|giao vien ~ Teacher
lai xe|tai xe ~ Truck Driver
\\bkho\\b ~ Warehouse Assistant
bao tri|bao duong|co dien ~ Maintenance Technician
chat luong|kiem tra ~ Quality Control Inspector
ky su ~ Engineer
ky thuat vien|ky thuat ~ Technician
cong nhan|van hanh|san xuat ~ Production Operator
thuc tap ~ Intern""".split("\n"))]


def plain(title):
    """a Vietnamese title in plain English; used only to choose skills and AI text, the real title is kept"""
    t = ascii_form(title)
    if t == title.lower() and "key account" not in t:
        return title
    return next((v for k, v in TITLES if k.search(t)), title)


def here(p):
    return bool(VN.search(p)) and not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and VN.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if here(y.strip())))


def ascii_form(p):
    """'Hà Nội', 'Ha Noi' and 'Hanoi' in one spelling"""
    p = unicodedata.normalize("NFKD", p.lower().replace("đ", "d")).encode("ascii", "ignore").decode()
    return re.sub(r"\bhcmc?\b|\bsai ?gon\b", "ho chi minh", p.replace("ha noi", "hanoi").replace("da nang", "danang").replace("hai phong", "haiphong"))


def norm(ps):
    """one short form of the places: 'Hanoi, Vietnam' and 'Ha Noi' match, two cities do not"""
    return tuple(sorted({" ".join(sorted(set(re.sub(r"\b(?:vietnam|viet nam|vnm?|apac|asia|thanh pho|tp|city|area|remote|hybrid|office|hq|head office|region|province)\b|[^a-z0-9 ]", " ", ascii_form(p)).split()))) for p in ps}))


def extract(f):
    done = f.with_suffix(".vietnam.json")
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
        for r in json.loads(f.with_suffix(".vietnam.json").read_text("utf-8")):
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
    main(sys.argv[1], "vietnam", extract, places, norm, None, here, HELD, titles=True, english=plain)
    tidy("vietnam", here, norm)
