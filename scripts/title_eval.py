"""Scores the title -> role names against the hand labels. Writes reports/nlp/title_eval.json."""
import importlib.util
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sp = importlib.util.spec_from_file_location("l", ROOT / "data/nlp_eval/title_labels.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
rows = json.loads((ROOT / "data/nlp_eval/title_sample.json").read_text(encoding="utf-8"))
out = {"titles_checked": len(rows), "reader": "one reader (the assistant)"}
for kind in ("uniform", "by ads", "all"):
    c = Counter(m.LABELS[i] for i, r in enumerate(rows) if kind == "all" or r["kind"] == kind)
    n = sum(c.values())
    out[kind] = {"titles": n, "good": round(c["G"] / n, 3), "too_broad": round(c["B"] / n, 3), "noise_or_wrong": round(c["N"] / n, 3)}
(ROOT / "reports/nlp").mkdir(parents=True, exist_ok=True)
(ROOT / "reports/nlp/title_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
