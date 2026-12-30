"""HR Posting Partner + Nayi Noukri: public job pages, 1 request/1.5 s per site, robots honoured.
Owner go-ahead 2026-12-25 (terms do not mention automated access). Emails/phones are removed from text."""
import asyncio
import html
import json
import re
import sys
import time
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from feasibility import UA, text_of  # noqa: E402

OUT = Path("reports/pk_jobs/portal_raw.json")
BUDGET = 80
PII = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|(?<!\d)(?:\+?92|0)3\d{2}[\s-]?\d{7}(?!\d)")


def scrub(v):
    if isinstance(v, str):
        return PII.sub("[contact removed]", v)
    if isinstance(v, dict):
        return {k: scrub(x) for k, x in v.items()}
    return [scrub(x) for x in v] if isinstance(v, list) else v


def postings(page):
    for blk in re.findall(r"(?is)<script[^>]*ld\+json[^>]*>(.*?)</script>", page):
        try:
            d = json.loads(blk)
        except ValueError:
            continue
        for x in (d if isinstance(d, list) else d.get("@graph", [d])):
            if isinstance(x, dict) and x.get("@type") == "JobPosting":
                yield x


async def crawl(c, site, base, pat, seeds, done):
    rp = robotparser.RobotFileParser()
    r = await c.get(base + "/robots.txt")
    rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    queue, seen, out, bad = list(seeds), set(done), [], 0
    t0 = time.time()
    while queue and time.time() - t0 < BUDGET and bad < 5:
        u = queue.pop(0)
        if u in seen or not rp.can_fetch(UA, u):
            continue
        seen.add(u)
        await asyncio.sleep(1.5)
        try:
            r = await c.get(u)
        except httpx.HTTPError:
            bad += 1
            continue
        if r.status_code != 200:
            bad += 1
            continue
        found = re.findall(r"<loc>(.*?)</loc>", r.text) if u.endswith(".xml") else re.findall(r'href="([^"#]+)"', r.text)
        for x in found:
            x = urljoin(base, html.unescape(x))
            if re.search(pat, x) and x not in seen and x not in queue:
                queue.append(x)
        if u.endswith(".xml") or not re.search(pat, u):
            continue
        ld = next(postings(r.text), None)
        main = re.sub(r"(?is)<(header|nav|footer|script|style)[^>]*>.*?</\1>", " ", r.text)
        out.append({"site": site, "url": u, "ld": scrub(ld),
                    "text": PII.sub("[contact removed]", text_of(main))[:6000]})
    print(site, "pages", len(out), "with JobPosting", sum(bool(x["ld"]) for x in out), "left", len(queue), "errors", bad)
    return out


async def main():
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else []
    done = [x["url"] for x in old]
    h, n = "https://www.hrpostingpartner.com", "https://www.nayinoukri.com"
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        res = await asyncio.gather(
            crawl(c, "hrpostingpartner", h, r"/classified-jobs/[^/?]+$",
                  [h + "/sitemap.xml", h + "/", h + "/jobs-in-islamabad-rawalpindi"], done),
            crawl(c, "nayinoukri", n, r"nayinoukri\.com/(job\?id=\d+|jobs/[^/?]+)$", [n + "/sitemap.xml", n + "/jobs"], done))
    OUT.write_text(json.dumps(old + res[0] + res[1], indent=1, ensure_ascii=False), "utf-8")
    for s in res:
        for x in s[:3]:
            print(x["url"], json.dumps(x["ld"], ensure_ascii=False)[:900], "\n   TEXT", x["text"][:300])


if __name__ == "__main__":
    asyncio.run(main())
