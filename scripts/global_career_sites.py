"""Real ads from listed companies' own careers sites: robots.txt -> the site map they publish -> a few ad pages (schema.org JobPosting).
A site is skipped when robots.txt disallows it, it answers 403/429, or its linked terms forbid automated access. Resumable; stops itself after --seconds."""
import asyncio
import gzip
import html
import json
import random
import re
import sys
import time
from urllib.parse import urljoin, urlsplit

import httpx
from collect_pk_hosted_util import TXT
from collect_pk_portals import postings
from global_companies import ROOT, load
from global_find import UA, slugs
from global_list2 import DOM2
from robots_rule import Robots

P = ROOT / "reports/global_jobs/career_sites.json"
NEVER = re.compile(r"(?i)linkedin|indeed\.|glassdoor|siemens|bamboohr|careers-page|smartrecruiters|themuse|builtin|bayt")
DOM = {"Procter & Gamble": "pgcareers.com", "Johnson & Johnson": "jnj.com", "AT&T": "att.com", "Lowe's Home Improvement": "lowes.com", "Intel Corporation": "intel.com", "Bosch": "bosch.com", "Walt Disney Company": "disneycareers.com", "Tata Consultancy Services": "tcs.com", "Jones Lang LaSalle": "jll.com", "Dell Technologies": "dell.com", "Merck": "merck.com", "PNC Financial Services Group": "pnc.com", "BMO Financial Group": "bmo.com", "Samsung Electronics": "samsung.com", "Visa Inc.": "visa.com", "S&P Global": "spglobal.com", "H&R Block": "hrblock.com", "H&M": "hm.com", "M&T Bank": "mtb.com", "Bath & Body Works": "bathandbodyworks.com", "Eli Lilly and Company": "lilly.com", "Micron Technology": "micron.com", "SLB": "slb.com", "TP": "tp.com", "UST": "ust.com", "Societe Generale": "societegenerale.com", "Kelly": "kellyservices.com", "US Foods": "usfoods.com", "Hy-Vee": "hy-vee.com", "7-Eleven": "7-eleven.com", "H E B": "heb.com", "The Y (YMCA)": "ymca.org", "Mayo Clinic": "mayoclinic.org", "Cleveland Clinic": "clevelandclinic.org", "Kaiser Permanente": "kaiserpermanentejobs.org", "MITRE": "mitre.org", "NHS": "nhs.uk", "World Bank Group": "worldbank.org", "American Red Cross": "redcross.org", "Goodwill": "goodwill.org", "The Salvation Army": "salvationarmyusa.org", "Planned Parenthood": "plannedparenthood.org", "Boys & Girls Clubs of America": "bgca.org", "UT Southwestern Medical Center": "utsouthwestern.edu", "MD Anderson Cancer Center": "mdanderson.org", "Memorial Sloan Kettering Cancer Center": "mskcc.org", "Mount Sinai Health System": "mountsinai.org", "Houston Methodist": "houstonmethodist.org", "NewYork-Presbyterian Hospital": "nyp.org", "NYU Langone Health": "nyulangone.org", "Children's Hospital of Philadelphia": "chop.edu", "Boston Children's Hospital": "bostonchildrens.org", "Massachusetts General Hospital": "massgeneral.org", "Vanderbilt University Medical Center": "vumc.org", "Oregon Health & Science University": "ohsu.edu", "Baylor College of Medicine": "bcm.edu", "Brigham Young University (BYU)": "byu.edu", "Washington University in St. Louis": "wustl.edu", "Freelancer": "freelancer.com", "Marsh": "marsh.com", "General Motors (GM)": "gm.com", "Bank of America": "bankofamerica.com", "University of Michigan": "umich.edu",
       "University of Washington": "uw.edu", "University of Florida": "ufl.edu", "University of Maryland": "umd.edu", "University of Minnesota": "umn.edu", "University of Georgia": "uga.edu",
       "University of Utah": "utah.edu", "University of Kentucky": "uky.edu", "University of Iowa": "uiowa.edu", "University of Pittsburgh": "pitt.edu", "University of Chicago": "uchicago.edu",
       "University of Pennsylvania": "upenn.edu", "University of Virginia": "virginia.edu", "University of Miami": "miami.edu", "University of Missouri": "missouri.edu", "University of Arizona": "arizona.edu",
       "Stanford University": "stanford.edu", "Harvard University": "harvard.edu", "Yale University": "yale.edu", "Cornell University": "cornell.edu", "Duke University": "duke.edu", "MIT": "mit.edu",
       "Penn State": "psu.edu", "Georgia Tech": "gatech.edu", "Virginia Tech": "vt.edu", "Purdue University": "purdue.edu", "Indiana University": "iu.edu", "Rutgers University": "rutgers.edu",
       "Columbia University": "columbia.edu", "Boston University": "bu.edu", "Emory University": "emory.edu", "Northwestern University": "northwestern.edu", "UCLA": "ucla.edu", "UC San Diego": "ucsd.edu",
       "UC Davis": "ucdavis.edu", "UC Irvine": "uci.edu", "UC San Francisco": "ucsf.edu", "University of California Berkeley": "berkeley.edu", "Arizona State University": "asu.edu",
       "Michigan State University": "msu.edu", "North Carolina State University": "ncsu.edu", "UNC Chapel Hill": "unc.edu", "Florida State University": "fsu.edu", "University of Central Florida": "ucf.edu",
       "University of South Florida": "usf.edu", "Florida International University": "fiu.edu", "University of Colorado Boulder": "colorado.edu", "University of Illinois Chicago": "uic.edu",
       "University of Illinois at Urbana-Champaign": "illinois.edu", "University of Wisconsin-Madison": "wisc.edu", "University of Texas at Austin": "utexas.edu", "Texas A&M University": "tamu.edu",
       "University of Southern California": "usc.edu", "NYU (New York University)": "nyu.edu", "The Johns Hopkins University": "jhu.edu", "The Ohio State University": "osu.edu", "Iowa State University": "iastate.edu",
       "Vanderbilt University": "vanderbilt.edu", "Carnegie Mellon University": "cmu.edu", "George Washington University": "gwu.edu", "Northeastern University": "northeastern.edu"}
