# Warehouse and dbt design (Phase 2, part 1)

Flow: `silver Parquet + _state/*.json` -> `data_platform.warehouse.load` -> **raw** (append-only landing)
-> `merge.sql` (idempotent upserts) -> **wh** (star schema) -> **dbt** staging -> intermediate -> marts.

## ER diagram (implemented tables only)
```mermaid
erDiagram
  dim_source ||--o{ fact_job_postings : source_key
  dim_company ||--o{ fact_job_postings : company_key
  dim_location ||--o{ fact_job_postings : location_key
  dim_work_mode ||--o{ fact_job_postings : work_mode_key
  dim_employment_type ||--o{ fact_job_postings : employment_type_key
  dim_currency ||--o{ fact_job_postings : currency_code
  dim_date ||--o{ fact_job_postings : "posted/first_seen/last_seen"
  fact_job_postings ||--o{ fact_job_daily_snapshots : job_key
  dim_date ||--o{ fact_job_daily_snapshots : date_key
  dim_source ||--o{ fact_pipeline_runs : source_key
  dim_date ||--o{ fact_pipeline_runs : date_key
```
Raw layer: `raw.pipeline_runs (PK source_id, run_id)` <- `raw.job_observations`, `raw.job_seen` (composite FKs to the run).

## Grain of each fact
| Table | Grain |
|---|---|
| wh.fact_job_postings | one row per (source, external job id): current state (SCD1). History is in raw.job_observations. |
| wh.fact_job_daily_snapshots | one row per job per calendar day it was present in a run (first run of the day wins) |
| wh.fact_pipeline_runs | one row per ingestion run attempt, incl. failed |
| marts.fact_salary_observations (dbt, incremental) | one disclosed-salary observation per (job, run) |

## Not yet built (deliberately - no data to fill them)
dim_job_role, dim_education, dim_certification, dim_industry, dim_experience_level, other bridge_* tables,
fact_skill_demand, fact_company_hiring, fact_job_market_trends, fact_model_predictions, fact_data_quality_results (Phases 4-5/dbt results), user/resume tables (Phase 8).
`dim_location` holds `location_raw` only; country/city parsing is a separate, evaluated step.

## Key semantics (read before using the numbers)
- **Expiry:** a job is `expired` only if absent from the source's latest *success* run. `partial`/`failed` runs never expire anything. A run where every request failed is `failed`.
- **Dedup (stage 1, exact):** same content_hash AND same location. Same role in different cities is NOT merged.
- **Salaries:** only source-disclosed values. Annualised with fixed multipliers (hour 2080, day 260, week 52, month 12). **No currency conversion**, so marts are per currency. Salaries with no period are excluded, not guessed.
- **work_mode 'unknown'** = source did not say; it is not "on-site".
- Marts count advertisements observed by configured sources. They are not labour-market statistics.
- Posted dates outside dim_date (1990-2032) are stored as NULL.

## Commands
```
docker compose --profile db up -d                    # Postgres+pgvector on 127.0.0.1:5433
.venv\Scripts\python -m alembic upgrade head         # schema
.venv\Scripts\python -m data_platform.warehouse.load # raw + merge (idempotent)
cd data_platform\dbt; $env:POSTGRES_PASSWORD="..."; $env:DBT_PROFILES_DIR="."
..\..\.venv-dbt\Scripts\dbt build                    # models + 51 tests
..\..\.venv-dbt\Scripts\dbt source freshness
```
dbt note: installed version is 1.13.0-b1 (pip resolved a pre-release); pin in Phase 9 CI.

# Master job list (Phase 2, part 2)

Flow: country files in `reports/` -> `data_platform.master.silver` -> typed Parquet in `data/silver_master/<dataset>/`
-> `data_platform.master.load` -> `wh.fact_job_ads` -> dbt `models/master`.

```mermaid
erDiagram
  dim_dataset ||--o{ fact_job_ads : dataset_key
  dim_employer ||--o{ fact_job_ads : employer_key
  dim_country ||--o{ fact_job_ads : country_key
  dim_employment_type ||--o{ fact_job_ads : employment_type_key
  fact_job_ads ||--o| job_ad_texts : ad_key
  fact_job_ads ||--o{ bridge_ad_skill : ad_key
  dim_skill ||--o{ bridge_ad_skill : skill_key
```

| Layer | Holds |
|---|---|
| Bronze | files as collected (`data/bronze`, `data/reference`, country files) |
| Silver | typed rows, `rejected.parquet` with the reason, `manifest.json` with counts |
| Gold | warehouse tables and `marts.mart_ad*` |

**Why a separate fact table:** the live feeds have run history (first seen, expired). The master list does not, so mixing them would make expiry wrong. The two overlap in part: **never add their counts together.**

**Rules**
- `record_type` is `real`, `real_closed` or `ai_profile`. The database refuses an AI profile marked as open. AI profiles appear in one report only (`mart_ads_by_dataset`), in their own column.
- `text_origin = ai` on a real ad means that the job is real and its description was written by AI.
- Skill origin is `stated`, `ai` or `unknown`. Only `stated` can be read as demand, and not where `often_boilerplate` is true (words such as AI and Recruitment mostly come from standard paragraphs).
- Duplicates are exact only: same employer, title, place and link.
- Pay is as stated, per currency and period. No conversion or estimates.
- Datasets cover different years, so monthly counts show what was collected, not hiring trends.
- One dataset is one transaction. A failed load leaves the old rows. A dataset whose cleaned content did not change is skipped.

**Workflows (Airflow 2.10.5, `docker compose --profile db --profile airflow up -d`)**
- `live_feeds_daily` (03:00 UTC): one task per approved source, then load, then dbt. A failed feed does not stop the others but turns the run red.
- `master_list_weekly` (Sunday 05:00 UTC): clean, load, dbt.
- One container, LocalExecutor, two tasks at a time, 1.2 GB limit, because Docker has only 2 GB here. Airflow 2 was chosen over 3 because 3 needs more processes. Upgrade before any public deployment.
