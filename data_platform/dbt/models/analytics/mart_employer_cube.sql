select employer_key, max(employer) as employer, country, job_field, state, count(*) as ads, count(*) filter (where has_pay) as ads_with_pay
from {{ ref('int_ad_features') }} group by employer_key, country, job_field, state
