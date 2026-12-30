"""Vacancies of the Russian state job portal (open data, fetched by collect_trudvsem.py) -> reports/russia_jobs/russia_public_jobs.csv

Only IT and engineering jobs are taken (russia_it_engineering.py; the project owner asked for these alone on 2026-12-27).
The Russian title, employer and ad text are kept as published. English skills chosen from the title are marked as AI-written.
The same employer, title and town is one row, however many times it is advertised. Advertisements for military service are left out.
"""
import csv
import datetime
import json
import re
from collections import Counter

from collect_trudvsem import OUT, scrub
from russia_it_engineering import kind
from russian_titles import english
from skills_vocab import skills
from uk_open_apply import COLS
from uk_open_apply import write_up as shared
from user_list_companies import ROOT, any_key

REGIONS = dict(x.split("=") for x in "01=Adygea|02=Bashkortostan|03=Buryatia|04=Altai Republic|05=Dagestan|06=Ingushetia|07=Kabardino-Balkaria|08=Kalmykia|09=Karachay-Cherkessia|10=Karelia|11=Komi|12=Mari El|13=Mordovia|14=Sakha (Yakutia)|15=North Ossetia-Alania|16=Tatarstan|17=Tuva|18=Udmurtia|19=Khakassia|20=Chechnya|21=Chuvashia|22=Altai Krai|23=Krasnodar Krai|24=Krasnoyarsk Krai|25=Primorsky Krai|26=Stavropol Krai|27=Khabarovsk Krai|28=Amur Oblast|29=Arkhangelsk Oblast|30=Astrakhan Oblast|31=Belgorod Oblast|32=Bryansk Oblast|33=Vladimir Oblast|34=Volgograd Oblast|35=Vologda Oblast|36=Voronezh Oblast|37=Ivanovo Oblast|38=Irkutsk Oblast|39=Kaliningrad Oblast|40=Kaluga Oblast|41=Kamchatka Krai|42=Kemerovo Oblast|43=Kirov Oblast|44=Kostroma Oblast|45=Kurgan Oblast|46=Kursk Oblast|47=Leningrad Oblast|48=Lipetsk Oblast|49=Magadan Oblast|50=Moscow Oblast|51=Murmansk Oblast|52=Nizhny Novgorod Oblast|53=Novgorod Oblast|54=Novosibirsk Oblast|55=Omsk Oblast|56=Orenburg Oblast|57=Oryol Oblast|58=Penza Oblast|59=Perm Krai|60=Pskov Oblast|61=Rostov Oblast|62=Ryazan Oblast|63=Samara Oblast|64=Saratov Oblast|65=Sakhalin Oblast|66=Sverdlovsk Oblast|67=Smolensk Oblast|68=Tambov Oblast|69=Tver Oblast|70=Tomsk Oblast|71=Tula Oblast|72=Tyumen Oblast|73=Ulyanovsk Oblast|74=Chelyabinsk Oblast|75=Zabaykalsky Krai|76=Yaroslavl Oblast|77=Moscow|78=Saint Petersburg|79=Jewish Autonomous Oblast|83=Nenets Autonomous Okrug|86=Khanty-Mansi Autonomous Okrug|87=Chukotka|89=Yamalo-Nenets Autonomous Okrug".split("|"))
ARMY = re.compile(r"(?i)военн\w+ служб\w+ по контракт|служб\w+ по контракт|контрактник|\bвоеннослужащ\w+ (?:по контракт|контракт)|участи\w+ в (?:сво|специальной военной)|зоне сво|зона сво|военн\w* комиссариат|пункт отбора")
TIME = {"Полный рабочий день": "full time", "Сменная работа": "shift work", "Вахтовый метод": "rotation (fly-in, fly-out)", "Ненормированный рабочий день": "full time, irregular hours", "Неполный рабочий день/неполная рабочая неделя": "part time", "Режим гибкого рабочего времени": "flexible hours"}
EDU = {"Среднее профессиональное образование": "vocational", "Общее образование": "general school", "Высшее образование — бакалавриат": "university, bachelor's level", "Высшее образование — специалитет, магистратура": "university, master's level", "Высшее образование — подготовка кадров высшей квалификации": "postgraduate", "Требования не предъявляются": "none required"}
EMPTY = re.compile(r"(?i)^\W*(?:ничего не выбрано|не указано|требования не предъявляются|нет|отсутству\w+|согласно .{0,60}|-)?\W*$")
# manual and other trades that the shared English writer mistakes for office work or does not know: role, usual work, skills
TRADES = {
    "Construction Worker": ("building worker", "prepares surfaces and materials, builds or finishes parts of a building and follows the site's safety rules", "Building Trades; Hand and Power Tools; Reading Drawings; Physical Work; Site Safety"),
    "Mining Worker": ("mine or drilling worker", "runs drilling or mining equipment, supports the work face and follows strict safety rules", "Mining Equipment; Physical Work; Safety Procedures; Teamwork; Equipment Checks"),
    "Train Operator": ("railway worker", "keeps trains or track working, follows signals and timetables and records checks", "Railway Operations; Safety Procedures; Equipment Checks; Attention to Detail; Shift Work"),
    "Heavy Equipment Operator": ("heavy machinery operator", "drives and controls machines such as cranes, excavators or loaders, checks them daily and reports faults", "Heavy Machinery Operation; Equipment Checks; Load Safety; Basic Maintenance; Site Safety"),
    "Seafarer": ("ship or port worker", "keeps watch, handles ropes and cargo and maintains the vessel", "Seamanship; Watchkeeping; Vessel Maintenance; Safety Procedures; Teamwork"),
    "Farm Worker": ("livestock worker", "feeds and cares for animals, cleans their housing and watches their health", "Animal Care; Feeding; Hygiene; Physical Work; Reliability"),
    "Gardener": ("plant or crop worker", "plants, waters and looks after crops or green areas and uses garden or field equipment", "Plant Care; Crop Knowledge; Garden Equipment; Physical Work; Outdoor Work"),
    "Veterinarian": ("vet or animal health worker", "examines and treats animals, gives vaccinations and keeps health records", "Animal Health; Diagnosis; Vaccination; Hygiene Control; Record Keeping"),
    "Midwife": ("midwife", "cares for women before, during and after birth and for newborn babies", "Maternity Care; Patient Monitoring; Newborn Care; Hygiene; Medical Records"),
    "Musician": ("performing arts or cultural worker", "prepares rehearsals, performances or classes and works with groups of people", "Performance; Rehearsal Planning; Music or Stage Skills; Creativity; Group Work"),
    "Architect": ("architect", "designs buildings or areas, prepares drawings and checks them against building rules", "Architectural Design; AutoCAD; Technical Drawing; Building Regulations; Project Planning"),
    "Retail Sales Associate": ("shop worker", "serves customers, works at the till, fills shelves and checks prices and dates", "Customer Service; Cash Handling; Stocking Shelves; Product Knowledge; Teamwork"),
    "Cook": ("kitchen worker or cook", "prepares food, follows recipes and keeps the kitchen clean and safe", "Food Preparation; Recipes; Food Safety; Kitchen Hygiene; Teamwork"),
    "Cleaner": ("cleaner", "cleans rooms or outdoor areas, uses cleaning products safely and reports damage", "Cleaning; Hygiene; Reliability; Time Management; Physical Work"),
}


