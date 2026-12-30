"""Compares skill extraction methods with the hand-labelled ads. Usage: python scripts/eval_skills.py"""
import json, sys, time, importlib.util
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from data_platform.nlp import extract as X
from data_platform.nlp.taxonomy import SKILLS
NAME = {s.skill_id: s.name for s in SKILLS}
def load(name):
    sp = importlib.util.spec_from_file_location(name, ROOT / f"data/nlp_eval/{name}.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
SETS = {"A (used while tuning)": ("gold_a", "gold_sample.json"), "B (held out)": ("gold_b", "heldout_sample.json")}
MIN = float(sys.argv[sys.argv.index('--min') + 1]) if '--min' in sys.argv else 0.0


def score(method, G, rows):
    tp = fp = fn = lvl_ok = 0; per = []; t0 = time.time(); fps = []; fns = []
    for i, gold in G.GOLD.items():
        text = rows[i]["text"][: G.WINDOW[i]]
        got = {NAME[f.skill_id]: f for f in X.extract(text, method).found if f.confidence >= MIN}
        for k in got:
            if k in gold: tp += 1; lvl_ok += {"required": "R", "preferred": "P", "mentioned": "M"}[got[k].level] == gold[k]; per.append((got[k].confidence, True))
            else: fp += 1; per.append((got[k].confidence, False)); fps.append((i, k, got[k].surface))
        for k in gold:
            if k not in got: fn += 1; fns.append((i, k))
    p = tp / max(tp + fp, 1); r = tp / max(tp + fn, 1)
    return dict(precision=round(p, 3), recall=round(r, 3), f1=round(2 * p * r / max(p + r, 1e-9), 3), level_accuracy=round(lvl_ok / max(tp, 1), 3), tp=tp, fp=fp, fn=fn, seconds=round(time.time() - t0, 1), buckets=per), fps, fns
def report() -> None:
    """Writes reports/nlp/skill_extraction_eval.json: both methods, both label sets, all ads and confidence 0.6 or more."""
    global MIN
    out = {"labels": "hand-labelled by one reader (the assistant); set A was used while building the skill list, set B was drawn afterwards and not used for tuning",
           "sets": {sn: {"ads": len(load(gn).GOLD), "skills": sum(len(v) for v in load(gn).GOLD.values())} for sn, (gn, _) in SETS.items()}, "results": []}
    spacy = X.SpacyMatcher()
    for min_conf in (0.0, 0.6):
        MIN = min_conf
        for n, m in {"dictionary": X.match_dictionary, "spacy_rules": spacy}.items():
            for sn, (gn, rn) in SETS.items():
                r, _, _ = score(m, load(gn), json.loads((ROOT / "data/nlp_eval" / rn).read_text(encoding="utf-8")))
                r.pop("buckets"); out["results"].append({"method": n, "set": sn, "min_confidence": min_conf, **r})
    (ROOT / "reports/nlp").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/nlp/skill_extraction_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("written reports/nlp/skill_extraction_eval.json")


if __name__ == "__main__":
    if "--write" in sys.argv:
        report(); sys.exit()
    methods = {"A dictionary": X.match_dictionary}
    if "--spacy" in sys.argv: methods["B spaCy rules"] = X.SpacyMatcher()
    for (n, m), (sn, (gn, rn)) in ((a, b) for a in methods.items() for b in SETS.items()):
        G = load(gn); rows = json.loads((ROOT / "data/nlp_eval" / rn).read_text(encoding="utf-8"))
        s, fps, fns = score(m, G, rows); b = s.pop("buckets"); print(n, "| set", sn, s)
        for lo, hi in ((0.3, 0.6), (0.6, 0.8), (0.8, 1.0)):
            x = [ok for c, ok in b if lo <= c < hi or (hi == 1.0 and c == 1.0)]; print(f"  confidence {lo}-{hi}: {len(x)} skills, {sum(x)/max(len(x),1):.0%} right")
        if "-v" in sys.argv: print(" FP", fps); print(" FN", fns)
