"""Companies we know of that have no row in pakistan_jobs_combined.csv."""
import csv
from collections import Counter

from user_list_companies import ROOT, key

R = ROOT / "reports"
rd = lambda n: list(csv.DictReader(open(R / n, encoding="utf-8-sig")))  # noqa: E731
# same organisation, already in the CSV under another name
SAME = {key(x) for x in ("Cisco Pakistan", "Intel Pakistan", "National Science and Technology Park", "Nestle Pakistan", "Pakistan Petroleum Limited", "Pakistan State Oil", "PITB", "Searle Pakistan",
        "Shaukat Khanum Hospital", "Technology Vision", "ZTE Pakistan", "Ibex solutions", "Nisum Pakistan (Pvt.) Ltd.", "Teradata Global Consulting Pakistan (Pvt) Ltd", "Dynamologic Solutins",
        "Five River solutions", "DYnamic Progress Ltd (DPL)", "Ten Pearls International", "TRG Tech", "NBP", "UET", "PU", "Engro Group")}
# portal entries that name no employer
GENERIC = {key(x) for x in ("Academy", "Accountancy Firm", "Beauty Parlor", "Clinic", "E Commerce Company", "Education/Training", "Factory", "Food Company", "Government College", "Government Department",
           "Government Organization", "Gym", "High Commission", "Hospital Clinic", "House", "Industrial Organization", "IT Company", "Laboratory", "Manufacturing Company", "Marketing Company", "Media Sector",
           "Medical Center", "Medical Company", "N.G.O/ Social Services", "Pharmaceutical Company", "Pharmacy", "Printing Press", "Private Company", "Private Hospital", "Private Household", "Private Office",
           "Private School", "Property Office", "Public Sector Organization", "Real Estate Company", "Rent A Car Company", "Security Company", "Shopping Mall", "Super Mart", "Teaching Hospital", "USA Company")}


def main():
    have = {key(r["company"]) for r in rd("pk_jobs/pakistan_jobs_combined.csv") if r["data_type"] in ("real ad", "ChatGPT text, not a verified ad")}
    ALIAS = {"comsats", "ignite", "jazz", "itvision"} | {key(r["company"]) for r in rd("pk_jobs/companies_folder_results.csv") if r["real_ads_with_description"] != "0"}
    titles = Counter(key(r["company"]) for r in rd("pk_jobs/pakistan_jobs_titles_only.csv"))
    known = {}
    for r in rd("pk_jobs/your_companies_results.csv"):
        known.setdefault(key(r["company"]), [r["company"], "your uploaded lists", r["result"], r["website"], r["list_entry_looks_unreliable"], int(r["jobs_collected"] or 0)])
    for r in rd("company_registry/pakistan_companies_master.csv"):
        known.setdefault(key(r["company"]), [r["company"], "master list", "no ad collected", r["website"], "", 0])
    for r in rd("pk_jobs/pakistan_jobs_titles_only.csv"):
        known.setdefault(key(r["company"]), [r["company"], "job portals (title only)", "only job titles, no description", "", "", 0])


    def there(k):
        return k in have or k in ALIAS or any(len(k) > 5 and len(h) > 5 and (h.startswith(k) or k.startswith(h)) for h in have)


    miss, near = [], []
    for k, v in known.items():
        if k in have or k in ALIAS or v[5] or k in SAME or k in GENERIC:
            continue
        (near if there(k) else miss).append([v[0], v[1], v[2], titles[k], v[3], v[4]])
    miss.sort(key=lambda r: (r[1] != "master list", r[1], r[0].lower()))
    with open(R / "pk_jobs/missing_companies.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["company", "known_from", "reason", "job_titles_we_have", "website", "list_entry_looks_unreliable"])
        w.writerows(miss)
    print("known", len(known), "missing", len(miss), Counter(r[1] for r in miss), "with titles", sum(r[3] > 0 for r in miss))
    print(Counter((r[1], r[2]) for r in miss).most_common())
    print("unreliable", sum(bool(r[5]) and r[5].lower() not in ("no", "false") for r in miss), Counter(r[5] for r in miss).most_common(3))


if __name__ == "__main__":
    main()
