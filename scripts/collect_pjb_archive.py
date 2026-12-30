"""PakistanJobsBank archive: read the ad titles of each day, then open only the ads of institutions that still lack a real job.

Same rules as collect_pjb_punjab.py: 4 workers with a pause, stops at the first 403 or 429.
Usage: collect_pjb_archive.py titles FROM_DATE TO_DATE   -> pjb_titles.json
       collect_pjb_archive.py ads FILE_WITH_URLS         -> added to pjb_old_raw.json
"""
import asyncio
import html
import json
import re
import sys
from datetime import date, timedelta

from collect_pjb_punjab import R, parse_pjb, run


def parse_day(t, url):
    ads = {i: html.unescape(h) for i, h in re.findall(r'id="Contents_AdsList_[^"]*" href="/Jobs/(\d+)/[^"]*">(.*?)</a>', t)}
    return dict(url=url, date=re.search(r"\d{4}-\d\d-\d\d", url)[0], ads=ads)


if __name__ == "__main__":
    mode = sys.argv[1]
    out = R / ("pjb_titles.json" if mode == "titles" else "pjb_old_raw.json")
    old = {j["url"]: j for j in json.loads(out.read_text("utf-8"))["jobs"]} if out.exists() else {}
    if mode == "titles":
        a, b = date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
        urls = [f"https://www.pakistanjobsbank.com/Jobs-in-Pakistan/{b - timedelta(days=n)}/" for n in range((b - a).days + 1)]
        asyncio.run(run(urls, parse_day, out, old))
    else:
        asyncio.run(run(open(sys.argv[2]).read().split(), parse_pjb, out, old))
