"""UK places must be told apart from places abroad with the same name."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
uk = pytest.importorskip("uk_open_apply")


@pytest.mark.parametrize("place", ["London", "Cardiff, Wales", "GB-London", "Remote - UK", "Miami (USA), London (UK)", "North Wales", "Leeds, England, United Kingdom"])
def test_uk(place):
    assert uk.places([place])


@pytest.mark.parametrize("place", ["London, ON", "London, KY", "Sydney, New South Wales", "Boston, New England", "Manchester, NH", "Kyiv, Ukraine", "ADVENTHEALTH LAKE WALES", "USA - Pennsylvania - North Wales (Upper Gwynedd)", "43 New Scotland Avenue"])
def test_not_uk(place):
    assert not uk.places([place])


def test_foreign_part_dropped():
    assert uk.places(["Leeds, UK; Paris, France"]) == ["Leeds, UK"]
