"""Job ads on listed companies' own verified sites. robots honoured, one request at a time per host, 1.2 s apart, max 40 ads per company.
A company is skipped if its terms mention robots/spiders/scraping/automated access at all (strict: such a mention needs a human read)."""
import asyncio
import html
import json
import re
import sys
import time
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

import httpx
from collect_pk_portals import postings, scrub
from feasibility import UA, text_of
from user_list_companies import ROOT

OUT = ROOT / "reports/pk_jobs/user_list_sites_raw.json"
LK = ROOT / "reports/company_registry/user_list_lookup.json"
STRICT = re.compile(r"(?i)\bscrap(e|ing|er)|\bcrawl|\bspiders?\b|\brobots?\b|\bbots?\b|automated (means|access|tools?|systems?|scripts?|process(es)?|quer(y|ies))\b|data[- ]mining")
JOB = re.compile(r"(?i)/(jobs?|careers?|positions?|openings?|vacanc(?:y|ies)|opportunit(?:y|ies)|job-openings?|job_listing|current-openings?)/([^?#]+?)/?$")
SKIP = re.compile(r"(?i)\.(css|js|svg|png|jpe?g|webp|ico|pdf|xml|php)|/(feed|comments|page|category|tag|apply|application|benefits|culture|life|faq|jobsform|thank)(/|$)|\$|%7B|%23|/(boston|lahore|karachi|islamabad)$")
WORDS = re.compile(r"(?i)responsibilit|requirement|qualif|experience|skills|what you.ll do|we are looking for|duties")
FAKE = re.compile(r"(?i)lorem ipsum|dolor sit amet")


async def co(c, e, sem):
    async with sem:
        host = urlsplit(e["website"]).netloc.removeprefix("www.")
        cand, lds, starts = {}, [], []
        for p in e["careers_pages"]:
            starts.append(p["url"])
            for x in p["links"]:
                m = JOB.search(urlsplit(x).path)
                if m and urlsplit(x).netloc.endswith(host) and not SKIP.search(x):
                    cand[x.split("?")[0].split("#")[0].rstrip("/")] = x.split("?")[0].split("#")[0]
        if not cand and not any(p["ld"] for p in e["careers_pages"]):
            return e, [], "no job links on careers page"
        o = urlsplit(e["website"])
        base = f"{o.scheme}://{o.netloc}"

        async def get(u):
            await asyncio.sleep(1.2)
            try:
                return await c.get(u)
            except (httpx.HTTPError, httpx.InvalidURL):
                return None

        r = await get(base + "/robots.txt")
        rp = robotparser.RobotFileParser()
        rp.parse(r.text.splitlines() if r is not None and r.status_code == 200 and "<html" not in r.text[:300].lower() else [])
        for u in dict.fromkeys([e.get("terms_url") or base + "/terms", base + "/terms-and-conditions", base + "/terms-of-use", base + "/terms-of-service"]):
            r = await get(u)
            if r is not None and r.status_code == 200:
                t = text_of(r.text)
                m = STRICT.search(t) if len(t) > 1200 else None
                if m:
                    return e, [], "terms mention automated access: ..." + t[max(0, m.start() - 80):m.end() + 60]
        out = []
        if any(p["ld"] for p in e["careers_pages"]):
            for s in dict.fromkeys(starts):
                r = await get(s)
                for ld in postings(r.text) if r is not None else []:
                    lds.append(ld)
                    out.append(dict(url=ld.get("url") or s, title=ld.get("title"), ld=ld, text=""))
        for u in list(cand.values())[:40]:
            if lds:
                break
            if not rp.can_fetch(UA, u):
                continue
            r = await get(u)
            if r is None or r.status_code != 200 or "html" not in r.headers.get("content-type", "html"):
                continue
            body = re.sub(r"(?is)<(header|nav|footer|script|style|form|noscript|svg|aside)[^>]*>.*?</\1>", " ", r.text)
            h1 = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", body)
            tt = re.search(r"(?is)<title[^>]*>(.*?)</title>", r.text)
            t = html.unescape(text_of(body)).strip()
            ld = next(postings(r.text), None)
            if FAKE.search(t) or (not ld and (len(t) < 300 or not WORDS.search(t))):
                continue
            out.append(dict(url=urljoin(u, str(r.url)), title=(ld or {}).get("title") or "", h1=text_of(h1[1]).strip() if h1 else "",
                            title_tag=html.unescape(tt[1]).strip() if tt else "", ld=ld, text=t[:9000]))
        return e, out, f"{len(cand)} job links"


async def main():
    lk = json.loads(LK.read_text("utf-8"))
    st = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    todo = [(k, e) for k, e in lk.items() if e["status"] == "verified" and e.get("careers_pages") and k not in st]
    sem, t0 = asyncio.Semaphore(14), time.time()

    async def one(c, k, e):
        try:
            _, jobs, note = await co(c, e, sem)
        except Exception as x:  # noqa: BLE001 - not stored, so it is retried next run
            print(e["company"], "ERROR", type(x).__name__)
            return
        st[k] = scrub(dict(company=e["company"], cities=e["cities"], note=note, jobs=jobs))
        OUT.write_text(json.dumps(st, indent=1, ensure_ascii=False), "utf-8")
        if jobs or "terms" in note:
            print(round(time.time() - t0), e["company"], "|", len(jobs), "|", note[:150], "|", [(j["title"] or j.get("h1") or j.get("title_tag"))[:40] for j in jobs[:6]], flush=True)

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        await asyncio.gather(*(one(c, k, e) for k, e in todo))
    print("companies", len(st), "with ads", sum(bool(v["jobs"]) for v in st.values()), "ads", sum(len(v["jobs"]) for v in st.values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
