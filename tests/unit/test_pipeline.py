import gzip
from pathlib import Path

import httpx
import pyarrow.parquet as pq
import pytest

from ingestion.core.registry import SourceConfig, SourceNotPermitted, load_registry
from ingestion.core.storage import StateStore
from ingestion.run import run_source
from tests.fixtures import payloads as P


def cfg(sid, connector, **kw):
    base = dict(source_id=sid, name=sid, url="https://x.test", connector=connector,
                collection_method="official_api", permission_status="approved",
                permission_notes="test", min_request_interval_s=0, options={})
    return SourceConfig(**{**base, **kw})


def transport(routes):
    def h(req):
        for frag, body in routes.items():
            if frag in str(req.url):
                return httpx.Response(body, json={}) if isinstance(body, int) else httpx.Response(200, json=body)
        return httpx.Response(404)
    return httpx.MockTransport(h)


async def test_remotive_end_to_end_filters_quarantines_and_detects_unchanged(tmp_path):
    c = cfg("remotive", "remotive", attribution="Source: Remotive",
            options={"categories": ["Data"]})  # display name, case-insensitive
    t = transport({"remotive.com": P.REMOTIVE})
    r1 = await run_source(c, tmp_path, "ua", transport=t)
    assert (r1["status"], r1["fetched"], r1["new"], r1["quarantined"]) == ("success", 2, 1, 1)
    parts = list((tmp_path / "silver" / "source=remotive").rglob("jobs.parquet"))
    row = pq.read_table(parts[0]).to_pylist()[0]
    assert row["attribution"] == "Source: Remotive" and row["work_mode"] == "remote"
    assert row["description_text"] == "Use C++ & .NET with CI/CD."
    raw = list((tmp_path / "bronze").rglob("raw.jsonl.gz"))[0]
    assert len(gzip.open(raw, "rt").read().splitlines()) == 1  # only the valid new record
    assert list((tmp_path / "silver" / "_quarantine").rglob("failed.jsonl"))

    seen = pq.read_table(next((tmp_path / "silver").rglob("seen.parquet"))).to_pylist()
    assert [x["external_id"] for x in seen] == ["1"]
    r2 = await run_source(c, tmp_path, "ua", transport=t, force=True)
    assert r2["unchanged"] == 1 and r2["new"] == 0  # unchanged records are not reprocessed


async def test_rate_limit_gate_skips_recent_run(tmp_path):
    c = cfg("remotive", "remotive", min_hours_between_runs=6)
    t = transport({"remotive.com": P.REMOTIVE})
    await run_source(c, tmp_path, "ua", transport=t)
    r = await run_source(c, tmp_path, "ua", transport=t)
    assert r["status"] == "skipped_rate_limit"


async def test_blocked_source_refused(tmp_path):
    with pytest.raises(SourceNotPermitted):
        await run_source(cfg("rozee", None, permission_status="blocked"), tmp_path, "ua")
    with pytest.raises(SourceNotPermitted):
        await run_source(cfg("x", "remotive", permission_status="pending"), tmp_path, "ua")


async def test_one_failing_board_does_not_stop_others(tmp_path):
    c = cfg("greenhouse_boards", "greenhouse", options={"boards": [
        {"token": "bad", "company": "Bad"}, {"token": "good", "company": "Good"}]})
    t = transport({"boards/bad": 404, "boards/good": P.GREENHOUSE})
    r = await run_source(c, tmp_path, "ua", transport=t)
    assert r["status"] == "partial" and r["new"] == 1 and len(r["partial_errors"]) == 1


async def test_total_failure_recorded_not_raised(tmp_path):
    c = cfg("remotive", "remotive")
    r = await run_source(c, tmp_path, "ua", transport=transport({}))
    assert r["status"] == "failed"
    assert StateStore(tmp_path, "remotive").data["last_failure"]


@pytest.mark.parametrize("sid,conn,body,opts,check", [
    ("greenhouse_boards", "greenhouse", P.GREENHOUSE, {}, lambda j: j["location_raw"] == "Lahore, Pakistan"
        and j["description_text"] == "Build models" and j["salary_min"] is None),
    ("lever_boards", "lever", P.LEVER, {}, lambda j: j["salary_period"] == "month"
        and j["work_mode"] == "hybrid" and j["posted_at"] is not None),
    ("ashby_boards", "ashby", P.ASHBY, {}, lambda j: j["salary_currency"] == "EUR"
        and j["salary_period"] == "year" and j["work_mode"] == "remote"),
])
async def test_board_connectors_normalise(tmp_path, sid, conn, body, opts, check):
    c = cfg(sid, conn, options={"boards": [{"token": "t", "company": "Co"}]})
    r = await run_source(c, tmp_path, "ua", transport=transport({"t": body, "": body}))
    assert r["status"] == "success", r
    jobs = pq.read_table(next((tmp_path / "silver" / f"source={sid}").rglob("jobs.parquet"))).to_pylist()
    assert len(jobs) == 1 and check(jobs[0])  # Ashby's unlisted job excluded


def test_real_registry_is_valid_and_safe():
    reg = load_registry(Path("configs/sources.yaml"))
    assert reg["rozee_pk"].permission_status == "blocked"
    assert reg["linkedin_indeed"].permission_status == "blocked"
    for s in reg.values():
        if s.permission_status == "approved":
            assert s.connector and s.verified_on


