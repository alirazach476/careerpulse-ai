"""Italian public competitions -> reports/italy_jobs/italy_public_jobs.csv

data/reference/italy/gazzetta/<year>.json   notices of the official gazette, 4th special series (collect_gazzetta_concorsi.py)
data/reference/italy/gazzetta/texts.json    the full notice, for those still open for applications

The gazette allows its electronic texts to be reproduced when the source, their non-authentic character and their free availability are named: every row does.
One notice is one row, however many posts it offers. Corrections, exam dates, withdrawals, scholarships, courses and licences are left out.
"""
import csv
import datetime
import json
import re
from collections import Counter

from collect_pk_portals import scrub
from french_titles import plain
from italian_titles import english
from uk_open_apply import COLS, write_up
from user_list_companies import ROOT, key

csv.field_size_limit(10**9)
D, TODAY = ROOT / "data/reference/italy/gazzetta", datetime.date.today().isoformat()
NOTE = "AI-written from the job title, not the employer's text; the full notice is at the link.\n"
NOT_WORK = re.compile(r"(?i)\bbors[ae]\b|ammission[ei] a|\bcorso (?:di|per)|\bcorsi (?:di|per)\b|dottorat|\blicenz[ae]\b|autorizzazion|abilitazion|esam[ei] di stato|sedi farmaceutiche|\bsessione\b|premi[oa]?\b(?= di (?:studio|laurea))|master universitari|accadem\w+ militar|allievi della|scuola superiore|^(?:rettifica|modifica|revoca|annullamento|proroga|riapertura|approvazione|graduatoria|integrazione|diario|rinvio|sospensione|avviso relativo|errata|nomina|sostituzione|costituzione|elenco|formazione di (?:un )?elenc|aggiornamento|comunicat)|ex.?tempore|sorteggio")
WORK = re.compile(r"(?i)\bpost[oi]\b|incaric|copertura|assunzion|chiamata|assegn[oi] (?:di|per)|selezion|reclutament|stabilizzazion|mobilit|avviament|graduatori")
NUM = dict(zip("un uno una due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici sedici diciassette diciotto diciannove venti".split(), [1, 1, 1, *range(2, 21)]))
TENS = dict(venti=20, trenta=30, quaranta=40, cinquanta=50, sessanta=60, settanta=70, ottanta=80, novanta=90, cento=100, duecento=200, trecento=300)
END = re.compile(r"(?i),? a tempo\b.*|,? (?:con|in) (?:contratto|rapporto|tenure|regime)\b.*|, (?:in )?(?:tenure|area|categoria|cat\.|per|di cui|della durata|presso|da |con |riservat|ruolo|indett|varie |parzial|full|part)\b.*| (?:presso|per (?:il|la|lo|i|le|gli|l'|varie|vari|un|una)\b|da (?:assegnare|destinare|inquadrare|assumere)|riservat|di durata|della durata|del ruolo|nell'ambito|ed eventual)\b.*|,? (?:categoria|cat\.) [a-d]\b.*|,? (?:prima|seconda|terza|i|ii|iii) (?:area|qualifica).*")
POST = re.compile(r"(?i)\bpost[oi] (?:vacanti? |disponibil[ei] |complessiv[ie] )*(?:nel profilo (?:professionale )?di |nella? \w+ (?:professionale )?di |del profilo (?:professionale )?di |in qualita' di |con (?:il )?profilo (?:professionale )?di |quale |di |per |da |come )+(.+)")
CHAIR = re.compile(r"(?i)\b(?:chiamata|copertura|reclutamento|nomina|selezione) (?:di|per) (?:un[oa']? ?|due |tre |quattro |cinque |sei |\w+ )?((?:professor[ei]|ricercator[ei]|docent[ei]|tecnolog[oi]|collaborator[ei])\b.+)")
LEAD = re.compile(r"(?i)\bincaric\w+(?: \w+| quinquennal[ei]| \(?rinnovabil[ei]\)?|,? eventualmente rinnovabil[ei],?)*? (?:di |per (?:la )?)(dir(?:ettore|igente|ezione|igenza|ettori|igenti)\b.+|struttura complessa.+|responsabil.+)")
GRANT = re.compile(r"(?i)\b(assegn[oi]) (?:di|per(?: lo svolgimento di)?(?: attivita' di)?) (?:ricerca|collaborazione)")
SMALL = set("di del della dei degli delle dello da in e ed per la il lo le gli i a al alla con su".split())
KEEP = {"ASL", "USL", "AUSL", "ASST", "ATS", "IRCCS", "INAF", "INFN", "INPS", "INAIL", "ENEA", "CNR", "ISPRA", "CREA", "ISTAT", "ESTAR", "LUM", "IULM", "SISSA", "ASP", "ARPA", "ARPAE", "ANAC", "CONSOB", "ACI", "AIFA", "ARPAL", "II", "XXIII", "INRCA", "ARES", "ARNAS", "AORN", "TO3", "TO4", "TO5", "CN1", "CN2"}


