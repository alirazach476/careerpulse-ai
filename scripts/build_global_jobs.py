"""Join real ads found for the user's company list; label AI-written rows for employers with none. Writes reports/global_jobs/global_jobs.csv + global_company_results.csv."""
import csv
import glob
import json
import re
import sys
from collections import Counter, defaultdict

import pyarrow.parquet as pq
from collect_pk_hosted_util import TXT
from global_companies import ROOT, key, load
from global_exclusions import AI_SHUT_OUT, NOT_THIS_EMPLOYER, TERMS_FORBID, TERMS_UNREADABLE
from global_roles import ROLES, SECTORS
from global_sectors import SECTOR
from skill_gaps import add_skills
from skills_vocab import skills

R = ROOT / "reports/global_jobs"
CAP = 25
TODAY = "2026-12-25"
OLD = "2026-06-25"  # six months: such ads may be filled
AI_LABEL = "AI-written example role for this kind of business; not a real vacancy"
EMAIL, PHONE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), re.compile(r"(?<![\w/-])(?:\+\d{1,3}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")
NO_SITE = TERMS_FORBID | TERMS_UNREADABLE | AI_SHUT_OUT
COLS = ["data_type", "company", "job_title", "description", "skills", "location", "employment_type", "posted_at", "may_be_old", "job_url", "source", "ai_label", "why_no_real_ad", "skills_source"]


def rd(p):
    p = R / p
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def clean(s):
    return re.sub(r"\n{3,}", "\n\n", PHONE.sub("[phone removed]", EMAIL.sub("[email removed]", s or ""))).strip()


def day(s):
    """ISO day, or blank when the date cannot be read or lies in the future."""
    m = re.match(r"(20\d\d)-?(\d\d)-?(\d\d)", str(s or ""))
    d = f"{m[1]}-{m[2]}-{m[3]}" if m else ""
    return d if d <= TODAY else ""


def place(s):
    p = [x.strip() for x in (s or "").split(",") if x.strip()]
    if len(p) > 25:
        return f"Remote ({len(p)} countries or regions{', including Pakistan' if 'Pakistan' in p else ''})"
    return ", ".join(p)


def plain(s):
    if re.search(r"<(p|li|div|br|span|ul|strong|b)\b|&(nbsp|amp|lt|gt|rsquo|#\d+);", s or ""):
        s = TXT(s)
    return s


def row(company, j, kind, source):
    et = j.get("employment_type") or ""
    return dict(data_type=kind, company=company, job_title=clean(j["title"])[:200], description=clean(plain(j["description"])), location=place(j.get("location")), posted_at=day(j.get("posted_at")),
                employment_type=", ".join(map(str, et)) if isinstance(et, list) else str(et), job_url=j["url"], source=source, ai_label="", why_no_real_ad="")


def held(names):
    """Ads already in the project's own store (Himalayas, Greenhouse, Arbeitnow ...)."""
    out, seen = defaultdict(list), set()
    k = {key(n): n for n in names}
    for f in glob.glob(str(ROOT / "data/silver/**/jobs.parquet"), recursive=True):
        if "quarantine" in f:
            continue
        t = pq.read_table(f, columns=["source_id", "external_id", "company_name", "title", "description_text", "location_raw", "employment_type_raw", "posted_at", "source_url", "application_url"])
        for r in t.to_pylist():
            n = k.get(key(r["company_name"] or ""))
            if n and (n, r["source_id"]) not in NOT_THIS_EMPLOYER and (r["source_id"], r["external_id"]) not in seen:
                seen.add((r["source_id"], r["external_id"]))
                out[n].append((r["source_id"], dict(title=r["title"], description=r["description_text"] or "", location=r["location_raw"], posted_at=str(r["posted_at"] or ""), url=r["source_url"] or r["application_url"], employment_type=r["employment_type_raw"])))
    return out


