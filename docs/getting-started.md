# Getting started and command reference

Job-market intelligence platform. **Current state: Phases 0 to 5 (sources, data collection, data engineering, analytics, text reading, machine learning).** The assistant and user accounts are later phases; see `docs/PROGRESS.md`.

## What works today
| Part | Where |
|---|---|
| Collection from 11 approved job feeds | `ingestion/`, `configs/sources.yaml` |
| Master job list: 1,593,834 rows from 54 files (1,334,965 real ads, 258,869 AI-written profiles that are labelled) | `scripts/`, `reports/all_jobs/` |
| Cleaning to typed Parquet, rejects kept apart | `data_platform/master/`, `data/silver_master/` |
| PostgreSQL warehouse | `data_platform/warehouse/` |
| Reports and quality tests (dbt) | `data_platform/dbt/` |
| Scheduled workflows (Airflow) | `data_platform/airflow/dags/` |
| Job field and level read from titles, statistics | `data_platform/analytics/`, `reports/research/findings.json` |
| Skills, role names, meaning vectors and repeated ads read from the ad text | `data_platform/nlp/`, `reports/nlp/` |
| Pay estimate, job field and seniority classifiers, recommendation baseline, forecast check, role clusters, records to review, drift check, MLflow | `data_platform/ml/`, `reports/ml/`, `docs/model_cards/` |
| Document and ad search (pgvector), approved SQL tools, Career Copilot (no language model), evaluation | `data_platform/rag/`, `reports/rag/`, `docs/model_cards/career_copilot.md` |
| Agents (LangGraph supervisor, typed tools, validation, approval step; no language model) | `data_platform/agents/`, `reports/agents/`, `docs/architecture/06_agents.md` |
| Notebooks: data exploration, statistical analysis, text reading | `notebooks/` |
| Accounts, resumes, matching, jobs, admin: API (FastAPI) and pages | `apps/backend/`, `data_platform/resume/`, `docs/architecture/07_app.md` |
| Web application (Next.js, about 25 pages) | `apps/frontend/` |

Design and meaning of the numbers: `docs/architecture/01_warehouse.md` and `docs/architecture/02_analytics.md` and `docs/architecture/03_nlp.md` and `docs/architecture/04_ml.md` and `docs/architecture/05_rag.md` and `docs/architecture/06_agents.md` and `docs/architecture/07_app.md`.

## Quick start (Windows, Docker Desktop running)
```
python -m venv .venv && .venv\Scripts\pip install -e ".[dev]"
copy .env.example .env                                # then set the passwords
docker compose --profile db up -d                     # database only, 127.0.0.1:5433
.venv\Scripts\python -m alembic upgrade head

.venv\Scripts\python -m data_platform.rag.ingest all     # build the search index (about 45 min for the ads)
.venv\Scripts\python -m data_platform.rag.evaluate       # measure search and Copilot
.venv\Scripts\python -m data_platform.agents.evaluate    # measure the agent system
.venv\Scripts\python -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000   # API (needs RESUME_KEY in .env)
cd apps\frontend && npm install && npm run build && npm run start     # web app on http://127.0.0.1:3000
.venv\Scripts\python -m apps.backend.app.cli make-admin you@example.com   # after registering in the app
.venv\Scripts\python -m ingestion.run                 # live feeds -> bronze/silver
.venv\Scripts\python -m data_platform.warehouse.load  # live feeds -> warehouse

.venv\Scripts\python -m data_platform.master.silver   # master list -> Parquet
.venv\Scripts\python -m data_platform.master.load     # master list -> warehouse
bash scripts/dbt.sh build                             # reports and quality tests (Git Bash)

.venv\Scripts\python -m data_platform.analytics.titles    # job field and level from titles
bash scripts/dbt.sh build --select path:models/analytics # dashboard tables
.venv\Scripts\python -m data_platform.analytics.research  # statistics

.venv\Scripts\python -m data_platform.nlp.run        # skills from ad text (30 min)
.venv\Scripts\python -m data_platform.nlp.roles      # role names from titles
.venv\Scripts\python -m data_platform.nlp.embed roles # meaning vectors (GPU helps)
.venv\Scripts\python -m data_platform.nlp.embed ads   # about 2 hours on a small GPU
.venv\Scripts\python -m data_platform.nlp.dedup       # repeated ads
.venv\Scripts\python -m data_platform.nlp.load        # all NLP parts into the warehouse

.venv\Scripts\python -m data_platform.ml.salary       # pay model (needs the ml extras: pip install -e ".[ml]")
.venv\Scripts\python -m data_platform.ml.classify     # job field and seniority models (20 min)
.venv\Scripts\python -m data_platform.ml.forecast     # forecast check (refuses when data is too short)
.venv\Scripts\python -m data_platform.ml.recommend    # recommendation baseline
.venv\Scripts\python -m data_platform.ml.cluster      # role clusters
.venv\Scripts\python -m data_platform.ml.anomaly      # records to review
.venv\Scripts\python -m data_platform.ml.drift        # has the data changed since training?
mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db

docker compose --profile db --profile airflow up -d   # adds Airflow, http://127.0.0.1:8088, user admin
.venv\Scripts\python -m pytest -q
```
### Open the dashboard
The database must be running. Use two terminals:
```
.venv\Scripts\python -m uvicorn apps.backend.app.main:app --port 8000   # API, documentation at http://127.0.0.1:8000/docs
cd apps\frontend && npm install && npm run build && npm run start         # dashboard at http://127.0.0.1:3000
```
Rebuild the notebooks with `.venv\Scripts\python scripts\build_notebooks.py` (needs `pip install -e ".[notebooks]"`).

Airflow password: `AIRFLOW_ADMIN_PASSWORD` in `.env`. Both workflows start paused; switch them on in the web page.

## Source policy
`configs/sources.yaml` is the registry. A source runs only if `permission_status: approved` and a connector exists. Rozee.pk, Mustakbil and LinkedIn/Indeed are **blocked**. Required attributions are stored on each record.

Test fixtures in `tests/fixtures/` are **synthetic** and labeled as such.

## Production tooling (Phase 9)
- Browser tests: `python -m pytest tests/e2e -q` (API :8000 and web :3000 running).
- Benchmark: `python scripts/ops/benchmark.py http://127.0.0.1:8001 15`.
- Containers: `docker compose --profile app up -d` (needs `RESUME_KEY` in `.env`; run `docker compose --profile app run --rm api alembic upgrade head` first).
- Metrics: `GET /metrics` (admin session or `Authorization: Bearer $METRICS_TOKEN`).
- Details: `docs/ops/` (security review, runbook, deployment, monitoring, performance, testing). The app is not deployed.
