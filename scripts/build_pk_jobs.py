"""Merge every collected source into one Pakistan jobs file (offline; reads files only)."""
import csv
import glob
import html
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from collect_pk_boards import PK  # noqa: E402
from collect_pk_portals import scrub  # noqa: E402
from skills_vocab import skills  # noqa: E402

from ingestion.core.models import html_to_text  # noqa: E402

R = ROOT / "reports/pk_jobs"
NAMES = {"smart-working-solutions": "Smart Working Solutions", "nextovation": "NextOvation", "binance": "Binance", "educative": "Educative",
         "USMobile": "US Mobile", "spreetail": "Spreetail", "hamstergarage": "Hamster Garage", "qlub": "qlub", "brightwheel": "brightwheel",
         "imagineart": "ImagineArt", "the-flex": "The Flex", "metal.so": "Metal", "gelato": "Gelato", "versemedical": "Verse Medical",
         "AdalFi": "Adal Fintech (AdalFi)", "atob": "AtoB"}
HOSTED_NAMES = {"dplit": "DPL", "tkxel": "Tkxel", "northbay": "NorthBay Solutions", "fiveriverstech": "FiveRivers Technologies", "softwarefinder.na": "Software Finder",
                "fortrayglobalservices": "Fortray Global Services", "gamedistrict": "Game District", "kalsoft": "KalSoft", "cloudelligent": "Cloudelligent",
                "teachtheworldfoundation": "Teach the World Foundation", "getcrate": "Crate", "sohoby": "Sohoby", "thevalueengineeringpk": "The Value Engineering Pakistan", "basecampdata": "Rebiz LLC (Base Camp Data)", "RapidSilicon": "Rapid Silicon"}
# Nayi Noukri ads whose text describes a different company, or an implausible employer: not reliable
BAD_NN = {"22", "25", "39", "40"}
rows, dropped = [], Counter()


def add(company, title, loc, desc, url, posted, source, etype="", dept="", closes=""):
    loc = re.sub(r"^Pakistan, Pakistan$", "Pakistan", "; ".join(dict.fromkeys(q.strip() for q in (loc or "").split(";") if q.strip())))
    title = re.sub(r"\s*\|\s*(HR POD.*)?$", "", title or "")
    if not PK.search(f"{loc} {title}"):
        dropped["not in Pakistan"] += 1
        return
    rows.append(scrub(dict(company=html.unescape(company or "").strip(), job_title=html.unescape(title or "").strip(), location=loc,
                           description=(desc or "").strip(), employment_type=str(etype or ""), department=dept or "",
                           posted_at=str(posted or "")[:10], job_url=url, source=source, closes=closes)))


def ld_loc(ld):
    x = ld.get("jobLocation") or {}
    out = []
    for q in x if isinstance(x, list) else [x]:
        a = q.get("address") or {}
        if isinstance(a, dict):
            c = a.get("addressCountry") or ""
            c = c.get("name", "") if isinstance(c, dict) else c
            out.append(", ".join(str(v) for v in dict.fromkeys((a.get("addressLocality"), a.get("addressRegion"), "Pakistan" if c == "PK" else c)) if v))
        else:
            out.append(str(a))
    return "; ".join(out)


for b in json.load(open(R / "boards_raw.json", encoding="utf-8")).values():
    for j in b["jobs"]:
        add(j["company"] or NAMES.get(j["board"], j["board"]), j["job_title"], j["location"], j["description"], j["job_url"], j["posted_at"],
            j["source"] + "_api", j["employment_type"], j["department"])

