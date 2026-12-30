"""Source feasibility assessment. Probes each candidate (reachability, robots.txt, terms scan, API test)
and writes reports/source_feasibility/feasibility.{csv,json,md}.

Classification is evidence-driven and conservative. This tool never grants 'authorized scraping':
a site whose terms are silent/unclear is 'permission required' until a human records permission.
The terms scan is a HEURISTIC (keyword proximity) - a human must confirm before any activation.
"""
import asyncio
import csv
import json
import re
from datetime import date
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

import httpx
import yaml

UA = "CareerPulseBot/0.1 (research project)"
CLASSES = {1: "Verified free official API", 2: "Verified authorized HTML scraping",
           3: "Verified authorized RSS feed", 4: "Verified licensed downloadable dataset",
           5: "Permission required", 6: "Restricted or prohibited", 7: "Paid access only",
           8: "Temporarily unavailable", 9: "Insufficient information", 10: "Deprecated or inactive"}
TOS_PATHS = ["/terms", "/terms-of-service", "/terms-of-use", "/terms-and-conditions", "/tos", "/legal",
             "/about/terms", "/policies/terms", "/user-agreement", "/terms.html", "/legal/terms"]
PROHIBIT = re.compile(r"(?i)(scrap(e|ing)|crawl(er|ing)?|spider|harvest|data[- ]mining|automated (means|access|tools|system|queries)|robots?\b|bots?\b)")
NEGATE = re.compile(r"(?i)(may not|must not|shall not|not (to|permitted|allowed)|prohibit|forbid|restrict|unauthori[sz]ed|no (person|user)|without (our |prior |express )?(written )?(consent|permission))")
OVERRIDES = {
    "builtin": (6, "Community terms 3(f) prohibit bots, spiders, scrapers and crawlers (terms/robots read 2026-12-25)."),
    "pathfinder": (6, "Terms prohibit bots/scrapers without written permission (terms/robots read 2026-12-25)."),
    "speedyapply": (6, "Terms prohibit data extraction/scraping tools (terms/robots read 2026-12-25)."),
    "bebee": (6, "Terms 10.2 prohibit scraping without authorization and automated bots (terms/robots read 2026-12-25)."),
    "jobjunction": (6, "Terms prohibit scraping/copying without written permission (terms/robots read 2026-12-25)."),
    "landed": (6, "Terms prohibit scraping/harvesting except as expressly permitted (terms/robots read 2026-12-25)."),
    "simplify": (6, "Terms prohibit Automated Means without express authorization, including building a job database (terms/robots read 2026-12-25)."),
    "engineeralerts": (5, "RSS feed and permissive robots.txt, but terms forbid republishing, reproducing or copying material (terms/robots read 2026-12-25)."),
    "jobbeacon": (5, "Terms bar harvesting for resale only, but llms.txt tells agents not to access /companies (terms/robots read 2026-12-25)."),
    "praxy": (5, "Free public search API, but documented for individual searches only, no bulk exports; terms forbid scraping (terms/robots read 2026-12-25)."),
    "nayinoukri": (5, "No terms page found; robots.txt allows public pages; no explicit authorisation (terms/robots read 2026-12-25)."),
    "hrpostingpartner": (5, "Terms contain no automation clause and no authorisation; no robots.txt (terms/robots read 2026-12-25)."),
    "sargaai": (10, "Not a job board: portfolio tool; robots.txt notes its jobs features are switched off (terms/robots read 2026-12-25)."),
    "crawljobs": (6, "Returned HTTP 403 to an identified research client (checked 2026-12-25)."),
    "accaglobal": (6, "Returned HTTP 403 to an identified research client (checked 2026-12-25)."),
    "jobleads": (6, "Returned HTTP 403 to an identified research client (checked 2026-12-25)."),
    "jobstore": (6, "Returned HTTP 403 to an identified research client (checked 2026-12-25)."),
    "jobrapido": (6, "Returned HTTP 403 to an identified research client (checked 2026-12-25)."),
    "bayt": (6, "Returned HTTP 403 to an identified research client (checked 2026-12-25)."),
    "skillzdunya": (4, "Official free API exists but live API needs a key (1 job/day/key, verified 2026-12-23). "
                       "Monthly open dataset is CC BY 4.0 (Zenodo DOI 10.5281/zenodo.25090083, Hugging Face): ingested as "
                       "source 'skillzdunya_dataset'. Terms forbid scraping the site without permission - not scraped."),  # conclusions already established with direct evidence earlier in the project
    "mustakbil": (6, "Terms of Use /about/terms explicitly prohibit scraping/crawling/automated extraction (read 2026-12-22)."),
    "dribbble": (6, "Terms prohibit automated access/scraping (read 2026-12-23)."),
    "linkedin": (6, "Project policy: restricted platform; automated collection requires authorised partner access."),
    "indeed": (6, "Project policy: restricted platform; partner API only."),
    "glassdoor": (6, "Project policy: restricted platform; partner API only."),
}