def write_up(title):
    """(text, skills, where they come from) for the Russian title"""
    en = english(title)
    if en in TRADES:
        role, work, sk = TRADES[en]
        return f"This job title matches the work of a {role}. Usually, a person in this role {work}.\nSkills usually asked for: {sk.replace('; ', ', ')}.", sk, "AI-written from the job title"
    return shared(en or "Unclear")


def tidy(t):
    t = re.sub("[\u0300\u0301\u00ad\u200b-\u200f\ufeff]", "", str(t or "")).replace("\u00a0", " ")
    t = re.sub(r"<br\s*/?>|</p>|</li>", "\n", t)
    t = re.sub(r"<[^>]{1,80}>|&nbsp;", " ", t)
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\r]+", " ", t)).strip()


def town(places, code):
    """the town of the first address: 'Адыгея республика, г. Майкоп, Ленина улица, 1' -> 'Майкоп'"""
    if code in ("77", "78") or not places:
        return ""
    for x in (y.strip() for y in places[0].split(",")):
        if m := re.match(r"(?:г\.|город|пгт\.?|пос[её]лок|с\.|село|д\.|деревня|станица|рп\.?)\s*([А-ЯЁ][А-Яа-яё -]+)$|([А-ЯЁ][А-Яа-яё -]+?)\s+(?:село|пос[её]лок(?: городского типа)?|деревня|станица|пгт|рп|рабочий пос[её]лок|хутор|город|аул)$", x):
            return (m[1] or m[2]).strip()
    return ""


