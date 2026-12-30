"""Link employers named in official ads to the institution list. link(employer, level) -> institution name or None."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INST = list(csv.DictReader(open(ROOT / "reports/company_registry/pakistan_government_institutions.csv", encoding="utf-8-sig")))
ALIAS = {k: v for k, v in json.loads((ROOT / "data/reference/pk_government_aliases.json").read_text("utf-8")).items() if isinstance(v, str)}
NAMES = {r["name"]: r for r in INST}
key = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"\b(the|limited|ltd|of|and)\b", "", s.lower().replace("&", "and")))  # noqa: E731
BYKEY = {key(n): n for n in NAMES} | {key(a): v for a, v in ALIAS.items() if v in NAMES}
W = {"&": "and", "usher": "ushr", "archeology": "archaeology"}
DROP = set("the of and limited ltd private pvt government pakistan office headquarters hq department ministry islamabad lahore secretariat".split())


def toks(s):
    s = re.sub(r"\([^)]*\)", " ", s.lower())
    return {re.sub(r"(ies|s|y)$", "", W.get(w, w)) for w in re.findall(r"[a-z]+", s)} - DROP


RULES = [  # (level or "", pattern, institution); None = looks like a listed institution but is a different one
    ("", r"^Bank$|^Oil and Gas Company$|^Jinnah Institute of Cardiology|^Sahiwal Institute of Cardiology|^Punjab Higher Education Commission|^Sindh Social Protection Authority|^International Islamic University Schools", None),
    ("", r"^FFC\b|^Cholistan Dev|^DGPR Punjab|^Dera Ismail +Khan$|^Lahore Transport Company|^Ministry of Finance KPK|^Cabinet Secretariat .*Division|^Quaid.e.Azam Academy for Edu|^University of Engineering and Technology$|^Law and Parliamentary Affairs Department$|^NBF Fund|^Sindh Higher Education Department|Elahi.*Cardiology Bahawalpur|^Directorate General of Special Education (Lahore|Punjab)", None),
    ("", r"^Children'?s? Hospital.*Multan", "Children Hospital Multan"), ("", r"^(Sheikh|Shaikh) Zayed (Federal|Hospital|Medical).*Lahore", "Shaikh Zayed Postgraduate Medical Institute, Lahore"), ("", r"Elahi.*Cardiology Wazirabad", "Wazirabad Institute of Cardiology"), ("", r"^Margalla Heavy", "Margalla Heavy Industries"),
    ("", r"^(Water and Sanitation Agency|WASA) (?!Lahore|Faisalabad|Multan|Rawalpindi|Gujranwala|Quetta)", None), ("", r"^Pakistan Mineral Development", "Pakistan Mineral Development Corporation (Private) Limited"),
    ("", r"^Board of Investment", "Board of Investment"), ("", r"Railways Headquarter", "Pakistan Railways"), ("", r"^Sheikh Zayed Post ?Grad", "Shaikh Zayed Postgraduate Medical Institute, Lahore"),
    ("", r"Ministry of Climate Change", "Ministry of Climate Change and Environmental Coordination"), ("", r"^Military Lands", "Directorate of Military Lands and Cantonments"),
    ("", r"^Marine Fisheries", "Marine Fisheries Department, Karachi"), ("", r"^National Archives", "Department of Archives (National Archives of Pakistan)"),
    ("", r"^Federal Go.*Cant", "Federal Government Educational Institutions (Cantonments/Garrisons) Directorate"), ("", r"^Bureau of Air", "Bureau of Air Safety Investigation"),
    ("", r"^Ministry of Defence-", "Ministry of Defence"), ("Balochistan", r"URBAN PLANNING", "Urban Planning and Development Department Balochistan"),
    ("Balochistan", r"^PROSECUTION", "Prosecution Department Balochistan"), ("Punjab", r"PAMRA", "Punjab Agricultural Marketing Regulatory Authority"),
    ("Punjab", r"RING ROAD", "Punjab Ring Road Authority"), ("", r"^Government Shipping Office", "Government Shipping Office, Karachi"),
    ("", r"^District Health Office-DHO Islamabad", "District Health Office, Islamabad"), ("", r"NITB|National IT Board", "National Information Technology Board"),
    ("", r"^PHA Foundation", "Pakistan Housing Authority Foundation"), ("", r"^Quantum Valley", "Quantum Valley Pakistan"), ("", r"^Border Health", "Border Health Services Pakistan"),
    ("", r"^Federal General Hospital", "Federal General Hospital, Islamabad"), ("", r"Transit Trade", "Pakistan Customs"), ("", r"Establishment Division$", "Establishment Division"),
    ("", r"DGRDE", "Directorate General Research and Development Establishment"), ("", r"^Pakistan Hockey", "Pakistan Hockey Federation"), ("", r"^Common Criteria", "Common Criteria Pakistan"),
    ("", r"IHRA", "Islamabad Healthcare Regulatory Authority"), ("", r"Fertilizer Research, Fais", "National Institute of Engineering and Fertilizer Research, Faisalabad"), ("", r"Gwadar Shipyard", "Gwadar Shipyard Project"), ("", r"PRIMACO", "Pakistan Real Estate Investment and Management Company"), ("", r"^National Incubation Center Lah", "National Incubation Center Lahore"),
    ("", r"Prime Minister.*Office", "Prime Minister's Office"), ("", r"Customs|Directorate of Intelligence", "Pakistan Customs"), ("", r"^Federal Board of Revenue", "Federal Board of Revenue"),
    ("", r"NUST", "National University of Sciences & Technology"), ("", r"National ?Grid", "National Grid Company of Pakistan"), ("", r"TB Centre", "Federal Government Tuberculosis Centre, Rawalpindi"),
    ("", r"Wafaqi Mohtasib", "Federal Ombudsman (Wafaqi Mohtasib) Secretariat"), ("", r"Estate Office", "Estate Office"), ("", r"^Petroleum Division", "Petroleum Division"), ("", r"^Power Division", "Power Division"),
    ("", r"Ministry of Federal Education", "Ministry of Federal Education, Professional Training, National Heritage and Culture"), ("", r"EXIM Bank", "Exim Bank of Pakistan Limited"),
    ("", r"Controller General of Accounts", "Controller General of Accounts"), ("", r"NASTP|National Aerospace Science", "National Aerospace Science and Technology Park"),
    ("Punjab", r"Punjab Forest Dep", "Forest, Wildlife and Fisheries Department Punjab"), ("Punjab", r"^The Urban Unit", "Urban Unit (Urban Sector Planning and Management Services Unit)"),
    ("Punjab", r"Directorate General of Archaeology", "Directorate General of Archaeology Punjab"), ("Punjab", r"Directorate General Monitoring", "Directorate General Monitoring and Evaluation Punjab"),
    ("Punjab", r"Socio Economic Registry", "Punjab Socio-Economic Registry"), ("Punjab", r"BOARD OF INTERMEDIATE.*DERA GHAZI", "BISE Dera Ghazi Khan"), ("Punjab", r"BOARD OF INTERMEDIATE.*LAHORE", "BISE Lahore"), ("Punjab", r"BOARD OF INTERMEDIATE.*FAISALABAD", "BISE Faisalabad"),
    ("Punjab", r"DISASTER MANAGEMENT", "Provincial Disaster Management Authority Punjab"), ("Punjab", r"INSPECTION TEAM", "Chief Minister's Inspection Team Punjab"), ("Punjab", r"CHILD PROTECTION", "Child Protection and Welfare Bureau Punjab"),
    ("Punjab", r"BOARD OF REVENUE|\(BOR\)|^REVENUE", "Board of Revenue Punjab"), ("Punjab", r"FOODL? AUTHORITY", "Punjab Food Authority"), ("Punjab", r"PUNJAB POLICE", "Punjab Police"), ("Punjab", r"PRISONS", "Punjab Prisons Department"),
    ("Punjab", r"PUBLIC SERVICE COMM", "Punjab Public Service Commission"), ("Punjab", r"INSPECTORATE OF MINES", "Chief Inspectorate of Mines Punjab"), ("Punjab", r"MINES & MIN", "Mines and Minerals Department Punjab"),
    ("Punjab", r"AUQAF", "Auqaf and Religious Affairs Department Punjab"), ("Punjab", r"LIVESTOCK|L&DD", "Livestock and Dairy Development Department Punjab"), ("Punjab", r"INDUSTRIES", "Industries, Commerce, Investment and Skills Development Department Punjab"),
    ("Punjab", r"RESCUE", "Punjab Emergency Service (Rescue 1122)"), ("Punjab", r"FORESTRY", "Forest, Wildlife and Fisheries Department Punjab"), ("Punjab", r"INFORMATION & CULTURE", "Information and Culture Department Punjab"),
    ("Punjab", r"ENERGY DEP", "Energy Department Punjab"), ("Punjab", r"HIGHER EDUCATION", "Higher Education Department Punjab"), ("Punjab", r"AGRICULTURE DEP", "Agriculture Department Punjab"), ("Punjab", r"ENVIRONMENT PROT", "Environment Protection and Climate Change Department Punjab"),
    ("Punjab", r"TRANSPORT", "Transport Department Punjab"), ("Punjab", r"SOCIAL WELFARE", "Social Welfare and Bait-ul-Maal Department Punjab"), ("Punjab", r"YOUTH", "Youth Affairs and Sports Department Punjab"),
    ("Punjab", r"SPECIALIZED", "Specialized Healthcare and Medical Education Department Punjab"), ("Punjab", r"COMMUNICATION AND WORKS", "Communication and Works Department Punjab"),
    ("Punjab", r"LABOUR", "Labour and Human Resource Department Punjab"), ("Punjab", r"LOCAL GOV", "Local Government and Community Development Department Punjab"),
    ("Khyber Pakhtunkhwa", r"^AGRICULTURE", "Agriculture Department Khyber Pakhtunkhwa"), ("Khyber Pakhtunkhwa", r"^LIVESTOCK", "Livestock, Fisheries and Cooperatives Department Khyber Pakhtunkhwa"),
    ("Khyber Pakhtunkhwa", r"^CULTURE", "Tourism, Archaeology and Museums Department Khyber Pakhtunkhwa"), ("Khyber Pakhtunkhwa", r"^FORESTRY", "Climate Change, Forestry, Environment and Wildlife Department Khyber Pakhtunkhwa"),
    ("Khyber Pakhtunkhwa", r"^EXCISE", "Excise and Taxation Department Khyber Pakhtunkhwa"), ("Khyber Pakhtunkhwa", r"^LAW", "Law Department Khyber Pakhtunkhwa"), ("Khyber Pakhtunkhwa", r"^INFORMATION &", "Information Department Khyber Pakhtunkhwa"),
    ("Khyber Pakhtunkhwa", r"^MINES", "Minerals Development Department Khyber Pakhtunkhwa"), ("Khyber Pakhtunkhwa", r"^ZAKAT", "Zakat and Ushr Department Khyber Pakhtunkhwa"),
    ("Balochistan", r"COMMUNICATION WORKS", "Communication, Works, Physical Planning and Housing Department Balochistan"), ("Balochistan", r"CLIMATE", "Environment and Climate Change Department Balochistan"),
    ("Balochistan", r"Science and Information|General IT", "Science and Information Technology Department Balochistan"),
]


# listed without their city: another university with a similar name must not land here
CITY = {"University of Engineering & Technology": "Peshawar", "University of Science & Technology": "Bannu", "The Women University": "Multan", "Islamia University": "Bahawalpur"}
TOK = {n: toks(n) for n in NAMES}


BLOCKED = [re.compile(p) for lv, p, n in RULES if n is None and not lv]  # names that must never be linked by a looser rule


def link(emp, level=""):
    for lv, p, n in RULES:
        if (not lv or lv == level) and re.search(p, emp, re.I if lv else 0):
            assert n is None or n in NAMES, n
            return n
    base = re.sub(r"\s*\([^)]*\)|\s*-\s*[A-Z-]{2,}$", "", emp).strip()
    for c in (emp, base, f"{base} {level}" if level else base):
        if key(c) in BYKEY:
            return BYKEY[key(c)]
    ab = {a for a in re.findall(r"\b[A-Z][A-Za-z&]*[A-Z]\b", emp) if not emp.isupper()}
    t, best = toks(base + (" " + level if level else "")), (0, None)
    for n, r in NAMES.items():
        if level and r["level"] != level:
            continue
        u = TOK[n]
        if not t or not u:
            continue
        s = len(t & u) / len(t | u) + (0.25 if r["abbreviation"] and r["abbreviation"] in ab else 0)
        if s > best[0]:
            best = (s, n)
    if best[1] in CITY and not re.search(CITY[best[1]], emp):
        return None
    return best[1] if best[0] >= 0.74 else None
