{# Grain: one disclosed-salary observation = (job, ingestion run). Incremental. #}
{{ config(materialized='incremental', unique_key='observation_id') }}
select observation_id, job_key, source_id, run_id, collected_at, salary_currency, salary_period,
  salary_min, salary_max, annual_min, annual_max, annual_midpoint, 'disclosed' as salary_basis
from {{ ref('int_normalized_salaries') }}
{% if is_incremental() %}where collected_at > (select max(collected_at) from {{ this }}){% endif %}
