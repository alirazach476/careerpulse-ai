"""Canadian places must be told apart from places abroad that share a name or code."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
ca = pytest.importorskip("canada_open_apply")


@pytest.mark.parametrize("place", ["Toronto", "Toronto, ON, CA", "Kitchener, Ontario, CA", "Montréal, QC", "Vancouver, BC", "Remote - Canada", "St. John's, NL", "CAN-ON-Ottawa", "Regina, SK", "Vancouver, British Columbia, Canada"])
def test_canada(place):
    assert ca.places([place])


@pytest.mark.parametrize("place", ["Ontario, CA", "Ontario, California, United States", "Amsterdam, NL", "Lima, PE", "Bratislava, SK", "Vancouver, WA", "GBR-London-5 Canada Square", "Tijuana, BC", "Ottawa, KS", "Toronto, OH", "Alberta, VA", "Playas de Rosarito, BC, Mexico", "Alberta Drive, United States of America"])
def test_abroad(place):
    assert not ca.places([place])


def test_same_place():
    assert ca.norm(["Toronto, Ontario, Canada"]) == ca.norm(["Toronto, ON"]) == ca.norm(["Toronto"])
