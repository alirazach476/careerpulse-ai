"""Real ads for companies named in companies/*.txt: open each company's own careers page (links from the files + master list). Resumable.
Output has the same shape as user_list_lookup.json so collect_user_list_sites.co() can read the ads."""
import asyncio
import csv
import glob
import json
import os
import re
import sys
import time
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

import httpx
from feasibility import UA, text_of
from user_list_companies import ROOT, key
from user_list_find import ATS, CAR, get

OUT = ROOT / "reports/company_registry/folder_lookup.json"
THIRD = re.compile(r"google\.|openai|linkedin|indeed|glassdoor|rozee|chatgpt|facebook|instagram|youtube|builtin|whatjobs|bebee|careerjoin|jobs\.com\.pk|dailyads|scribd|tradingview|"
                   r"wikipedia|propakistani|crunchbase|psx\.com|ilmkidunya|eduvision|itjobsin|khanewal|pakistanjobs|jang\.com|pasha\.org|speedinvest|ctfassets|clappakistan|pakistantoday|"
                   r"careers-page\.com|simplicant|breezy|bamboohr|workable|applytojob|zohorecruit|smartrecruiters|restofworld|techcrunch|yourstory|dawn\.com|njp\.gov|play\.google|apps\.apple|github")
CITY = re.compile(r"(?i)\b(karachi|lahore|islamabad|rawalpindi|peshawar|faisalabad|multan|sialkot|quetta|gujranwala|hyderabad|topi|jamshoro)\b")
SKIPB = ("www", "api", "embed", "apply", "app", "careers", "static", "assets", "j", "jobs", "resources", "help")


def load():
    mast = {key(r["company"]): r for r in csv.DictReader(open(ROOT / "reports/company_registry/pakistan_companies_master.csv", encoding="utf-8-sig"))}
    out = {}
    for f in sorted(glob.glob(str(ROOT / "companies/*.txt"))):
        n = os.path.basename(f)[:-4]
        t = open(f, encoding="utf-8", errors="replace").read()
        us = list(dict.fromkeys(re.sub(r"[?&]utm_source=chatgpt\.com", "", u).rstrip(".,") for u in re.findall(r'https?://[^\s)\\\]>"]+', t)))
        m = mast.get(key(n), {})
        own = [u for u in us if not THIRD.search(u)]
        car = [u for u in [m.get("careers_url") or ""] + own if u and CAR.search(u) and not THIRD.search(u)]
        web = [m["website"]] if m.get("website") else [f"{urlsplit(u).scheme}://{urlsplit(u).netloc}/" for u in own[:1]]
        c = CITY.search(t)
        out[key(n)] = dict(company=n, cities=[c[1].title()] if c else [], careers=list(dict.fromkeys(car))[:4], web=web,
                           pdfs=[u for u in own if re.search(r"(?i)\.pdf", u)])
    return out


async def look(c, e):
    res = dict(e, status="no official link known", boards=[])
    starts, robots = list(e["careers"]), {}

    async def allowed(u):
        o = "{0.scheme}://{0.netloc}".format(urlsplit(u))
        if o not in robots:
            r = await get(c, o + "/robots.txt")
            rp = robotparser.RobotFileParser()
            rp.parse(r.text.splitlines() if r is not None and r.status_code == 200 and "<html" not in r.text[:300].lower() else [])
            robots[o] = rp
        return robots[o].can_fetch(UA, u)

    if not starts:
        for w in e["web"]:
            if not await allowed(w):
                res["status"] = "robots.txt disallows"
                continue
            r = await get(c, w)
            res["status"] = "site did not answer" if r is None else f"HTTP {r.status_code}"
            if r is not None and r.status_code == 200:
                res.update(status="no careers link on site", website=str(r.url))
                h = urlsplit(str(r.url)).netloc.removeprefix("www.")
                ls = [urljoin(str(r.url), x) for x in re.findall(r'href=["\']([^"\'#\s]+)', r.text)]
                starts = sorted({x for x in ls if CAR.search(x) and h in urlsplit(x).netloc}, key=len)[:3]
                res["boards"] += [f"{p.rstrip('2')}/{m}" for p, x in ATS.items() for m in re.findall(x, r.text)]
    seen = set()
    for u in starts:
        if u in seen or re.search(r"(?i)\.pdf", u):
            continue
        seen.add(u)
        if not await allowed(u):
            res["status"] = "robots.txt disallows"
            continue
        q = await get(c, u)
        await asyncio.sleep(0.7)
        if q is None or q.status_code != 200:
            if not res.get("careers_pages"):
                res["status"] = "site did not answer" if q is None else f"HTTP {q.status_code}"
            continue
        res.update(status="verified", website="{0.scheme}://{0.netloc}/".format(urlsplit(str(q.url))))
        ls = list(dict.fromkeys(urljoin(str(q.url), x) for x in re.findall(r'href=["\']([^"\'#\s]+)', q.text)))
        t = text_of(q.text)
        res.setdefault("careers_pages", []).append(dict(url=str(q.url), chars=len(t), ld="JobPosting" in q.text, text=t[:15000], links=[x for x in ls if x.startswith("http")][:250]))
        res["boards"] += [f"{p.rstrip('2')}/{m}" for p, x in ATS.items() for m in re.findall(x, q.text)]
        res["boards"] += [f"other/{x}" for x in ls if re.search(r"myworkdayjobs|successfactors|oraclecloud|taleo|icims|eightfold|phenom|keka|hiringplatform|flowcv|sapsf", x)][:3]
        for x in ls:  # one hop: "view openings" link on a careers landing page
            if len(starts) < 5 and x not in seen and re.search(r"(?i)open(ing|-position)|vacanc|current-?job|job-?(list|open)|all-jobs|/jobs/?$", x) and urlsplit(x).netloc == urlsplit(str(q.url)).netloc:
                starts.append(x)
    res["boards"] = sorted({b for b in res["boards"] if b.split("/", 1)[1].lower() not in SKIPB})
    return res


async def main():
    comp = load()
    st = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    sem, t0 = asyncio.Semaphore(16), time.time()

    async def one(c, k):
        async with sem:
            try:
                st[k] = await asyncio.wait_for(look(c, comp[k]), 90)
            except Exception as x:  # noqa: BLE001 - recorded per company
                st[k] = dict(comp[k], status=f"lookup error: {type(x).__name__}", boards=[])

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as c:
        await asyncio.gather(*(one(c, k) for k in comp if k not in st))
    OUT.write_text(json.dumps(st, indent=1, ensure_ascii=False), "utf-8")
    from collections import Counter
    print(round(time.time() - t0), "s", Counter(v["status"] for v in st.values()))
    for v in st.values():
        if v["boards"]:
            print(v["company"], v["boards"])
    print("pdf links", {v["company"]: len(v["pdfs"]) for v in st.values() if v["pdfs"]})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
