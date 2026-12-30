"""One result row per company on the owner's lists: website, careers page, jobs collected, reason if none. Offline."""
import csv
import json
import re
import sys
from collections import Counter, defaultdict

from user_list_companies import ROOT, D, key, load

sys.stdout.reconfigure(encoding="utf-8")
R = ROOT / "reports"
J = lambda p: json.loads((R / p).read_text("utf-8")) if (R / p).exists() else {}  # noqa: E731
lk, sites, inline = J("company_registry/user_list_lookup.json"), J("pk_jobs/user_list_sites_raw.json"), J("pk_jobs/user_list_inline_raw.json")
jobs = json.loads((R / "pk_jobs/pakistan_jobs_with_descriptions.json").read_text("utf-8"))
ALIAS = {"dplit": "dpl", "northbaysolutions": "northbay", "kalsoft": "kalsoft", "netsoltech": "netsoltechnologies", "tenpearls": "10pearls", key("Rebiz LLC (Base Camp Data)"): "basecampdatasolutions"}
cnt = defaultdict(int)
for j in jobs:
    k = key(j["company"])
    cnt[ALIAS.get(k, k)] += 1
_, comp, generic = load()
# address blocks in the source file that look machine-made: one street/postcode repeated for dozens of firms, or phones like 444 4444
sus = set()
for r in csv.DictReader(open(D / "software_houses_pk.csv", encoding="utf-8-sig")):
    a, p = r["Address"] or "", re.sub(r"\D", "", r["Contact No"] or "")
    if re.search(r"(Khayaban-e-(Shahbaz|Ittehad), Karachi, Sindh 75530|Gulshan-e-Iqbal, Faisalabad|New Quetta Housing Scheme|near FC College|Shop No\. \d+, Main Market, Gulberg III)", a) or re.search(r"(\d)\1{6}$", p):
        sus.add(key(r["Company Name"]))
rows = []
for k, c in comp.items():
    e = lk[k]
    n = cnt.get(k, 0)
    note = (sites.get(k, {}).get("note") or "") + " " + (inline.get(k, {}).get("note") or "")
    if n:
        res = "jobs collected"
    elif e["status"] != "verified":
        res = {"no website found": "no website found under this name", "robots.txt disallows": "website's robots.txt does not allow automated reading",
               "site blocks automated access": "website blocks automated access (or is not theirs)"}.get(e["status"], "possible website, not confirmed as this Pakistani company")
    elif "terms mention" in note:
        res = "website terms restrict automated access - not collected"
    elif any(b.startswith("careers-page") for b in e.get("boards", [])):
        res = "uses careers-page.com, whose terms forbid automated access - not collected"
    elif e.get("careers_pages"):
        res = "careers page found, no readable job ads on it"
    else:
        res = "website found, no careers page"
    rows.append(dict(company=c["company"], city=" / ".join(c["cities"]), result=res, jobs_collected=n, website=e.get("website", ""),
                     careers_page=(e.get("careers_pages") or [{}])[0].get("url", ""), website_check=e["status"], evidence=e.get("evidence", ""),
                     list_entry_looks_unreliable="yes (repeated or filler address/phone)" if k in sus else ""))
rows.sort(key=lambda r: (-r["jobs_collected"], r["result"], r["company"].lower()))
with open(R / "pk_jobs/your_companies_results.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, rows[0])
    w.writeheader()
    w.writerows(rows)
print(len(rows), Counter(r["result"] for r in rows))
print("with jobs", sum(r["jobs_collected"] > 0 for r in rows), "jobs", sum(r["jobs_collected"] for r in rows), "| suspicious entries", len(sus & set(comp)), "of which verified website", sum(lk[k]["status"] == "verified" for k in sus & set(comp)))
print([(r["company"], r["jobs_collected"]) for r in rows if r["jobs_collected"]])
