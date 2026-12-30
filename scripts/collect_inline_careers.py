"""Jobs written directly on a verified company's careers page (no separate ad pages): split the page at headings that are job titles."""
import asyncio
import html
import json
import re
import sys

import httpx
from collect_pk_portals import scrub
from collect_user_list_sites import FAKE, STRICT, WORDS
from feasibility import UA, text_of
from user_list_companies import ROOT

R = ROOT / "reports/pk_jobs"
OUT = R / "user_list_inline_raw.json"
SOURCES = ("company_registry/user_list_lookup.json", "pk_jobs/user_list_sites_raw.json")  # company lookups, own-site results
TITLE = re.compile(r"(?i)\b(developer|engineer|designer|manager|executive|analyst|intern(ship)?|architect|specialist|officer|associate|lead|consultant|animator|editor|writer|"
                   r"administrator|accountant|artist|strategist|expert|representative|assistant|trainee|tester|sqa|recruiter)\b")
NOT = re.compile(r"(?i)^(our|meet|why|what|how|hear|we|join|hire|your|about|a |the |life|let)|[?!.]$|testimonial|\b(ceo|cto|founder)\b|services?$|solutions?$|development$|design$")
JOBSEC = re.compile(r"(?i)responsibilit|requirement|qualif|years?.{0,20}experience|experience.{0,25}years?|what you.ll|must have|looking for")


async def one(c, k, e, sem):
    async with sem:
        out = []
        base = "/".join(e["website"].split("/")[:3])
        for u in dict.fromkeys([e.get("terms_url") or base + "/terms", base + "/terms-and-conditions", base + "/terms-of-service"]):
            await asyncio.sleep(1)
            try:
                r = await c.get(u)
            except httpx.HTTPError:
                continue
            t = text_of(r.text) if r.status_code == 200 else ""
            m = STRICT.search(t) if len(t) > 1200 else None
            if m:
                return k, dict(company=e["company"], cities=e["cities"], note="terms mention automated access: " + t[max(0, m.start() - 60):m.end() + 50], jobs=[])
        for u in list(dict.fromkeys(p["url"] for p in e["careers_pages"]))[:2]:
            await asyncio.sleep(1)
            try:
                r = await c.get(u)
            except httpx.HTTPError:
                continue
            body = re.sub(r"(?is)<(header|nav|footer|script|style|form|noscript|svg|select)[^>]*>.*?</\1>", " ", r.text)
            parts = re.split(r"(?is)<h([1-6])[^>]*>(.*?)</h\1>", body)
            heads = [(i, html.unescape(text_of(parts[i + 1])).strip(), int(parts[i])) for i in range(1, len(parts) - 1, 3)]
            for n, (i, h, lv) in enumerate(heads):
                if not (4 <= len(h) <= 80 and TITLE.search(h) and not NOT.search(h)):
                    continue
                # an ad runs until the next heading that is itself a job title, or a heading of a higher level
                sec = parts[i + 2]
                for j, h2, lv2 in heads[n + 1:]:
                    if lv2 < lv or (lv2 == lv and TITLE.search(h2)) or (TITLE.search(h2) and not NOT.search(h2) and lv2 <= lv):
                        break
                    sec += f"<p>{h2}</p>" + parts[j + 2]
                t = html.unescape(text_of(sec)).strip()[:6000]
                if len(t) >= 200 and JOBSEC.search(t) and WORDS.search(t) and not FAKE.search(t):
                    out.append(dict(url=u, title=h, text=t, ld=None))
        seen = {}
        for j in out:
            seen.setdefault(j["title"].lower(), j)
        return k, dict(company=e["company"], cities=e["cities"], note="inline", jobs=list(seen.values()))


async def main():
    lk = json.loads((ROOT / "reports" / SOURCES[0]).read_text("utf-8"))
    done = json.loads((ROOT / "reports" / SOURCES[1]).read_text("utf-8"))
    st = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    todo = [(k, e) for k, e in lk.items() if e["status"] == "verified" and e.get("careers_pages") and k in done and k not in st
            and not done[k]["jobs"] and "terms mention" not in done[k]["note"]]
    sem = asyncio.Semaphore(40)  # one request at a time per site
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        for r in await asyncio.gather(*(one(c, k, e, sem) for k, e in todo), return_exceptions=True):
            if isinstance(r, Exception):
                print("ERROR", type(r).__name__, r)
                continue
            st[r[0]] = scrub(r[1])
            if r[1]["jobs"] or "terms" in r[1]["note"]:
                print(r[1]["company"], "|", len(r[1]["jobs"]), "|", r[1]["note"][:140], "|", [j["title"][:40] for j in r[1]["jobs"]])
    OUT.write_text(json.dumps(st, indent=1, ensure_ascii=False), "utf-8")
    print("checked", len(todo), "ads", sum(len(v["jobs"]) for v in st.values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