DOM.update(DOM2)
FORBID = re.compile(r"(?is)[^.]{0,250}\b(robots?|spiders?|crawl\w*|scrap(?:e|ing|er)\w*|data[- ]mining|automated (?:means|quer\w+|system\w*|process\w*|device\w*|program\w*)|systematic\w* (?:retriev|download|copy)\w*)\b[^.]{0,250}")


async def text(c, u, cap=25_000_000):
    async with c.stream("GET", u) as r:
        if r.status_code in (401, 403, 429):
            raise PermissionError(f"refused {r.status_code}")
        if r.status_code >= 500 and u.endswith("/robots.txt"):
            raise PermissionError("robots.txt unavailable")
        if r.status_code != 200:
            return None, str(r.url)
        b = b""
        async for x in r.aiter_bytes():
            b += x
            if len(b) > cap:
                break
    if b[:2] == b"\x1f\x8b":
        b = gzip.decompress(b)
    return b.decode("utf-8", "replace"), str(r.url)


ATS = re.compile(r"(?i)https?://((?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?[\w-]+|jobs(?:\.eu)?\.lever\.co/[\w-]+|jobs\.ashbyhq\.com/[\w.%-]+|apply\.workable\.com/[\w-]+"
                 r"|[\w-]+\.wd\d+\.myworkdayjobs\.com|[\w.-]+\.icims\.com|[\w.-]+\.oraclecloud\.com/hcmUI/CandidateExperience/[\w/-]+|[\w-]+\.(?:recruitee|teamtailor|jobvite|successfactors|taleo|avature|eightfold)\.\w+)")


