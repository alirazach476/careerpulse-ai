"""List of local government offices, colleges and schools, from the lists in data/reference/gov_sources/local.
Names of heads, phone numbers and e-mails in the sources are not copied. AI role profiles for them: local_office_ai_jobs.py."""
import collections
import csv
import difflib
import html
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
L = ROOT / "data/reference/gov_sources/local"
OUT = ROOT / "reports/company_registry/pakistan_local_government_offices.csv"
HED = "https://hed.punjab.gov.pk/colleges"
W = "https://en.wikipedia.org/wiki/"
rows = []


def add(name, kind, prov, district, area, gender, source, url):
    rows.append(dict(name=re.sub(r"\s+", " ", name).strip(" .,"), type=kind, province=prov, district=district, area=area, gender=gender, source=source, source_url=url))


def word(m):
    """Capitalize an all-capitals word, but keep abbreviations such as GGPS, IMCB or KMC."""
    w = m[0]
    if not w.isupper() or len(w) < 3 and w != "NO" or w in ("AIOU", "PAF", "IBA", "POF", "GOR") or not re.search("[AEIOUY]", w):
        return w
    return w if re.fullmatch(r"G[BGMC]?[EMHPCI]{1,2}L?S{1,2}|GES|IM[SCP]{1,2}[BG]?|[IVX]+", w) else w.capitalize()


def nice(s):
    s = re.sub(r"(?i)\bgovt\s*\.?\s*", "Government ", s)
    s = re.sub(r"[A-Za-z']+", word, s)
    s = re.sub(r"\b(For|Of|OF|And|AND|The)\b", lambda m: m[0].lower(), s)
    return re.sub(r"\s*,\s*", ", ", re.sub(r"(?i)\bgraudate\b", "Graduate", s))


# ---- Punjab public colleges: one PDF per division, two column orders
DIST = {"RAHIMYAR KHAN": "Rahim Yar Khan", "RAHIM YAR KHAN": "Rahim Yar Khan", "R.Y.KHAN": "Rahim Yar Khan", "D.G.KHAN": "Dera Ghazi Khan", "DERA GHAZI KHAN": "Dera Ghazi Khan",
        "T.T.SINGH": "Toba Tek Singh", "TOBA TEK SINGH": "Toba Tek Singh", "MANDI BAHAUDDIN": "Mandi Bahauddin", "MANDI BAHUDDIN": "Mandi Bahauddin", "M.B.DIN": "Mandi Bahauddin",
        "JEHLUM": "Jhelum", "NANKANA SAHIB": "Nankana Sahib"}
DIST |= {x.upper(): x for x in "Attock Bahawalnagar Bahawalpur Bhakkar Chakwal Chiniot Faisalabad Gujranwala Gujrat Hafizabad Jhang Jhelum Kasur Khanewal Khushab Lahore Layyah Lodhran Mianwali Multan "
         "Muzaffargarh Narowal Okara Pakpattan Rajanpur Rawalpindi Sahiwal Sargodha Sheikhupura Sialkot Vehari".split()}
DRX = "|".join(re.escape(x).replace(r"\ ", " ?").replace(r"\.", r"\. ?") for x in sorted(DIST, key=len, reverse=True))
DKEY = {re.sub(r"[ .]", "", k): v for k, v in DIST.items()}
for f in sorted(L.glob("*.pdf")):
    if f.name == "sd_affil.pdf":
        continue
    t = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(f), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace").replace("\r", "").replace("\f", "\n")
    first = "College Name Gender" in t
    t = re.sub(r"\s+", " ", re.sub(r"(?m)^(Sr\.?|No|College Name.*)$|\f", " ", t))
    n0 = len(rows)
    rx = (rf"(?i)(\S.*?) (Male|Female|Both) (?:(?:GRADUATE|ASSOCIATE|COMMERE?CE|[A-Z]+) )?(?:{DRX}) ({DRX})(?= |$)" if first
          else rf"(?i)(\S.*?)[ ,]({DRX}) (Male|Female|Both) (?:{DRX})(?: \d[\d.E+]{{6,}})?(?= |$)")
    for m in re.finditer(rx, t):
        name = re.sub(r"^\d{1,3} (?=\D)", "", m[1])
        d, g = (m[3], m[2]) if first else (m[2], m[3])
        add(nice(name), "Government college", "Punjab", DKEY[re.sub(r"[ .]", "", d.upper())], "", g, "Punjab Higher Education Department college lists", HED)
    print(f.name, len(rows) - n0, "of", len(re.findall(r"\b(?:Male|Female|Both)\b", t)))

