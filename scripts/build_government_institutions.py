"""Build the list of Pakistan government institutions, checking each row against its stated source."""
import collections
import csv
import html
import json
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1])  # folder holding rob/rob.txt and gov/* downloads
from gov_missing_bodies import NEW

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/company_registry/pakistan_government_institutions.csv"
LABEL = {
    "rules2026": "Official: Rules of Business 1973 (amended to April 2026)",
    "soe2026": "Official: Finance Division state company report, Jul-Dec 2025",
    "official_sindh": "Official: sindh.gov.pk",
    "official_ajk": "Official: ajk.gov.pk",
    "official_baloch": "Official: balochistan.gov.pk",
    "wikipedia_kp": "Wikipedia: Government of Khyber Pakhtunkhwa (official site did not open)",
    "web": "News reports, 2025-2026",
    "punjab": "Official: punjab.gov.pk",
    "hec": "Official: HEC recognised universities list",
    "ad": "Named as employer in a job ad",
    "general": "General knowledge, not individually checked",
    "searched": "Checked by web search, 2026-12-26",
}


def read(p):
    t = (SRC / p).read_text(encoding="utf-8", errors="replace")
    return html.unescape(re.sub(r"<[^>]+>", " ", t)) if p.endswith("html") else t


STOP = set("of and the for in pakistan limited private government department federal company office sindh punjab "
           "balochistan ajk azad jammu kashmir khyber pakhtunkhwa provincial secretariat islamabad".split())


def toks(s):
    s = re.sub(r"\(.*?\)", " ", s.lower().replace("&", " and "))
    out = [re.sub(r"(ies|y|s|ation|ing)$", "", w)[:7] for w in re.findall(r"[a-z]{3,}", s) if w not in STOP]
    return out


# Printed in the source under another spelling, an abbreviation or a broken line; each read by eye.
READ_BY_EYE = {
    "Ministry of Religious Affairs and Interfaith Harmony", "Gilgit-Baltistan Scouts (Northern Areas Scouts)",
    "Office of the Chief Engineering Adviser and Chairman Federal Flood Commission",
    "Pakistan Electronic Media Regulatory Authority", "Pakistan Nursing and Midwifery Council",
    "National Council for Homoeopathy", "Lok Virsa (National Institute of Folk and Traditional Heritage)",
    "Federal Government Polyclinic (Services Hospital), Islamabad",
    "Central Power Generation Company Limited (GENCO-II), Guddu", "Directorate General of Public Relations AJK",
    "Archaeology Department AJK", "AJK Small Industries Corporation", "AJK Public Procurement Regulatory Authority",
    "Sindh Public Procurement Regulatory Authority", "Balochistan Technical Education and Vocational Training Authority",
    "Balochistan Public Procurement Regulatory Authority", "Balochistan Public Private Partnership Authority",
    "Anti-Corruption Establishment Balochistan", "Balochistan Public Service Commission",
}
# Projects, web pages and journals that punjab.gov.pk lists beside real institutions.
NOT_BODIES = {"Bureau of Statistics - Price Survey", "Boutique Resorts Punjab", "Business Facilitation Centre",
              "National Expansion Plan of NICs", "Punjab Judicial Academy Law Journal", "e-Rozgaar", "eBiz",
              "Regional Plan9", "WEB 3.0", "Prevention and Control of Non-Communicable Diseases, Punjab",
              "Punjab Resource Improvement and Digital Effectiveness (PRIDE)", "Dengue Expert Advisory Group (DEAG)",
              "Pakistan Expo Centers", "China Pakistan Economic Corridor, Agriculture Department"}
