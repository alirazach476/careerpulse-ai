"""Malaysia places, and look-alikes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
my = pytest.importorskip("malaysia_open_apply")


@pytest.mark.parametrize("place", ["Kuala Lumpur", "MY - Kuala Lumpur", "Batu Pahat, Johor", "MYS - Penang", "SGP-SUNGAI PETANI BR", "Kulim, Kedah"])
def test_malaysia(place):
    assert my.places([place])


@pytest.mark.parametrize("place", ["my home office", "Johor Road, Singapore 1, United States", "Fort Myers, FL", "Penang Road, India", "Germany"])
def test_abroad(place):
    assert not my.places([place])


def test_cities_stay_apart():
    assert my.norm(["Bayan Lepas, Malaysia"]) == my.norm(["Penang"]) != my.norm(["Kulim, Malaysia"])
