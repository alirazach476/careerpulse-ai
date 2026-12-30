"""Places of the five Gulf countries, and look-alikes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
gulf = pytest.importorskip("gulf_open_apply")


@pytest.mark.parametrize("place,tags", [
    ("Riyadh, KSA", {"saudi"}), ("Al Khobar", {"saudi"}), ("SAU - Makkah - Jeddah", {"saudi"}), ("Riyadh (KSA51706) Bahrain Tower", {"saudi"}),
    ("Doha, QAT", {"qatar"}), ("OCONUS-Kuwait", {"kuwait"}), ("Manama - Gulf", {"bahrain"}), ("Muscat, OMN", {"oman"}),
    ("San Antonio, SA", set()), ("Medina, OH, United States", set()), ("Romania", set()), ("Muscatine, Iowa", set()), ("Adelaide, SA", set()),
])
def test_country(place, tags):
    assert {t for t in gulf.RX if gulf.Country(t).places([place])} == tags


def test_same_place_written_twice():
    assert gulf.norm(["Riyadh, Riyadh, Saudi Arabia"]) == gulf.norm(["Riyadh"])
