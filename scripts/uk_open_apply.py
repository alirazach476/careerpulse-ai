"""Real UK jobs with the employer's own ad text -> reports/uk_jobs/uk_real_ads.csv

Usage: uk_open_apply.py FOLDER   (Open-Apply snapshots named <date>_<source>.parquet; SmartRecruiters rows are not used)
Sources: https://huggingface.co/datasets/edwarddgao/open-apply-jobs (MIT; ad texts belong to the employers) and the Department for Education's
Teaching Vacancies API (Open Government Licence v3.0; no fee may be charged for contacting, interviewing or hiring people who answer those ads).
"""
import csv
import datetime
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from collect_pk_portals import scrub
from india_open_apply import BANNED, BOARD_WORDS, names, nice_name, squash
from role_text_fixes import write_up
from skill_gaps import add_skills, lookup
from usa_open_apply import finish, spelled
from usa_tidy import NOT_A_JOB, NOTE, TEST_BOARD
from user_list_companies import ROOT, key, no_staff_names

AI_NOTE = "AI-written from the job title, not the employer's text. The full ad is at the link.\n"
NEWEST = datetime.date(2026, 12, 26)
UK = re.compile(r"(?i)united kingdom|\bu\.?k\b|(?<!new )\bengland\b|scotland|(?<!south )\bwales\b|northern ireland|great britain|(?-i:\bGBR?\b)|"
                r"^\W*(?:(?:remote|hybrid|central|greater)\W+)?(?:london|edinburgh|glasgow|leeds|liverpool|belfast|cardiff|sheffield|nottingham|manchester)\W*(?:office|hq|hybrid|remote)?\W*$")
WORDS = re.compile(r"(?i)\b(?:united kingdom|great britain|gbr?|u\.?k|england|scotland|wales|northern ireland|greater|remote|hybrid|office|hq|city of|area|region)\b|[^a-z ]")
COLS = "data_type company job_title description skills location employment_type pay_in_list posted_at may_be_closed job_url source skills_source".split()


ABROAD = re.compile(r"(?i)lake wales|north wales(?:,? p| \(upper)|prince of wales hotel|new scotland|scotland county|(?-i:, (?!UK|GB)[A-Z]{2}(?: \d{5})?$)")
AMERICA = re.compile(r"(?i)united states|\busa\b")
BRITISH = re.compile(r"(?i)united kingdom|\buk\b|\bgbr?\b|\blondon\b")
# one events firm runs these boards and puts the same ads on each; kept once
SISTERS = {"privateequityinsights", "unitedmedia", "cfoinsights", "retailinsights"}


def in_uk(p):
    return bool(UK.search(p)) and not ABROAD.search(p) and (not AMERICA.search(p) or bool(BRITISH.search(p)))


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and UK.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if in_uk(y.strip())))


def norm(ps):
    """one short form of the places; the same town said twice counts once"""
    return tuple(sorted({" ".join(sorted(set(WORDS.sub(" ", p).lower().split()))) for p in ps}))


