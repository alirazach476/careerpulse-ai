"""Thailand places, and look-alikes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
th = pytest.importorskip("thailand_open_apply")


@pytest.mark.parametrize("place", ["Bangkok", "THA - Rayong", "Amphoe Si Racha, Chon Buri", "TH - Bangkok", "Phuket", "Koh Samui"])
def test_thailand(place):
    assert th.places([place])


@pytest.mark.parametrize("place", ["Taiwan", "Thane, India", "Thatcham, United Kingdom", "Bangkok Street, Malaysia", "Theale", "TH BJK Rotterdam", "TH London (Battersea)"])
def test_abroad(place):
    assert not th.places([place])


def test_cities_stay_apart():
    assert th.norm(["Bangkok, Bangkok, Thailand"]) == th.norm(["Bangkok"]) != th.norm(["Rayong, Thailand"])


def test_restaurant_titles():
    assert th.plain("Bonchon-Service Staff (Part-time)") == "Restaurant Service Staff"
    assert th.plain("Field Service Engineer") == "Field Service Engineer"