def nice(name):
    """gazette headings are in capitals: 'COMUNE DI SAN DONA' DI PIAVE' -> "Comune di San Dona' di Piave" """
    words = []
    for n, w in enumerate(re.split(r"(\s+|-|«|»|\(|\)|/|'(?=\w))", name)):
        up = w.upper().strip(".,'")
        words.append(w if up in KEEP or re.fullmatch(r"(?:[A-Z]\.)+[A-Z]?\.?,?|[A-Z]*\d+[A-Z]*", w) else w.lower() if w.lower() in SMALL and n else w.lower() if re.fullmatch(r"(?i)(?:d|l|dell|dall|all|nell|sull|un)", w) and n else w[:1] + w[1:].lower())
    return re.sub(r"«[a-z]|\bUmberto i\b", lambda m: m[0][:-1] + m[0][-1].upper(), re.sub(r"\s+", " ", "".join(words))).strip(" -,")


def town(who):
    """the town a public body's name ends with, or ''"""
    who = re.sub(r"«[^»]*»|\([^)]*\)", " ", who).strip(" -,")
    who = re.sub(r"(?i) - obcina.*| freie universit.*", "", re.sub(r"\s+", " ", who))
    if re.match(r"(?i)(?:ministero|presidenza|consiglio (?!naz)|agenzia (?:delle|del|nazionale|italiana|per)|corte|istituto nazionale (?!.*\bdi [a-z' ]+$)|regione|autorita(?!' di sistema)|banca)", who):
        return ""
    if m := re.search(r"(?i)^(?:comune|citta'|citta|roma capitale|provincia|libero consorzio comunale)(?: metropolitana)? (?:di|d'|del|della) ?(.+)$", who):
        return nice(m[1])
    if re.search(r"(?i)dell'aquila$", who):
        return "L'Aquila"
    if m := re.search(r"(?i)(?: DI | IN | - |, )(?!.*(?: di | in | - ))([a-z' -]{3,32})$", who):
        t = m[1].strip()
        if t.lower() in TWO_PART and (n := re.search(rf"(?i).*(?:di|-) (\S+(?: \S+)? (?:di|in) {t})$", who)):
            t = n[1]
        if not re.search(r"(?i)^(?:ricerc|studi|istruzion|catania\b x|cura|matematic|fisic|chimic|storia|scienz|servizi|interesse|rilievo|diritto|carattere|neuroscienz|musica|statistic|astrofisic|geofisic|previdenz|sanit|stato|bio|salute|alta|tecnolog|informatic|genetic|linguist|geoscienz|nanotec|cristallog|fotonic|metrolog)", t):
            return nice(t)
    m = re.search(r"(?i)\b(?:universita'|politecnico|azienda \w+|asl|accademia)(?: \w+)* (?:di|del) ([a-z' ]{3,24})$", who)
    return nice(m[1]) if m and not re.search(r"(?i)studi|scienz|salut", m[1]) else ""


