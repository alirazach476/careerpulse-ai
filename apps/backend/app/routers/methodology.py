"""Public numbers for the methodology page, read from the evaluation report files (nothing typed in by hand)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

from data_platform.ml import serve

from .. import service

ROOT = Path(__file__).resolve().parents[4]
router = APIRouter(prefix="/api/v1", tags=["methodology"])


def _j(p: str) -> dict | None:
    f = ROOT / p
    return json.loads(f.read_text("utf-8")) if f.exists() else None


@router.get("/methodology")
def methodology() -> dict[str, Any]:
    from ingestion.core.registry import load_registry
    reg = load_registry(ROOT / "configs/sources.yaml")
    status: dict[str, int] = {}
    for s in reg.values(): status[s.permission_status] = status.get(s.permission_status, 0) + 1
    sal, cls, fc, rec = (serve.report(n) for n in ("salary_eval", "classification_eval", "forecast_eval", "recommendation_eval"))
    nlp = _j("reports/nlp/skill_extraction_eval.json"); rag, ag, fresh = _j("reports/rag/rag_eval.json"), _j("reports/agents/agent_eval.json"), _j("reports/rag/rag_eval_fresh.json")
    held = next((x for x in (nlp or {}).get("results", []) if x["method"] == "dictionary" and x["set"].startswith("B") and x["min_confidence"] == 0.6), None)
    best = sal["models"]["lightgbm (tuned, 40 Optuna trials)"] if sal else None
    return {
        "sources": {"registered": len(reg), "by_permission_status": status, "rule": "Only sources marked approved are collected. Public availability is not treated as permission."},
        "skill_reading": held and {"set": held["set"], "precision": held["precision"], "recall": held["recall"], "note": "measured on ads held out from tuning"},
        "salary_model": best and {"mae_usd": best["mae_usd"], "r2": best["r2_usd"], "range_coverage_80": sal["interval_80"]["calibrated_coverage_test"], "scope": "United States, advertised pay in USD"},
        "job_field_classifier": cls and {"macro_f1": cls["job_field"]["models"]["linear SVM, balanced classes (tuned C)"]["macro_f1"]},
        "forecast": fc and {"publishable": fc["publishable"], "reasons": fc["reasons_not_publishable"]},
        "recommendation_baseline": rec and {"note": "content-based baseline; no click data exists to learn from"},
        "search": rag and {"document_questions_hit_at_10": {k: v["hit_at_10"] for k, v in rag["retrieval_doc_qa"].items()}, "numeric_questions_correct": rag["end_to_end"]["stats"]["answer_correct"], "untuned_numeric_correct": fresh and fresh["end_to_end"]["stats"]["answer_correct"]},
        "agents": ag and {"tasks": ag["task_completion"]["of"], "passed": ag["task_completion"]["passed"], "note": "self-written benchmark, fixed after a first run; see the documentation"},
        "matching_weights": (lambda m0, m2: m2 and {"status": "not validated against hiring or user relevance: no such outcome data exists", "synthetic_check": {"profiles": m2["profiles"], "n": m2["n_profiles"], "skill_coverage_shrink": m2["req_shrink"],
            "source_ad_in_top20_default": m2["variants"]["default 45/25/15/10"]["source_ad_in_top20"], "same_check_without_shrink": m0 and m0["variants"]["default 45/25/15/10"]["source_ad_in_top20"], "caveat": "circular for skills and the source ads were chosen with 4 or more named skills, which favours the shrink; it shows a defect was fixed, not that rankings are right"},
            "real_user_judgments": m2["real_user_judgments"]})(_j("reports/resume/matching_eval_shrink0.json"), _j("reports/resume/matching_eval_shrink2.json")),
        "no_language_model": "No language model is connected. Answers are built from database queries and quotes, so no text is generated and nothing is invented.",
        "coverage": service.COVERAGE, "privacy": ["Resumes are stored encrypted, only for the account that uploaded them, and are never added to a search index.", "You can delete a resume, or the whole account with its data, at any time.",
                                                  "Passwords are hashed. Email is sent only if the server has an SMTP server configured; none is sent otherwise."],
    }
