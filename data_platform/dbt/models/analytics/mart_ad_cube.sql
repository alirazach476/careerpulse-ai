{# Counts of unique real ads for every combination the dashboard can filter on. #}
select country, job_field, job_level, work_mode, state, posted_month, is_ai_title, count(*) as ads, count(*) filter (where has_pay) as ads_with_pay
from {{ ref('int_ad_features') }} group by 1, 2, 3, 4, 5, 6, 7
