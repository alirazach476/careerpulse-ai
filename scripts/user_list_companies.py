"""Clean + merge the two company lists supplied by the owner; one row per company."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data/reference/user_lists"
SUF = re.compile(r"(?i)\b(pvt|private|ltd|limited|inc|llc|llp|smc|pte|co|corporation|int)\b\.?")
# rows that are search phrases or categories, not company names
GENERIC = re.compile(r"(?i)^(ai development company|digital media marketing agency.*|software company|web development|mobile application developer|online business development|"
                     r"digital marketing (agency|servicess|agency pakistan)|website design (& development|services.*)|software house in islamabad|web development in lahore|"
                     r"erp software solution|advertising agency|best (web hosting|digital marketing|software solutions).*|hospital management system|vps hosting in pakistan|"
                     r"the best point of sale|free chat messenger|career counseling|cloud email server|karachi web design company|20th floor|glass designing.*|"
                     r"iso 9001.*|software and mobile app development company|web developers|mern stack web design company|softwaredevelopmentcompanyusa|"
                     r"download payroll software|facebook marketing in pakistan.*|crown sportswear.*|web and mobile solutions|p@sha|acted|chemonics.*)$")


def core(name):
    n = re.split(r"\s+[-–~|/]\s+|\s*:-|\s\(|\s*\[", name)[0]
    return re.sub(r"\s+", " ", re.sub(r"[().,*#]", " ", SUF.sub(" ", n))).strip()


def key(name):
    if re.search(r"[\u0e00-\u0e7f\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7a3]", name):  # Thai, Japanese, Chinese, Korean: keep their letters
        return re.sub(r"[\W_]+|주식회사", "", re.sub(r"\((?:주|유|재|사)\)|㈜", "", name.lower()))
    return re.sub(r"[^a-z0-9]", "", core(name).lower())


def any_key(n):
    """key() for names that may be in Russian, Greek, Arabic ...: it would drop those letters and make different employers one"""
    return re.sub(r"[\W_]+", "", n.casefold()) if re.search("[\u0370-\u0dff]", n) else key(n)


def no_staff_names(title):
    """one factory group writes the person who leaves into the title, 'MNM515 PME 技術副理 (name)': names are not kept"""
    if not re.match(r"MN[A-Z]\d{3}|MVM\d{3}", title):
        return title
    title = re.sub(r"[(（][^)）]*[)）]?", " ", title)
    return " ".join(re.sub(r"[\u4e00-\u9fff]?氏[\u4e00-\u9fff]+", " ", title).split())


def load():
    rows = [(r["Company_Name"], r["Location"].split(",")[0], "", "top_list")
            for r in csv.DictReader(open(D / "top_software_companies.csv", encoding="utf-8-sig"))]
    rows += [(r["Company Name"], r["City"], r["Contact No"] or "", "software_houses")
             for r in csv.DictReader(open(D / "software_houses_pk.csv", encoding="utf-8-sig"))]
    out, generic = {}, []
    for n, city, ph, src in rows:
        n = (n or "").strip()
        if not n:
            continue
        if GENERIC.match(n):
            generic.append(n)
            continue
        e = out.setdefault(key(n), dict(company=n, core=core(n), cities=[], phones=[], lists=[]))
        for f, v in (("cities", (city or "").strip()), ("lists", src)):
            if v and v not in e[f]:
                e[f].append(v)
        for p in re.split(r"[,/;]", ph):
            p = re.sub(r"\D", "", p)[-7:]
            if len(p) == 7 and len(set(p)) > 3:
                e["phones"].append(p)
    return len(rows), out, generic


if __name__ == "__main__":
    n, o, g = load()
    print(n, "rows ->", len(o), "companies;", len(g), "generic rows left out:", g)
    print(json.dumps([v["core"] for v in o.values()], ensure_ascii=False))
