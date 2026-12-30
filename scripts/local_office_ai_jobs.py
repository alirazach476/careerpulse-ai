"""AI-written role profiles for the local offices, colleges and schools in pakistan_local_government_offices.csv.

They are typical posts, not vacancies: no salary, number of posts, date or real opening is claimed.
They go to their own files with the same columns as pakistan_jobs_combined.csv, so the main job totals stay unchanged.
"""
import collections
import csv
import sys
from pathlib import Path

from gov_ai_profiles import ROLES as DUTIES
from gov_role_library import ROLES as LIB

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "reports/company_registry/pakistan_local_government_offices.csv"
OUT = ROOT / "reports/pk_jobs"
COLS = ("data_type company job_title description skills location employment_type department posted_at may_be_closed job_url source chatgpt_label why_no_real_ad government_institution skills_source").split()
LABEL = "AI-written role profile, not a verified ad"

# title | duties, separated by ";" | what such posts usually ask for | skills
SCHOOL = {k: (d.split("; "), q, s) for k, d, q, s in (ln.split("|") for ln in """Primary School Teacher|teaches reading, writing, numbers and general knowledge to young children; prepares simple activities and teaching aids; checks homework and keeps attendance; talks with parents about progress and absence|a degree and, in many cases, a teaching qualification such as B.Ed or ADE|Early Grade Teaching; Lesson Planning; Classroom Management; Child Safety; Urdu and Local Language; Communication
Elementary School Teacher|teaches classes 1 to 8 in the subjects assigned; prepares lessons from the approved textbooks; sets and marks class tests; helps with school records and enrolment drives|a degree in arts or science and a teaching qualification such as B.Ed|Lesson Planning; Subject Knowledge; Classroom Management; Student Assessment; Record Keeping; Communication
Secondary School Teacher (Science)|teaches physics, chemistry or biology to classes 9 and 10; runs practical work safely in the lab; prepares students for board examinations; keeps marks and attendance|a BSc or BS in a science subject and usually B.Ed|Physics; Chemistry; Biology; Laboratory Safety; Lesson Planning; Exam Preparation
Secondary School Teacher (Mathematics)|teaches mathematics to classes 6 to 10; gives practice problems and explains mistakes; prepares students for board examinations; keeps marks and attendance|a BSc or BS with mathematics and usually B.Ed|Mathematics; Problem Solving; Lesson Planning; Exam Preparation; Student Assessment; Classroom Management
Secondary School Teacher (English)|teaches English reading, writing and grammar to classes 6 to 10; marks essays and class tests; supports speech, debate and library activities; prepares students for board examinations|a degree with English and usually B.Ed|English Grammar; Writing; Reading Comprehension; Lesson Planning; Student Assessment; Communication
Secondary School Teacher (Computer Science)|teaches computer science to classes 6 to 10; runs practical work in the computer lab; keeps the lab equipment list and reports faults; prepares students for board examinations|a degree in computer science or IT, and B.Ed where the rules ask for it|Computer Science; Programming Basics; MS Office; Computer Lab Management; Lesson Planning; Classroom Management
Subject Specialist|teaches one subject to classes 11 and 12; prepares notes, tests and practical work; prepares students for intermediate examinations; guides junior teachers in the subject|a master's degree or BS in the subject and usually B.Ed or M.Ed|Subject Expertise; Lesson Planning; Exam Preparation; Student Assessment; Mentoring; Communication""".split("\n"))}
HIGH = [k for k in SCHOOL if k.startswith("Secondary")]
OFFICE = {
    "Government college": ["Lecturer", "Lab Engineer / Lab Instructor", "Librarian", "Lower Division Clerk"],
    "District administration": ["Assistant Director (Administration)", "Revenue Officer / Tehsildar", "Stenotypist", "Computer Operator", "Legal Officer"],
    "Tehsil or taluka administration": ["Revenue Officer / Tehsildar", "Patwari (Land Records)", "Computer Operator", "Lower Division Clerk"],
}
LIB = {**LIB, "Patwari (Land Records)": ("Keeps the land record of a village circle and reports to the tehsil office.", "Land Records; Field Survey; Record Keeping; Basic Arithmetic; Public Dealing"),
       "Lab Engineer / Lab Instructor": (LIB["Lab Engineer / Lab Instructor"][0], LIB["Lab Engineer / Lab Instructor"][1])}
