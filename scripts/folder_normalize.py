"""Offline: turn the raw pages of companies from companies/*.txt into job rows (folder_jobs.json). Only real vacancies; ones that closed within the last year are kept with their closing date."""
import html
import json
import re
import sys
from collections import Counter
from datetime import date, datetime

from collect_pk_boards import PK
from collect_pk_hosted_util import TXT
from user_list_companies import ROOT

R = ROOT / "reports/pk_jobs"
TODAY = date.today()
out, drop = [], Counter()
# page is not an ad by the named company (template filler, article page, other firms' board, machine-written aggregator text, foreign office)
NOT_REAL = {"Devbox", "Service Industries Limited", "CarbonTeq", "Deloitte Yousuf Adil", "KPMG Taseer Hadi", "MCB Bank", "IBM Pakistan", "PSO", "Rolustech", "AGP", "EFU Life", "Nisum",
            "Dawaai", "Finja", "Synopsys", "Zong", "Educative", "Huawei", "Call Courier", "Khushhali Microfinance Bank", "Cybernet"}


def load(n):
    return json.loads((R / n).read_text("utf-8"))


def when(s):
    for f in ("%d-%m-%Y", "%d %b, %Y", "%d %B, %Y", "%d %B %Y"):
        try:
            return datetime.strptime(re.sub(r"(\d)(st|nd|rd|th)", r"\1", s.strip()), f).date()
        except ValueError:
            pass


def add(company, title, loc, text, url, posted="", etype="", dept="", closes=None):
    if closes and closes < TODAY:
        if (TODAY - closes).days > 365:
            drop["closed over a year ago"] += 1
            return
        drop["(kept, marked closed)"] += 1
    loc = loc.strip(", ") or "Pakistan"
    out.append(dict(company=company, job_title=re.sub(r"\s+", " ", html.unescape(title)).strip(" -|"), location=loc, description=text.strip(), job_url=url,
                    posted_at=str(posted or "")[:10], employment_type=etype or "", department=dept or "", closing_date=str(closes or "")))


def after(t, *marks):
    for m in marks:
        g = re.search(m, t, re.S)
        if g:
            return t[g.end():]
    return t


def city(t, default="Pakistan"):
    m = PK.search(t)
    return default if not m or m[0].lower() in ("pakistan", "(pk)") else f"{m[0].title()}, Pakistan"


for p in ("oracle", "sf"):
    for v in load(f"enterprise_{p}.json").values():
        for j in v:
            add(j["company"], j["job_title"], j["location"].replace(", PK, Pakistan", ", Pakistan"), j["description"], j["job_url"], j["posted_at"], j["employment_type"], j["department"])

for v in load("folder_sites_raw.json").values():
    n = v["company"]
    for j in v["jobs"]:
        t, ld, title = j["text"], j["ld"] or {}, j["title"] or j.get("h1") or ""
        if n in NOT_REAL:
            drop["page is not a real vacancy of this company"] += 1
            continue
        if re.search(r"(?i)this vacancy has (now )?expired", t):
            drop["marked expired on the page"] += 1
            continue
        if n == "Cogilent Solutions":  # BrightSpyre, Cogilent's job board: ads belong to other employers, named in each ad
            tt = re.sub(r"^BrightSpyre \| ", "", j["title_tag"])
            m = re.search(r"Apply Now (.{2,80}?) \d+ views Posted date (\d+\w\w \w+, \d{4}) Last date to apply (\d+\w\w \w+, \d{4})(.*)", t, re.S)
            if not m or re.search(r"(?i)request for|expression of interest|insurance|quotation|terms of reference", tt):
                drop["tender or unclear ad"] += 1
                continue
            lo = re.search(r"Locations (.*?) Category", m[4])
            add("Confidential employer (via BrightSpyre)" if m[1] == "Confidential" else m[1], tt, (lo[1] if lo else "") + ", Pakistan", after(m[4], r"Experience [\w .+-]{1,20}?(?= [A-Z])"), j["url"], when(m[2]), closes=when(m[3]))
            continue
        if ld:
            a = ld.get("jobLocation") or {}
            a = (a[0] if isinstance(a, list) and a else a or {}).get("address") or {}
            loc = ", ".join(str(x) for x in (a.get("addressLocality"), a.get("addressRegion")) if x) if isinstance(a, dict) else str(a)
            c = str(a.get("addressCountry") or "") if isinstance(a, dict) else ""
            if not PK.search(loc + " " + c) and c != "PK":
                drop["not in Pakistan / location not stated"] += 1
                continue
            vt = (ld.get("validThrough") or "")[:10]
            if vt and vt < str(TODAY):
                drop["closing date passed"] += 1
                continue
            add(n, title, loc + ("" if "akistan" in loc else ", Pakistan"), TXT(ld.get("description")) or t, j["url"], ld.get("datePosted"), ld.get("employmentType") if isinstance(ld.get("employmentType"), str) else "")
        elif n == "SastaTicket":
            title = re.sub(r" - Sastat.*", "", j["title_tag"])
            add(n, title, city(after(t, r"Job Description for ")), after(t, r"Apply now Job Description for " + re.escape(title), r"Apply now "), j["url"])
        elif n == "IBEX":
            add(n, re.sub(r" - ibex\.?$", "", j["title_tag"]), city(t), after(t, r"Job Overview "), j["url"])
        elif n == "Rapidev":
            if title:
                add("Rapiguard" if "/rapiguard/" in j["url"] else n, title, "Islamabad, Pakistan", after(t, r"Employment Type [\w-]+ "), j["url"])
        elif n == "University of the Punjab":
            m = re.search(r"Closing Date (\d\d-\d\d-\d{4})", t)
            add(n, title, "Pakistan", after(t, r"(?=Job Type :)").split("Back to Careers")[0], j["url"], closes=when(m[1]) if m else None)
        elif n == "Kualitatem":
            add(n, title, "Lahore, Pakistan", after(t, r"BACK .{3,90}? DESCRIPTION: (DESCRIPTION: )?"), j["url"])
        elif n in ("Dastgyr", "Lucky Cement"):
            if "our-people" not in j["url"]:
                add(n, title, city(t), after(t, r"Apply Now "), j["url"])
        elif n == "WAMO Labs":
            drop["page is not a real vacancy of this company"] += 1
        else:
            drop["unhandled " + n] += 1