def posts(title):
    m = re.search(r"(?i)\b(\w+)(?: ulteriori| complessivi)? post[oi]\b", title) or re.search(r"(?i)(?:chiamata|copertura) di (\w+) (?:profess|ricercat)", title)
    w = (m[1] if m else "").lower()
    if w.isdigit() or w in NUM:
        return int(w) if w.isdigit() else NUM[w]
    for t, v in TENS.items():
        stem = t[:-1]
        if w.startswith(stem):
            rest = w[len(t):] if w.startswith(t) else w[len(stem):]
            return v + NUM.get(rest.replace("tré", "tre"), 0) if not rest or rest in NUM else None
    return None


def role(title):
    """the job in the notice's own words, without the formula around it"""
    t = re.sub(r"\s+", " ", title).strip(" .")
    if m := GRANT.search(t):
        return "Assegno di ricerca" + (f", {x[1]}" if (x := re.search(r"(?i)\b((?:settore|gsd|ssd|s\.s\.d\.|area) [^,.]{4,60})", t)) else "")
    if m := re.search(r"(?i)\b(categoria (?:b|c|d|ep)\d?)(?:[ ,-]+(?:posizione economica \w+|a tempo[^,]*))*,? *-? *((?:area|settore|profilo|vari profili)\b[^,]{4,110})", t):
        if (POST.search(t) or [""])[0].lower().rstrip().find(" di categoria") > 0 and not re.search(r"(?i)post[oi] di (?!categoria)", t):
            area = "Area tecnica, tecnico-scientifica ed elaborazione dati" if "elaborazione dati" in t and m[2].lower() == "area tecnica" else m[2][:1].upper() + m[2][1:]
            return f"{area.rstrip(' .')}, categoria {m[1].split()[1].upper()}"
    m = LEAD.search(t) or CHAIR.search(t) or POST.search(t)
    if m:
        r = END.sub("", m[1]).strip(" ,.;:-")
        r = re.sub(r"(?i)^(?:un[oa]? |personale (?:nel|con) profilo (?:professionale )?di |vari[ei]? profil\w* .*)", lambda x: "" if x[0].lower().startswith(("un", "personale")) else x[0], r)
        subject = re.search(r"(?i)\b(?:gsd|ssd|s\.s\.d\.|settore (?:concorsuale|scientifico[- ]disciplinare)) [^,;]{3,90}", t)
        if subject and not re.match(r"(?i)gsd e |ssd e |settore \w+ e ", subject[0]) and re.match(r"(?i)ricercat|profess|docent", r) and subject[0][:12] not in r:
            r = f"{r}, {subject[0].rstrip(' .')}"
        if len(r) > 3:
            return r[:1].upper() + r[1:160]
    return t[:1].upper() + t[1:200]


