{# One row per source plus an '__all__' row. 'unique_jobs' counts exact-duplicate-free jobs.
   Counts describe ADVERTISEMENTS OBSERVED by our sources, not the labour market. #}
with per_source as (
  select source_id,
    count(*) as jobs_total,
    count(*) filter (where is_canonical) as unique_jobs,
    count(*) filter (where status = 'active') as jobs_active,
    count(distinct company_key) as companies,
    count(*) filter (where is_remote) as jobs_remote,
    count(*) filter (where work_mode <> 'unknown') as jobs_with_work_mode,
    count(*) filter (where salary_min is not null or salary_max is not null) as jobs_with_salary,
    min(first_seen_at) as first_observed_at, max(last_seen_at) as last_observed_at
  from {{ ref('int_deduplicated_jobs') }} group by 1),
overall as (
  select '__all__' as source_id,
    count(*), count(*) filter (where is_canonical),
    count(*) filter (where status = 'active' and is_canonical),
    count(distinct company_key), count(*) filter (where is_remote and is_canonical),
    count(*) filter (where work_mode <> 'unknown' and is_canonical),
    count(*) filter (where (salary_min is not null or salary_max is not null) and is_canonical),
    min(first_seen_at), max(last_seen_at)
  from {{ ref('int_deduplicated_jobs') }})
select *, round(jobs_with_salary::numeric / nullif(jobs_total, 0), 4) as salary_disclosure_rate
from (select * from per_source union all select * from overall) u
