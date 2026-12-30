"""Everything in one file. data_type says what each row is; only "real ad" rows are employers' own text.
  real ad | real ad, older than a year (closed) | real older newspaper position (closed), AI-written description | real newspaper position, AI-written description | real newspaper position (full ad is an image) | real job title, AI-written description | real job title, no description | ChatGPT text, not a verified ad | AI-written role profile, not a verified ad"""
import csv
import json
import re
from collections import Counter
from datetime import date

from fill_descriptions import fill
from gov_ai_profiles import profile
from gov_link import ALIAS, INST, link
from gov_missing_bodies import branch
from gov_role_library import roles_for
from missing_companies import GENERIC, SAME
from newspaper_roles import describe
from private_link import SAME_AS
from role_library import BY, SETS, match
from skill_gaps import add_skills
from skills_vocab import skills as extract
from user_list_companies import ROOT, key

R = ROOT / "reports/pk_jobs"
GOV_SOURCES = {"national_job_portal", "ppsc_post_list", "kppsc_advertisement", "bpsc_advertisement", "balochistan_job_portal", "punjab_job_portal", "institution_website", "iwork4sindh", "job_notice_page"}
NOTICE = "real hiring notice (no job title given), AI-written description"
HEAD = "AI-written description of this type of role (not from the ad):"
OLD_AD, OLD_NEWS = "real ad, older than a year (closed)", "real older newspaper position (closed), AI-written description"
NEWS, NEWS_BARE = "real newspaper position, AI-written description", "real newspaper position (full ad is an image)"
GOVT = re.compile(r"(?i)pakistan|punjab|sindh|ministry|division|authority|commission|board|university|universit|college|department|institute|court|police|bank|hospital|corporation|supply")
cache = {}
rd = lambda n: list(csv.DictReader(open(R / n, encoding="utf-8-sig")))  # noqa: E731
real = rd("pakistan_jobs_with_descriptions.csv")
why = {r["company"]: r["result"] for r in rd("companies_folder_results.csv") if r["real_ads_with_description"] == "0"}
cols = ["data_type", *real[0], "chatgpt_label", "why_no_real_ad", "government_institution", "skills_source"]
blank = dict.fromkeys(cols, "")
rows = [blank | r | dict(data_type="real ad") for r in real]
for r in rd("companies_folder_roles.csv"):
    if r["company"] in why:
        rows.append(blank | dict(data_type="ChatGPT text, not a verified ad", company=r["company"], job_title=r["job_title"], description=r["description"], skills=r["skills"],
                                 source="chatgpt_companies_folder", chatgpt_label=r["label"], why_no_real_ad=why[r["company"]]))
for r in csv.DictReader(open(ROOT / "data/reference/extra_real_titles.csv", encoding="utf-8-sig")):  # real titles found by search (scripts/three_companies.py)
    text, own_skills = r.pop("ai_description"), r.pop("ai_skills")
    g = ("role", text, own_skills) if text else fill(r["job_title"], r["company"])
    sk = "; ".join(dict.fromkeys(x for x in (r.pop("named_skills") + "; " + g[2]).split("; ") if x))
    rows.append(blank | r | dict(data_type="real job title, AI-written description", description=f"{HEAD}\n{g[1]}", skills=sk))
have = {key(r["company"]) for r in rows if r["source"] not in GOV_SOURCES}
gov_have = {key(r["company"]) for r in rows if r["source"] in GOV_SOURCES}
MARK = re.compile(r"(?i)seo\b|market|media|digital(?!is)|advert|graphi|brand|creativ|design")
INFRA = re.compile(r"(?i)network|telecom|voip|hosting|\bhost\b|hardware|computer services|teletech")
near = lambda k: k in have or any(len(k) > 5 and len(h) > 5 and (h.startswith(k) or k.startswith(h)) for h in have)  # noqa: E731
missing = {key(r["company"]): r for r in rd("missing_companies.csv")}
titles = {}
thin = rd("pakistan_jobs_titles_only.csv")
pjb = [r for r in thin if r["source"] == "pakistanjobsbank"]
gov_have |= {key(r["company"]) for r in pjb}
for r in (x for x in thin if x["source"] != "pakistanjobsbank"):
    titles.setdefault(key(r["company"]), []).append(r)
