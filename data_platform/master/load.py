"""Silver Parquet of the master list -> Postgres. Usage: python -m data_platform.master.load [--force]

One dataset is one transaction: its old rows are replaced only when the new ones are complete.
A dataset already loaded with the same content is skipped, so running twice changes nothing.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import psycopg
import pyarrow.parquet as pq

from data_platform.warehouse.load import connect

SILVER = Path(__file__).resolve().parents[2] / "data/silver_master"
COLS = [
    "ad_hash",
    "record_type",
    "state",
    "text_origin",
    "company",
    "company_norm",
    "title",
    "description",
    "location_raw",
    "country",
    "employment_type",
    "posted_date",
    "last_seen_date",
    "status_note",
    "pay_text",
    "salary_min",
    "salary_max",
    "salary_currency",
    "salary_period",
    "job_url",
    "source",
]
MERGE = """
ANALYZE raw.master_landing; ANALYZE raw.master_landing_skills;
INSERT INTO wh.dim_country (name) SELECT DISTINCT country FROM raw.master_landing WHERE country IS NOT NULL ON CONFLICT DO NOTHING;
INSERT INTO wh.dim_employer (name_norm, display_name)
  SELECT company_norm, mode() WITHIN GROUP (ORDER BY company) FROM raw.master_landing l
  WHERE NOT EXISTS (SELECT 1 FROM wh.dim_employer e WHERE e.name_norm = l.company_norm) GROUP BY 1 ON CONFLICT DO NOTHING;
INSERT INTO wh.dim_skill (skill_norm, name)
  SELECT skill_norm, mode() WITHIN GROUP (ORDER BY skill) FROM raw.master_landing_skills l
  WHERE NOT EXISTS (SELECT 1 FROM wh.dim_skill s WHERE s.skill_norm = l.skill_norm) GROUP BY 1 ON CONFLICT DO NOTHING;
"""
FACT = """
INSERT INTO wh.fact_job_ads (dataset_key, ad_hash, employer_key, country_key, employment_type_key, record_type, state, text_origin, title,
  location_raw, posted_date, last_seen_date, status_note, pay_text, salary_min, salary_max, salary_currency, salary_period, job_url, source)
SELECT %s, l.ad_hash, e.employer_key, c.country_key, t.type_key, l.record_type, l.state, l.text_origin, l.title, l.location_raw,
  l.posted_date, l.last_seen_date, l.status_note, l.pay_text, l.salary_min, l.salary_max, l.salary_currency, l.salary_period, l.job_url, l.source
FROM raw.master_landing l
JOIN wh.dim_employer e ON e.name_norm = l.company_norm
JOIN wh.dim_employment_type t ON t.code = l.employment_type
LEFT JOIN wh.dim_country c ON c.name = l.country
"""


def copy_in(cur: psycopg.Cursor, folder: Path) -> int:
    n = 0
    for f in sorted(folder.glob("ads-*.parquet")):
        t = pq.read_table(f)
        with cur.copy(f"COPY raw.master_landing ({', '.join(COLS)}) FROM STDIN") as cp:
            for r in zip(*(t.column(c).to_pylist() for c in COLS), strict=True):
                cp.write_row(r)
        with cur.copy("COPY raw.master_landing_skills FROM STDIN") as cp:
            for h, sk, how in zip(
                *(t.column(c).to_pylist() for c in ("ad_hash", "skills", "skill_origins")), strict=True
            ):
                for s, o in zip(sk or (), how or (), strict=True):
                    cp.write_row((h, s, s.lower(), o))
        n += t.num_rows
    return n


def load_one(conn: psycopg.Connection, folder: Path, force: bool = False) -> int | None:
    """rows loaded, or None when this version is already there"""
    m, t0 = json.loads((folder / "manifest.json").read_text("utf-8")), time.time()
    last = conn.execute(
        "SELECT fingerprint FROM raw.master_loads WHERE dataset=%s ORDER BY load_id DESC LIMIT 1",
        (m["dataset"],),
    ).fetchone()
    conn.commit()
    if last and last[0] == m["content"] and not force:
        return None
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("TRUNCATE raw.master_landing, raw.master_landing_skills")
        n = copy_in(cur, folder)
        if n != m["rows"]:
            raise ValueError(f"{m['dataset']}: manifest says {m['rows']} rows, files hold {n}")
        cur.execute(
            """INSERT INTO wh.dim_dataset (name, file, is_ai) VALUES (%s,%s,%s)
                       ON CONFLICT (name) DO UPDATE SET file=EXCLUDED.file, is_ai=EXCLUDED.is_ai RETURNING dataset_key""",
            (m["dataset"], m["file"], m["ai_profile"] == m["rows"]),
        )
        key = cur.fetchone()[0]
        cur.execute(MERGE)
        cur.execute("DELETE FROM wh.fact_job_ads WHERE dataset_key=%s", (key,))
        cur.execute(FACT, (key,))
        if cur.rowcount != n:
            raise ValueError(f"{m['dataset']}: {n} rows read but {cur.rowcount} stored")
        cur.execute(
            """INSERT INTO wh.job_ad_texts SELECT f.ad_key, l.description FROM raw.master_landing l
                       JOIN wh.fact_job_ads f ON f.dataset_key=%s AND f.ad_hash=l.ad_hash WHERE l.description IS NOT NULL""",
            (key,),
        )
        cur.execute(
            """INSERT INTO wh.bridge_ad_skill SELECT f.ad_key, s.skill_key, min(l.origin) FROM raw.master_landing_skills l
                       JOIN wh.fact_job_ads f ON f.dataset_key=%s AND f.ad_hash=l.ad_hash
                       JOIN wh.dim_skill s USING (skill_norm) GROUP BY 1, 2""",
            (key,),
        )
        cur.execute(
            "INSERT INTO raw.master_loads (dataset, fingerprint, rows_read, rows_loaded, rows_rejected, seconds) VALUES (%s,%s,%s,%s,%s,%s)",
            (m["dataset"], m["content"], m["read"], n, m["rejected"], round(time.time() - t0, 1)),
        )
        cur.execute("TRUNCATE raw.master_landing, raw.master_landing_skills")
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="load again even when nothing changed")
    force, t0, total = ap.parse_args().force, time.time(), 0
    folders = sorted(f.parent for f in SILVER.glob("*/manifest.json") if not f.parent.name.startswith("_"))
    with connect() as conn:
        for d in folders:
            n = load_one(conn, d, force)
            total += n or 0
            print(
                f"[{time.time() - t0:.0f}s] {d.name}: {'unchanged' if n is None else f'{n} rows'}", flush=True
            )
        conn.commit()
        conn.autocommit = True
        if total:
            conn.execute(
                "ANALYZE wh.fact_job_ads; ANALYZE wh.bridge_ad_skill; ANALYZE wh.dim_employer; ANALYZE wh.dim_skill"
            )
    print(total, "rows loaded in", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