w = load("folder_web_raw.json")
for j in w["COMSATS"]["jobs"]:
    t = j["text"]
    m = re.search(r"Closing Date: (\d\d-\d\d-\d{4})", t)
    ca = re.search(r"COMSATS University Islamabad ?-? ?([\w ]*?) ?Campus", t)
    camp = (ca[1].strip() if ca else "") or "Islamabad"
    d = after(t, r"Application Fee \d* ?(PKR)? ?").split("Applicant Profile Requirements")[0]
    sp = re.search(r"(?i)Area 0?o?f Specialization ?[-:–]* ?\(?(.+?)\)? Eligibility Criteria", d)
    ti = j["h1"] + (f" ({sp[1].strip(' -()')})" if sp and len(sp[1]) < 70 else "")
    ty = re.search(r"Type: (\w+)", t)
    add("COMSATS University Islamabad", ti, f"{camp}, Pakistan", d, j["url"], etype=ty[1] if ty else "", closes=when(m[1]) if m else None)
for j in w["Turing Technologies"]["jobs"]:
    add("Turing Technologies", j["h1"], city(j["text"]), after(j["text"], r"Full Time ", r"Part Time ").split("Apply today")[0], j["url"])
for j in w["Code District"]["jobs"]:
    add("Code District", j["h1"], "Lahore, Pakistan", after(j["text"], r"Apply Now .{3,60}? Job Description "), j["url"])
for j in w["Intelliscence"]["jobs"]:
    add("Intelliscence", j["h1"], "Not stated in ad (company is in Pakistan)", after(j["text"], r"About this Role ").split("Apply Now")[0], j["url"])
for j in w["LUMS"]["jobs"]:
    m = re.search(r"SignIn Jobs (.+?) Job Type (.+?) Apply By (\d+ \w+, \d{4})", j["text"])
    if m:
        add("LUMS", m[1], "Lahore, Pakistan", after(j["text"], r"Position Overview "), j["url"], dept=m[2], closes=when(m[3]))
for j in w["Mindbridge"]["jobs"]:
    add("Mindbridge", j["title_tag"], "Lahore, Pakistan", "", j["url"])
for j in w["GIKI"]["jobs"]:
    if "2026/12/08" in j["url"]:
        add("GIKI", "Assistant / Associate Professor (Artificial Intelligence, Computer Science)", "Topi, Khyber Pakhtunkhwa, Pakistan", after(j["text"], r"Home > Job Vacancy > "), j["url"], "2026-12-08")
    if "2026/11/27" in j["url"]:
        add("GIKI", "Staff positions (several posts, listed in the description)", "Topi, Khyber Pakhtunkhwa, Pakistan", after(j["text"], r"Home > Job Vacancy > JOB OPPORTUNITIES "), j["url"], "2026-11-27")