def whole(x):
    """the API gives a number as 3 or as text"""
    m = re.match(r"\s*(\d+)", str(x or ""))
    return int(m[1]) if m else 0


def pay(v):
    lo, hi = whole(v.get("salary_min")), whole(v.get("salary_max"))
    if hi and hi < lo:
        lo, hi = lo, 0
    return "" if not lo and not hi else f"{lo}-{hi} RUB" if lo and hi and lo != hi else f"from {lo} RUB" if lo and not hi else f"up to {hi} RUB" if hi and not lo else f"{lo} RUB"


def row(v, code, day):
    title, who = tidy(v.get("job-name")), tidy(v.get("company"))
    parts, seen = [], set()
    for head, k in (("Обязанности", "duty"), ("Требования", "requirements"), ("Квалификация", "qualification"), ("Требования", "requirement_text"), ("Условия", "conditions"), ("Льготы", "benefit")):
        t = tidy(v.get(k))
        if t and not EMPTY.match(t) and t.lower() not in seen:
            seen.add(t.lower())
            parts.append(f"{head}: {t}")
    text = scrub("\n\n".join(parts))
    own = list(dict.fromkeys(tidy(s) for s in v.get("skills") or [] if tidy(s)))[:12]
    found = [s for s in skills(title + "\n" + text) if s != "AI"][:10]
    d, sk, how = write_up(title)
    real = [*own, *(s for s in found if s not in own)]
    if len(real) < 3:
        sk, how = (f"{'; '.join(real)} | {sk}", "ad text; skills after the | are AI-written from the job title") if real else (sk, how)
    else:
        sk, how = "; ".join(real), ""
    n, exp = whole(v.get("work_places")), whole(v.get("experience"))
    facts = " ".join(x for x in (f"Field: {v['field']}." if v.get("field") else "", f"Education: {EDU[v['education']]}." if v.get("education") in EDU else "", f"Experience: {exp} year{'s' if exp > 1 else ''}." if exp else "", f"Openings: {n}." if n else "") if x)
    ai = len(text) < 80
    if ai:
        text = "AI-written from the job title, not the employer's text.\n" + d + (f"\n\nText of the ad: {text}" if text else "")
    place = ", ".join(x for x in (town(v.get("places") or [], code), REGIONS.get(code, ""), "Russia") if x)
    return dict(data_type="real job title, AI-written description" if ai else "real ad", company=who, job_title=title, description=f"{text}\n\n{facts}".strip(), skills=sk, skills_source=how, location=place,
                employment_type="temporary" if v.get("employment") == "Временная работа" else TIME.get(v.get("schedule"), ""), pay_in_list=pay(v), posted_at=v.get("creation-date") or "", may_be_closed=f"open; listed on {day}", job_url=v["vac_url"], source="russia_trudvsem_open_data")


def saved():
    """(day, region code, vacancy) from the region pages and from the IT and engineering word pages"""
    for f in [*sorted(OUT.glob("??-??.json")), *sorted((OUT.parent / "trudvsem_it").glob("??-??.json"))]:
        day, d = datetime.date.fromtimestamp(f.stat().st_mtime).isoformat(), json.loads(f.read_text(encoding="utf-8"))
        for v in d if isinstance(d, list) else d["jobs"]:
            yield day, v.get("code", "") if isinstance(d, dict) else f.stem[:2], v


def build():
    c, seen, rows = Counter(), set(), []
    for day, code, v in saved():
        c["read"] += 1
        r = row(v, code, day)
        if not kind(r["job_title"]):
            c["left out: not IT or engineering"] += 1
        elif len(re.findall(r"\w", r["job_title"])) < 2 or not r["company"]:
            c["left out: no title or employer"] += 1
        elif ARMY.search(f"{r['company']} {r['job_title']} {r['description']}"):
            c["left out: military service"] += 1
        elif (k := (any_key(r["company"]), re.sub(r"\W+", "", r["job_title"].lower()), r["location"])) in seen or v["id"] in seen:
            c["same employer, title and town, merged"] += 1
        else:
            seen |= {k, v["id"]}
            c[r["data_type"]] += 1
            c[kind(r["job_title"])] += 1
            rows.append(r)
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with (ROOT / "reports/russia_jobs/russia_public_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "jobs", len({any_key(r["company"]) for r in rows}), "employers", dict(c))
    return rows


if __name__ == "__main__":
    build()
