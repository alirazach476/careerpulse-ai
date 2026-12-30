"""India jobs from the user's hand-copied city lists (Glassdoor/<city>.txt) + AI text written from the title -> reports/india_jobs/.

Taken from the lists: company, title, place and pay stated by the employer. Glassdoor's ratings and pay estimates are left out."""
import csv
import re
from collections import Counter

from city_lists import DIR, parse, plain
from city_titles import text
from pk_role_texts import describe
from user_list_companies import ROOT, key

OUT = ROOT / "reports/india_jobs"
REGION = {"mumbai": "Mumbai", "chennai": "Chennai", "kolkata": "Kolkata", "bengaluru": "Bengaluru", "gujrat": "Gujarat", "delhi": "Delhi", "lucknow": "Lucknow", "rajastan": "Rajasthan", "jalandhar": "Jalandhar",
          "ludhiana": "Ludhiana", "pune": "Pune", "hyderabad": "Hyderabad", "kochi": "Kochi", "jammu kashmir": "Jammu and Kashmir", "goya": "goya file", "himachel pradesh": "Himachal Pradesh"}
# the site put these jobs abroad under small Indian places with a similar name (Viettel -> "Thi", San Francisco -> "San")
ABROAD = {("jammu kashmir", p) for p in "thi gran roual nan nera lam nothoi changi haji panznor nor dili khach dung sul khamobah satwari".split()} | {
    ("himachel pradesh", "san"), ("himachel pradesh", "tun"), ("gujrat", "valabhipur"), ("kolkata", "bally jagachha")} | {("rajastan", p) for p in "au that sultan rol run nala".split()}
