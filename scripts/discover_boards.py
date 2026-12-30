"""Probe candidate employer tokens against public Greenhouse/Lever/Ashby APIs.
Writes only boards that exist AND list >=1 job to configs/boards/<ats>.yaml. Polite: 0.35s/host."""
import asyncio
import re
import sys
from pathlib import Path

import httpx
import yaml

UA = "CareerPulseBot/0.1 (research project)"
PROBES = {
    "greenhouse": ("boards-api.greenhouse.io",
                   "https://boards-api.greenhouse.io/v1/boards/{t}/jobs", lambda j: len(j.get("jobs", []))),
    "lever": ("api.lever.co", "https://api.lever.co/v0/postings/{t}?mode=json",
              lambda j: len(j) if isinstance(j, list) else 0),
    "workable": ("apply.workable.com", "https://apply.workable.com/api/v1/widget/accounts/{t}",
                 lambda j: len(j.get("jobs", [])) if isinstance(j, dict) else 0),
    "recruitee": ("recruitee.com", "https://{t}.recruitee.com/api/offers/",
                  lambda j: len(j.get("offers", [])) if isinstance(j, dict) else 0),
    "smartrecruiters": ("api.smartrecruiters.com",
                        "https://api.smartrecruiters.com/v1/companies/{t}/postings?limit=1",
                        lambda j: int(j.get("totalFound", 0)) if isinstance(j, dict) else 0),
    "ashby": ("api.ashbyhq.com", "https://api.ashbyhq.com/posting-api/job-board/{t}",
              lambda j: len(j.get("jobs", []))),
}


def tokens(path: str) -> list[str]:
    out: list[str] = []
    for line in Path(path).read_text().splitlines():
        if not line.startswith("#"):
            out += [t for t in line.split() if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", t)]
    return list(dict.fromkeys(out))


async def probe(ats: str, toks: list[str]) -> list[dict]:
    """4 workers per host, ~0.2 s spacing each. Aborts an ATS after 8 HTTP 429s (be polite)."""
    _, url, count = PROBES[ats]
    found: list[dict] = []
    queue: asyncio.Queue[str] = asyncio.Queue()
    for t in toks:
        queue.put_nowait(t)
    state = {"done": 0, "r429": 0}

    async def worker(c: httpx.AsyncClient) -> None:
        while state["r429"] < 8:
            try:
                t = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                r = await c.get(url.format(t=t))
                if r.status_code == 200:
                    n = count(r.json())
                    if n:
                        found.append({"token": t, "company": t.replace("-", " ").title(), "jobs_seen": n})
                elif r.status_code == 429:
                    state["r429"] += 1
                    await asyncio.sleep(5)
            except (httpx.HTTPError, ValueError):
                pass
            state["done"] += 1
            if state["done"] % 300 == 0:
                print(f"[{ats}] {state['done']}/{len(toks)} probed, {len(found)} boards", flush=True)
            await asyncio.sleep(0.2)

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20) as c:
        await asyncio.gather(*(worker(c) for _ in range(4)))
    if state["r429"] >= 8:
        print(f"[{ats}] ABORTED after repeated HTTP 429 - results partial", flush=True)
    return found


def save(ats: str, found: list[dict]) -> None:
    out = Path(f"configs/boards/{ats}.yaml")
    if out.exists():  # merge: never lose previously verified boards
        old = yaml.safe_load(out.read_text(encoding="utf-8")).get("boards", [])
        have = {b["token"] for b in found}
        found += [b for b in old if b["token"] not in have]
    found.sort(key=lambda b: b["token"])
    out.write_text("# Verified by scripts/discover_boards.py - boards that exist and list jobs.\n"
                   + yaml.safe_dump({"boards": found}, sort_keys=False), encoding="utf-8")
    print(f"[{ats}] SAVED {len(found)} boards, {sum(b['jobs_seen'] for b in found)} jobs listed", flush=True)


async def run_one(ats: str, toks: list[str]) -> None:
    save(ats, await probe(ats, toks))


async def main() -> None:
    toks = tokens(sys.argv[1])
    ats_list = sys.argv[2].split(",") if len(sys.argv) > 2 else list(PROBES)
    print(len(toks), "candidate tokens;", ats_list, flush=True)
    await asyncio.gather(*(run_one(a, toks) for a in ats_list))


asyncio.run(main())
