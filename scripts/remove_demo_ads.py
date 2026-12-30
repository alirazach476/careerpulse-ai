"""Last pass over the India, US, UK, Canada, Australia, Germany, UAE, Saudi, Qatar, Kuwait, Bahrain, Oman, Singapore, Malaysia, Indonesia, Philippines, Thailand, Vietnam, Japan and South Korea, China, Hong Kong, Macau, Taiwan and France files: drop ads from demo, sandbox, test and student-event boards, and ads that say they are made up.
Run after any of the *_open_apply.py builders and before build_all_jobs.py."""
import csv
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from user_list_companies import ROOT, key

BOARD = re.compile(r"(?i)://[^/]+/(?:leverdemo\w*|salesdemo[\w-]*|demo\.[\w.]+|[\w-]+-sandbox|seisandbox|belli-test1|swish-dental-test|happydance-partnership-integration|oats-testing|testbox-[\w-]+|testnisc|example|testagency[\w-]*|ncc-2024---test-1|usasurveyjob|jshiddenevents)(?:/|$)|://jobs\.gem\.com/[\w-]*sandbox")
TEXT = re.compile(r"(?i)fictional job|lorem ipsum|\bexample org is\b|this is a (?:test|demo|fake) (?:job|posting|ad)\b|demo job listing")


def clean(tag):
    csv.field_size_limit(10**9)
    f = ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv"
    tmp, n, gone, names = f.with_suffix(".tmp"), 0, Counter(), set()
    with f.open(encoding="utf-8-sig") as src, tmp.open("w", newline="", encoding="utf-8-sig") as dst:
        rd = csv.DictReader(src)
        w = csv.DictWriter(dst, rd.fieldnames)
        w.writeheader()
        for r in rd:
            if BOARD.search(r["job_url"]) or TEXT.search(r["description"]):
                gone[r["company"]] += 1
                continue
            n += 1
            names.add(key(r["company"]))
            w.writerow(r)
    os.replace(tmp, f)
    return f"{tag}: {n} jobs, {len(names)} employers, removed {sum(gone.values())} {gone.most_common(30)}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with ProcessPoolExecutor(4) as pool:
        print(*pool.map(clean, sys.argv[1:] or ("india", "usa", "uk", "canada", "australia", "germany", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman", "singapore", "malaysia", "indonesia", "philippines", "thailand", "vietnam", "japan", "korea", "china", "hongkong", "macau", "taiwan", "france", "pakistan", "italy", "newzealand", "southafrica", "westindies", "bangladesh", "russia")), sep="\n")
