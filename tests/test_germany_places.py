"""German places must be told apart from places abroad with the same name, and DE from Delaware."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
de = pytest.importorskip("germany_open_apply")


@pytest.mark.parametrize("place", ["Berlin", "Munich, Bavaria, Germany", "München", "DE-Berlin", "Remote - Germany", "DE - Cuxhaven", "Köln", "DEU - Walldorf", "Frankfurt am Main, Hessen"])
def test_germany(place):
    assert de.places([place])


@pytest.mark.parametrize("place", ["Wilmington, DE", "DE - Newark", "Berlin, CT", "Hamburg, NY", "Dresden, OH", "Heidelberg, VIC", "New Berlin, Wisconsin", "Bremen, Georgia", "WI-New Berlin", "DE - Bear", "DE - Work from home", "New Bremen OH", "DE VICTORIA MEDICAL PARK 151", "Vienna, Austria", "Essential Office"])
def test_abroad(place):
    assert not de.places([place])


def test_same_place():
    assert de.norm(["Munich, Bavaria, Germany"]) == de.norm(["München"]) == de.norm(["Munich"])
