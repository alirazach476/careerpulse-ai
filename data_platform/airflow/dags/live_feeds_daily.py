"""Collects the approved job feeds once a day, loads them, then rebuilds and tests the dbt models.

Only sources marked `approved` in configs/sources.yaml get a task.
Each keeps its own minimum time between runs.
"""

from __future__ import annotations

from datetime import datetime

import yaml
from airflow import DAG
from airflow.operators.empty import EmptyOperator
from careerpulse_common import DEFAULTS, HOME, PY, dbt_build, step

with open(f"{HOME}/configs/sources.yaml", encoding="utf-8") as f:
    SOURCES = [
        s["source_id"]
        for s in yaml.safe_load(f)["sources"]
        if s["permission_status"] == "approved" and s.get("connector")
    ]

with DAG(
    "live_feeds_daily",
    description=__doc__.splitlines()[0],
    start_date=datetime(2026, 12, 1),
    schedule="0 3 * * *",
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULTS,
    tags=["bronze", "silver", "gold"],
):
    # no automatic retry: a feed that refused us must not be asked again minutes later
    collect = [step(f"collect_{s}", f"{PY} -m ingestion.run --source {s}", retries=0) for s in SOURCES]
    load = step(
        "load_warehouse", f"{PY} -m data_platform.warehouse.load", trigger_rule="all_done"
    )  # one broken feed must not stop the others
    build = dbt_build("--exclude path:models/master path:models/analytics")
    done = EmptyOperator(
        task_id="all_steps_ok", trigger_rule="all_success"
    )  # turns the run red when any feed failed
    collect >> load >> build >> done
    collect >> done
