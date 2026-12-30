"""Shared pieces of the CareerPulse workflows."""

from __future__ import annotations

from datetime import timedelta

from airflow.operators.bash import BashOperator

HOME = "/opt/careerpulse"
PY = "/opt/airflow/jobs/bin/python"
DBT = "/opt/airflow/dbt/bin/dbt"
DEFAULTS = {
    "owner": "careerpulse",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=3),
}


def step(task_id: str, command: str, **kw) -> BashOperator:
    return BashOperator(task_id=task_id, bash_command=command, cwd=HOME, append_env=True, **kw)


def dbt_build(select: str, **kw) -> BashOperator:
    """builds the tables and runs their quality tests; a failed test fails the task"""
    return BashOperator(
        task_id="dbt_build_and_test",
        bash_command=f"{DBT} build {select}",
        cwd=f"{HOME}/data_platform/dbt",
        append_env=True,
        **kw,
    )
