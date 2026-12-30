"""Check the terms of every careers site we read: the careers site's own terms page and the company's main-site terms. Writes reports/global_jobs/terms.json (resumable)."""
import asyncio
import html
import json
import re
import sys
import time
from urllib.parse import urljoin, urlsplit

import httpx
from global_career_sites import DOM, NEVER, UA, text
from global_companies import ROOT
from robots_rule import Robots

P = ROOT / "reports/global_jobs/terms.json"
BAN = re.compile(r"(?is)[^.]{0,220}\b(?:robots?\b(?! almanac)|spiders?\b|crawl(?:er|ing)?s?\b|scrap(?:e|ing|er)s?\b|data[- ]mining|automated (?:means|quer\w+|tools?|devices?|scripts?|software|program\w*))[^.]{0,220}")
ACT = re.compile(r"(?i)may not|must not|not (?:to )?(?:use|access|include|engage)|prohibit|agree(?:d)? not|without (?:our|the|prior|express)|unauthori[sz]ed|refrain|use any|engage in|you will not|shall not")


async def check(c, n, v):
    host = v["host"]
    parts = host.split(".")
    dom = DOM.get(n) or ".".join(parts[-3:] if parts[-2] in ("co", "com") else parts[-2:])
    links, notes = [t for t in v.get("terms") or []], []
    for b in dict.fromkeys((f"https://{host}/", f"https://www.{dom}/")):
        try:
            rb, _ = await text(c, f"https://{urlsplit(b).netloc}/robots.txt")
            if not Robots(rb).can_fetch(UA, b):
                continue
            t, fu = await text(c, b, 4_000_000)
        except (PermissionError, httpx.HTTPError, OSError, ValueError) as e:
            notes.append(f"{b} {str(e) or type(e).__name__}"[:80])
            continue
        for href, lab in re.findall(r'(?is)<a\b[^>]*?href=["\']([^"\'#]+)["\'][^>]*>(.{0,150}?)</a>', t or ""):
            if re.search(r"(?i)terms|conditions|legal", href + re.sub("<.*?>", "", lab)) and not re.search(r"(?i)privacy|cookie|sale|credit|return|policies\.google", href):
                links.append(urljoin(fu, html.unescape(href)))
    read, bans = [], []
    for u in list(dict.fromkeys(links))[:4]:
        if NEVER.search(u) or not u.startswith("http") or "policies.google" in u:
            continue
        try:
            x, _ = await text(c, u, 3_000_000)
        except (PermissionError, httpx.HTTPError, OSError, ValueError) as e:
            notes.append(f"{u[:80]} {str(e) or type(e).__name__}")
            continue
        x = re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html.unescape(x or ""))))
        read.append(u[:120])
        bans += [m[0].strip() for m in BAN.finditer(x) if ACT.search(m[0])][:2]
    return dict(host=host, read=read, bans=bans, notes=notes)


async def main(secs):
    st = json.loads(P.read_text("utf-8")) if P.exists() else {}
    src = dict(json.loads((ROOT / "reports/global_jobs/career_sites.json").read_text("utf-8")))
    for k, v in json.loads((ROOT / "reports/global_jobs/ats_hosts.json").read_text("utf-8")).items():
        if v.get("jobs"):
            src[k.split("|")[0]] = v
    end, sem = time.time() + secs, asyncio.Semaphore(20)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=httpx.Timeout(15, connect=8), follow_redirects=True) as c:
        async def one(n, v):
            async with sem:
                if time.time() < end:
                    try:
                        st[n] = await asyncio.wait_for(check(c, n, v), 50)
                    except (TimeoutError, httpx.InvalidURL) as e:
                        st[n] = dict(host=v["host"], read=[], bans=[], notes=[type(e).__name__])
        await asyncio.gather(*(one(n, v) for n, v in src.items() if v.get("jobs") and st.get(n, {}).get("host") != v["host"]))
    P.write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")
    print("checked", len(st), "| ban wording", sum(bool(v["bans"]) for v in st.values()), "| nothing readable", sum(not v["read"] for v in st.values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(int(sys.argv[1])))
