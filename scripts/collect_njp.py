"""Collect public job pages from the National Job Portal (njp.gov.pk).

robots.txt allows everything and the terms page (read 2026-12-25) does not restrict automated reading.
Slow on purpose: 4 workers with a pause. Contact details on the page are never kept.
Usage: collect_njp.py FIRST_ID LAST_ID [old]   ("old" keeps ads from earlier years in njp_old_raw.json)
"""
import asyncio
import html
import json
import re
import sys
from pathlib import Path

import httpx

OUT = Path(__file__).resolve().parents[1] / "reports/pk_jobs/njp_raw.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; student-research-job-index)"}


def text(x):
    x = re.sub(r"(?i)<(br|/p|/li|/h\d|/tr|/div)[^>]*>", "\n", x)
    x = html.unescape(re.sub(r"<[^>]+>", " ", x)).replace("\ufffd", "'")
    return "\n".join(s for s in (re.sub(r"\s+", " ", ln).strip() for ln in x.split("\n")) if s)


def parse(t, i):
    h = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S)
    emp = re.search(r"building\.svg.*?<p[^>]*>(.*?)</p>", t, re.S)
    if not h or not emp:
        return None
    f = {text(a): text(b) for a, b in re.findall(r'<p class="text-\[12px\][^>]*>(.*?)</p>\s*<p[^>]*>(.*?)</p>', t, re.S)}
    d = re.search(r'id="job-description-container"[^>]*>(.*?)(?:id="toggle|<button|Eligibility Criteria)', t, re.S)
    flat = text(re.sub(r"<(script|style).*?</\1>", "", t, flags=re.S))
    g = lambda k: (re.search(k + r":?\s*(\d{2} \w{3} \d{4})", flat) or [None, None])[1]  # noqa: E731
    e = re.search(r"\nEligibility Criteria\n(.*?)\nApplication Deadline", flat, re.S)
    desc = text(d[1]) if d else ""
    desc = re.sub(r"(?i)[\w.+-]+@[\w-]+\.[\w.]+", "[email removed]", desc)
    desc = re.sub(r"(?:\+92|0092|\b0)[\s-]?\d{2,3}[\s-]?\d{6,8}\b", "[phone removed]", desc)
    return dict(id=i, url=f"https://njp.gov.pk/jobs/{i}", title=text(h[1]), employer=text(emp[1]), grade=f.get("Grade", ""),
                job_type=f.get("Job Type", ""), location=f.get("Location", ""), vacancies=f.get("Vacancies", ""),
                description=desc, eligibility=(e[1].replace("\nRead More", "") if e else "")[:1500], posted=g("Posted"), deadline=g("Deadline"))


async def main(a, b):
    done = {r["id"]: r for r in json.loads(OUT.read_text("utf-8"))["jobs"]} if OUT.exists() else {}
    miss, bad, todo = [], [], asyncio.Queue()
    for i in range(b, a - 1, -1):
        if i not in done:
            todo.put_nowait(i)

    def save():
        OUT.write_text(json.dumps(dict(jobs=sorted(done.values(), key=lambda r: -r["id"]), missing=len(miss), errors=bad), ensure_ascii=False, indent=1), "utf-8")

    async def work(c):
        while not todo.empty():
            i = todo.get_nowait()
            for n in range(3):
                try:
                    r = await c.get(f"https://njp.gov.pk/jobs/{i}")
                except httpx.HTTPError:
                    await asyncio.sleep(5 * (n + 1))
                    continue
                if r.status_code in (403, 429):
                    print("server asked us to stop:", r.status_code, i, flush=True)
                    while not todo.empty():
                        todo.get_nowait()
                    return
                if r.status_code == 404:
                    miss.append(i)
                elif r.status_code == 200 and (p := parse(r.text, i)):
                    done[i] = p
                else:
                    bad.append(i)
                break
            else:
                bad.append(i)
            if (len(done) + len(miss)) % 200 == 0:
                save()
                print(i, len(done), "jobs", len(miss), "absent", len(bad), "errors", flush=True)
            await asyncio.sleep(0.4)
    async with httpx.AsyncClient(headers=UA, timeout=40, follow_redirects=True, verify=False) as c:
        await asyncio.gather(*(work(c) for _ in range(4)))
    save()
    print("finished:", len(done), "jobs,", len(miss), "absent,", len(bad), "errors")


if __name__ == "__main__":
    if sys.argv[3:] == ["old"]:
        OUT = OUT.with_name("njp_old_raw.json")
    asyncio.run(main(int(sys.argv[1]), int(sys.argv[2])))
