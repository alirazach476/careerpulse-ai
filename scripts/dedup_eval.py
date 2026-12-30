"""Scores repeated-ad detection against hand-labelled ad pairs. Usage: python scripts/dedup_eval.py
Writes reports/nlp/dedup_eval.json.
Set A (60 pairs) was used while building the rule: it shows how the first version failed and what each change did.
Set B is a fresh draw scored against the real output (data/nlp/dedup/groups.parquet); it was not used for tuning.
Labels: D = same vacancy, N = different vacancies, U = cannot tell (left out). One reader: the assistant.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from data_platform.nlp.title_norm import describe, same_vacancy_possible  # noqa: E402


def labels(name):
    sp = importlib.util.spec_from_file_location(name, ROOT / f"data/nlp_eval/{name}.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m.LABELS


def metrics(rows):  # rows: (predicted_merge, label)
    tp = sum(1 for m, y in rows if m and y == "D"); fp = sum(1 for m, y in rows if m and y == "N")
    fn = sum(1 for m, y in rows if not m and y == "D"); tn = sum(1 for m, y in rows if not m and y == "N")
    p = tp / max(tp + fp, 1); r = tp / max(tp + fn, 1)
    return {"pairs": tp + fp + fn + tn, "same_vacancy": tp + fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / max(p + r, 1e-9), 3),
            "false_merge_rate": round(fp / max(fp + tn, 1), 3), "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def main() -> None:
    out = {}
    pa = json.loads((ROOT / "data/nlp_eval/dedup_pairs.json").read_text(encoding="utf-8")); la = labels("dedup_labels_a")
    keep = [p for p in pa if la[p["i"]] != "U"]
    same_place = lambda p: p["place_a"] == p["place_b"]  # noqa: E731
    out["set_a_unsure_left_out"] = len(pa) - len(keep)
    out["set_a_rule_history"] = {
        "first version: text 0.85 and same place": metrics([(same_place(p) and p["jaccard"] >= 0.85, la[p["i"]]) for p in keep]),
        "plus level, numeral, work-type and city check": metrics([(same_place(p) and p["jaccard"] >= 0.85 and same_vacancy_possible(describe(p["title_a"]), describe(p["title_b"])), la[p["i"]]) for p in keep]),
        "same, text 0.90 (the rule in use)": metrics([(same_place(p) and p["jaccard"] >= 0.90 and same_vacancy_possible(describe(p["title_a"]), describe(p["title_b"])), la[p["i"]]) for p in keep]),
    }
    g = pd.read_parquet(ROOT / "data/nlp/dedup/groups.parquet").drop_duplicates("ad_hash").set_index("ad_hash").group_id
    merged = lambda p: p["a"] in g.index and p["b"] in g.index and g[p["a"]] == g[p["b"]]  # noqa: E731
    for tag, note in (("b", "first final run; its mistakes led to the stricter title rule, so this set is no longer clean"), ("c", "tuned on: its mistakes led to the last rule change"), ("d", "fourth fresh draw, drawn after the last rule change, not used for tuning")):
        fb = ROOT / f"data/nlp_eval/dedup_pairs_{tag}.json"
        if fb.exists() and (ROOT / f"data/nlp_eval/dedup_labels_{tag}.py").exists():
            pb = json.loads(fb.read_text(encoding="utf-8")); lb = labels(f"dedup_labels_{tag}")
            keep = [p for p in pb if lb[p["i"]] != "U"]
            out[f"set_{tag}_unsure_left_out"] = len(pb) - len(keep)
            out[f"set_{tag}_final_system"] = metrics([(merged(p), lb[p["i"]]) for p in keep]); out[f"set_{tag}_note"] = note
    (ROOT / "reports/nlp").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/nlp/dedup_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