JUNK = re.compile(r"(?i)hacked by|not an active job|^role overview|^required skills|applicant list|^principals:|^join our team$")
PAY = re.compile(r"^(₹.*?) \(Employer provided\)$")
COLS = "data_type company job_title description skills location region_list employment_type pay_in_list posted_at may_be_closed job_url source why_no_real_ad skills_source".split()
# title words | role | usual work | usual skills: only for titles the shared library does not know
MORE = [(re.compile(a, re.I), b, c, d) for a, b, c, d in (ln.split(" | ") for ln in r"""
tel+e? ?-?call|tele ?coun|ar caller|\bfos\b|\btsr | telecaller or phone sales worker | calls or answers customers, explains the offer, notes the result and follows up | Phone Communication; Customer Service; Sales; CRM Data Entry; Local Language and English
\b(?:pgt|tgt|prt)\b|educator|phonics|spoken english|general science|art and craft|school|ict a and as|g\.k|resource person|dancer?\b | teacher or trainer | plans and gives lessons, checks work, follows progress and talks with parents | Lesson Planning; Subject Knowledge; Classroom Management; Student Assessment; Communication
\bdean\b|academia|incubation|orientation cent|placements|accadamic|career guide|counsell?or|osteo coun | education or guidance adviser | guides students or clients, explains choices, keeps records and follows up on each case | Counselling; Communication; Record Keeping; Follow-up; Empathy
cardiolog|neurolog|nephrolog|urolog|pa?ediatric|intensivist|anesthet|general medicine|senior resident|implantolog|endontist|endodon|prosthodont|pedodont|mds in | medical or dental specialist | examines patients, plans and gives treatment within the specialty and keeps clinical records | Patient Care; Clinical Diagnosis; Treatment Planning; Medical Records; Communication
diet[ie][ct]i?[ao]n|nutrition | dietitian or nutritionist | assesses what a person eats, prepares diet plans and checks progress | Diet Planning; Nutrition Assessment; Patient Counselling; Record Keeping
phelbotom|nuclear medicine|drg review|tpa co|wellness healer|medico-tech | health service worker | supports diagnosis, treatment or patient paperwork following clinical and safety rules | Patient Care; Healthcare Procedures; Record Keeping; Attention to Detail; Communication
beautic|nail artist | beauty worker | gives beauty treatments, advises clients and keeps tools and the work area clean | Beauty Treatments; Hygiene; Customer Service; Attention to Detail
steward|commi|garde manger|chocolat|waffle|ice cream|shisha|cafe all|canteen|dish wash|utility boy|runner boy|hospitality|bell boy|house ?keeping|public area|horecamede|\but allrounder|senior captain | hotel, kitchen or restaurant worker | prepares or serves food, looks after guests and keeps the area clean and ready | Food and Beverage Service; Hygiene; Customer Service; Teamwork; Time Management
gardener|car wash|ironing|loading|dil[ei]very|marshal|record keeper|site scanner | support or manual worker | carries out daily practical tasks as instructed and keeps the work area safe and tidy | Practical Work; Reliability; Safety Awareness; Teamwork; Time Management
fitter|winder|miller|machine operat|electrican|granulation|spring machine|cutting master|dst maker|printing impos|tool room|rm store|factory|water solution|sanitary | skilled trade or production worker | sets up and runs machines or does skilled hand work, checks quality and reports faults | Machine Operation; Measuring Tools; Quality Checks; Safety Procedures; Basic Maintenance
\bmst\b|formulation|analytical devel|biostat|statistic|agronom|mr qms|approval test | science, laboratory or statistics professional | runs tests or studies data, records results and reports findings under set standards | Laboratory or Data Skills; Documentation; Quality Standards; Report Writing; Attention to Detail
ddos|dlp|iam|saviynt|27001|critical incident|data privacy|siem | information security specialist | protects systems and data, watches for incidents, manages access and documents controls | Information Security; Access Management; Incident Response; Risk Assessment; Documentation
solidworks|detailer|design head|adv\. eng | design or engineering drawing professional | prepares models and drawings, checks dimensions and updates designs after review | CAD Software; Technical Drawing; Engineering Standards; Attention to Detail
copilot|gen ?ai|a\.i|mlops|ai platform|aiml|playwright|ai/ml|ai&data | AI or software professional | builds, tests and supports software or AI solutions and explains results to users | Python; Machine Learning Basics; Testing; APIs; Problem Solving
integration|kafka|scala|pega|datahub|data ?stage|hcl commerce|install shield|jenkins|monitoring tools|horizon view|techops|digital|microsoft|\bcbs\b|ellucian|high-perform|\bnips\b|platform|levelpath|web de|\bhpc\b|\bgms\b|it (?:anlyt|ambass|business|general|vendor)|solution|\beus\b | IT or software specialist | configures, supports and improves business systems, solves faults and documents changes | IT Support; System Configuration; Troubleshooting; Documentation; Teamwork
advocate | lawyer | studies cases, drafts legal papers and represents or advises clients | Legal Research; Legal Drafting; Case Preparation; Communication
camera|vfx | film or visual effects worker | records or edits images and video to the agreed style and deadline | Camera or Editing Software; Visual Composition; Teamwork; Attention to Detail
\bca\b|bfsi|\btally\b|faas | accounts or finance professional | keeps accounts, checks entries and prepares statements, tax or audit papers | Accounting; Tally; MS Excel; Taxation Basics; Attention to Detail
\brms?\b|rel.*onship m|channel partner|dealer|agency partner|wea?lath|corporate merchant|state head|abm\b|virtual business|sales|jaquar|\bbda\b | sales or client relationship professional | finds and looks after clients, explains products and works to sales targets | Sales; Relationship Management; Negotiation; Product Knowledge; Communication
\bmis\b|data valid|facts, fig|computer job|materials planner|spelling | data or office support worker | enters, checks and organises information and prepares regular reports | MS Excel; Data Entry; Accuracy; Report Preparation
cent(?:er|re) head|operation|transport head|site co|leadership|aftermarket|orientation|canteen in | operations coordinator or manager | plans daily work, guides staff, follows costs and solves problems | Operations Management; Planning; Team Leadership; Problem Solving; Reporting
energy|\bpro\b|moderat|webin | programme or public relations professional | organises activities, prepares material and works with partners and the public | Communication; Coordination; Writing; Event Planning
""".strip().splitlines())]
FIRST = [(re.compile(a, re.I), b, c, d) for a, b, c, d in (  # checked before the shared library, which reads these titles differently
    (r"\brm ?/? ?(?:pm)? store|\bstore ?-?(?:keeper|in-?charge)|pm store", "storekeeper", "receives and checks goods, issues items, keeps stock records and carries out stock counts", "Inventory Management; Stock Records; MS Excel; Attention to Detail; Good Storage Practice"),
    (r"^(?!.*(?:manager|teacher|faculty|trainer)).*\baccountant\b", "accountant", "records transactions, reconciles balances and prepares tax papers and reports", "Accounting; Tally; GST and Taxation Basics; MS Excel; Bank Reconciliation; Attention to Detail"),
    (r"\btender", "tender or bidding executive", "finds suitable tenders, prepares bid documents, tracks deadlines and answers buyers' questions", "Tender Preparation; Documentation; MS Excel; Government e-Procurement Portals; Attention to Detail"))]
GENERAL = "Communication; Teamwork; Time Management; Basic Computer Skills"
# foreign titles in the lists -> plain English, first match wins
EN = [(re.compile(a, re.I), b) for a, b in (ln.split(" | ") for ln in r"""nuôi tôm | Aquaculture (shrimp farming) technician
chi nhánh|giám đốc.*tỉnh|phó giám đốc.*kinh doanh | Sales director or deputy director
phó giám đốc công nghệ|công nghệ thông tin|cntt|an toàn thông tin | Information technology manager
phó giám đốc kỹ thuật|đội kỹ thuật|băng rộng | Technical team manager (telecom)
phát triển phần mềm | Software developer
bo ocs | Telecom billing system engineer
nghiệp vụ thị trường|phân tích nghiệp vụ | Business analyst
pháp chế | Legal and risk manager
nhân sự | HR and administration manager
kế toán | Accountant
thủ kho | Storekeeper
vật tư | Materials and equipment supervisor
vận hành máy | Machine operator
nhân viên thị trường | Market sales representative
thương hiệu | Brand communication executive
kênh | Sales channel executive
\bvas\b|di động | Mobile services executive
đăng ký sản phẩm | Regulatory affairs executive
chăm sóc khách hàng | Customer service manager
sản phẩm | Product manager
bán hàng|kinh doanh | Sales manager
chánh văn phòng | Office manager
nghiệp vụ | Operations executive
ajutor tipograf | Printing assistant
taietor | Cutting machine operator
stivuitorist | Forklift operator
gestionar | Storekeeper
vendedor | Sales representative
promotor | Promoter
conseiller | Medical and technical adviser
juriste | Lawyer
technicien | Methods technician
ingénieur | Engineer
credite | Credit analyst
horecamedewerker | Restaurant service worker""".splitlines())]


