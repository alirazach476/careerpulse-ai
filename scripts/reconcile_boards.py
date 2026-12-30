"""For companies with a VERIFIED website, find public ATS boards whose API-reported company name matches
the company (identity check). Updates the registry and merges verified boards into configs/boards/*.yaml.
Greenhouse / SmartRecruiters / Workable expose the company name; Lever / Ashby do not (never accepted by guess)."""
import asyncio
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import yaml

UA = "CareerPulseBot/0.1 (research project)"
STOP = {"pakistan", "limited", "ltd", "inc", "technologies", "technology", "solutions", "labs", "lab", "tech",
        "software", "systems", "the", "com", "services", "global", "digital", "studios", "studio", "pvt", "private", "llc"}


def norm(s: str) -> str:
    return "".join(t for t in re.split(r"[^a-z0-9]+", s.lower()) if t and t not in STOP)


def same(a: str, b: str) -> bool:
    a, b = norm(a), norm(b)
    return bool(a) and bool(b) and (a == b or (len(a) >= 5 and (a in b or b in a)))


def variants(rec: dict) -> list[str]:
    name = rec["company"]
    host = urlsplit(rec["website"]).netloc.lower().removeprefix("www.")
    label = host.split(".")[0]
    toks = [t for t in re.split(r"[^a-z0-9]+", name.lower()) if t]
    cand = ["".join(toks), "-".join(toks), label, "".join(t for t in toks if t not in STOP), label + "pk"]
    return list(dict.fromkeys(c for c in cand if len(c) >= 3))[:4]


async def try_gh(c, t):
    r = await c.get(f"https://boards-api.greenhouse.io/v1/boards/{t}")
    if r.status_code != 200:
        return None
    name = r.json().get("name", "")
    j = await c.get(f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs")
    n = len(j.json().get("jobs", [])) if j.status_code == 200 else 0
    return (name, n) if n else None


async def try_sr(c, t):
    r = await c.get(f"https://api.smartrecruiters.com/v1/companies/{t}/postings?limit=1")
    if r.status_code != 200:
        return None
    j = r.json()
    if not j.get("totalFound"):
        return None
    return j["content"][0].get("company", {}).get("name", ""), int(j["totalFound"])


async def try_wk(c, t):
    r = await c.get(f"https://apply.workable.com/api/v1/widget/accounts/{t}")
    if r.status_code == 429:
        raise RuntimeError("429")
    if r.status_code != 200:
        return None
    j = r.json()
    return (j.get("name", ""), len(j.get("jobs", []))) if j.get("jobs") else None


async def run_provider(c, prov, fn, recs, delay, found):
    stop = False
    for rec in recs:
        if stop:
            return
        for t in variants(rec):
            try:
                res = await fn(c, t)
            except RuntimeError:
                print(f"[{prov}] HTTP 429 - stopping this provider", flush=True)
                stop = True
                break
            except (httpx.HTTPError, ValueError):
                res = None
            await asyncio.sleep(delay)
            if res and same(res[0], rec["company"]):
                found.setdefault(rec["company"], []).append((prov, t, res[0], res[1]))
                break


async def main() -> None:
    country = sys.argv[1]
    reg = Path(f"configs/companies/{country}_registry.yaml")
    recs = yaml.safe_load(reg.read_text("utf-8"))["companies"]
    todo = [r for r in recs if r["website_verified"]]
    found: dict[str, list] = {}
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=25, follow_redirects=True) as c:
        await asyncio.gather(run_provider(c, "greenhouse", try_gh, todo, 0.4, found),
                             run_provider(c, "smartrecruiters", try_sr, todo, 0.4, found),
                             run_provider(c, "workable", try_wk, todo, 2.0, found))
    boards: dict[str, list] = {}
    for r in recs:
        hits = found.get(r["company"], [])
        if hits and r["ats_provider"] in ("none_detected",):
            prov, tok, api_name, n = hits[0]
            r.update(ats_provider=prov, board_id=tok, active_jobs=n, permission_status="public_ats_api_verified",
                     verification_evidence=r["verification_evidence"] + f" | board identity: API company name {api_name!r}")
            r["public_endpoint"] = {"greenhouse": f"https://boards-api.greenhouse.io/v1/boards/{tok}/jobs",
                                    "smartrecruiters": f"https://api.smartrecruiters.com/v1/companies/{tok}/postings",
                                    "workable": f"https://apply.workable.com/api/v1/widget/accounts/{tok}"}[prov]
        if r["permission_status"] == "public_ats_api_verified" or hits:
            boards.setdefault(r["ats_provider"], []).append(
                {"token": r["board_id"], "company": r["company"], "jobs_seen": int(r["active_jobs"] or 0)})
    for prov, items in boards.items():
        if prov not in ("greenhouse", "lever", "ashby", "smartrecruiters", "workable"):
            continue
        out = Path(f"configs/boards/{prov}.yaml")
        old = yaml.safe_load(out.read_text("utf-8"))["boards"] if out.exists() else []
        by = {b["token"]: b for b in old}
        for b in items:
            by[b["token"]] = {**by.get(b["token"], {}), **b}  # registry gives the true company name
        out.write_text("# Verified boards (company registry + scripts/discover_boards.py).\n"
                       + yaml.safe_dump({"boards": sorted(by.values(), key=lambda b: b["token"])}, sort_keys=False),
                       encoding="utf-8")
        print(prov, "boards in file:", len(by))
    reg.write_text("# Generated by discover_companies.py + reconcile_boards.py.\n"
                   + yaml.safe_dump({"companies": recs}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    Path(f"reports/company_registry/{country}_companies.json").write_text(
        json.dumps(recs, indent=2, ensure_ascii=False), encoding="utf-8")
    print("identity-verified boards:", {k: [(h[0], h[1], h[3]) for h in v] for k, v in found.items()})


asyncio.run(main())
