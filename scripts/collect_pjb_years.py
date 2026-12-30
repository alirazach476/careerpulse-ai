"""Every unread PakistanJobsBank ad of 2023-2025 -> reports/pk_jobs/pjb_years_raw.json (same rules and pace as collect_pjb_punjab.py; stops at the first 403 or 429; run again to go on)."""
import asyncio
import json
import re

from collect_pjb_punjab import R, parse_pjb, run

FIRST, LAST = "2023-01-01", 73334


def ids(name):
    p = R / name
    return {int(re.search(r"/Jobs/(\d+)", j["url"])[1]): j for j in json.loads(p.read_text("utf-8"))["jobs"]} if p.exists() else {}


if __name__ == "__main__":
    out = "pjb_years_raw.json"
    have = set(ids("pjb_raw.json")) | set(ids("pjb_old_raw.json"))
    listed = {int(i) for d in json.loads((R / "pjb_titles.json").read_text("utf-8"))["jobs"] if d["date"] >= FIRST for i in d["ads"]}
    listed |= set(range(max(listed) + 1, LAST + 1))  # the day lists stop at the start of 2025; later numbers follow on
    todo = sorted(listed - have, reverse=True)
    print(len(todo), "ads to read, from", todo[0], "down to", todo[-1], flush=True)
    asyncio.run(run([f"https://www.pakistanjobsbank.com/Jobs/{i}/" for i in todo], parse_pjb, R / out, {j["url"]: j for j in ids(out).values()}))
