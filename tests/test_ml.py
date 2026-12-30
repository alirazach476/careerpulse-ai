"""Phase 4/5 model helpers: splits that keep groups apart, location parsing, years of experience, recommendation scoring, forecast gate."""
import numpy as np
import pandas as pd
import pytest

from data_platform.ml.classify import years_features
from data_platform.ml.data import group_split, us_state
from data_platform.ml.recommend import Pool, Profile, explain, score


def test_group_split_never_shares_a_group():
    g = pd.Series(np.repeat(np.arange(200), 5))
    side = group_split(g, seed=1)
    for k in range(200):
        assert len(set(side[g.to_numpy() == k])) == 1
    assert {0, 1, 2} == set(side)
    assert (side == 0).mean() == pytest.approx(0.7, abs=0.05)


def test_group_split_is_repeatable():
    g = pd.Series(np.repeat(np.arange(50), 3))
    assert (group_split(g, 3) == group_split(g, 3)).all()


@pytest.mark.parametrize("text,state", [
    ("El Segundo, CA", "California"), ("Philadelphia, Pennsylvania", "Pennsylvania"), ("Massachusetts", "Massachusetts"),
    ("United States", "unknown"), ("Remote | Austin, TX, United States", "Texas"), (None, "unknown"), ("Washington, DC", "District of Columbia"),
])
def test_us_state(text, state):
    assert us_state(text) == state


def test_years_features_buckets():
    x = years_features(["3+ years of experience", "no number here", "at least 10 years", "0-1 years", "5-7 years"]).toarray()
    assert x[0].tolist() == [0, 0, 1, 0, 0] and x[1].tolist() == [1, 0, 0, 0, 0] and x[2].tolist() == [0, 0, 0, 0, 1]
    assert x[3].tolist() == [0, 1, 0, 0, 0] and x[4].tolist() == [0, 0, 0, 1, 0]


def toy_pool():
    meta = pd.DataFrame({"ad_key": [1, 2, 3], "title": ["Data Analyst", "Nurse", "Data Engineer"], "employer_key": [1, 2, 3], "role_key": ["a", "b", "c"],
                         "country": ["United States", "United States", "Canada"], "job_level": ["Senior", "Senior", "Senior"], "job_field": ["x", "y", "x"],
                         "work_mode": ["Remote", "Not stated", "Remote"], "required": [{"SQL", "Python"}, {"Nursing"}, {"SQL"}], "preferred": [{"Excel"}, set(), set()]})
    v = np.eye(3, dtype=np.float32)
    return Pool(meta, v)


def test_recommendation_prefers_skill_match_and_explains_it():
    pool = toy_pool(); p = Profile(skills={"SQL", "Python"}, country="United States")
    s = score(p, pool, use=("required", "preferred"))
    assert s.argmax() == 0 and s[2] == -1.0  # other country is excluded
    e = explain(p, pool, 0)
    assert e["matched_required"] == ["Python", "SQL"] and e["missing_required"] == []
    assert explain(Profile(skills={"SQL"}), pool, 0)["missing_required"] == ["Python"]


def test_forecast_gate_refuses_short_noisy_history():
    import json
    from pathlib import Path
    rep = Path(__file__).resolve().parents[1] / "reports/ml/forecast_eval.json"
    if not rep.exists():
        pytest.skip("run python -m data_platform.ml.forecast first")
    r = json.loads(rep.read_text())
    assert r["publishable"] is False and r["reasons_not_publishable"]


def test_psi_is_zero_for_same_data_and_large_for_a_shift():
    from data_platform.ml.drift import psi, status

    a = pd.Series(["x"] * 80 + ["y"] * 20)
    assert psi(a, a) == pytest.approx(0, abs=1e-9)
    shifted = pd.Series(["x"] * 30 + ["y"] * 70)
    assert status(psi(a, shifted)) == "retrain"
    n = pd.Series(np.random.default_rng(1).normal(0, 1, 5000))
    assert status(psi(n, n + 0.0)) == "steady" and status(psi(n, n + 3)) == "retrain"


def test_bayesian_forecast_filter_and_gate():
    import json
    from pathlib import Path

    import numpy as np

    from data_platform.ml.forecast_bayes import QQ, kalman, mixture
    y = np.log(np.array([0.1, 0.11, 0.1, 0.12, 0.11]) / 0.9)
    ll, m, var = kalman(y)
    assert ll.shape == m.shape == var.shape == QQ.shape and np.all(var > 0) and np.isfinite(ll).all()
    point, draws = mixture(ll, m, var)
    assert 0.05 < 1 / (1 + np.exp(-point)) < 0.2 and draws.min() >= 0 and draws.max() <= 1
    rep = Path(__file__).resolve().parents[1] / "reports/ml/forecast_bayes_eval.json"
    if rep.exists():
        assert json.loads(rep.read_text())["publishable"] is False   # 12 months of ads: the data rules refuse whatever the model does
