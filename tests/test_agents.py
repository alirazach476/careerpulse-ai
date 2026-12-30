"""Agent tools and the validation agent: input checks, permissions, and that planted faults are removed. No model and no database for these."""
import pytest

from data_platform.agents import tools as A
from data_platform.agents.validate import claim_numbers, validate

EV = {"E1": {"data": {"rows": [{"country": "X", "real_ads": 100, "open_ads": 10, "not_known_closed_ads": 20, "closed_ads": 70}]}, "evidence": {"sample_size": 100}}}


def test_every_tool_has_schema_doc_and_permission():
    assert len(A.REGISTRY) >= 18
    for t in A.REGISTRY.values():
        assert t.doc and t.permission in ("read", "external") and t.errors


def test_invalid_input_is_a_clean_error():
    o = A.call("search_jobs", {"query": "x"})
    assert not o.ok and o.error.startswith("invalid input")
    assert not A.call("get_job_details", {"ad_key": -3}).ok


def test_external_tool_needs_approval_and_agent_permission():
    assert "needs explicit user approval" in A.call("submit_application", {"ad_key": 5}).error
    assert "not allowed" in A.call("search_jobs", {"query": "data analyst"}, allowed={"get_market_overview"}).error
    assert not A.call("nonexistent", {}).ok


def test_sql_tool_rejects_writes():
    o = A.call("execute_approved_analytics_query", {"sql": "DROP TABLE marts.x"})
    assert not o.ok and "rejected" in o.error


def test_forecast_tool_always_refuses():
    o = A.call("forecast_skill_demand", {})
    assert not o.ok and o.insufficient


def test_chart_data_uses_only_given_numbers():
    o = A.call("create_chart_data", {"title": "t", "rows": [{"a": "x", "b": 2}, {"a": "y", "b": 3.5}], "label": "a", "value": "b"})
    assert o.data["values"] == [2.0, 3.5]
    assert not A.call("create_chart_data", {"title": "t", "rows": [{"a": "x"}], "label": "a", "value": "b"}).ok


def test_validation_keeps_supported_and_removes_unsupported():
    good = {"text": "X: 100 real job ads (10 open, 20 not known to be closed, 70 closed).", "evidence": ["E1"], "kind": "statement"}
    bad_number = {"text": "X: 107 real job ads.", "evidence": ["E1"], "kind": "statement"}
    no_ev = {"text": "X has 100 ads.", "evidence": [], "kind": "statement"}
    ghost = {"text": "X has 100 ads.", "evidence": ["E9"], "kind": "statement"}
    kept, issues = validate([good, bad_number, no_ev, ghost], EV)
    assert kept == [good] and len(issues) == 3


def test_validation_checks_percent_format():
    ev = {"E1": {"data": {"rows": [{"share_of_ads_read": 0.636}]}, "evidence": {}}}
    assert validate([{"text": "A (63.6% of ads read)", "evidence": ["E1"]}], ev)[0]
    assert not validate([{"text": "A (70.6% of ads read)", "evidence": ["E1"]}], ev)[0]


def test_validation_catches_inconsistent_evidence():
    bad = {"E1": {"data": {"rows": [{"country": "X", "real_ads": 100, "open_ads": 10, "not_known_closed_ads": 20, "closed_ads": 99}]}, "evidence": {}}}
    assert not validate([{"text": "X: 100 real ads", "evidence": ["E1"]}], bad)[0]


def test_listed_items_must_be_in_evidence():
    ev = {"E1": {"data": {"rows": [{"skill": "SQL"}]}, "evidence": {}}}
    assert validate([{"text": "Skills: SQL", "evidence": ["E1"], "items": ["SQL"]}], ev)[0]
    assert not validate([{"text": "Skills: Magic", "evidence": ["E1"], "items": ["Magic"]}], ev)[0]


@pytest.mark.parametrize("text,expected", [("63.6% of ads", [(63.6, True)]), ("posted 2026-11-25, 6 days ago: https://x.com/job/118133", []), ("1,234 ads and top 10", [(1234.0, False)])])
def test_claim_numbers_ignores_dates_links_and_labels(text, expected):
    assert claim_numbers(text) == expected