TWO_PART = set("livenza piave savoia scodosia calabria stabia puglia sicilia romagna toscana sardegna campania lombardia lucania tronto abruzzo".split())
CAP = r"[A-ZÀ-Ý][A-ZÀ-Ýa-zà-ÿ'-]+"
PRIVATE = [(re.compile(r"(?i)(?<![\d/-])(?:tel(?:efono|\.)?|fax|cell\.?|numer[oi](?: telefonic\w+)?|recapit\w+)[\s.:n°-]*(?:\+39[ .]?)?\(?0?\d[\d ./\-()]{5,}\d"), "[phone removed]"),
           (re.compile(r"(?<![\d/.-])(?:\+39[ .]?)?0\d{1,3}[ ./-]\d{5,8}(?:[/-]\d{1,4})*(?!\d)"), "[phone removed]"),
           (re.compile(rf"\b(?:dott\.ssa|dott\.|dr\.ssa|dr\.|prof\.ssa|prof\.|sig\.ra|sig\.|avv\.|ing\.)\s+(?:{CAP}\s+){{0,2}}{CAP}"), "[name removed]"), (re.compile(rf"(?<=procedimento e' ){CAP}(?: {CAP}){{1,2}}|(?<=procedimento: ){CAP}(?: {CAP}){{1,2}}"), "[name removed]"), (re.compile(r"(?<![\d/.-])3\d\d[ ./-]?\d{6,7}(?!\d)"), "[phone removed]"),
           (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email removed]")]


def body(text):
    """the gazette's justified lines joined back into paragraphs, without personal contacts"""
    t = "\n".join(" ".join(p.split()) for p in re.split(r"\n(?=    ?\S)|\n\s*\n", text) if p.strip())
    for rx, new in PRIVATE:
        t = rx.sub(new, t)
    return t


def build():
    c, vague, out, cache, last = Counter(), Counter(), [], {}, {}
    texts = json.loads((D / "texts.json").read_text("utf-8")) if (D / "texts.json").exists() else {}
    rows = [r for f in sorted(D.glob("20*.json"), reverse=True) for r in json.loads(f.read_text("utf-8"))]
    for r in rows:
        c["read"] += 1
        t = r["title"]
        if r["kind"] not in ("CONCORSO", "MOBILITA'", "AVVISO") or r["section"].startswith("DIARI"):
            c["left out: correction, exam date, result or withdrawal"] += 1
            continue
        if NOT_WORK.search(t) or not WORK.search(t) or r["kind"] == "AVVISO" and not re.search(r"(?i)\bpost[oi]\b.*|avviament", t):
            c["left out: not a job (scholarship, course, licence, other notice)"] += 1
            continue
        same = r["employer"], plain(t)
        if same in last and abs((datetime.date.fromisoformat(last[same]) - datetime.date.fromisoformat(r["date"])).days) <= 60 and len(t) > 60:
            c["repeats merged"] += 1
            continue
        last[same] = r["date"]
        job, who = role(t), nice(r["employer"])
        en = english(job)
        if en == job:  # the short form says too little: try the whole notice title
            en = english(t)
        if en not in cache:
            cache[en] = write_up(en)
        d, sk, how = cache[en]
        if "general" in how:
            vague[job[:70]] += 1
        full = body(texts.get(r["code"], ""))
        ai = len(full) < 200
        age = (datetime.date.fromisoformat(TODAY) - datetime.date.fromisoformat(r["date"])).days
        state = "open" if r["deadline"] >= TODAY else "closed" if r["deadline"] or age > 45 else "not rechecked"
        n = posts(t)
        facts = f"Notice: {t.rstrip('.')}." + (f" Posts: {n}." if n else "") + f" Section: {r['section'].capitalize()}. Source: Gazzetta Ufficiale, 4th special series no. {r['issue']} of {r['date']}, notice {r['code']}; free electronic text, not the authentic one."
        c[state] += 1
        c["full notice text" if not ai else "AI-written description"] += 1
        kind = "real ad" if not ai else "real job title, AI-written description" if state != "closed" else "real job title, no longer listed (closed), AI-written description"
        out.append(scrub(dict(data_type=kind + (", no longer listed (closed)" if state == "closed" and not ai else ""), company=who, job_title=job, description=(NOTE + d if ai else full) + "\n" + facts, skills=re.sub(r";\s*", "; ", sk), skills_source=how,
                              location=", ".join(x for x in (town(r["employer"]), "Italy") if x), employment_type="permanent" if re.search(r"(?i)indeterminato", t) else "fixed term" if re.search(r"(?i)tempo (?:pieno e )?determinato", t) else "", pay_in_list="", posted_at=r["date"],
                              may_be_closed={"open": f"open; apply by {r['deadline']}", "closed": f"closed; applications ended {r['deadline']}" if r["deadline"] else f"closed; published {r['date']}, no closing date given", "not rechecked": f"published {r['date']}, no closing date given"}[state],
                              job_url=f"https://www.gazzettaufficiale.it/atto/concorsi/caricaDettaglioAtto/originario?atto.dataPubblicazioneGazzetta={r['date']}&atto.codiceRedazionale={r['code']}", source="gazzetta_ufficiale_concorsi")))
    out.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with (ROOT / "reports/italy_jobs/italy_public_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(out)
    print(len(out), "jobs", len({key(r["company"]) for r in out}), "employers", dict(c))
    return out, vague


if __name__ == "__main__":
    build()
