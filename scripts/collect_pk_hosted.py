"""Pakistan jobs from hosted career sites (Zoho Recruit, JazzHR, Recruitee, Teamtailor) + boards linked from verified company sites. Resumable."""
import asyncio
import html
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import httpx
import yaml
from collect_pk_boards import FN, PK, ROOT, UA, job
from collect_pk_portals import postings

from ingestion.core.models import html_to_text

OUT = ROOT / "reports/pk_jobs/hosted_raw.json"
TXT = lambda s: html_to_text(html.unescape(s or "")) or ""  # noqa: E731


async def page(c, u):
    r = await c.get(u)
    if r.status_code in (403, 429):
        raise RuntimeError(str(r.status_code))
    r.raise_for_status()
    return r


def zoho_desc(page_html):
    """Zoho puts the ad text in a JS string holding JSON: decode the JS escapes, then the JSON string."""
    m = re.search(r"\\x22Job_Description\\x22:(\\x22.*?(?<!\\\\)\\x22)(?=,\\x22|\\x7D|\})", page_html, re.S)
    if not m:
        return ""
    js = re.sub(r"\\(x([0-9a-fA-F]{2})|u([0-9a-fA-F]{4})|(.))", lambda g: chr(int(g[2] or g[3], 16)) if g[2] or g[3] else g[4], m[1], flags=re.S)
    try:
        return TXT(json.loads(js, strict=False))
    except ValueError:
        return ""


async def zoho(c, t):
    r = await page(c, f"https://{t}.zohorecruit.com/jobs/Careers")
    name = re.search(r'property="og:title" content="(?:Jobs at )?([^"]+)"', r.text) or re.search(r"<title>\s*(?:Jobs at )?([^<]+)", r.text)
    name = html.unescape(name[1]).strip() if name else t
    rows = next((json.loads(html.unescape(m)) for m in re.findall(r'value="(\[\{[^"]*?Posting_Title[^"]*\])"', r.text)
                 if '"Job_Opening_Name"' in html.unescape(m) and '"layouts"' not in html.unescape(m)), [])
    out, sem = [], asyncio.Semaphore(2)

    async def one(j):
        loc = ", ".join(dict.fromkeys(x for x in (j.get("City"), j.get("State"), j.get("Country")) if x))
        title = j.get("Posting_Title") or j.get("Job_Opening_Name") or ""
        if not PK.search(f"{loc} {title}"):
            return
        url = f"https://{t}.zohorecruit.com/jobs/Careers/{j['id']}"
        desc = TXT(j.get("Job_Description"))
        posted = j.get("Date_Opened")
        if len(desc) < 80:
            async with sem:
                await asyncio.sleep(1)
                q = await page(c, url)
            ld = next(postings(q.text), None) or {}
            desc, posted = TXT(ld.get("description")) or zoho_desc(q.text), posted or ld.get("datePosted")
        out.append(job(t, "zohorecruit", name, title, loc, desc, url, posted, j.get("Job_Type"), j.get("Industry")))

    await asyncio.gather(*(one(j) for j in rows))
    return len(rows), out


async def jazzhr(c, t):
    r = await page(c, f"https://{t}.applytojob.com/apply")
    links = list(dict.fromkeys(re.findall(rf"https?://{t}\.applytojob\.com/apply/\w{{6,}}/[^\"'?#\s]+", r.text)))
    out, sem = [], asyncio.Semaphore(3)

    async def one(u):
        i = r.text.find(u)
        row = [html.unescape(x.strip()) for x in re.sub(r"<[^>]+>", "\n", r.text[i + len(u) + 2:i + 900]).split("\n") if x.strip()]
        if len(row) < 2 or not PK.search(f"{row[0]} {row[1]}"):  # list page already shows the location
            return
        async with sem:
            await asyncio.sleep(1)
            q = await page(c, u)
        ld = next(postings(q.text), None) or {}
        d = re.search(r'(?is)<div[^>]*id="job-description"[^>]*>(.*?)(?=<div[^>]*id="job-app|<form|<footer)', q.text)
        name = (ld.get("hiringOrganization") or {}).get("name") or (re.search(r"<title>[^<]*? - ([^<-]+?) - Career Page", q.text) or [None, t])[1]
        out.append(job(t, "jazzhr", html.unescape(name), row[0], row[1], TXT(ld.get("description")) or TXT(d and d[1]), u,
                       (ld.get("datePosted") or "")[:10], ld.get("employmentType")))

    await asyncio.gather(*(one(u) for u in links))
    return len(links), out


