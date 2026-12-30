"""Hong Kong, Macau and Taiwan: places, private names, dates and roles."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
hktw = pytest.importorskip("hktw_open_apply")
import hktw_public_jobs as pub  # noqa: E402
from collect_taiwanjobs import parse  # noqa: E402


@pytest.mark.parametrize("place, tags", [
    ("Hong Kong, HK-AIA Hong Kong & Macau", {"hongkong"}), ("KOWLOON, , CHINA", {"hongkong"}), ("MGM Cotai, Macao", {"macau"}), ("Taichung - Fab 16, Taiwan", {"taiwan"}), ("新竹科學園區力行六路5號", {"taiwan"}),
    ("Guangdong-Macao In-Depth Cooperation Zone, Zhuhai", set()), ("Shanghai, China", set()), ("Paris, France", set()),
])
def test_places(place, tags):
    assert {t for t in hktw.RX if hktw.Place(t).places([place])} == tags


def test_one_spelling():
    assert hktw.norm(["台北"]) == hktw.norm(["Taipei, Taiwan"]) != hktw.norm(["Tainan, Taiwan"])


@pytest.mark.parametrize("name, private", [("陳小姐", True), ("王大明", True), ("林先生", True), ("昆陽行", False), ("台積電股份有限公司", False), ("築樂商行", False)])
def test_private_people_are_not_named(name, private):
    assert pub.employer(name).startswith("Private household") == private


def test_contacts_are_taken_out():
    t = pub.clean("意者請電洽陳小姐 02-2872-1940轉251 或 0912-345-678，a.b@example.com.tw<br>月薪 35,000")
    assert "陳" not in t and "2872" not in t and "0912" not in t and "@" not in t and "35,000" in t


def test_working_hours_are_kept():
    for t in ("工作時間 0800-1700 0900-1800", "薪資：30900-35000元"):
        assert pub.clean(t) == t
    assert "85211131" not in pub.clean("請電（02）85211131轉401")


def test_dates_and_roles():
    assert pub.day("20261231") == "2026-12-31" and pub.day("1160104") == "2027-01-04" and pub.day("額滿為止") == ""
    assert pub.role("照顧服務員") == "Caregiver" and pub.role("內外場兼職", "兼職人員") == "Waiter"


def test_reading_the_answer():
    x = "<DataList><Data><OCCU_DESC（職務名稱）><![CDATA[會計]]></OCCU_DESC（職務名稱）><COMPNAME（公司名稱）><![CDATA[甲公司]]></COMPNAME（公司名稱）></Data></DataList>"
    assert parse(x) == [{"OCCU_DESC": "會計", "COMPNAME": "甲公司"}]
