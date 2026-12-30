"""Real jobs in New Zealand, South Africa, the West Indies, Bangladesh and Russia from employers' own boards -> reports/<tag>_jobs/<tag>_real_ads.csv

Usage: five_open_apply.py FOLDER count | FOLDER TAG ...      FOLDER holds the Open-Apply snapshots (see uk_open_apply.py); "count" only reads and counts.
West Indies = the Caribbean islands and the mainland members of the Caribbean Community (Guyana, Suriname, Belize), with Bermuda.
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
from uk_open_apply import main
from user_list_companies import ROOT

csv.field_size_limit(10**9)

HELD = "india usa uk canada australia germany uae saudi qatar kuwait bahrain oman singapore malaysia indonesia philippines thailand vietnam japan korea china hongkong macau taiwan france pakistan italy".split()
STATES = r"(?-i:,?\s*\b(?:A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY]|ON|QC|BC|AB|MB|NSW|VIC|QLD|TAS|SA|WA)\b)"
# sure: the country is named; town: a town whose name is used there, trusted unless the text names another country
SURE = {
    "newzealand": r"new zealand|aotearoa|(?-i:\bNZL?\b)",
    "southafrica": r"south africa(?!n)|(?-i:\bZAF?\b|\bRSA\b(?! tower))|western cape|eastern cape|northern cape\b|kwazulu|gauteng",
    "westindies": r"west indies|jamaica(?=\s*$| - |,? w\.?i|[ ,-]+(?:kingston|montego|remote))|(?:kingston|montego bay|portmore|mandeville|ocho rios|negril|spanish town|st\.? (?:ann|andrew|catherine|james))[ ,-]+jamaica|(?-i:\bJAM\b)|trinidad (?:and|&) tobago|trinidad(?=\s*$|[ ,-]+(?:port|w))|\btobago\b|port[- ]of[- ]spain|\bbarbados\b|(?-i:\bBRB\b)|\bbahamas\b|\bnassau, (?:bahamas|new providence)|\bguyana\b|\bhaiti\b|port-au-prince|dominican republic|rep[uú]blica dominicana|santo domingo|punta cana|"
                  r"(?:st\.?|saint)[ _]*lucia(?![a-z]| (?:campus|county))|\bgrenada(?=\s*$|,? (?:w\.?i|st\.? george))|antigua (?:and|&) barbuda|antigua_|\bantigua(?=\s*$)|(?:st\.?|saint)[ _]*kitts|\bnevis\b(?! st)|(?:st\.?|saint)[ _]*vincent[ _](?:and|&)|cayman|turks (?:and|&) caicos|providenciales|\baruba\b|cura[cç]ao|(?:sint|st\.?|saint) maarten|collectivit[eé] de saint-martin|saint martin \(french|\bbermuda\b(?! run| dunes| hundred)|british virgin islands|u\.?s\.? virgin islands|\btortola\b|\banguilla\b|commonwealth of dominica|\bdominica\b|"
                  r"^\W*(?:la )?havana\W*$|\bhavana, cuba|\bcuba\b(?=\s*$| - |, h)|puerto rico|martinique|guadeloupe|\bsuriname\b|paramaribo|\bbelize\b|\bcaribbean\b",
    "bangladesh": r"bangladesh|(?-i:\bBGD\b)|\bdhaka\b|chittagong|chattogram|\bsylhet\b|cox'?s baza+r",
    "russia": r"\brussia\b|russian federation|(?-i:\bRUS\b)",
}
TOWN = {
    "newzealand": r"\bauckland\b|\btauranga\b|invercargill|\brotorua\b|whangarei|\bmanukau\b|\bmangere\b|palmerston north|(?:lower|upper) hutt|\btaup[oō]\b|\btimaru\b|new plymouth|\bwaikato\b|hawke'?s bay|whanganui|\bblenheim, marl|^christchurch(?:, c\w+)?$|^wellington(?: office)?$|^queenstown, (?:nz|otago)",
    "southafrica": r"johannesburg|cape town|\bdurban\b|\bpretoria\b|\bsandton\b|\bcenturion\b|\bmidrand\b|stellenbosch|bloemfontein|gqeberha|port elizabeth|kempton park|\brandburg\b|\bbryanston\b|umhlanga|polokwane|nelspruit|mbombela|pietermaritzburg|rustenburg|\bboksburg\b|\bgermiston\b|\bbenoni\b|roodepoort|\bsoweto\b|\bbellville\b|\bsecunda\b|emalahleni|\brosebank, j|netcare ",
    "westindies": r"(?!)",
    "bangladesh": r"\bkhulna\b|\brajshahi\b|\bgazipur\b|narayanganj",
    "russia": r"^\W*moscow(?: \(city\).*| office| city)?\W*$|saint petersburg, russia|^(?:st\.?|saint)[ -]petersburg \(city\) \(sandoz\)|novosibirsk|yekaterinburg|ekaterinburg|nizhn[iy]y? novgorod|\bkazan\b|krasnodar|rostov-on-don|\bsamara\b|\bskolkovo\b",
}
ABROAD = re.compile(rf"(?i)united states|\busa\b|united kingdom|\bengland\b|\bcanada\b|australia|\bindia\b|philippines|\bireland\b|{STATES}|florida|massachusetts|new york|idaho|pennsylvania|mississippi|colorado|guatemala|jacksonville|zimbabwe|namibia|botswana|\bchile\b|ontario|dorset")
NOT_THERE = {  # the name is only part of another place's name
    "newzealand": r"new zealand (?:ave|st)\b|bishop auckland|auckland, (?:uk|england)", "southafrica": r"^\W*(?:rsa|za)\W*$|rsa\b.*(?:denver|colorado|alabama|birmingham|montgomery)|pacesetter|rsa tower|centurion r\d+ labor|katy, bellville", "westindies": r"jamaica (?:plain|ave|estates|hospital)|jamaica, (?:ny|new york|queens)|cuba (?:mills|city)|grenada, m|antigua guatemala|antigua, guatemala|st lucia campus|scoresby|bermuda (?:run|dunes)|, (?:qld|nsw)|nassau (?:county|bay)|caribbean (?:way|blvd|drive)",
    "bangladesh": r"(?!)", "russia": r"russian hill|mexico|russia, (?:oh|ohio|ny)|excluding russia|\b(?:not|except|outside)\b.*russia",
}
C = re.IGNORECASE
SURE, TOWN, NOT_THERE = ({k: re.compile(v, C) for k, v in d.items()} for d in (SURE, TOWN, NOT_THERE))
WORDS = re.compile(r"(?i)new zealand|south africa|dominican republic|trinidad (?:and|&) tobago|puerto rico|russian federation|\b(?:nzl?|zaf?|rsa|bgd?|bangladesh|russia|rus|jamaica|barbados|bahamas|remote|hybrid|office|hq|city|area|region|province|division|greater|western cape|gauteng|kwazulu[- ]natal|canterbury)\b|[^a-z ]")


@lru_cache(None)
def is_in(tag, p):
    if NOT_THERE[tag].search(p):
        return False
    if SURE[tag].search(p):
        return True
    return bool(TOWN[tag].search(p)) and not ABROAD.search(re.sub(r", ?SA$", "", p) if tag == "southafrica" else p)


NAME = dict(newzealand="New Zealand", southafrica="South Africa", westindies="the Caribbean", bangladesh="Bangladesh", russia="Russia")


def short(p, tag):
    """a list of twenty countries is not a place"""
    return f"Remote, several countries including {NAME[tag]}" if len(p) > 110 and p.count(",") > 5 else p[:150]


class Country:
    """the place rules of one country; an object rather than a closure, so that it can go to a worker process"""

    def __init__(self, tag):
        self.tag = tag

    def here(self, p):
        return is_in(self.tag, p)

    def places(self, locs):
        return list(dict.fromkeys(short(y.strip(), self.tag) for x in locs or [] if x and is_in(self.tag, x) | (";" in x or "|" in x) for y in re.split(r"\s*[;|]\s*|\s+/\s+|\s+or\s+", x) if self.here(y.strip())))


def norm(ps):
    """one short form of the places: 'Auckland, Auckland, New Zealand' and 'Auckland' match"""
    return tuple(sorted({" ".join(sorted(set(WORDS.sub(" ", p.lower()).split()))) for p in ps}))


def extract(f):
    """rows of one file for each of the five places, kept beside it so that a second run is quick"""
    if all(f.with_suffix(f".{t}.json").exists() for t in SURE):
        return
    pf, out, cs = pq.ParquetFile(f), {t: [] for t in SURE}, [Country(t) for t in SURE]
    cols = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()
    for g in range(pf.num_row_groups):
        locs = pf.read_row_group(g, columns=["locations"]).column(0).to_pylist()
        keep = [i for i, x in enumerate(locs) if any(c.places(x) for c in cs)]
        if keep:
            for r in pf.read_row_group(g, columns=cols).take(keep).to_pylist():
                for c in cs:
                    if c.places(r["locations"]):
                        out[c.tag].append(r)
    for t, rows in out.items():
        f.with_suffix(f".{t}.json").write_text(json.dumps(rows, ensure_ascii=False, default=str), "utf-8")


def count(folder):
    files = sorted(Path(folder).glob("*.parquet"))
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(extract, files))
    for t in SURE:
        last, text, where, c, boards = {}, set(), Counter(), Country(t), {}
        for f in files:
            for r in json.loads(f.with_suffix(f".{t}.json").read_text("utf-8")):
                if r["id"] not in last:
                    for p in c.places(r["locations"]):
                        where[p] += 1
                        if not SURE[t].search(p):
                            boards.setdefault(p, Counter())[r["source_slug"].split("/")[0]] += 1
                last[r["id"]] = f.stem[:10]
                if len(r["description_html"] or "") > 80:
                    text.add(r["id"])
        new = {i for i, d in last.items() if d >= "2026-12-22"}
        print("==", t, len(last), "job ids,", len(text), "with ad text; listed now", len(new), "of which with text", len(text & new))
        print("  ", where.most_common(150))
        print("   TOWN ONLY:", [(p, dict(b.most_common(5))) for p, b in sorted(boards.items(), key=lambda x: -sum(x[1].values()))[:45]])


# boards whose "Wellington" or "Christchurch" is another town: Florida, South Africa, Dorset
OTHER_TOWN = {"newzealand": re.compile(r"(?i)https?://(?:totalwine|calibercollision|absa|santander)\.")}


def drop_wrong(tag):
    """rows that the place name alone let in, checked by hand"""
    path = ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        cols, rows = rd.fieldnames, list(rd)
    keep = [r for r in rows if not (tag in OTHER_TOWN and OTHER_TOWN[tag].match(r["job_url"])) and not NOT_THERE[tag].search(r["location"])]
    if len(keep) < len(rows):
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, cols)
            w.writeheader()
            w.writerows(keep)
    print(tag, "jobs in a town of the same name elsewhere, left out:", len(rows) - len(keep), dict(Counter((r["company"], r["location"][:40]) for r in rows if r not in keep).most_common(12)))


if __name__ == "__main__":
    if sys.argv[2:] == ["count"]:
        sys.exit(count(sys.argv[1]))
    for t in sys.argv[2:]:
        c = Country(t)
        main(sys.argv[1], t, extract, c.places, norm, None, c.here, [*HELD, *(x for x in sys.argv[2:] if x != t and x in sys.argv[2 : sys.argv.index(t)])], titles=True)
        tidy(t, c.here, norm)
        drop_wrong(t)
