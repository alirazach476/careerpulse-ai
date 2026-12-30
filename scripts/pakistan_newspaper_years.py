"""Real newspaper vacancies of 2023-2025 that no other Pakistan file holds -> reports/pakistan_jobs/pakistan_newspaper_jobs.csv

Ads come from pakistanjobsbank.com (collect_pjb_years.py and the older pjb_old_raw.json). The ad is an image, so the site prints only employer, positions, places and
keywords: the description is AI-written for the role and says so. All these ads are older than a year or close to it, so every row is marked closed.
"""
import csv
import re
from collections import Counter

import pjb_jobs
from canada_open_apply import words
from newspaper_roles import describe
from pakistan_open_apply import held
from uk_open_apply import COLS, write_up
from user_list_companies import ROOT, key, no_staff_names

SOURCES = ("pjb_years_raw.json", "pjb_old_raw.json")
NOTE = "AI-written from the job title, not the employer's text; the ad itself is an image at the link.\n"


ROLE = (r"(?:(?:senior|junior|deputy|assistant|chief|lady|female|male|trainee|general|regional|area|territory|field|management|graduate|hr|it|sales|marketing|accounts?|finance|admin|operations|security|office|project|quality|section|medical|software|civil|electrical|mechanical|htv|ltv|trailer) *[/&-]? *(?:and )?)*"
        r"(?:managers?|officers?|executives?|representatives?|engineers?|drivers?|guards?|constables?|nurses?|teachers?|lecturers?|technicians?|operators?|accountants?|assistants?|supervisors?|coordinators?|directors?|clerks?|trainees?|internees?|staff|faculty|doctors?|workers?|marketing|sales)")
ONLY_ROLE = re.compile(rf"(?i)^{ROLE}(?: *[/&,] *{ROLE}| and {ROLE})*(?: (?:lahore|karachi|islamabad|rawalpindi|pakistan))?$|^(?:semi )?government (?:organi[sz]ation|department)|^(?:rawalakot|lahore|karachi|islamabad|rawalpindi|multan|faisalabad|peshawar|quetta)$")
END_ROLE = re.compile(r"(?i) (?:(?:section|medical|commissioned|staff|htv|ltv|trailer|/|&) )*(?:constables?|nurses|drivers?|officers(?: examinations)?|sipahi|soldiers?|teachers|lecturers|internees)$")


def employer(name):
    """a heading that names only the job is no employer; 'Sindh Police Constable' is Sindh Police"""
    if name.startswith("Employer not named"):
        return name
    if ONLY_ROLE.search(name):
        return f"Employer not named in the ad ({name})"
    return END_ROLE.sub("", name).strip() or name


def rows_of(ads, pairs, c):
    """one row for each employer, title and place; the newest ad stays"""
    best = {}
    for r in sorted(ads, key=lambda r: r["posted_at"], reverse=True):
        r["company"] = employer(r["company"])
        title = no_staff_names(re.sub(r"\s+", " ", r["job_title"]).strip(" -"))
        k = key(r["company"]), words(title)
        if re.search(r"(?i)laptop scheme|youth programme|health clinic program$|karobar finance|\(\s*(?:one|two|three|six|\d+) months? courses?\)|short courses|free .*(?:courses?|certificat|degree|training)|supplementary course|\b0?[2-6] years\)", title) or re.search(r"(?i)\bfree\b.*(?:course|advance|training|\bIT\b)", r["company"]):
            c["a course or public scheme, not a job"] += 1
        elif not k[0] or not k[1]:
            c["no employer or title"] += 1
        elif k in pairs:
            c["already in the main Pakistan file"] += 1
        elif k in best:
            c["same post advertised again"] += 1
        else:
            best[k] = r | dict(job_title=title)
    return list(best.values())


def build():
    ads, c = [], Counter()
    for src in SOURCES:
        ads += pjb_jobs.main(src, "pjb_years_tmp.json", keep=lambda d: "2023-01-01" <= d < pjb_jobs.CUT)
    (pjb_jobs.R / "pjb_years_tmp.json").unlink()
    out, vague = [], Counter()
    for r in rows_of(ads, held()[0], c):
        facts = r["description"].split("\n", 1)[1].replace("\nThe full ad, with duties and closing date, is an image at the link.", "")
        if g := describe(r["job_title"], r["company"]):
            text, skills, how = f"{g[0]}: {g[1]}", g[2], "AI-written from the job title"
        else:
            text, skills, how = write_up(r["job_title"])
            if "general" in how:
                vague[r["job_title"]] += 1
        c[how] += 1
        out.append(dict(data_type="real older newspaper position (closed), AI-written description", company=r["company"], job_title=r["job_title"], description=f"{NOTE}{text}\nFrom the notice: {facts}", skills=re.sub(r";\s*", "; ", skills), location=r["location"],
                        employment_type=r["employment_type"], pay_in_list="", posted_at=r["posted_at"], may_be_closed=f"closed (newspaper ad of {r['posted_at']})", job_url=r["job_url"], source="pakistanjobsbank", skills_source=how))
    out.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with (ROOT / "reports/pakistan_jobs/pakistan_newspaper_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(out)
    print(len(out), "jobs", len({key(r["company"]) for r in out}), "employers", dict(c), Counter(r["posted_at"][:4] for r in out))
    return out, vague


if __name__ == "__main__":
    build()
