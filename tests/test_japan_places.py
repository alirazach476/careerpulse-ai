"""Japan places, look-alikes, and Japanese titles."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
jp = pytest.importorskip("japan_open_apply")


@pytest.mark.parametrize("place", ["Tokyo", "東京都", "JPN - Osaka", "JP - Remote", "Yokohama, Kanagawa", "OCONUS-Japan-Yokosuka", "Tōkyō, Japan"])
def test_japan(place):
    assert jp.places([place])


@pytest.mark.parametrize("place", ["Muntinlupa City JP", "Philippines, Cavite (jp)", "Japantown, San Francisco, CA", "Tokyo Street, India", "JPMorgan Plaza", "SP: 01237 LOS ANGELES, California (LITTLE TOKYO)"])
def test_abroad(place):
    assert not jp.places([place])


def test_one_spelling():
    assert jp.norm(["東京都"]) == jp.norm(["Tokyo, Japan"]) == jp.norm(["Tokyo, Tokyo, Japan"]) != jp.norm(["大阪"])


def test_titles():
    assert jp.english("法人営業") == "Sales Representative"
    assert jp.english("看護師") == "Registered Nurse"
    assert jp.english("Senior Software Engineer / ソフトウェア") == "Senior Software Engineer / ソフトウェア"
    assert jp.english("【AstraZeneca】【CVRM】MR, 循環器") == "Medical Sales Representative"
    assert jp.english("受発注ｵﾍﾟﾚｰﾀｰ") == "Administrative Assistant"
    assert jp.english("溶接工") == "Welder"


def test_different_japanese_titles_are_different_jobs():
    from canada_open_apply import words

    assert words("法人営業 Tokyo") != words("看護師 Tokyo")
    assert words("Sales - Tokyo") == words("sales tokyo")


@pytest.mark.parametrize("title, listed", [("【27卒内定者用】生産技術職", False), ("カジュアル面談 for Students", False), ("オープンポジション", False), ("法人営業", True), ("【オープンポジション】楽天モバイル 基地局建設", True)])
def test_not_a_vacancy(title, listed):
    from usa_tidy import NOT_A_JOB

    assert bool(NOT_A_JOB.search(title)) != listed
