"""Downloads an open file of the Catalan government's data portal -> data/reference/spain/

catalan_calls.json   calls for staff of public bodies since 2025 (data of CIDO, Diputació de Barcelona, published by Consorci AOC)
                     https://analisi.transparenciacatalunya.cat/d/a2hm-uzyj
The portal's other file, temporary jobs of the Generalitat's departments (qwjc-9xp7), is not used: most of its calls are in this one too.
Licence: Llicència oberta d'ús d'informació - Catalunya: free reuse, name the source and the date of the last update, do not alter the meaning.
"""
import json
import time

import httpx
from user_list_companies import ROOT

BASE, OUT = "https://analisi.transparenciacatalunya.cat", ROOT / "data/reference/spain"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": "CareerPulseBot/0.1 (research project)"}, timeout=180) as c:
        for name, code, cols, where in (("catalan_calls", "a2hm-uzyj", "resum,data_pub,data_darrer_anunci,enlla,nom_ens,termini_presentaci_,latitud,longitud", "data_pub >= '2025-01-01'"),):
            rows, updated = [], c.get(f"{BASE}/api/views/{code}.json").raise_for_status().json()["rowsUpdatedAt"]
            while True:
                time.sleep(1)
                got = c.get(f"{BASE}/resource/{code}.json", params={"$select": cols, "$where": where, "$order": ":id", "$limit": 20000, "$offset": len(rows)}).raise_for_status().json()
                rows += got
                if len(got) < 20000:
                    break
            (OUT / f"{name}.json").write_text(json.dumps(dict(updated=time.strftime("%Y-%m-%d", time.gmtime(updated)), rows=rows), ensure_ascii=False), "utf-8")
            print(name, len(rows), "rows, updated", time.strftime("%Y-%m-%d", time.gmtime(updated)))


if __name__ == "__main__":
    main()
