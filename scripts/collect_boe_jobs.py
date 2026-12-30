"""Public job calls in Spain's state gazette (BOE), section II.B -> data/reference/spain/boe/<yyyymmdd>.json

Uses the published open-data API for each day's list and the public page of each call (the list says only "una plaza"; the page names the post).
The BOE allows reuse, also commercial, when it is named as the source (https://www.boe.es/informacion/aviso_legal/index.php).
Pages that its robots.txt closes one by one are never opened. One request at a time with a pause; stops at the first refusal; the signature with the person's name is not kept.
Usage: collect_boe_jobs.py FIRST_DAY [LAST_DAY]   newest day first; days already saved are skipped, so it can be run again.
"""
import datetime
import html
import json
import re
import sys
import time

import httpx
from user_list_companies import ROOT

OUT = ROOT / "data/reference/spain/boe"
CALL = re.compile(r"(?i)convocatoria (?:para|de)|se convoca|por la que se anuncia\w* (?:la )?convocatoria|convocan")
NOT_CALL = re.compile(r"(?i)relaci[oó]n de (?:personas |aspirantes )?(?:aprobad|admitid)|se resuelve|deja\w* sin efecto|se (?:modifica|corrig|amplia|amplía|nombra|suspende|aplaza)|correcci[oó]n de err|composici[oó]n de|tribunal calificador|listas? (?:provisional|definitiv)|fecha,? (?:hora|lugar)|desiert|se adjudica|se declara")


def as_list(x):
    return x if isinstance(x, list) else [x] if x else []


def items(day):
    """(body, heading, item) of section II.B in one day's API answer"""
    for issue in as_list(day["data"]["sumario"]["diario"]):
        for s in as_list(issue.get("seccion")):
            if s["codigo"] == "2B":
                for dep in as_list(s.get("departamento")):
                    for it in as_list(dep.get("item")):
                        yield dep["nombre"], "", it
                    for e in as_list(dep.get("epigrafe")):
                        for it in as_list(e.get("item")):
                            yield dep["nombre"], e["nombre"], it


def lines(page):
    """the paragraphs of the notice, without its signature"""
    a = page.find('id="textoxslt"')
    if a < 0:
        return []
    z = page.find('class="marcadores"', a)
    t = page[page.find(">", a) + 1:z if z > 0 else len(page)]
    out = [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", p)).split()) for p in re.split(r"</p>|</li>|</h\d>|</tr>", t)]
    keep = []
    for p in filter(None, out):
        if re.search(r"\b\d{1,2} de \w+ de 20\d\d\s?\.\s?[–—-]", p) or p.startswith(("Análisis", "ANÁLISIS")):  # place, date and the signing person
            break
        keep.append(p)
    return keep


def main(first, last):
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=60, follow_redirects=True) as c:
        def get(url, **h):
            for wait in (15, 60, None):
                try:
                    r = c.get(url, headers=h)
                except httpx.HTTPError:
                    r = None
                time.sleep(0.7)
                if r is not None and (r.status_code in (401, 403, 429) or "captcha" in r.text[:3000].lower()):
                    raise SystemExit(f"refused, stopped: {url} {r.status_code}")
                if r is not None and r.status_code in (200, 404):
                    return r
                if wait:
                    time.sleep(wait)
            raise SystemExit(f"no answer, stopped: {url}")
        closed = set(re.findall(r"BOE-A-\d+-\d+", get("https://www.boe.es/robots.txt").text))
        day, n = last, 0
        while day >= first:
            f = OUT / f"{day:%Y%m%d}.json"
            if day.weekday() < 6 and not f.exists():
                r, rows = get(f"https://www.boe.es/datosabiertos/api/boe/sumario/{day:%Y%m%d}", Accept="application/json"), []
                for dep, head, it in items(r.json()) if r.status_code == 200 else ():
                    t = it["titulo"]
                    if it["identificador"] in closed or not CALL.search(t) or NOT_CALL.search(t):
                        continue
                    p = get(it["url_html"])
                    rows.append(dict(id=it["identificador"], body=dep, heading=head, title=t, url=it["url_html"], text=lines(p.text)[:14] if p.status_code == 200 else []))
                f.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
                n += len(rows)
                print(day, len(rows), "calls;", n, "in all", flush=True)
            day -= datetime.timedelta(days=1)


if __name__ == "__main__":
    a = [datetime.date.fromisoformat(x) for x in sys.argv[1:]]
    main(a[0], a[1] if len(a) > 1 else datetime.date.today())
