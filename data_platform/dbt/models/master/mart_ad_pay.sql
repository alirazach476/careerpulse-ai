{# Pay as stated in the ads, per currency and period. No conversion, no estimates. #}
select coalesce(country, 'not stated') as country, salary_currency, salary_period, count(*) as ads,
  percentile_cont(0.25) within group (order by coalesce(salary_min, salary_max)) as low_quarter,
  percentile_cont(0.5) within group (order by (coalesce(salary_min, salary_max) + coalesce(salary_max, salary_min)) / 2) as median_pay,
  percentile_cont(0.75) within group (order by coalesce(salary_max, salary_min)) as high_quarter
from {{ ref('int_real_ads') }}
where is_canonical and coalesce(salary_min, salary_max) is not null and salary_currency is not null and salary_period is not null
group by 1, 2, 3
