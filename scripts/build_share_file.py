"""Rebuilds only reports/all_jobs/all_jobs_safe_to_share.csv from the finished master list."""
import csv
import os
from collections import Counter

from build_all_jobs import COLS, R
from share_rows import shared

if __name__ == "__main__":
    csv.field_size_limit(10**9)
    dst, n = R / "all_jobs/all_jobs_safe_to_share.csv", Counter()
    with (R / "all_jobs/all_jobs.csv").open(encoding="utf-8-sig", newline="") as src, dst.with_suffix(".tmp").open("w", newline="", encoding="utf-8-sig") as out:
        w = csv.DictWriter(out, [*COLS, "credit"], extrasaction="ignore")
        w.writeheader()
        for r in csv.DictReader(src):
            if p := shared(r):
                w.writerow(p)
                n[p["record_type"]] += 1
    os.replace(dst.with_suffix(".tmp"), dst)
    print(sum(n.values()), "rows safe to share", dict(n))