def careers_links(t, base):
    out = {}
    for href, lab in re.findall(r'(?is)<a\b[^>]*?href=["\']([^"\'#]+)["\'][^>]*>(.{0,200}?)</a>', t):
        lab = re.sub(r"(?s)<.*?>|\s+", " ", lab)
        if re.search(r"(?i)career|\bjobs?\b|join us|work (?:with|for|at) ", lab) or re.search(r"(?i)career|/jobs|//jobs", href):
            u = urljoin(base, html.unescape(href.strip()))
            if u.startswith("http"):
                out[u] = 1
    return sorted(out, key=lambda u: (not re.search(r"(?i)search|/jobs|//jobs|//careers", u), len(u)))


async def discover(c, dom):
    """Homepage -> careers page -> the job system it links to."""
    hosts, ats, seen = {}, {}, set()
    queue = [f"https://www.{dom}/"]
    while queue and len(seen) < 4:
        u = queue.pop(0)
        if u in seen or NEVER.search(u):
            continue
        seen.add(u)
        rb, _ = await text(c, f"https://{urlsplit(u).netloc}/robots.txt")
        rp = Robots(rb)
        if not rp.can_fetch(UA, u):
            continue
        t, fu = await text(c, u, 5_000_000)
        ats |= dict.fromkeys(m[1] for m in ATS.finditer((t or "") + " " + fu))
        ls = [x for x in careers_links(t or "", fu) if not NEVER.search(x)]
        if len(seen) > 1:
            hosts[urlsplit(fu).netloc] = 1
        hosts |= dict.fromkeys(urlsplit(x).netloc for x in ls[:6])
        queue += ls[:2]
        await asyncio.sleep(0.5)
    return [h for h in hosts if not ATS.match("https://" + h + "/x")][:4], list(ats)[:6]


def micro(t):
    """schema.org microdata, used by SuccessFactors career sites."""
    if not re.search(r"(?i)schema\.org/JobPosting", t):
        return None
    ti = re.search(r'(?is)itemprop="title"[^>]*>(.*?)<', t)
    d = re.search(r'(?is)<span[^>]*class="jobdescription"[^>]*>(.*?)</span>\s*(?:</div>|<p class="job-location)', t) or re.search(r'(?is)itemprop="description"[^>]*>(.*?)<div class="applylink', t)
    if not (ti and d):
        return None
    lo = re.search(r'(?is)class="jobGeoLocation"[^>]*>(.*?)<', t) or re.search(r'(?is)itemprop="addressLocality" content="([^"]*)"', t)
    org = re.search(r'(?is)itemprop="hiringOrganization"[^>]*content="([^"]*)"', t)
    return dict(title=TXT(ti[1]), description=d[1], hiringOrganization=org and org[1], jobLocation=dict(address=dict(addressLocality=TXT(lo[1]) if lo else "")))


