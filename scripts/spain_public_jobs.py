"""Spanish public-sector job calls -> reports/spain_jobs/spain_public_jobs.csv

data/reference/spain/catalan_calls.json   Catalan public bodies, 2025-2026 (fetch_catalan_calls.py; data of CIDO, Diputació de Barcelona)
data/reference/spain/boe/<day>.json       state gazette BOE, section II.B (collect_boe_jobs.py)

One post of one call is one row, however many places it offers. The Catalan file has titles only, so its descriptions are AI-written and say so;
BOE rows carry the notice's own words. A post called again by the same body within 60 days counts once.
"""
import csv
import datetime
import json
import re
from collections import Counter

from collect_pk_portals import scrub
from spanish_titles import english
from uk_open_apply import COLS, write_up
from user_list_companies import ROOT, any_key

csv.field_size_limit(10**9)
D, TODAY = ROOT / "data/reference/spain", datetime.date.today()
NOTE = "AI-written from the job title, not the employer's text; the official notice is at the link.\n"
NOT_WORK = re.compile(r"(?i)obtenci[oó]n? de certificats|proves per a l'obtenci|bases generals|plans? d'ocupaci[oó] municipals? |certificats? de coneixements|sense vinculaci|\bpremis?\b|subvenci")
NUM = {w: n for n, ws in enumerate("un una uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|diecis[eé]is|diecisiete|dieciocho|diecinueve|veinte".split("|"), 1) for w in ws.replace("[eé]", "é").split()}
LEAD = re.compile(r"(?i)^(\d[\d.]*) (?:places?|plaça|llocs?)(?: de treball)?(?: de(?!l\b) | d'| )|^borsa (?:de treball )?(?:de|per a)(?: les?)?(?: places? (?:de |d'))?\s*")
POST = re.compile(r"(?i)^((?:(?:dos|tres|cuatro|quin|seis)?cient[oa]s? )?\w+(?: y \w+)?) (?:plazas?|puestos?)(?: de trabajo)? (?:de |del )(.+)")
SMALL = set("de del la las los el y e en para por a al con".split())
CATALAN = ("Barcelona", "Girona", "Lleida", "Tarragona")


def nice(name):
    """'MINISTERIO DE DEFENSA' -> 'Ministerio de Defensa' """
    if name.upper() != name:
        return name.strip()
    return " ".join(w.lower() if n and w.lower() in SMALL else w[:1] + w[1:].lower() for n, w in enumerate(name.split()))


CITY = {"Barcelona": (41.3900, 2.1650, 4.5), "Girona": (41.9820, 2.8240, 2.5), "Lleida": (41.6150, 0.6230, 2.5), "Tarragona": (41.1170, 1.2500, 2.5), "Madrid": (40.4300, -3.6900, 9)}  # centre and radius in km


def towns(rows):
    """names of all Catalan towns with a town hall"""
    return {re.sub(r"^Ajuntament (?:de |d'|del )", "", r["nom_ens"]).strip() for r in rows if r["nom_ens"].startswith("Ajuntament d") and " - " not in r["nom_ens"]}


def city(lat, lon):
    """one of the big cities when the office stands in it, else nothing: the nearest town hall is often the neighbour's"""
    return next((n for n, (a, b, km) in CITY.items() if ((lat - a) * 111) ** 2 + ((lon - b) * 83) ** 2 < km ** 2), "")


def where(who, title, lat, lon, known):
    """the town said in the title, else the town hall's own town, else the big city around the office"""
    said = next((x.strip() for x in reversed(re.findall(r"\(([^()]+)\)", title)) if x.strip() in known), "")
    if not said and (m := re.search(r"Serveis Territorials a (?:la |les )?([A-Z][\w' ]+?)\s*(?:\(|$)", title)) and m[1] in known:
        said = m[1]
    hall = re.match(r"Ajuntament (?:de |d'|del )(.+?)(?: - .*)?$", who)
    home = 40.5 < lat < 42.9 and 0.15 < lon < 3.4
    town = said or (hall[1] if hall and hall[1] in known else "") or city(lat, lon)
    return ", ".join(x for x in (town, "Catalonia" if home else "", "Spain") if x), home


def status(posted, until):
    """(word, note). A call without a closing day is counted as closed after 45 days"""
    if until:
        return ("open", f"open; applications until {until}") if until >= str(TODAY) else ("closed", f"applications closed on {until}")
    age = (TODAY - datetime.date.fromisoformat(posted)).days if posted else 999
    return ("not rechecked", f"published {posted}; closing day not stated, may be closed") if age <= 45 else ("closed", f"published {posted or 'on an unknown day'}; closing day not stated, treat as closed")


