select company_key, company_name,
  count(*) as jobs_total,
  count(*) filter (where status = 'active') as jobs_active,
  count(*) filter (where is_remote) as jobs_remote,
  count(distinct source_id) as sources,
  count(*) filter (where salary_min is not null or salary_max is not null) as jobs_with_salary,
  min(first_seen_at) as first_seen_at, max(last_seen_at) as last_seen_at
from {{ ref('int_deduplicated_jobs') }}
where is_canonical
group by 1, 2
