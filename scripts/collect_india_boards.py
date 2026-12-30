"""Real India ads from employers' public job feeds (Greenhouse, Lever, Ashby) -> data/reference/india_board_<feed>.json.

Employers: the companies in the India city lists (board id = company name) and the boards already verified in configs/boards.
Usage: collect_india_boards.py greenhouse|lever|ashby. Resumable; stops for good at repeated 429 or any 403 run."""
import asyncio
import csv
import html
import json
import re
import sys
import time

import httpx
import yaml
from collect_pk_portals import scrub
from user_list_companies import ROOT

from ingestion.core.models import html_to_text

UA = "CareerPulseBot/0.1 (research project)"
INDIA = re.compile(r"(?i)\bindia\b|bengaluru|bangalore|hyderabad(?!.*(?:sindh|pakistan))|mumbai|\bpune\b|chennai|gurgaon|gurugram|\bnoida\b|kolkata|new delhi|ahmedabad|jaipur|\bkochi\b(?!.*japan)|coimbatore|thiruvananthapuram|trivandrum|\bindore\b|chandigarh|vadodara")
SUFFIX = re.compile(r"(?i)\b(pvt|private|ltd|limited|llp|inc|llc|corp|corporation|co|company|india|the|p)\b|\(.*?\)|[.,]")
URL = {"greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs", "lever": "https://api.lever.co/v0/postings/{}?mode=json", "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}"}


def slugs(host):
    out = {}
    for b in yaml.safe_load((ROOT / f"configs/boards/{host}.yaml").read_text(encoding="utf-8"))["boards"]:
        out[b["token"].lower()] = ("verified board", b["company"])
    for r in csv.DictReader((ROOT / "reports/india_jobs/india_jobs.csv").open(encoding="utf-8-sig")):
        s = re.sub(r"[^a-z0-9]", "", SUFFIX.sub(" ", r["company"]).lower())
        if len(s) >= 4 and "confidential" not in s:
            out.setdefault(s, ("india city list", r["company"]))
    return out


def rows(host, data, company):
    for j in data if host == "lever" else data.get("jobs", []):
        if host == "greenhouse":
            loc, t, d = (j.get("location") or {}).get("name") or "", j["title"], html_to_text(html.unescape(j.get("content") or ""))
            x = dict(job_url=j["absolute_url"], posted_at=(j.get("first_published") or j.get("updated_at") or "")[:10], company=j.get("company_name") or company)
        elif host == "lever":
            c = j.get("categories", {})
            loc, t = "; ".join(c.get("allLocations") or [c.get("location") or ""]), j["text"]
            d = "\n".join([j.get("descriptionPlain") or ""] + [f"{q['text']}\n{html_to_text(q['content']) or ''}" for q in j.get("lists", [])] + [j.get("additionalPlain") or ""])
            x = dict(job_url=j["hostedUrl"], posted_at=time.strftime("%Y-%m-%d", time.gmtime(j["createdAt"] / 1000)), employment_type=c.get("commitment") or "", company=company)
        else:
            if not j.get("isListed", True):
                continue
            loc, t, d = "; ".join([j.get("location") or ""] + [s.get("location") or "" for s in j.get("secondaryLocations") or []]), j["title"], j.get("descriptionPlain") or ""
            x = dict(job_url=j["jobUrl"], posted_at=(j.get("publishedAt") or "")[:10], employment_type=j.get("employmentType") or "", company=company)
        if INDIA.search(loc):
            yield scrub(dict(job_title=t.strip(), location=loc, description=d.strip(), source=host, **x))


async def main(host):
    p = ROOT / f"data/reference/india_board_{host}.json"
    done = json.loads(p.read_text("utf-8")) if p.exists() else {}
    q = [(s, *v) for s, v in slugs(host).items() if s not in done]
    print(host, len(q), "to ask,", len(done), "done", flush=True)
    bad = [0]

    async def worker(c):
        while q and bad[0] < 6:
            s, why, co = q.pop(0)
            try:
                r = await c.get(URL[host].format(s))
                if r.status_code in (403, 429):
                    bad[0] += 1
                    await asyncio.sleep(10)
                    continue
                d = r.json() if r.status_code == 200 else None
                if d and host == "greenhouse":
                    d = (await c.get(URL[host].format(s) + "?content=true")).json() if any(INDIA.search((j.get("location") or {}).get("name") or "") for j in d["jobs"]) else {"jobs": []}
                done[s] = dict(why=why, company=co, jobs=list(rows(host, d, co))) if d else None
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
                print("  failed", s, type(e).__name__, flush=True)
            if len(done) % 400 == 0:
                p.write_text(json.dumps(done, ensure_ascii=False), "utf-8")
            await asyncio.sleep(0.15)

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as c:
        await asyncio.gather(*(worker(c) for _ in range(4)))
    p.write_text(json.dumps(done, ensure_ascii=False), "utf-8")
    hit = [v for v in done.values() if v and v["jobs"]]
    print(host, len(done), "asked | boards", sum(v is not None for v in done.values()), "| with India jobs", len(hit), "| jobs", sum(len(v["jobs"]) for v in hit), "| refusals", bad[0], "| left", len(q))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