for k, m in missing.items():
    if near(k) or k in SAME or k in GENERIC:
        continue
    done = set()
    for r in titles.get(k, []):
        parts = re.split(r"\s+—\s+", r["job_title"], maxsplit=1)
        named = [t.strip() for t in re.split(r",\s*(?![^(]*\))|\s+&\s+(?=\d+ More)", parts[-1].split(" | ")[0]) if not re.match(r"\d+ (More|.*Posts)", t.strip())] if len(parts) > 1 or "Jobs" not in r["job_title"] else []
        for t in named or [r["job_title"]]:
            if (t.lower(), r["location"]) in done:
                continue
            done.add((t.lower(), r["location"]))
            g = match(t) if named else None
            rows.append(blank | r | dict(data_type="real job title, AI-written description" if g else "real job title, no description", job_title=t, description=g[1] if g else "", skills=g[2] if g else "",
                                         why_no_real_ad="portal shows only the job title"))
    if not done and k not in gov_have and key(link(m["company"]) or "") not in gov_have:
        kind = "marketing" if MARK.search(m["company"]) and not re.search(r"(?i)software", m["company"]) else "infrastructure" if INFRA.search(m["company"]) else "software"
        if key(m["company"]) == "jsbank":
            kind = "bank"
        for role in SETS.get(kind, ["Accountant / Finance Officer", "Customer Support Representative", "Sales Executive", "Network / IT Support Officer", "Software Engineer"]):
            rows.append(blank | dict(data_type="AI-written role profile, not a verified ad", company=m["company"], job_title=role, description=BY[role][0], skills=BY[role][1],
                                     source="ai_role_library", why_no_real_ad=m["reason"] + ("; list entry looks unreliable" if m["list_entry_looks_unreliable"] else "")))
# government institutions: official ads that give only a title, then AI-written profiles for institutions with nothing real
inst = {r["name"]: r for r in INST}
seen_t = {(key(r["company"]), r["job_title"].lower(), r["job_url"]) for r in rows}
for r in (x for v in titles.values() for x in v):
    if r["source"] in GOV_SOURCES and (key(r["company"]), r["job_title"].lower(), r["job_url"]) not in seen_t:
        g = match(r["job_title"])
        d = (r["description"] + "\n" if r["description"] else "") + (g[1] if g else "")
        rows.append(blank | r | dict(data_type="real job title, AI-written description" if g else "real job title, no description", description=d, skills=g[2] if g else "",
                                     why_no_real_ad="official page shows the job title but little or no description"))
own_pages = {(key(j["company"]), j["job_title"]) for j in json.loads((R / "company_site_ads.json").read_text("utf-8"))}
seen_t |= {(key(r["company"]), r["job_title"].lower(), r["job_url"]) for r in rows}
for r in (x for v in titles.values() for x in v):  # private companies whose own career page lists the title only
    if (key(r["company"]), r["job_title"]) in own_pages and (key(r["company"]), r["job_title"].lower(), r["job_url"]) not in seen_t:
        g = match(r["job_title"])
        d = "\n\n".join(x for x in (r["description"], f"{HEAD}\n{g[1]}" if g else "") if x)
        rows.append(blank | r | dict(data_type="real job title, AI-written description" if g else "real job title, no description", description=d, skills=g[2] if g else "",
                                     why_no_real_ad="the company's own page shows only the job title"))