async def recruitee(c, t):
    d = (await page(c, f"https://{t}.recruitee.com/api/offers/")).json()["offers"]
    out = []
    for j in d:
        locs = [", ".join(x for x in (q.get("city"), q.get("state"), q.get("country")) if x) for q in j.get("locations") or []] or [j.get("location") or ""]
        if PK.search("; ".join(locs) + " " + j["title"]):
            out.append(job(t, "recruitee", j["company_name"], j["title"], "; ".join(x for x in locs if PK.search(x)) or locs[0],
                           TXT(j.get("description")) + "\n" + TXT(j.get("requirements")), j["careers_url"], (j.get("published_at") or "")[:10],
                           j.get("employment_type_code"), j.get("department")))
    return len(d), out


async def teamtailor(c, t):
    ch = ET.fromstring((await page(c, f"https://{t}.teamtailor.com/jobs.rss")).text).find("channel")
    ns = {"tt": "https://teamtailor.com/locations"}
    out = []
    for i in ch.findall("item"):
        locs = [", ".join(x for x in (q.findtext("tt:city", "", ns), q.findtext("tt:country", "", ns)) if x) for q in i.iterfind(".//tt:location", ns)]
        if PK.search("; ".join(locs) + " " + (i.findtext("title") or "")):
            out.append(job(t, "teamtailor", ch.findtext("title"), i.findtext("title"), "; ".join(locs), TXT(i.findtext("description")), i.findtext("link"),
                           parsedate_to_datetime(i.findtext("pubDate")).date(), None, i.findtext("tt:department", "", ns)))
    return len(ch.findall("item")), out


HOSTED = dict(zoho=zoho, jazzhr=jazzhr, recruitee=recruitee, teamtailor=teamtailor)


def targets():
    b = {k: list(v) for k, v in yaml.safe_load((ROOT / "configs/boards/pk_hosted_boards.yaml").read_text("utf-8")).items()}
    old = yaml.safe_load((ROOT / "configs/boards/pk_search_found.yaml").read_text("utf-8"))
    lk = ROOT / "reports/company_registry/user_list_lookup.json"
    for e in json.loads(lk.read_text("utf-8")).values() if lk.exists() else []:
        for x in e.get("boards", []):
            p, t = x.split("/", 1)
            if (p in HOSTED or p in FN) and t not in b.setdefault(p, []) and t not in old.get(p, []):
                b[p].append(t)
    b["jazzhr"] = [x for x in b["jazzhr"] if x not in ("10pearls", "venturedive")]  # already read by collect_company_sites.py
    return b


async def main():
    global OUT
    only = sys.argv[1:]  # providers to run; they get their own output file so two runs never write the same one
    if only:
        OUT = OUT.with_name(f"hosted_raw_{'_'.join(only)}.json")
    st = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    end = time.time() + 400

    async def prov(c, p, ts):
        for t in ts:
            if f"{p}/{t}" in st or time.time() > end:
                continue
            try:
                n, jobs = await (HOSTED[p] if p in HOSTED else FN[p][0])(c, t)
                st[f"{p}/{t}"] = {"board_total": n, "jobs": jobs}
                print(f"{p}/{t}: {len(jobs)} Pakistan / {n}", flush=True)
                OUT.write_text(json.dumps(st, indent=1, ensure_ascii=False), "utf-8")
            except RuntimeError as e:
                print(p, t, "refused", e)
                if "429" in str(e):
                    return
            except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError, ET.ParseError) as e:
                print(p, t, "FAILED", type(e).__name__, str(e)[:80])
            await asyncio.sleep(1)

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=40, follow_redirects=True) as c:
        await asyncio.gather(*(prov(c, p, ts) for p, ts in targets().items() if not only or p in only))
    OUT.write_text(json.dumps(st, indent=1, ensure_ascii=False), "utf-8")
    print("TOTAL", sum(len(v["jobs"]) for v in st.values()), "short desc", sum(len(j["description"] or "") < 80 for v in st.values() for j in v["jobs"]))


sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(main())
