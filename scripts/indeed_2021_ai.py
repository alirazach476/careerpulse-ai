"""Add original, labelled AI texts to the 2021 facts files: a description per job (from title, field, place) and a profile per company (from the counted facts)."""
import csv
import re
from collections import Counter

from global_companies import ROOT
from us_role_texts import BY_FIELD, RULES

OUT = ROOT / "reports/indeed_2021"
LABEL = "AI-written from the job title, field and place; not the employer's own text"
RX = [(re.compile(p, re.I), r, w, s) for p, r, w, s in RULES]
NAMED = {r: (r, w, s) for _, r, w, s in RX}
MONTH = {"01": "January", "02": "February", "03": "March", "04": "April"}
HOW = Counter()


def role(title, field):
    head = re.split(r"\s+[-–|]\s+|[-–(,]\s|\s\(", title)[0]
    for part in ([head] if RX[-1][0].search(head) else [head, title]):  # the job name first; the rest of the line only if the name says nothing
        for rx, r, w, s in RX[:-1]:
            if rx.search(part):
                HOW["title"] += 1
                return r, w, s, "job title"
    if field in BY_FIELD:
        HOW["field"] += 1
        return (*NAMED[BY_FIELD[field]], "field only")
    HOW["general"] += 1
    return (*RX[-1][1:], "field only")


def an(x):
    return ("an " if x[0].lower() in "aeiou" or re.match(r"(HVAC|IT )", x) else "a ") + x


def level(t):
    if re.search(r"(?i)\b(intern|internship|trainee|apprentice|entry.level|junior|jr)\b", t):
        return " The title points to an early-career post, so training and supervision are usual."
    if re.search(r"(?i)\b(director|vice president|vp|chief|head)\b", t):
        return " At this level the job normally also covers strategy, budgets and leading other managers."
    if re.search(r"(?i)\b(manager|supervisor|lead|superintendent|foreman)\b", t):
        return " The title suggests responsibility for people or projects as well as the day-to-day work."
    if re.search(r"(?i)\b(senior|sr|principal|staff)\b", t) and not re.search(r"(?i)staff (nurse|account)", t):
        return " A senior title usually means several years of experience and guiding less experienced colleagues."
    return ""


def main():
    p = OUT / "us_jobs_2021_facts.csv"
    rows = list(csv.DictReader(p.open(encoding="utf-8-sig")))
    rl = {}
    with (OUT / "us_jobs_2021_with_ai.csv").open("w", newline="", encoding="utf-8-sig") as f:
        cols = [c for c in rows[0] if c != "data_type"]
        w = csv.DictWriter(f, ["data_type", *cols, "ai_description", "ai_typical_skills", "ai_based_on", "ai_label"])
        w.writeheader()
        for r in rows:
            nm, work, sk, by = role(r["job_title"], r["category"])
            rl.setdefault(r["company"], Counter())[nm] += 1
            place = ", ".join(x for x in (r["city"], r["state"]) if x)
            where = f" in {place}" if place else ""
            r["ai_description"] = (f"{r['company']} advertised this {r['category'] or 'general'} job{where} in {MONTH[r['posted_at'][5:7]]} {r['posted_at'][:4]}. "
                                   + (f"Going by the title, this is the work of {an(nm)}. Someone in this kind of job usually {work}." if by == "job title" else
                                      f"The title does not say exactly what the work is. As a general guide only, many jobs in this field are for {an(nm)}, who usually {work}.") + level(r['job_title']))
            r["ai_typical_skills"], r["ai_based_on"], r["ai_label"], r["data_type"] = sk, by, LABEL, "historical_2021_facts_plus_ai_text"
            w.writerow(r)
    comp = list(csv.DictReader((OUT / "us_companies_2021.csv").open(encoding="utf-8-sig")))
    with (OUT / "us_companies_2021_with_ai.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, [*comp[0], "ai_profile", "ai_label"])
        w.writeheader()
        for c in comp:
            n, st, fi = int(c["ads_in_2021_file"]), [x for x in c["states"].split("; ") if x], [x for x in c["main_fields"].split("; ") if x]
            top = [x for x, _ in rl[c["company"]].most_common(3)]
            t = f"{c['company']} placed {n} job ad{'s' if n > 1 else ''} in this file between January and April 2021"
            t += f", in {' and '.join(st) if len(st) < 3 else ', '.join(st[:-1]) + ' and ' + st[-1] if len(st) < 8 else 'eight or more states, led by ' + ', '.join(st[:3])}." if st else "."
            t += f" The {'ads were' if n > 1 else 'ad was'} listed under {', '.join(fi)}." if fi else ""
            t += f" It was looking for {'people such as ' if n > 1 else ''}{'; '.join(an(x) for x in top)}."
            sk = [x for x in c["common_skills"].split("; ") if x][:5]
            t += f" Skills named most often: {', '.join(sk)}." if sk else ""
            c["ai_profile"], c["ai_label"] = t, "AI-written summary of the counts in this file; not from the company"
            w.writerow(c)
    print("jobs", len(rows), dict(HOW), "| companies", len(comp))


main()
