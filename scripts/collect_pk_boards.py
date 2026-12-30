"""Pakistan jobs from employers' public ATS APIs (boards in configs/boards/pk_search_found.yaml). Resumable: done boards skipped."""
import asyncio
import html
import json
import re
import sys
import time
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from collect_pk_portals import scrub  # noqa: E402

from ingestion.core.models import html_to_text  # noqa: E402

UA = "CareerPulseBot/0.1 (research project)"
OUT = ROOT / "reports/pk_jobs/boards_raw.json"
PK = re.compile(r"(?i)\b(pakistan|karachi|lahore|islamabad|rawalpindi|peshawar|faisalabad|multan|sialkot|quetta|gujranwala)\b|\(PK\)")


def job(board, prov, company, title, loc, desc, url, posted=None, etype=None, dept=None, **kw):
    return scrub(dict(company=company, job_title=title, location=loc, description=desc, job_url=url, posted_at=str(posted or ""),
                employment_type=etype or "", department=dept or "", source=prov, board=board, **kw))


async def js(c, url):
    r = await c.get(url)
    if r.status_code == 429:
        raise RuntimeError("429")
    r.raise_for_status()
    return r.json()


async def workable(c, t):
    d = await js(c, f"https://apply.workable.com/api/v1/widget/accounts/{t}?details=true")
    out = []
    for j in d.get("jobs", []):
        locs = [", ".join(x for x in (q.get("city"), q.get("region"), q.get("country")) if x) for q in j.get("locations") or [j]]
        pk = [x for x in locs if PK.search(x)]
        if pk:
            out.append(job(t, "workable", d["name"], j["title"], "; ".join(pk), html_to_text(j.get("description") or ""),
                           j["url"], j.get("published_on"), j.get("employment_type"), j.get("department")))
    return len(d.get("jobs", [])), out


async def lever(c, t):
    d = await js(c, f"https://api.lever.co/v0/postings/{t}?mode=json")
    out = []
    for j in d:
        cat = j.get("categories", {})
        locs = cat.get("allLocations") or [cat.get("location") or ""]
        if PK.search("; ".join(locs) + " " + j["text"]) or j.get("country") == "PK":
            desc = "\n".join([j.get("descriptionPlain") or ""] + [x["text"] + "\n" + (html_to_text(x["content"]) or "") for x in j.get("lists", [])]
                             + [j.get("additionalPlain") or ""])
            out.append(job(t, "lever", None, j["text"], "; ".join(locs), desc, j["hostedUrl"],
                           time.strftime("%Y-%m-%d", time.gmtime(j["createdAt"] / 1000)), cat.get("commitment"), cat.get("team")))
    return len(d), out


async def greenhouse(c, t):
    name = (await js(c, f"https://boards-api.greenhouse.io/v1/boards/{t}"))["name"]
    d = (await js(c, f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs?content=true"))["jobs"]
    return len(d), [job(t, "greenhouse", name, j["title"], j["location"]["name"], html_to_text(html.unescape(j.get("content") or "")),
                        j["absolute_url"], (j.get("first_published") or j.get("updated_at") or "")[:10], None,
                        ", ".join(x["name"] for x in j.get("departments", [])))
                    for j in d if PK.search(j["location"]["name"] + " " + " ".join(o["name"] + " " + (o.get("location") or "") for o in j.get("offices", [])))]


async def ashby(c, t):
    d = (await js(c, f"https://api.ashbyhq.com/posting-api/job-board/{t}"))["jobs"]
    out = []
    for j in d:
        locs = [j.get("location") or ""] + [x.get("location") or "" for x in j.get("secondaryLocations") or []]
        country = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry") or ""
        if PK.search("; ".join(locs) + " " + country):
            out.append(job(t, "ashby", None, j["title"], "; ".join(locs), j.get("descriptionPlain") or "", j["jobUrl"],
                           (j.get("publishedAt") or "")[:10], j.get("employmentType"), j.get("department")))
    return len(d), out


async def smartrecruiters(c, t):
    base = f"https://api.smartrecruiters.com/v1/companies/{t}/postings"
    d = await js(c, f"{base}?country=pk&limit=100")
    out = []
    for p in d["content"][:40]:
        await asyncio.sleep(0.3)
        j = await js(c, f"{base}/{p['id']}")
        sec = (j.get("jobAd") or {}).get("sections") or {}
        desc = "\n".join((html_to_text(s.get("text") or "") or "") for k, s in sec.items() if k != "companyDescription" and isinstance(s, dict))
        out.append(job(t, "smartrecruiters", p["company"]["name"], p["name"], p["location"].get("fullLocation") or p["location"].get("city"),
                       desc, j.get("postingUrl") or f"https://jobs.smartrecruiters.com/{t}/{p['id']}", p["releasedDate"][:10],
                       (p.get("typeOfEmployment") or {}).get("label"), (p.get("department") or {}).get("label")))
    return d["totalFound"], out


FN = dict(workable=(workable, 2.5), lever=(lever, 0.7), greenhouse=(greenhouse, 0.7), ashby=(ashby, 0.7), smartrecruiters=(smartrecruiters, 0.4))


async def main():
    boards = yaml.safe_load((ROOT / "configs/boards/pk_search_found.yaml").read_text("utf-8"))
    state = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    deadline = time.time() + 90

    async def provider(c, prov):
        fn, delay = FN[prov]
        for t in boards.get(prov, []):
            key = f"{prov}/{t}"
            if key in state or time.time() > deadline:
                continue
            try:
                n, jobs = await fn(c, t)
                state[key] = {"board_total": n, "jobs": jobs}
                print(f"{key}: {len(jobs)} Pakistan / {n}")
            except RuntimeError:
                print(prov, "rate limited - stopping")
                return
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
                print(key, "FAILED", type(e).__name__, str(e)[:90])
            await asyncio.sleep(delay)

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as c:
        await asyncio.gather(*(provider(c, p) for p in FN))
    OUT.write_text(json.dumps(state, indent=1, ensure_ascii=False), "utf-8")
    print("TOTAL Pakistan jobs", sum(len(v["jobs"]) for v in state.values()), "boards", len(state))


if __name__ == "__main__":
    asyncio.run(main())