for x in json.load(open(R / "company_sites_raw.json", encoding="utf-8")):
    # careers-page.com (Manatal) and Simplicant terms forbid automated access (read 2026-12-25): ads collected earlier are not used
    if re.search(r"careers-page\.com|simplicant\.com", x["url"]):
        dropped["provider terms forbid automated access"] += 1
        continue
    if x["company"] in ("Devbox", "Conrad Labs", "CarbonTeq", "Zong"):
        dropped["template demo / not a job page / expired"] += 1
        continue
    ld = x["ld"]
    if x["company"] == "Wamo Labs" and not ld:
        continue
    title = x["title_tag"] if not (ld or x["h1"]) or x["company"] == "10Pearls" else (ld or {}).get("title") or x["h1"]
    title = re.sub(r"\s+[-|]\s+(10Pearls|Career Page|Gigalabs).*$", "", html.unescape(title))
    text = x["text"]
    if x["company"] == "SadaPay":
        m = re.search(r"Download now (.+?) (?:100% remote|On-?site|Hybrid|Remote|Full-time|Part-time)", text)
        title = m[1] if m else x["url"].rsplit("/", 1)[1].replace("-", " ").title()
    loc = ld_loc(ld) if ld else ""
    if not PK.search(loc):
        m = PK.search(text[:700])
        loc = f"{m[0]}, Pakistan" if m and not loc and x["company"] != "Folio3" else (f"{m[0]}, Pakistan" if m and x["company"] == "Folio3" else loc)
    desc = (html_to_text(html.unescape(ld["description"])) if ld and ld.get("description") else None) or text
    if desc is text:  # page text: cut site menus, footers and lists of other vacancies
        desc = html.unescape(re.split(r"Apply SadaPay is registered as|Apply for this role ›|Apply Now Refer Share:", text)[0])
        desc = re.sub(r"^.*?(Download now|\| Careers at Folio3|Skip To Job Description) ", "", desc, flags=re.S)
    et = (ld or {}).get("employmentType") or ""
    add(x["company"], title, loc, desc, x["url"], (ld or {}).get("datePosted"), "company_careers_page", et if isinstance(et, str) else ", ".join(et))

for x in json.load(open(R / "portal_raw.json", encoding="utf-8")):
    ld = x["ld"]
    if not ld:
        continue
    if x["site"] == "nayinoukri" and x["url"].split("id=")[-1] in BAD_NN:
        dropped["unreliable portal ad"] += 1
        continue
    if (ld.get("validThrough") or "9999")[:10] < str(date.today()):
        dropped["expired"] += 1
        continue
    m = re.search(r"Companies: (.*?) 🗓", x["text"])
    add(m[1] if m else (ld.get("hiringOrganization") or {}).get("name"), ld["title"], ld_loc(ld) or "Pakistan",
        html_to_text(ld.get("description") or ""), x["url"], ld.get("datePosted"), x["site"], ld.get("employmentType"))

for x in json.load(open(R / "careers_site_jobs.json", encoding="utf-8")):
    add(x["company"], x["job_title"], x["location"] + ", Pakistan", x["description"], x["job_url"], "", "company_careers_page",
        x["employment_type"], x["department"])

# hosted boards (Zoho Recruit, JazzHR, Recruitee, Teamtailor) and boards linked from verified company sites
for f in sorted(R.glob("hosted_raw*.json"), key=lambda p: -len(p.name)):  # provider re-runs first: they hold the fuller data
    for k, b in json.load(open(f, encoding="utf-8")).items():
        if "eworgmbh" in k:  # German founder programme advertising the same co-founder call in many cities; links dead
            dropped["not in Pakistan"] += len(b["jobs"])
            continue
        for j in b["jobs"]:
            c = re.sub(r"(?i)^(careers( at)?|jobs at)\s*|\s*-? careers$", "", j["company"] or "").strip() or j["board"]
            add(HOSTED_NAMES.get(j["board"], c), j["job_title"], j["location"], j["description"], j["job_url"], j["posted_at"], j["source"],
                j["employment_type"], j["department"])

for f in (ROOT / "reports/company_registry").rglob("user_list_boards_*.json"):  # listed companies' own boards found by name
    for b in json.load(open(f, encoding="utf-8")).values():
        for j in b["jobs"]:
            add(j["company"] or b["company"], j["job_title"], j["location"], j["description"], j["job_url"], j["posted_at"], j["source"],
                j["employment_type"], j["department"])

# the owner's company lists (scripts/user_list_*.py): ads on the companies' own sites. Pages that are not real vacancies are dropped.
NOT_ADS = re.compile(r"(?i)^(AI/ML AT|Find your next|Testing Template|BD-001|sales$|Marketing Executive Jobs in|Intern Positions|UI UX Designer Re|Assistant Project Manager Job|"
                     r"\+ |SEO INTERNSHIP IN|NEED WORDPRESS|Career as SEO|Deputy Principal Construction|Senior Software Engineer \(AI First)")
