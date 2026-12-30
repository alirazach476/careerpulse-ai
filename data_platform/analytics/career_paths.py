"""Rebuilds the career-path tables behind the roadmaps. Usage: python -m data_platform.analytics.career_paths"""
from __future__ import annotations

import time
from pathlib import Path

from data_platform.warehouse.load import connect


def main() -> None:
    t0 = time.time()
    with connect() as conn:
        conn.execute((Path(__file__).parents[1] / "warehouse/schema/refresh_career_paths.sql").read_text(encoding="utf-8"))
        n = conn.execute("SELECT kind, count(*) FROM wh.career_path GROUP BY 1").fetchall()
    print({k: c for k, c in n}, f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
