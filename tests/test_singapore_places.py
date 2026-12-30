"""Singapore places, and codes that only look like Singapore."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sg = pytest.importorskip("singapore_open_apply")


@pytest.mark.parametrize("place", ["Singapore", "SG-Tampines Agency Building", "SGP - Woodlands", "Golden Agri Plaza, SG", "FXE_APAC/SGP/SGSINHQ/SG HUB 90 Alps Avenue"])
def test_singapore(place):
    assert sg.places([place])


@pytest.mark.parametrize("place", ["VN-SG-HO CHI MINH-318", "SGP-SUNGAI PETANI BR", "Lausanne", "St. Gallen, Switzerland", "Suzhou Singapore Industrial Park, China"])
def test_abroad(place):
    assert not sg.places([place])


def test_branches_stay_apart():
    assert sg.norm(["Singapore, SGP"]) == sg.norm(["Singapore"]) != sg.norm(["SGP - Woodlands"])