def make(company, title, text, skills, how, place, posted, note, state, url, source, ai):
    kind = ("real job title, AI-written description" if ai else "real ad") if state != "closed" else ("real job title, no longer listed (closed), AI-written description" if ai else "real ad, no longer listed (closed)")
    return scrub(dict(data_type=kind, company=company, job_title=title[:200], description=text, skills=skills, skills_source=how, location=place, employment_type="", pay_in_list="", posted_at=posted, may_be_closed=note, job_url=url, source=source))


class Repeats:
    """the same post of the same body within 60 days is one job"""

    def __init__(self):
        self.last = {}

    def seen(self, who, title, day):
        k = any_key(who), re.sub(r"\W+", "", title.lower())
        d = datetime.date.fromisoformat(day) if day else TODAY
        old, self.last[k] = self.last.get(k), d
        return bool(old) and abs((old - d).days) <= 60


def cached(en, memory={}):  # noqa: B006
    if en not in memory:
        memory[en] = write_up(en)
    return memory[en]


def catalan(c):
    d = json.loads((D / "catalan_calls.json").read_text("utf-8"))
    known, rep = towns(d["rows"]), Repeats()
    for r in sorted(d["rows"], key=lambda r: r["data_pub"], reverse=True):
        c["Catalan calls read"] += 1
        raw, who = " ".join(r["resum"].split()).strip(" ."), r["nom_ens"].strip()
        posted, until = r["data_pub"][:10], (r.get("termini_presentaci_") or "")[:10]
        posted = "" if posted > str(TODAY) else posted
        m = LEAD.match(raw)
        title = (raw[m.end():] if m else raw).strip(" .")
        title = title[:1].upper() + title[1:]
        if NOT_WORK.search(raw) or len(title) < 3:
            c["left out: not a job"] += 1
            continue
        place, home = where(who, title, float(r.get("latitud") or 0), float(r.get("longitud") or 0), known)
        if until and until < "2025-01-01":
            c["left out: closed before 2025"] += 1
            continue
        if not home and posted >= "2026-07-01":
            c["left out: state body, taken from the BOE instead"] += 1
            continue
        if rep.seen(who, title, posted or until):
            c["repeats merged"] += 1
            continue
        text, sk, how = cached(english(title))
        state, note = status(posted, until)
        if until and posted > until:  # the date is that of a later paper in the same file, not of the call
            posted = ""
        n = m[1] if m else None
        facts = f"Official notice: {raw}." + (f" Places: {n}." if n else " This is a job pool for temporary posts." if raw.lower().startswith("borsa") else "") + f" Source: CIDO, Diputació de Barcelona, open data of the Generalitat de Catalunya, updated {d['updated']}."
        c["Catalan " + state] += 1
        yield make(who, title, f"{NOTE}{text}\n\n{facts}", sk, how, place, posted, note, state, r["enlla"]["url"], "catalan_open_data", True)


def employer(row):
    """(body, province) from 'Resolucion de ..., del Ayuntamiento de Meira (Lugo), referente a ...'"""
    t = row["title"]
    m = re.search(r"(?i)(?:, |conjunta )(?:del|de la|de) ((?:Ayuntamiento|Diputaci[oó]n|Cabildo|Consejo|Consell|Mancomunidad|Consorcio|Comarca|Universi[dt]a[dt]|Ciudad|Concello|Concejo|Agrupaci[oó]n|Entidad|Patronato|Instituto|Fundaci[oó]n|Organismo|Ente|Junta (?:Vecinal|de Gobierno))\b.*?)(?:, (?:referente|por la que|por el que|conjunta|que |de correcci)| y (?:la Consejer|el Servicio)| referente a|$)", t)
    if not m:
        return nice(row["body"]), ""
    who = m[1].strip(" ,")
    p = re.search(r"\(([^()]+)\)\s*$", who)
    return re.sub(r"\s*\([^()]*\)\s*$", "", who).strip(" ,"), (p[1].split("/")[0].strip() if p else "")


