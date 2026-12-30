"""Pakistan jobs from big employers' job systems. Workday/SuccessFactors: the sitemap they publish for crawlers + ad pages. Oracle: the career site's public JSON.
Not collected: Systems Limited (robots.txt disallows everything), Meezan Bank (firewall refuses). Usage: collect_enterprise.py workday|oracle|sf"""
import asyncio
import html
import json
import re
import sys
from urllib import robotparser

import httpx
from collect_pk_boards import PK, ROOT, UA, job
from collect_pk_hosted_util import TXT
from collect_pk_portals import postings

WORKDAY = {"curemd.wd1": "CureMD", "talentmanagementsolution.wd3": "Contour Software", "unilever.wd3": "Unilever Pakistan", "cisco.wd5": "Cisco"}
ORACLE = {"HBL": ("hdcs.fa.ap1.oraclecloud.com", "CX_13009"), "United Bank Limited": ("ublcloud-iaanbv.fa.ocs.oraclecloud.com", "CX_1001")}
URLPK = re.compile(r"(?i)pakistan|karachi|lahore|islamabad|rawalpindi|peshawar|faisalabad|multan")


async def get(c, u, **k):
    r = await c.get(u, **k)
    if r.status_code in (403, 429):
        raise RuntimeError(f"{r.status_code} {u[:80]}")
    r.raise_for_status()
    return r


async def ads(c, rp, urls, company, src, loc_from):
    out, sem = [], asyncio.Semaphore(1)

    async def one(u):
        if not rp.can_fetch(UA, u):
            return
        async with sem:
            await asyncio.sleep(0.8)
            try:
                q = await get(c, u)
            except httpx.HTTPError as e:
                print("  ", u[:100], type(e).__name__)
                return
        out.append((u, q.text))

    await asyncio.gather(*(one(u) for u in urls))
    return [x for x in (loc_from(u, t, company, src) for u, t in out) if x]


def wd_job(u, t, company, src):
    ld = next(postings(t), None)
    if not ld:
        return None
    a = ld.get("jobLocation") or {}
    a = (a[0] if isinstance(a, list) else a).get("address") or {}
    loc = ", ".join(x for x in (a.get("addressLocality"), a.get("addressCountry")) if isinstance(x, str) and x)
    path = re.search(r"/job/([^/]+)/", u)
    if not PK.search(loc):
        loc = (path[1].replace("-", " ") if path else "") + ", Pakistan"
    return job(company, src, company, html.unescape(ld["title"]), loc, TXT(ld.get("description")), u, (ld.get("datePosted") or "")[:10], ld.get("employmentType"),
               None, employer=(ld.get("hiringOrganization") or {}).get("name"))


async def workday(c):
    res = {}

    async def host(h, name):
        rb = (await get(c, f"https://{h}.myworkdayjobs.com/robots.txt")).text
        rp = robotparser.RobotFileParser()
        rp.parse(rb.splitlines())
        maps = re.findall(r"(?i)sitemap:\s*(\S+)", rb)
        urls = {}
        for m in maps:
            try:
                x = (await get(c, m)).text
            except httpx.HTTPError as e:
                print("  ", m, type(e).__name__)
                continue
            for sub in re.findall(r"<loc>\s*([^<]+?siteMap[^<]*)</loc>", x):
                x += (await get(c, html.unescape(sub))).text
            for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", x):
                if "/job/" in u:
                    urls[html.unescape(u)] = 1
            await asyncio.sleep(0.7)
        pk = [u for u in urls if URLPK.search(u)]
        res[name] = await ads(c, rp, pk[:150], name, "workday", wd_job)
        print(name, "| sitemaps", len(maps), "| ads", len(urls), "| Pakistan", len(pk), "| read", len(res[name]), flush=True)

    for h, n in WORKDAY.items():  # one host at a time: Workday answers 429 to parallel requests
        try:
            await host(h, n)
        except (RuntimeError, httpx.HTTPError) as e:
            print(n, repr(e)[:200], flush=True)
        await asyncio.sleep(3)
    return res


