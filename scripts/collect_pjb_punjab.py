"""Collect public ads from pakistanjobsbank.com (newspaper ads) and jobs.punjab.gov.pk (Punjab government portal).

Read 2026-12-25: PakistanJobsBank robots.txt only closes /cgi-bin/ and its policy page does not restrict automated reading.
The Punjab portal's robots.txt itself answers 403 (no rules readable); its public pages answer normally.
Slow on purpose: 4 workers with a pause; stops at the first 403 or 429. Contact details are never kept.
PakistanJobsBank shows the ad itself as an image: only the text the site prints (positions, places, keywords) is stored, no image.
Usage: collect_pjb_punjab.py pjb FIRST_ID LAST_ID [old] | punjab   ("old" keeps ads from earlier years in pjb_old_raw.json)
"""
import asyncio
import json
import re
import sys
from datetime import datetime

import httpx
from collect_njp import OUT as NJP
from collect_njp import UA, text

R = NJP.parent


def clean(t):
    t = re.sub(r"(?i)[\w.+-]+@[\w-]+\.[\w.]+", "[email removed]", t)
    return re.sub(r"(?:\+92|0092|\b0)[\s-]?\d{2,3}[\s-]?\d{3,8}(?:[\s-]?\d{2,5})?\b", "[phone removed]", t)


def lis(cls, t):
    m = re.search(rf'<ul class="{cls}">(.*?)</ul>', t, re.S)
    return [clean(text(x)) for x in re.findall(r"<li>(.*?)</li>", m[1], re.S)] if m else []


def parse_pjb(t, url):
    h, d = re.search(r"<h1>(.*?)</h1>", t, re.S), re.search(r'id="Contents_AdDate"[^>]*>([\d]+-\w+-\d+)', t)
    if not h or not d:
        return None
    cat = lambda k: [text(x) for x in re.findall(rf'id=JD\.MoreBy{k}\.(?!H")[^"]*">(.*?)</a>', t)]  # noqa: E731
    s = re.search(r'id="Contents_AdSourceText"[^>]*>(.*?)</a>', t, re.S)
    return dict(url=re.sub(r"(/Jobs/\d+/).*", r"\1", url), page_url=url, heading=text(h[1]), date=str(datetime.strptime(d[1], "%d-%b-%Y").date()), newspaper=text(s[1]) if s else "",
                positions=lis("Positions", t), places=lis("Locations", t), keywords=lis("Keywords", t), industry=cat("Ind"), profession=cat("Pro"), org=cat("Org"), type=cat("Type"))


def parse_punjab(t, url):
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)  # text the department hid is not part of the ad
    i = t.find("Job Description</h6>")
    if i < 0:
        return None
    side = {text(a): text(b) for a, b in re.findall(r"<tr>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*</tr>", t[:i], re.S)}
    emp = re.search(r'job_listings.*?<h3>(.*?)</h3>', t, re.S)
    body = re.split(r'(?i)<footer|id="footer"|class="modal|<script|Apply for this Job', t[i + 20:])[0]
    body = re.split(r"Important Note\s*<", body)[0]
    title = re.search(r'id="jobTitle"', t) and re.search(r'value="([^"]*)" id="jobTitle"', t)
    return dict(url=url, title=text(title[1]) if title else "", side=side, employer=text(emp[1]) if emp else "", description=clean(text(body)))


async def run(urls, parse, out, done):
    todo, stats = asyncio.Queue(), dict(absent=0, unreadable=[], stopped="")
    for u in urls:
        if u not in done:
            todo.put_nowait(u)

    def save():
        out.write_text(json.dumps(dict(jobs=list(done.values()), **stats), ensure_ascii=False, indent=1), "utf-8")

    async def work(c):
        n = 0
        while not todo.empty() and not stats["stopped"]:
            u = todo.get_nowait()
            for k in range(3):
                try:
                    r = await c.get(u)
                except httpx.HTTPError:
                    await asyncio.sleep(4 * (k + 1))
                    continue
                if r.status_code in (403, 429):
                    stats["stopped"] = f"{r.status_code} at {u}"
                elif r.status_code == 404:
                    stats["absent"] += 1
                elif r.status_code == 200 and (p := parse(r.text, str(r.url))):
                    done[u] = p
                else:
                    stats["unreadable"].append(u)
                break
            else:
                stats["unreadable"].append(u)
            n += 1
            if n % 60 == 0:
                save()
                print(len(done), "ads", stats["absent"], "absent", todo.qsize(), "left", flush=True)
            await asyncio.sleep(0.4)
    async with httpx.AsyncClient(headers=UA, timeout=40, follow_redirects=True) as c:
        await asyncio.gather(*(work(c) for _ in range(4)))
    save()
    print(out.name, len(done), "ads,", stats["absent"], "absent,", len(stats["unreadable"]), "unreadable, stopped:", stats["stopped"] or "no")


if __name__ == "__main__":
    site, out = sys.argv[1], R / f"{sys.argv[1]}{'_old' if sys.argv[4:] == ['old'] else ''}_raw.json"
    old = {j["url"]: j for j in json.loads(out.read_text("utf-8"))["jobs"]} if out.exists() else {}
    if site == "pjb":
        urls = [f"https://www.pakistanjobsbank.com/Jobs/{i}/" for i in range(int(sys.argv[3]), int(sys.argv[2]) - 1, -1)]
        asyncio.run(run(urls, parse_pjb, out, old))
    else:
        page = httpx.get("https://jobs.punjab.gov.pk/new_recruit/jobs", headers=UA, timeout=60)
        page.raise_for_status()
        lst = {}
        for row in re.findall(r"<tr>(.*?)</tr>", page.text, re.S):
            if m := re.search(r'href="(https://jobs\.punjab\.gov\.pk/new_recruit/job_detail/[^"]+)"', row):
                lst[m[1]] = {k: text(v) for k, v in re.findall(r'<td data-label="([^"]+)"[^>]*>(.*?)</td>', row, re.S) if k}
        asyncio.run(run(list(lst), parse_punjab, out, old))
        d = json.loads(out.read_text("utf-8"))
        for j in d["jobs"]:
            j["listed"] = lst.get(j["url"]) or j.get("listed")
        out.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
