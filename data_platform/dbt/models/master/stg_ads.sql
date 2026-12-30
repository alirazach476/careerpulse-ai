{{ config(materialized="view", schema="staging") }}
select f.ad_key, d.name as dataset, f.record_type, f.state, f.text_origin, f.employer_key, e.display_name as employer,
  c.name as country, t.code as employment_type, f.title, f.location_raw, f.posted_date, f.last_seen_date,
  f.pay_text, f.salary_min, f.salary_max, f.salary_currency, f.salary_period, f.job_url, f.source
from {{ source('wh', 'fact_job_ads') }} f
join {{ source('wh', 'dim_dataset') }} d using (dataset_key)
join {{ source('wh', 'dim_employer') }} e using (employer_key)
join {{ source('wh', 'dim_employment_type') }} t on t.type_key = f.employment_type_key
left join {{ source('wh', 'dim_country') }} c using (country_key)