# ---- Sindh: government colleges affiliated with the University of Sindh (not the whole province)
t = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(L / "sd_affil.pdf"), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace").replace("\r", "").replace("\f", "\n")
t = re.sub(r"(?m)^(0?\d{1,3})\r?\n(?=(?:Federal )?Gov)", r"\1 ", t)
dist, cur, want, sd = "", None, 1, []
for ln in t.splitlines():
    m = re.match(r"^(?:DISTRICT ([A-Z ]+)|([A-Z ]+) DISTRICT)$", ln.strip())
    if m:
        dist, cur = (m[1] or m[2]).title().replace("Kahn", "Khan"), None
        continue
    m = re.match(r"^0?(\d{1,3}) ([A-Z].*)", ln)
    if m and want <= int(m[1]) <= want + 2 and not re.match(r"(Y|N/A)\b", m[2]):
        cur, want = [dist, m[2]], int(m[1]) + 1
        sd.append(cur)
        if re.search(r" (\d{2,3}|N/A) (\d{2,3}|N/A)", m[2]):
            cur[1] = re.split(r" (?:\d{2,3}|N/A) (?:\d{2,3}|N/A)", m[2])[0]
            cur = None
    elif cur and not re.match(r"^(\d|N/A|\()", ln) and len(cur[1]) < 90:
        cur[1] += " " + ln.strip()
    elif cur and re.match(r"^(\d|N/A)", ln):
        cur = None
for d, n in sd:
    n = re.split(r" Also Granted|\. Also", n)[0].replace("Government. ", "Government ")
    if "(Phuleli)" in n:  # the list says it became a university in 2018
        continue
    # the PDF text puts some district headings late, so the district is taken from the college name only
    d = next((x for x in ("Hyderabad", "Matiari", "Tando Muhammad Khan", "Tando Allahyar", "Badin", "Thatta", "Sujawal", "Jamshoro", "Dadu", "Mirpurkhas", "Umerkot") if x.lower() in n.lower()), "")
    if not re.search(r"(?i)law college|elementary|agro|oriental|federal", n):  # the other colleges are in the department's own list below
        continue
    add(nice(n), "Government college", "Sindh", d, "", "", "University of Sindh list of government-affiliated colleges, 2023",
        "https://usindh.edu.pk/resource/upload_pdfs/63_List_Government_Affiliated_Colleges_1753728032_.pdf")
print("Sindh colleges", len(sd))

# ---- Khyber Pakhtunkhwa government schools
seen = set()
for r in csv.DictReader((L / "kp.csv").open(encoding="utf-8-sig", errors="replace")):
    code, lvl = (r["EMIS Code"] or "").strip(), (r["Schol Level"] or "").strip()
    if not code.isdigit() or code in seen or lvl not in ("Primary", "Middle", "High", "Higher Secondary"):
        continue
    seen.add(code)
    add(r["School Name"], f"Government school ({lvl.lower()})", "Khyber Pakhtunkhwa", r["District"].strip().title(), r["Union Council"].strip().title(), r["School Gender"],
        f"KP government schools list, EMIS {code}", "https://opendata.com.pk/dataset/kpk-all-govt-schools")

# ---- school and college lists reduced to name, district, area, level, gender, code
def read(name):
    return list(csv.DictReader((L / name).open(encoding="utf-8")))


def level(s):
    return {"H.Sec.": "higher secondary", "sMosque": "mosque primary", "Secondary": "high", "Elementary": "elementary", "HIGH SECONDARY": "higher secondary"}.get(s, s.lower())


def sex(s):
    s = s.lower()
    return "Both" if re.search("mixed|co-?ed|both", s) else "Female" if re.search("female|girl|women", s) else "Male" if re.search(r"\bmale|boy", s) else ""


def dname(s):
    s = re.sub(r" at .*", "", s).title().replace("Rahimyar", "Rahim Yar").replace("D.G. Khan", "Dera Ghazi Khan").replace("T.T.Singh", "Toba Tek Singh").replace("Baha Ud Din", "Bahauddin")
    return {"K.Saifullah": "Killa Saifullah", "Lesbella": "Lasbela", "Turbat": "Kech", "Nushki": "Noshki", "Mirpur Khas": "Mirpurkhas", "Jafer Abad": "Jaffarabad", "Naseer Abad": "Naseerabad",
            "Qambar Shahdadkot": "Kambar Shahdadkot", "Kambar": "Kambar Shahdadkot", "Naushahro Firoze": "Naushahro Feroze", "Naushero Feroze": "Naushahro Feroze", "Khairpur Mirs": "Khairpur",
            "Shaheed Sikandar Abad": "Surab"}.get(s, s)


