# CareerPulse AI - Feasibility, Architecture and Plan (Phase 0)

Status date: 2026-12-22. Everything marked **verified** was observed by running code or requests on this machine.

## 1. Feasibility assessment

| Area | Verdict | Evidence / reason |
|---|---|---|
| Data acquisition (global/remote) | **Feasible** | 5 official, unauthenticated APIs responded HTTP 200 and were ingested (see Phase 1 report). |
| Data acquisition (Pakistan on-site) | **High risk** | Rozee.pk returns HTTP 403 to automated clients (no scraping). Remotive/Jobicy are remote-only. 0 of 671 collected jobs mention Pakistan. Needs a permission/partnership or licensed dataset. |
| Scale target 100k-500k jobs | **Not reachable with current sources** | Today's verified yield: ~670 jobs from 4 sources (Remotive's whole feed is only 13 jobs). Reaching 100k+ needs hundreds of employer boards and/or a licensed historical dataset. Treat as a stretch goal. |
| Salary modelling | **Conditional** | Disclosure varies widely: Ashby 61/61, Lever 10/329, Greenhouse 0/231, Jobicy 0/50 (biased toward few employers). Model only after enough labelled rows exist. |
| Forecasting | **Not yet** | Needs weeks-months of repeated daily snapshots. Collection starts now; forecasts stay suppressed until sufficient history. |
| Local hardware (i7, 16 GB, T1000 4 GB) | **Fine for core** | Parquet + DuckDB/Polars, MiniLM-class embeddings, hosted LLM API. No local LLMs, Spark, Kafka, K8s. |
| Full spec (19 pages, 11 agents, 8 models) | **Multi-month** | Delivered incrementally by phase; each phase gated on verification. |

## 2. Architecture (modular monolith + workers)

Sources -> Connectors (httpx, throttled, retry) -> Bronze (raw JSONL.gz, immutable, partitioned source/date/run)
-> Validation (Pydantic; invalid -> quarantine) -> Silver (Parquet) -> [Phase 2] Postgres star schema + dbt + Airflow
-> [Phase 4] NLP enrichment + pgvector -> [Phase 5] ML -> [Phase 6/7] RAG + LangGraph agents -> FastAPI -> Next.js.

## 3. Stack
- **Core:** Python 3.12, httpx, Pydantic v2, PyArrow/Parquet, PostgreSQL + pgvector, DuckDB/Polars, dbt-postgres, Airflow, FastAPI, SQLAlchemy/Alembic, Redis, MLflow, Next.js + TS + Tailwind + shadcn/ui + ECharts, Docker Compose (profiles).
- **Optional later:** Spark, Kafka, Qdrant, graph DB, GraphRAG, learning-to-rank.

## 4. Source investigation (see configs/sources.yaml - the machine-enforced registry)
| Source | Status | Notes |
|---|---|---|
| Remotive | approved + conditions | <=~4 calls/day, backlink + attribution, no resubmission to job aggregators. Enforced via `min_hours_between_runs`. |
| Jobicy | approved + conditions | Credit + apply links must use feed URL. Legacy v2 deprecated; unified `/api/jobs` used. |
| Greenhouse / Lever / Ashby | approved per listed board | Employer-published public APIs. Boards are an explicit allow-list. |
| Adzuna | pending | Needs project owner's API key/terms acceptance; Pakistan coverage unverified. |
| Rozee.pk | **blocked** | 403 to automated access. Request written permission. |
| Mustakbil | unverified | Terms/robots not reviewed; not runnable. |
| LinkedIn / Indeed | **blocked** | Policy. |
| O*NET / ESCO / ILOSTAT / World Bank | pending | Reference/macro data for Phase 2-4; check licences first. |

The runner **refuses** any source that is not `approved` with an implemented connector.

## 5. Ingestion strategy
Config-driven registry -> permission gate -> rate-limit gate -> fetch -> normalise/validate -> change detection by
content hash (unchanged records are not reprocessed) -> bronze/silver/quarantine -> checkpoint state written only
after files succeed -> manifest (audit trail) per run. A failing source or board never stops the others.

## 6-12. Later-phase plans (condensed; detailed designs written when each phase starts)
- **Warehouse (Phase 2):** star schema exactly as in the spec; grain documented per fact; Alembic migrations; dbt staging/intermediate/marts.
- **NLP (Phase 4):** dictionary/regex baseline vs spaCy rules vs transformer on a hand-labelled sample of >=300 ads; evaluation reports precision/recall/F1 with evidence spans.
- **Dedup:** exact -> blocking -> RapidFuzz/MinHash -> embeddings; evaluated on manually labelled pairs.
- **ML:** every model has a naive baseline, chronological splits, MLflow tracking; no model is published without a measured metric; salary/forecast suppressed on insufficient data.
- **RAG/Agents:** hybrid retrieval (pgvector + FTS + RRF), read-only parameterised SQL tools, LangGraph supervisor with budgets, checkpoints, human approval; prompt-injection tests treat scraped text as untrusted.
- **Frontend:** pages 1-19 prioritised: Market overview, Job explorer, Skills, Salary, Methodology first.

## 13. Phases and acceptance criteria
As in the project brief (Phase 0-10, section 39 acceptance criteria). This file is updated, not replaced, as phases complete.

## 14. Hardware / cost
All Phase 1-3 work is free and local. Paid items (hosted LLM, managed Postgres, Vercel) are deferred and need explicit approval.

## 15. Key risks
1. **Pakistan coverage** (high) - mitigate: permission requests, licensed/open datasets (verify licence), employer boards with PK offices, clearly show coverage limits.
2. **Volume** (high) - mitigate: expand employer-board list, honest scale reporting.
3. **Source terms drift** (medium) - `verified_on` dates, periodic re-verification, kill-switch via `permission_status`.
4. **Salary/forecast data insufficiency** (medium) - suppression rules, disclosed-vs-predicted separation.
5. **Scope** (high) - phase gating; no placeholder features.
