"""One master file of every job row held, real and AI-written -> reports/all_jobs/all_jobs.csv. `record_type` says which is which."""
import csv
import html
from collections import Counter

from share_rows import shared
from user_list_companies import ROOT, any_key

csv.field_size_limit(10**9)
R = ROOT / "reports"
FILES = (("Pakistan", "pk_jobs/pakistan_jobs_combined.csv"), ("India", "india_jobs/india_jobs.csv"), ("India, employer ads", "india_jobs/india_real_ads.csv"), ("United States, employer ads", "usa_jobs/usa_real_ads.csv"), ("United Kingdom, employer ads", "uk_jobs/uk_real_ads.csv"), ("Canada, employer ads", "canada_jobs/canada_real_ads.csv"), ("Australia, employer ads", "australia_jobs/australia_real_ads.csv"), ("Germany, employer ads", "germany_jobs/germany_real_ads.csv"), ("United Arab Emirates, employer ads", "uae_jobs/uae_real_ads.csv"), ("Saudi Arabia, employer ads", "saudi_jobs/saudi_real_ads.csv"), ("Qatar, employer ads", "qatar_jobs/qatar_real_ads.csv"), ("Kuwait, employer ads", "kuwait_jobs/kuwait_real_ads.csv"), ("Bahrain, employer ads", "bahrain_jobs/bahrain_real_ads.csv"), ("Oman, employer ads", "oman_jobs/oman_real_ads.csv"), ("Singapore, employer ads", "singapore_jobs/singapore_real_ads.csv"), ("Malaysia, employer ads", "malaysia_jobs/malaysia_real_ads.csv"), ("Indonesia, employer ads", "indonesia_jobs/indonesia_real_ads.csv"), ("Philippines, employer ads", "philippines_jobs/philippines_real_ads.csv"), ("Thailand, employer ads", "thailand_jobs/thailand_real_ads.csv"), ("Vietnam, employer ads", "vietnam_jobs/vietnam_real_ads.csv"), ("Japan, employer ads", "japan_jobs/japan_real_ads.csv"), ("South Korea, employer ads", "korea_jobs/korea_real_ads.csv"), ("China, employer ads", "china_jobs/china_real_ads.csv"), ("Hong Kong, employer ads", "hongkong_jobs/hongkong_real_ads.csv"), ("Hong Kong, government open data", "hongkong_jobs/hongkong_public_jobs.csv"), ("Macau, employer ads", "macau_jobs/macau_real_ads.csv"), ("Taiwan, employer ads", "taiwan_jobs/taiwan_real_ads.csv"), ("Taiwan, government open data", "taiwan_jobs/taiwan_public_jobs.csv"), ("Pakistan, more employer ads", "pakistan_jobs/pakistan_real_ads.csv"), ("Pakistan, newspaper ads 2023-2025", "pakistan_jobs/pakistan_newspaper_jobs.csv"), ("France, employer ads", "france_jobs/france_real_ads.csv"), ("France, open data", "france_jobs/france_public_jobs.csv"), ("Italy, employer ads", "italy_jobs/italy_real_ads.csv"), ("Italy, official gazette", "italy_jobs/italy_public_jobs.csv"), ("New Zealand, employer ads", "newzealand_jobs/newzealand_real_ads.csv"), ("South Africa, employer ads", "southafrica_jobs/southafrica_real_ads.csv"), ("South Africa, government vacancy circulars", "southafrica_jobs/southafrica_public_jobs.csv"), ("West Indies, employer ads", "westindies_jobs/westindies_real_ads.csv"), ("Bangladesh, employer ads", "bangladesh_jobs/bangladesh_real_ads.csv"), ("Russia, employer ads", "russia_jobs/russia_it_real_ads.csv"), ("New Zealand (AI roles)", "newzealand_jobs/newzealand_ai_jobs.csv"), ("West Indies (AI roles)", "westindies_jobs/westindies_ai_jobs.csv"), ("Bangladesh (AI roles)", "bangladesh_jobs/bangladesh_ai_jobs.csv"), ("Russia, state job portal open data", "russia_jobs/russia_public_jobs.csv"), ("South Korea, government open data", "korea_jobs/korea_public_jobs.csv"), ("Sports, employer ads", "sports_jobs/sports_real_ads.csv"), ("Sports (AI roles)", "sports_jobs/sports_ai_jobs.csv"), ("Spain, employer ads", "spain_jobs/spain_real_ads.csv"), ("Spain, public job calls (open data)", "spain_jobs/spain_public_jobs.csv"), ("Global", "global_jobs/global_jobs.csv"), ("United States 2021", "indeed_2021/us_jobs_2021_with_ai.csv"),
         ("Listed under India, but abroad", "india_jobs/listed_under_india_but_abroad.csv"), ("Pakistan schools (AI)", "pk_jobs/local_school_ai_jobs.csv"), ("Pakistan colleges and local offices (AI)", "pk_jobs/local_office_ai_jobs.csv"))