def posts(row):
    """[(post, number)] named in one BOE notice"""
    out = []
    for p in row["text"]:
        if (m := POST.match(p)) and (m[1].lower() in NUM or m[1].isdigit() or " y " in m[1] or re.match(r"(?i)veinti|treint|cuarent|cincuent|sesent|setent|ochent|novent|cien|\w+cient", m[1])):
            job = re.split(r",|\.(?: |$)| de la plantilla| pertenecientes? | vacantes? | por el sistema| mediante | en turno| para personal", m[2])[0].strip(" .;:")
            if len(job) > 2:
                out.append((job[:1].upper() + job[1:160], NUM.get(m[1].lower()) or (int(m[1]) if m[1].isdigit() else None)))
    if out:
        return list(dict(reversed([(a.lower(), (a, b)) for a, b in out])).values())[::-1]
    t = row["title"]
    m = re.search(r"(?i)\b(?:ingreso|acceso|integraci[oó]n)\b.*?(?:en el|en la|al|a la|del|de la|a los|en los|a las|en las) ((?:Cuerpos?|Escalas?|Subescala|condici[oó]n|Carrera|categor[ií]a)\b.+?)(?:,|\.$| convoca| de la Administraci[oó]n| para plazas|$)", t)
    if m:
        return [(m[1][:1].upper() + m[1][1:160], None)]
    if "docentes universitarios" in t:
        return [("Profesorado de cuerpos docentes universitarios", None)]
    if m := re.search(r"(?i)\b(?:plazas?|puestos?)(?: de trabajo)? (?:de |del )((?!trabajo|libre|concurso|personal\b)[^,.]{5,140})", t):
        return [(m[1][:1].upper() + m[1][1:], None)]
    if row["heading"] and not re.match(r"(?i)personal|tribunal|procesos|procedimiento|puestos|libre designaci", row["heading"]):
        return [(row["heading"], None)]
    return []


def gazette(c, catalan_bodies):
    rep = Repeats()
    for f in sorted((D / "boe").glob("*.json"), reverse=True):
        day = f"{f.stem[:4]}-{f.stem[4:6]}-{f.stem[6:]}"
        for r in json.loads(f.read_text("utf-8")):
            c["BOE notices read"] += 1
            who, prov = employer(r)
            if prov in CATALAN or who.endswith(CATALAN) and any_key(who) in catalan_bodies:
                c["left out: Catalan body, already in the Catalan file"] += 1
                continue
            jobs = posts(r)
            if not jobs:
                c["left out: the notice does not name the post"] += 1
                continue
            m = re.search(r"(?i)^(?:Ayuntamiento|Concello|Concejo|Ciudad)(?: Aut[oó]noma)? de (.+)$", who)
            town = m[1] if m else (x[1] if (x := re.search(r"Universi[dt]a[dt] (?:Aut[oó]noma |Polit[eé]cnica |Complutense )?de ([A-ZÁÉÍÓÚ][\w ]+)$", who)) else "")
            if not prov and (x := re.search(r"^(?:Diputaci[oó]n (?:Provincial |Foral )?|Cabildo (?:Insular )?|Consej?o Insular )(?:de |del )(.+)$", who)):
                prov = re.split(r"[/,]", x[1])[0].strip()
            place = ", ".join(dict.fromkeys(x for x in (town, prov, "Spain") if x))
            body = "\n".join(r["text"])
            for job, n in jobs:
                if rep.seen(f"{who} {prov}", job, day):
                    c["repeats merged"] += 1
                    continue
                text, sk, how = cached(english(job))
                age = (TODAY - datetime.date.fromisoformat(day)).days
                state = "open" if age < 20 and re.search(r"(?i)(?:quince|veinte|treinta) d[ií]as", body) else "not rechecked" if age <= 45 else "closed"
                note = {"open": f"open; published {day}, applications for at least 15 days", "not rechecked": f"published {day}; may be closed", "closed": f"published {day}; the time to apply has passed"}[state]
                facts = f"Official notice: {r['title'].rstrip('.')}." + (f" Places: {n}." if n else "") + f" Basado en datos de la Agencia Estatal Boletín Oficial del Estado (https://www.boe.es), {r['id']} of {day}."
                ai = len(body) < 200
                c["BOE " + state] += 1
                yield make(who, job, f"{NOTE + text if ai else body[:6000]}\n\n{facts}", sk, how, place, day, note, state, r["url"], "boe_open_data", ai)


def build():
    c = Counter()
    rows = list(catalan(c))
    rows += list(gazette(c, {any_key(r["company"]) for r in rows}))
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    (ROOT / "reports/spain_jobs").mkdir(exist_ok=True)
    with (ROOT / "reports/spain_jobs/spain_public_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "jobs", len({any_key(r["company"]) for r in rows}), "employers", dict(c), "| blank", sum(not (r["skills"] and r["description"] and r["company"] and r["job_title"]) for r in rows))
    print("skills", Counter(r["skills_source"] for r in rows).most_common(5))
    return rows


if __name__ == "__main__":
    build()
