"""Job ads of government institutions from ilmkidunya.com (post table: name, seats, qualification, grade, closing date).

Read 2026-12-25: robots.txt allows /jobs/ (only ?q= and account pages are closed); no page found that restricts automated reading.
2 workers with a pause; stops at the first 403 or 429. Contact details are never kept.
Usage: collect_ilmkidunya.py index            -> ilm_index.json (employers the site lists)
       collect_ilmkidunya.py ads PICKED.json  -> ilm_raw.json; PICKED = {institution: [employer page path, ...]}
"""
import asyncio
import html
import json
import re
import sys
from datetime import datetime

import httpx
from collect_njp import OUT as NJP
from collect_njp import UA, text
from collect_pjb_punjab import clean

R, SITE, PER = NJP.parent, "https://www.ilmkidunya.com", 5
day = lambda s: str(datetime.strptime(s, "%d-%b-%Y").date()) if s else ""  # noqa: E731


def links(t):
    out = {}
    for a, b in re.findall(r'<a[^>]*href="(?:https://www\.ilmkidunya\.com)?(/jobs/[^"?#]+)"[^>]*>(.*?)</a>', t, re.S):
        out.setdefault(html.unescape(a), " ".join(text(b).split()))
    return out


def parse(t, url):
    t = re.sub(r"<!--.*?-->|<(script|style).*?</\1>", "", t, flags=re.S)
    flat = " ".join(text(t).split())
    g = lambda k, v=r"\d\d-\w{3}-\d{4}": (re.search(k + r":\s*(" + v + ")", flat) or ["", ""])[1]  # noqa: E731
    rows = [[" ".join(text(c).split()) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)] for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)]
    posts = [dict(post=c[1], seats=c[2], qualification=c[3], other=clean(" ".join(c[4:]))) for c in rows if len(c) >= 4 and c[0].isdigit()]
    body = re.search(r"last application date of \d\d-\w{3}-\d{4}\.(.*?)(?:More Jobs for|A vibrant community)", flat, re.S)
    emp = re.search(r"Details of Job Advertisement by (.*?) \d\d-\w{3}-\d{4}", flat)
    return dict(url=url, employer=emp[1] if emp else "", posted=day(g("Job Ad Date")), closes=day(g("Last Date to Apply")), place=g("Location", r".*?(?= Job Status)"),
                kind=g("Job Type", r".*?(?= Location)"), posts=posts, text=clean(body[1].strip())[:6000] if body else "") if posts else None


async def main(mode, arg=None):
    stop = []
    async with httpx.AsyncClient(headers=UA, timeout=60, follow_redirects=True) as c:
        gate = asyncio.Semaphore(2)

        async def get(p):
            async with gate:
                for k in range(3):
                    if stop:
                        return ""
                    try:
                        r = await c.get(SITE + p)
                    except httpx.HTTPError:
                        await asyncio.sleep(4 * (k + 1))
                        continue
                    if r.status_code in (403, 429):
                        stop.append(f"{r.status_code} {p}")
                    await asyncio.sleep(0.5)
                    return r.text if r.status_code == 200 else ""
                return ""
        if mode == "index":
            ix = links(await get("/jobs/company-wise-jobs"))
            (R / "ilm_index.json").write_text(json.dumps(ix, ensure_ascii=False, indent=0), "utf-8")
            return print(len(ix), "links", stop)
        picked = json.loads(open(arg, encoding="utf-8").read())
        out = R / "ilm_raw.json"
        done = {j["url"]: j for j in json.loads(out.read_text("utf-8"))["jobs"]} if out.exists() else {}

        async def one(inst, pages):
            seen = {}
            for p in pages:
                slug, t = p.rsplit("/", 1)[1], await get(p)
                for a in links(t):
                    m = re.search(r"-(\d{4,})$", a)
                    if m and slug[:40].rstrip("-") in a:
                        seen[int(m[1])] = a
            n, ads = 0, set()
            for i in sorted(seen, reverse=True):  # newest first; several links can lead to the same ad
                if n >= 12 or len(ads) >= PER:
                    break
                n += 1
                u = SITE + seen[i]
                j = done.get(u) or parse(await get(seen[i]), u)
                if j:
                    j["institution"], done[u] = inst, j
                    ads.add((j["posted"], tuple(x["post"] for x in j["posts"])))
            return bool(ads)
        r = await asyncio.gather(*(one(i, p) for i, p in picked.items()))
        out.write_text(json.dumps(dict(jobs=list(done.values()), stopped=stop), ensure_ascii=False, indent=1), "utf-8")
        print(sum(r), "of", len(picked), "institutions with ads;", len(done), "ads; stopped:", stop or "no")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
