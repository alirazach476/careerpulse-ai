"""Real US jobs still listed in the newest Open-Apply snapshots, full employer ad text only -> reports/usa_jobs/usa_real_ads.csv

Usage: usa_open_apply.py FOLDER [slugs]   ("slugs" only writes the list of employer boards, for name look-up)
Dataset: https://huggingface.co/datasets/edwarddgao/open-apply-jobs (MIT; the ad texts belong to the employers). SmartRecruiters rows are not used.
US places are checked against the Census Bureau's 2024 gazetteer, because codes such as DE, IN, CA and CO are also country codes.
"""
import csv
import functools
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq
from collect_pk_portals import scrub
from india_open_apply import BANNED, BOARD_WORDS, names, nice_name, squash
from skill_gaps import add_skills
from skills_vocab import skills
from user_list_companies import ROOT, key

from ingestion.core.models import html_to_text

NEWEST, SINCE = "2026-12-25", "2026-12-23"
STATES = dict(x.split("=") for x in (
    "alabama=AL|alaska=AK|arizona=AZ|arkansas=AR|california=CA|colorado=CO|connecticut=CT|delaware=DE|district of columbia=DC|florida=FL|georgia=GA|hawaii=HI|idaho=ID|illinois=IL|indiana=IN|iowa=IA|kansas=KS|"
    "kentucky=KY|louisiana=LA|maine=ME|maryland=MD|massachusetts=MA|michigan=MI|minnesota=MN|mississippi=MS|missouri=MO|montana=MT|nebraska=NE|nevada=NV|new hampshire=NH|new jersey=NJ|new mexico=NM|new york=NY|"
    "north carolina=NC|north dakota=ND|ohio=OH|oklahoma=OK|oregon=OR|pennsylvania=PA|rhode island=RI|south carolina=SC|south dakota=SD|tennessee=TN|texas=TX|utah=UT|vermont=VT|virginia=VA|washington=WA|west virginia=WV|wisconsin=WI|wyoming=WY").split("|"))
CODES = set(STATES.values())
ALSO_COUNTRY = set("AL AR AZ CA CO DE GA ID IL IN KY LA MA MD ME MN MO MS MT NC NE PA SC SD TN VA".split())
NAMED = re.compile(r"\bUnited States\b|\bU\.?S\.?A?\b(?! Minor)|\bEstados Unidos\b")
BIG = re.compile(r"(?i)^(?:remote|hybrid|hq|office)?[\s,(-]*(?:new york(?: city)?|nyc|san francisco|sf bay area|bay area|los angeles|chicago|seattle|boston|austin|dallas|houston|denver|atlanta|miami|philadelphia|phoenix|san diego|san jose|minneapolis|detroit|"
                 r"nashville|charlotte|pittsburgh|baltimore|salt lake city|las vegas|palo alto|mountain view|sunnyvale|menlo park|brooklyn|manhattan|washington,? d\.?c\.?)[\s,)-]*(?:hq|office|remote|hybrid)?[\s)]*$")
FOREIGN = re.compile(r"(?i)\b(?:canada|ontario|quebec|british columbia|alberta|manitoba|mexico(?! beach)(?<!new mexico)|m[eé]xico(?<!new mexico)|india|germany|deutschland|united kingdom|england|scotland|france|spain|israel|colombia|argentina|brazil|australia|ireland|poland|"
                     r"singapore|philippines|japan|china|netherlands|indonesia|panama|costa rica|tbilisi|toronto|vancouver, b|montreal|london, uk|emea|apac|latam)\b")


@functools.lru_cache(maxsize=1)
def towns():
    """(town, state code) pairs"""
    out = set()
    for k in ("place", "cousubs"):
        z = zipfile.ZipFile(ROOT / f"data/reference/us_places/{k}.zip")
        for ln in io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8"):
            p = ln.split("\t")
            out.add((re.sub(r"(?: city and borough| (?:city|town|village|borough|township|CDP|CCD|municipality))+$", "", p[3].replace(" (balance)", ""), flags=re.I).lower().replace("st. ", "st "), p[0]))
    return out


