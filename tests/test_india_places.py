"""Smaller Indian towns, the IND code and their look-alikes abroad."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
ind = pytest.importorskip("india_open_apply")


@pytest.mark.parametrize("place", ["Mohali, IND", "Surat", "Goa", "IND-BLR-Divyasree Technopolis", "INT Thane", "Vijayawada, Andhra Pradesh", "GIFT City", "Remote - IND", "Pune, India"])
def test_india(place):
    assert ind.places([place])


@pytest.mark.parametrize("place", ["Surat Thani, Thailand", "Surat Thani (City Area)", "Multan, Punjab - Pakistan", "Kota Kinabalu, Malaysia", "Deepwater Asgard - GOA", "Howrah, TAS, Australia", "Jeffersonville, IND", "IND U", "IND - Jakarta", "Indianapolis, Indiana"])
def test_abroad(place):
    assert not ind.places([place])


def test_town_is_part_of_the_match():
    assert ind.city(["Mohali, IND"]) == ind.city(["TPIN Mohali"]) != ind.city(["Surat"])
