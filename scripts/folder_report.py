"""One row per file in companies/: what the file holds, and which real ads were found for that company."""
import csv
import json
import sys
from collections import Counter

from user_list_companies import ROOT, key

sys.stdout.reconfigure(encoding="utf-8")
R = ROOT / "reports/pk_jobs"
rd = lambda n: list(csv.DictReader(open(R / n, encoding="utf-8-sig")))  # noqa: E731
roles, jobs, thin = rd("companies_folder_roles.csv"), rd("pakistan_jobs_with_descriptions.csv"), rd("pakistan_jobs_titles_only.csv")
lk = json.loads((ROOT / "reports/company_registry/folder_lookup.json").read_text("utf-8"))
notes = {v["company"]: v["note"] for f in ("folder_inline_raw.json", "folder_sites_raw.json") for v in json.loads((R / f).read_text("utf-8")).values()}
ALIAS = {"COMSATS": "COMSATS University Islamabad", "Ignite": "Ignite National Technology Fund", "Jazz": "JazzWorld"}
BLOCK = {"Systems Limited": "job system's robots.txt disallows bots", "Meezan Bank": "job system refuses automated access", "CureMD": "job system (Workday) refuses automated access",
         "Contour Software": "job system (Workday) refuses automated access", "Cisco": "job system (Workday) refuses automated access"}
BLOCK |= {n: f"uses {p}, whose terms forbid automated access" for p, ns in {"Simplicant": ["7Vals", "PakWheels", "Mindstorm Studios"], "careers-page.com": ["CarbonTeq", "Gigalabs", "Haball"]}.items() for n in ns}
BLOCK |= {n: "uses Breezy, whose terms could not be read (on hold)" for n in ("Avanceon", "Dubizzle Labs", "Zameen", "Bykea", "Strategic Systems International")}
names = sorted({r["company"] for r in roles})


JK, TK = ([key(r["company"]) for r in d] for d in (jobs, thin))


def count(keys, n):
    k = key(ALIAS.get(n, n))
    if n == "IT Vision Pvt Ltd":  # a different company from IT Vision Solutions
        return 0
    return sum(x == k or (len(k) > 5 and len(x) > 5 and (x.startswith(k) or k.startswith(x))) for x in keys)


rows = []
for n in names:
    v = next(x for x in lk.values() if x["company"] == n)
    c = Counter(r["label"] for r in roles if r["company"] == n)
    real, t = count(JK, n), count(TK, n)
    note = notes.get(n, "")
    st = "real ads collected" if real else "only job titles found" if t else BLOCK.get(n) or (
        "website terms restrict automated access" if "terms mention" in note else "careers page read, no usable open ad on it" if v["status"] == "verified" else
        "website blocks automated access" if v["status"][:8] in ("HTTP 403", "HTTP 429", "HTTP 202") else "robots.txt disallows" if "robots" in v["status"] else
        "no official careers page found" if v["status"].startswith("no ") else "website did not answer")
    rows.append([n, real, t, st, sum(c.values()), c["ChatGPT role profile"], c["ad seen by ChatGPT"], c["old ad, per ChatGPT"], c["not stated"], (v["careers"] or v["web"] or [""])[0]])
with open(R / "companies_folder_results.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["company", "real_ads_with_description", "real_titles_only", "result", "roles_in_your_file", "file_says_generic_profile", "file_says_ad_seen", "file_says_old_ad", "file_does_not_say", "official_page"])
    w.writerows(rows)
print(len(rows), Counter(r[3] for r in rows).most_common(), "real ads", sum(r[1] for r in rows), "in", sum(r[1] > 0 for r in rows), "companies; titles", sum(r[2] for r in rows))
print([(r[0], r[1]) for r in rows if r[1]])
