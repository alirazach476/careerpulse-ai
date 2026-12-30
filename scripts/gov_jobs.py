"""Turn the government sources into rows for build_pk_jobs.py. Ads that closed more than a year ago are left out."""
import json
import re
from collections import Counter
from datetime import date, datetime

from gov_link import ROOT, link

R = ROOT / "reports/pk_jobs"
CUT = str(date.today().replace(year=date.today().year - 1))
iso = lambda s: str(datetime.strptime(s, "%d %b %Y").date()) if s else ""  # noqa: E731


def fix(t):  # text the portal stored with a wrong character set
    if re.search("â€|Ã|Â", t):
        for a, b in (("â€™", "'"), ("â€˜", "'"), ("â€œ", '"'), ("â€\x9d", '"'), ("â€“", "-"), ("â€”", "-"), ("â€¢", "-"), ("â€", '"'), ("Â", ""), ("Ã©", "é")):
            t = t.replace(a, b)
    return t


# ads a ministry placed for a body under it: the ad title or text names that body
CANNABIS = (10557, 10560, 10562, 10563, 10564, 10565, 10566)  # employer shown only as "Government of Pakistan"; a job site names the authority
FOR_COMPANY = {8717: "Pak Kuwait Investment Company (Private) Limited", 8718: "Pak Libya Holding Company (Private) Limited", 8719: "Pak Brunei Investment Company", 8720: "Pak Oman Investment Company",
               9614: "Pakistan Institute of Education", 9829: "Pakistan Institute of Education", 8523: "Legal Aid and Justice Authority",
               8461: "Private Educational Institutions Regulatory Authority", 1685: "Private Educational Institutions Regulatory Authority",
               **dict.fromkeys(CANNABIS, "Cannabis Control and Regulatory Authority")}


def njp_row(j):  # one National Job Portal ad -> one row; also used by gov_old_jobs.py
    n = FOR_COMPANY.get(int(j["id"])) or link(j["employer"])
    e = [x for x in j["eligibility"].split("\n") if x]
    cities = []
    if "Test Cities" in e and "Qualifications" in e:
        cities = e[e.index("Test Cities") + 1:e.index("Qualifications")]
    elig = "\n".join(e[:25])
    d = [fix(j["description"])]
    if int(j["id"]) in CANNABIS:
        d.append("The portal names the employer only as Government of Pakistan; a job site links the ad to this authority.")
    if elig:
        d.append("Eligibility:\n" + fix(elig))
    d.append("; ".join(x for x in (f"Grade: {j['grade']}" if j["grade"] else "", f"Vacancies: {j['vacancies']}" if j["vacancies"] else "") if x))
    return dict(company=n or j["employer"], job_title=fix(j["title"]), location=(", ".join(cities[:3]) + ", Pakistan") if 0 < len(cities) <= 3 else "Pakistan (city not stated)",
                description="\n".join(x for x in d if x).strip(), job_url=j["url"], posted_at=iso(j["posted"]), source="national_job_portal", employment_type=j["job_type"],
                department=j["employer"], closing_date=iso(j["deadline"]), closed_note="")


def official(recent):
    """Ads read by hand on institutions' own sites (and the Sindh Information Department's portal), split at one year of age; no date at all means shown as active when read."""
    return [j for j in json.loads((R / "official_ads.json").read_text("utf-8")) if ((j["closing_date"] or j["posted_at"] or "9") >= CUT) == recent]


def main():
    out, old, unlinked = official(True), 0, Counter()
    for j in json.loads((R / "njp_raw.json").read_text("utf-8"))["jobs"]:
        if (iso(j["deadline"]) or iso(j["posted"])) < CUT:
            old += 1
            continue
        out.append(njp_row(j))
        unlinked[j["employer"]] += link(j["employer"]) is None
    for j in json.loads((R / "gov_commission_ads.json").read_text("utf-8")):
        n = link(j["employer"], j["level"])
        unlinked[j["employer"]] += n is None
        d = j["description"] + (f"\nGrade: {j['grade']}" if j["grade"] else "")
        out.append(dict(company=n or j["employer"].title(), job_title=j["title"], location=f"{j['location'] + ', ' if j['location'] else ''}{j['level']}, Pakistan", description=d.strip(),
                        job_url=j["url"], posted_at=j["posted"], source=j["source"], employment_type=j["employment_type"], department=j["employer"], closing_date=j["closes"], closed_note=j["closed_note"]))
    for j in json.loads((R / "punjab_raw.json").read_text("utf-8"))["jobs"]:  # Punjab Job Portal: only jobs open on the day it was read
        s = j["side"]
        n = link(j["employer"], "Punjab")
        unlinked[j["employer"]] += n is None
        dist = s.get("District", "")
        d = [j["description"], *(f"{a}: {s[b]}" for a, b in (("Project", "Project"), ("Vacancies", "Total Positions"), ("Pay level", "Level"), ("Monthly salary shown (Rs)", "Monthly Salary"),
                                                               ("Degree area", "Degree Area"), ("Age", "Age"), ("Gender", "Gender")) if s.get(b))]
        d += [f"{k.strip(' :')}: experience {v}" for k, v in s.items() if v.endswith("year(s)")]
        place = "Punjab, Pakistan" if dist == "All Punjab" else "Pakistan" if dist == "All Pakistan" else f"{dist.title()}, Punjab, Pakistan"
        out.append(dict(company=n or j["employer"], job_title=j["title"], location=place, description="\n".join(d), job_url=j["url"], posted_at="", source="punjab_job_portal",
                        employment_type=s.get("Employment Status", ""), department=j["employer"], closing_date=str(datetime.strptime(s["Last Date to Apply"], "%d-%m-%Y").date()), closed_note=""))
    (R / "gov_jobs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
    print(len(out), "government ads,", old, "older than a year left out,", len({x["company"] for x in out}), "institutions; unlinked:", +unlinked)
    print(Counter(x["source"] for x in out))


if __name__ == "__main__":
    main()