for f, prov, src, url in (
        ("punjab_schools_2018.csv", "Punjab", "Punjab school census, October 2018, EMIS {}", "https://opendata.com.pk/dataset/punjab-annual-school-census-report-2017-18"),
        ("sindh_schools.csv", "Sindh", "Sindh school department list (working schools), SEMIS {}", "https://rsusindh.gov.pk/programs/searchSchoolDetails.php"),
        ("balochistan_schools.csv", "Balochistan", "Balochistan school department search (working schools), BEMIS {}", "https://www.emis.gob.pk/views/Reports/Reports/SchoolSearchPublic.aspx")):
    codes = set()
    for r in read(f):
        if r["code"] in codes or not re.search("[A-Za-z]{3}", r["name"]):
            continue
        codes.add(r["code"])
        add(nice(r["name"]), f"Government school ({level(r['level'])})", prov, dname(r["district"]), r["area"].title(), sex(r["gender"]), src.format(r["code"]), url)

for r in read("islamabad_institutions.csv"):
    n = re.sub(r"(?i)\bIBD\b", "Islamabad", r["name"])
    n = re.sub(r"\bIM([CS])([BG]?)(?=\W|$)", lambda m: f"Islamabad Model {'College' if m[1] == 'C' else 'School'}" + {"B": " for Boys", "G": " for Girls", "": ""}[m[2]] + " ", n)
    cls = re.findall(r"\b(?:IX|IV|V?I{0,3}|XI{0,2}|XIV|XVI)\b", n.upper().split("(")[1].split(")")[0]) if "(" in n else []
    top = max([{"V": 5, "VIII": 8, "X": 10, "XII": 12}.get(x, 0) for x in cls] or [0])
    kind = "Government college" if re.search(r"(?i)college|post ?graduate", n) else f"Government school ({ {5: 'primary', 8: 'middle', 10: 'high', 12: 'higher secondary'}.get(top, 'level not stated')})"
    g = "Female" if re.search(r"(?i)girls|women", n) else "Male" if re.search(r"(?i)boys", n) else ""
    add(nice(n), kind, "Islamabad Capital Territory", "Islamabad", r["area"].title(), g, f"Federal Directorate of Education list, no. {r['code']}", "https://fde.gov.pk/our-institutions/")

AJK = "Bagh Bhimber Kotli Mirpur Muzaffarabad Rawalakot".split()
KP = {"AD": "Abbottabad", "BD": "Buner", "BM": "Battagram", "BU": "Bannu", "CA": "Charsadda", "CL": "Chitral", "CU": "Chitral", "DA": "Lower Dir", "DI": "Dera Ismail Khan", "DP": "Upper Dir", "HG": "Hangu",
      "HR": "Haripur", "KD": "Kolai-Palas", "KK": "Karak", "KO": "Kohistan", "KT": "Kohat", "LK": "Lakki Marwat", "MA": "Mansehra", "MD": "Malakand", "MR": "Mardan", "NR": "Nowshera", "PR": "Peshawar", "SH": "Shangla",
      "SU": "Swabi", "SW": "Swat", "TK": "Tank"}
for f, prov, src, url in (
        ("sindh_colleges.csv", "Sindh", "Sindh College Education Department list", "https://college.sindh.gov.pk/government-colleges"),
        ("kp_colleges.csv", "Khyber Pakhtunkhwa", "KP budget book 2026-27, higher education, cost centre {}", "https://www.pakp.gov.pk/wp-content/uploads/2026/06/DFG-Part-D-Higher-Education-Archives-and-Libraries.pdf"),
        ("ajk_colleges.csv", "Azad Jammu & Kashmir", "AJK Higher Education Department lists", "https://hed.ajk.gov.pk/"),
        ("gb_colleges.csv", "Gilgit-Baltistan", "Gilgit-Baltistan colleges directorate list", "https://doecgb.gov.pk/institutions"),
        ("balochistan_colleges.csv", "Balochistan", "Balochistan education department lists (elementary, cadet and residential colleges)", "https://www.emis.gob.pk/website/ElementoryCollages.aspx")):
    for r in read(f):
        n, d = r["name"], dname(r["district"])
        if prov == "Khyber Pakhtunkhwa":
            if not re.search(r"(?i)coll?e|girls degree|GDC|training institute", n) or re.search(r"(?i)librar|directorate|director general", n):
                continue
            d = KP[r["district"]]
            n = re.sub(r"(?i)^principal ", "", re.sub(r"(?i)govtt\.", "Govt.", n))
            n = re.sub(r"(\w{3,}) (da|i|hera)$", r"\1\2", re.sub(r"(?<=[a-z]) i (?=[A-Z])", "i ", n))
            n = n.replace("Saw abi", "Swabi")
            n = re.sub(r"Nowsh$", "Nowshera", re.sub(r"Pesha$", "Peshawar", n))
        elif prov == "Azad Jammu & Kashmir":
            n = re.sub(r"(?i)post graduate ?college", "Postgraduate College", n)
            n = " ".join(w.capitalize() for w in ("Government " + n).split())
            d = next((x for x in AJK if n.endswith(x)), "")
        elif prov == "Gilgit-Baltistan":
            n = n.replace("D/C", "Degree College").replace("I/C", "Inter College").replace("Firls", "Girls")
            d = re.split(r"[, ]+", n)[-1]
        elif prov == "Balochistan":
            n = f"{n}, {r['district'].title()}"
        elif re.search(r"(?i)karachi", d) and "karachi" not in n.lower():
            n += ", Karachi"
        add(nice(n), "Government college", prov, d, "", sex(n), src.format(r["code"]), url)

