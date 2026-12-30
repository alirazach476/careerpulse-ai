"""Real German jobs from employers' own boards -> reports/germany_jobs/germany_real_ads.csv

Usage: germany_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
"""
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from canada_open_apply import tidy
from german_titles import english
from uk_open_apply import main

CITIES = ("berlin|m[üu]nchen|muenchen|munich|hamburg|frankfurt|k[öo]ln|koeln|cologne|stuttgart|d[üu]sseldorf|duesseldorf|leipzig|dresden|hannover|n[üu]rnberg|nuernberg|nuremberg|bremen|karlsruhe|mannheim|heidelberg|dortmund|bonn|augsburg|"
          "wiesbaden|m[üu]nster|bielefeld|aachen|regensburg|potsdam|ingolstadt|darmstadt|walldorf|wolfsburg|freiburg|erlangen|braunschweig|magdeburg|duisburg|bochum|wuppertal|ulm|erfurt|jena|rostock|kassel|leverkusen")
LAND = r"bavaria|bayern|baden[- ]w[üu]rttemberg|nordrhein|north rhine|\bhessen?\b|niedersachsen|lower saxony|\bsachsen|\bsaxony|brandenburg|rheinland|rhineland|schleswig|th[üu]ringen|thuringia|\bsaarland"
SURE = re.compile(r"(?i)\bgermany\b|\bdeutschland\b|(?-i:\bDEU\b|\bGER\b)|\ballemagne\b|\balemania\b")
GERMANY = re.compile(rf"(?i){SURE.pattern[4:]}|\b(?:{CITIES})\b|{LAND}|(?-i:^DE\b)|^essen$")
ABROAD = re.compile(r"(?i)united states|\busa\b|(?-i:\bUS\b)|canada|australia|south africa|switzerland|austria|netherlands|united kingdom|\buk\b|delaware|newark|wilmington|dover|new castle|milford|lewes|rehoboth|middletown|georgetown|seaford|smyrna|hockessin|"
                    r"\bnew (?:ulm|berlin|bremen|hamburg|munich|germany)|thedacare|de victoria|^de\W+(?:remote|work|virtual|field|location|medical|laurel|bear|bridgeville|ocean view|millsboro|bethany|milton|claymont|selbyville|newport|camden|greenville)\b|^de$|(?-i:\b(?:WI|OH|CT|NY|NJ|PA|MD|GA|TX|NH|MA|IL|KY|AR|VA|NC|MI|MN|ON|WV)\b)|namibia|argentina|brazil|connecticut|new hampshire|new york|new jersey|maryland|arkansas|wisconsin|ohio|pennsylvania|georgia|indiana|\bberlin (?:rd|road|turnpike|st|ave)|"
                    r"(?-i:, (?:A[KLRZ]|C[AOT]|DC|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKNR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY]|VIC|NSW)\b)")


def in_germany(p):
    return bool(GERMANY.search(p)) and (bool(SURE.search(p)) or not ABROAD.search(p))


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and GERMANY.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+|\s+oder\s+", x) if in_germany(y.strip())))


SAME = {"munich": "munchen", "muenchen": "munchen", "cologne": "koln", "koeln": "koln", "duesseldorf": "dusseldorf", "nuremberg": "nurnberg", "nuernberg": "nurnberg", "hanover": "hannover"}


def norm(ps):
    """one short form of the places: 'Munich, Bavaria, Germany' and 'München' match"""
    out = set()
    for p in ps:
        p = re.sub(LAND, " ", p.lower()).translate(str.maketrans("äöü", "aou"))
        words = {SAME.get(w, w) for w in re.sub(r"\b(?:germany|deutschland|deu?|ger|remote|hybrid|office|hq|greater|area|region|wurttemberg|westphalia|westfalen|pfalz|palatinate|holstein|am|main)\b|[^a-zß ]", " ", p).split()}
        out.add(" ".join(sorted(words)))
    return tuple(sorted(out))


def extract(f):
    """German rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".germany.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if places(x)]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def count(folder):
    files, last, text, where = sorted(Path(folder).glob("*.parquet")), {}, set(), Counter()
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(extract, files))
    for f in files:
        for r in json.loads(f.with_suffix(".germany.json").read_text("utf-8")):
            if r["id"] not in last:
                where.update(places(r["locations"]))
            last[r["id"]] = f.stem[:10]
            if len(r["description_html"] or "") > 80:
                text.add(r["id"])
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    odd = Counter({p: n for p, n in where.items() if not SURE.search(p)})
    print(odd.most_common(150))


if __name__ == "__main__":
    if sys.argv[1] == "tidy":
        sys.exit(tidy("germany", in_germany, norm))
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    main(sys.argv[1], "germany", extract, places, norm, None, in_germany, ("india", "usa", "uk", "canada", "australia"), titles="titles" in sys.argv, english=english)
    tidy("germany", in_germany, norm)
