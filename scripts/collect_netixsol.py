"""Netixsol careers (terms explicitly welcome robots-compliant automated access, read 2026-12-25).
Appends real jobs to reports/pk_jobs/careers_site_jobs.json. Skills = fixed-vocabulary terms literally in the text."""
import asyncio
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from feasibility import UA, text_of  # noqa: E402
from skills_vocab import skills  # noqa: E402

BASE = "https://www.netixsol.com"
async def main():
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        h = (await c.get(BASE + "/careers")).text
        paths = sorted(set(re.findall(r'href=["\'](/careers/[a-z0-9-]+)["\']', h)))
        out = []
        for p in paths:
            await asyncio.sleep(2)
            r = await c.get(BASE + p)
            if r.status_code != 200: continue
            t = text_of(re.sub(r"(?is)<(header|nav|footer)[^>]*>.*?</\1>", " ", r.text))
            title = html.unescape(re.sub(r"<[^>]+>", "", re.search(r"(?is)<h1[^>]*>(.*?)</h1>", r.text)[1]).strip())
            i = t.find("About the role"); j = t.find("Apply with the form")
            desc = t[i:j].strip() if i >= 0 else ""
            meta = {k: (re.search(rf"{k} (.+?) (?:Team|Location|Workplace|Type|Posted|About)\b", t) or [None, ""])[1] for k in ("Team", "Location", "Workplace", "Type")}
            posted = (re.search(r"Posted ([A-Z][a-z]+ \d{1,2}, \d{4})", t) or [None, None])[1]
            out.append({"company": "Netixsol", "in_master_list": True, "industry": "it_software", "job_title": title, "location": meta["Location"],
                        "department": meta["Team"], "employment_type": meta["Type"], "workplace": meta["Workplace"],
                        "skills_mentioned": "; ".join(skills(desc + " " + title)), "description": desc, "posted_at": posted,
                        "job_url": BASE + p, "source": "netixsol_careers_page", "collected_on": str(date.today())})
    f = Path("reports/pk_jobs/careers_site_jobs.json")
    old = [x for x in (json.loads(f.read_text("utf-8")) if f.exists() else []) if x["company"] != "Netixsol"]
    f.write_text(json.dumps(old + out, indent=1, ensure_ascii=False), "utf-8")
    for o in out: print(o["job_title"], "|", o["location"], "|", o["department"], "|", o["posted_at"], "| desc", len(o["description"]), "| skills:", o["skills_mentioned"])
asyncio.run(main())