# ---- district and tehsil administrations
cell = lambda c: re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", "", html.unescape(re.sub(r"(?s)<(style|sup).*?</\1>|<[^>]+>", " ", c)))).strip()  # noqa: E731


def table(tb):
    """Table cells with rowspans filled in."""
    out, hold = [], {}
    for tr in re.findall(r"(?s)<tr.*?</tr>", tb):
        cells, line, i = re.findall(r"(?s)<t[hd]([^>]*)>(.*?)</t[hd]>", tr), [], 0
        while cells or i in hold:
            if i in hold:
                v, n = hold[i]
                hold[i] = (v, n - 1)
                if n <= 1:
                    del hold[i]
            else:
                a, c = cells.pop(0)
                v, n = cell(c), int((re.search(r'rowspan="?(\d+)', a) or [0, 1])[1])
                if n > 1:
                    hold[i] = (v, n - 1)
            line.append(v)
            i += 1
        out.append(line)
    return out


for page, key_, order in (("districts", "District", ["Azad Jammu & Kashmir", "Gilgit-Baltistan", "Balochistan", "Khyber Pakhtunkhwa", "Punjab", "Sindh"]),
                          ("tehsils", "Tehsil", ["Balochistan", "Khyber Pakhtunkhwa", "Punjab", "Sindh", "Azad Jammu & Kashmir", "Gilgit-Baltistan"])):
    tabs = [table(x) for x in re.findall(r"(?s)<table.*?</table>", (L / f"{page}.html").read_text(encoding="utf-8"))]
    tabs = [x for x in tabs if x and any(h == key_ for h in x[0]) and len(x[0]) > 2][:6]
    for prov, tb in zip(order, tabs):
        h = tb[0]
        i = h.index(key_)
        j = next((k for k, x in enumerate(h) if k != i and x.startswith("District")), None)
        got = set()
        for r in tb[1:]:
            if len(r) <= i or not re.match(r"[A-Z]", r[i]) or re.match(r"(?i)total|district$|tehsil$|source|division", r[i]):
                continue
            n = re.sub(r"(?i) (District|Tehsil|Taluka|Tehseel|Tesil)$", "", r[i])
            dd = re.sub(r" District$", "", r[j]) if j is not None and len(r) > j else ""
            if (n, dd) in got:
                continue
            got.add((n, dd))
            if page == "districts":
                add(f"Deputy Commissioner Office {n}", "District administration", prov, n, "", "", "Wikipedia, list of districts of Pakistan", W + "List_of_districts_of_Pakistan")
            else:
                add(f"{'Taluka' if prov == 'Sindh' else 'Tehsil'} administration {n}", "Tehsil or taluka administration", prov, dd, n, "", "Wikipedia, list of tehsils of Pakistan", W + "List_of_tehsils_of_Pakistan")
        print(page, prov, len(got))

