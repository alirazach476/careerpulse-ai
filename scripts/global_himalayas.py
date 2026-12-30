"""Look up in the approved Himalayas jobs API (exact company) for listed companies that have no ad yet. 6 s between requests. Resumable."""
import json
import sys
import time

import httpx
from collect_pk_hosted_util import TXT
from global_companies import ROOT, key, load
from global_find import UA, slugs

PAUSE = 6  # seconds; the site answered 429 at 3 s
P = ROOT / "reports/global_jobs/himalayas.json"


def main(secs):
    from build_global_jobs import held
    st = json.loads(P.read_text("utf-8")) if P.exists() else {}
    emp = list(dict.fromkeys(r["hires_through"] for r in load()))
    cs, h, end = json.loads((ROOT / "reports/global_jobs/career_sites.json").read_text("utf-8")), held(emp), time.time() + secs
    bad = json.loads((ROOT / "reports/global_jobs/terms.json").read_text("utf-8"))
    ats = {k.split("|")[0] for m in ("api", "hosts", "oracle") for k, v in json.loads((ROOT / f"reports/global_jobs/ats_{m}.json").read_text("utf-8")).items() if v.get("jobs")}
    ats |= set(json.loads((ROOT / "reports/global_jobs/usajobs.json").read_text("utf-8")))
    todo = [n for n in emp if n not in st and n not in h and n not in ats and (not cs.get(n, {}).get("jobs") or bad.get(n, {}).get("bans"))]
    print(len(todo), "to search", flush=True)
    with httpx.Client(headers={"User-Agent": UA}, timeout=30) as c:
        for n in todo:
            if time.time() > end:
                break
            ss, js = slugs(n) or [n.lower()], []
            for q in list(dict.fromkeys((ss[-1], ss[0])))[:2]:  # company page id: "best-buy", then "bestbuy"
                r = c.get("https://himalayas.app/jobs/api/search", params={"company": q})
                time.sleep(PAUSE)
                if r.status_code == 429:
                    print("429; pausing", flush=True)
                    time.sleep(120)
                    r = c.get("https://himalayas.app/jobs/api/search", params={"company": q})
                    if r.status_code in (403, 429):
                        return print("Error: refused again; stopped at", len(st), flush=True)
                if r.headers.get("content-type", "").startswith("application/json"):
                    js = [j for j in r.json().get("jobs") or [] if key(j["companyName"]) in (key(n), q.replace("-", ""))]
                if js:
                    break
            st[n] = [dict(title=j["title"], description=TXT(j["description"]), location=", ".join(x if isinstance(x, str) else x.get("name", "") for x in j.get("locationRestrictions") or []) or "Remote",
                          posted_at=time.strftime("%Y-%m-%d", time.gmtime(int(j["pubDate"]) / (1000 if int(j["pubDate"]) > 1e11 else 1))), url=j["applicationLink"], employment_type=j.get("employmentType") or "") for j in js]
            P.write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")
    print("searched", len(st), "| with ads", sum(bool(v) for v in st.values()), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(int(sys.argv[1]))
