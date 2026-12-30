"""Which Russian jobs count as IT or engineering (the project owner asked for only these from Russia on 2026-12-27).

Decided by the job title alone: the portal's own field is the employer's business, so a hospital's programmer is filed under health care.
Trades (electricians, fitters, mechanics, machine operators) are not engineers and stay out.
Run it to write reports/russia_jobs/russia_it_real_ads.csv, the IT and engineering part of russia_real_ads.csv.
"""
import csv
import re

from user_list_companies import ROOT

IT = re.compile(r"(?i)программист|разработчик\w*(?! (?:урок|курс|мебел|учебн|рецепт|одежд))|девелопер по|систем\w+ администратор|администратор\w* (?:баз|сет|систем|сервер|информ|вычисл|linux|1с)|сетевой|тестировщик|\bqa\b|devops|\b(?:sre|ml|sql|java|python|php|frontend|backend|fullstack|android|ios|1c)\b|\b1[сc]\b(?!.*(?:бухгалтер|кассир|оператор|кладовщик))"
                r"|веб-?\s?(?:мастер|дизайн|разраб|програм)|web|(?:системн\w+|бизнес-?|веб|web|продуктов\w+)\s?-?аналитик|аналитик\w* (?:данн|bi|1с|систем|sql|ит\b|it\b)|data (?:scien|eng|anal)|информационн\w+ (?:безопасн|технолог|систем)|(?:кибер|инфо)безопасн|защит\w+ информац|(?:^|[^\w])(?:it|ит)(?:[^\w]|$)|автоматизаци\w+ (?:процесс|производ|и )|асу\b|асутп|техническ\w+ поддержк|искусственн\w+ интеллект|нейросет|цифров\w+ (?:трансформ|развит|технолог)|программн\w+ обеспеч")
ENG = re.compile(r"(?i)(?<!бизнес-)(?<!бизнес )инженер(?!но)|конструктор(?!ск\w+ отдел\w* секретар)|проектировщик|схемотехник|электроник\b|технолог(?!ическ)|главный (?:механик|энергетик|сварщик|метролог|маркшейдер|геолог|электрик)|энергетик|метролог|маркшейдер|геодезист|робототехник")
NOT = re.compile(r"(?i)провизор|художник|дизайнер(?!.*веб)|оператор\w* (?:1[сc]|эвм|пк)|учител|преподават|педагог|воспитат|методист|\bповар|кондитер|косметолог|парикмах|продав|секретар|делопроизвод|питани|уборщик|водител|корреспондент|менеджер по продаж|станочник|(?:оператор|наладчик)\w* (?:станк|линии|конвейер)|^(?:слесар|монт[её]р|монтажник|электрогазосварщик|электросварщик|электромонт|электрослесар|рабоч|разнорабоч|грузчик|токар|фрезеров|сборщик|маляр|курьер|охранник|кладовщик|бухгалтер|врач|медицин)")
# the employer ads carry English titles, or Russian ones
EN = re.compile(r"(?i)\b(?:software|developer|programmer|devops|sre|qa|tester|data (?:scientist|engineer|analyst)|machine learning|ml|ai|(?:systems?|sys|database) (?:administrator|admin|analyst)|cyber|security (?:analyst|architect)|cloud|network|full.?stack|back.?end|front.?end|architect|it|scientist|technical support|product analyst|tech lead)\b|engineer")
EN_NOT = re.compile(r"(?i)\b(?:sales|recruit\w*|account (?:manager|executive)|marketing|medical|teacher|tutor|annotat\w+|data entry|translator)\b")


def kind(title):
    """'IT', 'engineering' or '' """
    if re.search("[а-яё]", title, re.I):
        if NOT.search(title):
            return ""
        return "IT" if IT.search(title) else "engineering" if ENG.search(title) else ""
    if not EN.search(title) or EN_NOT.search(title):
        return ""
    return "engineering" if re.search(r"(?i)\b(?:mechanical|civil|process|electrical|field|service|project|structural|chemical|drilling|reservoir|petroleum|manufacturing|industrial|maintenance|commissioning|quality)\b.*engineer", title) else "IT"


def main():
    csv.field_size_limit(10**9)
    d = ROOT / "reports/russia_jobs"
    with (d / "russia_real_ads.csv").open(encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        rows, cols = list(rd), rd.fieldnames
    keep = [r for r in rows if kind(r["job_title"])]
    with (d / "russia_it_real_ads.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(keep)
    print(len(keep), "IT and engineering ads of", len(rows))


if __name__ == "__main__":
    main()
