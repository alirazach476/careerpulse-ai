import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from russia_public_jobs import ARMY, pay, row, town, write_up  # noqa: E402
from russian_titles import english  # noqa: E402
from share_rows import shared  # noqa: E402
from user_list_companies import any_key  # noqa: E402

V = {"id": "1", "job-name": "Электрогазосварщик", "company": 'МУП "Кристалл"', "duty": "Выполнение сварочных работ на трубопроводах города, подготовка деталей и контроль швов. Звонить 89283150009", "vac_url": "https://trudvsem.ru/vacancy/card/1/1", "creation-date": "2026-06-22",
     "salary_min": 37948, "salary_max": 40000, "schedule": "Сменная работа", "education": "Общее образование", "experience": 1, "work_places": 2, "places": ["Алтай республика, Майма село, Ленина улица, 1"], "field": "ЖКХ"}


@pytest.mark.parametrize("title,en", [("Медицинская сестра палатная", "Registered Nurse"), ("Врач-терапевт", "Doctor"), ("Ветеринарный врач", "Veterinarian"), ("Водитель автомобиля", "Truck Driver"), ("Водитель погрузчика", "Heavy Equipment Operator"), ("Слесарь-ремонтник", "Maintenance Technician"),
                                      ("Слесарь-сантехник", "Plumber"), ("Продавец-кассир", "Retail Sales Associate"), ("Учитель математики", "Teacher"), ("Программист 1С", "Software Engineer"), ("Главный бухгалтер", "Accountant"), ("Каменщик", "Construction Worker"), ("Дворник", "Cleaner"), ("Электромонтёр", "Electrician"), ("Вахтёр", "Security Guard")])
def test_titles(title, en):
    assert english(title) == en


def test_no_office_skills_for_a_bricklayer():
    assert "AutoCAD" not in write_up("Каменщик")[1] and "Building Trades" in write_up("Каменщик")[1]


def test_employers_in_other_alphabets_stay_apart():
    assert any_key('МБОУ "СОШ №2"') != any_key('МКОУ "Школа №2"') and any_key("Газпром") == any_key("ГАЗПРОМ") and any_key("Nestlé Ltd") == any_key("Nestlé")


@pytest.mark.parametrize("places,code,out", [(["Адыгея республика, г. Майкоп, Ленина улица, 1"], "01", "Майкоп"), (["Алтай республика, Майма село, Ленина улица"], "04", "Майма"), (["г. Москва, Сущёвская улица, 19"], "77", ""), ([], "05", ""), (["Башкортостан республика, Стерлитамакский район"], "02", "")])
def test_town(places, code, out):
    assert town(places, code) == out


@pytest.mark.parametrize("lo,hi,out", [(0, 0, ""), (100, 200, "100-200 RUB"), (100, 100, "100 RUB"), (100, 0, "from 100 RUB"), (0, 200, "up to 200 RUB"), (200, 100, "from 200 RUB")])
def test_pay(lo, hi, out):
    assert pay({"salary_min": lo, "salary_max": hi}) == out


def test_row():
    r = row(V, "04", "2026-12-27")
    assert r["data_type"] == "real ad" and r["location"] == "Майма, Altai Republic, Russia" and r["employment_type"] == "shift work" and r["posted_at"] == "2026-06-22"
    assert "8928" not in str(r) and "Openings: 2." in r["description"] and "Experience: 1 year." in r["description"] and r["skills_source"].startswith("AI-written")
    short = row(V | {"duty": "Сварка"}, "04", "2026-12-27")
    assert "AI-written description" in short["data_type"] and "Text of the ad: Обязанности: Сварка" in short["description"]
    assert "trudvsem.ru" in shared(r | {"record_type": "real job, not known to be closed"})["credit"]


@pytest.mark.parametrize("t,out", [("Военная служба по контракту", True), ("Рабочий (квота для участников СВО)", False), ("Преподаватель военной кафедры", False)])
def test_military_service(t, out):
    assert bool(ARMY.search(t)) is out
