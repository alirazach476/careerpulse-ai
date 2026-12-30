"""Philippines places, and look-alikes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
ph = pytest.importorskip("philippines_open_apply")


@pytest.mark.parametrize("place", ["Manila", "PHL - Taguig", "Makati City, Metro Manila", "PH - Cebu", "Quezon City", "Remote - Philippines"])
def test_philippines(place):
    assert ph.places([place])


@pytest.mark.parametrize("place", ["Manila, AR", "Philadelphia, PA", "Laguna Hills, CA", "Clark, NJ", "PHL - 8th & Walnut", "PA PHL Hunting Park", "PHL - Rittenhouse Row", "PHL - Philadelphia Intl Airport", "Manila Road, India"])
def test_abroad(place):
    assert not ph.places([place])


def test_cities_stay_apart():
    assert ph.norm(["Makati City, Philippines"]) == ph.norm(["Makati"]) != ph.norm(["Cebu City"])