PUNJAB_SAME = {
    "Bureau of Statistics": "Punjab Bureau of Statistics", "Archives and Libraries Wing": "Punjab Archives",
    "Child Protection & Welfare Bureau": "Child Protection and Welfare Bureau Punjab",
    "CPE Institute of Cardiology Multan": "Chaudhry Pervaiz Elahi Institute of Cardiology, Multan",
    "Communication & Works Department": "Communication and Works Department Punjab",
    "Forestry & Wildlife Department": "Forest, Wildlife and Fisheries Department Punjab",
    "Youth Affairs and Sports Department": "Youth Affairs and Sports Department Punjab",
    "Traffic Police Punjab": "Punjab Traffic Police", "Office Of The Ombudsperson Punjab": "Ombudsperson Punjab (Harassment of Women)",
    "Department of Tourist Services (DTS)": "Department of Tourist Services Punjab",
    "Chief Inspectorate of Mines": "Chief Inspectorate of Mines Punjab",
    "Directorate General Monitoring & Evaluation": "Directorate General Monitoring and Evaluation Punjab",
    "Chief Minister's Inspection Team": "Chief Minister's Inspection Team Punjab",
    "Chief Minister's Special Monitoring Unit": "Chief Minister's Special Monitoring Unit Punjab",
}
BAD_CITY = {"Karachi Metropolitan University, Karachi", "University of Sindh",
            "Mehran University of Engineering & Technology"}  # city in the HEC list contradicts the name or seat


def in_text(name, words):
    """All distinctive words of the name must occur close together in the source."""
    want = set(toks(name))
    if not want:
        return True
    pos = collections.defaultdict(list)
    for i, w in enumerate(words):
        if w in want:
            pos[w].append(i)
    if len(pos) < len(want):
        return False
    rare = min(pos, key=lambda w: len(pos[w]))
    return any(all(any(abs(i - j) <= 14 for j in pos[w]) for w in want) for i in pos[rare])


key = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"\b(the|limited|ltd|of|and)\b", "", s.lower().replace("&", "and")))

text = {"rules2026": toks(read("rob/rob.txt")), "soe2026": toks(read("gov/soe26.txt")),
        "official_sindh": toks(read("gov/sd2.html")), "official_ajk": toks(read("gov/ajk.html")),
        "official_baloch": toks(read("gov/bl.html"))}
rows, seen, demoted = [], {}, []


def add(cat, level, basis, name, abbr="", parent="", note="", city=""):
    k = key(name)
    if k in seen:
        return
    r = dict(name=name, abbreviation=abbr, category=cat, level=level, parent_body=parent, city=city,
             status_note=note, basis=LABEL[basis])
    seen[k] = r
    rows.append(r)


cat = level = basis = None
for line in (ROOT / "data/reference/pk_government_curated.txt").read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    if line.startswith("@"):
        cat, level, basis = [x.strip() for x in line[1:].split("|")]
        continue
    name, abbr, parent, note = [x.strip() for x in (line.split(";", 3) + ["", "", ""])[:4]]
    b = basis
    if b in text and name not in READ_BY_EYE and not in_text(name, text[b]):
        demoted.append((b, name))
        b = "general"
    add(cat, level, b, name, abbr, parent, note)

t = (SRC / "gov/pj.html").read_text(encoding="utf-8", errors="replace")
pj = list(dict.fromkeys(html.unescape(x).strip() for x in re.findall(r'gd-title">(.*?)<', t)))
for n in pj:
    if n in NOT_BODIES:
        continue
    n = PUNJAB_SAME.get(n, n)
    k = key(n)
    hit = seen.get(k) or seen.get(key(n + " Punjab")) or seen.get(key(n + ", Lahore"))
    if hit:
        hit["basis"] = LABEL["punjab"]
    else:
        c = ("Public college" if "College" in n and "Police" not in n else
             "Police, security and intelligence" if "Police" in n else
             "Hospital or health institute" if "Hospital" in n else
             "City, development or local authority" if re.search("Waste|Parking", n) else
             "Provincial authority, board or company")
        add(c, "Punjab", "punjab", n)
prov = {"Azad Jammu & Kashmir": "Azad Jammu & Kashmir", "Gilgit Baltistan": "Gilgit-Baltistan",
        "Islamabad Capital Territory": "Islamabad"}