news = []
for r in pjb:  # the real printed text stays first; the AI part follows under its own heading
    g = describe(r["job_title"], r["company"])
    text = r["description"] + (f"\n\nAI-written description of this type of role (not from the ad):\n{g[1]}" if g else "")
    sk = "; ".join(dict.fromkeys(x for x in [*r["skills"].split("; "), *(g[2].split("; ") if g else [])] if x))
    rows.append(blank | r | dict(data_type=NEWS if g else NEWS_BARE, description=text, skills=sk, why_no_real_ad="the site shows the newspaper ad only as an image"))
    news.append(dict(company=r["company"], job_title=r["job_title"], role_type=g[0] if g else "", ai_description=g[1] if g else "", ai_skills=g[2] if g else "", printed_with_the_ad=r["description"],
                     location=r["location"], posted_at=r["posted_at"], may_be_closed=r["may_be_closed"], job_url=r["job_url"]))
with open(R / "newspaper_jobs.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, list(news[0]))
    w.writeheader()
    w.writerows(sorted(news, key=lambda x: (x["posted_at"], x["company"]), reverse=True))
for r in rows:
    if r["company"] not in cache:
        c = r["company"]
        cache[c] = c if c in inst else branch(c, inst) or (link(c) if r["source"] == "pakistanjobsbank" or GOVT.search(c) or c in ALIAS else None)
    r["government_institution"] = cache[r["company"]] or ""
for r in rows:  # nothing is left without a description
    if r["data_type"] == "real job title, no description":
        kind, text, sk = fill(r["job_title"], r["company"])
        r["description"] = f"{HEAD}\n{text}" if kind == "role" else f"AI-written note (the listing itself has no description):\n{text}"
        r["data_type"], r["skills"] = "real job title, AI-written description" if kind == "role" else NOTICE, r["skills"] or sk
    elif r["data_type"] == NEWS_BARE:
        kind, text, sk = fill(r["job_title"], r["company"])
        r["description"], r["data_type"], r["skills"] = f"{r['description']}\n\n{HEAD}\n{text}", NEWS, r["skills"] or sk
    elif r["data_type"].startswith("ChatGPT") and len(r["description"].strip()) < 40:
        kind, text, sk = fill(r["job_title"], r["company"])
        r["description"] = "\n\n".join(x for x in (r["description"].strip(), f"{HEAD}\n{text}") if x)
        r["skills"] = r["skills"] or sk
YEAR_AGO = str(date.today().replace(year=date.today().year - 1))
REAL = {"real ad", NEWS, NOTICE, "real job title, AI-written description"}
FULL_TEXT = {"national_job_portal", "smta_sindh", "institution_website", "iwork4sindh", "job_notice_page"}  # sources that carry the ad's own text
HAND = {"institution_website", "iwork4sindh", "job_notice_page"}  # a few ads read by hand: they do not push out an institution's other ads
covered = {r["government_institution"] for r in rows if r["data_type"] in REAL and r["source"] not in HAND and r["company"] != "PEC Graduate Engineer"}  # one trainee notice: keep the council's older ads
by_hand = {(r["government_institution"], r["job_title"].lower()) for r in rows if r["source"] in HAND}
for o in json.loads((R / "gov_old_jobs.json").read_text("utf-8")):  # closed ads, only where an institution has no newer real one
    n = o["government_institution"]
    if n in covered or (n, o["job_title"].lower()) in by_hand:
        continue
    r = blank | {k: v for k, v in o.items() if k in blank} | dict(company=n, skills="; ".join(extract(o["job_title"] + "\n" + (o["description"] if o["source"] in FULL_TEXT else ""))), may_be_closed=o["closed_note"], why_no_real_ad="no ad from the past year found; this is the institution's latest older ad for the post" if o["posted_at"] < YEAR_AGO else "the site shows the post and its requirements, not the duties")
    if o["source"] not in FULL_TEXT or len(o["description"]) < 60:
        kind, text, sk = fill(o["job_title"], n)
        r["description"] = "\n\n".join(x for x in (o["description"], f"{HEAD}\n{text}") if x)
        r["skills"] = "; ".join(dict.fromkeys(x for x in [*r["skills"].split("; "), *sk.split("; ")] if x))
        r["data_type"] = OLD_NEWS if o["posted_at"] < YEAR_AGO else NEWS
    else:
        r["data_type"] = OLD_AD
    rows.append(r)
real_now = {key(r["company"]) for r in rows if r["data_type"].startswith("real")}
for o in json.loads((R / "private_old_jobs.json").read_text("utf-8")):  # older newspaper ads of private companies, only where nothing newer is held
    c = o["company"]
    if key(c) in real_now or any(key(x) in real_now for x in SAME_AS.get(c, [])):
        continue
    kind, text, sk = fill(o["job_title"], c)
    rows.append(blank | {k: v for k, v in o.items() if k in blank} | dict(data_type=OLD_NEWS, description=f"{o['description']}\n\n{HEAD}\n{text}", may_be_closed=o["closed_note"],
                skills="; ".join(dict.fromkeys(x for x in [*extract(o["job_title"]), *sk.split("; ")] if x)), why_no_real_ad="no ad from the past year found; this is an older newspaper ad of the company"))
real_now = {key(r["company"]) for r in rows if r["data_type"].startswith("real")}
real_now |= {key(a) for a, b in SAME_AS.items() if any(key(x) in real_now for x in b)}
rows = [r for r in rows if r["source"] not in ("ai_role_library", "chatgpt_companies_folder") or key(r["company"]) not in real_now]  # AI text only where nothing real is held
city = list(csv.DictReader(open(ROOT / "data/reference/city_list_titles.csv", encoding="utf-8-sig")))  # the user's city lists (scripts/city_titles.py)
city_keys = {key(r["company"]) for r in city}
rows = [r for r in rows if r["source"] != "ai_role_library" or key(r["company"]) not in city_keys]  # undated titles replace generic AI profiles only, never fuller rows
for r in city:
    c, text, sk = r["company"], r.pop("ai_description"), r.pop("ai_skills")
    r.pop("named_skills")
    rows.append(blank | r | dict(data_type="real job title, AI-written description", description=f"{HEAD}\n{text}", skills=sk,
                                 government_institution=(c if c in inst else branch(c, inst) or (link(c) if GOVT.search(c) or c in ALIAS else "")) or ""))
covered = {r["government_institution"] for r in rows}
for n, i in inst.items():
    if n in covered or re.search(r"(?i)^closed|abolition", i["status_note"]):
        continue
    for title, d, s in roles_for(i["category"], n):
        rows.append(blank | dict(data_type="AI-written role profile, not a verified ad", company=n, job_title=title, description=profile(n, title, d), skills=s, source="ai_gov_role_library",
                                 why_no_real_ad="no readable current ad found on the official portals checked", government_institution=n))
add_skills(rows, pakistan=True)  # no row is left without skills; filled ones are marked in skills_source
with open(R / "pakistan_jobs_combined.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, cols)
    w.writeheader()
    w.writerows(rows)
(R / "pakistan_jobs_combined.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), "utf-8")
co = {}
for r in rows:
    co.setdefault(r["data_type"], set()).add(r["company"])
print(len(rows), "rows,", len({r["company"] for r in rows}), "companies")
for t, n in Counter(r["data_type"] for r in rows).most_common():
    print(f"  {t}: {n} rows, {len(co[t])} companies")
done_keys = {key(c) for c in {r["company"] for r in rows}}
left = [m["company"] for k, m in missing.items() if k not in done_keys and not near(k)]
print("still missing:", len(left), left[:20])
with open(R / "government_jobs.csv", "w", newline="", encoding="utf-8-sig") as f:  # the same rows, government institutions only
    lead = ["government_institution", "level", "category"]
    w = csv.DictWriter(f, lead + [c for c in cols if c not in lead])
    w.writeheader()
    order = {"real ad": 0, NEWS: 1, NEWS_BARE: 1, "real job title, AI-written description": 2, NOTICE: 3, OLD_AD: 4, OLD_NEWS: 5}
    gov = [r | dict(level=inst[r["government_institution"]]["level"], category=inst[r["government_institution"]]["category"]) for r in rows if r["government_institution"]]
    w.writerows(sorted(gov, key=lambda r: (order.get(r["data_type"], 6), bool(r["may_be_closed"]), r["government_institution"])))
print("government rows:", len(gov))
