import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from collect_trudvsem import clean, scrub, spread  # noqa: E402


@pytest.mark.parametrize("t", ["+7 903 1833266", "89283150009", "8 (495) 123-45-67", "8-928-315-00-09", "+7(928)3226288", "тел. 2-34-56", "Телефон: 123-45-67", "звоните 9283150009", "a.b@mail.ru", "t.me/somebody", "Иванова Мария Петровна", "Дмитрий Александрович Алпацкий"])
def test_contacts_go(t):
    out = scrub(f"Работа рядом. {t} Приходите")
    assert "removed]" in out and "Приходите" in out and "Работа рядом" in out
    assert not any(c.isdigit() for c in out) and "Петровн" not in out and "Алпацк" not in out


@pytest.mark.parametrize("t", ["от 150 000 до 300 000 рублей", "график 5/2, с 8.00 до 17.00", "ГОСТ 12.1.004-91", "Общество с ограниченной ответственностью", "стаж 3 года", "80000-120000 руб.", "от 80 000-120 000 руб.", "8 000-100000 руб.", "зарплата 85000 рублей", "2026-12-27", "Московская область, г. Домодедово"])
def test_ordinary_text_stays(t):
    assert scrub(t) == t


def test_contact_fields_are_never_kept():
    v = clean({"id": "1", "job-name": "Повар", "contact_list": [{"contact_value": "x"}], "contact_person": "Кто-то", "company": {"name": "Кафе", "email": "x@y.ru", "phone": "1", "inn": "2"}, "duty": "Звонить 89283150009"})
    assert not {"contact_list", "contact_person"} & set(v) and v["company"] == "Кафе" and "x@y.ru" not in str(v) and "8928" not in str(v)


def test_pages_are_spread():
    assert sorted(spread(100)) == list(range(100)) and spread(8)[:3] == [0, 4, 2] and spread(1) == [0] and spread(0) == []
