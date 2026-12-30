"""Download the vacancies on Taiwan's public job service, TaiwanJobs, through its open-data service.

Source: https://data.gov.tw/dataset/44062 (Workforce Development Agency, Ministry of Labor; Open Government Data License, version 1.0: free reuse with the source named).
The service documents searching by 3-digit postcode, at most 1,000 ads an answer. One request at a time with a pause; stops on 403 or 429.
Saves data/reference/taiwan/taiwanjobs.jsonl. A second run the same day continues where the first stopped.
"""
import datetime
import json
import re
import sys
import time

import httpx
from user_list_companies import ROOT

URL = "https://free.taiwanjobs.gov.tw/webservice_taipei/Webservice.ashx"
OUT = ROOT / "data/reference/taiwan/taiwanjobs.jsonl"
DONE = OUT.with_suffix(".done.json")
FIELD = re.compile(r"(?s)<([A-Z_0-9]+)（[^>]*?><!\[CDATA\[(.*?)\]\]>")


def parse(xml):
    return [dict((k, v.strip()) for k, v in FIELD.findall(b)) for b in re.findall(r"(?s)<Data>(.*?)</Data>", xml)]


def main():
    today = datetime.date.today().isoformat()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    state = json.loads(DONE.read_text("utf-8")) if DONE.exists() else {}
    if state.get("day") != today:
        state = {"day": today, "zip": {}}
        OUT.write_text("", "utf-8")
    c, t0 = httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=httpx.Timeout(90, connect=20)), time.time()

    def ask(**q):
        for wait in (5, 20, 0):
            try:
                r = c.get(URL, params=q | {"count": "1000"})
            except httpx.TransportError as e:
                print(q, type(e).__name__, flush=True)
                time.sleep(wait)
                continue
            if r.status_code in (403, 429):
                sys.exit(f"{r.status_code}: the service refuses, stopped")
            if r.status_code == 200:
                time.sleep(1)
                return parse(r.text)
            time.sleep(wait)
        return None

    with OUT.open("a", encoding="utf-8") as f:
        for z in map(str, range(100, 984)):
            if z in state["zip"]:
                continue
            rows = ask(zipno=z)
            if rows is None:
                print(z, "no answer", flush=True)
                continue
            if len(rows) >= 1000:  # full answer: ask again for each main job group
                for g in range(1, 25):
                    more = ask(zipno=z, jobno=f"{g:02d}") or []
                    if len(more) >= 1000:
                        print(z, g, "still full", flush=True)
                    rows += more
            rows = list({r.get("URL_QUERY"): r for r in rows}.values())
            for r in rows:
                f.write(json.dumps(r | {"zip": z}, ensure_ascii=False) + "\n")
            f.flush()
            state["zip"][z] = len(rows)
            DONE.write_text(json.dumps(state), "utf-8")
            if rows:
                print(f"[{time.time() - t0:.0f}s] {z}: {len(rows)}, total {sum(state['zip'].values())}", flush=True)
    print("finished", sum(state["zip"].values()), "rows,", len(state["zip"]), "postcodes")


if __name__ == "__main__":
    main()
