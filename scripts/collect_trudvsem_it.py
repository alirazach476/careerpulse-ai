"""IT and engineering vacancies from the open-data API of the Russian state job portal -> data/reference/russia/trudvsem_it/<nn>-<page>.json

Same source, approval and manners as collect_trudvsem.py: the published API only, one request at a time, contact details dropped before saving.
It asks by word instead of by region, and leaves a word when a page brings few new IT or engineering titles. Can be run again: saved pages are skipped.
Usage: collect_trudvsem_it.py [number of pages]
"""
import json
import sys
import time

import collect_trudvsem as base
import httpx
from russia_it_engineering import kind

OUT = base.OUT.parent / "trudvsem_it"
WORDS = """программист|системный администратор|разработчик|информационная безопасность|защита информации|1С|тестировщик|системный аналитик|бизнес-аналитик|техническая поддержка|информационные технологии|DevOps|Python|Java|веб-разработчик|аналитик данных|АСУ ТП|сетевой инженер|базы данных
инженер|инженер-конструктор|инженер-технолог|инженер-электроник|инженер-проектировщик|конструктор|технолог|главный инженер|ведущий инженер|инженер ПТО|инженер-энергетик|инженер-механик|инженер-строитель|инженер-электрик|инженер КИПиА|инженер по качеству|инженер связи|инженер-химик|инженер-сметчик|инженер по охране труда|сервисный инженер|инженер-геодезист|маркшейдер|главный энергетик|главный механик|метролог|проектировщик|инженер по ремонту|инженер-лаборант|инженер-испытатель""".replace("\n", "|").split("|")
FEW, UKRAINE = 12, {"90", "91", "92", "93", "94", "95"}
NAMES = ("Донецкая", "Луганская", "Запорожская", "Херсонская", "Крым", "Севастополь")


def wanted(raw):
    """one API vacancy without contacts, or None when it is not IT or engineering, or not in Russia"""
    reg = raw.get("region") or {}
    code = str(reg.get("region_code") or "")[:2]
    v = base.clean(raw)
    where = " ".join([reg.get("name") or "", *v["places"][:1]])
    if not kind(v.get("job-name", "")) or code in UKRAINE or any(n in where for n in NAMES):
        return None
    return v | {"code": code}


def main(limit):
    OUT.mkdir(parents=True, exist_ok=True)
    seen = {v["id"] for f in OUT.glob("*.json") for v in json.loads(f.read_text("utf-8"))["jobs"]}
    got, failed, t0 = 0, 0, time.time()
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=150) as client:
        for n, word in enumerate(WORDS):
            for page in range(base.LAST + 1):
                p = OUT / f"{n:02}-{page:02}.json"
                if p.exists():
                    d = json.loads(p.read_text("utf-8"))
                else:
                    if got >= limit:
                        return
                    a = base.fetch(client, word, page, get=lambda q, o: client.get("http://opendata.trudvsem.ru/api/v1/vacancies", params=dict(text=q, offset=o, limit=100)), keep=wanted)
                    time.sleep(base.PAUSE)
                    if a is None:
                        failed += 1
                        if failed >= 5:
                            raise SystemExit("five pages in a row failed; stopped")
                        continue
                    failed, got, jobs = 0, got + 1, [v for v in a[1] if v]
                    new = [v for v in jobs if v["id"] not in seen]
                    seen |= {v["id"] for v in new}
                    d = dict(word=word, total=a[0], read=len(a[1]), new=len(new), jobs=new)
                    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                    print(f"{got} {word} page {page}: {len(new)} new of {len(jobs)} fitting, {a[0]} found; {len(seen)} in all, {round(time.time() - t0)} s", flush=True)
                if d["new"] < FEW or (page + 1) * 100 >= d["total"]:
                    break


if __name__ == "__main__":
    try:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
    except base.Refused as e:
        raise SystemExit(f"refused, stopped: {e}") from None
