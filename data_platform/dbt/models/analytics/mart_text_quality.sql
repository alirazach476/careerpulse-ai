{# What the text reading found, per dataset. Shares are of the ads whose text was read. #}
select d.name as dataset, count(*) as ads_read,
  avg((t.language = 'en')::int)::float8 as share_english, avg((t.language = 'und')::int)::float8 as share_language_unknown,
  avg(t.has_requirements::int)::float8 as share_with_requirements_section, avg(t.standard_share)::float8 as avg_standard_text,
  avg(t.skills_conf)::float8 as avg_skills_per_ad, avg((t.skills_conf = 0)::int)::float8 as share_without_skills
from {{ source('nlp', 'ad_text') }} t join {{ source('wh', 'fact_job_ads') }} f using (ad_key) join {{ source('wh', 'dim_dataset') }} d using (dataset_key)
group by 1