def main():
    lst = load()
    emp = list(dict.fromkeys(r["hires_through"] for r in lst))
    real, listed = defaultdict(list), {}
    for n, v in rd("career_sites.json").items():
        if n in emp and v.get("jobs") and n not in NO_SITE and (n, v["host"]) not in NOT_THIS_EMPLOYER:
            real[n] += [row(n, j, "real_ad_company_site", v["host"]) for j in v["jobs"]]
            listed[n] = v.get("listed")
    for m in ("api", "hosts", "oracle", "workday"):
        for k, v in rd(f"ats_{m}.json").items():
            n = k.split("|")[0]
            if n in emp and v.get("jobs") and n not in NO_SITE and (n, v["host"]) not in NOT_THIS_EMPLOYER and (n, k.split("|")[1]) not in NOT_THIS_EMPLOYER:
                real[n] += [row(n, j, "real_ad_company_site", v["host"]) for j in v["jobs"]]
                listed[n] = listed.get(n) or v.get("listed")
    for n, js in rd("usajobs.json").items():
        real[n] += [row(n, j, "real_ad_company_site", "usajobs.gov") for j in js]
    for n, js in rd("himalayas.json").items():
        if (n, "himalayas") not in NOT_THIS_EMPLOYER:
            real[n] += [row(n, j, "real_ad_job_board", "himalayas") for j in js]
    for n, js in held(emp).items():
        js.sort(key=lambda x: x[1]["posted_at"], reverse=True)
        room = max(CAP - len(real[n]), 0)
        real[n] += [row(n, j, "real_ad_company_site" if "boards" in s else "real_ad_job_board", s.replace("_boards", "")) for s, j in js[:room]]
    rows, seen, miss = [], set(), []
    results = {}
    for n in emp:
        mine = []
        for r in real.get(n, []):
            k = (n, r["job_title"].lower(), r["location"].lower(), r["description"][:300])
            if r["job_url"] and r["job_url"] not in seen and k not in seen and r["job_title"] and len(r["description"]) >= 80:
                seen |= {r["job_url"], k}
                r["skills"] = "; ".join(skills(r["job_title"] + "\n" + r["description"])[:15])
                r["may_be_old"] = "yes" if r["posted_at"] and r["posted_at"] < OLD else ""
                mine.append(r)
        if not mine:
            why = "its site terms ban automated reading; nothing in permitted sources" if n in TERMS_FORBID else "its site terms could not be opened, so permission is unclear; nothing in permitted sources" if n in TERMS_UNREADABLE else "its robots.txt shuts out AI agents; nothing in permitted sources" if n in AI_SHUT_OUT else "no readable real ad found on its own site or in permitted sources"
            if n not in SECTOR:
                miss.append(n)
                continue
            for t in SECTORS[SECTOR[n]]:
                d, s = ROLES[t]
                mine.append(dict(data_type="ai_generated", company=n, job_title=t, description=d, skills=s, location="", employment_type="", posted_at="", may_be_old="", job_url="", source="AI (Claude)", ai_label=AI_LABEL, why_no_real_ad=why))
        rows += mine
        results[n] = mine
    if miss:
        print(len(miss), "without a sector:", " | ".join(miss))
    assert len(rows) == sum(map(len, results.values()))
    add_skills(rows)  # filled rows are marked in skills_source
    with (R / "global_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)
    with (R / "global_real_jobs_only.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(r for r in rows if r["data_type"] != "ai_generated")
    with (R / "global_company_results.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["company", "hires_through", "result", "rows_in_file", "ads_seen_on_official_site", "sources", "why_no_real_ad", "official_careers_site"])
        site = {n: f"https://{v['host']}/" for n, v in rd("career_sites.json").items() if v.get("host") and (n, v["host"]) not in NOT_THIS_EMPLOYER}
        for r in lst:
            m = results.get(r["hires_through"], [])
            ai = bool(m) and m[0]["data_type"] == "ai_generated"
            w.writerow([r["company"], r["hires_through"], "ai_generated" if ai else "real_ads", len(m), listed.get(r["hires_through"], "") if not ai else "", "; ".join(sorted({x["source"] for x in m})), m[0]["why_no_real_ad"] if ai else "", site.get(r["hires_through"], "")])
    c = Counter(r["data_type"] for r in rows)
    e = Counter(m[0]["data_type"] == "ai_generated" for m in results.values() if m)
    print("rows", len(rows), dict(c), "| employers real", e[False], "AI", e[True])
    print("employers whose real ads come only from a job board:", sum(all(x["data_type"] == "real_ad_job_board" for x in m) for m in results.values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
