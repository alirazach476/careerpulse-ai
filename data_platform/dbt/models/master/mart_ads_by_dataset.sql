{# The only model that shows AI-written profiles: always in their own column, never added to real ads. #}
with r as (
  select dataset, count(*) as real_rows, count(*) filter (where is_canonical) as real_ads_unique,
    count(distinct employer_key) as real_employers
  from {{ ref('int_real_ads') }} group by 1
), a as (
  select dataset, count(*) as rows_total, count(*) filter (where record_type = 'ai_profile') as ai_profiles,
    count(*) filter (where record_type <> 'ai_profile' and text_origin = 'ai') as real_ads_with_ai_text
  from {{ ref('stg_ads') }} group by 1
)
select a.dataset, a.rows_total, a.ai_profiles, coalesce(r.real_rows, 0) as real_rows,
  coalesce(r.real_ads_unique, 0) as real_ads_unique, coalesce(r.real_employers, 0) as real_employers, a.real_ads_with_ai_text
from a left join r using (dataset)
