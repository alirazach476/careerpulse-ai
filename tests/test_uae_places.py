"""UAE places, and codes that only look like the UAE."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
uae = pytest.importorskip("uae_open_apply")


@pytest.mark.parametrize("place", ["Dubai", "Abu Dhabi, UAE", "Remote Sharjah", "ARE-Remote", "Sharjah, AE", "Ras al Khaimah, United Arab Emirates"])
def test_uae(place):
    assert uae.places([place])


@pytest.mark.parametrize("place", ["Landstuhl, AE", "AE - Barueri, Brazil", "AE - Barueri", "Aero City", "ARE Arcadia Hospital Building E, United States of America", "Riyadh, Saudi Arabia"])
def test_abroad(place):
    assert not uae.places([place])
