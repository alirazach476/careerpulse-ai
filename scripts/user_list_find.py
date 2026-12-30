"""Find + verify each listed company's website and careers page. Resumable. Verified = name on page AND listed phone or Pakistan evidence."""
import asyncio
import json
import re
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from feasibility import UA, scan_terms, text_of  # noqa: E402
from user_list_companies import ROOT, load  # noqa: E402

OUT = ROOT / "reports/company_registry/user_list_lookup.json"
PKT = re.compile(r"(?i)\b(pakistan|karachi|lahore|islamabad|rawalpindi|peshawar|faisalabad|multan|sialkot|quetta|gujranwala|hyderabad, sindh|bahawalpur|abbottabad)\b|\+92|\b0092")
GEN = r"(technologies|technology|solutions|solution|systems|software|softwares|services|studio|studios|labs|digital|tech|software house|it solutions|company|pakistan)"
TLDS = ["com", "pk", "com.pk", "io", "co", "net", "org", "tech"]
FIX = {"system": ["systemsltd.com"], "systems": ["systemsltd.com"], "dpl": ["dplit.com"], "trgtech": ["trgtech.com", "trgworld.com"], "techcoservices": ["techcoservices.com"],
       "abacusconsultingtechnology": ["abacus-global.com"], "contoursoftware": ["contour-software.com"], "jafferbusinesssystems": ["jbs.live"], "tpsonline": ["tpsonline.com", "tpsworldwide.com"],
       "teradataglobalconsultingpakistan": ["teradata.com"], "alfuttaimtechnologiespakistan": ["aftech.ae"], "ibexsolutions": ["ibex.co"], "bazaartechnologies": ["bazaartech.com"]}
ATS = {"workable": r"apply\.workable\.com/(?:api/v\d/widget/accounts/)?([\w-]+)", "workable2": r"https?://([\w-]+)\.workable\.com", "lever": r"jobs\.lever\.co/([\w.-]+)",
       "greenhouse": r"(?:job-boards|boards)\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([\w-]+)", "ashby": r"jobs\.ashbyhq\.com/([\w.%-]+)",
       "smartrecruiters": r"(?:careers|jobs)\.smartrecruiters\.com/([\w-]+)", "breezy": r"https?://([\w-]+)\.breezy\.hr", "bamboohr": r"https?://([\w-]+)\.bamboohr\.com",
       "recruitee": r"https?://([\w-]+)\.recruitee\.com", "teamtailor": r"https?://([\w-]+)\.teamtailor\.com", "jazzhr": r"https?://([\w-]+)\.applytojob\.com",
       "zoho": r"https?://([\w-]+)\.zohorecruit\.(?:com|eu|in)", "careers-page": r"(?:www\.)?careers-page\.com/([\w-]+)", "careers-page2": r"https?://([\w-]+)\.careers-page\.com",
       "simplicant": r"https?://([\w-]+)\.simplicant\.com", "personio": r"https?://([\w-]+)\.jobs\.personio\.\w+"}
CAR = re.compile(r"(?i)career|/jobs?\b|join-?(us|our)|vacanc|hiring|work-with-us|life-at|openings|current-openings")
pool = ThreadPoolExecutor(16)


def cands(k, core):
    w = re.sub(r"[^a-z0-9 ]", " ", core.lower().replace("&", " and ")).split()
    full, hy = "".join(w), "-".join(w)
    short = re.sub(rf"(\s+{GEN})+$", "", " ".join(w)).split()
    bases = [full] + ([hy] if hy != full else [])
    s = "".join(short)
    if len(s) >= 5 and s != full:
        bases.append(s)
    return FIX.get(k, []) + [f"{b}.{t}" for b in bases if 3 <= len(b) <= 40 for t in (TLDS if b != hy or b == full else TLDS[:3])]


def dns(d):
    """True/False = resolves / definitely does not exist. A timeout is retried, never treated as 'no such site'."""
    for i in range(4):
        try:
            socket.getaddrinfo(d, 443, type=socket.SOCK_STREAM)
            return True
        except OSError as e:
            if e.errno in (11001, 11004, socket.EAI_NONAME):
                try:
                    socket.getaddrinfo("example.com", 443)  # resolver healthy -> answer is trustworthy
                    return False
                except OSError:
                    pass
            time.sleep(3 * (i + 1))
    raise OSError("resolver unavailable")


async def get(c, u):
    try:
        r = await asyncio.wait_for(c.get(u), 20)
        return r if "html" in r.headers.get("content-type", "html") or u.endswith("robots.txt") else None
    except (TimeoutError, httpx.HTTPError, httpx.InvalidURL, ValueError, UnicodeError):
        return None


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


