{# One row per real ad with usable stated pay (currency and period known), made yearly with fixed factors (2,080 hours, 260 days,
   52 weeks, 12 months). No currency conversion. Left out: ranges whose top is over 20 times the bottom, and pay over 20 times above or
   below the middle of its own currency, because those are typing errors in the ad (counted in is_plausible = false). #}
with p as (
  select ad_key, employer_key, employer, country, city, state, job_field, job_level, work_mode, is_ai_title, salary_currency as currency, salary_period,
    coalesce(salary_min, salary_max) * {{ annualization_factor('salary_period') }} as low,
    coalesce(salary_max, salary_min) * {{ annualization_factor('salary_period') }} as high
  from {{ ref('int_ad_features') }}
  where coalesce(salary_min, salary_max) > 0 and salary_currency is not null and salary_period is not null
), m as (select currency, percentile_cont(0.5) within group (order by (low + high) / 2) as middle from p group by 1)
select p.*, (low + high) / 2 as yearly, high <= low * 20 and (low + high) / 2 between middle / 20 and middle * 20 as is_plausible
from p join m using (currency)
