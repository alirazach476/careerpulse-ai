{# How complete each dataset is: share of real ads that have each field. #}
select a.dataset, count(*) as real_rows,
  round(avg((a.country is not null)::int), 4) as has_country,
  round(avg((a.location_raw is not null)::int), 4) as has_place,
  round(avg((a.posted_date is not null)::int), 4) as has_posted_date,
  round(avg((a.employment_type <> 'unknown')::int), 4) as has_employment_type,
  round(avg((coalesce(a.salary_min, a.salary_max) is not null)::int), 4) as has_pay,
  round(avg((a.job_url is not null)::int), 4) as has_link,
  round(avg((a.text_origin = 'employer')::int), 4) as text_from_ad,
  round(avg((not a.is_canonical)::int), 4) as duplicate_share
from {{ ref('int_real_ads') }} a group by 1
