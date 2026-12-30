"""Public job pages on employers' own careers sites. robots.txt honoured, 1 request/1.5 s per host, max 30 pages per company.
Only companies whose terms do not forbid automated access (reports/pk_jobs/careers_probe.json)."""
import asyncio
import json
import re
import sys
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from collect_pk_portals import postings, scrub  # noqa: E402
from feasibility import UA, text_of  # noqa: E402

# company: (listing pages, regex a job-detail URL must match)
SITES = {
    "HR POD": (["https://hr-pod-hiring-talent-globally.careers-page.com/", "https://hr-pod-hiring-talent-globally.careers-page.com/jobs"],
               r"/jobs/[0-9a-f-]{36}$"),
    "Leading Edge": (["https://www.careers-page.com/leading-edge"], r"/leading-edge/job/\w+$"),
    "10Pearls": (["https://10pearls.applytojob.com/apply"], r"/apply/\w{6,}/[^/]+$"),
    "Tkxel": (["https://careers.tkxel.com/jobs/"], r"/(jobs?|openings?)/[^/]+/?$"),
    "SadaPay": (["https://sadapay.pk/careers"], r"/jobs-listing/[^/]+$"),
    "Folio3": (["https://www.folio3.com/careers"], r"/careers/[^/]+$"),
    "Devbox": (["https://devbox.co/career/"], r"/job/[^/]+/$"),
    "Conrad Labs": (["https://conradlabs.com/careers"], r"/jobs/[^/]+$"),
    "Techlogix": (["https://www.techlogix.com/careers/", "https://www.techlogix.com/careers/lahore", "https://www.techlogix.com/careers/karachi",
                   "https://www.techlogix.com/careers/islamabad"], r"/careers/[^/]+/[^/]+$"),
    "Wamo Labs": (["https://www.wamolabs.com/careers"], r"/careers/(?!benefits|career-paths|culture|early-careers)[^/]+$"),
    "Zong": (["https://www.zong.com.pk/careers"], r"/careers/[^/]*(trainee|executive|manager|engineer)[^/]*$"),
    "VentureDive": (["https://venturedive.applytojob.com/apply"], r"/apply/\w{6,}/[^/]+$"),
    "Mindstorm Studios": (["https://mindstormstudios.simplicant.com/jobs/board"], r"/jobs/\d+[^/]*/detail$"),
    "Gigalabs": (["https://gigalabs-private-ltd.careers-page.com"], r"/jobs/[0-9a-f-]{36}$"),
    "CarbonTeq": (["https://www.carbonteq.com/careers"], r"/careers/(?!favicon)[^/.]+$"),
}


async def site(c, name, starts, pat):
    host = urlsplit(starts[0])
    base = f"{host.scheme}://{host.netloc}"
    out, note = [], ""
    try:
        r = await c.get(base + "/robots.txt")
        rp = robotparser.RobotFileParser()
        rp.parse(r.text.splitlines() if r.status_code == 200 and "<html" not in r.text[:300].lower() else [])
        links = {}
        for s in starts:
            if not rp.can_fetch(UA, s):
                return name, [], "robots disallows"
            await asyncio.sleep(1.5)
            r = await c.get(s)
            for x in re.findall(r'href=["\']([^"\'#?]+)', r.text):
                x = urljoin(str(r.url), x)
                if urlsplit(x).netloc == host.netloc and re.search(pat, x):
                    links[x] = 1
        for u in list(links)[:60]:
            if not rp.can_fetch(UA, u):
                note = "some disallowed"
                continue
            await asyncio.sleep(1.5)
            r = await c.get(u)
            if r.status_code != 200:
                continue
            body = re.sub(r"(?is)<(header|nav|footer|script|style|form)[^>]*>.*?</\1>", " ", r.text)
            h1 = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", r.text)
            t = re.search(r"(?is)<title[^>]*>(.*?)</title>", r.text)
            out.append(scrub({"company": name, "url": u, "h1": text_of(h1[1]).strip() if h1 else "", "title_tag": t[1].strip() if t else "",
                              "ld": next(postings(r.text), None), "text": text_of(body).strip()[:9000]}))
    except httpx.HTTPError as e:
        note = type(e).__name__
    return name, out, note


async def main():
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        res = await asyncio.gather(*(site(c, k, *v) for k, v in SITES.items() if not sys.argv[1:] or k in sys.argv[1:]))
    p = Path("reports/pk_jobs/company_sites_raw.json")
    new = [x for _, o, _ in res for x in o]
    old = json.loads(p.read_text("utf-8")) if p.exists() else []
    p.write_text(json.dumps([x for x in old if x["url"] not in {y["url"] for y in new}] + new, indent=1, ensure_ascii=False), "utf-8")
    for n, o, note in res:
        print(f"== {n}: {len(o)} pages {note}")
        for x in o:
            print("   ", x["h1"][:70], "|", x["url"][-60:], "| ld", bool(x["ld"]), "| chars", len(x["text"]))


asyncio.run(main())
