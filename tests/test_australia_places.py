"""Australian places must be told apart from places abroad with the same name."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
au = pytest.importorskip("australia_open_apply")


@pytest.mark.parametrize("place", ["Sydney", "Melbourne, VIC", "Perth, Western Australia", "Remote - Australia", "AU-Brisbane", "Newcastle, NSW", "Sydney, New South Wales, Australia", "Perth, WA"])
def test_australia(place):
    assert au.places([place])


@pytest.mark.parametrize("place", ["Melbourne, FL", "Melbourne, Florida, United States", "Sydney, Nova Scotia", "Perth, ON", "Perth, Scotland", "Brisbane, CA", "Victoria, BC", "Vienna, Austria", "AU Medical Center, Inc.", "Perth Amboy NJ", "US-FL-MELBOURNE-311 ~ 1100 W Hibiscus Blvd", "Brisbane - CA - US", "ACT (Amsterdam - Acanthus)", "Melbourne, United States", "Toronto - 100 Adelaide St W", "Houston, TX (TAS-Cullen HQ)"])
def test_abroad(place):
    assert not au.places([place])


def test_same_place():
    assert au.norm(["Sydney, New South Wales, Australia"]) == au.norm(["Sydney, NSW"]) == au.norm(["Sydney"])