async def look(c, k, e):
    loop = asyncio.get_running_loop()
    ds = cands(k, e["core"])
    ok = await asyncio.gather(*(loop.run_in_executor(pool, dns, d) for d in ds))
    live = [d for d, o in zip(ds, ok) if o][:7]
    res = dict(e, status="no website found", tried=live)
    weak = None
    nm = norm(e["core"])
    for d in live:
        r = await get(c, f"https://{d}/") or await get(c, f"http://{d}/")
        if r is None:
            continue
        if r.status_code in (401, 403, 429, 503):
            weak = weak or dict(status="site blocks automated access", website=f"https://{d}/")
            continue
        if r.status_code != 200:
            continue
        host = urlsplit(str(r.url)).netloc
        origin = f"{urlsplit(str(r.url)).scheme}://{host}"
        rr = await get(c, origin + "/robots.txt")
        rp = robotparser.RobotFileParser()
        rp.parse(rr.text.splitlines() if rr is not None and rr.status_code == 200 and "<html" not in rr.text[:300].lower() else [])
        if not rp.can_fetch(UA, origin + "/"):
            weak = weak or dict(status="robots.txt disallows", website=origin)
            continue
        h, t = r.text, text_of(r.text)
        title = re.search(r"(?is)<title[^>]*>(.*?)</title>", h)
        title = title[1].strip()[:120] if title else ""
        if re.search(r"(?i)domain (is )?for sale|buy this domain|parked|hugedomains|sedo|suspended|coming soon", title + " " + t[:600]):
            continue
        name_ok = nm in norm(title + " " + t) or (k in FIX and d in FIX[k])
        links = list(dict.fromkeys(urljoin(str(r.url), x) for x in re.findall(r'href=["\']([^"\'#\s]+)', h)))
        pages = h + " " + t
        if name_ok and not (PKT.search(pages) or any(p in re.sub(r"\D", "", h) for p in e["phones"])):
            for x in [x for x in links if re.search(r"(?i)contact|about", x) and urlsplit(x).netloc == host][:2]:
                q = await get(c, x) if rp.can_fetch(UA, x) else None
                if q is not None and q.status_code == 200:
                    pages += " " + q.text
        phone = any(p in re.sub(r"\D", "", pages) for p in e["phones"])
        pk = bool(PKT.search(pages))
        if not name_ok or not (phone or pk):
            if name_ok and not weak:
                weak = dict(status="name matches, Pakistan link not confirmed", website=str(r.url), title=title)
            continue
        res.update(status="verified", website=str(r.url), title=title, evidence="listed phone on site" if phone else "name + Pakistan on site")
        car = [x for x in links if CAR.search(x) and x.startswith("http")]
        own = [x for x in car if urlsplit(x).netloc.removeprefix("www.").endswith(host.removeprefix("www."))]
        own.sort(key=lambda x: (not re.search(r"(?i)career|jobs", x), len(x)))
        if not own:
            own = [origin + "/careers", origin + "/career"]
        blob = h
        for x in own[:3]:
            if not rp.can_fetch(UA, x):
                res["careers_note"] = "robots disallows careers page"
                continue
            q = await get(c, x)
            await asyncio.sleep(0.5)
            if q is not None and q.status_code == 200 and re.search(r"(?i)career|job|vacanc|hiring|position", q.text):
                blob += q.text
                qt = text_of(q.text)
                pl = list(dict.fromkeys(urljoin(str(q.url), y) for y in re.findall(r'href=["\']([^"\'#\s]+)', q.text)))
                res.setdefault("careers_pages", []).append(dict(url=str(q.url), chars=len(qt), ld="JobPosting" in q.text, text=qt[:15000],
                                                                links=[y for y in pl if y.startswith("http") and y not in links][:120]))
        res["boards"] = sorted({f"{n.rstrip('2')}/{m}" for n, p in ATS.items() for m in re.findall(p, blob) if m.lower() not in ("www", "api", "embed", "apply", "app", "careers", "static", "assets", "j", "jobs", "resources", "help")})
        for x in [x for x in links if re.search(r"(?i)terms|conditions", x) and urlsplit(x).netloc == host][:1]:
            q = await get(c, x) if rp.can_fetch(UA, x) else None
            if q is not None and q.status_code == 200:
                res["terms_url"] = x
                res["terms"], res["terms_evidence"] = scan_terms(text_of(q.text))
        return res
    if weak:
        res.update(weak)
    return res


async def main():
    _, comp, _ = load()
    st = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    todo = [k for k in comp if k not in st]
    out = OUT
    if len(sys.argv) > 2:  # shard i of n: own output file, merged by user_list_merge()
        i, n = int(sys.argv[1]), int(sys.argv[2])
        out = OUT.with_suffix(f".part{i}.json")
        st = json.loads(out.read_text("utf-8")) if out.exists() else {}
        todo = [k for j, k in enumerate(todo) if j % n == i and k not in st]
    sem = asyncio.Semaphore(16)
    t0 = time.time()

    async def one(c, k):
        async with sem:
            try:
                st[k] = await asyncio.wait_for(look(c, k, comp[k]), 150)
            except OSError:
                return
            except Exception as x:  # noqa: BLE001 - recorded per company
                st[k] = dict(comp[k], status=f"lookup error: {type(x).__name__}")
            if len(st) % 25 == 0:
                out.write_text(json.dumps(st, indent=1, ensure_ascii=False), "utf-8")
                print(len(st), round(time.time() - t0), flush=True)

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=15, follow_redirects=True, limits=httpx.Limits(max_connections=24)) as c:
        await asyncio.gather(*(one(c, k) for k in todo))
    out.write_text(json.dumps(st, indent=1, ensure_ascii=False), "utf-8")
    from collections import Counter
    print(Counter(v["status"] for v in st.values()))
    print("careers page", sum(bool(v.get("careers_pages")) for v in st.values()), "boards", {v["company"]: v["boards"] for v in st.values() if v.get("boards")})


if __name__ == "__main__":
    asyncio.run(main())
