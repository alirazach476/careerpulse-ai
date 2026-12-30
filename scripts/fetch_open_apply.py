"""Download missing snapshots of the Open-Apply dataset.  fetch_open_apply.py FOLDER FILELIST.json   (FILELIST: [[path, bytes], ...] from the Hugging Face file tree)

Workable, Lever, Workday, Gem and Rippling files are taken whole. Greenhouse and Ashby files are large and repeat most of the previous day, so for the days
between those already held only the job facts are read (no ad text), by asking the server for just those columns; SmartRecruiters is never taken (its robots.txt shuts bots out).
"""
import datetime
import io
import json
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pyarrow as pa
import pyarrow.parquet as pq

GAP = dict(workable=1, lever=3, gem=7, rippling=7, workday=1, ashby=3, greenhouse=3)
LIGHT = ("ashby", "greenhouse")
BASE = "https://huggingface.co/datasets/edwarddgao/open-apply-jobs/resolve/main/"


def wanted(files, held):
    """dates to add so that no gap between two snapshots of a source is longer than GAP days; always the newest one"""
    have = defaultdict(dict)
    for path, size in files:
        if m := re.search(r"date=([\d-]+)/source=(\w+)/[^/]+\.parquet$", path):
            have[m[2]].setdefault(m[1], []).append((path, size))
    out = []
    for src, gap in GAP.items():
        days = sorted(have[src])
        got = {d for d in days if f"{d}_{src}" in held}
        for d in reversed(days):  # newest first
            near = [abs((datetime.date.fromisoformat(d) - datetime.date.fromisoformat(g)).days) for g in got]
            if d == days[-1] and d not in got or not near or min(near) >= gap and d not in got:
                got.add(d)
                out.append((f"{d}_{src}", have[src][d]))
    return out


class Remote(io.RawIOBase):
    """a file on the server, read piece by piece"""

    def __init__(self, url, size):
        self.url, self.size, self.at, self.web = url, size, 0, httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=120, follow_redirects=True)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, n, whence=0):
        self.at = n + (0, self.at, self.size)[whence]
        return self.at

    def read(self, n=-1):
        n = self.size - self.at if n is None or n < 0 else min(n, self.size - self.at)
        if n <= 0:
            return b""
        for wait in (5, 20, 60, 0):
            r = self.web.get(self.url, headers={"Range": f"bytes={self.at}-{self.at + n - 1}"})
            if r.status_code == 206:
                self.at += n
                return r.content
            time.sleep(wait)
        raise httpx.HTTPError(f"status {r.status_code}")


def facts_only(folder, name, path, size):
    """the file without its ad texts (left empty), a tenth of the download"""
    pf = pq.ParquetFile(pa.PythonFile(Remote(BASE + path, size), mode="r"), pre_buffer=True)
    t = pf.read(columns=[c for c in pf.schema_arrow.names if c != "description_html"])
    tmp = folder / f"{name}.part"
    pq.write_table(t.append_column("description_html", pa.nulls(len(t), pa.string())), tmp, compression="zstd", row_group_size=20000)
    tmp.rename(folder / f"{name}.parquet")
    return ""


def get(job):
    folder, name, parts = job
    if name.endswith(LIGHT) and len(parts) == 1:
        try:
            return facts_only(folder, name, *parts[0])
        except (httpx.HTTPError, OSError, pa.ArrowException) as e:
            return f"{name}: failed {type(e).__name__}"
    if len(parts) > 1:
        return f"{name}: {len(parts)} parts, skipped"
    dst = folder / f"{name}.parquet"
    tmp = dst.with_suffix(".part")
    for n in range(4):
        try:
            with httpx.stream("GET", BASE + parts[0][0], headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=120, follow_redirects=True) as r:
                if r.status_code in (403, 429):
                    time.sleep(60 * (n + 1))
                    continue
                r.raise_for_status()
                with tmp.open("wb") as f:
                    for b in r.iter_bytes(1 << 20):
                        f.write(b)
            if tmp.stat().st_size == parts[0][1]:
                tmp.rename(dst)
                return ""
        except httpx.HTTPError:
            time.sleep(10)
    return f"{name}: failed"


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    todo = wanted(json.loads(Path(sys.argv[2]).read_text("utf-8")), {p.stem for p in folder.glob("*.parquet")})
    print(len(todo), "files", round(sum(s for _, p in todo for _, s in p) / 1e6), "MB", flush=True)
    if sys.argv[3:] != ["list"]:
        t = time.time()
        with ThreadPoolExecutor(4) as pool:
            for n, msg in enumerate(pool.map(get, [(folder, *x) for x in todo]), 1):
                if msg or n % 20 == 0:
                    print(f"[{time.time() - t:.0f}s]", n, msg, flush=True)
        print("done", flush=True)
