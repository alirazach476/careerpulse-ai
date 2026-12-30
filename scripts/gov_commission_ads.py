"""Parse saved official pages: KP and Balochistan service commission ads, Punjab commission post list, Balochistan job portal."""
import html
import json
import re
from datetime import date, datetime
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "reports/pk_jobs"
S = R / "gov_sources"
CUT = str(date.today().replace(year=date.today().year - 1))
out = []


def lines(x):
    x = re.sub(r"(?s)<(script|style).*?</\1>|<!--.*?-->", "", x)
    x = re.sub(r"(?i)<(br|/p|/li|/h\d|/tr|/div|/span|/td)[^>]*>", "\n", x)
    return [s for s in (re.sub(r"\s+", " ", ln).strip() for ln in html.unescape(re.sub(r"<[^>]+>", " ", x)).split("\n")) if s]


def cap(t):
    t = re.sub(r"\s+", " ", t).strip(" .,")
    t = " ".join(w if re.fullmatch(r"\(?(BPS|BS|B)-\d+\)?|II|III|IV|IT", w) else w.capitalize() if w[:1] != "(" else "(" + w[1:].capitalize() for w in t.split()) if t.isupper() else t
    return re.sub(r"\b(Of|And|In|The|For)\b", lambda m: m[0].lower(), t)


def put(employer, title, desc, url, posted, closes, source, level, grade="", etype="", loc="", note=""):
    if (closes or posted or "9999") >= CUT:
        out.append(dict(employer=employer, title=cap(title), description=desc.strip(), url=url, posted=posted, closes=closes, source=source,
                        level=level, grade=grade, employment_type=etype, location=loc, closed_note=note))


squash = lambda t: re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()  # noqa: E731

for f in sorted(S.glob("kp_*.txt")):
    t = f.read_text("utf-8", errors="replace").replace("\f", "\n")
    t = re.sub(r"(?m)^Sys :.*$", "", t)
    d = re.search(r"Dated : (\d\d)/(\d\d)/(\d{4})", t)
    c = re.search(r"\bby\s+(\d\d)\.(\d\d)\.(\d{4})", t)
    posted = f"{d[3]}-{d[2]}-{d[1]}" if d else ""
    closes = f"{c[3]}-{c[2]}-{c[1]}" if c else ""
    dept, cur = "", None
    items = []
    buf = t.split("\n")
    for i, ln in enumerate(buf):
        if re.fullmatch(r"\s*[A-Z][A-Z ,&/]*", ln) and re.search(r"DEPARTMENT\s*$", ln):
            name = ln.strip()
            prev = next((p.strip() for p in reversed(buf[max(0, i - 3):i]) if p.strip()), "")
            if (len(name.split()) <= 2) and re.fullmatch(r"[A-Z ,&/]+", prev) and "DEPARTMENT" not in prev:
                name = prev + " " + name
            dept = re.sub(r"\s+", " ", name)
            continue
        m = re.match(r"\s*(\d+)\s+[A-Z ]+\((\d+)\)\s*(?:\(LEFTOVER\)\s*)?POST\(S\) OF (.*)", ln)
        if m:
            cur = dict(n=m[2], title=m[3], dept=dept, body=[], open=True)
            items.append(cur)
        elif cur:
            if cur["open"] and not re.match(r"\s*(QUALIFICATION|AGE)", ln):
                cur["title"] += " " + ln.strip()
            else:
                cur["open"] = False
                cur["body"].append(ln)
    for k, x in enumerate(items):
        g = re.search(r"BPS-\d+", x["title"])
        ti = re.sub(r"\s*\(BPS-\d+\)", "", x["title"])
        body = re.split(r"\n\s*(?:ALLOCATION|A\. |GENERAL CONDITIONS|IMPORTANT)", "\n".join(x["body"]))[0]
        n = re.search(r"No_(\d+)_(\d{4})", f.name)
        fn = f.stem[3:]
        put(x["dept"] or "Khyber Pakhtunkhwa Public Service Commission", ti, squash(f"Posts: {x['n']}\n{body}"),
            f"https://www.kppsc.gov.pk/public/assets/adarchive/files/{fn}.pdf#post{k + 1}", posted, closes, "kppsc_advertisement", "Khyber Pakhtunkhwa", g[0] if g else "")

