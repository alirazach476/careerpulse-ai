"""Pakistan places, and newspaper posts counted once."""
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
pk = pytest.importorskip("pakistan_open_apply")
import pakistan_newspaper_years as news  # noqa: E402


@pytest.mark.parametrize("place, here", [("PER - Karachi, PK", True), ("Remote, Pakistan", True), ("Hybrid - Islamabad & Lahore", True), ("Hyderabad, India", False), ("Lahore, Virginia, United States", False)])
def test_places(place, here):
    assert bool(pk.places([place])) == here


def test_one_spelling():
    assert pk.norm(["Karachi, Sindh, Pakistan"]) == pk.norm(["PER - Karachi, PK"]) != pk.norm(["Lahore"])


def test_a_post_is_counted_once():
    ad = lambda co, t, d: dict(company=co, job_title=t, posted_at=d, location="Pakistan")  # noqa: E731
    c = Counter()
    out = news.rows_of([ad("Alpha Mills", "Fitter", "2024-01-07"), ad("Alpha Mills Ltd", "Fitter", "2025-03-02"), ad("Alpha Mills", "Welder", "2024-01-07"), ad("Beta", "Driver", "2024-01-07"), ad("Beta", "Prime Minister's Youth Laptop Scheme", "2024-01-07")], {("beta", "driver")}, c)
    assert sorted((r["job_title"], r["posted_at"]) for r in out) == [("Fitter", "2025-03-02"), ("Welder", "2024-01-07")]
    assert c["already in the main Pakistan file"] == 1


@pytest.mark.parametrize("name, want", [("Sindh Police Constable", "Sindh Police"), ("NLC HTV / Trailer Driver", "NLC"), ("Assistant Manager", "Employer not named in the ad (Assistant Manager)"), ("Sales and Marketing Representative", "Employer not named in the ad (Sales and Marketing Representative)"), ("Nestle", "Nestle"), ("Islamabad Club", "Islamabad Club"), ("Pakistan Army", "Pakistan Army")])
def test_employer_names(name, want):
    assert news.employer(name) == want


def test_courses_are_not_jobs():
    c = Counter()
    assert not news.rows_of([dict(company="X", job_title="Cloud Computing - Google (Free IT Courses)", posted_at="2024-01-07", location="Pakistan")], set(), c)
