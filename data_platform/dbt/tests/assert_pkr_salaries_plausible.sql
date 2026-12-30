{{ config(severity='warn') }}
{# WARN (not fail): source-disclosed PKR salary ranges that look like placeholders/typos
   (e.g. 'PKR 1 - 9,999,999'). They are kept as disclosed but flagged for review. #}
select job_key, salary_min, salary_max
from {{ ref('stg_jobs') }}
where salary_currency = 'PKR' and (salary_min < 5000 or salary_max >= 5000000 or salary_max > salary_min * 20)
