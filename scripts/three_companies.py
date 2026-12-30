"""Clustox and NorthBay additions (2026-12-26): only facts of each opening (title, city, type, date, skill names) are kept; descriptions are AI-written. Writes data/reference/extra_real_titles.csv."""
import csv
import html
import json
import re
import sys
import time

import httpx
from collect_pk_hosted_util import TXT
from collect_pk_portals import postings
from global_find import UA
from robots_rule import Robots
from skills_vocab import skills
from user_list_companies import ROOT

csv.field_size_limit(10**9)
OUT = ROOT / "data/reference/extra_real_titles.csv"
BASE = "https://northbay.applytojob.com"
# Titles seen in web search results. Clustox's own job system bans automated access, so it was not opened.
CLUSTOX = [("Associate Software Engineer", ""), ("Frontend Developer (Angular)", ""), ("Senior MEAN Stack Developer", ""), ("DevOps Engineer", "2026-11-16"), ("Senior SQA Engineer", ""), ("Associate SQA Engineer", ""),
           ("Associate UI/UX Designer", ""), ("Technical Content Writer", ""), ("Technical Recruiter", ""), ("Business Analyst", "")]
ROLE = {x[0]: x[1:] for x in (y.split(" ~ ") for y in """Associate Software Engineer ~ Works with senior engineers to build features, fix bugs and learn the team's way of delivering software. ~ Writes and tests code for assigned tasks;Connects user screens to APIs and databases;Takes part in code reviews and planning meetings ~ A computing degree or equivalent projects and a good grasp of programming basics ~ Programming; SQL; REST APIs; Git; Debugging
Frontend Developer (Angular) ~ Builds the part of a web application that people see and use, with Angular as the main framework. ~ Turns designs into responsive screens and reusable components;Connects screens to back-end services;Improves speed, accessibility and browser support ~ Practical Angular and TypeScript work that can be shown or explained ~ Angular; TypeScript; JavaScript; HTML; CSS; REST APIs; Git
Senior MEAN Stack Developer ~ Leads development of web applications with MongoDB, Express, Angular and Node.js. ~ Designs data models, APIs and front-end structure;Reviews code and guides less experienced developers;Plans releases and solves performance problems ~ Several years of full-stack JavaScript work, including live products ~ MongoDB; Express.js; Angular; Node.js; TypeScript; REST APIs; Git
DevOps Engineer ~ Automates how software is built, released and run, so that updates are quick and services stay available. ~ Builds and maintains release pipelines;Runs cloud servers and containers;Sets up monitoring and responds to outages ~ Hands-on work with Linux, a cloud platform and automation tools ~ CI/CD; Docker; Kubernetes; Linux; AWS; Terraform; Monitoring
Senior SQA Engineer ~ Owns software quality for a product, from test planning to release approval. ~ Plans test coverage and writes key test cases;Builds automated tests for the interface and APIs;Reports risks and mentors junior testers ~ Several years of manual and automated testing ~ Test Planning; Test Automation; Selenium; API Testing; SQL; Jira
Associate SQA Engineer ~ Checks that software works as expected before customers receive it. ~ Runs test cases on web and mobile applications;Records defects with clear steps and evidence;Retests fixes and repeats regression checks ~ Understanding of the software testing cycle and careful attention to detail ~ Manual Testing; Test Cases; Defect Tracking; Regression Testing; Jira
Associate UI/UX Designer ~ Helps design digital products that are clear, attractive and easy to use. ~ Prepares wireframes, prototypes and final screens;Collects user feedback and improves layouts;Hands over designs and assets to developers ~ A portfolio of interface work ~ Figma; Wireframing; Prototyping; User Research; Visual Design
Technical Content Writer ~ Explains software topics and services in clear language for clients and general readers. ~ Researches topics with developers and marketing staff;Writes articles, case studies and web pages;Edits content and checks search performance ~ Strong written English and interest in technology ~ Technical Writing; Research; SEO; Editing; WordPress
Technical Recruiter ~ Finds and hires software professionals for the company's teams. ~ Agrees role needs with hiring managers;Sources and screens candidates;Arranges interviews and supports offers and joining ~ Experience of hiring for technology roles ~ Sourcing; Technical Screening; Interviewing; Applicant Tracking; Communication
Business Analyst ~ Connects clients and development teams by turning business needs into clear software requirements. ~ Interviews stakeholders and maps processes;Writes user stories and acceptance criteria;Supports testing and explains changes to users ~ Good analysis and documentation skills, ideally in software projects ~ Requirements Gathering; User Stories; Process Mapping; Documentation; Jira""".splitlines())}  # written by AI (Claude) from the job titles alone


