"""The user's hand-copied company list (names only): cleaned, with same-employer names joined. Writes data/reference/user_lists/global_companies.csv."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/reference/user_lists/global_companies.csv"
DROP = {"Nones", "Test", "XYZ", "Other", "Private TV", "DONE by NONE", "ABC"}  # placeholders, not employers
ADD = ["Everforth Apex Systems", "Docusign", "Edelman", "Advocate Aurora Health", "University of Arizona"]
SAME = {  # listed name -> the employer whose job system it hires through
    "Tata Consultancy Services (North America)": "Tata Consultancy Services", "Randstad US": "Randstad",
    "Robert Bosch": "Bosch", "Atos-Syntel": "Atos", "Gap Inc.": "Gap", "Old Navy": "Gap", "Banana Republic": "Gap", "Chase": "J.P. Morgan",
    "Amazon Web Services": "Amazon", "Amazon Flex": "Amazon", "Nestlé USA": "Nestlé", "Nestlé Purina U.S.": "Nestlé", "BAE Systems USA": "BAE Systems",
    "Hollister Co.": "Abercrombie & Fitch", "Merrill": "Bank of America", "Geek Squad": "Best Buy", "TJ Maxx": "The TJX Companies, Inc.",
    "Marshalls": "The TJX Companies, Inc.", "HomeGoods": "The TJX Companies, Inc.", "Collins Aerospace": "RTX", "Pratt & Whitney": "RTX",
    "EY-Parthenon": "EY", "Manpower": "ManpowerGroup", "Hampton Inn by Hilton": "Hilton", "Aetna": "CVS Health", "Optum": "UnitedHealth Group",
    "Hitachi Digital": "Hitachi Vantara", "FedEx Office": "FedEx", "Genentech": "Roche", "Express Scripts": "The Cigna Group",
    "Capgemini Engineering": "Capgemini", "Sogeti": "Capgemini", "PPD": "Thermo Fisher Scientific", "Discover": "Capital One", "Splunk": "Cisco", "Kellanova": "Mars"}


def key(s):
    s = re.sub(r"\(.*?\)", "", s.lower().replace("&", " and ").replace("é", "e").replace("è", "e").replace("ē", "e").replace("é", "e"))
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return re.sub(r"\s+", "", re.sub(r"\b(the|inc|llc|ltd|limited|corporation|corp|company|co|group|plc)\b", " ", s))


def load():
    return list(csv.DictReader(OUT.open(encoding="utf-8-sig")))


if __name__ == "__main__":
    from global_list2 import ADD2, DROP2, RENAME, SAME2
    ref = OUT.parent
    names = [n.split(" | ")[0] for n in json.load(open(ref / "names_list1.json", encoding="utf-8")) if n not in DROP]
    names += [a for a in ADD if a not in names]
    first, seen = set(names), {key(n) for n in names}
    for n in [RENAME.get(n, n) for n in json.load(open(ref / "names_list2.json", encoding="utf-8")) if n not in DROP2] + ADD2:
        if key(n) not in seen:
            seen.add(key(n))
            names.append(n)
    second = set(names) - first
    p3 = ref / "names_list3.json"  # employers with 5+ ads in the user's 2021 file (scripts/indeed_2021_facts.py)
    for n in json.load(open(p3, encoding="utf-8")) if p3.exists() else []:
        if key(n) not in seen:
            seen.add(key(n))
            names.append(n)
    same = SAME | SAME2
    assert not (set(same) | set(same.values())) - set(names), (set(same) | set(same.values())) - set(names)
    assert not set(same) & set(same.values()), set(same) & set(same.values())
    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["company", "hires_through", "list"])
        w.writerows([n, same.get(n, n), 1 if n in first else 2 if n in second else 3] for n in names)
    print(len(names), "names |", len({same.get(n, n) for n in names}), "employers")