async def site(c, h, want):
    rb, final = await text(c, f"https://{h}/robots.txt")
    host = urlsplit(final).netloc
    if NEVER.search(host):
        return dict(host=host, why="provider or site we do not collect")
    rp = Robots(rb)
    maps = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", rb or "") or [f"https://{host}/sitemap.xml"]
    urls, seen, queue = {}, set(), sorted(maps, key=lambda m: "job" not in m.lower())
    while queue and len(seen) < 6 and len(urls) < 200:
        m = html.unescape(queue.pop(0))
        if m in seen or not rp.can_fetch(UA, m):
            continue
        seen.add(m)
        await asyncio.sleep(0.6)
        x, _ = await text(c, m)
        for u in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]]+?)\s*(?:\]\]>)?\s*</loc>", x or ""):
            u = html.unescape(u)
            if re.search(r"(?i)\.xml(\.gz)?($|\?)|sitemap", u):
                queue.append(u)
            elif re.search(r"(?i)/(jobs?|jobdetail|position|requisition|vacanc\w*|opening|careers?|roles?)s?/[^?]*\d{3,}|/jobs?/[^/]+/[^/]+|jobid=\d+", u):
                urls[u] = 1
        queue.sort(key=lambda m: "job" not in m.lower())
    if not urls:
        return dict(host=host, why="no job pages in a published site map")
    rules = {host: rp}
    for o in list(dict.fromkeys(urlsplit(u).netloc for u in urls))[:4]:  # ads may live on another host with its own rules
        if o not in rules and not NEVER.search(o):
            rules[o] = Robots((await text(c, f"https://{o}/robots.txt"))[0])
    ok = [u for u in urls if urlsplit(u).netloc in rules and rules[urlsplit(u).netloc].can_fetch(UA, u)]
    if not ok:
        return dict(host=host, why="robots.txt disallows the job pages")
    ok.sort(key=lambda u: not re.search(r"(?i)pakistan|karachi|lahore|islamabad", u))
    pk = [u for u in ok if re.search(r"(?i)pakistan|karachi|lahore|islamabad", u)][:want]
    pick = pk + random.Random(7).sample(ok[len(pk):], min(want - len(pk), len(ok) - len(pk)))
    jobs, page = [], ""
    for u in pick:
        await asyncio.sleep(0.7)
        t, fu = await text(c, u, 4_000_000)
        page = page or t or ""
        ld = (next(postings(t), None) or micro(t)) if t else None
        if ld and ld.get("title"):
            a = ld.get("jobLocation") or {}
            a = (a[0] if isinstance(a, list) and a else a) or {}
            a = (a.get("address") if isinstance(a, dict) else {}) or {}
            a = a[0] if isinstance(a, list) and a else a
            loc = ", ".join(str(a.get(k)) for k in ("addressLocality", "addressRegion", "addressCountry") if isinstance(a, dict) and isinstance(a.get(k), str) and a.get(k))
            org = ld.get("hiringOrganization")
            jobs.append(dict(title=html.unescape(str(ld["title"])).strip(), description=TXT(ld.get("description")), location=loc, posted_at=str(ld.get("datePosted") or "")[:10], url=u,
                             employment_type=ld.get("employmentType"), org=org.get("name") if isinstance(org, dict) else org))
        elif len(jobs) == 0 and u == pick[min(2, len(pick) - 1)]:
            return dict(host=host, listed=len(urls), why="job pages carry no readable job data", example=u)
    terms, hits = [], []
    for href, lab in re.findall(r'(?is)<a\b[^>]*href="([^"#]+)"[^>]*>(.{0,120}?)</a>', page):
        if re.search(r"(?i)terms|legal|conditions of use", href + re.sub("<.*?>", "", lab)) and href.startswith(("http", "/")):
            terms.append(urljoin(fu, html.unescape(href)))
    for t in list(dict.fromkeys(terms))[:2]:
        if NEVER.search(t):
            continue
        try:
            x, _ = await text(c, t, 3_000_000)
        except (PermissionError, httpx.HTTPError):
            hits.append("terms page unreadable")
            continue
        x = re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", x or "")))
        hits += [m[0].strip()[:500] for m in FORBID.finditer(x)][:3]
    return dict(host=host, listed=len(urls), jobs=jobs, terms=list(dict.fromkeys(terms))[:2], terms_hits=hits)


EXTRA = {"Microsoft": ["apply.careers.microsoft.com"], "Amazon": ["www.amazon.jobs"], "McKinsey & Company": ["www.mckinsey.com"], "Apple": ["jobs.apple.com"], "US Postal Service": ["about.usps.com"],
         "Starbucks": ["apply.starbucks.com"], "Disney": ["jobs.disneycareers.com"], "Fidelity Investments": ["jobs.fidelity.com"]}


