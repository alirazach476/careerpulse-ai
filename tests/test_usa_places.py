"""US places must be told apart from foreign places whose country code looks like a state code."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
usa = pytest.importorskip("usa_open_apply")


@pytest.mark.parametrize("place", ["Austin, TX", "Indianapolis, IN", "US, Remote", "Atlanta, Georgia", "Albuquerque, New Mexico", "HQ - NYC", "Waltham, MA"])
def test_us(place):
    assert usa.in_us(place)


@pytest.mark.parametrize("place", ["Berlin, DE", "Bangalore, IN", "Toronto, ON, CA", "Medellin, CO", "Tel Aviv, IL", "Tbilisi, Georgia", "Baja California, Mexico", "Remote", "Contact us"])
def test_not_us(place):
    assert not usa.in_us(place)
