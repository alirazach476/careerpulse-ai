"""Ads behind site-specific links, and official PDF adverts, for companies from companies/*.txt. robots + terms checked per host. Usage: ... web|pdf"""
import asyncio
import html
import json
import re
import subprocess
import sys
import time
from urllib import robotparser
from urllib.parse import unquote, urljoin, urlsplit

import httpx
from collect_pk_portals import postings, scrub
from collect_user_list_sites import STRICT, WORDS
from feasibility import UA, text_of
from user_list_companies import ROOT

LINKS = {"COMSATS": r"/jobs/details\?id=\d+", "Code District": r"/job-details/\?\d+", "Intelliscence": r"intelliscence\.com/[\w-]*(engineer|manager|designer|developer|analyst|lead)[\w-]*/?$",
         "SadaPay": r"/jobs-listing/[\w-]+", "Mindbridge": r"mindbridge\.net/apply/\d+", "Turing Technologies": r"turingtechnologies\.org/career/[\w-]+", "Indrive": r"/vacancies/(?!page)[\w-]{6,}",
         "LUMS": r"job\.php\?JOB_POSTING_ID=", "GIKI": r"//giki\.edu\.pk/20\d\d/\d\d/\d\d/(faculty|job)[\w-]+", "Aga Khan University": r"job-detail\.aspx\?JobID=", "Trax Logistics": r"/careers?/[\w-]+",
         "Techlogix": r"/careers?/[\w-]{5,}", "Conrad Labs": r"conradlabs\.com/jobs?/[\w-]+", "RepairDesk": r"careers\.repairdesk\.co/[\w-]+/[\w-]+", "NUST": r"nust\.edu\.pk/event/[\w-]+"}
EXTRA = {"Aga Khan University": ["https://www.aku.edu/vacancies/pages/search-jobs.aspx?key=&loc=Pakistan"], "Conrad Labs": ["https://conradlabs.com/?post_type=awsm_job_openings"]}
PDF_OK = re.compile(r"(?i)vacanc|job|advert|career|hiring|recruit|position|faculty|manager|published-adv|/jobs/|cio")
PDF_NO = re.compile(r"(?i)application[-_ ]?form|policy|report|handbook|calendar|result|merit|syllabus|undergrad|admission|newsletter|prospectus|route|responsib|guideline|charges|fee")


async def allow(c, host_url):
    """robots parser, or None if the site's terms mention automated access."""
    b = "{0.scheme}://{0.netloc}".format(urlsplit(host_url))
    rp = robotparser.RobotFileParser()
    try:
        r = await c.get(b + "/robots.txt")
        rp.parse(r.text.splitlines() if r.status_code == 200 and "<html" not in r.text[:300].lower() else [])
    except httpx.HTTPError:
        rp.parse([])
    for p in ("/terms", "/terms-and-conditions", "/terms-of-use", "/terms-of-service"):
        await asyncio.sleep(0.6)
        try:
            r = await c.get(b + p)
        except httpx.HTTPError:
            continue
        t = text_of(r.text) if r.status_code == 200 else ""
        m = STRICT.search(t) if len(t) > 1200 else None
        if m:
            print("TERMS", b, t[max(0, m.start() - 70):m.end() + 50])
            return None
    return rp


