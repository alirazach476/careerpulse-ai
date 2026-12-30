"""Find each listed company's official public job board. Usage: global_find.py greenhouse|lever|ashby|workday. Resumable."""
import asyncio
import json
import re
import sys

import httpx
from global_companies import ROOT, key, load

UA = "Mozilla/5.0 (compatible; student-research-job-index)"
R = ROOT / "reports/global_jobs"
URL = dict(greenhouse="https://boards-api.greenhouse.io/v1/boards/{}", lever="https://api.lever.co/v0/postings/{}?mode=json&limit=3",
           ashby="https://api.ashbyhq.com/posting-api/job-board/{}")
# Workday tenant ids that are not simply the company's name; each is still checked before use
WD = {"Wells Fargo": "wf", "Bank of America": "ghr", "Fidelity Investments": "fmr", "Northrop Grumman": "ngc", "Procter & Gamble": "pg", "TD": "td",
      "Hewlett Packard Enterprise": "hpe", "Jones Lang LaSalle": "jll", "Johnson Controls": "jci", "Merck": "msd", "Samsung Electronics": "sec",
      "Cleveland Clinic": "ccf", "S&P Global": "spgi", "The Ohio State University": "osu", "Applied Materials": "amat", "BD": "bdx", "RTX": "globalhr",
      "bp": "bpinternational", "Warner Bros. Discovery": "warnerbros", "General Dynamics Information Technology": "gdit", "Eli Lilly and Company": "lilly",
      "Northern Trust": "ntrs", "Gallagher": "ajg", "GE HealthCare": "gehc", "Massachusetts General Hospital": "massgeneralbrigham", "Mondelēz International": "mdlz",
      "LexisNexis Legal & Professional": "relx", "Wolters Kluwer": "wk", "Hitachi Vantara": "hitachi", "Cox Automotive": "cox",
      "Vanderbilt University Medical Center": "vumc", "Capital Group": "capgroup", "American Family Insurance": "amfam", "Biogen": "biibhr", "Airbus": "ag",
      "Lincoln Financial": "lfg", "Charles River Laboratories": "crl", "Booz Allen Hamilton": "bah", "Morgan Stanley": "ms", "Johnson & Johnson": "jj",
      "Bristol Myers Squibb": "bristolmyerssquibb", "Deutsche Bank": "db", "Walt Disney Company": "disney", "The Home Depot": "homedepot",
      "Kimberly-Clark": "kimberlyclark", "Magna International": "magna", "BMO Financial Group": "bmo", "Lowe's Home Improvement": "lowes", "Expedia Group": "expedia",
      "Intel Corporation": "intel", "Micron Technology": "micron", "Capital One": "capitalone", "AT&T": "att", "Huntington Bank": "huntington", "ExxonMobil": "exxonmobil",
      "Sherwin-Williams": "sherwin", "Dollar Tree": "dollartree", "University of Pennsylvania": "wd1.upenn", "Citizens": "citizensbank", "Brigham Young University (BYU)": "byu",
      "Rocket": "rocketcompanies", "WD": "wdc", "University of Chicago": "uchicago", "NCR Corporation": "ncr", "University of Virginia": "uva",
      "Georgia Tech": "gatech", "Baylor Scott & White Health": "bswhealth", "University of Texas at Austin": "utaustin", "Washington University in St. Louis": "wustl",
      "Northwestern Mutual": "northwesternmutual", "WM": "wastemanagement", "University of Minnesota": "umn", "Penn State": "psu", "UC San Francisco": "ucsf",
      "Children's Hospital of Philadelphia": "chop", "Boston Children's Hospital": "bostonchildrens", "Toyota North America": "toyota", "Texas Health Resources": "texashealth",
      "Navy Federal Credit Union": "nfcu", "Principal Financial Group": "principal", "The Hartford": "thehartford", "Motorola Mobility": "motorola",
      "Purdue University": "purdue", "BNSF Railway": "bnsf", "Ingram Micro": "ingrammicro", "NYU Langone Health": "nyulangone", "Lenovo": "lenovo", "MUFG": "mufgub",
      "Memorial Sloan Kettering Cancer Center": "msk", "University of Miami": "umiami", "Paramount": "paramount", "Advocate Aurora Health": "aah", "Atrium Health": "aah",
      "Healthcare Service": "hcsc", "Health Care Service Corporation": "hcsc", "Marsh": "mmc", "US Foods": "usfoods", "Sanofi": "sanofi", "PNC Financial Services Group": "pnc",
      "Alliance": "alliance", "Dell Technologies": "dell", "Elevance Health": "elevancehealth", "National Instruments": "ni", "The Coca-Cola Company": "coke",
      "Colgate-Palmolive": "colgate", "Farmers Insurance Group": "farmers", "Burlington Stores": "burlington", "Michaels": "michaels", "Trane Technologies": "tranetechnologies"}


