"""PakistanJobsBank newspaper ads -> one row per position (reports/pk_jobs/pjb_jobs.json).

The ad itself is an image on the site, so the text here is only what the site prints beside it. Ads reprinted later are merged (latest kept)."""
import json
import re
from collections import Counter
from datetime import date, timedelta

from gov_link import INST, ROOT, link

R = ROOT / "reports/pk_jobs"
CUT = str(date.today().replace(year=date.today().year - 1))
OLD = str(date.today() - timedelta(days=45))
MON = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
WHEN = re.compile(rf"\s+(?:{MON}(?:\s*/\s*{MON})?\s+20\d\d|20\d\d(?:\s*/\s*20\d\d)?(?:\s+{MON})?)\b.*$")
KIND = re.compile(r"(?i)\s+(?:Jobs?|Careers?|Vacanc(?:y|ies)|Internships?(?: Program(?:me)?)?|Apprenticeships?(?: Training)?(?: Program(?:me)?)?|Paid Internships?.*|(?:Management |Graduate )?Train(?:ee|ing)(?: \w+)? (?:Program(?:me)?|Scheme)s?|"
                  r"(?:FCPS |Postgraduate |Post Graduate |House Job |PG )[\w&/ ]*(?:Training|Residency|Jobs?|Induction)[\w ]*|Walk.?in Interviews?)$")
SKIP = re.compile(r"(?i)scholarship|not printed|fulbright|competitive exam|hunarmand|digital skills|admission|entry test|fellowship|short courses?|free (training )?courses?|training courses?|skills? training|tender|auction|result|roll number|loan scheme|\bdiploma in|nursing program")
SEO = re.compile(r"(?i)^(upcoming|recent|current|fresh|new|latest)\b.*/|\bjobs?\b|advertisement in|last date|how to apply|deadline|/ maximum|/ minimum|eligibility criteria|public sector|apply online|application (form|proc)|^application|"
                 r"closing date|www\.|https?:|vacanc|apprenticeships? .*20\d\d|internships? .*20\d\d|^IPL|^INF|^PID|^SPL|\[(email|phone)")
ANON = re.compile(r"(?i)^(p\.? ?o\.? ?box|multinational|public sector|private (sector|company|limited)|a (leading|reputed|well)|reputed|leading|renowned|(well )?known|government (organization|department)|national organization|"
                  r"(manufacturing|construction|pharma\w*|textile|it|software|trading|security|real estate|engineering|industrial|fmcg|food|chemical|steel|group of) ?(industr\w+|compan\w+|firm|group|mills?|organization)?( in .*)?$)")
PLACE = re.compile(r"^(Islamabad|Rawalpindi|Lahore|Karachi|Peshawar|Quetta|Multan|Faisalabad|Pakistan|Punjab|Sindh|KPK|Balochistan|Gilgit.*|AJK|Azad Kashmir|Hyderabad|Sialkot|Gujranwala)( ?/ ?\w+)*$")
GENERIC = re.compile(r"(?i)^(bank|hospital|hotel|school|ngo|restaurant|teaching|graduate|khanewal|power highway|lahore college|(insurance|asset management|packaging|oil and gas) company|sugar factory|advertising agency|chemical manufacturing industry|"
                     r"(engineering )?consult\w+( engineering)? (firm|company|organization)|assistant engineer|community health inspector|(hr|operations|accounts|sales|security|social media)\b.*(manager|officer|executive|guard|staff|driver|other|operator|administrator|center).*)$")
TOWN = re.compile(r"(?i)\s+(islamabad|rawalpindi|lahore|karachi|peshawar|quetta|multan|faisalabad|sargodha|gwadar|muzaffargarh|gilgit baltistan|ajk|kpk|punjab|sindh|balochistan)$")
ABBR = Counter(r["abbreviation"] for r in INST if len(r["abbreviation"]) > 2)
ABBR = {r["abbreviation"]: r["name"] for r in INST if ABBR[r["abbreviation"]] == 1 and r["abbreviation"] not in ("DHA", "DHQ", "DPS", "FFC")}  # DHA is also Defence Housing Authority
LEVEL = {"Punjab": "Punjab", "Sindh": "Sindh", "KPK": "Khyber Pakhtunkhwa", "Balochistan": "Balochistan", "AJK": "Azad Jammu & Kashmir", "GB": "Gilgit-Baltistan"}
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731