DUTIES = {**DUTIES,
          "Patwari (Land Records)": (["records ownership, tenancy and crops in the land registers", "measures land and checks field boundaries", "issues copies of land records as the rules allow", "reports crop damage and encroachment to the tehsil office"],
                                     "intermediate education or a degree, patwar training and basic computer skills"),
          "Revenue Officer / Tehsildar": (["supervises land records and field revenue staff", "decides routine mutation and partition cases", "collects land revenue and other government dues", "supports relief work, price checks and elections when ordered"],
                                          "a bachelor's degree, usually through a public service commission examination or promotion")}
ABOUT = {"Government college": "a public college", "District administration": "the office that runs the general administration of the district",
         "Tehsil or taluka administration": "the office that handles revenue and general administration at tehsil or taluka level"}
TITLE = {"Lab Engineer / Lab Instructor": "Laboratory Instructor", "Lower Division Clerk": "Junior Clerk"}

SINDH = {"Revenue Officer / Tehsildar": "Mukhtiarkar (Revenue Officer)", "Patwari (Land Records)": "Tapedar (Land Records)"}  # names used in Sindh


def text(title, about, duties, asks):
    return (f"AI-written profile of a typical post, not a real vacancy.\nRole: {title} at {about}.\nTypical duties:\n" + "\n".join(f"- {d[0].upper()}{d[1:]}" for d in duties)
            + f"\nUsually asked for: {asks}. The recruiting department sets the exact rules.")


def school_role(kind, code):
    if "higher" in kind:
        return "Subject Specialist"
    if "(high)" in kind:
        return HIGH[code % len(HIGH)]  # the four subjects take turns, so the file does not repeat one subject
    return "Primary School Teacher" if "primary" in kind else "Elementary School Teacher"


def main():
    files = {"school": [], "office": []}
    for i, r in enumerate(csv.DictReader(SRC.open(encoding="utf-8-sig"))):
        loc = ", ".join(dict.fromkeys(x for x in (r["area"], r["district"], r["province"], "Pakistan") if x))
        base = dict.fromkeys(COLS, "") | dict(data_type=LABEL, company=r["name"], government_institution=r["name"], location=loc, job_url="", source="ai_local_office_role_library",
                                              why_no_real_ad="no real ad was looked for one by one; local offices and schools are usually hired for by the department, not on their own", skills_source="AI-written with the role profile")
        if r["type"].startswith("Government school"):
            t = school_role(r["type"], i)
            d, q, s = SCHOOL[t]
            level = r["type"][19:-1]
            about = f"{r['name']}, a government school" + (f" ({level} level)" if level != "level not stated" else "")
            files["school"].append(base | dict(job_title=t, description=text(t, about, d, q), skills=s, department="School education"))
        else:
            for k in OFFICE[r["type"]]:
                d, q = DUTIES[k]
                t = (SINDH if r["province"] == "Sindh" else TITLE).get(k, TITLE.get(k, k))
                files["office"].append(base | dict(job_title=t, description=text(t, f"{r['name']}, {ABOUT[r['type']]}", d, q), skills=LIB[k][1],
                                                   department="Higher education" if "college" in r["type"] else "District administration"))
    for k, rows in files.items():
        assert all(r["description"] and r["skills"] and r["company"] and r["job_title"] for r in rows)
        p = OUT / f"local_{k}_ai_jobs.csv"
        with p.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, COLS)
            w.writeheader()
            w.writerows(rows)
        print(p.name, len(rows), "rows", len({(r["company"], r["location"]) for r in rows}), "names+places", round(p.stat().st_size / 1e6), "MB", collections.Counter(r["job_title"] for r in rows).most_common(12))


if __name__ == "__main__":
    sys.exit(main())
