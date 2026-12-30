"""Check of the French skill reader. Run: python -m data_platform.nlp.evaluate_french [--full]   (writes reports/nlp/french_skill_eval.json)

Reads reports/nlp/french_skill_labels.json: labels written by the assistant (Claude), not by a human annotator (see the file). Needs the local ad text in data/silver_master.
  precision  : of 200 skills the French reader adds (found by it, not by the English reader) and 100 skills the English reader finds in French ads, how many are right
  recall     : 20 French ads read in full; skills they name (listed before running the readers) found by each reader
  --full     : the same readers over every French ad (about 10 minutes): skills per ad, ads with no skill
The 300 labelled matches were made with the alias list as it stood; two aliases that failed there were removed afterwards, so the precision after removal is measured on data used to tune it (marked in_sample).
"""
from __future__ import annotations

import glob
import json
import math
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

from data_platform.nlp import extract as X
from data_platform.nlp import french as Fr
from data_platform.nlp import text as T
from data_platform.nlp.taxonomy import SKILLS

ROOT = Path(__file__).resolve().parents[2]
NAME = {s.skill_id: s.name for s in SKILLS}


def wilson(k: int, n: int) -> list[float]:
    p, z = k / n, 1.96
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]


def texts(hashes: set[str] | None = None, countries=("france", "canada")):
    for f in glob.glob(str(ROOT / "data/silver_master/*/ads-*.parquet")):
        if not any(c in f for c in countries):
            continue
        d = pd.read_parquet(f, columns=["ad_hash", "record_type", "text_origin", "description"])
        d = d[(d.record_type != "ai_profile") & (d.text_origin == "employer") & d.description.notna()]
        if hashes is not None:
            d = d[d.ad_hash.isin(hashes)]
        for h, raw in zip(d.ad_hash, d.description):
            t = T.clean(raw)
            if len(t) >= 40:
                yield h, t


def main() -> None:
    lab = json.loads((ROOT / "reports/nlp/french_skill_labels.json").read_text(encoding="utf-8"))
    hashes = {x["ad_hash"] for x in lab["precision_items"]} | {x["ad_hash"] for x in lab["recall_ads"]}
    tx = dict(texts(hashes))
    out: dict = {"labelled_by": lab["labelled_by"], "rules": lab["rules"], "language": "French (ads that the language check calls fr; France and Canada sources)"}
    # precision
    for name in ("french_only", "english_reader"):
        it = [x for x in lab["precision_items"] if x["set"] == name]
        k = sum(x["correct"] for x in it)
        out[f"precision_{name}"] = {"items": len(it), "correct": k, "precision": round(k / len(it), 3), "interval_95": wilson(k, len(it))}
    still = []
    for x in [x for x in lab["precision_items"] if x["set"] == "french_only"]:
        t = tx[x["ad_hash"]]
        if any(NAME[f.skill_id] == x["skill"] and (f.start, f.end) == (x["start"], x["end"]) for f in Fr.extract_french(t).found):
            still.append(x)
    k = sum(x["correct"] for x in still)
    out["precision_french_only_after_removing_two_failed_aliases"] = {"in_sample": True, "items": len(still), "correct": k, "precision": round(k / len(still), 3)}
    wrong = Counter(x["skill"] for x in lab["precision_items"] if x["set"] == "french_only" and not x["correct"])
    out["wrong_french_only_by_skill"] = dict(wrong.most_common())
    # recall
    tb = tn = tt = 0
    for r in lab["recall_ads"]:
        t = tx[r["ad_hash"]]
        b = {NAME[f.skill_id] for f in X.finalize(t, X.match_dictionary(t)).found}
        w = {NAME[f.skill_id] for f in Fr.extract_french(t).found}
        named = set(r["skills_named_in_ad"])
        tt += len(named)
        tb += len(named & b)
        tn += len(named & w)
    out["recall_20_ads"] = {"skills_named": tt, "found_by_english_reader": tb, "found_by_french_reader": tn, "recall_english": round(tb / tt, 3), "recall_french": round(tn / tt, 3),
                            "note": "20 ads is a small sample; the interval is wide", "interval_95_french": wilson(tn, tt)}
    if "--full" in sys.argv:
        n = nb = nn = zb = zn = 0
        for _, t in texts():
            if T.language(t) != "fr":
                continue
            b = len(X.finalize(t, X.match_dictionary(t)).found)
            w = len(Fr.extract_french(t).found)
            n += 1
            nb += b
            nn += w
            zb += b == 0
            zn += w == 0
        out["all_french_ads"] = {"ads": n, "skills_per_ad_english_reader": round(nb / n, 2), "skills_per_ad_french_reader": round(nn / n, 2), "ads_with_no_skill_english": zb, "ads_with_no_skill_french": zn}
    out["limits"] = ["Alias list and labels were both written by the assistant; no human checked either.", "Levels (required / preferred) and standard company paragraphs use English cues and are not reliable for French.",
                     "One language only. Other languages (German, Spanish, Italian, Chinese) are read as before.", "Skills the taxonomy lacks (for example XML, PL/SQL) are not found in any language.",
                     "The French reader is used by extract_any() and is not yet wired into the main pipeline or the warehouse: stored skills for French ads are unchanged."]
    (ROOT / "reports/nlp/french_skill_eval.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