def extract(f):
    """UK rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".uk.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if places(x)]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def schools(c):
    """Teaching Vacancies ads whose closing date has not passed"""
    for j in json.loads((ROOT / "data/reference/uk_teaching_vacancies.json").read_text("utf-8")):
        a, until = (j.get("jobLocation") or {}), (j.get("validThrough") or "")[:10]
        a = (a[0] if isinstance(a, list) and a else a or {}).get("address") or {}
        if until and until < "2026-12-26":
            c["school ad already past its date"] += 1
            continue
        pay = str((((j.get("baseSalary") or {}).get("value") or {}).get("value")) or "")
        yield dict(company=(j["hiringOrganization"].get("name") or "").strip(), title=j["title"].strip(), html=j.get("description") or "", places=[", ".join(x for x in (a.get("addressLocality"), a.get("addressRegion"), "United Kingdom") if x)], url=j["url"],
                   posted=(j.get("datePosted") or "")[:10], state="open", note=f"open; closes {until}" if until else "open on 2026-12-26", src="uk_teaching_vacancies", etype=", ".join(j.get("employmentType") or []).replace("_", " ").lower(), pay=re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", pay)).strip()[:200])


def tidy():
    """last pass over the finished file: places abroad, readable names, one copy of each ad on the sister boards"""
    csv.field_size_limit(10**9)
    f, c, seen, rows = ROOT / "reports/uk_jobs/uk_real_ads.csv", Counter(), set(), []
    fix = dict(x.split("=", 1) for x in (ROOT / "data/reference/usa_company_names.txt").read_text("utf-8").strip().split("|"))
    every = sorted(csv.DictReader(f.open(encoding="utf-8-sig")), key=lambda r: ("closed" in r["data_type"], "not rechecked" in r["may_be_closed"]))
    for r in every:
        r["company"] = fix.get(squash(r["company"]), r["company"])
        ps = [p for p in r["location"].split("; ") if in_uk(p)]
        if not ps and not r["source"].startswith("uk_teaching"):
            c["place abroad"] += 1
            continue
        r["location"] = "; ".join(ps) or r["location"]
        q = squash(r["company"])
        title = squash(re.sub(r"(?i)\bat\b|private.equity.insights|united.media|cfo.insights|retail.insights", " ", r["job_title"]))
        k = ("events group", title) if q in SISTERS else (key(r["company"]), title, norm(ps))
        if k in seen:
            c["repeat"] += 1
            continue
        seen.add(k)
        rows.append(r)
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with f.open("w", newline="", encoding="utf-8-sig") as out:
        w = csv.DictWriter(out, COLS)
        w.writeheader()
        w.writerows(rows)
    print("tidy:", dict(c), "|", len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers")


def main(folder, tag="uk", extract=extract, places=places, norm=norm, extra=schools, here=UK.search, others=("india", "usa"), titles=False, english=str):
    """also used for other countries, which pass their own place rules. titles=True keeps jobs listed without ad text and gives them a labelled AI-written description; english() turns a foreign title into a plain English one for choosing skills"""
    csv.field_size_limit(10**9)
    t0, c, jobs, read = time.time(), Counter(), {}, {}
    say = lambda *a: print(f"[{time.time() - t0:.0f}s]", *a, flush=True)  # noqa: E731
    files = sorted(Path(folder).glob("*.parquet"))
    pool = ProcessPoolExecutor(5)
    list(pool.map(extract, files))
    for f in files:
        date, src = f.stem.split("_")
        for r in json.loads(f.with_suffix(f".{tag}.json").read_text("utf-8")):
            read[src, r["source_slug"]] = max(read.get((src, r["source_slug"]), ""), date)
            j = jobs.setdefault(r["id"], dict(src=src, desc=""))
            j |= {k: v for k, v in r.items() if k not in ("id", "description_html") and v not in (None, "", [])} | dict(last=date)
            j["desc"] = r["description_html"] or j["desc"]
    jobs = {i: j for i, j in jobs.items() if places(j.get("locations"))}  # a cache can also hold neighbouring places
    say(len(jobs), tag, "job ids", Counter(j["src"] for j in jobs.values()))
    known, ads = names(), {}
    fix = dict(x.split("=", 1) for x in (ROOT / "data/reference/usa_company_names.txt").read_text("utf-8").strip().split("|"))
    for j in jobs.values():
        s = j["source_slug"].split("/")[0]
        if len(j["desc"]) > 80 and squash(s) not in known and len(ads.setdefault(s, [])) < 6:
            ads[s].append(j["desc"][:6000])
    own = dict(zip(ads, pool.map(spelled, ads, ads.values(), chunksize=20)))
    say("names done")
    todo, unsure = [], set()
    for j in jobs.values():
        s = j["source_slug"].split("/")[0]
        q = squash(s)
        co = known.get(q) or known.get(re.sub(r"\d+$", "", q)) or own.get(s)
        if not co:
            co = re.sub(r"(?i)(?<=\w{4})(?:llc|inc|ltd|limited|careers|jobs)$", "", nice_name(s)).strip()
            unsure.add(co)
        co = fix.get(squash(co)) or BOARD_WORDS.sub("", co).strip() or co
        if len(j["desc"]) <= 80 and not titles:
            c["left out: no ad text"] += 1
        elif {q, squash(co)} & BANNED:
            c["left out: employer bans copying"] += 1
        elif NOT_A_JOB.search(j["title"]) or q in TEST_BOARD:
            c["left out: not a vacancy"] += 1
        else:
            state = "open" if (NEWEST - datetime.date.fromisoformat(j["last"])).days <= 3 else "closed" if read[j["src"], j["source_slug"]] > j["last"] else "not rechecked"
            pay = f"{j.get('salary_currency') or ''} {j['salary_min']:,.0f} - {j.get('salary_max') or j['salary_min']:,.0f} per {(j.get('salary_period') or 'period not stated').lower()}".strip() if j.get("salary_min") else ""
            todo.append(dict(company=co, title=no_staff_names(j["title"].strip()), html=j["desc"], places=places(j.get("locations")), url=j["apply_url"], posted=str(j.get("posted_at") or "")[:10], state=state, src="open_apply_" + j["src"], etype=j.get("employment_type") or "", pay=pay,
                             note={"open": f"listed on {j['last']}", "closed": f"no longer listed; last seen {j['last']}", "not rechecked": f"seen {j['last']}, not rechecked since"}[state]))
    todo += extra(c) if extra else []
    held, urls = set(), set()
    for f in ("global_jobs/global_jobs.csv", *(f"{o}_jobs/{o}_real_ads.csv" for o in others)):
        for r in csv.DictReader((ROOT / "reports" / f).open(encoding="utf-8-sig")):
            if r["job_url"]:
                urls.add(r["job_url"])
            if f.startswith("global") and r["data_type"] != "ai_generated" and here(r["location"]):
                held.add((key(r["company"]), re.sub(r"\W+", " ", r["job_title"].lower()).strip()))
    say(len(todo), "to clean")
    order = {"open": 0, "not rechecked": 1, "closed": 2}
    todo.sort(key=lambda j: (order[j["state"]], len(j["html"]) <= 80))  # when repeats are merged, the open one stays
    by_place, by_text, out = {}, {}, []
    for a in pool.map(finish, todo, chunksize=100):
        k = key(a["company"]), re.sub(r"\W+", " ", a["title"].lower()).strip()
        if len(a["text"]) < 200 and titles:
            d, sk, how = write_up(english(a["title"]))
            a |= dict(text=AI_NOTE + d, skills=sk, how=how, digest="no text " + a["url"], ai=True)
        if len(a["text"]) < 200 and not a.get("ai"):
            c["left out: no ad text"] += 1
        elif k in held or a["url"] in urls:
            c["already held in another file"] += 1
        elif first := by_place.get((*k, norm(a["places"]))) or by_text.get((*k, a["digest"])):
            c["repeats merged"] += 1
            if first.get("ai") and not a.get("ai"):  # an older copy holds the employer's own text
                first |= dict(text=a["text"], skills=a["skills"], how="", ai=False)
            if first["state"] == a["state"]:
                first["places"] = list(dict.fromkeys(first["places"] + a["places"]))
        else:
            by_place[(*k, norm(a["places"]))] = by_text[(*k, a["digest"])] = a
            out.append(a)
    say("cleaned")
    rows = []
    for a in out:
        c[a["state"]] += 1
        r = scrub(dict(data_type="real ad" if a["state"] != "closed" else "real ad, no longer listed (closed)", company=a["company"], job_title=a["title"], description=a["text"], skills=a["skills"], location="; ".join(a["places"])[:400],
                       employment_type=a["etype"], pay_in_list=a["pay"], posted_at=a["posted"], may_be_closed=a["note"], job_url=a["url"], source=a["src"], skills_source=a.get("how", "")))
        if a.get("ai"):
            r["data_type"] = "real job title, AI-written description" if a["state"] != "closed" else "real job title, no longer listed (closed), AI-written description"
            c["with AI-written description"] += 1
        have = [x.strip() for x in r["skills"].split(";") if x.strip()]
        if 0 < len(have) < 3:
            more = [x for x in re.split(r";\s*", lookup(english(r["job_title"]), r["company"]) or "") if x and x.lower() not in {h.lower() for h in have}]
            if more:
                r["skills"], r["skills_source"] = "; ".join(have) + " | " + "; ".join(more), NOTE
        rows.append(r)
    for r in rows:
        if not r["skills"] and (t := english(r["job_title"])) != r["job_title"] and (sk := lookup(t)):
            r["skills"], r["skills_source"] = re.sub(r";\s*", "; ", sk), "AI-written from the job title (the ad named no skills)"
    add_skills([r for r in rows if not r["skills"]])
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    (ROOT / f"reports/{tag}_jobs").mkdir(exist_ok=True)
    with (ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)
    say(len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers", dict(c), "| blank", sum(not (r["skills"] and r["description"] and r["company"]) for r in rows))
    print("open employers", len({key(r["company"]) for r in rows if r["may_be_closed"].startswith(("listed", "open"))}), "| names from address", len({r["company"] for r in rows} & unsure))
    print(Counter(r["source"] for r in rows).most_common(), Counter(r["posted_at"][:4] for r in rows).most_common(8))
    print("skills", Counter(r["skills_source"] for r in rows))
    n = Counter(r["company"] for r in rows)
    print(n.most_common(40))
    print("doubtful names", [x for x in n.most_common() if x[0] in unsure][:90])


if __name__ == "__main__":
    if sys.argv[1] != "tidy":
        main(sys.argv[1], others="india usa canada australia germany uae saudi qatar kuwait bahrain oman singapore malaysia indonesia philippines thailand vietnam japan korea china hongkong macau taiwan france pakistan italy".split(), titles=True)
    tidy()