def slugs(n):
    n = re.sub(r"\(.*?\)", "", n.lower()).replace("&", " and ").replace("'", "").replace(".", "").replace("é", "e").replace("è", "e").replace("ē", "e")
    w = [x for x in re.sub(r"[^a-z0-9]+", " ", n).split() if x != "the"]
    s = list(w)
    while len(s) > 1 and s[-1] in {"inc", "company", "corporation", "group", "technologies", "technology", "international", "systems", "us", "co", "solutions", "stores", "companies", "restaurants"}:
        s.pop()
    return [x for x in dict.fromkeys(("".join(w), "".join(s), "-".join(s))) if len(x) > 1]


async def boards(c, prov, comps, st, save):
    for n in comps:
        for s in slugs(n):
            if f"{n}|{s}" in st:
                continue
            r = await c.get(URL[prov].format(s))
            if r.status_code in (403, 429):
                return print(prov, "refused", r.status_code, "at", len(st))
            v = None
            if r.status_code == 200:
                d = r.json()
                if prov == "greenhouse":
                    v = dict(name=d.get("name"), sample=(d.get("content") or "")[:150])
                elif prov == "lever" and d:
                    v = dict(sample=d[0]["descriptionPlain"][:300], title=d[0]["text"], mentions=any(key(n) in key(j["descriptionPlain"] + j.get("additionalPlain", "")) for j in d))
                elif prov == "ashby" and d.get("jobs"):
                    v = dict(count=len(d["jobs"]), sample=d["jobs"][0].get("descriptionPlain", "")[:300], mentions=any(key(n) in key(j.get("descriptionPlain", "")) for j in d["jobs"]))
            st[f"{n}|{s}"] = v
            await asyncio.sleep(1.0 if prov == "lever" else 0.35)
        if len(st) % 50 == 0:
            save()


async def workday(c, dcs, comps, st, save):
    """A tenant that is not on a data centre answers 422; the right one publishes robots.txt with its site map."""
    async def dc(d, todo):
        for n, s in todo:
            k = f"{n}|{s}.{d}"
            if k in st:
                continue
            r = await c.get(f"https://{s}.{d}.myworkdayjobs.com/robots.txt")
            if r.status_code == 429:
                print(d, "asked us to slow down; waiting 60 s", flush=True)
                await asyncio.sleep(60)
                r = await c.get(f"https://{s}.{d}.myworkdayjobs.com/robots.txt")
                if r.status_code == 429:
                    return print(d, "still refusing; stopped at", len(st))
            m = re.findall(r"(?i)sitemap:\s*(\S+)", r.text) if r.status_code == 200 else []
            st[k] = m or None
            await asyncio.sleep(0.5)
            if len(st) % 100 == 0:
                save()
    todo = [(n, s) for n in comps for s in ([WD[n].split(".")[-1]] if n in WD else slugs(n)[:2]) if "-" not in s]
    await asyncio.gather(*(dc(d, todo) for d in dcs))


async def main(prov):
    p = R / f"find_{prov}.json"
    st = json.loads(p.read_text("utf-8")) if p.exists() else {}
    comps = list(dict.fromkeys(r["hires_through"] for r in load()))

    def save():
        p.write_text(json.dumps(st, ensure_ascii=False, indent=0), "utf-8")

    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=25, follow_redirects=True, transport=httpx.AsyncHTTPTransport(retries=2)) as c:
        try:
            await (workday(c, ("wd1", "wd5", "wd3", "wd12"), comps, st, save) if prov == "workday" else boards(c, prov, comps, st, save))
        finally:
            save()
    print(prov, "tried", len(st), "found", sum(bool(v) for v in st.values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(sys.argv[1]))
