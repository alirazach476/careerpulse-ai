"""Real vacancies from French open data -> reports/france_jobs/france_public_jobs.csv

csp.csv              notices of the national public-service job site (https://www.data.gouv.fr/datasets/6322e99e12175f7eb26ff465), weekly file of 2026-11-22
bpce.json            the BPCE banking group's own vacancies (https://www.data.gouv.fr/datasets/60f0cca15543e9c0c9decb05)
iledefrance.json     Ile-de-France Region and its high schools (https://www.data.gouv.fr/datasets/60de8f9062812f0e7bf9ae1b)
tours.json, tours_metropole.json, gpso.json   Tours, Tours Metropole, Grand Paris Seine Ouest

Licence Ouverte (Etalab): reuse allowed with the source and date named. The csp file gives no duties, so those rows carry a labelled AI-written description
plus the facts of the notice. Only notices still running on the file's date are taken: the other 290,000 of the year had already ended.
"""
import csv
import datetime
import html
import json
import re
from collections import Counter

from collect_pk_portals import scrub
from french_titles import english, plain
from uk_open_apply import COLS, write_up
from usa_tidy import NOT_A_JOB
from user_list_companies import ROOT, key, no_staff_names

csv.field_size_limit(10**9)
D = ROOT / "data/reference/france"
TODAY = datetime.date.today().isoformat()
FILE_DAY = "2026-11-22"
NOTE = "AI-written from the job title, not the employer's text; the open data gives no duties.\n"
CSP = "https://www.data.gouv.fr/datasets/6322e99e12175f7eb26ff465"
GENERIC = {"communes": "Town council", "structures de cooperation territoriale": "Local public body", "conseils departementaux": "Departmental council", "conseils regionaux": "Regional council", "etablissements publics de cooperation intercommunale": "Association of towns",
           "centres communaux d'action sociale": "Town social service (CCAS)", "etablissements publics locaux": "Local public body", "services departementaux d'incendie et de secours": "Departmental fire and rescue service"}
BODY = re.compile(r"\b(?:mairie|commune|ville|communaute|cc|ca|agglo\w*|metropole|eurometropole|syndicat|sivu|sivom|sivos|sictom|smictom|ccas|cias|departement\w*|conseil|region|collectivite|sdis|centre de gestion|cdg|caisse|office|epci|ept|sm|siaep|pays|grand|service|territoire|regie|ehpad|cnfpt|ecole|parc|terres?|val|coeur)\b")


CAP = r"[A-ZÀ-Ý][A-ZÀ-Ýa-zà-ÿ'-]+"
PRIVATE = [(re.compile(r"(?<!\d)(?<!\d-)(?:\+33 ?(?:\(0\))?|0)[ .]?[1-9](?:[ .-]?\d{2}){4}(?!-?\d)"), "[phone removed]"),
           (re.compile(rf"\b(?:M\.|Mr|Mme|Mmes|Mlle|Madame|Monsieur)[ \u00a0]+(?!le |la |l')(?:{CAP}[ \u00a0]+)?[A-ZÀ-Ý][A-ZÀ-Ý'-]{{2,}}"), "[name removed]"),
           (re.compile(rf"(?<=Contact RH : ){CAP} [A-ZÀ-Ý'-]{{3,}}"), "[name removed]")]


def day(s):
    m = re.match(r"(\d\d)/(\d\d)/(\d{4})", s or "")
    return f"{m[3]}-{m[2]}-{m[1]}" if m else ""


def split_employer(title, city, org):
    """the territorial site writes 'job title - employer'; returns (title, employer or '')"""
    title = re.sub(r"(?i)e\.h\.p\.a\.d\.?", "EHPAD", title)
    if " - " not in title:
        return title, ""
    left, last = (x.strip() for x in title.rsplit(" - ", 1))
    p, c = plain(last), plain(city)
    if not left or re.search(r"\([hf]\s*/\s*[hfx]\)|\b[hf]/[hf]\b|^\d+$|\bcdd\b|\bcdi\b", p):
        return title, ""
    if BODY.search(p) or key(p) == key(c) or (key(c) and key(c) in key(p)) or len(p) > 3 and (re.search(r"\([hf]/[hf]\)$", plain(left)) or last.isupper() and not left.isupper() or re.match(r"(?:com|cdc|c\.?c)\b", p)):
        return left, last
    return title, ""


