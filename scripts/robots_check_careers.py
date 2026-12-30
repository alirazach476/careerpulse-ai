"""Check robots.txt for every careers URL in the master list. Read-only, polite (1 req/host)."""
import asyncio
import csv
import json
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

UA = "CareerPulseBot/0.1 (research project)"
async def check(client, row, sem):
    url = row["careers_url"]; p = urlparse(url); base = f"{p.scheme}://{p.netloc}"
    async with sem:
        try:
            r = await client.get(base + "/robots.txt", timeout=15)
        except Exception as e:  # noqa: BLE001
            return {**row, "robots": "unreachable", "detail": type(e).__name__}
    if r.status_code in (404, 410): return {**row, "robots": "no_robots_file_allowed", "detail": str(r.status_code)}
    if r.status_code >= 400: return {**row, "robots": "robots_error_treat_as_blocked", "detail": str(r.status_code)}
    rp = RobotFileParser(); rp.parse(r.text.splitlines())
    ok = rp.can_fetch(UA, url)
    return {**row, "robots": "allowed" if ok else "disallowed", "detail": ""}
async def main():
    rows = [r for r in csv.DictReader(open("reports/company_registry/pakistan_companies_master.csv", encoding="utf-8")) if r["careers_url"]]
    sem = asyncio.Semaphore(8)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, follow_redirects=True) as c:
        out = await asyncio.gather(*(check(c, r, sem) for r in rows))
    json.dump(out, open("reports/pk_jobs/robots_check.json", "w", encoding="utf-8"), indent=1)
    from collections import Counter
    print(Counter(o["robots"] for o in out))
asyncio.run(main())
