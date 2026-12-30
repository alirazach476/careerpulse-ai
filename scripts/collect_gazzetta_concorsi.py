"""Public competitions ("concorsi") from Italy's official gazette, 4th special series -> data/reference/italy/gazzetta/<year>.json and texts.json

Usage: collect_gazzetta_concorsi.py YEAR [YEAR ...] | texts
Permission: the site states that reproducing its electronic texts is allowed if the source, the non-authentic character and the free
availability are mentioned; it has no robots.txt rules (404 on 2026-12-27). One request at a time with a pause; stops on 403/429.
"""
import datetime
import html
import json
import re
import sys
import time

import httpx
from user_list_companies import ROOT

OUT, SITE = ROOT / "data/reference/italy/gazzetta", "https://www.gazzettaufficiale.it"
MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
WEB = httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=60, follow_redirects=True)
clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x or ""))).strip()  # noqa: E731


def get(path):
    for n in range(3):
        try:
            r = WEB.get(SITE + path)
        except httpx.HTTPError as e:
            print("  retry", type(e).__name__, flush=True)
            time.sleep(10 * (n + 1))
            continue
        if r.status_code in (403, 429) or "Request Rejected" in r.text[:200] or "captcha" in r.text[:3000].lower():
            sys.exit(f"refused ({r.status_code}): stopped")
        time.sleep(0.7)
        if r.status_code == 200:
            return r.text
    return ""


def day(s):
    m = re.search(r"(\d{1,2})\D{0,3}\s+([a-z]+)\s+(\d{4})", s or "")
    return f"{m[3]}-{MONTHS.index(m[2]) + 1:02d}-{int(m[1]):02d}" if m and m[2] in MONTHS else ""


def notices(page, date, number):
    """the rows of one issue; section and employer headings stand above the notices they cover"""
    rows, section, who = [], "", ""
    for m in re.finditer(r'(?s)<span class="(rubrica|emettitore)">(.*?)</span>|<span class="risultato">(.*?)<!--', page):
        if m[1] == "rubrica":
            section = clean(m[2])
        elif m[1]:
            who = clean(m[2])
        elif code := re.search(r"codiceRedazionale=(\w+)", m[3]):
            kind = clean(re.search(r'(?s)<span class="data">(.*?)(?:<font|</span>)', m[3])[1])
            title = re.sub(rf"\s*\({code[1]}\)\s*$", "", clean(m[3].rsplit(code[1] + '">', 1)[-1]))
            rows.append(dict(code=code[1], date=date, issue=number, section=section, employer=who, kind=kind, deadline=day(clean((re.search(r"(?s)<font.*?>(.*?)</font>", m[3]) or ["", ""])[1])), title=title))
    return rows


def year(y):
    f = OUT / f"{y}.json"
    rows = json.loads(f.read_text("utf-8")) if f.exists() else []
    done = {r["date"] for r in rows}
    issues = sorted(set(re.findall(r"concorsi/caricaDettaglio\?dataPubblicazioneGazzetta=([\d-]+)&(?:amp;)?numeroGazzetta=(\d+)", get(f"/ricercaArchivioCompleto/concorsi/{y}?anno={y}"))), reverse=True)
    for n, (d, i) in enumerate(issues):
        if d not in done:
            new = notices(get(f"/gazzetta/concorsi/caricaDettaglio?dataPubblicazioneGazzetta={d}&numeroGazzetta={i}"), d, i)
            rows += new
            if not new:
                print("  nothing read from issue", d, i, flush=True)
            if n % 10 == 9:
                f.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
    f.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
    print(y, len(issues), "issues", len(rows), "notices", flush=True)


def texts():
    """the full notice, only for those still open for applications"""
    f, today = OUT / "texts.json", datetime.date.today().isoformat()
    have = json.loads(f.read_text("utf-8")) if f.exists() else {}
    todo = [r for p in sorted(OUT.glob("20*.json"))[-1:] for r in json.loads(p.read_text("utf-8")) if r["deadline"] >= today and r["code"] not in have]
    print(len(todo), "open notices to read", flush=True)
    for n, r in enumerate(todo, 1):
        p = get(f"/atto/concorsi/caricaArticoloDefault/originario?atto.dataPubblicazioneGazzetta={r['date']}&atto.codiceRedazionale={r['code']}&atto.tipoProvvedimento=CONCORSO")
        body = re.search(r"(?s)<pre[^>]*>(.*?)</pre>", p) or re.search(r"(?s)<body[^>]*>(.*)</body>", p)
        have[r["code"]] = html.unescape(re.sub(r"<[^>]+>", " ", body[1])).strip() if body else ""
        if n % 25 == 0:
            f.write_text(json.dumps(have, ensure_ascii=False), "utf-8")
    f.write_text(json.dumps(have, ensure_ascii=False), "utf-8")
    print("texts", len(have), "empty", sum(not v for v in have.values()), flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for a in sys.argv[1:]:
        texts() if a == "texts" else year(a)