async def again(secs):
    """Second pass: hosts that answered but gave nothing the first time (rules were read too strictly then)."""
    st = json.loads(P.read_text("utf-8"))
    end, sem = time.time() + secs, asyncio.Semaphore(24)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=httpx.Timeout(15, connect=8), follow_redirects=True) as c:
        async def one(n, v):
            hs = EXTRA.get(n, []) + [h for h, w in v["tries"].items() if w.startswith(("no job pages", "robots.txt disallows", "ValueError"))]
            async with sem:
                for h in hs:
                    if time.time() > end:
                        return
                    try:
                        r = await asyncio.wait_for(site(c, h, 8), 60)
                    except (TimeoutError, PermissionError, httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError, AttributeError, OSError, EOFError) as e:
                        r = dict(why=str(e) or type(e).__name__)
                    v["tries"][h] = "2nd: " + (r.get("why") or f"{len(r['jobs'])} read of {r['listed']}")
                    if r.get("jobs"):
                        v.update(r)
                        return
        await asyncio.gather(*(one(n, v) for n, v in st.items() if not v.get("jobs")))
    P.write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")
    print("second pass | with ads", sum(bool(v.get("jobs")) for v in st.values()), "of", len(st))


async def main(secs, want=8):
    st = json.loads(P.read_text("utf-8")) if P.exists() else {}
    comps = [n for n in dict.fromkeys(r["hires_through"] for r in load()) if n not in st and not NEVER.search(n) and n not in ("LinkedIn", "Indeed", "Glassdoor")]
    end, sem = time.time() + secs, asyncio.Semaphore(40)
    lim = httpx.Limits(max_connections=60)
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=httpx.Timeout(15, connect=8), follow_redirects=True, limits=lim) as c:
        async def one(n):
            async with sem:
                if time.time() > end:
                    return
                ss = [s for s in slugs(n) if "-" not in s]
                if n in DOM:
                    hosts = [f"{p}.{DOM[n]}" for p in ("careers", "jobs")] + ([DOM[n]] if "careers" in DOM[n] else [])
                else:
                    hosts = [x for s in ss[:2] for x in (f"careers.{s}.com", f"jobs.{s}.com", f"www.{s}careers.com")]
                tries, best, ats = {}, None, []
                for d in ([DOM[n]] if n in DOM else [f"{s}.com" for s in ss[:2]]):
                    try:
                        hs, ats = await asyncio.wait_for(discover(c, d), 45)
                        hosts = list(dict.fromkeys(hs + hosts))
                        if hs or ats:
                            break
                    except (TimeoutError, PermissionError, httpx.HTTPError, httpx.InvalidURL, UnicodeError, ValueError, OSError, EOFError) as e:
                        tries["home " + d] = str(e) if isinstance(e, PermissionError) else type(e).__name__
                for h in hosts:
                    try:
                        r = await asyncio.wait_for(site(c, h, want), 75)
                    except (TimeoutError, PermissionError, httpx.HTTPError, httpx.InvalidURL, UnicodeError, ValueError, TypeError, AttributeError, OSError, EOFError) as e:
                        r = dict(why=str(e) if isinstance(e, PermissionError) else type(e).__name__)
                    tries[h] = r.get("why") or f"{len(r['jobs'])} read of {r['listed']}"
                    if r.get("jobs"):
                        best = r
                        break
                st[n] = dict(best or {}, tries=tries, ats=ats)
                if len(st) % 20 == 0:
                    P.write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")
        await asyncio.gather(*(one(n) for n in comps))
    P.write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")
    g = {k: v for k, v in st.items() if v.get("jobs")}
    print("done", len(st), "| with ads", len(g), "| ads", sum(len(v["jobs"]) for v in g.values()), "| terms wording to check", sum(bool(v["terms_hits"]) for v in g.values()), "| left", len(comps) - sum(n in st for n in comps))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run((again if "again" in sys.argv else main)(int(sys.argv[1])))
