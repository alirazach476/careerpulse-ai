"""Mainland China places, look-alikes, Chinese titles and staff names in titles."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
cn = pytest.importorskip("china_open_apply")
from usa_tidy import NOT_A_JOB  # noqa: E402
from user_list_companies import no_staff_names  # noqa: E402


@pytest.mark.parametrize("place", ["Shanghai", "上海市", "CN - Beijing", "Xi'an, Shaanxi", "Dalian, LN", "江蘇省昆山市綜合保稅區", "Suzhou, China, United States of America", "Shanghai, China Mainland"])
def test_china(place):
    assert cn.places([place])


@pytest.mark.parametrize("place", ["China Grove, NC", "China Lake, CA", "South China, Maine", "Hong Kong, China", "Taipei, Taiwan", "Macau", "KOWLOON, , CHINA", "越南河南省 維先鎮 同文坊", "Mainland UK", "Harbin Basement", "300410 Lake Harbin KinderCare", "Dalian 151, San Antonio, TX", "Chinatown, New York, NY", "3033 King Rd, China, MI 48054"])
def test_abroad(place):
    assert not cn.places([place])


def test_one_spelling():
    assert cn.norm(["上海市"]) == cn.norm(["Shanghai, China"]) == cn.norm(["Shanghai, Shanghai, China"]) != cn.norm(["北京"])


@pytest.mark.parametrize("title, role", [("糖尿病事业部-医学信息沟通代表-北京", "Medical Sales Representative"), ("設備維修工程師", "Maintenance Technician"), ("销售顾问-南通", "Retail Sales Associate"), ("普工", "Production Operator"), ("Software Engineer 后端 Platform", "Software Engineer 后端 Platform")])
def test_titles(title, role):
    assert cn.english(title) == role


def test_staff_names_are_dropped():
    assert no_staff_names("MNM515 PME 技術副理 （王小明）") == "MNM515 PME 技術副理"
    assert no_staff_names("MNQ170 PQA 陈氏某某(约聘）") == "MNQ170 PQA"
    assert no_staff_names("Sales (Shanghai)") == "Sales (Shanghai)"


def test_talent_pools_are_not_jobs():
    assert NOT_A_JOB.search("四川分公司人才储备") and not NOT_A_JOB.search("门店储备经理MIT - 苏州中心店")