async def fetch(c: httpx.AsyncClient, url: str, **kw):
    try:
        r = await c.get(url, **kw)
        return r
    except httpx.HTTPError as e:
        return type(e).__name__


def text_of(html: str) -> str:
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))


def scan_terms(txt: str) -> tuple[str, str]:
    """Return (yes|no, snippet): yes if a sentence pairs automation words with a prohibition."""
    for m in PROHIBIT.finditer(txt):
        win = txt[max(0, m.start() - 220): m.end() + 220]
        if NEGATE.search(win):
            return "yes", win.strip()[:300]
    return "no", ""


async def assess(c: httpx.AsyncClient, cand: dict, sem: asyncio.Semaphore) -> dict:
    async with sem:
        row = {"id": cand["id"], "name": cand["name"], "group": cand["group"], "url": cand["url"],
               "docs_url": cand.get("docs", ""), "needs_key": bool(cand.get("needs_key")),
               "implemented_connector": cand.get("implemented", ""), "verified_on": str(date.today())}
        parts = urlsplit(cand["url"]); origin = f"{parts.scheme}://{parts.netloc}"
        home = await fetch(c, cand["url"])
        row["home_status"] = home.status_code if not isinstance(home, str) else home
        row["robots_url"] = f"{origin}/robots.txt"
        rob = await fetch(c, row["robots_url"]); await asyncio.sleep(0.5)
        row.update(robots_status=rob.status_code if not isinstance(rob, str) else rob,
                   robots_allows_path="unknown", robots_note="")
        if not isinstance(rob, str) and rob.status_code == 200 and "html" not in rob.headers.get("content-type", ""):
            rp = robotparser.RobotFileParser(); rp.parse(rob.text.splitlines())
            row["robots_allows_path"] = "yes" if rp.can_fetch(UA, cand["url"]) else "no"
            ai = re.findall(r"(?i)user-agent:\s*(claudebot|anthropic-ai|gptbot|ccbot|claude-web)", rob.text)
            row["robots_note"] = ("blocks AI crawlers; " if ai and "disallow: /" in rob.text.lower() else "") + \
                                 ("crawl-delay set" if "crawl-delay" in rob.text.lower() else "")
        # terms: links on homepage first, then common paths
        tos_url, txt = "", ""
        cands: list[str] = []
        if not isinstance(home, str) and home.status_code == 200:
            for h in re.findall(r'href=["\']([^"\']+)["\']', home.text):
                if re.search(r"(?i)terms|tos\b|user-agreement|conditions-of-use|legal", h) and not h.startswith(("mailto", "#", "javascript")):
                    cands.append(urljoin(cand["url"], h))
        cands += [origin + p for p in TOS_PATHS]
        for u in list(dict.fromkeys(cands))[:7]:
            r = await fetch(c, u); await asyncio.sleep(0.4)
            if not isinstance(r, str) and r.status_code == 200 and "html" in r.headers.get("content-type", "html"):
                t = text_of(r.text)
                if len(t) > 1500 and re.search(r"(?i)terms|conditions|agreement", t[:3000]):
                    tos_url, txt = u, t; break
        row["terms_url"] = tos_url
        row["terms_prohibit_automation"], row["terms_evidence"] = scan_terms(txt) if txt else ("unknown", "")
        # API probe (unauthenticated, 1 request)
        row.update(api_url=cand.get("api", ""), api_status="", api_json="")
        if cand.get("api"):
            r = await fetch(c, cand["api"], headers={"Accept": "application/json"})
            if isinstance(r, str):
                row["api_status"] = r
            else:
                row["api_status"] = r.status_code
                try:
                    j = r.json(); row["api_json"] = "yes"
                    row["api_fields"] = ",".join(list((j[0] if isinstance(j, list) and j and isinstance(j[0], dict) else j).keys())[:12]) if isinstance(j, (dict, list)) and j else ""
                except ValueError:
                    row["api_json"] = "no"
        cls, why, action = classify(cand, row)
        row.update(permission_class=cls, permission_status=CLASSES[cls], evidence=why, recommended_action=action)
        return row