def employer(r, title, city):
    """(title, employer): the named employer when the notice gives one, else the kind of body and its town"""
    org = " ".join(r["Organisme de rattachement"].split())
    if plain(org) not in GENERIC:
        return title, f"{org} (ministry not named)" if re.fullmatch(r"secretariat general(?: \(sg\))?", plain(org)) else org
    left, name = split_employer(title, city, org)
    if re.fullmatch(r"mairie|c\.?c\.?a\.?s\.?|ehpad|ville|commune", plain(name)):  # "job - COMMUNE DE X - MAIRIE"
        again, more = split_employer(left, city, org)
        left, name = (again, more if plain(name) in ("mairie", "ville", "commune") else f"{name}, {more}") if more else (left, f"{name}, {city}" if city else name)
    named = " ".join(r["Employeur"].split("\n")[0].split())
    if not name and 3 < len(named) < 90:
        name = named
    name = re.sub(r"(?i)^autres de ", "", name)
    if name and re.fullmatch(r"communes?", plain(org)) and key(plain(name)) == key(plain(city)):
        name = f"Mairie de {name}"
    return left, name or f"{GENERIC[plain(org)]}, {city or r['Localisation du poste'] or 'place not given'} (name not given)"


def csp(c):
    for r in csv.DictReader((D / "csp.csv").open(encoding="utf-8-sig", newline=""), delimiter=";"):
        c["read"] += 1
        end, first = day(r["Date de fin de publication par défaut"]), day(r["Date de première publication"])
        if end < FILE_DAY and (end or first < "2026-09-22"):
            c["left out: ended before the file was made" if end else "left out: no end date and older than two months"] += 1
            continue
        city = " ".join(r["Lieu d'affectation (sans géolocalisation)"].split())
        m = re.search(r"\b\d{5} +([^\d:()]+)$", " ".join(r["Lieu d'affectation"].split()))
        city = "" if len(city) > 40 or re.search(r"\d", city) else city
        if m and not (city and r["Versant"].endswith("Territoriale")):  # the state's own notices write a building here, not a town
            city = m[1].strip(" ,-")
        city = re.sub(r"(?i),? france$", "", city)
        title, co = employer(r, " ".join(r["Intitulé du poste"].split()), city)
        g = {k: " ".join((v or "").split()) for k, v in r.items()}
        telework = {"Oui": "yes", "Non": "no"}.get(g["Télétravail"], "")
        facts = [("reference", g["Référence"]), ("official job group", g["Métier"].strip("*")), ("grade", g["Catégorie"]), ("post", g["Nature de l'emploi"]), ("contract length", g["Durée du contrat"]), ("starts", day(g["Date de vacance de l'emploi"])),
                 ("education", g["Niveau d'études"]), ("experience", g["Niveau d'expérience min. requis"].replace("Non renseigné", "")), ("telework", telework), ("skills named by the employer", r["Compétences attendues"].strip("* \n")[:1500])]
        open_now = not end or end >= TODAY
        yield dict(company=co, title=title, text="", en=(english(title), english(g["Métier"])), facts=facts, open=open_now, etype=("Full time" if g["Temps Plein"] == "Oui" else "Part time" if g["Temps Plein"] == "Non" else "") + (", " + g["Nature de contrat"] if g["Nature de contrat"] else ""),
                   location=", ".join(x for x in (city, g["Localisation du poste"], "France") if x), posted=first, pay="", url=CSP, src="public_service",
                   note=(f"on the site on {FILE_DAY}, " + (f"apply by {end if end < '2030' else 'date not fixed'}" if end else "no closing date given; not rechecked since")) if open_now else f"closed; applications ended {end}")


def text_of(*parts):
    t = "\n".join(p for p in parts if p)
    t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br ?/?>|</p>|</li>|</h\d>", "\n", t)))
    for rx, new in PRIVATE:
        t = rx.sub(new, t)
    return "\n".join(" ".join(x.split()) for x in t.splitlines() if x.strip())


