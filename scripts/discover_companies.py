"""Verify company websites, find official careers pages, detect the ATS and read the board id from the
company's OWN links (never guessed). Board ids for supported ATSs are then confirmed via the vendor API.
Usage: python scripts/discover_companies.py configs/companies/pk_companies_seed.yaml pk
"""
import asyncio
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

import httpx
import yaml

UA = "CareerPulseBot/0.1 (research project)"
ATS = {  # provider -> regex with group 1 = board token (matched against hrefs/src/script text on official pages)
    "greenhouse": r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([a-z0-9_-]+)",
    "lever": r"jobs(?:\.eu)?\.lever\.co/([a-z0-9_-]+)",
    "ashby": r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)",
    "smartrecruiters": r"(?:jobs|careers)\.smartrecruiters\.com/([A-Za-z0-9_-]+)",
    "workable": r"apply\.workable\.com/([a-z0-9_-]+)|([a-z0-9-]+)\.workable\.com",
    "recruitee": r"([a-z0-9-]+)\.recruitee\.com",
    "teamtailor": r"([a-z0-9-]+)\.teamtailor\.com",
    "bamboohr": r"([a-z0-9-]+)\.bamboohr\.com/(?:careers|jobs)",
    "breezy": r"([a-z0-9-]+)\.breezy\.hr",
    "personio": r"([a-z0-9-]+)\.jobs\.personio\.(?:de|com)",
    "zoho_recruit": r"([a-z0-9-]+)\.zohorecruit\.(?:com|eu|in)",
    "jobvite": r"jobs\.jobvite\.com/([a-z0-9_-]+)",
    "icims": r"([a-z0-9-]+)\.icims\.com",
    "workday": r"([a-z0-9-]+)\.wd\d+\.myworkdayjobs\.com",
    "oracle_recruiting": r"([a-z0-9-]+)\.fa\.[a-z0-9.-]*oraclecloud\.com",
    "successfactors": r"([a-z0-9-]+)\.successfactors\.(?:com|eu)",
    "rippling": r"ats\.rippling\.com/([a-z0-9_-]+)",
    "dover": r"app\.dover\.com/(?:apply|jobs)/([a-z0-9_-]+)",
    "comeet": r"comeet\.com/jobs/([a-z0-9_-]+)",
    "pinpoint": r"([a-z0-9-]+)\.pinpointhq\.com",
    "jazzhr": r"([a-z0-9-]+)\.applytojob\.com",
    "recruiterflow": r"jobs\.recruiterflow\.com/([a-z0-9_-]+)",
}
VERIFY = {  # providers with a documented public job-board API we already support
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{t}/jobs", lambda j: len(j.get("jobs", []))),
    "lever": ("https://api.lever.co/v0/postings/{t}?mode=json", lambda j: len(j) if isinstance(j, list) else 0),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{t}", lambda j: len(j.get("jobs", []))),
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/{t}/postings?limit=1",
                        lambda j: int(j.get("totalFound", 0))),
}
CAREER_RE = re.compile(r"(?i)career|\bjobs?\b|join[- ]?(us|our|the)|work[- ]with[- ]us|we.?re hiring|hiring|vacanc|opportunit")
STOP = {"pakistan", "limited", "ltd", "inc", "technologies", "technology", "solutions", "labs", "lab", "tech",
        "software", "systems", "the", "com", "services", "global", "digital", "studios", "studio", "ai"}


def key_tokens(name: str) -> list[str]:
    toks = [t for t in re.split(r"[^a-z0-9]+", name.lower()) if len(t) >= 2]
    sig = [t for t in toks if t not in STOP]
    return sig or toks


