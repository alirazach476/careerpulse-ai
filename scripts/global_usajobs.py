"""Open US government ads: USAJOBS pages found by web search (robots.txt allows /job/). Closed ads are dropped; the agency named on the page decides the employer."""
import asyncio
import json
import re
import sys
from collections import Counter, defaultdict

import httpx
from collect_pk_hosted_util import TXT
from global_companies import ROOT
from global_find import UA
from robots_rule import Robots

IDS = """878712400 884042500 893426300 885763300 883304100 895682400 892411900 884183500 891970300 879597100 873868500 870448500 894254000 877119500 877113300 897703200 896853700 896584100
896300000 885086300 884693600 880617600 881018600 871230600 894722100 897749100 897081000 879129100 889112400 884791000 877216100 876074100 876996200 877814200 889306000 888000900 878226500
881888300 883612500 894268800 883766100 891274700 889334900 883612100 889827800 871606900 884739000 892831000 860040900 878846800 892936900 878573400 862274400 875865000 885380200 853029200 869326400 897850700 896065200 897739700
895768900 853395100 891907600 887133000 887136000 895647700 866365000 887144300 878893900 893756100 890047900 896079300 895584600 889098100 855777200 853273200 856810300 877323400 849677600
891772700 856654800 881893200 858131000 883364300 897743800 896815100 897126200 877939500 892365400 888437200 893346100 863140900 853061700 886753300 887034500 897663400 846852600 874001600
880907100 894842300 886733900 882421000 880834100 897123400 880933500 876136300 877948300 865344300 895889300 856535100 896645900 872384600 873158500 868311600 871468800 877640000 876864200
897149500 854385200 887479400 847297900 873913200 889514200 897712100 896244900 897528300""".split()
ONLY = sys.argv[1:]  # re-read just these ids
WHO = [("US Army Corps of Engineers", r"corps of engineers"), ("Army National Guard", r"army national guard"), ("U.S. Food and Drug Administration", r"food and drug"), ("FAA", r"federal aviation"),
       ("US Patent and Trademark Office", r"patent and trademark"), ("Centers for Disease Control and Prevention", r"disease control"), ("FEMA", r"emergency management agency"), ("US Forest Service", r"forest service"),
       ("Environmental Protection Agency", r"environmental protection agency"), ("US Marine Corps", r"marine corps"), ("US Coast Guard", r"coast guard"), ("NASA", r"aeronautics and space"), ("US Department of Veterans Affairs", r"veterans"), ("IRS", r"internal revenue"),
       ("NIH", r"institutes of health"), ("US Census Bureau", r"census"), ("Social Security Administration", r"social security"), ("TSA (Transportation Security Administration)", r"transportation security"),
       ("US Department of Homeland Security", r"homeland security|customs and border|citizenship and immigration"), ("US Department of Justice", r"department of justice|bureau of prisons|federal bureau of investigation"), ("U.S. Department of Agriculture", r"agriculture"),
       ("U.S. Department of State", r"department of state"), ("US Army", r"\barmy\b"), ("US Air Force", r"air force"), ("US Navy", r"\bnavy\b|naval|navfac"), ("US Department of Defense", r"defense")]


async def main():
    out, stat, sem = defaultdict(list), Counter(), asyncio.Semaphore(3)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as c:
        rp = Robots((await c.get("https://www.usajobs.gov/robots.txt")).text)

        async def one(i):
            u = f"https://www.usajobs.gov/job/{i}"
            async with sem:
                await asyncio.sleep(0.6)
                if not rp.can_fetch(UA, u) or stat["refused"]:
                    return
                try:
                    r = await c.get(u)
                except httpx.HTTPError:
                    stat["unread"] += 1
                    print("unread", i)
                    return
            if r.status_code in (403, 429):
                stat["refused"] += 1
                return
            t = TXT(re.sub(r"(?is)<(script|style)\b.*?</\1>", "", r.text))
            t = re.sub(r"[ \t]*\n\s*", "\n", t)
            head = t.split("Next result")[-1].strip().split("\nSummary\n")[0]
            if "has closed" in head or not re.search(r"(?i)accepting applications", t[:6000]):
                stat["closed"] += 1
                return
            lines = [x for x in head.split("\n") if x.strip()]
            who = re.sub(r"\s+(Apply|Print|Share|Save)\b.*", "", " ".join(lines[1:5]))
            name = next((n for n, p in WHO if re.search(p, who, re.I)), "United States Federal Government")
            g = re.search(r"(?is)\nSummary\n(.*?)\nOverview\n", t)
            d = re.search(r"(?is)\nDuties\n(.*?)\nRequirements\n(.*?)(?:\nEducation\n|\nAdditional information\n|\nHow you will be evaluated\n)", t[t.find("\nOverview\n"):])
            loc = re.search(r"(?is)\nLocations?\n(.*?)(?:\nNo matching|\nWork site|\nRemote job|\nTelework)", t)
            op = re.search(r"(?i)\nopen[^0-9]{1,60}(\d\d)/(\d\d)/(\d{4})", t)
            desc = "\n\n".join(x.strip() for x in ((g[1] if g else ""), (d[1] if d else ""), (d[2] if d else "")) if x)
            stat[name] += 1
            out[name].append(dict(title=lines[0], description=desc, location=re.sub(r"\s*\n\s*", "; ", re.sub(r"(?i)\b(?:\w+ )?vacanc(?:y|ies)(?: in the following locations?:)?", "", loc[1]).strip())[:200].strip("; ") if loc else "", posted_at=f"{op[3]}-{op[1]}-{op[2]}" if op else "",
                                  url=u, employment_type="", agency=who[:160]))
        await asyncio.gather(*(one(i) for i in dict.fromkeys(ONLY or IDS)))
    if not ONLY and "United States Federal Government" not in out and len(out["US Department of Veterans Affairs"]) > 2:
        out["United States Federal Government"] = [out["US Department of Veterans Affairs"].pop()]
    P = ROOT / "reports/global_jobs/usajobs.json"
    if ONLY and P.exists():  # add to what is there
        old = json.loads(P.read_text("utf-8"))
        have = {j["url"] for v in old.values() for j in v}
        for n, v in out.items():
            old.setdefault(n, []).extend(j for j in v if j["url"] not in have)
        out = old
    P.write_text(json.dumps(out, ensure_ascii=False, indent=0), "utf-8")
    print(dict(stat))
    for n, v in out.items():
        for j in v[:2]:
            print(n, "|", j["title"], "|", j["agency"], "|", j["location"][:60], "|", j["posted_at"], "|", len(j["description"]))


sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(main())