def small(c):
    def load(n):
        rows = json.loads((D / n).read_text("utf-8"))
        c["read"] += len(rows)
        return rows, datetime.date.fromtimestamp((D / n).stat().st_mtime).isoformat()
    rows, seen = load("bpce.json")
    for r in rows:
        if r["country"] != "France":
            c["left out: job outside France"] += 1
            continue
        yield dict(company=r["organization"] or r["company"], title=r["title"], text=text_of(r["description"]), en=(english(r["title"]), english(r["category"] or "")), facts=[("reference", r["referencenumber"]), ("education", r["degree"])], open=True, etype=r["jobtype"] or "",
                   location=", ".join(x for x in (r["city"], r["state"], "France") if x), posted="", pay="", url=r["url"], src="bpce", note=f"listed on {seen}")
    rows, seen = load("iledefrance.json")
    for r in rows:
        school = f"Lycée {r['vac_lycee_eple'].title()}, " if r.get("vac_lycee_eple") else ""
        yield dict(company=r["nom_de_la_collectivite"], title=r["vacancy_title"], text=text_of(r.get("def_missions"), r.get("vac_mission_txt"), r.get("vac_profil_txt")), en=(english(r["vacancy_title"]), english(r.get("vac_metier_2") or "")), facts=[("reference", r["vacancy_ref"]), ("grade", r["vac_categorie"])], open=True, etype=r.get("vac_type_contrat") or "",
                   location=school + ", ".join(x for x in (r.get("vac_lycee_commune") or r.get("vac_lieu_travail"), "Île-de-France", "France") if x), posted=r["vacancy_activation_date"] or "", pay="", url="https://www.iledefrance.fr/region-recrute", src="ile_de_france", note=f"listed on {seen}")
    for n in ("tours.json", "tours_metropole.json"):
        rows, seen = load(n)
        for r in rows:
            end = (r["scheduled_end_date"] or "")[:10]
            yield dict(company=r["organisation_name"], title=r["title"], text=text_of(r["position_description"], r["profile_description"]), en=(english(r["title"]), ""), facts=[("reference", r["reference"])], open=not end or end >= TODAY, etype=r["contract_type_name"] or "", location=f"{r['town']}, France", posted=(r["last_publication_date"] or "")[:10], pay="",
                       url=r["url"].split("?")[0], src="tours", note=f"listed on {seen}; closes {end}")
    rows, seen = load("gpso.json")
    for r in rows:
        if r["ouvert"].lower() != "oui":
            c["left out: post not open"] += 1
            continue
        yield dict(company="Grand Paris Seine Ouest", title=r["poste"], text="", en=(english(r["poste"]), ""), facts=[("reference", r["ref_offre"]), ("grade", " ".join(x for x in (r["categorie"], r["grade"]) if x)), ("department", r["direction"])], open=True, etype="", location=f"{r['localisation_poste']}, France", posted=r["date_ouverture"] or "", pay="",
                   url="https://www.data.gouv.fr/datasets/5e27918cdee7e7242c25e8d6", src="grand_paris_seine_ouest", note=f"listed on {seen}")


def build():
    c, seen, cache, rows, vague = Counter(), set(), {}, [], Counter()
    known = {t for t in _roles()}
    for part in (small, csp):
        for j in part(c):
            title = no_staff_names(j["title"].strip())
            if NOT_A_JOB.search(title):
                c["left out: not a vacancy"] += 1
                continue
            if not title or not j["company"]:
                c["left out: no title or employer"] += 1
                continue
            same = key(j["company"]) or j["company"], re.sub(r"\W+", "", plain(title)), plain(j["location"]), j["src"] == "ile_de_france" and j["text"][:300]
            if same in seen:
                c["repeats merged"] += 1
                continue
            seen.add(same)
            role = next((x for x in j["en"] if x in known), j["en"][0])
            if role not in cache:
                cache[role] = write_up(role)
            d, sk, how = cache[role]
            if "general" in how:
                vague[title[:60]] += 1
            ai = len(j["text"]) < 200
            facts = "; ".join(f"{k}: {v}" for k, v in j["facts"] if v)
            c["open" if j["open"] else "closed", j["src"]] += 1
            c[how] += 1
            kind = ("real job title, AI-written description" if j["open"] else "real job title, no longer listed (closed), AI-written description") if ai else ("real ad" if j["open"] else "real ad, no longer listed (closed)")
            rows.append(scrub(dict(data_type=kind, company=j["company"], job_title=title, description=(NOTE + d if ai else j["text"]) + (f"\nFacts in the notice: {facts}." if facts else ""), skills=re.sub(r";\s*", "; ", sk), skills_source=how, location=j["location"], employment_type=j["etype"].strip(", "),
                                   pay_in_list=j["pay"], posted_at=j["posted"], may_be_closed=j["note"], job_url=j["url"], source="france_open_data_" + j["src"])))
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    out = ROOT / "reports/france_jobs"
    out.mkdir(exist_ok=True)
    with (out / "france_public_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "jobs", len({key(r["company"]) for r in rows}), "employers", dict(c))
    return rows, vague


def _roles():
    from french_titles import RULES
    return (b for _, b in RULES)


if __name__ == "__main__":
    build()
