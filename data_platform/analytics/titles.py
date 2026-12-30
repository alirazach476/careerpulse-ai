"""Fills wh.title_features. Usage: python -m data_platform.analytics.titles

Only titles that are new, or were read with older rules, are worked out again.
"""
from __future__ import annotations

import hashlib
import os
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from data_platform.analytics import title_rules
from data_platform.warehouse.load import connect

RULES = hashlib.sha256(Path(title_rules.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]
WORKERS = int(os.environ.get("SILVER_WORKERS", "6"))


def work(titles: list[str]) -> list[tuple]:
    return [(t, *title_rules.features(t), RULES) for t in titles]


def chunks(rows: list[str], n: int = 5000) -> Iterator[list[str]]:
    for i in range(0, len(rows), n):
        yield rows[i : i + n]


def main() -> None:
    t0 = time.time()
    with connect() as conn, ProcessPoolExecutor(WORKERS) as pool:
        todo = [r[0] for r in conn.execute(
            """SELECT DISTINCT f.title FROM wh.fact_job_ads f LEFT JOIN wh.title_features t ON t.title = f.title AND t.rules = %s
               WHERE f.record_type <> 'ai_profile' AND t.title IS NULL""", (RULES,))]
        conn.execute("CREATE TEMP TABLE _t (LIKE wh.title_features) ON COMMIT DROP")
        with conn.cursor() as cur, cur.copy("COPY _t FROM STDIN") as cp:
            for part in pool.map(work, chunks(todo)):
                for row in part:
                    cp.write_row(row)
        conn.execute("DELETE FROM wh.title_features t USING _t WHERE t.title = _t.title")
        conn.execute("INSERT INTO wh.title_features SELECT * FROM _t")
        conn.commit()
        conn.autocommit = True
        conn.execute("ANALYZE wh.title_features")
    print(len(todo), "titles read in", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