FOREIGN = re.compile(r"\b(London|United Kingdom|Dubai|Riyadh|Jeddah|Saudi|India|Canada|Texas|New York)\b|, (UK|USA|UAE)\b")
for f in ("user_list_sites_raw.json", "user_list_inline_raw.json"):
    seen_t = set()
    for v in json.load(open(R / f, encoding="utf-8")).values() if (R / f).exists() else []:
        for j in v["jobs"]:
            ld = j["ld"] or {}
            title = html.unescape(j["title"] or j.get("h1") or re.sub(r"\s+[-|–·—]\s+[^-|–·—]*$", "", j.get("title_tag") or "")).strip()
            title = re.sub(r" Job Description$| Jd$", "", title)
            if NOT_ADS.search(title):
                dropped["listed company page is not a vacancy"] += 1
                continue
            if (ld.get("validThrough") or "9999")[:10] < str(date.today()):
                dropped["expired"] += 1
                continue
            if (v["company"], title.lower()) in seen_t:  # same role re-listed under several requisition numbers
                dropped["duplicate"] += 1
                continue
            seen_t.add((v["company"], title.lower()))
            loc = ld_loc(ld)
            if loc and not re.search(r"\bcountry|, [A-Z]", json.dumps(ld.get("jobLocation"))) and "addressCountry" not in json.dumps(ld.get("jobLocation")):
                loc = ""  # free-text address without a country, e.g. "Telecommute"
            own = j["text"] or html_to_text(ld.get("description") or "") or ""
            if v["company"] == "GoodCore Software" or (not PK.search(own + loc) and FOREIGN.search(title + " " + (j.get("title_tag") or "") + " " + own[:500])):
                dropped["not in Pakistan"] += 1  # GoodCore: ads are on its UK site (one states London), none states Pakistan
                continue
            if not PK.search(loc):
                m = PK.search(j["text"] or html_to_text(ld.get("description") or "") or "")
                if loc and not m:
                    dropped["not in Pakistan"] += 1
                    continue
                loc = f"{m[0].title()}, Pakistan" if m and m[0].lower() != "pakistan" else f"Not stated in ad (company is in {' / '.join(v['cities'])}, Pakistan)"
            desc = html_to_text(html.unescape(ld["description"])) if ld.get("description") else j["text"]
            desc = re.sub(r"^.{0,200}?(Skip to (main )?content|Loading…)\s*(Careers · \w+ |All roles )?", "", desc or "", flags=re.S)
            et = ld.get("employmentType") or ""
            add(v["company"], title, loc, desc, j["url"],
                ld.get("datePosted"), "company_careers_page", et if isinstance(et, str) else ", ".join(et))

# companies named in the owner's companies/ folder: real ads read on official pages (folder_normalize.py). The folder's own ChatGPT text is never merged.
for j in json.load(open(R / "folder_jobs.json", encoding="utf-8")):
    src = "oracle_recruiting" if "oraclecloud" in j["job_url"] else "brightspyre" if "brightspyre" in j["job_url"] else "company_careers_page"
    add(j["company"], j["job_title"], j["location"], j["description"], j["job_url"], j["posted_at"], src, j["employment_type"], j["department"], j["closing_date"])

for f in glob.glob(str(ROOT / "data/silver/source=*/**/jobs.parquet"), recursive=True):
    if "himalayas" in f:  # country list there is remote eligibility, not a Pakistani employer
        continue
    for r in pq.read_table(f).to_pylist():
        if PK.search(r["location_raw"] or ""):
            add(r["company_name"], r["title"], r["location_raw"], r["description_text"], r["source_url"], r["posted_at"], r["source_id"],
                r["employment_type_raw"], r["department"])

# private companies' own career pages, read by hand on 2026-12-25 (only sites whose robots and terms allow it)
for j in json.load(open(R / "company_site_ads.json", encoding="utf-8")):
    add(j["company"], j["job_title"], j["location"], j["description"], j["job_url"], j["posted_at"], j.get("source", "company_careers_page"), j["employment_type"], j["department"], j["closing_date"])
    if j["closed_note"] and rows[-1]["job_url"] == j["job_url"]:
        rows[-1]["note"] = j["closed_note"]

# government institutions (scripts/gov_jobs.py): National Job Portal, service commissions, Balochistan job portal
for j in json.load(open(R / "gov_jobs.json", encoding="utf-8")) if (R / "gov_jobs.json").exists() else []:
    add(j["company"], j["job_title"], j["location"], j["description"], j["job_url"], j["posted_at"], j["source"], j["employment_type"], j["department"], j["closing_date"])
    if j["closed_note"] and rows[-1]["job_url"] == j["job_url"]:
        rows[-1]["note"] = j["closed_note"]

# newspaper ads listed by PakistanJobsBank (scripts/pjb_jobs.py): real positions, but the ad text itself is an image
for j in json.load(open(R / "pjb_jobs.json", encoding="utf-8")) if (R / "pjb_jobs.json").exists() else []:
    add(j["company"], j["job_title"], j["location"], j["description"], j["job_url"], j["posted_at"], j["source"], j["employment_type"], j["department"])
    if j["closed_note"] and rows[-1]["job_url"] == j["job_url"]:
        rows[-1]["note"] = j["closed_note"]