for n, chart, city, _d, sector, p in json.loads((ROOT / "data/reference/hec_universities.json").read_text()):
    if sector == "Public":
        add("Public university or degree institute", prov.get(p, p), "hec", n, "", chart, "", "" if n in BAD_CITY else city)

for cat, level, name, abbr in [
    ("Authority, board or autonomous body", "Federal", "National Telecommunication and Information Security Board", "NTISB"),
    ("Regulator", "Federal", "National Tariff Commission", "NTC"), ("Education, training and culture body", "Federal", "Pakistan Marine Academy", "PMA"),
    ("Education, training and culture body", "Federal", "Information Service Academy", "ISA"), ("Authority, board or autonomous body", "Federal", "Government Shipping Office, Karachi", ""),
    ("Authority, board or autonomous body", "Federal", "Mercantile Marine Department", "MMD"), ("Hospital or health institute", "Federal", "District Health Office, Islamabad", "DHO"),
    ("Authority, board or autonomous body", "Federal", "Islamabad Club", ""), ("Education, training and culture body", "Punjab", "Cadet College Hasanabdal", ""),
    ("Provincial authority, board or company", "Balochistan", "Quetta Safe City Project", ""), ("Provincial government department", "Balochistan", "Prosecution Department Balochistan", ""),
    ("Provincial government department", "Balochistan", "Urban Planning and Development Department Balochistan", ""),
    ("Provincial authority, board or company", "Punjab", "Punjab Agricultural Marketing Regulatory Authority", "PAMRA"), ("Provincial authority, board or company", "Punjab", "Punjab Ring Road Authority", ""),
    ("Armed forces and defence body", "Federal", "Quantum Valley Pakistan", ""), ("Hospital or health institute", "Federal", "Border Health Services Pakistan", "BHSP"),
    ("Armed forces and defence body", "Federal", "Gwadar Shipyard Project", ""), ("State-owned company", "Federal", "Pakistan Real Estate Investment and Management Company", "PRIMACO"),
    ("Authority, board or autonomous body", "Federal", "National Incubation Center Lahore", "NICL"),
    ("Armed forces and defence body", "Federal", "Directorate General Research and Development Establishment", "DGRDE"), ("Authority, board or autonomous body", "Federal", "Pakistan Hockey Federation", "PHF"),
    ("Authority, board or autonomous body", "Federal", "Common Criteria Pakistan", ""), ("Regulator", "Federal", "Islamabad Healthcare Regulatory Authority", "IHRA"),
    ("Research body", "Federal", "National Institute of Engineering and Fertilizer Research, Faisalabad", ""),
    *(("Provincial authority, board or company", "Punjab", n, a) for n, a in (
        ("Punjab Public Private Partnership Authority", "PPPA"), ("Punjab Government Servants Benevolent Fund", "PGSBF"), ("Directorate General of Archaeology Punjab", ""),
        ("Directorate General Monitoring and Evaluation Punjab", "DGM&E"), ("Punjab Socio-Economic Registry", "PSER"), ("Punjab Municipal Development Fund Company", "PMDFC"),
        ("Punjab Cattle Market Management and Development Company", ""), ("Punjab Counter Narcotics Force", "CNF")))]:
    add(cat, level, "ad", name, abbr)
for cat, level, name, abbr, _p in NEW:  # employers in newspaper ads that no list used here names
    add(cat, level, "ad", name, abbr)

# ---- link the job data already held
ALIAS = json.loads((ROOT / "data/reference/pk_government_aliases.json").read_text(encoding="utf-8")) \
    if (ROOT / "data/reference/pk_government_aliases.json").exists() else {}