@functools.cache
def in_us(x):
    if NAMED.search(x) or BIG.search(x):
        return True
    if FOREIGN.search(x):
        return False
    if any(re.search(rf"\b{s}\b", low) for low in (x.lower(),) for s in STATES if s != "georgia"):
        return True
    for m in re.finditer(r"([A-Za-z.' -]+?)\s*,\s*([A-Z]{2}|Georgia)\b(?:\s+\d{5})?", x):
        code = STATES.get(m[2].lower(), m[2])
        if code in CODES and (code not in ALSO_COUNTRY or (m[1].strip().lower().replace("st. ", "st "), code) in towns()):
            return True
    return False


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if y.strip() and in_us(y.strip())))


def norm(p):
    """one short form of a place, so 'Austin, Texas, United States' and 'Austin, TX' match"""
    p = re.sub(r"(?i)\bunited states(?: of america)?\b|\busa?\b|\bremote\b|\bhybrid\b|\d{5}", " ", p).lower()
    for s, c in STATES.items():
        p = re.sub(rf"(?<=[ ,]){s}\b", c.lower(), p)
    return re.sub(r"[^a-z]+", " ", p).strip()


def rows_of(f):
    """US rows of one snapshot (full text if held)"""
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        loc = pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()
        keep = [i for i, x in enumerate(loc) if places(x)]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    return f.stem, out


def texts_of(a):
    """ad texts in an older snapshot for the ids still listed"""
    f, ids = a
    t = pq.read_table(f, columns=["id", "description_html"])
    t = t.filter(pc.and_(pc.is_in(t["id"], ids), pc.greater(pc.utf8_length(pc.fill_null(t["description_html"], "")), 80)))
    return dict(zip(t["id"].to_pylist(), t["description_html"].to_pylist()))


def spelled(slug, htmls):
    """the employer's name as its own ads spell it: 'acmehealth' -> 'Acme Health'"""
    s = re.sub(r"(?:careers?|jobs|inc|external|usa?)?\d*$", "", squash(slug)) or squash(slug)
    if len(s) < 3:
        return ""
    pat = re.compile(r"\b" + r"[ &.,'’-]{0,3}".join(s) + r"\b", re.I)
    hits = Counter(m for h in htmls for m in pat.findall(re.sub(r"<[^>]+>|&\w+;|https?://\S+|\S+@\S+|\bwww\.\S+", " ", h.replace("&amp;", "&"))) if m[0].isupper() or m[0].isdigit())
    return hits.most_common(1)[0][0].strip() if hits else ""


def finish(a):
    text = html_to_text(a.pop("html")) or ""
    return a | dict(text=text, skills="; ".join(skills(a["title"] + "\n" + text)[:15]), digest=hashlib.md5(re.sub(r"\W+", "", text.lower()).encode()).hexdigest())


