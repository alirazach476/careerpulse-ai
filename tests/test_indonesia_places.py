"""Indonesia places, and look-alikes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
idn = pytest.importorskip("indonesia_open_apply")


@pytest.mark.parametrize("place", ["Jakarta", "IDN - Jakarta", "Cikarang, West Java", "Bali", "Surabaya, Indonesia"])
def test_indonesia(place):
    assert idn.places([place])


@pytest.mark.parametrize("place", ["Boise, ID", "Medan Tuanku, Kuala Lumpur", "Balimore", "Bali Hai", "Medan Pasar (City Area)", "Java, Spring", "Indiana, United States"])
def test_abroad(place):
    assert not idn.places([place])


def test_cities_stay_apart():
    assert idn.norm(["DKI Jakarta, Indonesia"]) == idn.norm(["Jakarta"]) != idn.norm(["Bandung, Jawa Barat"])
