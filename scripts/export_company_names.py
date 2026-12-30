"""One list of all company / employer names held, from the combined jobs file and the company registry."""
import csv
import re
from collections import Counter
from pathlib import Path

from private_link import SAME_AS

csv.field_size_limit(10**8)
ROOT = Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(ROOT / p, encoding="utf-8-sig")))  # noqa: E731
key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
out = {}
def add(name, gov, real=0, ai=0):
    name = " ".join(name.split())
    if key(name):
        r = out.setdefault(key(name), dict(company=name, type="", real_job_rows=0, ai_job_rows=0))
        r["type"] = "government" if gov or r["type"] == "government" else "private / other"
        r["real_job_rows"] += real
        r["ai_job_rows"] += ai
for r in rd("reports/pk_jobs/pakistan_jobs_combined.csv"):
    real = r["data_type"].startswith("real")
    add(r["company"], r["government_institution"], real, not real)
for p in sorted((ROOT / "reports/company_registry").glob("*master*.csv")):
    rows = rd(p.relative_to(ROOT))
    col = next((c for c in ("company_name", "company", "name", "canonical_name") if rows and c in rows[0]), None)
    print(p.name, len(rows), col, list(rows[0])[:8])
    for r in rows if col else []:
        add(r[col], "")
for a, b in SAME_AS.items():
    add(a, "")
    if key(a) in out:
        out[key(a)]["same_company_as"] = "; ".join(x for x in b if key(x) in out and out[key(x)]["real_job_rows"])
for r in out.values():
    r.setdefault("same_company_as", "")
rows = sorted(out.values(), key=lambda r: r["company"].lower())
with open(ROOT / "reports/company_registry/all_company_names.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), Counter(r["type"] for r in rows), "with real jobs:", Counter(r["type"] for r in rows if r["real_job_rows"]), "no jobs:", sum(not r["real_job_rows"] and not r["ai_job_rows"] for r in rows))
left = [r for r in rows if r["type"] != "government" and not r["real_job_rows"]]
print("private without real jobs:", len(left), "of which another spelling of a company with jobs:", sum(bool(r["same_company_as"]) for r in left))
print([r["company"] for r in rows if r["type"] != "government"][::150])
