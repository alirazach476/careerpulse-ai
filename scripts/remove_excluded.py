"""Removes jobs of employers whose terms forbid copying, also when a file knows them only by a web-address code. Usage: remove_excluded.py tag [tag ...]"""
import csv
import os
import re
import sys
from collections import Counter

from india_open_apply import BANNED, names, squash
from user_list_companies import ROOT

BOARD = re.compile(r"https?://(?:([^./]+)\.wd\d+\.myworkday|(?:job-)?boards\.(?:eu\.)?greenhouse\.io/([^/?]+)|jobs\.(?:eu\.)?lever\.co/([^/?]+)|jobs\.ashbyhq\.com/([^/?]+))")


def excluded(row, known):
    m = BOARD.match(row["job_url"])
    board = squash(next(filter(None, m.groups()), "")) if m else ""
    return squash(row["company"]) in BANNED or board in BANNED or squash(known.get(board, "")) in BANNED


def main(tag, known):
    path, gone, n = ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv", Counter(), 0
    with path.open(encoding="utf-8-sig", newline="") as src, path.with_suffix(".tmp").open("w", encoding="utf-8-sig", newline="") as dst:
        rd = csv.DictReader(src)
        w = csv.DictWriter(dst, rd.fieldnames)
        w.writeheader()
        for r in rd:
            if excluded(r, known):
                gone[r["company"]] += 1
            else:
                w.writerow(r)
                n += 1
    if gone:
        os.replace(path.with_suffix(".tmp"), path)
    else:
        path.with_suffix(".tmp").unlink()
    print(tag, n, "rows; removed", dict(gone), flush=True)


if __name__ == "__main__":
    csv.field_size_limit(10**9)
    k = names()
    for t in sys.argv[1:]:
        main(t, k)
