import csv
import datetime

from data_platform.master import clean as C

DAY = datetime.date(2026, 12, 27)


def row(**k):
    base = dict(record_type="real job, not known to be closed", data_type="real ad", company="Nestlé", job_title="Analyst", description="text", skills="SQL; Excel",
                location="Paris, France", employment_type="Full-time", posted_at="2026-12-01", closed_or_date_note="listed on 2026-12-26", pay_in_list="", job_url="https://x.test/1", source="s")
    return base | k


def test_salary():
    assert C.salary("USD 70,000 - 75,000 per per-year-salary") == (70000, 75000, "USD", "year")
    assert C.salary("60000-90000 RUB") == (60000, 90000, "RUB", None) and C.salary("up to 500 RUB") == (None, 500, "RUB", None)
    for bad in ("USD 1 - 1 per month", "competitive", "", "USD 90 - 10 per hour"):
        assert C.salary(bad) == (None,) * 4, bad


def test_skill_origin():
    how = "ad text; skills after the | are AI-written from the job title"
    assert C.skills(dict(skills="SQL | Excel; SQL", skills_source=how))[0] == [("SQL", "stated"), ("Excel", "ai")]
    assert C.skills(dict(skills="SQL", skills_source=""))[0] == [("SQL", "stated")]
    assert C.skills(dict(skills="SQL"))[0] == [("SQL", "unknown")]
    assert C.skills(dict(skills="SQL", skills_source="AI-written from the job title"))[0] == [("SQL", "ai")]
    assert C.skills(dict(skills="x" * 80, skills_source="")) == ([], 1)


def test_state_and_ai_rows():
    assert C.state("real", "listed on 2026-12-26") == "open" and C.state("real", "seen 2026-11-01, not rechecked since") == "unknown"
    r, why = C.clean("Sports (AI roles)", {}, row(record_type="AI-written, not a real vacancy", data_type="AI-written role profile, not a verified ad"), DAY)
    assert why is None and (r["record_type"], r["state"], r["text_origin"]) == ("ai_profile", "not_a_vacancy", "ai")
    assert C.text_origin("real job title, AI-written description", "real") == "ai" and C.text_origin("real ad", "real") == "employer"


def test_country():
    assert C.country("Spain, public job calls (open data)", "x") == "Spain" and C.country("United States 2021", "") == "United States"
    assert C.country("Global", "Paris, France") == "France" and C.country("Global", "Remote") is None and C.country("Global", "France; Germany") == "Several countries"
    assert C.country("Sports, employer ads", "Atlanta, GA") == "United States" and C.country("West Indies, employer ads", "Kingston, Jamaica") == "Jamaica"


def test_dates_rejects_and_names():
    r, _ = C.clean("India", {}, row(posted_at="2027-05-01"), DAY)
    assert r["posted_date"] is None and r["last_seen_date"] == datetime.date(2026, 12, 26)
    assert C.clean("India", {}, row(job_title=" "), DAY)[1] == "no job title" and C.clean("India", {}, row(company='"'), DAY)[1] == "no employer"
    assert C.norm_name("ООО «Ромашка»") == "оооромашка" and C.norm_name("Nestlé") == "nestle"


def test_hash_is_stable_and_tells_repeats_apart():
    r, _ = C.clean("India", {}, row(), DAY)
    assert C.ad_hash(r, 0) == C.ad_hash(dict(r), 0) != C.ad_hash(r, 1)


def test_silver_file(tmp_path, monkeypatch):
    import pyarrow.parquet as pq

    from data_platform.master import silver
    monkeypatch.setattr(silver, "OUT", tmp_path / "out")
    monkeypatch.setattr(silver, "R", tmp_path)
    monkeypatch.setattr("build_all_jobs.R", tmp_path)
    cols = "data_type company job_title description skills location employment_type posted_at may_be_closed pay_in_list job_url source skills_source".split()
    with (tmp_path / "x.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols, restval="")
        w.writeheader()
        for t in ("Analyst", "Analyst", ""):
            w.writerow(dict(data_type="real ad", company="A", job_title=t, source="s"))
    m = silver.one(("Testland, employer ads", "x.csv"))
    assert (m["read"], m["rows"], m["rejected"]) == (3, 2, 1)
    t = pq.read_table(tmp_path / "out/testland_employer_ads/ads-000.parquet")
    assert len(set(t.column("ad_hash").to_pylist())) == 2 and t.column("country").to_pylist() == ["Testland"] * 2
    assert silver.one(("Testland, employer ads", "x.csv"))["skipped"]


def test_skills_of_an_ai_written_text_are_never_called_stated():
    own = {"skills": "Programming; SQL", "skills_source": ""}
    assert {o for _, o in C.skills(own | {"_text": "ai"})[0]} == {"ai"}
    assert {o for _, o in C.skills(own | {"_text": "employer"})[0]} == {"stated"}
