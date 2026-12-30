"""Vietnam places, and look-alikes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
vn = pytest.importorskip("vietnam_open_apply")


@pytest.mark.parametrize("place", ["Hanoi", "Hà Nội", "Hồ Chí Minh", "Ho Chi Minh City, VN", "VNM - Remote", "Đà Nẵng, Việt Nam", "VN-SG-HO CHI MINH-318", "Da Nang", "HCMC"])
def test_vietnam(place):
    assert vn.places([place])


@pytest.mark.parametrize("place", ["Hanover, Germany", "Long Island, NY", "Saigon Street, Singapore", "Vienna, VA", "Hoian Road, India", "Little Saigon (Westminster), CA", "Horizons Mental Health Center (no HCM)"])
def test_abroad(place):
    assert not vn.places([place])


def test_one_spelling():
    assert vn.norm(["Hà Nội, Việt Nam"]) == vn.norm(["Hanoi"]) == vn.norm(["Ha Noi, Vietnam"]) != vn.norm(["HCMC"])
    assert vn.norm(["HCMC"]) == vn.norm(["Ho Chi Minh City, Vietnam"])


def test_titles():
    assert vn.plain("[Huế] Đại diện kinh doanh kênh tạp hóa") == "Sales Representative"
    assert vn.plain("[Hà Nội] Key Account") == "Key Account Manager"
    assert vn.plain("Nhân viên Kế toán") == "Accountant"
    assert vn.plain("Senior Java Developer") == "Senior Java Developer"
