"""Cleans the master job list, loads it, rebuilds and tests its dbt models, then renews the statistics.

Files that did not change since the last run are skipped by the first two steps.
"""

from __future__ import annotations

from datetime import datetime

from airflow import DAG
from careerpulse_common import DEFAULTS, PY, dbt_build, step

with DAG(
    "master_list_weekly",
    description=__doc__.splitlines()[0],
    start_date=datetime(2026, 12, 1),
    schedule="0 5 * * 0",
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULTS,
    tags=["silver", "gold"],
):
    clean = step("clean_to_parquet", f"{PY} -m data_platform.master.silver")
    load = step("load_warehouse", f"{PY} -m data_platform.master.load")
    titles = step("read_titles", f"{PY} -m data_platform.analytics.titles")
    research = step("statistics", f"{PY} -m data_platform.analytics.research")
    clean >> load >> titles >> dbt_build("--select path:models/master path:models/analytics") >> research
