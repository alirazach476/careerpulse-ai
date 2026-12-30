"""Real India jobs from the Open-Apply dataset (MIT; employers' own Greenhouse, Lever, Ashby, Gem, Rippling and Workday boards)
https://huggingface.co/datasets/edwarddgao/open-apply-jobs -> reports/india_jobs/india_real_ads.csv

Usage: india_open_apply.py FOLDER  (files named <date>_<source>.parquet). Jobs from the project's own reads of the public feeds
(data/reference/india_board_*.json) are merged in. SmartRecruiters rows are not used: its robots.txt shuts out automated reading of that feed.
"""
import csv
import datetime
import functools
import json
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from collect_pk_portals import scrub
from global_exclusions import AI_SHUT_OUT, TERMS_FORBID, TERMS_UNREADABLE
from india_city_jobs import COLS, write_up
from skill_gaps import add_skills
from skills_vocab import skills
from user_list_companies import ROOT, key

from ingestion.core.models import html_to_text

CITY = (r"bengaluru|bangalore|\bmumbai|\bpune\b|chennai|gurgaon|gurugram|\bnoida\b|kolkata|ahmedabad|jaipur|coimbatore|thiruvananthapuram|trivandrum|\bindore\b|chandigarh|vadodara|visakhapatnam|bhubaneswar|"
        r"nagpur|mysuru|mysore|mangaluru|mangalore|lucknow|\bkarnataka\b|maharashtra|tamil nadu|telangana|haryana|gujarat|\bkerala\b|uttar pradesh|new delhi")
INDIA = re.compile(rf"(?i)\bindia\b|{CITY}|\bdelhi\b(?!,? *(?:ny|new york|ca|california|la|louisiana|on|ontario|us))|hyderabad(?!.*(?:sindh|pakistan))|\bkochi\b(?!.*(?:japan|jp\b))")
NOT_INDIA = re.compile(r"(?i)pakistan|\bindiana\b|, IN, (?:US|United States)|india(?:nola|n)\b|india (?:hook|street|st\b|quay)")
BANNED = {re.sub(r"[^a-z0-9]", "", x.lower()) for x in TERMS_FORBID | TERMS_UNREADABLE | AI_SHUT_OUT}
TOWN = ("mohali|faridabad|hosur|nashik|nasik|surat(?! thani)|rajkot|panaji|ghaziabad|secunderabad|patna|ranchi|raipur|bilaspur|bhopal|ujjain|ratlam|jodhpur|udaipur|bikaner|alwar|madurai|tiruchirappalli|trichy|vijayawada|guntur|tirupati|vizag|rajahmundry|nellore|kadapa|chittoor|srikakulam|mangalagiri|warangal|"
        "jamshedpur|dhanbad|guwahati|dehradun|nainital|haridwar|rudrapur|pantnagar|ludhiana|amritsar|jalandhar|bhatinda|panchkula|manesar|rewari|palwal|karnal|bhiwadi|neemrana|aurangabad|kolhapur|solapur|thane|bhiwandi|raigad|taloja|chakan|talegaon|hinjewadi|hinjawadi|hubli|belgaum|belagavi|kozhikode|calicut|thrissur|kollam|pondicherry|puducherry|"
        "kanpur|varanasi|agra|meerut|prayagraj|gorakhpur|howrah|durgapur|siliguri|asansol|cuttack|rourkela|bhubaneshwar|baripada|balasore|sriperumbudur|sri ?city|baddi|gandhi ?nagar|sanand|dahej|ankleshwar|panoli|jamnagar|silvassa|erode|tirupp?ur|vellore|goa|andhra pradesh|west bengal|rajasthan|madhya pradesh|punjab|odisha|orissa|bihar|jharkhand|assam|uttarakhand|chhattisgarh|himachal pradesh|gift city|cochin")
SMALL = re.compile(rf"(?i)\b(?:{TOWN})\b|(?-i:\bIND\b(?! [UW]\b))")  # places written without "India"; IND is its country code
NOT_SMALL = re.compile(r"(?i)thailand|malaysia|indonesia|jakarta|pakistan|- pak\b|lahore|multan|, ?tas\b|australia|united states|indianapolis|jeffersonville|deepwater|indiana\b|bangladesh|nepal|philippines|, (?:NH|IN|CA|NY|TX)\b")
squash = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731


@functools.cache
def in_india(x):
    return bool(INDIA.search(x)) and not NOT_INDIA.search(x) or bool(SMALL.search(x)) and not NOT_SMALL.search(x)