def classify(cand: dict, r: dict) -> tuple[int, str, str]:
    if cand["id"] in OVERRIDES:
        k, why = OVERRIDES[cand["id"]]
        if k == 4:
            return k, why, "Use the licensed dataset (monthly refresh); optionally request a higher-quota API key."
        return k, why, "Do not collect. Authorised partner access or written permission only."
    home, api = r["home_status"], r["api_status"]
    if cand.get("implemented") and api == 200:
        return 1, f"Official API responded HTTP 200 JSON; connector '{cand['implemented']}' implemented and tested.", \
            "Keep enabled; honour attribution/rate-limit conditions in configs/sources.yaml."
    if cand.get("api") and api == 200 and r["api_json"] == "yes" and cand["group"] != "ats":
        return 1, "Unauthenticated API responded HTTP 200 JSON.", "Review its terms, then implement a connector."
    if cand.get("needs_key") or (api in (401, 403) and cand.get("docs")):
        return 5, f"API requires credentials (unauthenticated probe: {api or 'no public endpoint'}).", \
            "Project owner registers a free key and accepts terms; then implement connector."
    if cand["group"] in ("dataset_repo", "reference", "statistics", "survey"):
        return 9, "Reference/dataset source: licence must be verified PER DATASET before use.", \
            "Select specific datasets and record each licence in the dataset directory."
    if home in (401, 403, 429) or (isinstance(home, str)):
        return (8 if isinstance(home, str) else 6), f"Homepage returned {home} to an identified research client (bot protection / unavailable).", \
            "Do not circumvent. Request permission or use an official partner API."
    if r["terms_prohibit_automation"] == "yes":
        return 6, "Terms appear to prohibit automated access (heuristic match; confirm manually): " + r["terms_evidence"][:160], \
            "Do not collect. Request written permission."
    if r["terms_url"] == "":
        return 9, "Terms of service page not found automatically.", "Locate terms manually; collect nothing until reviewed."
    if r["robots_allows_path"] == "no":
        return 6, "robots.txt disallows the path for our user agent.", "Do not collect."
    return 5, "Site reachable; terms found with no automation clause detected by heuristic, but no explicit authorisation. " \
              "Public accessibility is not permission.", "Send permission request (see permission_requests/); no collection until reply."