# collapse the same ad (company + title + text) posted for several cities; first occurrence (freshest source) wins
key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
GOV = {"national_job_portal", "ppsc_post_list", "kppsc_advertisement", "bpsc_advertisement", "balochistan_job_portal", "punjab_job_portal", "pakistanjobsbank", "institution_website", "iwork4sindh", "job_notice_page"}
co = lambda r: key(r["company"])[:None if r["source"] in GOV else 14]  # noqa: E731  departments share long name beginnings
best = {}
for r in rows:
    k = (co(r), key(r["job_title"]), key(r["description"])[:300])
    if k in best:
        if r["location"] not in best[k]["location"]:
            best[k]["location"] += "; " + r["location"]
        if best[k]["closes"] and r["closes"] > best[k]["closes"]:  # same post at another campus closes later: keep the open one
            best[k]["closes"], best[k]["job_url"] = r["closes"], r["job_url"]
        dropped["duplicate"] += 1
    else:
        best[k] = r
urls = {}
for r in best.values():
    urls.setdefault((r["job_url"], key(r["job_title"])), r)
PJB = "pakistanjobsbank"
full = [r for r in urls.values() if len(r["description"]) >= 80 and r["source"] != PJB]
ft = {(co(r), key(r["job_title"])) for r in full}
thin = [r for r in urls.values() if len(r["description"]) < 80 and (co(r), key(r["job_title"])) not in ft]
# a newspaper position is left out when the employer's own ad for the same title is already held; grades and plurals are ignored
base = lambda t: re.sub(r"s$", "", key(re.sub(r"\([^)]*\)|\b[BP]PS\W*\d+", "", t)))  # noqa: E731
held = {(n, base(r["job_title"])) for r in full + thin for n in (key(r["company"]), key(r["company"])[:14] if r["source"] not in GOV else "")}
pjb = [r for r in urls.values() if r["source"] == PJB]
keep = [r for r in pjb if not {(key(r["company"]), base(r["job_title"])), (key(r["company"])[:14], base(r["job_title"]))} & held]
dropped["newspaper position already held from the employer"] = len(pjb) - len(keep)
thin += keep
year_ago = str(date.today().replace(year=date.today().year - 1))
for r in full + thin:
    r["skills"] = "; ".join(skills(r["job_title"] + "\n" + (r["description"] if r["source"] != PJB else "")))
    r["may_be_closed"] = "yes (posted over 1 year ago)" if r["posted_at"] and r["posted_at"] < year_ago else ""
    if r["closes"] and r["closes"] < str(date.today()):
        r["may_be_closed"] = f"yes (closing date was {r['closes']})"
    r["may_be_closed"] = r["may_be_closed"] or r.pop("note", "")
    r.pop("note", None)
    del r["closes"]
cols = ["company", "job_title", "description", "skills", "location", "employment_type", "department", "posted_at", "may_be_closed", "job_url", "source"]
for name, data in (("pakistan_jobs_with_descriptions", full), ("pakistan_jobs_titles_only", thin)):
    data.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with open(R / f"{name}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(data)
    (R / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), "utf-8")
c = Counter(r["company"] for r in full)
with open(R / "companies_with_jobs.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["company", "jobs_with_description"])
    w.writerows(c.most_common())
print("WITH DESCRIPTION", len(full), "companies", len(c), "| with skills", sum(bool(r["skills"]) for r in full), "| older than 1y",
      sum(bool(r["may_be_closed"]) for r in full), "| TITLE ONLY", len(thin), "companies", len({r["company"] for r in thin}))
print("dropped", dict(dropped))
print(Counter(r["source"] for r in full))
print(c.most_common(130))
AREA = {"software/web/mobile": r"software|developer|full.?stack|front.?end|back.?end|\.net|mobile|android|ios\b", "AI/data": r"\bai\b|machine|data|\bml\b",
        "security": r"security|soc\b|secops", "design/video/creative": r"design(?!.*verif)|video|creative|graphic|artist", "marketing/SEO": r"market|seo|content|social",
        "sales/BD": r"sales|business dev|account (exec|manager)|closer", "HR": r"\bhr\b|human|talent|recruit", "finance": r"financ|account(ant|s|ing)|audit|tax",
        "embedded/chip/hardware": r"embedded|fpga|asic|vlsi|firmware|hardware|verification", "QA": r"\bqa\b|sqa|test", "devops/cloud/network": r"devops|cloud|network|system|infrastr"}
print({k: sum(bool(re.search(v, r["job_title"], re.I)) for r in full) for k, v in AREA.items()})
