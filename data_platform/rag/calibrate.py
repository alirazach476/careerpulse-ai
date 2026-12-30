"""Sets the abstain threshold on development questions only: the even-numbered document questions (answerable) and 10 off-topic questions written for this purpose.
The odd-numbered document questions and the 10 unanswerable test questions are not used here; evaluate.py reports them as held-out. Run: python -m data_platform.rag.calibrate"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np

from data_platform.rag import copilot as CP

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    sp = importlib.util.spec_from_file_location(name, ROOT / f"data/rag_eval/{name}.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def top_score(q: str) -> float:
    hits, _ = CP._docs(q)
    return hits[0].score if hits else -99.0


def main() -> None:
    qa = load("doc_questions").DOC_QA[::2]; off = load("dev_offtopic").OFFTOPIC
    pos = np.array([top_score(q) for q, *_ in qa]); neg = np.array([top_score(q) for q in off])
    grid = np.arange(-12, 6, 0.25); best = max(grid, key=lambda t: ((pos >= t).mean() + (neg < t).mean()) / 2 - 1e-6 * abs(t))
    ok = [t for t in grid if (pos >= t).all() and (neg < t).all()]
    if ok:
        best = (min(ok) + max(ok)) / 2   # the middle of the gap that separates the two groups
    out = {"threshold": float(best), "dev_answerable_n": len(pos), "dev_offtopic_n": len(neg), "dev_answerable_accepted": float((pos >= best).mean()), "dev_offtopic_rejected": float((neg < best).mean()),
           "answerable_scores": sorted(np.round(pos, 2).tolist()), "offtopic_scores": sorted(np.round(neg, 2).tolist())}
    (ROOT / "data_platform/rag/abstain.json").write_text(json.dumps(out, indent=1), encoding="utf-8"); print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
