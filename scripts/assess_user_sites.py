"""Assess the job sites the project owner supplied on 2026-12-25 (permission check only, collects no jobs)."""
import asyncio
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from feasibility import UA, assess  # noqa: E402

SITES = """builtin https://builtin.com/companies
pathfinder https://pathfinder.pk/job-postings
speedyapply https://www.speedyapply.com/jobs
crawljobs https://www.crawljobs.com/
accaglobal https://jobs.accaglobal.com/jobs/
engineeralerts https://engineeralerts.com/
jobbeacon https://jobbeacon.app/companies
bebee https://bebee.com/pk/jobs
jobleads https://www.jobleads.com/
sargaai https://sargaai.com/career-tools?from=companies
praxy https://praxy.me/jobs/companies
jobjunction https://jobjunction.pk/
bayt https://www.bayt.com/en/pakistan/
jobstore https://www.jobstore.com/pk
nayinoukri https://www.nayinoukri.com/
landed https://www.landed.jobs/
jobrapido https://pk.jobrapido.com/
simplify https://simplify.jobs/
hrpostingpartner https://www.hrpostingpartner.com/"""


async def main() -> None:
    sem = asyncio.Semaphore(6)
    cands = [dict(id=a, name=a, group="intl_site", url=b) for a, b in (x.split() for x in SITES.splitlines())]
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        rows = await asyncio.gather(*(assess(c, x, sem) for x in cands))
    Path("reports/source_feasibility/user_sites_2026-12-25.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    for r in rows:
        print(f"{r['id']:16} home={r['home_status']} robots={r['robots_status']}/{r['robots_allows_path']} {r['robots_note']}"
              f"\n   terms={r['terms_url'] or '-'} prohibit={r['terms_prohibit_automation']}\n   > {r['terms_evidence'][:300]}")


asyncio.run(main())
