"""Roles the shared title writer gets wrong outside South Asia (pharmacist read as pharma sales, Tally and GST for accountants, drivers as planners).

write_up(title) = the shared writer with these checked first. As a script: repairs the AI-written rows of the Australia and India files."""
import csv
import os
import re
import sys
from functools import lru_cache

from india_city_jobs import write_up as shared
from user_list_companies import ROOT

ROLES = [(re.compile(a.strip(), re.I), b.strip(), c.strip(), d.strip()) for a, b, c, d in (ln.split(" | ") for ln in r"""
\bpharmacists?\b(?!.*\b(?:sales|liaison)\b) | pharmacist | checks prescriptions, dispenses medicines, advises patients on safe use and keeps medicine records | Dispensing; Prescription Checking; Medicines Knowledge; Patient Counselling; Record Keeping
\bphysiotherapist|\bphysical therapist | physiotherapist | assesses movement and pain, plans exercises and hands-on treatment and tracks each patient's recovery | Physical Therapy; Patient Assessment; Exercise Planning; Documentation; Communication
paramedic|emergency medical tech|ambulance officer | ambulance or emergency care worker | assesses patients at the scene, gives urgent care, moves them safely to hospital and records what was done | Emergency Care; Patient Assessment; First Aid; Calm Under Pressure; Documentation
audiolog|hearing aid | audiologist or hearing care professional | tests hearing, fits and adjusts hearing aids and advises customers on using them | Hearing Tests; Hearing Aid Fitting; Customer Advice; Attention to Detail; Record Keeping
\boptician|\boptometrist | optician or eye care professional | tests or measures eyesight, helps customers choose glasses or lenses and fits and adjusts them | Eye Tests; Lens and Frame Fitting; Customer Advice; Precision Work; Sales
\brental agent|rental sales agent | rental agent | handles bookings, hands over and checks vehicles or equipment and explains the rental terms | Customer Service; Booking Systems; Sales; Vehicle Checks; Payment Handling
\b(?:truck|delivery|bus|van|hgv|lgv|lorry|courier|heavy (?:vehicle|combination|rigid)|[hmr][cr]) driver\b|^driver\b(?!.*(?:software|develop|firmware)) | driver | drives set routes safely, loads and hands over goods or passengers, checks the vehicle and keeps trip records | Safe Driving; Route Knowledge; Vehicle Checks; Time Management; Record Keeping
warehouse (?:worker|assistant|operative|person|team member|associate)|storeperson|pick(?:er)? (?:and|&) pack(?:er)? | warehouse worker | receives, stores, picks and packs goods, moves stock safely and keeps stock records correct | Order Picking; Stock Control; Material Handling; Safety Procedures; Teamwork
\btax (?:accountant|adviser|advisor|consultant|manager) | tax professional | prepares tax returns, checks records, applies tax rules and answers questions from clients or tax offices | Tax Knowledge; Accounting; Research; MS Excel; Attention to Detail
^(?!.*(?:teacher|trainer)).*\baccountant\b | accountant | records transactions, reconciles accounts and prepares financial statements and reports | Accounting; Financial Reporting; Bank Reconciliation; MS Excel; Attention to Detail
""".strip().splitlines())]


def fixed(title):
    for rx, role, work, sk in ROLES:
        if rx.search(title):
            return f"This job title matches the work of {'an' if role[0] in 'aeio' or role.startswith('urban') else 'a'} {role}. Usually, a person in this role {work}.\nSkills usually asked for: {sk.replace('; ', ', ')}.", sk, "AI-written from the job title"
    return None


@lru_cache(200_000)
def write_up(title):
    return fixed(title) or shared(title)


def repair(tag):
    csv.field_size_limit(10**9)
    f = ROOT / f"reports/{tag}_jobs/{tag}_real_ads.csv"
    tmp, n = f.with_suffix(".tmp"), 0
    with f.open(encoding="utf-8-sig") as src, tmp.open("w", newline="", encoding="utf-8-sig") as dst:
        rd = csv.DictReader(src)
        w = csv.DictWriter(dst, rd.fieldnames)
        w.writeheader()
        for r in rd:
            new = fixed(r["job_title"]) if "AI-written" in r["data_type"] else None
            if new and not (tag == "india" and "Tally" in r["skills"]):  # Tally is right for India
                r["description"], r["skills"], r["skills_source"] = r["description"].split("\n")[0] + "\n" + new[0], new[1], new[2]
                n += 1
            w.writerow(r)
    os.replace(tmp, f)
    print(tag, "AI texts corrected:", n)


if __name__ == "__main__":
    for t in sys.argv[1:]:
        repair(t)
