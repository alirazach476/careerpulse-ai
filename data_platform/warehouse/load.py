"""Load silver Parquet + run state into raw.*, then merge into the wh star schema.

Usage: python -m data_platform.warehouse.load [--data-dir data]
Idempotent: a run already present in raw.job_seen is skipped; the merge is all upserts.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

import psycopg
import pyarrow.parquet as pq
import structlog
from dotenv import load_dotenv

from ingestion.core.registry import load_registry

log = structlog.get_logger()
HERE = Path(__file__).parent
OBS_COLS = ["source_id", "external_id", "run_id", "source_url", "application_url", "title",
            "company_name", "description_text", "description_html", "department", "location_raw",
            "work_mode", "employment_type_raw", "posted_at", "expires_at", "salary_text",
            "salary_min", "salary_max", "salary_currency", "salary_period", "content_hash",
            "collected_at", "parser_version", "attribution"]


def connect() -> psycopg.Connection:
    load_dotenv()
    return psycopg.connect(re.sub(r"^postgresql\+\w+://", "postgresql://", os.environ["DATABASE_URL"]))


def upsert_sources(conn: psycopg.Connection, registry_path: str) -> None:
    for s in load_registry(registry_path).values():
        conn.execute(
            """INSERT INTO wh.dim_source (source_id, name, url, collection_method, permission_status,
               attribution, redistribution_restrictions, geographic_coverage)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (source_id) DO UPDATE SET name=EXCLUDED.name, url=EXCLUDED.url,
               collection_method=EXCLUDED.collection_method, permission_status=EXCLUDED.permission_status,
               attribution=EXCLUDED.attribution,
               redistribution_restrictions=EXCLUDED.redistribution_restrictions,
               geographic_coverage=EXCLUDED.geographic_coverage""",
            (s.source_id, s.name, s.url, s.collection_method, s.permission_status, s.attribution,
             s.redistribution_restrictions, s.geographic_coverage))


def load_runs(conn: psycopg.Connection, data_dir: Path) -> int:
    n = 0
    for f in sorted((data_dir / "_state").glob("*.json")):
        for r in json.loads(f.read_text(encoding="utf-8"))["runs"]:
            if r.get("status") not in ("success", "partial", "failed") or "run_id" not in r:
                continue
            cur = conn.execute(
                """INSERT INTO raw.pipeline_runs (source_id, run_id, status, started_at, fetched,
                   new_count, changed_count, unchanged_count, quarantined, requests, parser_version,
                   partial_errors, error) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT DO NOTHING""",
                (r["source_id"], r["run_id"], r["status"], r["started_at"], r.get("fetched"),
                 r.get("new"), r.get("changed"), r.get("unchanged"), r.get("quarantined"),
                 r.get("requests"), r.get("parser_version"),
                 json.dumps(r.get("partial_errors") or []), r.get("error")))
            n += cur.rowcount
    return n


def load_silver_run(conn: psycopg.Connection, run_dir: Path, source_id: str, run_id: str) -> int:
    seen = pq.read_table(run_dir / "seen.parquet").to_pylist()
    jobs_f = run_dir / "jobs.parquet"
    jobs = pq.read_table(jobs_f).to_pylist() if jobs_f.exists() else []
    with conn.cursor() as cur:
        with cur.copy("COPY raw.job_seen (source_id, run_id, external_id, content_hash) FROM STDIN") as cp:
            for s in seen:
                cp.write_row((source_id, run_id, s["external_id"], s["content_hash"]))
        if jobs:
            cols = ", ".join(OBS_COLS)
            with cur.copy(f"COPY raw.job_observations ({cols}) FROM STDIN") as cp:
                for j in jobs:
                    cp.write_row(tuple(j.get(c) if c != "run_id" else run_id for c in OBS_COLS))
    return len(jobs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "data"))
    ap.add_argument("--registry", default="configs/sources.yaml")
    args = ap.parse_args()
    data_dir = Path(args.data_dir)
    with connect() as conn:
        upsert_sources(conn, args.registry)
        runs = load_runs(conn, data_dir)
        loaded = 0
        for jobs_dir in sorted((data_dir / "silver").glob("source=*/date=*/run=*")):
            source_id = jobs_dir.parts[-3].split("=", 1)[1]
            run_id = jobs_dir.parts[-1].split("=", 1)[1]
            if not (jobs_dir / "seen.parquet").exists():
                log.warning("skip_run_without_seen_file", dir=str(jobs_dir))
                continue
            done = conn.execute("SELECT 1 FROM raw.job_seen WHERE source_id=%s AND run_id=%s LIMIT 1",
                                (source_id, run_id)).fetchone()
            known = conn.execute("SELECT 1 FROM raw.pipeline_runs WHERE source_id=%s AND run_id=%s",
                                 (source_id, run_id)).fetchone()
            if done or not known:
                if not known:
                    log.warning("skip_run_not_in_state", source=source_id, run=run_id)
                continue
            loaded += load_silver_run(conn, jobs_dir, source_id, run_id)
        conn.execute((HERE / "merge.sql").read_text(encoding="utf-8"))
        conn.commit()
    log.info("warehouse_load_complete", new_runs=runs, observations_loaded=loaded)


if __name__ == "__main__":
    main()