NEWEST = "2026-12-26"  # date of the newest snapshot used


def places(locs):
    return [y.strip() for x in locs or [] if x and in_india(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+", x) if y.strip() and in_india(y)]


def city(locs):
    """places in one short form, so 'Pune, India' and 'India - Pune' are the same place"""
    return tuple(sorted({m.lower() for x in locs for m in re.findall(CITY + "|hyderabad|kochi|delhi|" + rf"\b(?:{TOWN})\b", x, re.I)}))


def nice_name(slug):
    s = re.sub(r"[-_]+", " ", slug).strip()
    return re.sub(r"(?i)( (?:ats|inc|careers?|jobs|production))*( ?\d)?$", "", s).strip().title() or s.title()


BOARD_WORDS = re.compile(r"(?i)^careers at |[ -]*\b(?:careers?(?: page)?|(?:tech website |global )?job board|external(?: website)?)$|\s*\(alternative\)$")


def names():
    """board id -> company name, from names already held in the project"""
    out = {}
    for f in ("reports/india_jobs/india_jobs.csv", "reports/global_jobs/global_jobs.csv"):
        for r in csv.DictReader((ROOT / f).open(encoding="utf-8-sig")):
            out.setdefault(squash(r["company"]), r["company"])
    p = ROOT / "data/reference/greenhouse_board_names.json"
    if p.exists():
        out |= {squash(k): BOARD_WORDS.sub("", v).strip() or v for k, v in json.loads(p.read_text("utf-8")).items() if v}
    p = ROOT / "data/reference/board_names_from_ads.json"  # made by collect_board_names.py
    if p.exists():
        out = {squash(k): v for k, v in json.loads(p.read_text("utf-8")).items()} | out
    # codes used in Workday addresses, paired by hand from the career-site names
    out |= dict(x.split("=", 1) for x in (ROOT / "data/reference/workday_employer_names.txt").read_text("utf-8").strip().split("|"))
    return out


def extract(f):
    """India rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".india.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = [x for x in ("id", "source_slug", "title", "apply_url", "description_html", "employment_type", "department", "locations", "posted_at", "salary_min", "salary_max", "salary_currency", "salary_period") if x in pf.schema_arrow.names]
    for g in range(pf.num_row_groups):
        loc = pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()
        keep = [i for i, x in enumerate(loc) if places(x)]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def finish(a):
    """plain text and skills of one job (run on several cores)"""
    text = (html_to_text(a.pop("html")) or "") if a.get("html") else a.get("text", "")
    if len(text) < 80:
        d, sk, how = write_up(a["title"])
        return a | dict(text="", ai=d, skills=sk, how=how)
    return a | dict(text=text, skills="; ".join(skills(a["title"] + "\n" + text)[:15]))


def main(folder):
    csv.field_size_limit(10**9)
    known, jobs, latest, c = names(), {}, {}, Counter()
    read = {}  # last day each employer's board was read: a job is called closed only if its board was read later without it
    files = sorted(Path(folder).glob("*.parquet"))
    pool = ProcessPoolExecutor(5)
    list(pool.map(extract, files))
    print("files read", len(files), flush=True)
    for f in files:
        date, src = f.stem.split("_")
        latest[src] = max(latest.get(src, ""), date)
        for r in json.loads(f.with_suffix(".india.json").read_text("utf-8")):
            read[src, r["source_slug"]] = max(read.get((src, r["source_slug"]), ""), date)
            j = jobs.setdefault(r["id"], dict(src=src, first=date, desc=""))
            j |= {k: v for k, v in r.items() if k not in ("id", "description_html") and v not in (None, "", [])} | dict(last=date)
            if r.get("description_html"):
                j["desc"] = r["description_html"]
    print(len(jobs), "India job ids", Counter(j["src"] for j in jobs.values()), "| latest", latest, flush=True)
    (ROOT / "data/reference/india_slugs.json").write_text(json.dumps(sorted({j["source_slug"] for j in jobs.values() if j["src"] == "greenhouse"})), "utf-8")
    merged = defaultdict(list)
    for j in jobs.values():
        slug = j["source_slug"].split("/")[0]
        if squash(slug) in BANNED:
            c["employer bans copying"] += 1
            continue
        co = known.get(squash(slug)) or known.get(re.sub(r"\d+$", "", squash(slug))) or nice_name(slug)
        if squash(co) in BANNED:
            c["employer bans copying"] += 1
            continue
        state = "open" if (datetime.date.fromisoformat(NEWEST) - datetime.date.fromisoformat(j["last"])).days <= 3 else "closed" if read[j["src"], j["source_slug"]] > j["last"] else "not rechecked"
        pay = f"{j.get('salary_currency') or ''} {j['salary_min']:,.0f} - {j.get('salary_max') or j['salary_min']:,.0f} per {(j.get('salary_period') or 'period not stated').lower()}".strip() if j.get("salary_min") else ""
        merged[key(co), re.sub(r"\W+", " ", j["title"].lower()).strip(), city(places(j["locations"]))].append(dict(company=co, title=j["title"].strip(), html=j["desc"], places=places(j["locations"]), url=j["apply_url"], posted=str(j.get("posted_at") or "")[:10], first=j["first"],
                                                                                    last=j["last"], state=state, src=j["src"], etype=j.get("employment_type") or "", pay=pay))
    for host in ("greenhouse", "lever", "ashby"):  # the project's own reads, today
        p = ROOT / f"data/reference/india_board_{host}.json"
        for v in (json.loads(p.read_text("utf-8")).values() if p.exists() else ()):
            for j in v["jobs"] if v else []:
                if squash(j["company"]) not in BANNED:
                    c["own feed reads"] += 1
                    merged[key(j["company"]), re.sub(r"\W+", " ", j["job_title"].lower()).strip(), city(j["location"].split("; "))].append(
                        dict(company=BOARD_WORDS.sub("", j["company"]).strip() or j["company"], title=j["job_title"], text=j["description"], places=places(j["location"].split("; ")) or [j["location"]], url=j["job_url"], posted=j["posted_at"], first="", last="2026-12-26", state="open", src=host, etype=j.get("employment_type") or "", pay=""))
    held = {(key(r["company"]), re.sub(r"\W+", " ", r["job_title"].lower()).strip()) for r in csv.DictReader((ROOT / "reports/global_jobs/global_jobs.csv").open(encoding="utf-8-sig")) if r["data_type"] != "ai_generated" and INDIA.search(r["location"])}
    out, chosen = [], []
    for k, v in merged.items():
        if k[:2] in held:
            c["already in the global file"] += 1
            continue
        c["repeats merged"] += len(v) - 1
        v.sort(key=lambda j: (j["state"] == "open", j["state"] != "closed", bool(j.get("html") or j.get("text")), j["last"]), reverse=True)
        a = v[0] | dict(places=list(dict.fromkeys(p for j in v for p in j["places"])))
        if not (a.get("html") or a.get("text")):
            a |= next(({x: j[x] for x in ("html", "text") if x in j} for j in v if j.get("html") or j.get("text")), {})
        chosen.append(a)
    for a in pool.map(finish, chosen, chunksize=100):
        text = a["text"]
        row = dict.fromkeys(COLS, "") | dict(company=a["company"], job_title=a["title"], location="; ".join(a["places"])[:400], employment_type=a["etype"], pay_in_list=a["pay"], posted_at=a["posted"], job_url=a["url"],
                                              source="open_apply_" + a["src"], may_be_closed={"open": f"listed on {a['last']}", "closed": f"no longer listed; last seen {a['last']}", "not rechecked": f"seen {a['last']}, not rechecked since"}[a["state"]])
        c[a["state"]] += 1
        if len(text) >= 80:
            row |= dict(data_type="real ad" if a["state"] != "closed" else "real ad, no longer listed (closed)", description=text, skills=a["skills"])
        else:
            row |= dict(data_type="real job title, AI-written description" if a["state"] != "closed" else "real job title, no longer listed (closed), AI-written description",
                        description="AI-written from the job title, not the employer's text. The full ad is at the link.\n" + a["ai"], skills=a["skills"], skills_source=a["how"], why_no_real_ad="the dataset lists this job without its text")
        out.append(scrub(row))
    blank_skills = [r for r in out if not r["skills"]]
    add_skills(blank_skills)
    out.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with (ROOT / "reports/india_jobs/india_real_ads.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(out)
    print(len(out), "jobs", len({key(r["company"]) for r in out}), "companies", dict(c), "| blank", sum(not r["skills"] or not r["description"] for r in out))
    print(Counter(r["data_type"] for r in out).most_common(), Counter(r["posted_at"][:4] for r in out).most_common(8))
    print(Counter(r["company"] for r in out).most_common(30))


if __name__ == "__main__":
    main(sys.argv[1])