async def web(c, lk):
    res = {}

    async def co(name, rx):
        e = next(v for v in lk.values() if v["company"] == name)
        pages = [(p["url"], p["links"]) for p in e.get("careers_pages", [])]
        host = pages[0][0] if pages else (e["web"] or [""])[0]
        rp = await allow(c, host)
        if rp is None:
            return
        for u in EXTRA.get(name, []) + [p[0] for p in pages[:3]]:  # stored link lists were cut at 250: read the list page again
            if rp.can_fetch(UA, u):
                try:
                    r = await c.get(u)
                    pages.append((u, [html.unescape(urljoin(str(r.url), x)) for x in re.findall(r'href=["\']([^"\'\s]+)', r.text)]))
                except httpx.HTTPError:
                    pass
        urls = list(dict.fromkeys(html.unescape(x) for _, ls in pages for x in ls if re.search(rx, x, re.I) and "oembed" not in x and not re.search(r"\.(css|js|png)", x)))
        out, sem, bad = [], asyncio.Semaphore(2), 0

        async def ad(u):
            nonlocal bad
            async with sem:
                await asyncio.sleep(0.9)
                try:
                    r = await c.get(u)
                except (httpx.HTTPError, httpx.InvalidURL):
                    bad += 1
                    return
            if r.status_code != 200:
                bad += 1
                return
            body = re.sub(r"(?is)<(header|nav|footer|script|style|form|noscript|svg|aside)[^>]*>.*?</\1>", " ", r.text)
            hs = [text_of(x).strip() for x in re.findall(r"(?is)<h[1-3][^>]*>(.*?)</h[1-3]>", body)]
            tt = re.search(r"(?is)<title[^>]*>(.*?)</title>", r.text)
            t = html.unescape(text_of(body)).strip()
            ld = next(postings(r.text), None)
            if ld or (len(t) > 250 and WORDS.search(t)):
                out.append(dict(url=str(u), title=(ld or {}).get("title") or "", h1=next((h for h in hs if h), ""), heads=hs[:8], title_tag=html.unescape(tt[1]).strip() if tt else "", ld=ld, text=t[:9000]))

        await asyncio.gather(*(ad(u) for u in urls[:200] if rp.can_fetch(UA, u)))
        res[name] = scrub(dict(company=name, cities=e["cities"], note=f"{len(urls)} links, {bad} failed", jobs=out))
        print(name, len(urls), "links ->", len(out), "ads", [(j["title"] or j["h1"] or j["title_tag"])[:45] for j in out[:4]], flush=True)

    await asyncio.gather(*(co(n, r) for n, r in LINKS.items()))
    return res


async def pdf(c, lk):
    res, hosts = {}, {}
    todo = []
    for e in lk.values():
        ls = e["pdfs"] + [x for p in e.get("careers_pages", []) for x in p["links"] if re.search(r"(?i)\.pdf", x)]
        ls = list(dict.fromkeys(x.split("#")[0] for x in ls if PDF_OK.search(urlsplit(x).path) and not PDF_NO.search(urlsplit(x).path)))[:12]
        todo += [(e, u) for u in ls]
    sem = asyncio.Semaphore(8)

    async def one(e, u):
        async with sem:
            h = urlsplit(u).netloc
            hosts.setdefault(h, asyncio.ensure_future(allow(c, u)))
            rp = await hosts[h]
            if rp is None or not rp.can_fetch(UA, u):
                return
            try:
                r = await c.get(u)
            except (httpx.HTTPError, httpx.InvalidURL):
                return
            if r.status_code != 200 or r.content[:4] != b"%PDF":
                return
            t = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"], input=r.content, capture_output=True, timeout=30).stdout.decode("utf-8", "replace")
            res.setdefault(e["company"], dict(company=e["company"], cities=e["cities"], jobs=[]))["jobs"].append(dict(url=u, file=unquote(u.rsplit("/", 1)[1]), text=scrub(dict(d=t))["d"][:20000]))

    await asyncio.gather(*(one(e, u) for e, u in todo))
    print(len(todo), "pdf links")
    for v in res.values():
        for j in v["jobs"]:
            print(v["company"], "|", j["file"][:80], "|", len(j["text"].strip()), "|", re.sub(r"\s+", " ", j["text"])[:130])
    return res


async def main(mode):
    lk = json.loads((ROOT / "reports/company_registry/folder_lookup.json").read_text("utf-8"))
    t0 = time.time()
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        res = await dict(web=web, pdf=pdf)[mode](c, lk)
    (ROOT / f"reports/pk_jobs/folder_{mode}_raw.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), "utf-8")
    print(round(time.time() - t0), "s")


sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(main(sys.argv[1]))
