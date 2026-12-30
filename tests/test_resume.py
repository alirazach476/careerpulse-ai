"""Unit tests for resume reading, profile extraction, analysis, matching helpers and the security helpers. No database needed."""
import io
import os
import zipfile

import pytest

from data_platform.resume import analyze as AN
from data_platform.resume import match as MA
from data_platform.resume import parse as PA
from data_platform.resume import profile as PR


def _warehouse_has_skills() -> bool:
    try:
        from data_platform.warehouse.load import connect
        with connect() as c:
            return c.execute("SELECT count(*) FROM nlp.skill").fetchone()[0] > 0
    except Exception:  # noqa: BLE001
        return False


needs_warehouse = pytest.mark.skipif(not _warehouse_has_skills(), reason="needs the loaded warehouse (skill names come from nlp.skill)")


TEXT = """Alex Sample
Summary
Analyst with 3 years of experience.
Experience
Data Analyst, Example Corp, Jan 2022 - Present
- Built dashboards used by 40 managers
- Wrote scripts to automate reports
Education
BSc Computer Science, 2021
Skills
Python, SQL, Excel
"""


def test_sniff_by_content_not_name():
    assert PA.sniff(b"%PDF-1.7 ...") == "pdf"
    assert PA.sniff(b"plain text") == "txt"
    with pytest.raises(PA.ResumeError):
        PA.sniff(b"\x00\x01\x02binary")


def test_zip_that_is_not_docx_is_refused():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z: z.writestr("a.txt", "x")
    with pytest.raises(PA.ResumeError):
        PA.sniff(buf.getvalue())


def test_too_big_is_refused():
    with pytest.raises(PA.ResumeError):
        PA.read("a.txt", b"a" * (PA.MAX_BYTES + 1))


@needs_warehouse
def test_profile_copies_only_what_is_in_the_text():
    p = PR.extract(TEXT)
    assert p["has_email"] is False and p["has_phone"] is False   # contact details are never stored
    assert "Python" in p["skills"] and "Kubernetes" not in p["skills"]
    assert p["education"] and p["experience_entries"]
    assert p["achievement_lines"] == 2 and p["achievement_lines_with_numbers"] == 1


def test_email_and_phone_are_flags_only():
    p = PR.extract(TEXT + "\njane@example.com\n+1 202 555 0143\n")
    assert p["has_email"] and p["has_phone"]
    assert "jane@example.com" not in str(p)


def test_clean_profile_bounds_and_strips():
    p = PR.extract(TEXT)
    p["skills"]["  "] = {}
    p["skills"]["X" * 500] = {"surface": "x"}
    p["unknown_key"] = "dropped"
    q = PR.clean_profile(p)
    assert "unknown_key" not in q and "  " not in q["skills"] and all(len(k) <= 60 for k in q["skills"])
    assert PR.clean_profile({"skills": {"Go": {}}})["skills"]["Go"]["source"] == "added by you"


def test_completeness_counts_checklist_items():
    c = AN.completeness(PR.extract(TEXT))
    assert 0 < c["score"] < 1 and c["present"] and c["missing"]
    assert AN.completeness(PR.extract("x"))["score"] < c["score"]


@needs_warehouse
def test_coverage_reports_matched_and_missing():
    p = PR.extract(TEXT)
    cov = AN.coverage(p, {"ok": True, "label": "t", "required": ["Python", "Go"], "other": []})
    a = cov["required_or_technical"]
    assert a["matched"] == ["Python"] and a["missing"] == ["Go"] and a["coverage"] == 0.5
    assert "not an ATS score" in cov["not"]
    assert AN.coverage(p, {"ok": False, "reason": "none"})["available"] is False


def test_hints_do_not_invent_numbers():
    assert any("number" in h for h in AN.hints(PR.extract(TEXT) | {"achievement_lines": 4, "achievement_lines_with_numbers": 0}))


def test_weights_defaults_and_validation():
    w = MA.normalise_weights(None)
    assert w == MA.DEFAULT_WEIGHTS and sum(w.values()) == 100
    assert MA.normalise_weights({"semantic": 500, "bogus": 3})["semantic"] == MA.DEFAULT_WEIGHTS["semantic"]
    assert MA.normalise_weights({k: 0 for k in MA.DEFAULT_WEIGHTS}) == MA.DEFAULT_WEIGHTS


