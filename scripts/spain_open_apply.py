"""Real Spanish jobs from employers' own boards -> reports/spain_jobs/spain_real_ads.csv

Usage: spain_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
"""
import csv
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import pyarrow.parquet as pq
from canada_open_apply import tidy
from spanish_titles import english
from uk_open_apply import COLS, main
from user_list_companies import ROOT

# towns whose name alone means Spain; the others (Valencia, Toledo, Cordoba, Granada, Leon, Merida, Santiago ...) also exist in the Americas and need the country or region
CITIES = ("barcelona|sevilla|seville|zaragoza|saragossa|m[aá]laga|bilbao|alicante|alacant|valladolid|vigo|gij[oó]n|a coru[nñ]a|la coru[nñ]a|coru[nñ]a|vitoria-gasteiz|vitoria gasteiz|badalona|terrassa|sabadell|m[oó]stoles|alcal[aá] de henares|pamplona|iru[nñ]a|fuenlabrada|legan[eé]s|getafe|burgos|albacete|santander|castell[oó]n(?: de la plana)?|alcorc[oó]n|"
          "logro[nñ]o|badajoz|salamanca|huelva|ll[eé]ida|l[eé]rida|tarragona|girona|gerona|matar[oó]|marbella|alcobendas|san sebasti[aá]n de los reyes|san sebasti[aá]n|donostia(?:[- ]san sebasti[aá]n)?|pozuelo(?: de alarc[oó]n)?|las rozas(?: de madrid)?|majadahonda|torrej[oó]n de ardoz|cornell[aà](?: de llobregat)?|sant cugat(?: del vall[eèé]s)?|esplugues(?: de llobregat)?|el prat(?: de llobregat)?|l'hospitalet(?: de llobregat)?|viladecans|martorell|rub[ií]|"
          "reus|jerez de la frontera|algeciras|c[aá]diz|almer[ií]a|ja[eé]n|ourense|pontevedra|lugo|oviedo|avil[eé]s|cuenca, es|ciudad real|c[aá]ceres|palma(?: de mallorca)?|mallorca|ibiza|eivissa|menorca|tenerife|santa cruz de tenerife|las palmas(?: de gran canaria)?|gran canaria|fuerteventura|lanzarote|benidorm|elche|torrevieja|zamudio|derio|barakaldo|tres cantos|coslada|san fernando de henares|boadilla del monte|teruel|huesca|segovia|soria|[aá]vila|zamora|palencia|paterna|sagunto|manresa|granollers|figueres")
LAND = r"\bcatalu[nñ]?(?:nya|[nñ]a|nia)\b|\bcatalonia\b|\bandaluc[ií]a\b|\bandalusia\b|comunidad (?:de madrid|valenciana)|community of madrid|\beuskadi\b|\bpa[ií]s vasco\b|\bbasque country\b|\bgalicia\b|\bcastilla\b|\bextremadura\b|\bcantabria\b|\basturias\b|\bislas (?:canarias|baleares)\b|\billes balears\b|\bcanary islands\b|\bbalearic\b|\bcanarias\b|\bnavarra\b|\barag[oó]n\b|\bbizkaia\b|\bgipuzkoa\b"
AMERICAN_TOO = "madrid|valencia|c[oó]rdoba|granada|murcia|toledo|le[oó]n|m[eé]rida|guadalajara|cartagena|santiago(?: de compostela)?|vitoria"
SURE = re.compile(r"(?i)\bspain\b|\bespa[nñ]a\b|\bspanien\b|\bespagne\b|\bspagna\b|(?-i:\bESP\b|^ES ?[-:])")
SPAIN = re.compile(rf"(?i){SURE.pattern[4:]}|^\W*(?:{CITIES}|madrid)\b|\b(?:{CITIES}|{AMERICAN_TOO}), ?(?:es|{LAND})\b|{LAND}|^\W*(?:{AMERICAN_TOO})\W*(?:office|hq|hybrid|remote)?\W*$|(?-i:^ES\b(?! )|^ES[ -]+(?:-|[A-Z][a-z])|, ?ES$)")
ABROAD = re.compile(r"(?i)port of spain|new spain|m[eé]xico|\bmex\b|colombia|argentina|venezuela|\bchile\b|\bperu\b|per[uú]\b|ecuador|bolivia|guatemala|honduras|nicaragua|costa rica|panam[aá]|dominican|puerto rico|philippines|filipinas|el salvador|paraguay|uruguay|\bcuba\b|brazil|brasil|\bitaly\b|portugal|france|united states|\busa\b|(?-i:\bUS\b)|canada|australia|united kingdom|\buk\b|\bindia\b|"
                    r"alabama|arizona|california|colorado|florida|georgia|illinois|indiana|iowa|kansas|kentucky|maine|michigan|minnesota|missouri|new mexico|new york|new jersey|ohio|oregon|pennsylvania|tennessee|texas|wisconsin|vizcaya, ph|(?-i:,\s*(?:A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKNR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY]|ON|QC|BC|AB|NSW|VIC|QLD|MX|CL|AR|PE|PR)\b)")


