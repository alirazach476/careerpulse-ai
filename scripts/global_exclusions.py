"""Hand-checked exclusions for the global company list (2026-12-25)."""
import json

from global_companies import ROOT

# Terms ban automated reading of the company's site
TERMS_FORBID = {"Amazon", "Walmart", "Citi", "Siemens", "HCLTech", "IKEA", "Cargill", "NetApp", "Equinox", "Walgreens", "Leidos", "Mayo Clinic", "BlackRock"}
# The careers site links terms that could not be opened, so permission is unclear
TERMS_UNREADABLE = {"CarMax", "Petco", "Raising Cane's", "ScribeAmerica", "Parexel", "Five Guys", "Molina Healthcare", "Bath & Body Works", "Comcast", "OneMain Financial",
                    "Crate and Barrel", "Empower", "Peraton", "Safelite", "Geisinger", "Hitachi", "Shake Shack", "Lennar", "Perspecta", "Amentum", "PREMISE HEALTH"}
AI_SHUT_OUT = {"Bozzuto", "Enterprise Mobility", "Experis", "Teradata"}  # robots.txt shuts out AI agents by name (scripts/global_ai_rules.py)
_p = ROOT / "reports/global_jobs/terms.json"
if _p.exists():
    TERMS_FORBID |= {n for n, v in json.loads(_p.read_text("utf-8")).items() if v["bans"]}
# (listed company, site / board / source) that turned out to be a different employer
NOT_THIS_EMPLOYER = {("UCHealth", "careers.compass-usa.com"), ("Duke University", "careers.dukehealth.org"), ("CoStar Group", "greenhouse:costar"), ("Insight", "greenhouse:insight"),
                     ("Four Seasons", "greenhouse:fourseasons"), ("Epic", "himalayas"), ("Compass", "himalayas"), ("Sage", "himalayas"), ("ADM", "himalayas"), ("Novo", "himalayas"), ("Meta", "himalayas"),
                     ("Clemson University", "careers.aldi.us"), ("University of Alabama at Birmingham", "uasystem.isolvedhire.com"), ("Peet's Coffee", "careers.keurigdrpepper.com"), ("Fairmont Hotels & Resorts", "careers.accor.com"),
                     ("Beckman Coulter Diagnostics", "jobs.danaher.com"), ("Mavis Tire", "mavistire.applicantpro.com"), ("Bridgestone Americas", "careers.webfleet.com"), ("Warner Bros. Discovery", "lever:skydance"),
                     ("Citadel", "himalayas"), ("CME Group", "himalayas"), ("Texas Children's Hospital", "himalayas"), ("Flex", "greenhouse"), ("Flex", "greenhouse_boards"), ("Firestone Complete Auto Care", "careers.webfleet.com"), ("Lifespan", "ashby:lifespan"), ("REV Group", "ashby:rev"), ("Gotham Enterprises LTD", "www.gothamenterprisesltd.com"),
                     ("Greenheck Group", "greenheckgroup.myworkdayjobs.com"), ("Koch", "greenhouse:koch"), ("International", "greenhouse:international"), ("McAfee", "greenhouse:mcafee"), ("Wise", "greenhouse:wise"), ("Frontier", "ashby:frontier"), ("Princeton University", "greenhouse:princetonuniversity"), ("Western Union", "greenhouse:westernunion")}
