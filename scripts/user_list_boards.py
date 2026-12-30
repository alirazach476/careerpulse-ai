"""Try each listed company's name as a public ATS board id. Only boards holding Pakistan jobs are kept. Resumable, one provider per argument."""
import asyncio
import json
import re
import sys

import httpx
from collect_pk_boards import FN, PK, UA
from user_list_companies import ROOT, load

R = ROOT / "reports/company_registry"
GEN = r"(technologies|technology|solutions|solution|systems|software|services|studios|labs|digital|tech|software house|it solutions|pakistan)"


def slugs(core):
    w = re.sub(r"[^a-z0-9 ]", " ", core.lower().replace("&", " and ")).split()
    s = re.sub(rf"(\s+{GEN})+$", "", " ".join(w)).split()
    return list(dict.fromkeys(x for x in ("".join(w), "-".join(w), "".join(s)) if 4 <= len(x) <= 40))


async def careers_page(c, t):
    r = await c.get(f"https://www.careers-page.com/{t}")
    r.raise_for_status()
    links = sorted(set(re.findall(rf"/{re.escape(t)}/job/(\w+)", r.text)))
    return len(links), links if links and PK.search(r.text) else []


async def main(prov):
    fn, delay = (careers_page, 0.7) if prov == "careers-page" else (FN[prov][0], 2.5 if prov == "workable" else 0.35)
    p = R / f"user_list_boards_{prov}.json"
    st = json.loads(p.read_text("utf-8")) if p.exists() else {}
    _, comp, _ = load()
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        for k, e in comp.items():
            for s in slugs(e["core"])[:2 if prov in ("workable",) else 3]:
                if s in st:
                    continue
                try:
                    n, jobs = await fn(c, s)
                    st[s] = dict(company=e["company"], key=k, total=n, jobs=jobs)
                    if jobs:
                        print(prov, s, "|", e["company"], "|", len(jobs), "/", n, flush=True)
                except httpx.HTTPStatusError as x:
                    if x.response.status_code in (403, 429):
                        print(prov, "refused", x.response.status_code, "at", len(st), flush=True)
                        p.write_text(json.dumps(st, ensure_ascii=False), "utf-8")
                        return
                    st[s] = dict(company=e["company"], key=k, total=None, jobs=[])
                except RuntimeError:
                    print(prov, "rate limited at", len(st), flush=True)
                    p.write_text(json.dumps(st, ensure_ascii=False), "utf-8")
                    return
                except (httpx.HTTPError, KeyError, ValueError, TypeError) as x:
                    print(prov, s, type(x).__name__, flush=True)
                await asyncio.sleep(delay)
    p.write_text(json.dumps(st, ensure_ascii=False), "utf-8")
    print(prov, "done", len(st), "tried;", sum(bool(v["jobs"]) for v in st.values()), "with Pakistan jobs")


asyncio.run(main(sys.argv[1]))
