"""South African government vacancies -> reports/southafrica_jobs/southafrica_public_jobs.csv

Reads the Public Service Vacancy Circulars fetched by collect_dpsa_circulars.py (non-commercial reference use only; not for the shareable file as full text).
One advertised post is one row, however many openings it has. Contact people, phone numbers, e-mail and application addresses are left out.
"""
import csv
import datetime
import re
import subprocess
from collections import Counter

from skills_vocab import skills
from uk_open_apply import COLS, write_up
from user_list_companies import ROOT, key

D, TODAY = ROOT / "data/reference/southafrica/circulars", datetime.date.today().isoformat()
LABEL = re.compile(r"^(POST\s*\d+/\d+|[A-Z][A-Z ]{3,24}?)\s*:(?:\s+|$)(.*)")
NAMES = {"SALARY": "salary", "STIPEND": "salary", "CENTRE": "centre", "CENTRES": "centre", "CENTER": "centre", "CONTRE": "centre", "DUTIES": "duties", "CLOSING DATE": "closing"}
HEAD = re.compile(r"^\s{4,}([A-Z][A-Z ’'&,()/:.-]{5,}[A-Z)])\s*$")
BODY = re.compile(r"DEPARTMENT|DERPARTMENT|OFFICE OF|TREASURY|AUTHORITY|STATISTICS|PRESIDENCY|CENTRE \(|COMMISSION|DIRECTORATE|SECRETARIAT|SERVICE|LEGISLATURE|INSPECTORATE|SCHOOL OF|ADMINISTRATION|COMMUNICATION|AGENCY|HEALTH|EDUCATION")
MONTHS = {m: n for n, m in enumerate("january february march april may june july august september october november december".split(), 1)}
PRIVATE = [(re.compile(r"[\w.+-]+\s?@\s?[\w-]+(?:\.[\w-]+)+"), "[email removed]"), (re.compile(r"(?<![\d/R])(?:\+27|\(?0\d{2}\)?)[ -]?\d{3}[ -]?\d{4}(?!\d)"), "[phone removed]"),
           (re.compile(r"\b(?:Mr|Ms|Mrs|Dr|Prof|Adv)\.? (?:[A-Z][A-Za-z'’-]*\.? ?){1,3}(?=\W|$)"), "[name removed]")]
SMALL = set("of and the for in to a an at on or with".split())
KEEP = set("ICT HR HRM SCM IT TVET CET SMS MEC HOD CFO CEO GIS ECD HIV AIDS TB ICU EMS NHI PHC SITA GTAC CETC II III IV VI SAPS NGO PR M&E OSD EPWP CCMA UIF NPA ARV GR".split())
PROVINCES = "Eastern Cape|Free State|Gauteng|KwaZulu-Natal|Limpopo|Mpumalanga|Northern Cape|North West|Western Cape"


def nice(t):
    """capitals to ordinary writing: 'DEPUTY DIRECTOR: ICT SUPPORT' -> 'Deputy Director: ICT Support'"""
    out = []
    for n, w in enumerate(re.split(r"(\s+|[-/(),:&])", re.sub(r"\s+", " ", t).strip())):
        out.append(w if w.upper() in KEEP and w.isupper() or re.search(r"\d", w) else w.lower() if n and w.lower() in SMALL else w[:1].upper() + w[1:].lower() if w.isupper() else w)
    return re.sub(r"\b(Grade|Grades|Type|Level) ([a-z])\b", lambda m: m[1] + " " + m[2].upper(), "".join(out)).replace("Kwazulu Natal", "KwaZulu-Natal").replace("Kwazulu", "KwaZulu").strip(" :-,.")


def date(t):
    if m := re.search(r"(\d{1,2})\s+([A-Za-z]+),?\s+(20\d\d)", t):
        if m[2].lower() in MONTHS:
            try:
                return datetime.date(int(m[3]), MONTHS[m[2].lower()], int(m[1])).isoformat()
            except ValueError:
                return ""
    return ""


def job_name(t):
    """(title, reference, number of openings) from the text of the POST field"""
    one = re.sub(r"\s+", " ", t)
    ref = re.search(r"(?i)\bref(?:erence)?\.?\s*(?:no|number|nr)?\s*[.:;]*\s*([A-Z0-9][\w/().\- ]{1,40}?\w)(?= \(|\s{2}| [A-Z][a-z]|$|,| X\d)", one)
    n = re.search(r"(?i)\(?\bx\s?(\d{1,3})\s*(?:permanent |contract )?(?:posts?|positions?|vacanc\w+)\b|\b(\d{1,3})\s*x\s*posts?\b|\((\d{1,3}) posts?\)", one)
    lines, title = t.split("\n"), []
    for x in lines:
        cut = re.split(r"(?i)\bref(?:erence)?\b\.?\s*(?:no|number|nr|:|$)", x)
        first = re.sub(r"\([^)]*$", "", cut[0])
        if title and not re.match(r"[A-Z0-9(&:/,-]{2}", x):  # the capitals have ended
            break
        title.append(first)
        if len(cut) > 1:
            break
    name = re.sub(r"(?i)\(?\bx\s?\d{1,3}\s*(?:permanent |contract )?(?:posts?|positions?|vacanc\w+)?\b\)?|\b\d{1,3}\s*x\s*posts?\b|\(re-?advert\w*\)?|\(\d+ posts?\)|\bre-?advert\w*", " ", " ".join(title))
    return nice(re.sub(r"\(\s*\)|\s+", " ", name))[:180], ref[1].strip() if ref else "", int(next(g for g in n.groups() if g)) if n else None