def strip_html(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", h)))


async def get(c, url):
    try:
        return await c.get(url)
    except (httpx.HTTPError, ValueError):  # ValueError: malformed href scraped from a page
        return None


async def process_one(c: httpx.AsyncClient, co: dict, sem: asyncio.Semaphore, country: str) -> dict:
    async with sem:
        rec = {"company": co["name"], "industry": co.get("industry", ""), "country": country.upper(),
               "website": "", "website_verified": False, "verification_evidence": "", "careers_url": "",
               "careers_robots_allows": "", "ats_provider": "none_detected", "board_id": "", "public_endpoint": "",
               "active_jobs": "", "permission_status": "not_assessed", "last_verified": str(date.today()),
               "health": "unreachable"}
        toks = key_tokens(co["name"])
        base = None
        for dom in [co["domain_hint"]] + ([] if co["domain_hint"].startswith("www.") else ["www." + co["domain_hint"]]):
            r = await get(c, f"https://{dom}/")
            await asyncio.sleep(0.3)
            if r is not None and r.status_code == 200 and "html" in r.headers.get("content-type", ""):
                title = (re.search(r"(?is)<title[^>]*>(.*?)</title>", r.text) or [None, ""])[1]
                site = (re.search(r'(?i)property=["\']og:site_name["\'] content=["\']([^"\']+)', r.text) or [None, ""])[1]
                text = (title + " " + site + " " + strip_html(r.text)[:4000]).lower()
                hit = [t for t in toks if t in text]
                rec["health"] = "reachable"
                if hit and len(hit) >= max(1, len(toks) // 2 + len(toks) % 2 - (1 if len(toks) > 2 else 0)):
                    base, rec["website"], rec["website_verified"] = r, str(r.url), True
                    rec["verification_evidence"] = f"page title/text mentions {hit}; title={title.strip()[:60]!r}"
                    break
                rec["website"] = str(r.url)
                rec["verification_evidence"] = f"page reachable but company name tokens {toks} not found"
        if base is None:
            rec["permission_status"] = "not_verified"
            return rec
        origin = "{0.scheme}://{0.netloc}".format(urlsplit(str(base.url)))
        # careers link discovery from the homepage
        links = []
        for m in re.finditer(r'(?is)<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', base.text):
            href, label = m.group(1), strip_html(m.group(2))[:60]
            if href.startswith(("mailto:", "tel:", "javascript:")):
                continue
            if CAREER_RE.search(label) or re.search(r"(?i)/(careers?|jobs?|join-us|work-with-us|vacancies)(/|$|\?)", href):
                links.append(urljoin(str(base.url), href))
        for p in ("/careers", "/career", "/jobs", "/join-us", "/careers/"):
            links.append(origin + p)
        links = list(dict.fromkeys(links))[:6]
        html_blobs = [base.text]
        careers = None
        for u in links:
            r = await get(c, u)
            await asyncio.sleep(0.3)
            if r is not None and r.status_code == 200:
                html_blobs.append(r.text)
                if careers is None:
                    careers = r
                for pat in ATS.values():  # also catches redirects landing on an ATS host
                    if re.search(pat, str(r.url)):
                        careers = r
                if careers is r and any(re.search(p, str(r.url)) for p in ATS.values()):
                    break
        if careers is not None:
            rec["careers_url"] = str(careers.url)
            host = "{0.scheme}://{0.netloc}".format(urlsplit(str(careers.url)))
            rr = await get(c, host + "/robots.txt")
            if rr is not None and rr.status_code == 200 and "html" not in rr.headers.get("content-type", ""):
                rp = robotparser.RobotFileParser(); rp.parse(rr.text.splitlines())
                rec["careers_robots_allows"] = "yes" if rp.can_fetch(UA, str(careers.url)) else "no"
        blob = "\n".join(html_blobs + [str(careers.url)] if careers is not None else html_blobs)
        for provider, pat in ATS.items():
            ms = [next(g for g in m.groups() if g) for m in re.finditer(pat, blob, re.I) if any(m.groups())]
            ms = [t for t in ms if t.lower() not in ("www", "jobs", "careers", "app", "api", "help", "support", "embed")]
            if ms:
                rec["ats_provider"], rec["board_id"] = provider, ms[0]
                break
        prov, tok = rec["ats_provider"], rec["board_id"]
        if prov in VERIFY:
            url, count = VERIFY[prov]
            rec["public_endpoint"] = url.format(t=tok)
            r = await get(c, rec["public_endpoint"])
            await asyncio.sleep(0.3)
            if r is not None and r.status_code == 200:
                try:
                    rec["active_jobs"] = count(r.json())
                except ValueError:
                    pass
            rec["permission_status"] = ("public_ats_api_verified" if rec["active_jobs"] not in ("", 0) else "ats_board_empty_or_unverified")
        elif prov != "none_detected":
            rec["permission_status"] = "ats_detected_no_connector"
        elif careers is not None:
            rec["permission_status"] = ("career_page_html_only_permission_required")
        else:
            rec["permission_status"] = "no_careers_page_found"
        rec["health"] = "ok" if careers is not None else "no_careers_page"
        return rec


async def process(c, co, sem, country) -> dict:
    """Failure-isolated wrapper: one broken site never aborts the batch."""
    try:
        return await process_one(c, co, sem, country)
    except Exception as e:  # noqa: BLE001
        return {"company": co["name"], "industry": co.get("industry", ""), "country": country.upper(),
                "website": "", "website_verified": False, "verification_evidence": f"error: {type(e).__name__}",
                "careers_url": "", "careers_robots_allows": "", "ats_provider": "none_detected", "board_id": "",
                "public_endpoint": "", "active_jobs": "", "permission_status": "not_verified",
                "last_verified": str(date.today()), "health": "error"}


async def main() -> None:
    seed = yaml.safe_load(Path(sys.argv[1]).read_text("utf-8"))["companies"]
    country = sys.argv[2]
    sem = asyncio.Semaphore(6)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=25, follow_redirects=True) as c:
        rows = await asyncio.gather(*(process(c, co, sem, country) for co in seed))
    out = Path("reports/company_registry"); out.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0].keys())
    with open(out / f"{country}_companies.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    (out / f"{country}_companies.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    Path(f"configs/companies/{country}_registry.yaml").write_text(
        "# Generated by scripts/discover_companies.py. Board ids come from the company's own official pages.\n"
        + yaml.safe_dump({"companies": rows}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    from collections import Counter
    print("verified websites:", sum(r["website_verified"] for r in rows), "/", len(rows))
    print("careers page found:", sum(1 for r in rows if r["careers_url"]))
    print("ATS:", dict(Counter(r["ats_provider"] for r in rows)))
    print("status:", dict(Counter(r["permission_status"] for r in rows)))


asyncio.run(main())
