select
  f.job_key, s.source_id, f.external_id, f.company_key, c.company_name,
  l.location_raw, w.code as work_mode, e.code as employment_type,
  d.full_date as posted_date, f.first_seen_at, f.last_seen_at, f.expires_at,
  case when f.status = 'expired' or f.expires_at < now() then 'expired' else 'active' end as status,
  f.title, f.department, f.source_url, f.application_url, f.content_hash,
  coalesce(length(f.description_text), 0) as description_length,
  f.salary_min, f.salary_max, f.currency_code as salary_currency, f.salary_period
from {{ source('wh', 'fact_job_postings') }} f
join {{ ref('stg_sources') }} s using (source_key)
join {{ ref('stg_companies') }} c using (company_key)
join {{ source('wh', 'dim_work_mode') }} w using (work_mode_key)
join {{ source('wh', 'dim_employment_type') }} e on e.type_key = f.employment_type_key
left join {{ ref('stg_locations') }} l using (location_key)
left join {{ source('wh', 'dim_date') }} d on d.date_key = f.posted_date_key
