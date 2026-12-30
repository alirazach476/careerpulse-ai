"""Model endpoints: pay estimate, model guesses for job field and level, model list, forecast status, drift report.
Every answer is labelled as an estimate or a model guess, and a model that has no right to answer says so and why."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from data_platform.ml import serve

from .. import db

router = APIRouter(prefix="/api/v1", tags=["models"])
LEVELS = Literal["Not stated", "Intern or trainee", "Entry level", "Senior", "Manager or lead", "Director or executive"]


class SalaryRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    job_field: str = Field(max_length=80)
    job_level: LEVELS = "Not stated"
    work_mode: Literal["Not stated", "Remote", "Hybrid"] = "Not stated"
    employment_type: Literal["full_time", "part_time", "contract", "internship", "temporary", "other", "unknown"] = "full_time"
    us_state: str = Field(default="unknown", max_length=40)
    skills: list[str] = Field(default_factory=list, max_length=60)


class TextRequest(BaseModel):
    text: str = Field(min_length=40, max_length=20000, description="the ad description (not the title)")


@router.post("/predict/salary")
@router.post("/predictions/salary")
def predict_salary(req: SalaryRequest) -> dict[str, Any]:
    if db._pool is None:  # noqa: SLF001
        raise HTTPException(503, "database pool not open")
    with db._pool.connection() as conn:  # noqa: SLF001
        return serve.estimate_salary(req.model_dump(), conn)


@router.post("/predict/classify")
def predict_classify(req: TextRequest) -> dict[str, Any]:
    out = serve.classify_text(req.text)
    if "error" in out:
        raise HTTPException(503, out["error"])
    return out


@router.get("/models")
def models() -> dict[str, Any]:
    sal, cls, fc, rec = (serve.report(n) for n in ("salary_eval", "classification_eval", "forecast_eval", "recommendation_eval"))
    best = sal["models"]["lightgbm (tuned, 40 Optuna trials)"] if sal else None
    return {"models": [
        {"name": "salary_us_usd", "available": serve.salary_bundle() is not None, "test_mae_usd": best and best["mae_usd"], "test_r2": best and best["r2_usd"], "range_coverage_80": sal and sal["interval_80"]["calibrated_coverage_test"], "card": "docs/model_cards/salary_us_usd.md"},
        {"name": "job_field_classifier", "available": serve.classifier_bundle() is not None, "test_macro_f1": cls and cls["job_field"]["models"]["linear SVM, balanced classes (tuned C)"]["macro_f1"], "labels": "model_inferred"},
        {"name": "job_level_classifier", "available": serve.classifier_bundle() is not None, "test_macro_f1": cls and cls["job_level"]["models"]["linear SVM, balanced classes (tuned C)"]["macro_f1"], "labels": "model_inferred"},
        {"name": "skill_demand_forecast", "available": bool(fc and fc["publishable"]), "reasons": fc and fc["reasons_not_publishable"]},
        {"name": "job_recommendation_baseline", "available": rec is not None, "note": "baseline; not served"}]}


@router.get("/forecasts/skills")
def forecasts_skills() -> dict[str, Any]:
    fc = serve.report("forecast_eval"); bay = serve.report("forecast_bayes_eval")
    if not fc or not fc["publishable"]:
        return {"available": False, "forecasts": [], "reasons": (fc or {}).get("reasons_not_publishable", ["forecast check has not been run"]),
                "bayesian_check": ({"publishable": bay["publishable"], "mase_vs_naive_ratio": bay["mase_vs_naive_ratio"], "reasons": bay["reasons_not_publishable"],
                                    "interval_80_coverage": bay["backtest_one_month_ahead"][bay["best_bayesian_version"]]["interval_80_coverage"], "naive_interval_80_coverage": bay["backtest_one_month_ahead"]["naive"]["interval_80_coverage"]} if bay else None),
                "detail": "No forecast is shown: the history is too short and its volume follows how much we collected."}
    return {"available": False, "forecasts": [], "reasons": ["forecast serving is not implemented"]}


@router.get("/monitoring/drift")
def drift() -> dict[str, Any]:
    d = serve.report("drift_report")
    if d is None:
        raise HTTPException(404, "no drift report yet; run python -m data_platform.ml.drift")
    return d
