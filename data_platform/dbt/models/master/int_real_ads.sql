{# Every real advertisement (AI-written profiles are left out here, so no model below can count them).
   Exact duplicates only: same employer, title, place AND link. The same role in two towns, or the same title under
   two links, may be two vacancies and stays separate. Canonical = the first one loaded. #}
{{ config(materialized='table', schema='intermediate', indexes=[{'columns': ['ad_key'], 'unique': true}]) }}
select a.*,
  min(ad_key) over w as canonical_ad_key,
  ad_key = min(ad_key) over w as is_canonical
from {{ ref('stg_ads') }} a
where record_type <> 'ai_profile'
window w as (partition by employer_key, lower(title), coalesce(country, ''), lower(coalesce(location_raw, '')), coalesce(job_url, 'ad:' || ad_key))
