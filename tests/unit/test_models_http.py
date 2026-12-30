import httpx
import pytest
from pydantic import ValidationError

from ingestion.core.http import FetchError, RobotsDisallowed, ThrottledClient
from ingestion.core.models import NormalizedJob, compute_content_hash, html_to_text
from ingestion.core.storage import utcnow


def _job(**kw):
    base = dict(source_id="s", external_id="1", source_url="https://x.test/1", title="T",
                company_name="C", content_hash="h", collected_at=utcnow(), parser_version="1")
    return NormalizedJob(**{**base, **kw})


def test_html_to_text_preserves_tech_tokens():
    assert html_to_text("<p>C++, C#, .NET, Node.js &amp; CI/CD</p>") == "C++, C#, .NET, Node.js & CI/CD"


def test_html_to_text_unescapes_greenhouse_style():
    assert html_to_text("&lt;p&gt;Hello &lt;b&gt;you&lt;/b&gt;&lt;/p&gt;") == "Hello you"


def test_hash_is_whitespace_insensitive_and_content_sensitive():
    assert compute_content_hash("a  b", "c") == compute_content_hash("a b", "c")
    assert compute_content_hash("a", "c") != compute_content_hash("a", "d")


@pytest.mark.parametrize("kw", [
    {"title": "  "}, {"source_url": "ftp://x"}, {"salary_min": 9, "salary_max": 1, "salary_currency": "USD"},
    {"salary_min": 5}, {"posted_at": __import__("datetime").datetime(2026, 1, 1)},
])
def test_invalid_jobs_rejected(kw):
    with pytest.raises(ValidationError):
        _job(**kw)


def test_unknown_stays_none():
    j = _job()
    assert j.salary_min is None and j.work_mode is None and j.posted_at is None


async def _noop(_): ...


def _client(handler, **kw):
    return ThrottledClient("test-agent", min_interval=0, transport=httpx.MockTransport(handler),
                           sleep=_noop, **kw)


async def test_retries_then_succeeds():
    calls = []
    def h(req):
        calls.append(1)
        return httpx.Response(503) if len(calls) < 3 else httpx.Response(200, json={"ok": 1})
    async with _client(h) as c:
        assert await c.get_json("https://a.test/x") == {"ok": 1}
    assert len(calls) == 3


async def test_gives_up_after_max_retries():
    async with _client(lambda r: httpx.Response(500), max_retries=2) as c:
        with pytest.raises(FetchError):
            await c.get_json("https://a.test/x")
        assert c.request_count == 3


async def test_no_retry_on_404():
    async with _client(lambda r: httpx.Response(404)) as c:
        with pytest.raises(FetchError):
            await c.get_json("https://a.test/x")
        assert c.request_count == 1


async def test_robots_disallow_blocks():
    def h(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private")
        return httpx.Response(200, json={})
    async with _client(h, respect_robots=True) as c:
        assert await c.get_json("https://a.test/public") == {}
        with pytest.raises(RobotsDisallowed):
            await c.get_json("https://a.test/private/x")


async def test_robots_403_fails_closed():
    async with _client(lambda r: httpx.Response(403), respect_robots=True) as c:
        with pytest.raises(RobotsDisallowed):
            await c.get_json("https://a.test/x")
