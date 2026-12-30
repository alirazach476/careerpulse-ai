"""Employer names of the Open-Apply job boards as their own ads spell them -> data/reference/board_names_from_ads.json {board: name}

Usage: collect_board_names.py FOLDER   (only boards the project has no name for; india_open_apply.names() reads the result)
"""
import json
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from board_names import readable, vocabulary
from india_open_apply import names, squash
from usa_month_jobs import quick_text
from usa_open_apply import spelled
from user_list_companies import ROOT

OUT = ROOT / "data/reference/board_names_from_ads.json"


def samples(f):
    """up to four ad texts of each board in one file"""
    pf, out = pq.ParquetFile(f), defaultdict(list)
    for g in range(pf.num_row_groups):
        n, keep = Counter({b: len(v) for b, v in out.items()}), []
        slugs = [(s or "").split("/")[0] for s in pf.read_row_group(g, columns=["source_slug"]).column(0).to_pylist()]
        for i, s in enumerate(slugs):
            if s and n[s] < 4:
                n[s] += 1
                keep.append(i)
        if not keep:
            continue
        for i, t in zip(keep, pf.read_row_group(g, columns=["description_html"]).column(0).take(keep).to_pylist()):
            if t:
                out[slugs[i]].append(quick_text(t)[:6000])
    return dict(out)


def name(a):
    board, texts, vocab = a
    return board, spelled(board, texts) or readable(board, texts, vocab)


def main(folder):
    OUT.unlink(missing_ok=True)
    known, files = names(), []
    for src in sorted({f.stem.split("_")[1] for f in Path(folder).glob("*.parquet")}):
        mine = [f for f in sorted(Path(folder).glob(f"*_{src}.parquet")) if pq.ParquetFile(f).metadata.row_group(0).column([x.name for x in pq.ParquetFile(f).schema].index("description_html")).total_compressed_size > 10**5]
        files += mine[::-1][:: max(1, len(mine) // 5)][:6]
    texts = defaultdict(list)
    with ProcessPoolExecutor(4) as pool:
        for part in pool.map(samples, files):
            for b, t in part.items():
                if len(texts[b]) < 8:
                    texts[b] += t
    vocab = vocabulary(t for v in texts.values() for t in v)
    todo = [b for b in texts if squash(b) not in known and re.sub(r"\d+$", "", squash(b)) not in known]
    got = {b: n for b, n in (name((b, texts[b], vocab)) for b in todo) if n}
    OUT.write_text(json.dumps(dict(sorted(got.items())), ensure_ascii=False, indent=0), "utf-8")
    print(len(files), "files", len(texts), "boards", len(todo), "without a name,", len(got), "named from their ads")


if __name__ == "__main__":
    main(sys.argv[1])
