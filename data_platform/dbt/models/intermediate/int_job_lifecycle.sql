with bounds as (select max(snapshot_date) as as_of_date from {{ ref('stg_job_snapshots') }}),
obs as (select job_key, count(*) as days_observed from {{ ref('stg_job_snapshots') }} group by 1)
select j.job_key, j.source_id, j.status, j.first_seen_at, j.last_seen_at, j.posted_date,
  o.days_observed, b.as_of_date,
  (b.as_of_date - j.first_seen_at::date) as days_since_first_seen,
  (b.as_of_date - j.posted_date) as posting_age_days
from {{ ref('stg_jobs') }} j
join obs o using (job_key) cross join bounds b