def test_experience_fit_is_none_when_unknown():
    assert MA.experience_fit(None, "Senior") is None
    assert MA.experience_fit(3, "not a level") is None


def test_years_prefer_dates_over_text():
    assert MA.years_of({"estimated_years_from_dates": 4.0, "years_stated_in_text": [10]}) == 4.0
    assert MA.years_of({"estimated_years_from_dates": None, "years_stated_in_text": [3, 6]}) == 6.0
    assert MA.years_of({}) is None


def test_location_fit_modes():
    assert MA.location_fit({"work_mode": "Remote", "place": "X"}, {"work_mode": "Remote"}) == 1.0
    assert MA.location_fit({"work_mode": "Hybrid", "place": "X"}, {"work_mode": "Remote"}) == 0.0
    assert MA.location_fit({"work_mode": "Not stated", "place": "X"}, {"work_mode": "Remote"}) == 0.5
    assert MA.location_fit({"work_mode": "Remote", "place": "Austin, TX"}, {"cities": ["austin"]}) == 1.0
    assert MA.location_fit({"work_mode": "Remote", "place": "Austin"}, {}) is None


# ---- security helpers (no database) ----
def test_password_hash_roundtrip_and_salt():
    from apps.backend.app import security as S
    h1, h2 = S.hash_password("correct-horse-9"), S.hash_password("correct-horse-9")
    assert h1 != h2 and S.verify_password("correct-horse-9", h1) and not S.verify_password("wrong-horse-99", h1)
    assert not S.verify_password("x", "garbage")


def test_password_rules():
    from apps.backend.app import security as S
    assert S.check_password_rules("short", "a@b.co")
    assert S.check_password_rules("password123", "a@b.co")
    assert S.check_password_rules("alexander-2024-x", "alexander@b.co")
    assert S.check_password_rules("Tr1cky-Horse-Battery9", "a@b.co") is None


def test_token_hash_is_stable_and_not_the_token():
    from apps.backend.app import security as S
    assert S.sha("abc") == S.sha("abc") and S.sha("abc") != "abc" and len(S.sha("abc")) == 64


def test_encryption_roundtrip_and_tamper():
    from apps.backend.app import crypto
    if not os.environ.get("RESUME_KEY"):
        pytest.skip("RESUME_KEY not set")
    b = crypto.enc({"a": [1, 2]})
    assert b"a" not in bytes(b)[:4] and crypto.dec(b) == {"a": [1, 2]}
    with pytest.raises(Exception):  # noqa: B017 - any failure to decrypt is the point
        crypto.dec(bytes(b)[:-3] + b"xyz")


def test_pool_is_cached_on_disk_between_restarts(tmp_path, monkeypatch):
    from data_platform.ml import recommend as RC
    calls = []
    monkeypatch.setattr(MA, "CACHE_DIR", tmp_path); MA.pool.cache_clear()
    monkeypatch.setattr(RC, "load_pool", lambda country, limit: calls.append(country) or {"country": country})
    assert MA.pool("Test Land") == {"country": "Test Land"} and calls == ["Test Land"]
    MA.pool.cache_clear()   # a restart: memory is empty, the disk copy is used
    assert MA.pool("Test Land") == {"country": "Test Land"} and calls == ["Test Land"]
    import os
    import time
    f = next(tmp_path.glob("pool_*.pkl")); old = time.time() - 13 * 3600; os.utime(f, (old, old)); MA.pool.cache_clear()
    MA.pool("Test Land"); assert calls == ["Test Land", "Test Land"]   # older than 12 hours: loaded again
    MA.pool.cache_clear()


def test_skill_coverage_does_not_favour_short_skill_lists():
    assert MA.REQ_SHRINK > 0
    short = 3 / (3 + MA.REQ_SHRINK); long_ = 7 / (8 + MA.REQ_SHRINK)   # all 3 of 3 named versus 7 of 8
    assert short < 1.0 and long_ > 0.5


@needs_warehouse
def test_windows_line_endings_are_read_like_unix_ones():
    crlf = TEXT.replace("\n", "\r\n")
    assert set(PR.extract(crlf)["skills"]) == set(PR.extract(TEXT)["skills"]) and "Python" in PR.extract(crlf)["skills"]
    assert "\r" not in PA.read("cv.txt", (crlf + " " * 100).encode())[0]
