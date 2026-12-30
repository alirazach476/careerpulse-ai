"""Read terms wording and look for official feeds/APIs on unresolved sites. Collects no jobs."""
import asyncio
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from feasibility import UA, text_of  # noqa: E402

SITES = {
    "builtin": ("https://builtin.com/companies", ["https://builtin.com/terms-of-use", "https://builtin.com/legal/terms-of-use", "https://builtin.com/robots.txt"]),
    "engineeralerts": ("https://engineeralerts.com/", ["https://engineeralerts.com/terms-and-conditions/", "https://engineeralerts.com/robots.txt"]),
    "jobbeacon": ("https://jobbeacon.app/companies", ["https://jobbeacon.app/terms", "https://jobbeacon.app/robots.txt"]),
    "sargaai": ("https://sargaai.com/", ["https://sargaai.com/robots.txt"]),
    "praxy": ("https://praxy.me/jobs/companies", ["https://praxy.me/legal/terms", "https://praxy.me/robots.txt"]),
    "nayinoukri": ("https://www.nayinoukri.com/", ["https://www.nayinoukri.com/robots.txt"]),
    "hrpostingpartner": ("https://www.hrpostingpartner.com/", ["https://www.hrpostingpartner.com/terms-and-conditions"]),
    "simplify": ("https://simplify.jobs/", ["https://simplify.jobs/terms"]),
}
KEY = re.compile(r"(?i)automated|scrap|crawl|\bbots?\b|data.mining|harvest|reproduc|republish|personal,? (and )?non-?commercial|written (consent|permission)|\bAPI\b")


async def one(c, name, home, extra):
    out = [f"\n===== {name}"]
    try:
        h = await c.get(home)
        t = re.search(r"(?is)<title[^>]*>(.*?)</title>", h.text)
        d = re.search(r'(?i)name="description" content="([^"]*)', h.text)
        out.append(f"title: {t and t[1].strip()} | {d and d[1][:200]}")
        links = {urljoin(home, x) for x in re.findall(r'href=["\']([^"\'#]+)', h.text)}
        out.append("feed/api/terms links: " + str(sorted(x for x in links if re.search(r"(?i)rss|/feed|/api|developer|terms|legal|privacy|disclaimer|usage", x))[:12]))
        extra = extra + [x for x in sorted(links) if re.search(r"(?i)/(terms|disclaimer|terms-of-use)[^/]*/?$", x) and x not in extra][:2]
    except httpx.HTTPError as e:
        out.append(type(e).__name__)
    for u in extra:
        await asyncio.sleep(1)
        try:
            r = await c.get(u)
        except httpx.HTTPError as e:
            out.append(f"{u} {type(e).__name__}")
            continue
        if u.endswith("robots.txt"):
            out.append(f"-- {u} {r.status_code}\n{r.text[:900]}")
            continue
        txt = text_of(r.text)
        out.append(f"-- {u} {r.status_code} chars={len(txt)}")
        last = -999
        for m in KEY.finditer(txt):
            if m.start() - last > 350:
                out.append("   * " + txt[max(0, m.start() - 170): m.end() + 230])
                last = m.start()
            if len(out) > 22:
                break
    return "\n".join(out)


async def main():
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as c:
        for s in await asyncio.gather(*(one(c, n, h, e) for n, (h, e) in SITES.items())):
            print(s)


asyncio.run(main())
