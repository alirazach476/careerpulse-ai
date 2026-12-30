"""Facts only (no ad text) from the user's third-party file of US ads posted Jan-Mar 2021: who hired, for what, where, which skills.
The file was collected from Indeed by a data vendor and its licence is unknown, so descriptions and links are not copied. Old data: never mixed with current ads."""
import csv
import json
import re
from collections import Counter, defaultdict

from global_companies import ROOT, key, load
from skills_vocab import skills

SRC = ROOT / "marketing_sample_for_indeed_usa-indeed_usa_job__20210101_20210331__30k_data.ldjson"
OUT = ROOT / "reports/indeed_2021"
_A = """JPMorgan Chase Bank, N.A.=J.P. Morgan;Amazon.com Services LLC=Amazon;Amazon Dev Center U.S., Inc.=Amazon;Amazon Data Services, Inc.=Amazon;Lowe's=Lowe's Home Improvement;US Department of the Navy=US Navy;US Department of the Army=US Army
US Department of the Air Force=US Air Force;XPO Logistics=XPO;Cognizant Technology Solutions=Cognizant;Facebook=Meta;Raytheon Intelligence & Space=RTX;Raytheon Missiles & Defense=RTX;Ryder=Ryder System;L3Harris Technologies=L3Harris;CACI=CACI International
Prime Healthcare=Prime Healthcare Services;Johnson & Johnson Family of Companies=Johnson & Johnson;Truist Financial=SunTrust;Providence Health & Services=Providence;Abbott Laboratories=Abbott;ADT Security Services=ADT;JLL=Jones Lang LaSalle
NTT DATA Services=NTT DATA;FedEx Express=FedEx;FedEx Supply Chain=FedEx;FedEx Services=FedEx;FedEx Ground Careers US=FedEx;Duke Careers=Duke University;SCI Shared Resources, LLC=Service Corporation International;PRICE WATERHOUSE COOPERS=PwC;Kroger Stores=Kroger
Henry Ford Health System=Henry Ford Health;GardaWorld Security Services U.S.=GardaWorld;VCA Animal Hospitals=VCA;UT Southwestern=UT Southwestern Medical Center;The MENTOR Network=Sevita;Rivian Automotive=Rivian;Lionbridge Technologies=Lionbridge
Good Samaritan Society=Sanford Health;Anthem=Elevance Health;UNITED PARCEL SERVICE=UPS;Ochsner Health System=Ochsner Health;Honeywell=Honeywell Technologies;Capital One - US=Capital One;Waste Management=WM;Serco North America=Serco Group;Office Depot OfficeMax=Office Depot
ManTech International Corporation=MANTECH;Health & Human Services Comm=Texas Health and Human Services Commission;Harbor Freight Tools USA, Inc.=Harbor Freight Tools;First American=First American Financial Corporation;Ernst & Young=EY;Chick-fil-A=Chick-fil-A Restaurants
Towne Park=Towne;Syneos Health Commercial Solutions=Syneos Health;Omni Hotels & Resorts=Omni Hotels;Northwestern Memorial Healthcare=Northwestern Medicine;Kindred Healthcare=Kindred Hospitals;Family Dollar=Family Dollar Stores;Claire's=Claire's Stores;Cisco Systems=Cisco
Sikorsky Aircraft Corporation=Lockheed Martin;University of Pennsylvania Health System=University of Pennsylvania;University of California San Francisco=UC San Francisco;United States Postal Service=US Postal Service;TD Bank=TD;Steward Health Care=Steward Health Care System
Square=Block;Ross Dress For Less=Ross Stores;Penske Truck Leasing and Logistics=Penske Truck Leasing;Papa John's Pizza=Papa John's;Huntington Ingalls Industries Inc.=HII;Holiday Inn Express and Suites=Holiday Inn Express;FIS Global=FIS;Eurofins Central Laboratory=Eurofins
Cedars-Sinai=Cedars-Sinai Medical Center;CCBCC Operations, LLC=Coca-Cola Consolidated;Coca Cola Bottling Co. Consolidated=Coca-Cola Consolidated;BNY Mellon=BNY;Wells Fargo Bank=Wells Fargo;University of North Carolina at Chapel Hill=UNC Chapel Hill;Turner=Turner Construction
Teleperformance=TP;TCS=Tata Consultancy Services;Smith & Nephew=Smith+Nephew;Skechers=Skechers U.S.A.;RSM US LLP=RSM;Smith's Food and Drug=Kroger;State of Ohio Jobs=State of Ohio;Penn State University=Penn State;PG&E Corporation=Pacific Gas and Electric;Novo Nordisk=Novo
KIPP Texas Public Schools=KIPP Schools;KIPP Foundation=KIPP Schools;Intermountain Healthcare=Intermountain Health;Gulfstream Aerospace Corporation=Gulfstream;Gannett=USA TODAY Co.;Fitness Holdings - Crunch Fitness=Crunch Fitness;Chipotle Mexican Grill=Chipotle;Covance=Labcorp
Kimpton Hotels and Restaurants=IHG Hotels and Resorts;Wyndham Destinations=Wyndham Destinations;YMCA of Greater Seattle=The Y (YMCA);YMCA of Greater Houston=The Y (YMCA);Volunteers of America Colorado Branch=Volunteers of America;The Salvation Army USA Central Territory=The Salvation Army
Securitas Security Services USA=Securitas;Red Bull Distribution Company=Red Bull;Pilot Company=Pilot Flying J;Pacific Dental Services=PDS Health;PRA Health Sciences=ICON;NYU Langone=NYU Langone Health;Mount Sinai=Mount Sinai Health System;Marsh and McLennan=Marsh
Main Event Entertainment=Main Event;Home Instead Senior Care=Home Instead;Hearst Media Services=Hearst;Goodwill of Central Arizona=Goodwill;General Electric=GE;DISH Network=DISH;Clean Harbors Environmental Services, Inc.=Clean Harbors
Auto Club of Southern California=Auto Club of Southern California;Ashley Furniture HomeStores of Metro NY & NJ=Ashley Furniture;Ashley Furniture HomeStore=Ashley Furniture;AmerisourceBergen=Cencora;Advanced Micro Devices, Inc.=AMD;Bonefish Grill=Outback Steakhouse
Abington Hospital - Jefferson Health=Thomas Jefferson University and Jefferson Health;Commonwealth of PA=Commonwealth of Pennsylvania;Merck KGaA=Merck KGaA;Food City | K-VA-T Food Stores Inc=Food City;State of Colorado Job Opportunities=State of Colorado;ARYZTA Careers=ARYZTA"""
ALIAS = {key(a): b for a, b in (x.rsplit("=", 1) for x in _A.replace("\n", ";").split(";"))}
NOT_EMPLOYER = {"Confidential", "US Other Agencies and Independent Organizations"}