def main(folder, *opt):
    csv.field_size_limit(10**9)
    c, jobs = Counter(), {}
    files = [f for f in sorted(Path(folder).glob("*.parquet")) if f.stem[:10] >= SINCE and not f.stem.endswith("rippling")]
    pool = ProcessPoolExecutor(5)
    for stem, rows in pool.map(rows_of, files):
        date, src = stem.split("_")
        for r in rows:
            j = jobs.setdefault(r["id"], dict(src=src, desc=""))
            j |= {k: v for k, v in r.items() if k not in ("id", "description_html") and v not in (None, "", [])} | dict(last=date)
            j["desc"] = r["description_html"] or j["desc"]
    print(len(jobs), "US job ids", Counter(j["src"] for j in jobs.values()), flush=True)
    if opt:
        out = {s: sorted({j["source_slug"] for j in jobs.values() if j["src"] == s}) for s in ("greenhouse", "lever", "ashby", "gem", "workday")}
        (ROOT / "data/reference/usa_slugs.json").write_text(json.dumps(out), "utf-8")
        return
    import pyarrow as pa
    need = pa.array([i for i, j in jobs.items() if j["src"] == "workday" and len(j["desc"]) <= 80])
    for d in pool.map(texts_of, [(f, need) for f in sorted(Path(folder).glob("*_workday.parquet"))]):
        for i, h in d.items():
            jobs[i]["desc"] = h  # files run oldest to newest, so the newest text stays
    known, todo, ads = names(), [], {}
    for j in jobs.values():
        if len(j["desc"]) > 80 and len(ads.setdefault(j["source_slug"].split("/")[0], [])) < 6:
            ads[j["source_slug"].split("/")[0]].append(j["desc"])
    own = {s: spelled(s, h) for s, h in ads.items()}
    for j in jobs.values():
        slug = j["source_slug"].split("/")[0]
        co = known.get(squash(slug)) or known.get(re.sub(r"\d+$", "", squash(slug))) or own.get(slug) or nice_name(slug)
        if len(j["desc"]) <= 80:
            c["left out: no ad text"] += 1
        elif {squash(slug), squash(co)} & BANNED:
            c["left out: employer bans copying"] += 1
        else:
            pay = f"{j.get('salary_currency') or ''} {j['salary_min']:,.0f} - {j.get('salary_max') or j['salary_min']:,.0f} per {(j.get('salary_period') or 'period not stated').lower()}".strip() if j.get("salary_min") else ""
            todo.append(dict(company=BOARD_WORDS.sub("", co).strip() or co, title=j["title"].strip(), html=j["desc"], places=places(j["locations"]), url=j["apply_url"], posted=str(j.get("posted_at") or "")[:10], last=j["last"], src=j["src"], etype=j.get("employment_type") or "", pay=pay))
    held = {(key(r["company"]), re.sub(r"\W+", " ", r["job_title"].lower()).strip()) for r in csv.DictReader((ROOT / "reports/global_jobs/global_jobs.csv").open(encoding="utf-8-sig")) if r["data_type"] != "ai_generated"}
    by_place, by_text = {}, {}
    for a in pool.map(finish, todo, chunksize=200):
        if len(a["text"]) < 200:
            c["left out: no ad text"] += 1
            continue
        k = key(a["company"]), re.sub(r"\W+", " ", a["title"].lower()).strip()
        if k in held:
            c["already in the global file"] += 1
            continue
        first = by_place.get((*k, tuple(sorted(map(norm, a["places"]))))) or by_text.get((*k, a["digest"]))
        if first:  # same employer and title, with the same place or the same text: one job, all its places kept
            c["repeats merged"] += 1
            first["places"] = list(dict.fromkeys(first["places"] + a["places"]))
            continue
        by_place[(*k, tuple(sorted(map(norm, a["places"]))))] = by_text[(*k, a["digest"])] = a
    out, seen = [], set()
    for a in by_text.values():
        if id(a) in seen:
            continue
        seen.add(id(a))
        out.append(scrub(dict(data_type="real ad", company=a["company"], job_title=a["title"], description=a["text"], skills=a["skills"], location="; ".join(a["places"])[:400], employment_type=a["etype"], pay_in_list=a["pay"],
                              posted_at=a["posted"], may_be_closed=f"listed on {a['last']}", job_url=a["url"], source="open_apply_" + a["src"], skills_source="")))
    add_skills([r for r in out if not r["skills"]])
    out.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    (ROOT / "reports/usa_jobs").mkdir(exist_ok=True)
    with (ROOT / "reports/usa_jobs/usa_real_ads.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, "data_type company job_title description skills location employment_type pay_in_list posted_at may_be_closed job_url source skills_source".split(), extrasaction="ignore")
        w.writeheader()
        w.writerows(out)
    print(len(out), "jobs", len({key(r["company"]) for r in out}), "companies", dict(c), "| blank", sum(not r["skills"] or not r["description"] for r in out))
    unsure = sorted({s.split("/")[0] for s in (j["source_slug"] for j in jobs.values()) if not (known.get(squash(s.split("/")[0])) or own.get(s.split("/")[0]))})
    (ROOT / "data/reference/usa_names_from_address.txt").write_text("\n".join(unsure), "utf-8")
    print("names taken only from the web address", len(unsure))
    print(Counter(r["source"] for r in out).most_common(), Counter(r["posted_at"][:4] for r in out).most_common(9))
    print(Counter(r["company"] for r in out).most_common(40))


if __name__ == "__main__":
    main(*sys.argv[1:])