t = (S / "bp.txt").read_text("utf-8", errors="replace").replace("\f", "\n")
c = re.search(r"(?i)(?:last|closing) date[^\n]{0,120}?(\d{1,2})(?:st|nd|rd|th)?[ -]*(December|January|February)[ ,-]*(\d{4})", t)
closes = str(datetime.strptime(f"{c[1]} {c[2]} {c[3]}", "%d %B %Y").date()) if c else ""
dept, items, cur, last = "", [], None, ""
for ln in t.split("\n"):
    if re.fullmatch(r"\s*[A-Z][A-Z ,&/]*DEPARTMENT\.?\s*", ln) or re.fullmatch(r"\s+DEPARTMENT\s*", ln):
        dept = re.sub(r"\s+", " ", (last if ln.strip() == "DEPARTMENT" else "") + " " + ln).strip()
        continue
    m = re.match(r"\s*(\d\d)\.\s+\S.*?\((\d+)\)\s*[Pp]osts? of (.*)", ln)
    if m:
        cur = dict(n=m[2], title=m[3], dept=dept, body=[], open="(B-" not in m[3])
        items.append(cur)
    elif cur:
        if cur["open"] and ln.strip():
            cur["title"] += " " + ln.strip()
            cur["open"] = "(B-" not in ln
        else:
            cur["body"].append(ln)
    if ln.strip():
        last = ln
for k, x in enumerate(items):
    b = squash("\n".join(x["body"]))
    q = re.search(r"(?i)\bQualification.*", b, re.S)
    b = re.split(r"(?m)^\s*(?:Syllabus|Mode of Test|S\. ?No)", q[0] if q else b)[0]
    b = re.sub(r"plus 43 years general age relaxation.*?abovementioned age relaxation\.?", " (age relaxation applies under Balochistan government rules)", b, flags=re.S)
    b = re.sub(r"Page\s*\d\|\d", "", b)
    g = re.search(r"\(B-(\d+)\)", x["title"])
    put(x["dept"], re.sub(r"\s*\(B-\d+\)", "", x["title"]), squash(f"Posts: {x['n']}\n{b}"), f"https://bpsc.gob.pk/uploads/Jobs/1796814893.pdf#post{k + 1}",
        "2026-12-08", closes, "bpsc_advertisement", "Balochistan", f"BPS-{g[1]}" if g else "")

for r in re.findall(r"<tr.*?</tr>", (S / "ppsc_job_description_list.html").read_text("utf-8", errors="replace"), re.S):
    c = [" ".join(lines(x)) for x in re.findall(r"<td.*?>(.*?)</td>", r, re.S)]
    if len(c) >= 4 and re.fullmatch(r"\d\d-\d\d-\d{4}", c[3]):
        d, m, y = c[3].split("-")
        posted = f"{y}-{m}-{d}"
        old = (date.today() - date(int(y), int(m), int(d))).days > 30
        put(c[2], c[1], "", f"https://www.ppsc.gop.pk/JobDescription.aspx#{c[0]}", posted, "", "ppsc_post_list", "Punjab",
            note="probably (listed over 30 days ago; closing date not shown)" if old else "")

for f in (S / "balochistan_portal").glob("*.html"):
    L = lines(f.read_text("utf-8"))
    v = lambda k: next((L[i + 1] for i, x in enumerate(L[:-1]) if x == k and not L[i + 1].endswith(":")), "")  # noqa: E731
    i = next((i for i, x in enumerate(L) if x in ("Job Expired", "Apply", "Apply Now") and i > 10), None)
    if i is None or "Job Requirements" not in L or not v("Last Date :"):
        continue
    j = L.index("Job Requirements")
    end = next(k for k, x in enumerate(L) if "Developed By" in x)
    req = "\n".join(re.sub(r"\*+", "", x).strip() for x in L[j + 1:end])
    places = sorted({L[k + 2] for k in range(i, j - 2) if L[k] == "District/City" and L[k + 1] not in ("Positions", "Merit") and L[k + 2] != "Merit" and L[k + 3:k + 4] and L[k + 3].isdigit()})
    desc = f"Posts: {v('Total Positions :')}\nExperience required: {v('Experience required (in years) :') or 'not stated'} years\nRequirements:\n{req}"
    put(L[i + 2], L[i + 1], desc, f"https://jobportal.sit.gob.pk/public/job_details/{f.stem}", "", str(datetime.strptime(v("Last Date :"), "%b %d, %Y").date()),
        "balochistan_job_portal", "Balochistan", v("Grade :"), v("Type :"), ", ".join(places))

(R / "gov_commission_ads.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
if __name__ == "__main__":
    from collections import Counter
    print(Counter(x["source"] for x in out))
    for s in dict.fromkeys(x["source"] for x in out):
        g = [x for x in out if x["source"] == s]
        print("\n##", s, sorted({x["employer"] for x in g})[:70])
        for x in g[:2] + g[-2:]:
            print({k: (v[:260] if isinstance(v, str) else v) for k, v in x.items()})