def clean(t):
    t = re.sub(r"\S+@\S+\.\w+", "", t)
    return re.sub(r"\s+", " ", re.sub(r"(?:\+?91[- ]?)?\b[6-9]\d{4}[- ]?\d{5}\b", "", t)).strip(" -|,")


def english(t):
    return next((b for a, b in EN if a.search(t)), "")


def write_up(title):
    for rules in (FIRST, () if describe(title)[0] else MORE):
        for rx, role, work, sk in rules:
            if rx.search(title):
                return f"This job title matches the work of {'an' if re.match(r'[aeioAEIO]|IT ', role) else 'a'} {role}. Usually, a person in this role {work}.\nSkills usually asked for: {sk.replace('; ', ', ')}.", sk, "AI-written from the job title"
    if not describe(title)[0]:
        return ("The job title does not say clearly what the work is, so no duties are guessed here. Ask the company for the full description.", GENERAL, "AI-written general work skills (the title does not say enough)")
    d, sk = text(title)
    return d, sk, "AI-written from the job title"


def main():
    new, c, files = {}, Counter(), Counter()
    for f in sorted(DIR.glob("*.txt")):
        name = plain(f.stem).lower()
        if name not in REGION:
            continue
        raw = f.read_text("utf-8-sig")
        got, bad = parse(raw)
        # pay is matched inside the same listing: walk the listings in order
        L = [re.sub(r"\s+", " ", x.replace("\u200b", "")).strip() for x in raw.splitlines()]
        at = 0
        for co, t, p in got:
            at = next(i for i in range(at, len(L) - 1) if L[i] == t and plain(L[i + 1]) == p and (i == 0 or not L[i - 1]))
            m = PAY.match(L[at + 2]) if at + 2 < len(L) else None
            at += 1
            c["listed"] += 1
            files[REGION[name]] += 1
            if JUNK.search(t):
                c["not a job title"] += 1
                continue
            out = (name, p.lower()) in ABROAD
            t = clean(t)
            r = new.setdefault((key(co), re.sub(r"\W+", " ", t.lower()).strip(), out), dict(co=co, t=t, places=[], regions=[], pay=[], out=out))
            for k, v in (("places", p), ("regions", REGION[name]), ("pay", m[1] if m else "")):
                if v and v not in r[k]:
                    r[k].append(v)
        c["unread"] += len(bad)
    india, abroad = [], []
    for r in new.values():
        en = english(r["t"]) if r["out"] else ""
        d, sk, how = write_up(en or r["t"])
        co = "Confidential (employer not named)" if r["co"].lower().startswith("confident") else re.sub(r"^\S+@", "", r["co"]) if "@" in r["co"] and " " not in r["co"] else re.sub(r"[ -]*\b\d{10}\b", "", r["co"])
        places = [p for p in r["places"] if p != "India"]
        row = dict(data_type="real job title, AI-written description", company=co, job_title=r["t"], description="AI-written from the job title, not the employer's text.\n" + (f"Title in English: {en}.\n" if en else "") + d, skills=sk,
                   location="outside India, country not stated" if r["out"] else "; ".join(f"{p}, India" for p in places) or "India", region_list="; ".join(r["regions"]),
                   employment_type="Internship" if re.search(r"(?i)\binterns?\b|internship|internee", r["t"]) else "", pay_in_list="; ".join(r["pay"]), posted_at="", may_be_closed="date not in the list; confirm with the company",
                   job_url="", source="user_city_list", why_no_real_ad="title from your city list; description written by AI from the title", skills_source=how)
        (abroad if r["out"] else india).append(row)
    OUT.mkdir(exist_ok=True)
    for n, rows in (("india_jobs.csv", india), ("listed_under_india_but_abroad.csv", abroad)):
        with (OUT / n).open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, COLS)
            w.writeheader()
            w.writerows(rows)
        print(n, len(rows), "jobs", len({key(r["company"]) for r in rows}), "companies | pay stated", sum(bool(r["pay_in_list"]) for r in rows), "| blank", sum(not r["description"] or not r["skills"] for r in rows), "| title unclear", sum("general" in r["skills_source"] for r in rows))
    print(dict(c), dict(files))


if __name__ == "__main__":
    main()