# "Toledo", "Guadalajara" or "Leon" alone is Spanish only on the boards of employers that work there (checked against their ads)
ALONE = re.compile(r"(?i)^\W*(?:c[oó]rdoba|toledo|le[oó]n|m[eé]rida|guadalajara|cartagena|santiago|vitoria)\W*(?:office|hq|hybrid|remote)?\W*$")
SPANISH = set("acciona ceu ferrovial tsmg gamrentals telpark michelinhr kapsch".split())
FOREIGN = set("promedica accelschools plantemoran kohls ghr calibercollision usasurveyjob rehire svha cba 7eleven fahorro jabil distro halter".split())  # towns of the same name in the Americas and Australia


def elsewhere(r):
    board = str(r["source_slug"]).split("/")[0]
    if any(x and SURE.search(x) for x in r["locations"] or []):
        return False
    return board in FOREIGN or board not in SPANISH and all(ALONE.search(x) for x in r["locations"] or [] if x and in_spain(x))


@lru_cache(None)
def in_spain(p):
    if not SPAIN.search(p) or re.search(r"(?i)port of spain|new spain", p):
        return False
    return bool(SURE.search(p)) or not ABROAD.search(p)


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and SPAIN.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if in_spain(y.strip())))


SAME = {"seville": "sevilla", "saragossa": "zaragoza", "alacant": "alicante", "gerona": "girona", "lerida": "lleida", "donostia": "sebastian"}


def norm(ps):
    """one short form of the places: 'Madrid, Community of Madrid, Spain' and 'Madrid' match"""
    out = set()
    for p in ps:
        p = re.sub(LAND, " ", p.lower()).translate(str.maketrans("áéíóúàèòüñç", "aeiouaeounc"))
        out.add(" ".join(sorted({SAME.get(w, w) for w in re.sub(r"\b(?:spain|espana|esp?|remote|remoto|hybrid|hibrido|office|oficina|hq|greater|area|region|metropolitan|city|provincia|province|comunidad|de|del|la|el|of)\b|[^a-z ]", " ", p).split()})))
    return tuple(sorted(out))


def extract(f):
    """Spanish rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".spain.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if any(y and SPAIN.search(y) for y in x or [])]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    out = [r for r in out if not elsewhere(r)]
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def read(f):
    return [(r["id"], r["title"], places(r["locations"]), r["locations"], len(r["description_html"] or "") > 80, f.stem[:10], r["source_slug"]) for r in json.loads(f.with_suffix(".spain.json").read_text("utf-8"))]


def count(folder):
    files, last, text, where, out, titles, slug = sorted(Path(folder).glob("*.parquet")), {}, set(), Counter(), Counter(), Counter(), {}
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(extract, files))
        for rows in pool.map(read, files):
            for i, t, ps, locs, has, d, s in rows:
                if not ps:
                    out.update(locs)
                    continue
                if i not in last:
                    where.update(ps)
                    titles[t.lower()] += 1
                    for p in ps:
                        if not SURE.search(p):
                            slug.setdefault(p, Counter())[s.split("/")[0]] += 1
                last[i] = d
                if has:
                    text.add(i)
    new = {i for i, d in last.items() if d >= "2026-12-23"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print("not sure:", [(p, n, slug[p].most_common(4)) for p, n in where.most_common() if p in slug][:170])
    print("left out:", out.most_common(60))
    Path(folder, "spain_titles.json").write_text(json.dumps(titles.most_common(), ensure_ascii=False), "utf-8")


RECRUITER = re.compile(r"(?i)^(?:next job abroad|mercier consultancy group|recruitment by ierotheos)$")


def drop_moves():
    """agencies that list jobs in Greece, Bulgaria ... under Spanish towns to find people who will move there"""
    csv.field_size_limit(10**9)
    f = ROOT / "reports/spain_jobs/spain_real_ads.csv"
    with f.open(encoding="utf-8-sig", newline="") as src:
        every = list(csv.DictReader(src))
    rows = [r for r in every if not RECRUITER.search(r["company"]) or "AI-written" not in r["data_type"] and re.search(r"(?i)\b(?:in|to|based in|location\W+)\s*(?:barcelona|madrid|m[aá]laga|valencia|sevilla|spain)\b", r["job_title"] + " " + r["description"])]
    with f.open("w", encoding="utf-8-sig", newline="") as dst:
        w = csv.DictWriter(dst, COLS)
        w.writeheader()
        w.writerows(rows)
    print("jobs in another country, listed under Spain:", len(every) - len(rows), "|", len(rows), "left")


if __name__ == "__main__":
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    held = "india usa uk canada australia germany uae saudi qatar kuwait bahrain oman singapore malaysia indonesia philippines thailand vietnam japan korea china hongkong macau taiwan france pakistan italy newzealand southafrica westindies bangladesh russia sports".split()
    main(sys.argv[1], "spain", extract, places, norm, None, in_spain, held, titles=True, english=english)
    tidy("spain", in_spain, norm)
    drop_moves()