jobs, last_ad = collections.defaultdict(collections.Counter), {}
for r in csv.DictReader((ROOT / "reports/pk_jobs/pakistan_jobs_combined.csv").open(encoding="utf-8-sig")):
    n = r["government_institution"] or r["company"]
    if r["data_type"].startswith("real") and r["source"] != "user_city_list" and (r["posted_at"] or "")[:10] >= last_ad.get(n, ("",))[0]:
        last_ad[n] = ((r["posted_at"] or "")[:10], r["job_url"], r["company"])
    jobs[n]["old" if "older" in r["data_type"] else "real" if r["data_type"].startswith("real") else "ai"] += 1
linked = set()
for r in rows:
    r["real_job_titles_held"] = r["older_closed_real_jobs_held"] = r["ai_role_texts_held"] = 0
for comp, c in jobs.items():
    a = ALIAS.get(comp)
    if a and isinstance(a, list):  # employer not in the list yet: [category, level]
        add(a[0], a[1], "ad", a[2] if len(a) > 2 else comp)
        rows[-1].setdefault("real_job_titles_held", 0), rows[-1].setdefault("older_closed_real_jobs_held", 0), rows[-1].setdefault("ai_role_texts_held", 0)
        r = seen[key(a[2] if len(a) > 2 else comp)]
    else:
        r = seen.get(key(a or comp))
        if a and not r:
            print("ALIAS TARGET MISSING", comp, "->", a)
    if r:
        r["real_job_titles_held"] += c["real"]
        r["older_closed_real_jobs_held"] += c["old"]
        r["ai_role_texts_held"] += c["ai"]
        linked.add(comp)
# ---- names from general knowledge: proven by a real ad that names the body or its branch, else by a page found in a web search
CHECKS = json.loads((ROOT / "data/reference/pk_government_checks.json").read_text(encoding="utf-8"))
for r in rows:
    day, url, _ = last_ad.get(r["name"], ("", "", ""))
    r["last_real_ad"], r["evidence_url"] = day, ""
    if r["basis"] == LABEL["general"]:
        if r["name"] in CHECKS:
            link_, note = CHECKS[r["name"]]
            r["status_note"] = note or r["status_note"]
            if link_:
                r["basis"], r["evidence_url"] = LABEL["searched"], link_
        elif r["name"] in last_ad:
            r["basis"], r["evidence_url"] = LABEL["ad"], url
    if r["name"] in CHECKS["_status"]:
        r["evidence_url"], r["status_note"] = CHECKS["_status"][r["name"]]
with OUT.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "institutions;", "linked employers", len(linked))
for k in ("category", "level", "basis"):
    print(k, dict(collections.Counter(r[k] for r in rows)))
print("with real titles", sum(r["real_job_titles_held"] > 0 for r in rows), sum(r["real_job_titles_held"] for r in rows))
print("only older closed real jobs", sum(r["older_closed_real_jobs_held"] > 0 for r in rows), sum(r["older_closed_real_jobs_held"] for r in rows))
print("NOT FOUND IN SOURCE:", demoted)
GOVT = re.compile(r"ministry|department|authority|commission|directorate|police|court|bise|government", re.I)
print("GOVERNMENT-LIKE EMPLOYERS NOT LINKED:", sorted(c for c in jobs if c not in linked and GOVT.search(c)))
md = ["# Pakistan government institutions", "",
      f"{len(rows)} bodies. An asterisk marks a name from general knowledge that was not checked individually. "
      "The CSV beside this file gives the basis for every row.", ""]
for c in dict.fromkeys(r["category"] for r in rows):
    md += [f"## {c}", ""]
    for lv in dict.fromkeys(r["level"] for r in rows if r["category"] == c):
        md += [f"**{lv}**", ""]
        for r in rows:
            if r["category"] == c and r["level"] == lv:
                md.append(f"- {r['name']}" + (f" ({r['abbreviation']})" if r["abbreviation"] else "")
                          + ("\\*" if r["basis"] == LABEL["general"] else "")
                          + (f": {r['status_note']}" if r["status_note"] else ""))
        md.append("")
OUT.with_suffix(".md").write_text("\n".join(md), encoding="utf-8")
