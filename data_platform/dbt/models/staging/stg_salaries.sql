{# Only salaries DISCLOSED by the source. Nothing here is predicted. #}
select
  md5(o.source_id || '|' || o.external_id || '|' || o.run_id) as observation_id,
  j.job_key, o.source_id, o.run_id, o.collected_at,
  upper(o.salary_currency) as salary_currency, o.salary_period, o.salary_min, o.salary_max
from {{ source('raw', 'job_observations') }} o
join {{ ref('stg_jobs') }} j on j.source_id = o.source_id and j.external_id = o.external_id
where o.salary_min is not null or o.salary_max is not null
