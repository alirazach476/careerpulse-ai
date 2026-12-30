<div align="center">

# CareerPulse AI

**Job-market intelligence, career roadmaps and resume matching, built only on real job ads.**

[![CI](https://github.com/alirazach476/careerpulse-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/alirazach476/careerpulse-ai/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js_16-000000?logo=nextdotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_+_pgvector-4169E1?logo=postgresql&logoColor=white)
![ECharts](https://img.shields.io/badge/Apache_ECharts-AA344D?logo=apacheecharts&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

<img src="docs/images/overview.png" alt="CareerPulse AI market overview dashboard" width="900">

</div>

CareerPulse AI turns hundreds of thousands of collected job advertisements into counts of skills, pay and places. It then shows what employers ask for in every job field and common role, finds open jobs that fit a resume, and answers questions through a Copilot that quotes its sources. Every number comes from a database query. Nothing is invented, and every limit is printed next to the chart it affects.

> **Status:** a complete full-stack project, run and tested locally. It is **not hosted**: this repository is the deliverable. The job data is not included (see [Data](#data-and-honesty-rules)); the screenshots below come from the running application.

## Highlights

| | |
|---|---|
| **Market dashboards** | Treemap, level mix, a Sankey from job field to level to work mode, monthly posting history, skill heat map, pay box plots with 10th to 90th percentile whiskers, a world map of ads by country. KPI tiles are compared with a real reference, for example a filtered share against the share across all ads. |
| **Career roadmaps** | For every job field and 250+ common roles: the skills ads ask for, grouped into foundation, core and specialist bands, with a skill network, levels, countries, employers and median stated pay. |
| **Job explorer** | Keyword and meaning (semantic) search, filters for place, level, work mode, stated pay and skill, and a full-size detail window for every job. |
| **Resume matching** | Upload a resume (PDF, DOCX, TXT, scans by OCR), correct what was read, and get ranked jobs with matched and missing skills. A compatibility score is never presented as a chance of being hired. |
| **Career Copilot** | A multi-agent system with approved SQL tools, retrieval over ads and documents, citations and an approval step. No language model is used, so it says "I cannot answer that" instead of guessing. |
| **Career graph** | Which roles ask for alike skills (with the skills to add when moving between them), which skills go together, and a map of roles joined by similar skill profiles. Not observed career moves; the page says so. The Copilot answers the same questions ("what goes with Python?") without a language model. |
| **Company comparison** | Up to four employers side by side on a radar chart and a skill table. |
| **Interview preparation** | Practice topics built from real skills in the ads, with a rule-based answer check. |
| **Operations** | Admin dashboard for pipelines, models and live latency; Prometheus metrics; audit log; role-based access. |

## Gallery

<table>
<tr>
<td width="50%"><img src="docs/images/roadmap.png" alt="Career roadmap for Data and AI"><br><sub><b>Career roadmaps</b>: skills by stage, counted from real ads</sub></td>
<td width="50%"><img src="docs/images/pay.png" alt="Pay box plots"><br><sub><b>Pay</b>: stated yearly pay, box plots by level and field</sub></td>
</tr>
<tr>
<td><img src="docs/images/job-popup.png" alt="Job detail window"><br><sub><b>Job details</b> in a full-size window on the same page</sub></td>
<td><img src="docs/images/copilot.png" alt="Career Copilot answer"><br><sub><b>Career Copilot</b>: structured answers with their evidence</sub></td>
</tr>
<tr>
<td><img src="docs/images/compare.png" alt="Company comparison"><br><sub><b>Compare companies</b></sub></td>
<td><img src="docs/images/skills.png" alt="Skills page with skill network"><br><sub><b>Skills</b>: demand, heat map and the skill network</sub></td>
</tr>
<tr>
<td><img src="docs/images/career-graph.png" alt="Career graph"><br><sub><b>Career graph</b>: roles with alike skill profiles</sub></td>
<td><img src="docs/images/overview-dark.png" alt="Dark theme"><br><sub><b>Dark theme</b> and the same charts</sub></td>
</tr>
</table>

<p align="center"><img src="docs/images/mobile.png" alt="Mobile layout" width="280"><br><sub>Responsive down to phone width</sub></p>

## Architecture

```mermaid
flowchart LR
  subgraph Sources
    A1[Approved APIs and open data]:::s
    A2[Permitted career pages]:::s
  end
  A1 & A2 --> B[Ingestion<br/>permission registry, rate limits]
  B --> C[(Bronze / Silver<br/>Parquet)]
  C --> D[(PostgreSQL warehouse<br/>+ pgvector)]
  D --> E[dbt models and tests]
  D --> F[NLP: skills, roles,<br/>embeddings, de-duplication]
  F --> D
  D --> G[ML: pay model, classifiers,<br/>clusters, drift, MLflow]
  D --> H[FastAPI<br/>auth, analytics, jobs, resumes,<br/>roadmaps, Copilot agents]
  G --> H
  H --> I[Next.js 16 web app<br/>ECharts, TanStack]
  J[Airflow DAGs] -.schedules.-> B & E & F
  classDef s fill:#eef,stroke:#88a
```

## Tech stack

- **Backend:** Python 3.12, FastAPI, psycopg 3 with connection pools, Alembic migrations, scrypt password hashing, Fernet-encrypted resumes.
- **Data:** PostgreSQL 16 with pgvector, dbt, Parquet, Apache Airflow.
- **NLP and ML:** rule-based skill reading, sentence embeddings, LightGBM / CatBoost pay model, MLflow tracking, LangGraph agent supervisor.
- **Frontend:** Next.js 16, React 19, TypeScript, Tailwind CSS 4, TanStack Query and Table, Apache ECharts.
- **Quality:** pytest (unit, integration), Playwright end-to-end with axe-core accessibility checks, Ruff, mypy, ESLint, bandit, pip-audit.
- **Delivery:** multi-stage Dockerfiles, Docker Compose profiles, GitHub Actions CI.

## Data and honesty rules

These rules shaped every part of the project:

- **Real data only.** No invented jobs, salaries, companies or metrics. Synthetic or AI-written rows are labelled and never counted.
- **Permission first.** Sources are collected only when an official API, open licence or clear permission exists. LinkedIn, Indeed and Glassdoor are not scraped. Sources without permission are marked "permission required" and left alone. Robots.txt, terms and rate limits are respected.
- **Measured, not claimed.** Model cards, error figures and benchmarks are produced by scripts in this repository (`reports/`), with their conditions and limits stated.
- **Privacy.** Resumes are encrypted, readable only by their owner, deletable at any time, and never added to a search index.
- **The data is not in this repository.** The warehouse is built from datasets that carry their own licences, so they are not redistributed. `docs/getting-started.md` explains how the pipeline rebuilds everything from the registered sources.

## Quality at a glance

Measured on the author's laptop (one machine, API, database and load generator sharing 16 GB):

| Check | Result |
|---|---|
| Unit tests | 752 passing |
| Integration tests (real database) | 63 passing |
| Browser tests (Playwright, incl. axe accessibility) | 26 passing |
| Coverage of `apps` and `data_platform` (unit + integration) | 65% |
| Security scans | bandit (high severity) clean; npm audit 0; two pip advisories without a fixed version, reviewed in `docs/ops/security_review.md` |
| Job list filter latency | about 13 ms after indexing (416 ms before) |

Full details, including what is not covered: [`docs/ops/testing.md`](docs/ops/testing.md) and [`docs/ops/performance.md`](docs/ops/performance.md).

## Run it

```bash
python -m venv .venv && .venv/Scripts/pip install -e ".[dev,app]"   # Windows; use .venv/bin on Linux and macOS
cp .env.example .env                       # set the passwords and RESUME_KEY
docker compose --profile db up -d          # PostgreSQL + pgvector on 127.0.0.1:5433
python -m alembic upgrade head
python -m uvicorn apps.backend.app.main:app --port 8000
cd apps/frontend && npm install && npm run build && npm run start   # http://127.0.0.1:3000
```

The app needs a loaded warehouse to show data. The full pipeline (collection, loading, dbt, NLP, models, search index) is in [`docs/getting-started.md`](docs/getting-started.md). Containers for the API and web app: `docker compose --profile app up -d`.

## Repository map

| Path | What is there |
|---|---|
| `apps/backend` | FastAPI application: routers, security, metrics |
| `apps/frontend` | Next.js web application and design system |
| `data_platform` | Warehouse schema and migrations, dbt, Airflow DAGs, NLP, ML, RAG, agents, resume engine |
| `ingestion`, `configs` | Source registry with permission status, connectors, rate limits |
| `tests` | Unit, integration and end-to-end suites |
| `docs` | Architecture notes, model cards, security review, runbook, deployment plan |
| `reports` | Small, measured evaluation files (metrics only, no job rows) |
| `infrastructure` | Dockerfiles for the API and web app |

## Documentation

[Architecture](docs/architecture) (incl. the [skill and career graph](docs/architecture/08_graph.md)) · [Model cards](docs/model_cards) · [Security review](docs/ops/security_review.md) · [Runbook](docs/ops/runbook.md) · [Deployment plan](docs/ops/deployment.md) · [Monitoring](docs/ops/monitoring.md) · [Progress log](docs/PROGRESS.md)

## Known limits

Counts describe the advertisements collected, not the whole job market. Job field, level and work mode are read from titles by rules (about 89% right in a 150-title hand check). Skill reading is rule-based and strongest on English text; a French-aware reader exists and was tested on a sample labelled by the assistant (see its [model card](docs/model_cards/french_skill_reader.md)) but is not yet applied to the stored data. Only a few ads state their pay, so pay figures are examples, not going rates. No forecast is shown because the history held is too short to beat a naive guess; a Bayesian model was tried too and did not beat it either (its ranges are better calibrated, its point forecasts are not better).

## License

[MIT](LICENSE). Datasets used to build the warehouse keep their original licences.