def private(t):
    for rx, new in PRIVATE:
        t = rx.sub(new, t)
    return t


def para(lines, people=True):
    """wrapped lines joined; a new line only where the text starts a new point"""
    t = re.sub(r"[ \t]+", " ", " ".join(x.strip() for x in lines if x.strip()))
    t = re.sub(r"(?<=[a-z]{2})- (?=[a-z])", "-", t)
    return (private(t) if people else PRIVATE[1][0].sub("", PRIVATE[0][0].sub("", t))).strip()  # hospitals are named after people


def read(path):
    """the posts of one circular"""
    text = subprocess.run(["pdftotext", "-simple", "-enc", "UTF-8", str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    issued = date(re.search(r"DATE ISSUED:?\s*(.{5,40})", text)[1])
    y, n = path.stem.split("-")
    province, dept, closing, field, post, out = "", "", "", None, None, []
    started = fresh = False
    for line in text.replace("\f", "\n").split("\n"):
        if re.match(r"\s*ANNEXURE [A-Z]+\s*$", line):
            started, province, dept, closing, field = True, "", "", "", None
            continue
        if not started or not line.strip() or re.fullmatch(r"\s*\d{1,4}\s*", line):
            continue
        if h := HEAD.match(line):
            h = re.sub(r"\s+", " ", h[1]).strip()
            indent = len(line) - len(line.lstrip())
            if re.match(r"(?:OTHER POSTS?|MANAGEMENT ECHELON|ERRATUM|AMENDMENTS?)\b", h):
                field = None
                continue
            if m := re.match(r"PROVINCIAL ADMINISTRATION\s*:?\s*(.*)", h):
                province, dept, closing, field = nice(m[1]), "", "", None
                continue
            if field is None and fresh and (re.search(r"(?:\bAND|,|&)$", dept) or not BODY.search(h)):  # a heading in two lines
                dept += " " + h
                continue
            if BODY.search(h) and (field in (None, "note", "closing", "applications", "enquiries", "for attention") or re.match(r"DEPARTMENT OF|OFFICE OF", h)) and indent > (4 if re.match(r"DEPARTMENT OF|OFFICE OF", h) else 14) and "POST" not in h and not (field == "post"):
                dept, closing, field, fresh = h, "", None, True
                continue
        fresh = False
        if m := LABEL.match(line):
            name = m[1].strip()
            if name.startswith("POST"):
                post = dict(no=re.sub(r"\s", "", name[4:]), dept=dept, province=province, closing=closing, issued=issued, circular=f"{int(n.rstrip('bcdefgh'))} of {y}", post=[m[2]])
                out.append(post)
                field = "post"
                continue
            field = NAMES.get(name) or ("requirements" if re.fullmatch(r"I?R?E?Q\w+", name) else name.lower())
            if field == "closing":
                if post and post.get("requirements") is None and post.get("salary") is None and post["post"] == [""]:
                    pass
                closing = date(m[2]) or closing
                if post and (post["dept"], post["province"]) == (dept, province) and "duties" in post and "closing_own" not in post:  # a closing date given after the post itself
                    post["closing_own"] = date(m[2])
                continue
            if post and field in ("salary", "centre", "requirements", "duties") and field not in post:
                post[field] = [m[2]]
            else:
                field = field if field in ("note", "applications", "enquiries", "for attention") else "other"
        elif field == "closing" and not closing:
            closing = date(line)
        elif post and field in ("post", "salary", "centre", "requirements", "duties"):
            post[field].append(line)
    return out


def place(p):
    """town and province"""
    t = re.sub(r"\(.*?\)", " ", para(p.get("centre") or [], people=False))
    t = re.sub(r"\s+", " ", re.sub(r"(?i)\s*\bref(?:erence)?\b.*", "", t)).strip(" .,;:")
    prov = next((x for x in PROVINCES.split("|") if re.search(x.replace("-", "[- ]?"), t + " " + p["province"], re.I)), "")
    if len(t) > 110:
        t = t[:110].rsplit(" ", 1)[0]
    return ", ".join(x for x in (t, prov if prov.lower() not in t.lower().replace(" natal", "-natal") else "", "South Africa") if x)


def employer(province, dept):
    """one spelling for each department; the circulars write the same one in several ways"""
    who = nice(re.sub(r"\s*\([A-Z&]{2,9}\)$", "", dept).replace("DERPARTMENT", "DEPARTMENT"))
    for old, new in ((r"\s*&\s*", " and "), (r"^(?:The|National) (?=Department)", ""), (r"^Department(?:: | of, | (?=Sport))", "Department of "), (r"Public, Works", "Public Works"), (r"Department of the (?=Local|Environmental)", "Department of "), (r"Department of Premier", "Department of the Premier"),
                     (r"Co-Operative", "Cooperative"), (r"Provinical", "Provincial"), (r"^Department of (?:Provincial )?Treasury$|^(?:Western Cape|Gauteng) Provincial Treasury$", "Provincial Treasury"), (r"^Western Cape (?=Education)", ""), (r"^Department of (?=Civilian Secretariat)", ""), (r", and ", " and "), (r"^South African Police Service.*", "South African Police Service"), (r"^(Department of Higher Education)$", r"\1 and Training")):
        who = re.sub(old, new, who)
    prov = re.sub(r"\s*,.*|\s+(?:Province|Provincial (?:Government|Treasury|Administration))\b.*", "", province).replace("North-West", "North West").replace("Kwa-Zulu", "KwaZulu").replace("KwaZulu Natal", "KwaZulu-Natal")
    if not prov and (m := re.match(rf"({PROVINCES}) (Department of .*|Provincial Treasury)$", who)):
        prov, who = m[1], m[2]
    if not prov or who == "South African Police Service":
        return who
    who = re.sub(rf": {prov}$", "", who)
    return f"{prov} Provincial Government" + (f": {who}" if who else "")


def build():
    csv.field_size_limit(10**9)
    c, seen, rows = Counter(), {}, []
    for path in sorted(D.glob("20*.pdf"), reverse=True):  # newest first: a post advertised again keeps its latest closing date
        posts = read(path)
        c["posts read"] += len(posts)
        print(path.stem, len(posts), end="; ")
        for p in posts:
            title, ref, n = job_name("\n".join(x.strip() for x in p["post"]))
            who = employer(p["province"], p["dept"])
            if not re.search(r"[A-Za-z]{4}", title) or not who:
                c["left out: no readable title or department"] += 1
                continue
            if re.search(r"\b[A-Z]?[a-z]+[A-Z]{3,}|\b[A-Z]{3,}[a-z]{2,}", title):
                c["left out: lines printed over each other"] += 1
                continue
            centre = place(p)
            k = squash(who), squash(title), squash(ref or centre)
            if k in seen:
                c["advertised again, merged"] += 1
                continue
            seen[k] = 1
            need, do = para(p.get("requirements") or []), para(p.get("duties") or [])
            closing = p.get("closing_own") or p["closing"]
            state = "open" if closing >= TODAY else "closed" if closing or (datetime.date.fromisoformat(TODAY) - datetime.date.fromisoformat(p["issued"])).days > 45 else "not rechecked"
            pay = private(re.sub(r"\s+", " ", " ".join(p.get("salary") or []))).strip()
            text = "\n\n".join(x for x in (f"Requirements: {need}" if need else "", f"Duties: {do}" if do else "") if x)
            facts = f"{'Reference: ' + ref + '. ' if ref else ''}{f'Openings: {n}. ' if n else ''}Source: Public Service Vacancy Circular {p['circular']}, post {p['no']} (Department of Public Service and Administration, South Africa)."
            sk, how = "; ".join(skills(title + "\n" + text)[:15]), ""
            d, ai_sk, ai_how = write_up(title)
            if len([x for x in sk.split(";") if x.strip()]) < 3:
                more = [x for x in re.split(r";\s*", ai_sk) if x and x.lower() not in sk.lower()]
                sk, how = (f"{sk} | {'; '.join(more)}", "ad text; skills after the | are AI-written from the job title") if sk else (ai_sk, ai_how)
            ai = len(text) < 200
            closed = state == "closed"
            c[state] += 1
            c["AI-written description" if ai else "ad text"] += 1
            rows.append(dict(data_type=("real job title, no longer listed (closed), AI-written description" if closed else "real job title, AI-written description") if ai else "real ad, no longer listed (closed)" if closed else "real ad",
                             company=who, job_title=title, description=("AI-written from the job title, not the employer's text.\n" + d if ai else text) + "\n\n" + facts, skills=sk, skills_source=how, location=centre,
                             employment_type="internship" if re.search(r"(?i)\bintern(?:ship)?s?\b|learnership", title) else "fixed term" if re.search(r"(?i)contract", " ".join(p["post"])) else "", pay_in_list=pay[:200], posted_at=p["issued"],
                             may_be_closed={"open": f"open; apply by {closing}", "closed": f"closed; applications ended {closing}" if closing else f"closed; published {p['issued']}, no closing date found", "not rechecked": f"published {p['issued']}, no closing date found"}[state],
                             job_url="https://www.dpsa.gov.za/", source="southafrica_dpsa_circular"))
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    out = ROOT / "reports/southafrica_jobs"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "southafrica_public_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print("\n", len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers", dict(c))
    return rows


def squash(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


if __name__ == "__main__":
    build()
