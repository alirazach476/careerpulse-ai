{# DISCLOSED salaries only (never predicted), annualised, NOT currency-converted, so one row per
   currency. n_companies shows concentration: a few employers can dominate a group.
   sufficient_sample is a display guard (n >= 30 and >= 3 companies), not a statistical guarantee. #}
select s.salary_currency, coalesce(j.work_mode, 'all') as work_mode,
  count(*) as n_observations, count(distinct j.company_key) as n_companies,
  percentile_cont(0.25) within group (order by s.annual_midpoint) as p25_annual,
  percentile_cont(0.50) within group (order by s.annual_midpoint) as median_annual,
  percentile_cont(0.75) within group (order by s.annual_midpoint) as p75_annual,
  min(s.annual_midpoint) as min_annual, max(s.annual_midpoint) as max_annual,
  (count(*) >= 30 and count(distinct j.company_key) >= 3) as sufficient_sample,
  'disclosed' as salary_basis
from {{ ref('int_normalized_salaries') }} s
join {{ ref('int_deduplicated_jobs') }} j using (job_key)
where j.is_canonical
group by grouping sets ((s.salary_currency), (s.salary_currency, j.work_mode))
