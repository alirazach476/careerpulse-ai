"""AI-written role profiles for New Zealand, the West Indies and Bangladesh -> reports/<tag>_jobs/<tag>_ai_jobs.csv

They are typical posts at real employers, NOT vacancies: no pay, date, number of posts or link is given, and every row says so.
Each country is filled up to 30,000 rows together with its real ads. No open list of individual vacancies exists for these countries.
Employers: those of the real-ads file, the hand-made lists in data/reference/ai_employers, and Bangladesh's upazila offices
(upazila names: github.com/nuhil/bangladesh-geocode, MIT). All employers take turns, so rows are spread evenly.
An employer known only from its ads gets just the office roles that any employer has: its sector is not guessed.
"""
import csv
import re
import sys
from collections import Counter, defaultdict

from uk_open_apply import COLS
from user_list_companies import ROOT, any_key

csv.field_size_limit(10**9)
SRC, TARGET = ROOT / "data/reference/ai_employers", 30_000
LABEL = "AI-written role profile, not a verified ad"
KIND = {"T": "a technology company", "F": "a bank, insurer or finance organisation", "R": "a retailer", "H": "a health care provider", "V": "a hotel, food or tourism business", "C": "a construction, design or property company", "M": "a manufacturer or food and drink producer",
        "L": "a transport or logistics organisation", "E": "a school, college or university", "P": "an energy, water or mining company", "N": "a non-profit organisation", "S": "a professional or business services firm", "G": "a public body", "A": "a farming, forestry or agriculture organisation",
        "X": "a garment or textile maker", "O": "a telecom or media company", "": "an employer that has advertised real jobs here"}
NOT_EMPLOYERS = re.compile(r"(?i)jobgether|\bhire\b|hiring|talent|recruit|staffing|^\W*\w{1,3}$|[0-9a-f]{8}|jobs?$|limited nz|consulting group|virtual")


def role_library():
    out, kind = defaultdict(list), ""
    for ln in (SRC / "roles.txt").read_text(encoding="utf-8").splitlines():
        if ln.startswith("["):
            kind = "" if ln == "[common]" else ln[1]
        elif ln and not ln.startswith("#"):
            t, d, s = ln.split("|")
            out[kind].append((t, d.split(";"), s))
    return out


def text(title, about, duties):
    return f"AI-written profile of a typical post, not a real vacancy.\nRole: {title} at {about}.\nTypical duties:\n" + "\n".join(f"- {d[0].upper()}{d[1:]}" for d in duties) + "\nThe employer has not advertised this post here; ask the employer about real openings."


def mixed(own, common):
    """two roles of the sector, then one that any employer has, and so on"""
    own, common, out = list(own), list(common), []
    while own or common:
        out += own[:2] + common[:1]
        own, common = own[2:], common[1:]
    return out


def employers(tag):
    """[(name, place, description, [(title, duties, skills)])], real titles already advertised left out"""
    lib, out, ads, seen = role_library(), [], defaultdict(list), set()
    with (ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            ads[any_key(r["company"])].append(r)
    listed = [(n.strip(), place, kind) for kind, place, names in (x.split("|") for x in (SRC / f"{tag}.txt").read_text(encoding="utf-8").splitlines() if x) for n in names.split(";")]
    country = {"newzealand": ", New Zealand"}.get(tag, "")
    for n, place, kind in listed:
        if (k := any_key(n)) not in seen:
            seen.add(k)
            had = {r["job_title"].lower() for r in ads.get(k, [])}
            out.append((n, place + country, f"{n}, {KIND[kind]}", [x for x in mixed(lib[kind], lib[""]) if x[0].lower() not in had]))
    for k, rows in ads.items():
        name = rows[0]["company"]
        if k in seen or NOT_EMPLOYERS.search(name):
            continue
        seen.add(k)
        place = Counter(r["location"].split("; ")[0] for r in rows if "several countries" not in r["location"]).most_common(1)
        had = {r["job_title"].lower() for r in rows}
        out.append((name, place[0][0] if place else rows[0]["location"], f"{name}, {KIND['']}", [x for x in lib[""] if x[0].lower() not in had]))
    return out


def upazila_offices():
    district = {r[0]: r[2] for r in csv.reader((SRC / "bd_districts.csv").open(encoding="utf-8"))}
    offices = []
    for ln in (SRC / "bangladesh_upazila_roles.txt").read_text(encoding="utf-8").splitlines():
        if ln.startswith("["):
            name, about = ln[1:-1].split("|")
            offices.append((name, about, []))
        elif ln and not ln.startswith("#"):
            t, d, s = ln.split("|")
            offices[-1][2].append((t, d.split(";"), s))
    for r in csv.reader((SRC / "bd_upazilas.csv").open(encoding="utf-8")):
        for name, about, roles in offices:
            who = name.format(u=r[2].strip())
            yield f"{who} ({district[r[1]]})", f"{r[2].strip()}, {district[r[1]]}, Bangladesh", f"{who}, {about}", roles


def build(tag):
    with (ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv").open(encoding="utf-8-sig") as f:
        real = sum(1 for _ in csv.DictReader(f))
    who = employers(tag) + (list(upazila_offices()) if tag == "bangladesh" else [])
    want, rows, turn = TARGET - real, [], 0
    while len(rows) < want and any(len(e[3]) > turn for e in who):
        for name, place, about, roles in who:
            if len(roles) > turn and len(rows) < want:
                t, d, s = roles[turn]
                rows.append(dict(data_type=LABEL, company=name, job_title=t, description=text(t, about, d), skills=s, skills_source="AI-written with the role profile", location=place, may_be_closed="not a vacancy", source="ai_country_role_library"))
        turn += 1
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with (ROOT / f"reports/{tag}_jobs/{tag}_ai_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(tag, "real", real, "| AI-written", len(rows), "| employers", len({any_key(r["company"]) for r in rows}), "| most per employer", turn, "| repeats", len(rows) - len({(r["company"], r["job_title"], r["location"]) for r in rows}))
    return rows


if __name__ == "__main__":
    for t in sys.argv[1:] or ("newzealand", "westindies", "bangladesh"):
        build(t)
