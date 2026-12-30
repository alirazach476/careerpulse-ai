import collect_trudvsem_it as it
from russia_it_engineering import kind


def test_kind():
    for t in ("Инженер-программист", "Системный администратор", "Программист 1С", "Специалист по информационной безопасности", "Senior Backend Engineer", "Database Administrator"):
        assert kind(t) == "IT", t
    for t in ("Инженер ПТО", "Ведущий инженер-конструктор", "Главный энергетик", "Технолог", "Field Service Engineer"):
        assert kind(t) == "engineering", t
    for t in ("Учитель информатики", "Слесарь-сантехник", "Бизнес-инженер", "Провизор-технолог", "Оператор станков с программным управлением", "Продавец", "Оператор 1С", "Account Manager", "Техник группы инженерно-технического обеспечения"):
        assert kind(t) == "", t


def vacancy(title, code, region="Омская область"):
    return {"id": "1", "job-name": title, "region": {"region_code": code, "name": region}, "company": {"name": "Завод"}, "duty": "Пишите на a@b.ru"}


def test_wanted_drops_other_work_other_countries_and_contacts():
    v = it.wanted(vacancy("Программист", "5500000000000"))
    assert v["code"] == "55" and "@" not in v["duty"]
    assert it.wanted(vacancy("Повар", "5500000000000")) is None
    assert it.wanted(vacancy("Программист", "9300000000000", "Донецкая Народная Республика")) is None


def test_numbers_given_as_text():
    from russia_public_jobs import pay, whole
    assert [whole(x) for x in ("3", 3, None, "", "от 1 года", "5 лет")] == [3, 3, 0, 0, 0, 5]
    assert pay({"salary_min": "60000", "salary_max": 90000}) == "60000-90000 RUB"
