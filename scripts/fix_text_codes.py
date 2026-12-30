"""Turns leftover line-break codes (&#xa;) in job texts into real line breaks. Usage: fix_text_codes.py tag [tag ...]"""
import csv
import os
import re
import sys

from user_list_companies import ROOT

CODE = re.compile(r"[ \t]*(?:&(?:amp;)?#(?:xa|xd|10|13);[ \t]*)+", re.I)


def fix(text):
    return re.sub(r"\n{3,}", "\n\n", CODE.sub(lambda m: "\n" * min(2, m[0].count("#")), text)).strip()


def main(tag):
    csv.field_size_limit(10**9)
    path, n, rows = ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv", 0, 0
    with path.open(encoding="utf-8-sig", newline="") as src, path.with_suffix(".tmp").open("w", encoding="utf-8-sig", newline="") as dst:
        rd = csv.DictReader(src)
        w = csv.DictWriter(dst, rd.fieldnames)
        w.writeheader()
        for r in rd:
            rows += 1
            if "&" in r["description"] and CODE.search(r["description"]):
                r["description"], n = fix(r["description"]), n + 1
            w.writerow(r)
    os.replace(path.with_suffix(".tmp"), path)
    print(tag, rows, "rows,", n, "texts repaired")


if __name__ == "__main__":
    for t in sys.argv[1:]:
        main(t)