# ---- check districts and tehsils against the 2023 census tables (they do not cover AJK and Gilgit-Baltistan)
PBS = "https://www.pbs.gov.pk/"
key = lambda s: re.sub(r"[^a-z]", "", re.sub(r"\(.*?\)|\b(city|town|saddar|sadar|district|tehsil|taluka)\b", "", s.lower()).replace("qilla", "killa"))  # noqa: E731
# list spelling -> census spelling, paired by hand
VARIANT = dict(x.split("=") for x in """kacchi=kachhi kolaipalas=kolaipalaskohistan khanpurkatora=khanpur tonsa=taunsa atharahazari=hazari kallarsyedan=karsayaddan
noorpurthal=noorpur naushera=nowshera kaloorkot=kalurkot shaheedfazilrahu=golarchi shahbandar=shahbunder jamshed=jamshedquarters
muradmemongoth=muradmemon qambar=kambaralikhan tharimirwah=mirwah tandoadamkhan=tandoadam bankad=bankandranolia batairakolai=battaira
centralorakzai=central lowerorakzai=lower upperorakzai=upper daurmaira=daurmera garhikapura=gharikapoora khudukhel=khadokhel
khanderhassanzai=khander lalkilla=lalqila lalqilla=lalqila larjam=larjum miryan=meryan sarwakai=serwekai
buleda=bulaida gandavah=gandawa gishkaur=gishkore paroom=jaheenparome kashatu=kashatoo kardigap=kirdgap
meerhassan=mirhassankhosa sonmiani=sonmianiwinder allai=ai""".split())
for prov, f in (("Punjab", "punjab"), ("Sindh", "sindh"), ("Khyber Pakhtunkhwa", "kp"), ("Balochistan", "balochistan")):
    lines = (L / f"census2023_{f}.txt").read_text(encoding="utf-8").splitlines()
    for kind, pick in (("District administration", r"^(.*) DISTRICT$"), ("Tehsil or taluka administration", r"^(.*?) (SUB-?\s?TEHSIL|SUB-?\s?DIVISION|TEHSIL|TALUKA)$")):
        cz = {}
        for ln in lines:
            m = re.match(pick, ln)
            if m and key(m[1]) and not m[1].startswith("SUB-"):
                cz.setdefault(key(m[1]), (m[1], m[2] if m.re.groups > 1 else "DISTRICT"))
        used = set()
        for r in rows:
            if r["province"] != prov or r["type"] != kind:
                continue
            k = VARIANT.get(key(r["area"] or r["district"]), key(r["area"] or r["district"]))
            hit = k if k in cz else next(iter(difflib.get_close_matches(k, cz, 1, 0.84)), None)
            r["census_2023"] = "yes" if hit else "not found (newer, renamed or spelled differently)"
            used.add(hit)
        left, missed = [k for k in cz if k not in used], [r for r in rows if r["province"] == prov and r["type"] == kind and r["census_2023"].startswith("not found")]
        print("not found:", [r["area"] or r["district"] for r in missed])
        print("census", prov, kind, "listed there but not in our list:", len(left), [cz[k][0] for k in left][:60])
        for k in left:
            n = cz[k][0].title()
            if kind.startswith("District"):
                add(f"Deputy Commissioner Office {n}", kind, prov, n, "", "", "Census 2023, Table 1", PBS)
            else:
                add(f"{cz[k][1].title().replace('Division', 'division').replace('Tehsil', 'tehsil') if 'SUB' in cz[k][1] else cz[k][1].title()} administration {n}", kind, prov, "", n, "", "Census 2023, Table 1", PBS)
            rows[-1]["census_2023"] = "yes"
if not any(r["type"] == "District administration" and "Islamabad" in r["name"] for r in rows):
    add("Deputy Commissioner Office Islamabad", "District administration", "Islamabad Capital Territory", "Islamabad", "", "", "Islamabad Capital Territory Administration", "https://ictadministration.gov.pk/")
for r in rows:
    if r["type"].endswith("administration"):
        r.setdefault("census_2023", "not covered by the census tables")
    else:
        r["census_2023"] = ""

out, seen = [], set()
for r in rows:
    k = (r["name"].lower(), r["district"].lower(), r["area"].lower() if not r["type"].startswith("Government college") else "", r["source"] if re.search(r"EMIS|no\. ", r["source"]) else "")
    if k not in seen:
        seen.add(k)
        out.append(r)
# ---- real ads already held for the same named office
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("govt", "government"))  # noqa: E731
csv.field_size_limit(10**9)
held = collections.Counter(norm(r["company"]) for r in csv.DictReader((ROOT / "reports/pk_jobs/pakistan_jobs_combined.csv").open(encoding="utf-8-sig")) if r["data_type"].startswith("real"))
for r in out:
    r["real_job_rows_held"] = held[norm(r["name"])] if r["type"] in ("District administration", "Government college") else 0
with OUT.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, list(out[0]))
    w.writeheader()
    w.writerows(out)
print(len(rows), "read,", len(out), "written", collections.Counter((r["type"], r["province"]) for r in out))
