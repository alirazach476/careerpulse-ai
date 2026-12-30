import csv

from ai_sports_jobs import bodies, sport_roles, title_for
from sports_list import sports_rows
from sports_open_apply import board_of, boards, places


def test_boards_were_picked_by_hand():
    assert len(boards()) > 200 and all(n and k for n, k in boards().values())
    assert not {"icc", "ajax", "galaxy", "inter"} & set(boards())  # a college, an alarm maker and others with a sports-like name


def test_board_of():
    slug = next(s for s in boards() if "/" not in s)
    assert board_of(f"https://jobs.lever.co/{slug}/123") == boards()[slug]
    assert board_of("https://jobs.lever.co/icc/1") is None
    wd = next(s for s in boards() if s.count("/") == 2).split("/")
    assert board_of(f"https://{wd[0]}.{wd[1]}.myworkdayjobs.com/en-US/{wd[2]}/job/x") == boards()["/".join(wd)]


def test_places():
    assert places(None) == ["Place not stated"] and places(["London; Malta", "London"]) == ["London", "Malta"]


def test_titles():
    assert title_for("Match Official or Referee ({s})", "cricket") == "Cricket Umpire"
    assert title_for("Head Coach ({s})", "multi-sport") == "Head Coach"
    assert title_for("Professional Athlete ({s})", "motorsport") == "Racing Driver"


def test_bodies_once_and_roles_filled():
    names = [b[3] for b in bodies()]
    assert len(names) == len(set(names)) and {"FIFA"} <= {n.split(" (")[0] for n in names}
    assert all(t and d and s for rs in sport_roles().values() for t, d, s in rs)


def test_list_finds_country_rows_and_counts_a_link_once(tmp_path, monkeypatch):
    import sports_list
    monkeypatch.setattr(sports_list, "R", tmp_path)
    (tmp_path / "usa_jobs").mkdir()
    f = "usa_jobs/usa_real_ads.csv"
    rows = [("Nfl code", "https://nfl.example/1"), ("Nfl code", "https://nfl.example/1"), ("Bank", "https://bank.example/2")]
    with (tmp_path / f).open("w", newline="", encoding="utf-8-sig") as o:
        w = csv.writer(o)
        w.writerows([("company", "job_url", "location"), *((a, b, "New York") for a, b in rows)])
    got = list(sports_rows({"https://nfl.example/1": ("NFL", "League")}, [("United States", f)]))
    assert [(a, b, r["company"]) for a, b, r in got] == [("United States", "League", "NFL")]
