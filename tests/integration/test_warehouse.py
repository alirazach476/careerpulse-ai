"""Warehouse integration: real Postgres, throwaway database, synthetic data only."""
import copy
import os
import re
import subprocess
import sys
import uuid

import httpx
import psycopg
import pytest
from dotenv import load_dotenv

from data_platform.warehouse import load as wl
from ingestion.core.registry import SourceConfig
from ingestion.run import run_source
from tests.fixtures import payloads as P

load_dotenv()
ADMIN = re.sub(r"^postgresql\+\w+://", "postgresql://", os.environ.get("DATABASE_URL", ""))
pytestmark = pytest.mark.skipif(not ADMIN, reason="DATABASE_URL not set")


@pytest.fixture
def db(monkeypatch):
    name = "cp_test_" + uuid.uuid4().hex[:8]
    with psycopg.connect(ADMIN, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    url = re.sub(r"/[^/]+$", f"/{name}", ADMIN)
    env = {**os.environ, "DATABASE_URL": url.replace("postgresql://", "postgresql+psycopg://")}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, env=env,
                   capture_output=True)
    monkeypatch.setenv("DATABASE_URL", env["DATABASE_URL"])
    yield url
    with psycopg.connect(ADMIN, autocommit=True) as c:
        c.execute(f"DROP DATABASE {name} WITH (FORCE)")


def gh_payload(ids):
    jobs = []
    for i in ids:
        j = copy.deepcopy(P.GREENHOUSE["jobs"][0])
        j.update(id=i, title=f"Role {i} (SYNTHETIC)", absolute_url=f"https://example.test/gh/{i}")
        jobs.append(j)
    return {"jobs": jobs}


async def _nosleep(_):
    return None


async def ingest(tmp_path, ids, fail=False):
    cfg = SourceConfig(source_id="greenhouse_boards", name="gh", url="https://x.test",
                       connector="greenhouse", collection_method="official_api",
                       permission_status="approved", permission_notes="t",
                       min_request_interval_s=0,
                       options={"boards": [{"token": "t", "company": "Co"}]})
    h = (lambda r: httpx.Response(500)) if fail else (lambda r: httpx.Response(200, json=gh_payload(ids)))
    return await run_source(cfg, tmp_path, "ua", force=True, transport=httpx.MockTransport(h),
                            client_kwargs={"sleep": _nosleep, "max_retries": 1})


def load(tmp_path):
    with wl.connect() as conn:
        wl.upsert_sources(conn, "configs/sources.yaml")
        wl.load_runs(conn, tmp_path)
        for d in sorted((tmp_path / "silver").glob("source=*/date=*/run=*")):
            sid, rid = d.parts[-3].split("=")[1], d.parts[-1].split("=")[1]
            if not conn.execute("SELECT 1 FROM raw.job_seen WHERE source_id=%s AND run_id=%s",
                                (sid, rid)).fetchone() and (d / "seen.parquet").exists():
                wl.load_silver_run(conn, d, sid, rid)
        conn.execute((wl.HERE / "merge.sql").read_text(encoding="utf-8"))
        conn.commit()


def statuses(url):
    with psycopg.connect(url) as c:
        return dict(c.execute("SELECT external_id, status FROM wh.fact_job_postings").fetchall())


async def test_expiry_partial_runs_and_idempotency(db, tmp_path):
    await ingest(tmp_path, [1, 2])
    load(tmp_path)
    assert statuses(db) == {"t:1": "active", "t:2": "active"}

    await ingest(tmp_path, [1])  # job 2 disappears from a COMPLETE run -> expired
    load(tmp_path)
    assert statuses(db) == {"t:1": "active", "t:2": "expired"}

    r = await ingest(tmp_path, [], fail=True)  # failed run must not expire anything
    assert r["status"] == "failed"
    load(tmp_path)
    assert statuses(db) == {"t:1": "active", "t:2": "expired"}

    with psycopg.connect(db) as c:
        before = c.execute("SELECT (SELECT count(*) FROM raw.job_observations), "
                           "(SELECT count(*) FROM wh.fact_job_daily_snapshots), "
                           "(SELECT count(*) FROM wh.fact_pipeline_runs)").fetchone()
    load(tmp_path)  # re-load: nothing changes
    with psycopg.connect(db) as c:
        after = c.execute("SELECT (SELECT count(*) FROM raw.job_observations), "
                          "(SELECT count(*) FROM wh.fact_job_daily_snapshots), "
                          "(SELECT count(*) FROM wh.fact_pipeline_runs)").fetchone()
    assert before == after and before[2] == 3  # 3 runs incl. the failed one


async def test_db_constraints_reject_bad_rows(db, tmp_path):
    with psycopg.connect(db) as c:
        c.execute("INSERT INTO raw.pipeline_runs (source_id,run_id,status,started_at) "
                  "VALUES ('s','r','success',now())")
        base = ("INSERT INTO raw.job_observations (source_id,external_id,run_id,source_url,title,"
                "company_name,content_hash,collected_at,parser_version,salary_min,salary_max,"
                "salary_currency) VALUES ('s','e','r','u','t','c','h',now(),'p',%s,%s,%s)")
        for args in [(9, 1, "USD"), (5, None, None)]:  # min>max ; salary without currency
            with pytest.raises(psycopg.errors.CheckViolation):
                c.execute(base, args)
            c.rollback()
            c.execute("INSERT INTO raw.pipeline_runs (source_id,run_id,status,started_at) "
                      "VALUES ('s','r','success',now())")
