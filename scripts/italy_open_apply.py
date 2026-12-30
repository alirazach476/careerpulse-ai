"""Real Italian jobs from employers' own boards -> reports/italy_jobs/italy_real_ads.csv

Usage: italy_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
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
from india_open_apply import squash
from italian_titles import english
from uk_open_apply import COLS, SISTERS, main
from user_list_companies import ROOT

CITIES = ("milano?|roma|rome|torino|turin|napoli|naples|bologna|firenze|florence|genova|genoa|venezia|venice|verona|padova|padua|bari|palermo|catania|trieste|brescia|bergamo|modena|parma|reggio (?:nell'? ?)?emilia|reggio calabria|perugia|ancona|cagliari|sassari|trento|bolzano|bozen|udine|vicenza|treviso|"
          "monza|como|varese|pavia|cremona|mantova|novara|alessandria|asti|cuneo|la spezia|livorno|pisa|lucca|siena|arezzo|prato|pistoia|grosseto|rimini|ravenna|ferrara|forl[iì]|cesena|piacenza|pesaro|terni|latina|frosinone|viterbo|pescara|l'aquila|chieti|teramo|campobasso|foggia|taranto|lecce|brindisi|barletta|potenza|matera|"
          "cosenza|catanzaro|crotone|messina|siracusa|ragusa|agrigento|trapani|caserta|salerno|avellino|benevento|pordenone|gorizia|rovigo|belluno|lecco|lodi|sondrio|biella|vercelli|segrate|assago|agrate(?: brianza)?|sesto san giovanni|san donato milanese|rozzano|cinisello balsamo|pomezia|fiumicino|vimercate|cernusco|malpensa|maranello|imola")
LAND = r"\blombard(?:ia|y)\b|\bpiemonte\b|\bpiedmont, it|\bveneto\b|emilia[- ]romagna|\btoscana\b|\btuscany\b|\blazio\b|\bcampania\b|\bpuglia\b|\bsicilia\b|\bsicily\b|\bsardegna\b|\bsardinia\b|\bliguria\b|\bumbria\b|\bmarche\b|\babruzzo\b|\bcalabria\b|\bbasilicata\b|\bmolise\b|friuli|trentino|alto adige|valle d'aosta"
SURE = re.compile(r"(?i)\bitaly\b|\bitalia\b|\bitalien\b|\bitalie\b|(?-i:\bITA\b)")
ITALY = re.compile(rf"(?i){SURE.pattern[4:]}|^\W*(?:{CITIES})\b|\b(?:{CITIES}), ?(?:it|{LAND})\b|{LAND}|(?-i:^IT\b(?! )|^IT[ -]+(?:-|[A-Z][a-z])|, ?IT$)")
# employers whose "Naples", "Florence", "Rome", "Parma" ... is the American town (checked one by one against their ads)
US_BOARDS = set("""kohls ghr benchmark labcorp calibercollision accelschools pansophiclearning michaels flagstar cox flcancer datavant2 merceradvisors that1detailer turfmasters sunrise associatedbank carilionclinic baldwin
bestbuycanada georgia gapinc homedepot imh ccf jm lplfinancial novoco ourhrconnect oregon puma reddyice scgov shelterinsurance wth yai agiliti aspendental att masseyservices massgeneralbrigham rsm totalwine whitecap musc uhaul
omya idt access kindo sunbeltrentals greif tranetechnologies tmobile eisneramper pnc southstatebank ferrovial towerloan truist barrys-careers corepoweryoga usasurveyjob kimberlyclark unitingcareqld dollartree""".split())
ABROAD = re.compile(r"(?i)nueva italia|tx-italy|south carolina|queensland|bengaluru|\bmarche central|, nj$|naples (?:grande|bay|- pelican)|florence - west|\b(?:florence|naples|rome|milan|venice|verona|lodi|parma)[ ,-]+(?:sc|ky|al|ma|fl|ny|oh|wi|ga|ca|mi|nj)\b|united states|\busa\b|(?-i:\bUS\b)|canada|australia|united kingdom|\buk\b|\bindia\b|romania|poland|spain|brazil|argentina|mexico|philippines|indonesia|"
                    r"alabama|arizona|california|florida|georgia|illinois|indiana|iowa|kansas|kentucky|maine|michigan|minnesota|missouri|new york|new jersey|ohio|oregon|pennsylvania|tennessee|texas|wisconsin|"
                    r"\bit (?:park|department|services?|support|office|hub|corridor)\b|(?-i:,\s*(?:A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKNR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY]|ON|QC|BC|AB|NSW|VIC|QLD)\b)")


@lru_cache(None)
def maybe(p):
    return bool(ITALY.search(p))


@lru_cache(None)
def in_italy(p):
    return bool(ITALY.search(p)) and (bool(SURE.search(p)) and not re.search(r"(?i)nueva italia|tx-italy|italy,? (?:tx|texas|ny)", p) or not ABROAD.search(p))


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and maybe(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+|\s+oppure\s+", x) if in_italy(y.strip())))


SAME = {"milan": "milano", "rome": "roma", "turin": "torino", "naples": "napoli", "florence": "firenze", "genoa": "genova", "venice": "venezia", "padua": "padova", "bozen": "bolzano"}


def norm(ps):
    """one short form of the places: 'Milan, Lombardy, Italy' and 'Milano' match"""
    out = set()
    for p in ps:
        p = re.sub(LAND, " ", p.lower()).translate(str.maketrans("àèéìòù", "aeeiou"))
        out.add(" ".join(sorted({SAME.get(w, w) for w in re.sub(r"\b(?:italy|italia|ita?|remote|remoto|hybrid|office|ufficio|sede|hq|greater|area|region|metropolitan|citta|city|provincia|province|di|of|mi|rm|to)\b|[^a-z ]", " ", p).split()})))
    return tuple(sorted(out))


def american(r):
    return str(r["source_slug"]).split("/")[0] in US_BOARDS and not any(x and SURE.search(x) for x in r["locations"] or [])


def extract(f):
    """Italian rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".italy.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if any(y and maybe(y) for y in x or [])]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    out = [r for r in out if not american(r)]
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")



