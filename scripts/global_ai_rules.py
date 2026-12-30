"""Which careers sites shut out AI agents by name in robots.txt? Checked against the ad pages we hold. Writes ai_rules.json."""
import asyncio
import json
import re
import sys
from urllib.parse import urlsplit

import httpx
from global_companies import ROOT
from global_find import UA
from robots_rule import Robots

AI = ("claudebot", "claude-web", "anthropic-ai", "claude-user", "claude-searchbot", "gptbot", "chatgpt-user", "ccbot", "google-extended")
R = ROOT / "reports/global_jobs"


async def main():
    urls = {}
    for f in ("career_sites.json", "ats_hosts.json", "ats_oracle.json", "ats_api.json"):
        for k, v in json.loads((R / f).read_text("utf-8")).items():
            for j in v.get("jobs") or []:
                urls.setdefault(urlsplit(j["url"]).netloc, (k.split("|")[0], j["url"]))
    out, sem = {}, asyncio.Semaphore(20)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        async def one(h, n, u):
            async with sem:
                try:
                    r = await c.get(f"https://{h}/robots.txt")
                except httpx.HTTPError as e:
                    out[h] = dict(company=n, error=type(e).__name__)
                    return
            t = r.text if r.status_code == 200 else ""
            shut = [a for a in AI if re.search(rf"(?im)^\s*user-agent:\s*{re.escape(a)}\s*$", t) and not Robots(re.sub(rf"(?im)^(\s*user-agent:\s*){re.escape(a)}\s*$", r"\1student-research-job-index", t)).can_fetch("", u)]
            out[h] = dict(company=n, status=r.status_code, shut_out=shut, general_ok=Robots(t).can_fetch("", u), signals=re.findall(r"(?im)^\s*content-signal:.*$", t)[:1])
        await asyncio.gather(*(one(h, *x) for h, x in urls.items()))
    (R / "ai_rules.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), "utf-8")
    print(len(out), "sites | shut out AI agents:", {h: (v["company"], v["shut_out"]) for h, v in out.items() if v.get("shut_out")})
    print("general rule no longer ok:", [h for h, v in out.items() if v.get("general_ok") is False], "| errors:", [(h, v["error"]) for h, v in out.items() if v.get("error")])
    print("signals:", {h: v["signals"] for h, v in out.items() if v.get("signals")})


sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(main())