def main():
    listed = {key(r["company"]): r["company"] for r in load() if r.get("list") != "3"}
    recs = [json.loads(x) for x in SRC.open(encoding="utf-8")]
    for r in recs:  # no contact details
        r["job_title"] = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+|\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}", "", r["job_title"]).strip(" -|:,")
    seen, rows, names = set(), [], defaultdict(Counter)
    for r in recs:
        n = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "", re.sub(r"\s+", " ", r["company_name"] or "")).strip()
        if re.search(r"(?i)state farm", n):  # local agents trade under their own personal names
            n = "State Farm"
        n = ALIAS.get(key(n), n)
        n = listed.get(key(n), n)
        k = (r["job_title"], n, r["city"], r["state"] if "state" in r else "")
        if not n or n in NOT_EMPLOYER or k in seen:
            continue
        seen.add(k)
        names[key(n) or n.lower()][n] += 1
        rows.append((r, n))
    best = {k: v.most_common(1)[0][0] for k, v in names.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    agg = defaultdict(lambda: dict(n=0, cat=Counter(), st=Counter(), ti=Counter(), sk=Counter()))
    with (OUT / "us_jobs_2021_facts.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["data_type", "company", "on_your_lists", "job_title", "category", "skills", "city", "state", "employment_type", "remote", "posted_at"])
        for r, n in rows:
            n = best[key(n) or n.lower()]
            sk = skills(r["job_title"] + "\n" + (r["job_description"] or ""))[:15]
            cat = (r["category"] or "").replace("-or-", " or ").replace("-", " ")
            w.writerow(["historical_2021_facts", n, "yes" if key(n) in listed else "no", r["job_title"].strip()[:200], cat, "; ".join(sk), r["city"], r.get("state") or r.get("inferred_state") or "",
                        (r["job_type"] or "").replace("|", ", "), r["is_remote"], r["post_date"]])
            a = agg[n]
            a["n"] += 1
            a["cat"][cat] += 1
            a["st"][r.get("state") or ""] += 1
            a["ti"][r["job_title"].strip()[:80]] += 1
            a["sk"].update(sk)
    with (OUT / "us_companies_2021.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["company", "on_your_lists", "ads_in_2021_file", "main_fields", "states", "common_titles", "common_skills"])
        for n, a in sorted(agg.items(), key=lambda x: (-x[1]["n"], x[0].lower())):
            w.writerow([n, "yes" if key(n) in listed else "no", a["n"], *("; ".join(x for x, _ in a[c].most_common(m) if x) for c, m in (("cat", 3), ("st", 8), ("ti", 4), ("sk", 8)))])
    top = [n for n, a in sorted(agg.items(), key=lambda x: -x[1]["n"]) if a["n"] >= 5 and key(n) not in listed]
    (ROOT / "data/reference/user_lists/names_list3.json").write_text(json.dumps(top, ensure_ascii=False, indent=0), "utf-8")
    print("ads read", len(recs), "| kept", len(rows), "| companies", len(agg), "| on lists", sum(key(n) in listed for n in agg), "| their ads", sum(a["n"] for n, a in agg.items() if key(n) in listed), "| new with 5+ ads", len(top))
    print(" | ".join(top))


main()
