"""South Korea places, look-alikes, Korean titles and the government open data files."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
kr = pytest.importorskip("korea_open_apply")
import korea_public_jobs as pub  # noqa: E402
from user_list_companies import key  # noqa: E402


@pytest.mark.parametrize("place", ["Seoul, South Korea", "서울", "KR - Seoul", "Pangyo", "Hwaseong-Lucestar,KOR", "(Asia) Camp Humphreys", "Korea, Republic of"])
def test_korea(place):
    assert kr.places([place])


@pytest.mark.parametrize("place", ["1000 N Humphreys St, Flagstaff, AZ 86001", "Humphreys, MS", "Joint Region Marianas Asan", "KIWI Osan Svolvær, Norway", "Koreatown, Los Angeles, CA", "Little Korea, New York, NY"])
def test_abroad(place):
    assert not kr.places([place])


def test_one_spelling():
    assert kr.norm(["서울"]) == kr.norm(["Seoul, South Korea"]) == kr.norm(["Seoul, Seoul, Korea, Republic of"]) != kr.norm(["부산"])


@pytest.mark.parametrize("title, role", [("[쿠팡] 재무기획 담당자 (고정비)", "Financial Analyst"), ("[쿠팡풀필먼트서비스] 물류센터 자동화 설비 보전 관리자", "Maintenance Technician"), ("Athlete 16PT (강남)", "Retail Sales Associate"), ("Software Engineer 백엔드 Platform", "Software Engineer 백엔드 Platform")])
def test_titles(title, role):
    assert kr.english(title) == role


@pytest.mark.parametrize("title, company, role", [
    ("2025년 무기계약직(경비원) 채용", "", "Security Guard"),  # "무기계약직" holds the word "machine"
    ("영양우체국 공무직 채용 공고", "영양우체국", ""),
    ("북구 임기제공무원 임용시험 공고", "", ""),
    ("국립공원공단 사무보조 채용", "국립공원공단", "Administrative Officer"),
    ("기장군 상시계약집배원 채용", "", "Mail Carrier"),
    ("전기 부기장 모집", "", "Airline Pilot"),
])
def test_public_roles(title, company, role):
    assert pub.role(title, company=company) == role


def test_not_vacancies():
    assert pub.NOT_OPEN.search("청원경찰 채용 서류전형 결과 공고") and pub.NOT_OPEN.search("[취소공고] 경비원 채용")
    assert not pub.NOT_OPEN.search("2025학년도 기간제교사 채용 공고")


def test_korean_employers_are_counted_apart():
    assert key("포항시청") != key("경주시청") and key("(주)일신전기") == key("일신전기 주식회사")
    assert key("Samsung Ltd") == key("Samsung")
