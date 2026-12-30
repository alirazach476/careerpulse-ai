"""Second pass for listed companies: read the job systems found by global_find / linked from their homepages. Usage: global_ats.py api|hosts|oracle|workday SECONDS. Resumable."""
import asyncio
import html
import json
import random
import re
import sys
import time

import httpx
from collect_pk_hosted_util import TXT
from collect_pk_portals import postings
from global_career_sites import UA, site
from global_companies import ROOT, key
from robots_rule import Robots

R = ROOT / "reports/global_jobs"
CAP = 25
WRONG = {"TP|tp", "MIT|mit", "Sonic|sonic", "ICON|icon"}  # same board id, different employer (checked by board name)


def rd(p):
    p = R / p
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def pick(js, n=CAP):
    pk = [j for j in js if re.search(r"(?i)pakistan|karachi|lahore|islamabad", j["location"])]
    rest = [j for j in js if j not in pk]
    return pk[:n] + random.Random(7).sample(rest, min(max(n - len(pk), 0), len(rest)))


async def js(c, u):
    r = await c.get(u)
    if r.status_code in (401, 403, 429):
        raise PermissionError(f"refused {r.status_code}")
    r.raise_for_status()
    return r.json()


async def api(c, st, end):
    links = {}
    for p in ("greenhouse", "lever", "ashby"):
        for k, v in rd(f"find_{p}.json").items():
            n, s = k.split("|")
            if v and k not in WRONG and (p != "greenhouse" or key(n) in key(v["name"] or "") or key(v["name"] or "-") in key(n)) and (p == "greenhouse" or v["mentions"]):
                links.setdefault(n, []).append((p, s))
    for n, v in rd("career_sites.json").items():
        for a in v.get("ats") or []:
            for p, rx in (("greenhouse", r"greenhouse\.io/(?:embed/job_board\?for=)?([\w-]+)"), ("lever", r"lever\.co/([\w-]+)"), ("ashby", r"ashbyhq\.com/([\w.%-]+)")):
                m = re.search(rx, a)
                if m and m[1] not in ("embed", "v1"):
                    links.setdefault(n, []).append((p, m[1]))
    for n, ls in links.items():
        for p, s in dict.fromkeys(ls):
            k = f"{n}|{p}:{s}"
            if k in st or time.time() > end:
                continue
            try:
                if p == "greenhouse":
                    d = (await js(c, f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs?content=true"))["jobs"]
                    out = [dict(title=j["title"], description=TXT(html.unescape(j.get("content") or "")), location=(j.get("location") or {}).get("name") or "", posted_at=(j.get("first_published") or j.get("updated_at") or "")[:10],
                                url=j["absolute_url"], employment_type="", org=j.get("company_name")) for j in d]
                elif p == "lever":
                    d = await js(c, f"https://api.lever.co/v0/postings/{s}?mode=json")
                    out = [dict(title=j["text"], description="\n".join([j.get("descriptionPlain") or ""] + [x["text"] + "\n" + TXT(x["content"]) for x in j.get("lists", [])]), location=j["categories"].get("location") or "",
                                posted_at=time.strftime("%Y-%m-%d", time.gmtime(j["createdAt"] / 1000)), url=j["hostedUrl"], employment_type=j["categories"].get("commitment") or "", org=None) for j in d]
                else:
                    d = (await js(c, f"https://api.ashbyhq.com/posting-api/job-board/{s}"))["jobs"]
                    out = [dict(title=j["title"], description=j.get("descriptionPlain") or "", location=j.get("location") or "", posted_at=(j.get("publishedAt") or "")[:10], url=j["jobUrl"],
                                employment_type=j.get("employmentType") or "", org=None) for j in d]
                st[k] = dict(host=p, listed=len(out), jobs=pick(out))
            except (PermissionError, httpx.HTTPError, KeyError, ValueError) as e:
                st[k] = dict(why=repr(e)[:120])
            await asyncio.sleep(1)


async def hosts(c, st, end):
    """Hosted career sites with their own published site map."""
    done, sem = rd("career_sites.json"), asyncio.Semaphore(8)
    byprov = {}

    async def one(n, h):
        prov = ".".join(h.split(".")[-2:])
        async with sem, byprov.setdefault(prov, asyncio.Semaphore(2)):
            if time.time() > end:
                return
            try:
                r = await asyncio.wait_for(site(c, h, 8), 75)
            except (TimeoutError, PermissionError, httpx.HTTPError, ValueError, TypeError, AttributeError, OSError) as e:
                r = dict(why=str(e) or type(e).__name__)
            st[f"{n}|{h}"] = r
    await asyncio.gather(*(one(n, h) for n, v in done.items() if not v.get("jobs") for h in dict.fromkeys(a.split("/")[0] for a in v.get("ats") or [])
                           if re.search(r"eightfold|icims|avature|recruitee|teamtailor|jobvite|taleo", h) and f"{n}|{h}" not in st))


async def oracle(c, st, end):
    sem = asyncio.Semaphore(5)

    async def one(n, h, s):
        async with sem:
            if time.time() > end:
                return
            b, k = f"https://{h}/hcmRestApi/resources/latest", f"{n}|{h}/{s}"
            try:
                d = (await js(c, f"{b}/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={s},limit=25,offset=0,sortBy=POSTING_DATES_DESC"))["items"][0]
                out = []
                for r in d["requisitionList"][:10]:
                    await asyncio.sleep(0.8)
                    x = (await js(c, f'{b}/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id="{r["Id"]}",siteNumber={s}'))["items"]
                    x = x[0] if x else {}
                    desc = "\n".join(TXT(x.get(q)) for q in ("ExternalDescriptionStr", "ExternalResponsibilitiesStr", "ExternalQualificationsStr") if x.get(q)) or TXT(r.get("ShortDescriptionStr"))
                    out.append(dict(title=r["Title"], description=desc, location=r.get("PrimaryLocation") or "", posted_at=(r.get("PostedDate") or "")[:10], url=f"https://{h}/hcmUI/CandidateExperience/en/sites/{s}/job/{r['Id']}",
                                    employment_type=x.get("JobSchedule") or "", org=None))
                st[k] = dict(host=h, listed=d["TotalJobsCount"], jobs=out)
            except (PermissionError, httpx.HTTPError, KeyError, ValueError, IndexError) as e:
                st[k] = dict(why=repr(e)[:120])
    todo = {(n, m[1], m[2]) for n, v in rd("career_sites.json").items() if not v.get("jobs") for a in v.get("ats") or [] for m in [re.match(r"([\w.-]+oraclecloud\.com)/hcmUI/CandidateExperience/[\w-]+/sites/([\w-]+)", a)] if m}
    await asyncio.gather(*(one(*t) for t in sorted(todo) if f"{t[0]}|{t[1]}/{t[2]}" not in st))


async def workday(c, st, end):
    """One request at a time, several seconds apart."""
    have = {k for k, v in rd("career_sites.json").items() if v.get("jobs")}
    t = {(n, a.split(".myworkday")[0]) for n, v in rd("career_sites.json").items() for a in v.get("ats") or [] if ".myworkdayjobs" in a}
    t |= {tuple(k.split("|")) for k, v in rd("find_workday.json").items() if v}
    for n, h in sorted(t):
        k = f"{n}|{h}"
        if n in have or k in st or time.time() > end:
            continue
        try:
            async def g(u):
                await asyncio.sleep(3)
                r = await c.get(u)
                if r.status_code in (403, 429):
                    raise PermissionError(f"refused {r.status_code}")
                return r.text
            rb = await g(f"https://{h}.myworkdayjobs.com/robots.txt")
            rp = Robots(rb)
            urls = []
            for m in re.findall(r"(?i)sitemap:\s*(\S+)", rb)[:3]:
                x = await g(m)
                for sub in re.findall(r"<loc>\s*([^<]+?siteMap[^<]*)</loc>", x)[:1]:
                    x += await g(html.unescape(sub))
                urls += [html.unescape(u) for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", x) if "/job/" in u and rp.can_fetch(UA, u)]
                if len(urls) > 50:
                    break
            urls = list(dict.fromkeys(urls))
            out = []
            for u in random.Random(7).sample(urls, min(6, len(urls))):
                ld = next(postings(await g(u)), None)
                if ld:
                    a = ld.get("jobLocation") or {}
                    a = (a[0] if isinstance(a, list) else a).get("address") or {}
                    out.append(dict(title=html.unescape(ld["title"]), description=TXT(ld.get("description")), location=", ".join(x for x in (a.get("addressLocality"), a.get("addressCountry")) if isinstance(x, str) and x),
                                    posted_at=(ld.get("datePosted") or "")[:10], url=u, employment_type=ld.get("employmentType") or "", org=(ld.get("hiringOrganization") or {}).get("name")))
            st[k] = dict(host=h, listed=len(urls), jobs=out)
            print(n, h, len(urls), len(out), flush=True)
        except PermissionError as e:
            print("stopped:", n, e, flush=True)
            return
        except (httpx.HTTPError, ValueError, KeyError) as e:
            st[k] = dict(why=repr(e)[:120])


async def main(mode, secs):
    st = rd(f"ats_{mode}.json")
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as c:
        try:
            await dict(api=api, hosts=hosts, oracle=oracle, workday=workday)[mode](c, st, time.time() + secs)
        finally:
            (R / f"ats_{mode}.json").write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")
    print(mode, len(st), "| with ads", sum(bool(v.get("jobs")) for v in st.values()), "| ads", sum(len(v.get("jobs") or []) for v in st.values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(sys.argv[1], int(sys.argv[2])))
