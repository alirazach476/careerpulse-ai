"""Probe company careers pages: terms heuristic + what job data is extractable. 1-3 requests per company."""
import asyncio
import csv
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from feasibility import UA, scan_terms, text_of  # noqa: E402

IT = {"software","it_software","ai","data","cloud","fintech","healthtech","multinational","games","edtech","ecommerce","telecom","security"}
JOBLINK = re.compile(r"(?i)/(jobs?|careers?|positions?|openings?|vacanc\w+|apply|opportunit\w+)/[^/?#]{3,}")
async def get(c, u):
    try: return await c.get(u)
    except httpx.HTTPError: return None

async def probe(c, row, sem):
    u = row["careers_url"]; o = urlparse(u); origin = f"{o.scheme}://{o.netloc}"
    async with sem:
        r = await get(c, u)
        res = {"company": row["company"], "careers_url": u, "status": r.status_code if r is not None else "error"}
        if r is None or r.status_code != 200: return res
        h = r.text
        ld = re.findall(r'(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>', h)
        res["jsonld_jobposting"] = sum("JobPosting" in x for x in ld)
        links = {urljoin(u, x) for x in re.findall(r'href=["\']([^"\'#]+)', h)}
        res["job_links"] = sorted(x for x in links if JOBLINK.search(urlparse(x).path) and urlparse(x).netloc == o.netloc)[:60]
        res["ats_hint"] = sorted({k for k in ("greenhouse","lever.co","ashbyhq","workable","bamboohr","breezy","zohorecruit","zoho","teamtailor","personio","recruitee","jazzhr","workday","myworkday","smartrecruiters","oraclecloud") if k in h.lower()})
        res["spa_hint"] = bool(re.search(r"(?i)__NEXT_DATA__|id=\"root\"|id=\"app\"|ng-app", h)) and not res["job_links"]
        await asyncio.sleep(0.5)
        tos = ""
        for p in [x for x in links if re.search(r"(?i)terms|conditions", x) and urlparse(x).netloc == o.netloc][:2] + [origin + "/terms-and-conditions", origin + "/terms"]:
            t = await get(c, p); await asyncio.sleep(0.4)
            if t is not None and t.status_code == 200 and "html" in t.headers.get("content-type", "html"):
                tx = text_of(t.text)
                if len(tx) > 1200: res["terms_url"] = p; res["terms_prohibit"], res["terms_evidence"] = scan_terms(tx); tos = p; break
        if not tos: res["terms_url"] = ""; res["terms_prohibit"] = "no_terms_found"
        return res

async def main():
    start, n = int(sys.argv[1]), int(sys.argv[2])
    rb = {x["company"]: x["robots"] for x in json.load(open("reports/pk_jobs/robots_check.json", encoding="utf-8"))}
    rows = [r for r in csv.DictReader(open("reports/company_registry/pakistan_companies_master.csv", encoding="utf-8"))
            if r["careers_url"] and r["industry"] in IT and rb.get(r["company"], "").startswith(("allowed", "no_robots"))]
    print("eligible IT companies:", len(rows)); rows = rows[start:start + n]
    sem = asyncio.Semaphore(8)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as c:
        out = await asyncio.gather(*(probe(c, r, sem) for r in rows))
    p = Path("reports/pk_jobs/careers_probe.json"); old = json.loads(p.read_text("utf-8")) if p.exists() else []
    seen = {x["company"] for x in out}; p.write_text(json.dumps([x for x in old if x["company"] not in seen] + out, indent=1, ensure_ascii=False), "utf-8")
    for x in out: print(x["company"], x["status"], "ld:", x.get("jsonld_jobposting"), "links:", len(x.get("job_links", [])), "ats:", x.get("ats_hint"), "spa:", x.get("spa_hint"), "terms:", x.get("terms_prohibit"))
asyncio.run(main())