def own(t):
    s, d, n, k = ROLE[t]
    return dict(ai_description=f"{s}\nTypical duties:\n" + "\n".join(f"- {x}" for x in d.split(";")) + f"\nUsually asked for: {n}.", ai_skills=k)


rows = [dict(company="Clustox", job_title=t, location="Lahore, Pakistan", employment_type="", posted_at=d, may_be_closed="date unknown or passed; confirm with the company", job_url="https://www.clustox.com/", source="web_search_title", named_skills="",
             why_no_real_ad="title seen in web search results; the company's job system bans automated access", **own(t)) for t, d in CLUSTOX]
held = list(csv.DictReader(open(ROOT / "reports/pk_jobs/pakistan_jobs_with_descriptions.csv", encoding="utf-8-sig")))
have = {r["job_url"] for r in held}
merged = {r["job_title"].lower(): r["location"].lower() for r in held if r["company"] == "NorthBay Solutions"}  # one row already lists every city
same = 0
other = []
with httpx.Client(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
    rp = Robots(c.get(BASE + "/robots.txt").text)
    lst = c.get(BASE + "/apply").text if "northbay" in sys.argv else ""  # python three_companies.py northbay = look for new openings too
    for u, t in dict(re.findall(r'href="([^"]*/apply/\w+/[^"]+)"[^>]*>\s*([^<]+)', lst)).items():
        t = html.unescape(t).strip()
        if u in have or not rp.can_fetch(UA, u):
            continue
        time.sleep(0.8)
        r = c.get(u)
        if r.status_code in (403, 429):
            print("refused; stopped")
            break
        ld = next(postings(r.text), None) or {}
        a = ld.get("jobLocation") or []
        ad = [(x.get("address") or {}) for x in (a if isinstance(a, list) else [a]) if isinstance(x, dict)]
        loc = "; ".join(", ".join(str(y.get(k)) for k in ("addressLocality", "addressRegion", "addressCountry") if y.get(k)) for y in ad)
        if not loc:
            m = re.search(r'(?is)fa-map-marker[^>]*>\s*</i>\s*(.*?)</', r.text)
            loc = TXT(m[1]).strip() if m else ""
        if not re.search(r"(?i)pakistan|lahore|karachi|islamabad|\bPK\b", loc):
            other.append((t, loc or "location not shown"))
            continue
        if loc.split(",")[0].lower() in merged.get(t.lower(), ""):
            same += 1
            continue
        rows.append(dict(company="NorthBay Solutions", job_title=t, location=loc, employment_type=str(ld.get("employmentType") or ""), posted_at=str(ld.get("datePosted") or "")[:10], may_be_closed="", job_url=u, source="jazzhr",
                         named_skills="; ".join(skills(t + "\n" + TXT(ld.get("description") or ""))[:15]), why_no_real_ad="real opening; description written by AI from the title", ai_description="", ai_skills=""))
with OUT.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows; same job in another city, already held:", same, "|", "not in Pakistan:", json.dumps(other, ensure_ascii=False))
for r in rows:
    print(r["company"], "|", r["job_title"], "|", r["location"], "|", r["posted_at"], "|", r["named_skills"][:60])
