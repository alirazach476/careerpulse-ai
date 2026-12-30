"""Administration and monitoring. Administrators only (some read-only monitoring pages are open to researchers). Secrets are never returned: configuration shows only whether a variable is set."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .. import appdb, db, metrics, service
from .. import security as S

ROOT = Path(__file__).resolve().parents[4]
router = APIRouter(prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(S.limit("default"))])


def _json(p: str) -> dict | None:
    f = ROOT / p
    return json.loads(f.read_text("utf-8")) if f.exists() else None


@router.get("/pipelines")
def pipelines(u: S.ResearcherUp) -> dict[str, Any]:
    from ingestion.core.registry import load_registry
    src = [{"source_id": s.source_id, "name": s.name, "method": s.collection_method, "permission_status": s.permission_status, "permission_notes": s.permission_notes[:300], "connector": s.connector,
            "attribution": s.attribution, "min_hours_between_runs": s.min_hours_between_runs, "verified_on": s.verified_on} for s in load_registry(ROOT / "configs/sources.yaml").values()]
    rr = _json("data_platform/dbt/target/run_results.json"); dags = sorted(p.name for p in (ROOT / "data_platform/airflow/dags").glob("*.py") if not p.name.startswith("careerpulse_common"))
    man = _json("data_platform/dbt/target/manifest.json")
    res = [r["status"] for r in (rr or {}).get("results", [])]
    return {"sources": src, "datasets": service.quality()["datasets"], "last_loads": db.rows("SELECT dataset, max(loaded_at) AS loaded_at, sum(rows_rejected)::int AS rows_rejected FROM raw.master_loads GROUP BY dataset ORDER BY 2 DESC LIMIT 40"),
            "dbt": {"generated_at": (rr or {}).get("metadata", {}).get("generated_at"), "elapsed_seconds": (rr or {}).get("elapsed_time"), "models_and_tests": len(res), "statuses": {s: res.count(s) for s in set(res)}},
            "lineage": {"models": sum(1 for k in (man or {}).get("nodes", {}) if k.startswith("model.")), "tests": sum(1 for k in (man or {}).get("nodes", {}) if k.startswith("test.")), "sources": len((man or {}).get("sources", {}))},
            "airflow": {"dag_files": dags, "note": "The Airflow web page is not queried from here; this lists the DAG files."},
            "duplicates": _json("reports/nlp/dedup_eval.json") and {"available": True}, "notes": ["Throughput is not recorded per run in this build."]}


@router.get("/models")
def models(u: S.ResearcherUp) -> dict[str, Any]:
    from mlflow.tracking import MlflowClient
    uri = f"sqlite:///{(ROOT / 'mlruns/mlflow.db').as_posix()}"; out = []
    try:
        c = MlflowClient(tracking_uri=uri, registry_uri=uri)
        for m in c.search_registered_models():
            for v in c.search_model_versions(f"name='{m.name}'"):
                run = c.get_run(v.run_id) if v.run_id else None
                out.append({"name": m.name, "version": v.version, "created": v.creation_timestamp, "metrics": {k: round(x, 4) for k, x in (run.data.metrics.items() if run else [])} })
    except Exception as e:  # noqa: BLE001
        out = [{"error": f"MLflow registry could not be read: {type(e).__name__}"}]
    from data_platform.ml import serve
    return {"registered": out, "drift": serve.report("drift_report"), "latency": {k: v for k, v in metrics.summary()["groups"].items() if k in ("predict", "copilot", "agent", "assistant")}}


@router.get("/data-quality")
def data_quality(u: S.ResearcherUp) -> dict[str, Any]:
    rr = _json("data_platform/dbt/target/run_results.json")
    failed = [{"id": r["unique_id"], "status": r["status"], "message": (r.get("message") or "")[:160]} for r in (rr or {}).get("results", []) if r["status"] not in ("pass", "success")]
    return {**service.quality(), "dbt_not_passing": failed, "failed_record_review": {"note": "Rows rejected while loading are counted per dataset above. Rejected rows are kept in data/silver_master quarantine files and are not shown here."}}


@router.get("/ai-monitoring")
def ai_monitoring(u: S.ResearcherUp) -> dict[str, Any]:
    rag, ag = _json("reports/rag/rag_eval.json"), _json("reports/agents/agent_eval.json")
    return {"retrieval": rag and {"documents_hit_at_10": {k: v["hit_at_10"] for k, v in rag["retrieval_doc_qa"].items()}, "job_search_precision_at_5": {k: v["precision_at_5"] for k, v in rag["retrieval_job_search"].items()}},
            "copilot": rag and {"numbers_correct": rag["end_to_end"]["stats"]["answer_correct"], "unanswerable_refused": rag["end_to_end"]["abstention"]["abstained_correctly"]},
            "agents": ag and {"task_completion": ag["task_completion"], "agent_selection": ag["agent_selection_exact"], "latency": ag["latency_seconds"]},
            "tokens_and_cost": {"language_model_tokens": 0, "cost_usd": 0.0, "note": "No language model or paid AI service is used."}, "live_requests": metrics.summary(),
            "note": "Evaluation numbers come from hand-made benchmarks (see the methodology page). Live counters reset when the API restarts."}


class UserPatch(BaseModel):
    role: Literal["candidate", "researcher", "administrator"] | None = None
    disabled: bool | None = None


@router.get("/users")
def users(u: S.Admin) -> dict[str, Any]:
    return {"items": appdb.run("SELECT user_id, email, role, email_verified, disabled, created_at FROM app.account ORDER BY user_id")}


@router.patch("/users/{user_id}")
def patch_user(user_id: int, p: UserPatch, request: Request, u: S.Admin) -> dict:
    if user_id == u.id and (p.disabled or (p.role and p.role != "administrator")): raise HTTPException(409, "You cannot lock yourself out. Ask another administrator.")
    if p.role: appdb.run("UPDATE app.account SET role=%s WHERE user_id=%s", (p.role, user_id), "none")
    if p.disabled is not None:
        appdb.run("UPDATE app.account SET disabled=%s WHERE user_id=%s", (p.disabled, user_id), "none")
        if p.disabled: appdb.run("DELETE FROM app.session WHERE user_id=%s", (user_id,), "none")
    S.audit("admin_user_change", u.id, str(user_id), S.client_ip(request), **p.model_dump(exclude_none=True))
    return {"status": "updated"}


@router.get("/audit")
def audit_log(u: S.Admin, limit: int = 200) -> dict[str, Any]:
    return {"items": appdb.run("SELECT a.audit_id, a.at, a.user_id, c.email, a.action, a.target, a.ip, a.detail FROM app.audit a LEFT JOIN app.account c USING (user_id) ORDER BY a.audit_id DESC LIMIT %s", (min(limit, 500),))}


@router.get("/config")
def config(u: S.Admin) -> dict[str, Any]:
    names = ["DATABASE_URL", "RESUME_KEY", "APP_ENV", "INGEST_USER_AGENT", "ADZUNA_APP_ID", "ADZUNA_APP_KEY", "AIRFLOW_SECRET_KEY"]
    return {"environment": {n: ("set" if os.environ.get(n) else "not set") for n in names}, "app_env": os.environ.get("APP_ENV", "development"),
            "limits": {"rate_limits_per_ip": S.LIMITS, "session_days": S.SESSION_DAYS, "login_lockout": f"{S.MAX_FAILS} failures, {S.LOCK_MINUTES} minutes"}, "note": "Values of secrets are never shown."}


@router.get("/skill-taxonomy")
def taxonomy(u: S.Admin) -> dict[str, Any]:
    return {"skills": db.rows("SELECT skill_id, name, category, often_boilerplate FROM nlp.skill ORDER BY category, name"), "note": "Read-only here. The taxonomy is edited in data_platform/nlp/taxonomy.py and reloaded by the NLP pipeline."}
