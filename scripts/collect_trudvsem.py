"""Vacancies from the open-data API of Работа России (trudvsem.ru, the Russian state job portal) -> data/reference/russia/trudvsem/<region>-<page>.json

The portal publishes this data free, "для использования без ограничений" (https://trudvsem.ru/opendata). The API host's robots.txt closes it to crawlers;
the project owner approved using the published API on 2026-12-27: this API only, slowly, no contact details.
So: one request at a time with a pause, stop at the first refusal, and contact people, phones and e-mails are dropped before anything is saved.
Usage: collect_trudvsem.py [number of pages]. A page is 100 vacancies; pages already saved are skipped, so it can be run again.
`offset` counts pages. Regions take turns, and the pages of a region are spread over its whole list, because one employer's vacancies stand together.
"""
import json
import re
import sys
import time

import httpx
from user_list_companies import ROOT

OUT = ROOT / "data/reference/russia/trudvsem"
API = "http://opendata.trudvsem.ru/api/v1/vacancies/region/{}00000000000?offset={}&limit=100"
PAUSE, LAST = 3, 99  # the API answers at most 10,000 vacancies per question
# subjects of the Russian Federation by code; Ukrainian territory under Russian control (90-95) is not taken as "Russia"
REGIONS = [f"{n:02}" for n in (77, 78, *range(1, 77), 79, 83, 86, 87, 89)]
KEEP = "id creation-date date_modify salary salary_min salary_max currency job-name vac_url schedule employment requirements duty qualification conditions benefit work_places skills term typicalPosition".split()
MAIL = re.compile(r"[\w.+-]+\s?@\s?[\w-]+(?:\s?\.\s?[\w-]+)+")
PHONE = re.compile(r"(?<![\d.,/-])(?:\+\s?7[\s(.-]*\d|\b[78][\s(.-]+[3489]\d?|\b[78](?=\d{10}\b)\d)\d{2,4}[\s).-]*\d{1,3}(?:[\s.-]*\d{2}){2}(?!\d)|\(\d{3,5}\)\s*\d{1,3}(?:[\s-]*\d{2}){2}(?!\d)|(?i:\b(?:тел|телефон\w*|моб|т|whats?app|ватсап|звон\w+|вотсап)\b[.:\s№]*)(?:по\s+(?:номеру|тел\w*)[.:\s]*)?\+?\d[\d\s()-]{4,17}\d|\b\d{2,3}-\d{2}-\d{2}\b|\b9\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}\b")
HANDLE = re.compile(r"(?i)(?:https?://)?(?:t\.me|wa\.me|vk\.com|vk\.me)/\S+|(?<![\w.])@[a-z]\w{3,}")
CAP = "[А-ЯЁ][а-яё]+"
PERSON = re.compile(rf"(?:{CAP}(?:-{CAP})?\s+)?{CAP}\s+[А-ЯЁ][а-яё]+(?:вич|вна|ична|вича|вне|вны|вной|вичу|ичне|ичны|ьич)(?:\s+{CAP}(?:ов|ев|ин|ова|ева|ина|ский|ский|ская|цкий|цкая|ко|ых|их|ук|юк|ян))?\b")


def scrub(t):
    """text without e-mails, phones, chat names and people's full names"""
    for rx, new in ((MAIL, "[email removed]"), (HANDLE, "[contact removed]"), (PHONE, "[phone removed]"), (PERSON, "[name removed]")):
        t = rx.sub(new, t)
    return t


def clean(v):
    """only the job facts of one vacancy"""
    def go(x):
        return scrub(x) if isinstance(x, str) else [go(y) for y in x] if isinstance(x, list) else {k: go(y) for k, y in x.items()} if isinstance(x, dict) else x
    out = {k: v[k] if k in ("id", "vac_url", "creation-date", "date_modify", "salary_min", "salary_max") else go(v[k]) for k in KEEP if v.get(k) not in (None, "", [])}
    req = v.get("requirement") or {}
    return out | dict(region=(v.get("region") or {}).get("name", ""), company=(v.get("company") or {}).get("name", ""), agency=(v.get("company") or {}).get("hr-agency"),
                      field=(v.get("category") or {}).get("specialisation", ""), education=req.get("education", ""), experience=req.get("experience"), requirement_text=scrub(req.get("qualification") or ""),
                      places=[scrub(a.get("location") or "") for a in (v.get("addresses") or {}).get("address") or []])


def spread(n):
    """0 .. n-1 so that any first part of the order is spread over the whole range: 0, middle, quarter, ..."""
    bits = max(n - 1, 1).bit_length()
    return [x for x in (int(f"{i:0{bits}b}"[::-1], 2) for i in range(2**bits)) if x < n]


class Refused(Exception):
    pass


def fetch(client, region, page, get=None, keep=clean):
    for wait in (30, 90, None):
        try:
            r = get(region, page) if get else client.get(API.format(region, page))
        except httpx.HTTPError as e:
            print(region, page, type(e).__name__, flush=True)
        else:
            if r.status_code in (401, 403, 429) or "captcha" in r.text[:3000].lower():
                raise Refused(f"{region} {page}: status {r.status_code}")
            if r.status_code == 200:
                try:
                    d = r.json()
                except ValueError:
                    raise Refused(f"{region} {page}: not data: {r.text[:200]!r}") from None
                return d["meta"].get("total") or 0, [keep(x["vacancy"]) for x in (d.get("results") or {}).get("vacancies") or []]
            print(region, page, r.status_code, flush=True)
        if wait:
            time.sleep(wait)
    return None


def main(limit):
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "totals.json"
    totals, got, failed, t0 = json.loads(f.read_text()) if f.exists() else {}, 0, 0, time.time()
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=150) as client:
        for turn in range(LAST + 1):
            for region in REGIONS:
                if region in totals:
                    order = spread(min(LAST + 1, -(-totals[region] // 100)))
                    if turn >= len(order):
                        continue
                    page = order[turn]
                else:
                    page = 0
                p = OUT / f"{region}-{page:02}.json"
                if p.exists():
                    continue
                if got >= limit:
                    return
                a = fetch(client, region, page)
                time.sleep(PAUSE)
                if a is None:
                    failed += 1
                    if failed >= 5:
                        raise SystemExit("five pages in a row failed; stopped")
                    continue
                failed, got = 0, got + 1
                if region not in totals:
                    totals[region] = a[0]
                    f.write_text(json.dumps(totals))
                p.write_text(json.dumps(a[1], ensure_ascii=False), encoding="utf-8")
                print(f"{got} region {region} page {page}: {len(a[1])} of {a[0]}, {round(time.time() - t0)} s", flush=True)


if __name__ == "__main__":
    try:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 420)
    except Refused as e:
        raise SystemExit(f"refused, stopped: {e}") from None