COLS = "record_type dataset data_type company job_title description skills location employment_type posted_at closed_or_date_note pay_in_list job_url source".split()
AI, OLD, REAL = "AI-written, not a real vacancy", "real job, old or closed", "real job, not known to be closed"


def record_type(t):
    if t == "ai_generated" or "not a verified ad" in t:
        return AI
    return OLD if "closed" in t or t.startswith("historical") else REAL


def rows(files=FILES):
    """(dataset, row of its own file, row in the shape of the list) for every job; also read by the database loader"""
    for label, f in files:
        with (R / f).open(encoding="utf-8-sig") as src:
            for r in csv.DictReader(src):
                if "ai_description" in r:  # the US 2021 file uses other column names
                    r["description"] = r["ai_description"]
                    r["skills"] = "; ".join(x for x in (r["skills"], r["ai_typical_skills"]) if x.strip())
                    r["location"] = ", ".join(x for x in (r["city"], r["state"], "United States") if x.strip())
                    r["source"], r["may_be_closed"] = "indeed_2021_dataset (user file)", "2021 listing, treat as closed"
                row = {c: r.get(c) or "" for c in COLS} | dict(record_type=record_type(r["data_type"]), dataset=label, closed_or_date_note=r.get("may_be_closed") or r.get("may_be_old") or "")
                if "&#" in row["description"]:
                    row["description"] = html.unescape(row["description"])
                yield label, r, row


def main():
    n_public = 0
    n, blank, names, types = Counter(), Counter(), {}, set()
    (R / "all_jobs").mkdir(exist_ok=True)
    with (R / "all_jobs/all_jobs.csv").open("w", newline="", encoding="utf-8-sig") as out, (R / "all_jobs/all_jobs_without_descriptions.csv").open("w", newline="", encoding="utf-8-sig") as light, (R / "all_jobs/all_jobs_safe_to_share.csv").open("w", newline="", encoding="utf-8-sig") as public:
        pw = csv.DictWriter(public, [*COLS, "credit"], extrasaction="ignore")
        pw.writeheader()
        lw = csv.DictWriter(light, [c for c in COLS if c != "description"], extrasaction="ignore")
        lw.writeheader()
        w = csv.DictWriter(out, COLS, extrasaction="ignore")
        w.writeheader()
        for label, r, row in rows():
            t = row["record_type"]
            types.add((r["data_type"], t))
            w.writerow(row)
            lw.writerow(row)
            if p := shared(row):
                pw.writerow(p)
                n_public += 1
            n[label, t] += 1
            blank.update(c for c in ("company", "job_title", "description", "skills") if not (r.get(c) or "").strip())
            names.setdefault("employers in the AI role files" if "(AI roles)" in label else "schools and offices" if "(AI)" in label else "companies", set()).add(any_key(r["company"]))
    print(sum(n.values()), "rows", Counter({t: sum(v for (_, x), v in n.items() if x == t) for t in (REAL, OLD, AI)}), "| blank", dict(blank))
    print({k: len(v) for k, v in names.items()}, "together", len(set.union(*names.values())))
    print("rows safe to share", n_public)
    print(*sorted(types), sep="\n")


if __name__ == "__main__":
    main()