def write_permission_requests(rows: list[dict], outdir: Path) -> None:
    """Draft (never sent) permission-request emails for sources whose permission is unresolved."""
    outdir.mkdir(parents=True, exist_ok=True)
    want = [r for r in rows if r["group"] in ("pk_portal", "pk_gov", "gulf", "intl_site")
            and (r["permission_status"] in (CLASSES[5], CLASSES[9]) or r["id"] in ("rozee", "mustakbil"))
            and r["id"] not in ("linkedin", "indeed", "glassdoor")]
    for r in want:
        body = f"""DRAFT - NOT SENT. Review, fill the [placeholders], and send from your own address.

To: [{r['name']} contact / data partnerships address - find it on {r['url']}]
Subject: Request for permission to access job listings for a non-commercial university research project

Dear {r['name']} team,

I am [YOUR NAME], a [student/researcher] at [UNIVERSITY], working on "CareerPulse AI", a non-commercial
final-year research project that analyses job-market trends in Pakistan (skill demand, hiring activity by
city and sector) to help graduates plan their careers.

I would like your written permission to access job listings on {r['url']}. I have not collected any data
from your site and will not do so unless you agree. Specifically I propose:

  - Collecting only publicly listed job advertisements (title, employer, city, posting date, listed salary
    where published, and the original ad link) - no candidate profiles, no contact details.
  - Using an identified user agent (CareerPulseBot, contact [YOUR EMAIL]), obeying robots.txt and any rate
    limit you specify (default: at most 1 request every 2 seconds, off-peak, once per day).
  - Always crediting {r['name']} with a clickable link back to each original listing, and sending
    applicants to your site to apply.
  - Not redistributing your raw listing text; publishing only aggregated statistics and source links.
  - Deleting your data promptly on request.

If you offer an API, data feed, or a licensed dataset, I would be glad to use that instead. Please let me
know the conditions under which you would allow this, or if you decline.

Thank you for your time.

Kind regards,
[YOUR NAME]
[UNIVERSITY / PROJECT URL]
[YOUR EMAIL]
"""
        (outdir / f"{r['id']}.md").write_text(body, encoding="utf-8")


async def main() -> None:
    cands = yaml.safe_load(Path("configs/sources/feasibility_candidates.yaml").read_text("utf-8"))["candidates"]
    sem = asyncio.Semaphore(6)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        rows = await asyncio.gather(*(assess(c, x, sem) for x in cands))
    out = Path("reports/source_feasibility"); out.mkdir(parents=True, exist_ok=True)
    cols = ["id", "name", "group", "url", "docs_url", "robots_url", "terms_url", "home_status", "robots_status",
            "robots_allows_path", "robots_note", "terms_prohibit_automation", "terms_evidence", "api_url",
            "api_status", "api_json", "api_fields", "needs_key", "implemented_connector", "permission_status",
            "evidence", "recommended_action", "verified_on"]
    with open(out / "feasibility.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    (out / "feasibility.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    md = [f"# Source feasibility report ({date.today()})", "",
          "Generated by `scripts/feasibility.py`. The terms scan is a keyword heuristic: **confirm manually before "
          "activating any source.** Public accessibility is not permission.", "", "## Summary", "",
          "| Classification | Sources |", "|---|---|"]
    for k, label in CLASSES.items():
        n = sum(1 for r in rows if r["permission_status"] == label)
        if n:
            md.append(f"| {label} | {n} |")
    for k, label in CLASSES.items():
        grp = [r for r in rows if r["permission_status"] == label]
        if not grp:
            continue
        md += ["", f"## {label} ({len(grp)})", "", "| Source | Group | Evidence | Action |", "|---|---|---|---|"]
        for r in sorted(grp, key=lambda r: r["name"]):
            md.append(f"| [{r['name']}]({r['url']}) | {r['group']} | {r['evidence'][:170].replace('|','/')} | {r['recommended_action'][:110].replace('|','/')} |")
    (out / "feasibility.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    write_permission_requests(rows, out / "permission_requests")
    for label in CLASSES.values():
        n = sum(1 for r in rows if r["permission_status"] == label)
        if n:
            print(f"{n:3d}  {label}")
    print(len(rows), "sources assessed ->", out)


if __name__ == "__main__":
    asyncio.run(main())