def employer(h):
    h = WHEN.sub("", re.sub(r"\s+Latest$", "", h)).strip()
    if m := re.match(r"Join (Pakistan (?:Army|Navy|Air Force)|PAF|Pak Navy|Pak Army)\b", h):
        return {"PAF": "Pakistan Air Force", "Pak Navy": "Pakistan Navy", "Pak Army": "Pakistan Army"}.get(m[1], m[1])
    m = re.match(r"(.+?)\s+(?:Jobs?|Internships?|Apprenticeships?|Vacancies)\s+(?:in|at|for)\s+(?:the\s+)?(.+)$", h, re.I)
    if m and not PLACE.match(m[2].strip()):
        return KIND.sub("", m[2]).strip()  # "Assistant Manager Jobs in SUPARCO"
    return re.sub(r"\s+(Graduate|Actuarial|National Talent Hunt Program)$", "", KIND.sub("", m[1] if m else h)).strip()  # "Islamabad Club Jobs", "X Jobs in Lahore"


def positions(p):
    """=== unit === heads a group; --- 40 Lecturers --- names a post whose subjects follow as separate lines."""
    head, post, used = "", None, True

    def count(x):
        m = re.match(r"^(\d{1,4})\s+(?=[A-Z])(.+)$", x)
        return (m[2].strip(), str(int(m[1]))) if m else (x.strip(), "")
    for x in [*p, "=== ==="]:
        a, b = re.match(r"^=+\s*(.*?)\s*=+$", x), re.match(r"^-{2,}\s*(.*?)\s*-{2,}$", x)
        if (a or b) and post and not used:
            yield *post, head
        if a:
            head, post = a[1], None
        elif b:
            post, used = count(b[1]), False
        elif post:
            t, v = count(x)
            used = True
            yield f"{post[0]} - {t}", v, head
        else:
            yield *count(x), head


def main(src="pjb_raw.json", dst="pjb_jobs.json", keep=lambda d: d >= CUT):
    raw = json.loads((R / src).read_text("utf-8"))["jobs"]
    best, n, ads = {}, Counter(), 0
    for j in sorted(raw, key=lambda j: j["date"]):
        if not keep(j["date"]):
            n["outside the date range"] += 1
            continue
        if SKIP.search(j["heading"]) and not re.search(r"(?i)\bjobs?\b", j["heading"]) or not j["positions"]:
            n["scholarship, course or no position named"] += 1
            continue
        ads += 1
        places = [re.sub(r"^Jobs (in|at)\s+", "", p).replace("KPK", "Khyber Pakhtunkhwa") for p in j["places"]]
        real = [p for p in places if p != "Pakistan"] or ["Pakistan"]
        if any(re.search(r"Saudi Arabia|Qatar|Thailand|United States|Kuwait|Oman|Bahrain|UAE|Dubai|Emirates", p) for p in real):
            n["job abroad"] += 1
            continue
        loc = "; ".join(p if p == "Pakistan" else p + ", Pakistan" for p in real)
        e = employer(j["heading"])
        e = {"FFC": "Fauji Fertilizer Company"}.get(e, e)
        lv = next((v for k, v in LEVEL.items() if re.search(rf"\b{k}\b", " ".join(j["places"]))), "")
        inst = None
        if ANON.search(e) or GENERIC.search(e):
            e = f"Employer not named in the ad ({e})"
        else:
            inst = ABBR.get(TOWN.sub("", e)) or (link(e, lv) if lv and "Government" in j["industry"] and not re.match("Pakistan|National|Federal", e) else None) or link(e)
        det = "; ".join(k for k in j["keywords"] if not SEO.search(k))
        kinds = [t for t in j["type"] if re.search(r"(?i)intern|apprent|part|train", t)]
        for t, v, head in positions(j["positions"]):
            if re.fullmatch(r"(?i)(others?|etc\.?|.{0,2})", t) or len(t) > 140:
                continue
            if re.search(r"(?i)eligibility|free online course|talent hunt|enrolled|years? of education|above marks", f"{t} {head}"):
                n["entry is a requirement, course or degree programme, not a job"] += 1
                continue
            d = [f"{t}{' - ' + head if head else ''} at {inst or e}.", f"Vacancies: {v}" if v else "", f"Newspaper ad: {j['newspaper']}, {j['date']}.",
                 f"Printed with the ad (covers all its positions): {det}" if det else "", "The full ad, with duties and closing date, is an image at the link."]
            title = f"{t} ({head})" if head and len(head) < 60 else t
            best[norm(inst or e), norm(title), loc] = dict(company=inst or e, job_title=title, location=loc, description="\n".join(x for x in d if x), job_url=j["page_url"], posted_at=j["date"],
                source="pakistanjobsbank", employment_type=", ".join(kinds), department=e if inst and norm(inst) != norm(e) else "", closing_date="",
                closed_note=f"probably (newspaper ad of {j['date']}; closing date is only in the image)" if j["date"] < OLD else "")
            n["positions read"] += 1
    out = list(best.values())
    (R / dst).write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
    print(len(raw), "ads read,", ads, "used ->", len(out), "positions at", len({x["company"] for x in out}), "employers;", dict(n))
    return out


if __name__ == "__main__":
    main()