async def oracle(c):
    res = {}

    async def bank(name, h, site):
        base = f"https://{h}/hcmRestApi/resources/latest"
        rows, off = [], 0
        while True:
            d = (await get(c, f"{base}/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={site},"
                              f"limit=25,offset={off},sortBy=POSTING_DATES_DESC")).json()["items"][0]
            rows += d["requisitionList"]
            off += 25
            await asyncio.sleep(0.8)
            if off >= d["TotalJobsCount"] or not d["requisitionList"] or off > 400:
                break
        out, sem = [], asyncio.Semaphore(3)

        async def one(r):
            async with sem:
                await asyncio.sleep(0.8)
                x = (await get(c, f'{base}/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id="{r["Id"]}",siteNumber={site}')).json()["items"]
            x = x[0] if x else {}
            desc = "\n".join(TXT(x.get(k)) for k in ("ExternalDescriptionStr", "ExternalResponsibilitiesStr", "ExternalQualificationsStr") if x.get(k)) or TXT(r.get("ShortDescriptionStr"))
            loc = "; ".join([r.get("PrimaryLocation") or ""] + [s.get("Name", "") for s in r.get("secondaryLocations") or []][:4])
            out.append(job(name, "oracle_recruiting", name, r["Title"], loc, desc, f"https://{h}/hcmUI/CandidateExperience/en/sites/{site}/job/{r['Id']}",
                           (r.get("PostedDate") or "")[:10], x.get("JobSchedule"), x.get("Category") or r.get("JobFamily")))

        await asyncio.gather(*(one(r) for r in rows))
        res[name] = out
        print(name, "| ads", len(rows), "| Pakistan", sum(bool(PK.search(j["location"])) for j in out), "| no text", sum(len(j["description"]) < 80 for j in out), flush=True)

    r = await asyncio.gather(*(bank(n, *v) for n, v in ORACLE.items()), return_exceptions=True)
    print([repr(x)[:200] for x in r if x])
    return res


async def sf(c):
    b = "https://careers.ke.com.pk"
    rp = robotparser.RobotFileParser()
    rp.parse((await get(c, b + "/robots.txt")).text.splitlines())
    x = (await get(c, b + "/sitemap.xml")).text
    urls = [html.unescape(u) for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", x) if "/job/" in u]

    def kj(u, t, company, src):
        ti = re.search(r'(?is)itemprop="title"[^>]*>(.*?)<', t) or re.search(r'(?is)<meta property="og:title" content="([^"]+)"', t)
        d = re.search(r'(?is)<span[^>]*class="jobdescription"[^>]*>(.*?)</span>\s*(?:</div>|<p class="job-location)', t) or re.search(r'(?is)itemprop="description"[^>]*>(.*?)<div class="applylink', t)
        lo = re.search(r'(?is)class="jobGeoLocation"[^>]*>(.*?)<', t) or re.search(r'(?is)itemprop="addressLocality" content="([^"]*)"', t)
        dt = re.search(r'(?is)itemprop="datePosted" content="([^"]*)"', t)
        return job(company, src, company, TXT(ti[1]) if ti else "", (TXT(lo[1]) if lo else "Karachi") + ", Pakistan", TXT(d[1]) if d else "", u, "", None, None, raw_date=dt[1] if dt else "")

    out = await ads(c, rp, urls[:150], "K-Electric", "successfactors", kj)
    print("K-Electric | ads", len(urls), "| read", len(out), "| no text", sum(len(j["description"]) < 80 for j in out))
    return {"K-Electric": out}


async def main(p):
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as c:
        res = await dict(workday=workday, oracle=oracle, sf=sf)[p](c)
    (ROOT / f"reports/pk_jobs/enterprise_{p}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), "utf-8")
    for v in res.values():
        for j in v[:4]:
            print("  ", j["company"], "|", j["job_title"], "|", j["location"][:70], "|", j["posted_at"], "|", len(j["description"]), j["description"][:80].replace("\n", " "))


sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(main(sys.argv[1]))
