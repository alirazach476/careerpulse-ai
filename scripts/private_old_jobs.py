"""Newspaper ads older than a year for private companies of our lists -> reports/pk_jobs/private_old_jobs.json.

Ads are chosen by their title with private_link.RULES. build_combined.py uses them only for companies with no newer real job; every row says the ad is closed."""
import json
from collections import Counter

import pjb_jobs
from pjb_jobs import CUT, R
from private_link import NOT_THIS, RULES


def main():
    heads = {j["page_url"]: j["heading"] for f in ("pjb_raw.json", "pjb_old_raw.json") for j in json.loads((R / f).read_text("utf-8"))["jobs"]}
    rows = {}
    for src in ("pjb_raw.json", "pjb_old_raw.json"):
        for r in pjb_jobs.main(src, "private_old_tmp.json", keep=lambda d: d < CUT):
            h = heads[r["job_url"]]
            c = next((n for n, rx in RULES if rx.search(h)), None)
            if not c or NOT_THIS.search(h):
                continue
            r |= dict(printed_employer=r["company"], company=c, heading=h, closed_note=f"closed (newspaper ad of {r['posted_at']})")
            r["description"] = r["description"].replace(f" at {r['printed_employer']}.", f" at {c}.", 1)
            k = c, r["job_title"].lower()
            if k not in rows or rows[k]["posted_at"] < r["posted_at"]:
                rows[k] = r
    (R / "private_old_tmp.json").unlink()
    out = sorted(rows.values(), key=lambda r: (r["company"], r["posted_at"]))
    (R / "private_old_jobs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
    print(len(out), "older positions at", len({r["company"] for r in out}), "companies")
    return out


if __name__ == "__main__":
    for c, n in Counter(r["company"] for r in main()).most_common():
        print(f"  {c}: {n}")
