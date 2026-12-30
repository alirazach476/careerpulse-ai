"""Statistical measures against results that are known by hand (made-up numbers)."""
import numpy as np
import pandas as pd
import pytest

from data_platform.analytics import research as R


def test_cliffs_delta():
    assert R.cliffs_delta(np.array([4, 5, 6]), np.array([1, 2, 3])) == 1
    assert R.cliffs_delta(np.array([1, 2, 3]), np.array([4, 5, 6])) == -1
    assert R.cliffs_delta(np.array([1, 2, 3]), np.array([1, 2, 3])) == pytest.approx(0)


def test_cramers_v():
    assert R.cramers_v(np.array([[500, 500], [500, 500]]))[0] == pytest.approx(0)
    assert R.cramers_v(np.array([[1000, 0], [0, 1000]]))[0] == pytest.approx(1, abs=0.01)


def test_interval_draws_whole_employers():
    # one employer with 100 equal ads and nine with one ad: drawing single ads would give a far too narrow range
    d = pd.DataFrame({"employer_key": [0] * 100 + list(range(1, 10)), "yearly": [100.0] * 100 + [10.0] * 9})
    lo, hi = R.employer_bootstrap(d, lambda s: s.yearly.median(), 300)
    assert (lo, hi) == (10.0, 100.0)


def test_money_and_json_values():
    assert (R.money(-37838.2), R.money(5500)) == ("-$37,838", "$5,500")
    assert R.clean({"a": np.float64("nan"), "b": [np.int64(3)]}) == {"a": None, "b": [3]}
