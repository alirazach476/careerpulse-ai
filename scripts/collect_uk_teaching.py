"""UK school and college jobs from the Department for Education's Teaching Vacancies API (Open Government Licence v3.0)
-> data/reference/uk_teaching_vacancies.json. One request at a time; stops on 403/429."""
import json
import time

import httpx
from user_list_companies import ROOT

URL = "https://teaching-vacancies.service.gov.uk/api/v1/jobs.json"


def main():
    out = ROOT / "data/reference/uk_teaching_vacancies.json"  # the pages shift while being read, so a second run adds what the first missed
    jobs, page, end = {j["url"]: j for j in json.loads(out.read_text("utf-8"))} if out.exists() else {}, 1, time.time() + 540
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=60, follow_redirects=True) as c:
        while time.time() < end:
            r = c.get(URL, params={"page": page})
            if r.status_code != 200:
                print("stopped: status", r.status_code, "on page", page)
                break
            d = r.json()
            jobs |= {j["url"]: j for j in d["data"]}
            if not (d.get("links") or {}).get("next"):
                break
            page += 1
            time.sleep(0.3)
    out.write_text(json.dumps(list(jobs.values()), ensure_ascii=False), "utf-8")
    print(len(jobs), "vacancies,", page, "pages, links", d.get("links"), d.get("meta"))


if __name__ == "__main__":
    main()
