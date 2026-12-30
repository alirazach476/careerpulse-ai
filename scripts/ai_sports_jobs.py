"""AI-written role profiles for sports bodies without usable real ads -> reports/sports_jobs/sports_ai_jobs.csv

FIFA's terms ban robots and the Olympics careers site closes its content to AI use, so nothing is read from them. These rows are typical posts, NOT vacancies,
and say so; no pay, date, number of posts or link is given. A body that has real ads in sports_real_ads.csv gets none.
"""
import csv
from collections import Counter

from ai_country_jobs import LABEL, SRC, role_library, text
from uk_open_apply import COLS
from user_list_companies import ROOT, any_key

csv.field_size_limit(10**9)
ABOUT = {"B": "an organisation that governs or runs {s} events", "C": "a professional {s} club or team", "M": "a sports broadcaster or publisher"}
OUT = ROOT / "reports/sports_jobs"
VENUE_ONLY = {"IT Support Officer", "Systems Administrator", "Internal Auditor", "Accounts Payable Officer", "Accounts Receivable Officer", "Facilities Officer"}  # left out: they say little about sport


def sport_roles():
    out, kind = {"D": [], "B": [], "C": [], "M": []}, ""
    for ln in (SRC / "sports_roles.txt").read_text(encoding="utf-8").splitlines():
        if ln.startswith("["):
            kind = ln[1]
        elif ln and not ln.startswith("#"):
            t, d, s = ln.split("|")
            out[kind].append((t, d.split(";"), s))
    return out


def title_for(t, sport):
    """'Head Coach ({s})' -> 'Head Coach (cricket)'; a body for many sports gets the plain title"""
    if sport == "multi-sport":
        return t.replace(" ({s})", "")
    t = t.replace("{s}", sport)
    if sport == "motorsport":  # a racing team has drivers, not players
        t = {"Professional Athlete (motorsport)": "Racing Driver", "Academy Player (motorsport)": "Junior Racing Driver", "Match Official or Referee (motorsport)": "Race Steward", "Scout (motorsport)": "Driver Development Scout"}.get(t, t)
    return {"Match Official or Referee (cricket)": "Cricket Umpire", "Professional Athlete (cricket)": "Professional Cricketer", "Professional Athlete (football)": "Professional Footballer", "Match Official or Referee (football)": "Football Referee",
            "Match Official or Referee (tennis)": "Tennis Umpire", "Match Official or Referee (chess)": "Chess Arbiter", "Professional Athlete (cycling)": "Professional Cyclist", "Match Official or Referee (professional wrestling)": "Wrestling Referee"}.get(t, t)


def bodies():
    for ln in (SRC / "sports.txt").read_text(encoding="utf-8").splitlines():
        if ln:
            kind, sport, place, names = ln.split("|")
            for n in names.split(";"):
                yield kind, sport, place, n.strip()


def build():
    lib = sport_roles()
    common = [r for r in role_library()[""] if r[0] not in VENUE_ONLY]
    with (OUT / "sports_real_ads.csv").open(encoding="utf-8-sig") as f:
        real = {any_key(r["company"].split(" (")[0]) for r in csv.DictReader(f)}
    rows, skipped = [], []
    for kind, sport, place, name in bodies():
        if any_key(name.split(" (")[0]) in real:
            skipped.append(name)
            continue
        s = "sports" if sport in ("multi-sport", "sports media") else sport
        for t, d, sk in (lib["D"] if kind != "M" else []) + lib[kind] + common + ([("Professional Wrestler", ["trains in the ring", "performs in live shows", "works with writers and producers on stories"], "Wrestling; Performance; Fitness; Public Speaking")] if sport == "professional wrestling" else []):
            t = title_for(t, sport)
            rows.append(dict(data_type=LABEL, company=name, job_title=t, description=text(t, f"{name}, {ABOUT[kind].format(s=s)}", d), skills=sk, skills_source="AI-written with the role profile", location=place, may_be_closed="not a vacancy", source="ai_sports_role_library"))
    rows.sort(key=lambda r: (r["company"].lower(), r["job_title"].lower()))
    with (OUT / "sports_ai_jobs.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "AI-written rows,", len({r["company"] for r in rows}), "bodies; have real ads, so left out:", skipped, "| repeats", len(rows) - len({(r["company"], r["job_title"], r["location"]) for r in rows}), Counter(b[1] for b in bodies()).most_common())


if __name__ == "__main__":
    build()
