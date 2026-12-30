{# An 'active' job must have been seen in the same run-day-or-later as the source's last complete run. #}
select job_key from {{ ref('int_job_lifecycle') }}
where status = 'active' and days_observed < 1
