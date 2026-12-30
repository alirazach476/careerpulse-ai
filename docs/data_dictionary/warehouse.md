# Data dictionary (warehouse v1)
Nullable = source may not provide it; NULL always means unknown, never zero/false.

## wh.fact_job_postings
| Column | Meaning |
|---|---|
| job_key | surrogate key |
| source_key, external_id | natural key (unique together); external_id is `<board>:<id>` for board APIs |
| company_key | FK dim_company (normalised via public.normalize_company; original spelling in display_name) |
| location_key | FK dim_location; NULL when source gave no location |
| work_mode_key | remote/hybrid/onsite/unknown - only what the source states (Remotive/Jobicy are remote feeds) |
| employment_type_key | regex mapping of source text; `other` if unrecognised, `unknown` if absent |
| posted_date_key | source-stated posting date; NULL if absent/outside dim_date |
| first_seen_at / last_seen_at | first/last run (success or partial) in which the job appeared |
| status | active / expired (see semantics) |
| salary_min/max, salary_period, currency_code | DISCLOSED salary only; structured sources only (Lever, Ashby) |
| content_hash | sha256 of title+company+description text; change detection and exact dedup |
| search_tsv | generated English tsvector over title+description (GIN indexed) |

## raw.job_observations - one row per observed job version per run; all NormalizedJob fields + provenance (run_id, parser_version, collected_at, attribution).
## raw.job_seen - presence of every job in every run. Basis for snapshots and expiry.
## raw.pipeline_runs - run audit trail (status, counts, partial_errors, error).
## marts.*
- mart_market_overview: per source and `__all__`; jobs_total (incl. duplicates), unique_jobs (after exact dedup), disclosure rate.
- mart_salary_intelligence: disclosed annualised midpoint percentiles per currency (+ work_mode). `sufficient_sample` = n>=30 and >=3 companies. Currently false everywhere.
- mart_company_intelligence, mart_remote_jobs, fact_salary_observations: see dbt docs (`dbt docs generate`).