def sisters():
    """one events firm puts the same ads on several boards: kept once"""
    f, seen, rows = ROOT / "reports/italy_jobs/italy_real_ads.csv", set(), []
    with f.open(encoding="utf-8-sig") as src:
        every = list(csv.DictReader(src))
    for r in every:
        if squash(r["company"]) in SISTERS:
            t = squash(re.sub(r"(?i)\bat\b|private.equity.insights|united.media|cfo.insights|retail.insights", " ", r["job_title"]))
            if t in seen:
                continue
            seen.add(t)
        rows.append(r)
    with f.open("w", newline="", encoding="utf-8-sig") as out:
        w = csv.DictWriter(out, COLS)
        w.writeheader()
        w.writerows(rows)
    print("same ad on sister boards removed:", len(every) - len(rows))


def read(f):
    return [(r["id"], r["title"], places(r["locations"]), r["locations"], len(r["description_html"] or "") > 80, f.stem[:10]) for r in json.loads(f.with_suffix(".italy.json").read_text("utf-8"))]


def count(folder):
    files, last, text, where, out, titles = sorted(Path(folder).glob("*.parquet")), {}, set(), Counter(), Counter(), Counter()
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(extract, files))
        for rows in pool.map(read, files):
            for i, t, ps, locs, has, d in rows:
                if not ps:
                    out.update(locs)
                    continue
                if i not in last:
                    where.update(ps)
                    titles.update(set(re.findall(r"[a-zà-ú]{4,}", t.lower())))
                last[i] = d
                if has:
                    text.add(i)
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print("not sure:", Counter({p: n for p, n in where.items() if not SURE.search(p)}).most_common(260))
    print("left out:", out.most_common(50))
    print("words:", " ".join(f"{k}{n}" for k, n in titles.most_common(420)))


if __name__ == "__main__":
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    held = "india usa uk canada australia germany uae saudi qatar kuwait bahrain oman singapore malaysia indonesia philippines thailand vietnam japan korea china hongkong macau taiwan france pakistan".split()
    main(sys.argv[1], "italy", extract, places, norm, None, in_italy, held, titles=True, english=english)
    tidy("italy", in_italy, norm)
    sisters()
