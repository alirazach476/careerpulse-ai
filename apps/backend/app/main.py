"""CareerPulse API. Start: .venv\\Scripts\\python -m uvicorn apps.backend.app.main:app --port 8000   (docs at /docs)"""
from __future__ import annotations

import os
import secrets
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psycopg
import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from psycopg_pool import PoolTimeout

from . import appdb, db, metrics
from . import security as sec
from .routers import (
    admin,
    agent,
    analytics,
    assistant,
    auth,
    career,
    copilot,
    graph,
    interviews,
    jobs,
    me,
    methodology,
    predict,
    reports,
    resumes,
    roadmaps,
)

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.open_pool()
    appdb.open_pool()
    try:
        resumes.purge_expired()
    except Exception:  # noqa: BLE001 - tables may not exist yet
        pass
    import threading

    def warm() -> None:   # load the matching pool in the background so the first recommendation is not slow
        from data_platform.resume import match
        for c in [x.strip() for x in os.environ.get("PREWARM_COUNTRIES", "United States").split(",") if x.strip()]:
            try: match.pool(c)
            except Exception: pass  # noqa: BLE001,S110 - warming is optional
    threading.Thread(target=warm, daemon=True).start()
    yield
    appdb.close_pool()
    db.close_pool()


app = FastAPI(title="CareerPulse API", version="0.8.0", lifespan=lifespan,
              description="Read-only counts of job advertisements collected by CareerPulse. They describe the ads we hold, not the whole job market.")
app.include_router(analytics.router)
app.include_router(predict.router)
app.include_router(copilot.router)
app.include_router(agent.router)
app.include_router(auth.router)
app.include_router(resumes.router)
app.include_router(jobs.router)
app.include_router(me.router)
app.include_router(career.router)
app.include_router(assistant.router)
app.include_router(reports.router)
app.include_router(admin.router)
app.include_router(interviews.router)
app.include_router(methodology.router)
app.include_router(roadmaps.router)
app.include_router(graph.router)


@app.middleware("http")
async def trace(request: Request, call_next):  # noqa: ANN001, ANN201
    rid, t0 = uuid.uuid4().hex[:12], time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    sec.security_headers(response)
    metrics.record(request.url.path, response.status_code, (time.perf_counter() - t0) * 1000, getattr(request.scope.get("route"), "path", None))
    log.info("request", id=rid, path=request.url.path, status=response.status_code, ms=round((time.perf_counter() - t0) * 1000))
    return response


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(PoolTimeout)
async def database_down(_: Request, e: Exception) -> JSONResponse:
    log.error("database_unavailable", error=type(e).__name__)
    return JSONResponse({"detail": "The database is not reachable. Start it with: docker compose --profile db up -d"}, 503)


@app.exception_handler(psycopg.errors.QueryCanceled)
async def too_slow(_: Request, e: Exception) -> JSONResponse:
    log.warning("query_cancelled")
    return JSONResponse({"detail": "That search took too long. Add a country or other filter and try again."}, 504)


@app.exception_handler(psycopg.errors.UndefinedTable)
async def not_built(_: Request, e: Exception) -> JSONResponse:
    log.error("reports_missing", error=str(e).splitlines()[0])
    return JSONResponse({"detail": "The report tables are not built yet. Run: bash scripts/dbt.sh build"}, 503)


@app.get("/healthz", tags=["health"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz", tags=["health"])
def readyz() -> dict[str, str]:
    db.one("SELECT 1 AS x FROM marts.mart_ad_cube LIMIT 1")
    return {"status": "ready"}


@app.get("/metrics", tags=["health"], include_in_schema=False)
def prometheus_metrics(request: Request) -> Response:
    """For a Prometheus scraper or an administrator. Needs `Authorization: Bearer $METRICS_TOKEN` (when that variable is set) or an administrator session."""
    tok = os.environ.get("METRICS_TOKEN"); auth = request.headers.get("authorization", "")
    if not (tok and secrets.compare_digest(auth, f"Bearer {tok}")):
        u = sec.current_user(request)
        if not u or u["role"] != "administrator": raise HTTPException(401, "Administrator session or metrics token needed.")
    extra: dict[str, float] = {}
    try:
        db.one("SELECT 1 AS x"); extra["careerpulse_database_up"] = 1
    except Exception: extra["careerpulse_database_up"] = 0  # noqa: BLE001
    try:
        r = appdb.run("SELECT (SELECT count(*) FROM app.account) AS accounts, (SELECT count(*) FROM app.resume) AS resumes", None, "one")
        extra["careerpulse_accounts"] = r["accounts"]; extra["careerpulse_resumes_stored"] = r["resumes"]
    except Exception: pass  # noqa: BLE001,S110
    try: extra["careerpulse_last_load_age_hours"] = round(float(db.one("SELECT extract(epoch FROM now() - max(loaded_at)) / 3600 AS h FROM raw.master_loads")["h"]), 1)
    except Exception: pass  # noqa: BLE001,S110
    return Response(metrics.prometheus(extra), media_type="text/plain; version=0.0.4")
