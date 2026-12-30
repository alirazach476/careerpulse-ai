"""South Africa's Public Service Vacancy Circulars -> data/reference/southafrica/circulars/<year>-<number>.pdf

Terms (https://www.dpsa.gov.za/terms-of-use/, read 2026-12-27): copying is allowed for non-commercial information; robots are allowed if they do not slow the site;
only the home page may be linked. So: one file at a time and a pause after each.
Usage: collect_dpsa_circulars.py [year ...]   without a year: the circulars listed on the site's page; with years: also the older ones it still holds under the same file name;
with the word govza: the ones kept on www.gov.za (same non-commercial terms), by the file names in data/reference/southafrica/govza_circulars.txt.
"""
import re
import subprocess
import sys
import time
from urllib.parse import quote, urljoin

import httpx
from user_list_companies import ROOT

SITE, OUT = "https://www.dpsa.gov.za", ROOT / "data/reference/southafrica/circulars"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=120, follow_redirects=True) as c:
        pages = {SITE + "/newsroom/psvc/"}
        found = set(re.findall(r"/newsroom/psvc/circular-\d+-of-\d{4}/", c.get(SITE + "/newsroom/psvc/").text)) | {"/newsroom/psvc/circular-29-of-2026/"}
        print(len(found), "circulars listed", len(pages))
        for p in sorted(found, reverse=True):
            n, y = re.search(r"circular-(\d+)-of-(\d+)", p).groups()
            dst = OUT / f"{y}-{int(n):02d}.pdf"
            if dst.exists():
                continue
            time.sleep(3)
            page = c.get(SITE + p)
            if page.status_code in (403, 429):
                print("stopped by the site", page.status_code)
                return
            full = [h for h in re.findall(r"href=['\"]([^'\"]+\.pdf)", page.text, re.I) if re.search(r"circular", h, re.I) and f"/{y}/" in h]
            if not full:
                print(p, "no full document")
                continue
            time.sleep(3)
            r = c.get(urljoin(SITE, full[0]))
            if r.status_code in (403, 429):
                print("stopped by the site", r.status_code)
                return
            if r.content[:4] == b"%PDF":
                dst.write_bytes(r.content)
            print(dst.name, r.status_code, len(r.content), flush=True)


def older(year):
    """the whole of one year, newest first, by the file name the site uses for every circular"""
    missing = []
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=120, follow_redirects=True) as c:
        for n in range(48, 0, -1):
            dst = OUT / f"{year}-{n:02d}.pdf"
            if dst.exists():
                continue
            time.sleep(4)
            r = c.get(f"{SITE}/dpsa2g/documents/vacancies/{year}/PSV%20CIRCULAR%20{n:02d}%20of%20{year}.pdf")
            if r.status_code in (403, 429):
                print("stopped by the site", r.status_code)
                return
            if r.content[:4] == b"%PDF":
                dst.write_bytes(r.content)
                print(dst.name, len(r.content), flush=True)
            else:
                missing.append(n)
    print(year, "not there:", missing, flush=True)


def govza():
    """named by the number printed in the document; the national and provincial halves of one circular become <number>, <number>b"""
    done_file = OUT.parent / "govza_done.txt"
    done = done_file.read_text(encoding="utf-8").splitlines() if done_file.exists() else []
    dropped = 0
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)", "Connection": "close"}, timeout=120, follow_redirects=True) as c:
        for name in (OUT.parent / "govza_circulars.txt").read_text(encoding="utf-8").splitlines():
            if name in done:
                continue
            time.sleep(6)
            try:
                r = c.get("https://www.gov.za/sites/default/files/" + quote(name))
                dropped = 0
            except httpx.TransportError as e:
                print(name, type(e).__name__, flush=True)
                dropped += 1
                if dropped == 2:
                    print("two dropped connections in a row; stopped")
                    return
                time.sleep(60)
                continue
            if r.status_code in (403, 429):
                print("stopped by the site", r.status_code)
                return
            if r.content[:4] != b"%PDF":
                print(name, "not there", r.status_code, flush=True)
                continue
            tmp = OUT / "new.tmp"
            tmp.write_bytes(r.content)
            text = subprocess.run(["pdftotext", "-l", "2", "-enc", "UTF-8", str(tmp), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
            m = re.search(r"PUBLICATION\s+NO\.?\s*(\d+)\s+[O0]F\s+(20\d\d)", text)
            if not m:
                print(name, "no number inside", text[:120], flush=True)
                continue
            stem = f"{m[2]}-{int(m[1]):02d}"
            dst = next(OUT / f"{stem}{x}.pdf" for x in ("", *"bcdefgh") if not (OUT / f"{stem}{x}.pdf").exists())
            tmp.replace(dst)
            with done_file.open("a", encoding="utf-8") as f:
                f.write(name + "\n")
            print(dst.name, len(r.content), name, flush=True)


if __name__ == "__main__":
    for y in sys.argv[1:]:
        govza() if y == "govza" else older(int(y))
    if not sys.argv[1:]:
        main()