async def test_all_boards_failing_is_failed_not_partial(tmp_path):
    async def nosleep(_):
        return None
    c = cfg("lever_boards", "lever", options={"boards": [{"token": "a", "company": "A"}]})
    r = await run_source(c, tmp_path, "ua", transport=transport({}),
                         client_kwargs={"sleep": nosleep, "max_retries": 0})
    assert r["status"] == "failed"


async def test_himalayas_pages_resume_and_partial_status(tmp_path):
    pages = {None: P.himalayas_page([1, 2], "c1"), "c1": P.himalayas_page([3], None)}

    def handler(req):
        return httpx.Response(200, json=pages[req.url.params.get("cursor")])

    c = cfg("himalayas", "himalayas", options={"max_pages_per_run": 1})
    t = httpx.MockTransport(handler)
    r1 = await run_source(c, tmp_path, "ua", transport=t, force=True)
    assert (r1["status"], r1["fetched"], r1["feed_complete"]) == ("partial", 2, False)  # no expiry
    assert StateStore(tmp_path, "himalayas").data["checkpoint"] == {"cursor": "c1"}
    r2 = await run_source(c, tmp_path, "ua", transport=t, force=True)  # resumes at c1, reaches end
    assert (r2["status"], r2["fetched"], r2["new"]) == ("success", 1, 1)
    assert StateStore(tmp_path, "himalayas").data["checkpoint"] == {"cursor": None}
    row = pq.read_table(next((tmp_path / "silver").rglob("jobs.parquet"))).to_pylist()[0]
    assert row["salary_period"] == "year" and row["posted_at"].startswith("2026-12")  # epoch SECONDS
    assert row["location_raw"] == "Pakistan" and row["expires_at"] is not None


async def test_arbeitnow_and_remoteok_normalise(tmp_path):
    a = await run_source(cfg("arbeitnow", "arbeitnow"), tmp_path, "ua", transport=transport(
        {"arbeitnow": P.ARBEITNOW}))
    assert a["status"] == "success" and a["new"] == 1
    row = pq.read_table(next((tmp_path / "silver" / "source=arbeitnow").rglob("jobs.parquet"))).to_pylist()[0]
    assert row["work_mode"] is None  # remote=False is NOT proof of on-site
    r = await run_source(cfg("remoteok", "remoteok"), tmp_path, "ua", transport=transport(
        {"remoteok": P.REMOTEOK}))
    assert r["fetched"] == 2  # legal-notice element skipped
    rows = {x["external_id"]: x for x in pq.read_table(
        next((tmp_path / "silver" / "source=remoteok").rglob("jobs.parquet"))).to_pylist()}
    assert rows["9"]["salary_min"] == 120000 and rows["10"]["salary_min"] is None  # 0 = undisclosed


async def test_smartrecruiters_list_then_detail(tmp_path):
    def h(req):
        body = P.SMARTRECRUITERS_DETAIL if req.url.path.endswith("/111") else P.SMARTRECRUITERS_LIST
        return httpx.Response(200, json=body)
    c = cfg("smartrecruiters_boards", "smartrecruiters",
            options={"boards": [{"token": "t", "company": "Co"}]})
    r = await run_source(c, tmp_path, "ua", transport=httpx.MockTransport(h))
    assert r["status"] == "success" and r["new"] == 1
    row = pq.read_table(next((tmp_path / "silver").rglob("jobs.parquet"))).to_pylist()[0]
    assert row["location_raw"] == "Lahore, Punjab, Pakistan" and row["work_mode"] == "hybrid"
    assert "Build APIs" in row["description_text"] and row["company_name"] == "SrTest"


async def test_skillzdunya_dataset_connector(tmp_path):
    c = cfg("skillzdunya_dataset", "skillzdunya_dataset", attribution="CC BY 4.0",
            options={"path": "tests/fixtures/skillzdunya_sample.csv", "licence": "CC-BY-4.0"})
    r = await run_source(c, tmp_path, "ua")
    assert (r["status"], r["fetched"], r["new"], r["quarantined"]) == ("success", 3, 2, 1)  # blank org
    rows = {x["external_id"]: x for x in pq.read_table(
        next((tmp_path / "silver").rglob("jobs.parquet"))).to_pylist()}
    assert rows["1"]["salary_min"] == 100000 and rows["1"]["salary_max"] == 150000
    assert rows["1"]["salary_currency"] == "PKR" and rows["1"]["salary_period"] is None
    assert rows["1"]["location_raw"] == "Lahore; Karachi" and rows["2"]["location_raw"] == "Punjab"
    assert rows["2"]["salary_min"] == 30000 and rows["1"]["expires_at"].startswith("2026-12-30")
    raw = next((tmp_path / "bronze").rglob("raw.jsonl.gz"))
    assert "sha256" in gzip.open(raw, "rt").read()  # dataset provenance kept in bronze


async def test_workable_widget_connector(tmp_path):
    c = cfg("workable_boards", "workable", options={"boards": [{"token": "t", "company": "Co"}]})
    r = await run_source(c, tmp_path, "ua", transport=transport({"workable.com": P.WORKABLE}))
    assert r["status"] == "success" and r["new"] == 1
    row = pq.read_table(next((tmp_path / "silver").rglob("jobs.parquet"))).to_pylist()[0]
    assert row["company_name"] == "WkTest" and row["location_raw"] == "Lahore, Punjab, Pakistan"
    assert row["work_mode"] is None and row["description_text"] == "Python & SQL"
