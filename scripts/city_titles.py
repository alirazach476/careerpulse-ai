"""City-list jobs (company, title, city) + AI text written from the title -> data/reference/city_list_titles.csv"""
import csv
import re
from collections import Counter

from city_lists import load
from pk_role_texts import describe, named
from skills_vocab import skills
from user_list_companies import ROOT, key

csv.field_size_limit(10**9)
OUT = ROOT / "data/reference/city_list_titles.csv"
SRC = "user_city_list"
LEFT_OUT = {key("Van Duyn Center for Rehabilitation & Nursing")}  # a US care home, not a Pakistan employer
norm = lambda t: re.sub(r"\W+", " ", t.lower()).strip()  # noqa: E731
LEVEL = ((r"\bintern|internee|trainee|fresh|graduate|apprentice", "This looks like an entry-level post, so training on the job is likely and long experience is usually not expected."),
         (r"\bhead\b|director|chief|president|principal", "The title suggests a leading post, with responsibility for direction, people and results."),
         (r"\bsenior\b|\bsr\b|\blead\b|manager|architect|supervisor", "The title suggests an experienced post, which usually includes guiding others and owning results."),
         (r"\bjunior\b|\bjr\b|assistant|associate", "The title suggests a junior or supporting post, working under more experienced staff."))


def text(title):
    role, work, base = describe(title)
    if not role:
        return "The job title does not say what the work is, so no duties are guessed here. Ask the company for the full description.", ""
    tech = list(dict.fromkeys(named(title) + skills(title)))
    out = [f"This job title matches the work of {'an' if re.match(r'[aeio]|HR|SEO|ERP|IT |ui', role, re.I) else 'a'} {role}. Usually, a person in this role {work}."]
    if tech:
        out.append(f"The title itself names: {', '.join(tech)}.")
    low = title.lower()
    out += [t for p, t in LEVEL if re.search(p, low)][:1]
    out.append(f"Skills usually asked for: {base.replace('; ', ', ')}.")
    sk = {}
    for x in tech + base.split("; "):
        sk.setdefault(x.lower(), x)
    return "\n".join(out), "; ".join(sk.values())


def main():
    rows, _, n = load()
    held = {(key(r["company"]), norm(r["job_title"])) for r in csv.DictReader(open(ROOT / "reports/pk_jobs/pakistan_jobs_combined.csv", encoding="utf-8-sig")) if r["source"] not in (SRC, "ai_role_library")}
    new, c = {}, Counter()
    for co, t, place, _ in rows:
        k = (key(co), norm(t))
        if k[0] in LEFT_OUT:
            c["left out"] += 1
        elif k in held:
            c["already held"] += 1
        else:
            c["kept"] += 1
            new.setdefault(k, (co, t, []))[2].append(place)
    out = []
    for co, t, places in new.values():
        d, sk = text(t)
        cities = [p for p in places if p != "Pakistan"]
        co = "Confidential (employer not named)" if co.lower().startswith("confident") else co
        out.append(dict(company=co, job_title=t, location="; ".join(f"{p}, Pakistan" for p in cities) or "Pakistan", employment_type="Internship" if re.search(r"(?i)\binterns?\b|internship|internee", t) else "",
                        posted_at="", may_be_closed="date not in the list; confirm with the company", job_url="", source=SRC, named_skills="",
                        why_no_real_ad="title from your city list; description written by AI from the title", ai_description=d, ai_skills=sk))
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(n, "listed |", len(rows), "different |", dict(c), "| rows written", len(out), "| companies", len({key(r["company"]) for r in out}), "| no duties", sum(not r["ai_skills"] for r in out))


if __name__ == "__main__":
    main()
