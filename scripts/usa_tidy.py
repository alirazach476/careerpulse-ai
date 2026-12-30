"""Second pass over reports/usa_jobs/usa_real_ads.csv: readable employer names, no "talent pool" entries, thin skill lists topped up (marked in skills_source)."""
import csv
import os
import re
from collections import Counter

from global_exclusions import AI_SHUT_OUT, TERMS_FORBID, TERMS_UNREADABLE
from skill_gaps import lookup
from user_list_companies import ROOT, key

csv.field_size_limit(10**9)
F = ROOT / "reports/usa_jobs/usa_real_ads.csv"
squash = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
NOT_A_JOB = re.compile(r"(?i)candidatures? spontan|candidatura spontanea|non trovi posizioni|\bcareer day\b|job template|autocandidatura|spontaneous candidat|^forum\b.*(?:20\d\d|\d/\d)|^industry days\b|^coll[eè]ge de france - \d|talent (?:pool|community|network|pipeline)|(?:general|open|spontaneous|unsolicited|speculative) (?:application|interest|submission)|expressions? of interest|future (?:opportunit|opening|consideration)|\btest (?:job|posting|req)\b|\[pipeline\]|do not apply|initiativbewerbung|don'?t see (?:a|the|your|what)|内定者(?:用|登録)|入社手続|お問い合わせ|カジュアル面談|インタビュー$|인재풀|人才库|人才储备|지원서 등록|^オープンポジション$")
TEST_BOARD = {"testagencyclientgemcom", "demopowertofly", "usasurveyjob"}  # demo boards, and one that posts paid-survey offers as jobs
NOTE = "ad text; skills after the | are AI-written from the job title"


def main():
    fix = dict(x.split("=", 1) for x in (ROOT / "data/reference/usa_company_names.txt").read_text("utf-8").strip().split("|"))
    address = {squash(x) for x in (ROOT / "data/reference/usa_names_from_address.txt").read_text("utf-8").split("\n")}
    ban = {key(x) for x in TERMS_FORBID | TERMS_UNREADABLE | AI_SHUT_OUT}
    c, n, seen, tmp = Counter(), Counter(), set(), F.with_suffix(".tmp")
    with F.open(encoding="utf-8-sig") as src, tmp.open("w", newline="", encoding="utf-8-sig") as dst:
        rd = csv.DictReader(src)
        w = csv.DictWriter(dst, rd.fieldnames)
        w.writeheader()
        for r in rd:
            s = squash(r["company"])
            if NOT_A_JOB.search(r["job_title"]) or s in TEST_BOARD:
                c["not a vacancy"] += 1
                continue
            if s in fix:
                r["company"] = fix[s]
            elif s in address:  # drop the web-address ending
                r["company"] = re.sub(r"(?i)(?<=\w{4})(?:llc|inc|ltd|careers|jobs| com| ai com)$", "", r["company"]).strip()
            if key(r["company"]) in ban:
                c["employer bans copying"] += 1
                continue
            k = key(r["company"]), squash(r["job_title"]), squash(r["location"])
            if k in seen:
                c["repeat after the name fix"] += 1
                continue
            seen.add(k)
            have = [x.strip() for x in r["skills"].split(";") if x.strip()]
            if len(have) < 3 and " | " not in r["skills"]:
                more = [x for x in re.split(r";\s*", lookup(r["job_title"], r["company"]) or "") if x and x.lower() not in {h.lower() for h in have}]
                if more:
                    r["skills"], r["skills_source"] = "; ".join(have) + " | " + "; ".join(more), NOTE
                    c["skills topped up"] += 1
                else:
                    c["still under 3 skills"] += 1
            n[r["company"]] += 1
            c["rows"] += 1
            c["blank"] += not (r["skills"] and r["description"] and r["company"] and r["job_title"])
            w.writerow(r)
    os.replace(tmp, F)
    print(dict(c), "| companies", len({key(x) for x in n}))
    print(n.most_common(25))


if __name__ == "__main__":
    main()