lk = json.loads((ROOT / "reports/company_registry/folder_lookup.json").read_text("utf-8"))
iba = next(v for v in lk.values() if v["company"] == "IBA Karachi")["careers_pages"][0]
full = json.loads((R / "iba_page.json").read_text("utf-8")) if (R / "iba_page.json").exists() else iba["text"]
for b in re.split(r"Position: ", full)[1:]:
    m = re.match(r"(.{3,140}?) Last date to apply: \w+ (\d+ \w+, \d{4}) (.*)", b, re.S)
    if m:
        add("IBA Karachi", m[1], "Karachi, Pakistan", m[3], iba["url"] + "#" + re.sub(r"\W+", "-", m[1].lower()), closes=when(m[2]))
    else:
        drop["IBA block without closing date"] += 1

INLINE = {"DOT LABS", "Descon", "IT Vision Solutions", "K-Electric", "Phaedra Solutions", "Sehat Kahani", "Shifa International Hospitals Limited"}
for v in load("folder_inline_raw.json").values():
    for j in v["jobs"]:
        if v["company"] in INLINE:
            posted = re.search(r"\b(\w{3}) (\d{1,2}), (20\d\d)", j["text"][:90])
            posted = datetime.strptime(" ".join(posted.groups()), "%b %d %Y").date() if posted else ""
            add(v["company"], j["title"], city(j["text"], f"Not stated in ad (company is in {(v['cities'] or ['Pakistan'])[0]}, Pakistan)".replace("Pakistan, Pakistan", "Pakistan")), j["text"], j["url"], posted)

for v in load("folder_pdf_raw.json").values():
    for j in v["jobs"]:
        t = re.sub(r"[ \t]+", " ", j["text"]).strip()
        if v["company"] == "1link" and "28 Decem" in t:
            add("1LINK", "Senior Manager / Manager - Open Systems (OS), Linux & Storage System Administration", "Karachi, Pakistan", t, j["url"], closes=date(2026, 12, 28))
        elif v["company"] == "1link" and (m := re.search(r"Deadline: (April 30|May 22|19-Feb)[-, ]+2026", t)):
            add("1LINK", re.search(r"WE ARE\s+HIRING!\s+(.+?)\s+REQUIREMENTS", t, re.S)[1], "Karachi, Pakistan", t, j["url"], closes={"April 30": date(2026, 4, 30), "May 22": date(2026, 5, 22), "19-Feb": date(2026, 2, 19)}[m[1]])
        elif v["company"] == "Ignite" and (m := re.search(r"/uploads/(2026)/(\d\d)/", j["url"])) and len(t) > 300 and "Finance.pdf" not in j["url"]:
            ti = re.search(r"Position(?: Title)?: ([^\n]+)", t)
            add("Ignite National Technology Fund", ti[1] if ti else "Head of AI" if "head-of-ai" in j["url"] else t.split("\n")[0], "Islamabad, Pakistan", t, j["url"], f"{m[1]}-{m[2]}")
        elif "Faculty_Ad_KHI_2026" in j["url"]:
            add("FAST NUCES", "Faculty Positions (Karachi campus)", "Karachi, Pakistan", t, j["url"], "2026-10-25")

for v in load("portal_sites_raw.json").values():  # employers first seen on job portals; PSDF's ads are for jobs in Saudi Arabia
    n = v["company"]
    if n in ("Unity Films", "Aesyrix", "Rank Drill", "Crescent"):
        for j in v["jobs"]:
            ld = j["ld"] or {}
            where = {"Crescent": "Not stated in ad (company is in Karachi, Pakistan)", "Rank Drill": "Lahore, Pakistan"}.get(n, "Rawalpindi, Pakistan")
            add("Crescent Steel and Allied Products Limited" if n == "Crescent" else n, j["title"] or j["h1"], where, TXT(ld.get("description")) or after(j["text"], r"Crescent Steel and Allied Products Limited "),
                j["url"], ld.get("datePosted"))

for j in load("tps_raw.json"):  # TPS (IRIS) site; ads are dated 2018-2020 and end up marked as possibly closed
    add("TPS", re.sub(r" - TPS.*$", "", j["title"]), city(j["text"][:200], "Not stated in ad (company is in Karachi, Pakistan)"), after(j["text"], r"Posted \d+ years? ago "), j["url"], j["posted"])

sys.stdout.reconfigure(encoding="utf-8")
(R / "folder_jobs.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), "utf-8")
print(len(out), "ads;", dict(drop))
c = Counter(j["company"] for j in out)
print(c)
seen = Counter()
for j in out:
    seen[j["company"]] += 1
    if seen[j["company"]] <= 3:
        print(j["company"], "|", j["job_title"][:75], "|", j["location"][:45], "|", j["posted_at"], j["closing_date"], "|", len(j["description"]), "|", re.sub(r"\s+", " ", j["description"])[:110])
