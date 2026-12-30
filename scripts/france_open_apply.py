"""Real French jobs from employers' own boards -> reports/france_jobs/france_real_ads.csv

Usage: france_open_apply.py FOLDER [count]   (Open-Apply snapshots, see uk_open_apply.py; "count" only reads and counts)
Overseas departments (Reunion, Guadeloupe, Martinique, French Guiana, Mayotte) are part of France and are included.
"""
import csv
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from canada_open_apply import tidy
from french_titles import english
from india_open_apply import squash
from uk_open_apply import COLS, SISTERS, main
from user_list_companies import ROOT

CITIES = ("paris|lyon|marseille|toulouse|nantes|bordeaux|lille|strasbourg|rennes|montpellier|grenoble|nice|rouen|reims|dijon|angers|le mans|clermont[- ]ferrand|aix[- ]en[- ]provence|sophia[- ]antipolis|valbonne|toulon|saint[- ][ée]tienne|villeurbanne|metz|nancy|mulhouse|caen|orl[ée]ans|tours|limoges|amiens|besan[çc]on|annecy|chamb[ée]ry|brest|le havre|perpignan|"
          "la d[ée]fense|puteaux|courbevoie|nanterre|boulogne[- ]billancourt|levallois(?:[- ]perret)?|issy[- ]les[- ]moulineaux|neuilly[- ]sur[- ]seine|rueil[- ]malmaison|saint[- ]denis|montreuil|massy|palaiseau|gif[- ]sur[- ]yvette|v[ée]lizy(?:[- ]villacoublay)?|guyancourt|versailles|cr[ée]teil|clichy|suresnes|roissy(?:[- ]en[- ]france)?|cergy|[ée]vry|poitiers|valence|avignon|n[iî]mes|pau|bayonne|la rochelle|colmar|troyes|dunkerque|lorient|quimper|vannes")
LAND = r"[iî]le[- ]de[- ]france|auvergne|rh[ôo]ne[- ]alpes|nouvelle[- ]aquitaine|\boccitanie|hauts[- ]de[- ]france|provence[- ]alpes|\bpaca\b|grand[- ]est\b|\bbretagne\b|\bnormandie\b|pays de la loire|bourgogne[- ]franche|centre[- ]val de loire|hauts[- ]de[- ]seine|haute[- ]garonne|bouches[- ]du[- ]rh[ôo]ne|loire[- ]atlantique|\bguadeloupe\b|\bmartinique\b|la r[ée]union\b|\bmayotte\b|french guiana|guyane fran"
SURE = re.compile(r"(?i)\bfrance\b(?!,? ?(?:rd|road|st|street|ave)\b)|\bfrankreich\b|\bfrancia\b|(?-i:\bFRA\b(?!\w*[ -]?(?:Frankfurt|DE\b)))")
FRANCE = re.compile(rf"(?i){SURE.pattern[4:]}|^\W*(?:{CITIES})\b|\b(?:{CITIES}), ?(?:fr|{LAND})\b|{LAND}|(?-i:^FR\b|, ?FR$|\bFR-)")
ABROAD = re.compile(r"(?i)massachusetts|orleans[- ]ma\b|orleans parish|orleans store|innes rd|lyon county|paca street|, ?qc\b|crossing way|united states|\busa\b|(?-i:\bUS\b)|canada|qu[ée]bec|ontario|australia|united kingdom|\buk\b|belgium|switzerland|germany|\bfrankfurt|luxembourg|brazil|mexico|indonesia|philippines|india\b|china|japan|haiti|"
                    r"texas|tennessee|kentucky|illinois|idaho|maine|michigan|missouri|arkansas|virginia|new york|new jersey|ohio|wisconsin|louisiana|mississippi|pennsylvania|florida|"
                    r"(?-i:,\s*(?:A[KLRZ]|C[AOT]|DC|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKNR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY]|ON|QC|BC|AB)\b)")


def in_france(p):
    return bool(FRANCE.search(p)) and (bool(SURE.search(p)) or not ABROAD.search(p))


def places(locs):
    return list(dict.fromkeys(y.strip() for x in locs or [] if x and FRANCE.search(x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+|\s+ou\s+", x) if in_france(y.strip())))


def norm(ps):
    """one short form of the places: 'Paris, Île-de-France, France' and 'Paris' match"""
    out = set()
    for p in ps:
        p = re.sub(LAND, " ", p.lower()).translate(str.maketrans("éèêëàâîïôöùûüç", "eeeeaaiioouuuc"))
        out.add(" ".join(sorted(set(re.sub(r"\b(?:france|fra?|remote|hybrid|teletravail|office|bureau|hq|siege|greater|area|region|metropolitan|cedex|cote d azur)\b|[^a-z ]", " ", p).split()))))
    return tuple(sorted(out))


def extract(f):
    """French rows of one file, kept beside it so that a second run is quick"""
    done = f.with_suffix(".france.json")
    if done.exists():
        return
    pf, out = pq.ParquetFile(f), []
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        keep = [i for i, x in enumerate(pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()) if any(y and FRANCE.search(y) for y in x or [])]
        if keep:
            out += pf.read_row_group(g, columns=cols).take(keep).to_pylist()
    done.write_text(json.dumps(out, ensure_ascii=False, default=str), "utf-8")


def sisters():
    """one events firm puts the same ads on several boards: kept once"""
    f, seen, rows = ROOT / "reports/france_jobs/france_real_ads.csv", set(), []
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
    return [(r["id"], r["title"], places(r["locations"]), r["locations"], len(r["description_html"] or "") > 80, f.stem[:10]) for r in json.loads(f.with_suffix(".france.json").read_text("utf-8"))]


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
                    titles[t] += 1
                last[i] = d
                if has:
                    text.add(i)
    new = {i for i, d in last.items() if d >= "2026-12-22"}
    print(len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
    print("not sure:", Counter({p: n for p, n in where.items() if not SURE.search(p)}).most_common(170))
    print("left out:", out.most_common(60))
    print("titles:", titles.most_common(60))


if __name__ == "__main__":
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    held = "india usa uk canada australia germany uae saudi qatar kuwait bahrain oman singapore malaysia indonesia philippines thailand vietnam japan korea china hongkong macau taiwan".split()
    main(sys.argv[1], "france", extract, places, norm, None, in_france, held, titles=True, english=english)
    tidy("france", in_france, norm)
    sisters()
