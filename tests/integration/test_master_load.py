"""Bulk loader of the master list: real Postgres, throwaway database, made-up rows only."""

import json

import psycopg
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from data_platform.master import load as ml
from data_platform.master.silver import SCHEMA
from data_platform.warehouse.load import connect
from tests.integration.test_warehouse import db, pytestmark  # noqa: F401


def ad(i, **kw):
    r = dict.fromkeys(SCHEMA.names) | dict(
        ad_hash=f"h{i}",
        dataset="Test",
        record_type="real",
        state="open",
        text_origin="employer",
        company="Test Co",
        company_norm="testco",
        title=f"Role {i} (SYNTHETIC)",
        description="text",
        employment_type="full_time",
        source="test",
        country="Spain",
        skills=["Python", "SQL"],
        skill_origins=["stated", "ai"],
        long_phrases=0,
    )
    return r | kw


def put(folder, ads, mark, rows=None):
    folder.mkdir(exist_ok=True)
    pq.write_table(pa.Table.from_pylist(ads, SCHEMA), folder / "ads-000.parquet")
    n = len(ads) if rows is None else rows
    (folder / "manifest.json").write_text(
        json.dumps(
            dict(
                dataset="Test",
                file="t.csv",
                content=mark,
                read=n,
                rows=n,
                rejected=0,
                real=n,
                real_closed=0,
                ai_profile=0,
            )
        ),
        "utf-8",
    )


def count(c, table):
    return c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_load_skip_replace_and_failed_load(db, tmp_path):  # noqa: F811
    d = tmp_path / "test"
    put(d, [ad(1), ad(2)], "v1")
    with connect() as c:
        assert ml.load_one(c, d) == 2
        assert ml.load_one(c, d) is None  # same version again
        assert (count(c, "wh.fact_job_ads"), count(c, "wh.bridge_ad_skill"), count(c, "wh.dim_employer")) == (
            2,
            4,
            1,
        )

        put(d, [ad(2), ad(3), ad(4)], "v2")  # ad 1 gone, two new ones
        assert ml.load_one(c, d) == 3
        assert {h for (h,) in c.execute("SELECT ad_hash FROM wh.fact_job_ads")} == {"h2", "h3", "h4"}
        assert count(c, "wh.job_ad_texts") == 3

        put(d, [ad(9)], "v3", rows=5)  # files do not hold what the manifest promises: the old rows must stay
        with pytest.raises(ValueError, match="manifest says 5"):
            ml.load_one(c, d)
        assert count(c, "wh.fact_job_ads") == 3 and count(c, "raw.master_loads") == 2


def test_ai_profile_can_not_be_stored_as_a_vacancy(db, tmp_path):  # noqa: F811
    d = tmp_path / "test"
    put(d, [ad(1, record_type="ai_profile", state="open", text_origin="ai")], "v1")
    with connect() as c, pytest.raises(psycopg.errors.CheckViolation):
        ml.load_one(c, d)
