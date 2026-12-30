{# One row per unique real ad with everything the dashboard filters on. Field and level come from title rules
   (data_platform/analytics/title_rules.py). Work mode is known only when the title or the place says it. #}
{{ config(materialized='table', schema='intermediate', indexes=[{'columns': ['ad_key'], 'unique': true}]) }}
with a as (
  select r.*, t.job_field, t.job_level, t.is_ai_title, t.says_remote, t.says_hybrid,
    btrim(regexp_replace(split_part(split_part(split_part(r.location_raw, ';', 1), ',', 1), '|', 1), '\s*\(.*?\)|\mremote\M|\mhybrid\M|^\W+|\W+$', '', 'gi')) as place
  from {{ ref('int_real_ads') }} r join {{ source('wh', 'title_features') }} t using (title) where r.is_canonical
)
select ad_key, employer_key, employer, dataset, coalesce(country, 'Not stated') as country, state, employment_type, job_field, job_level, is_ai_title,
  case when says_hybrid or location_raw ~* '\mhybrid\M' then 'Hybrid'
       when says_remote or location_raw ~* '\mremote\M' then 'Remote' else 'Not stated' end as work_mode,
  case when place is null or place = '' or lower(place) = lower(country) or length(place) > 40 or place ~ '\d' then null
       when lower(place) in ('bangalore', 'bengaluru') then 'Bengaluru'
       when lower(place) in ('new york', 'new york city', 'nyc') and country = 'United States' then 'New York'
       when lower(place) in ('roma', 'rome') then 'Rome' when lower(place) in ('milano', 'milan') then 'Milan'
       when lower(place) in ('munich', 'münchen') then 'Munich' when lower(place) in ('gurgaon', 'gurugram') then 'Gurugram'
       when lower(place) in ('us', 'usa', 'uk', 'united states', 'united kingdom', 'multiple locations', 'various locations', 'nationwide', 'anywhere', 'global', 'emea', 'apac', 'europe') then null
       -- states and regions are not cities
       when lower(place) in ('alabama', 'alaska', 'arizona', 'arkansas', 'california', 'colorado', 'connecticut', 'delaware', 'florida', 'georgia', 'hawaii', 'idaho', 'illinois', 'indiana', 'iowa', 'kansas', 'kentucky', 'louisiana', 'maine', 'maryland', 'massachusetts', 'michigan', 'minnesota', 'mississippi', 'missouri', 'montana', 'nebraska', 'nevada', 'new hampshire', 'new jersey', 'new mexico', 'north carolina', 'north dakota', 'ohio', 'oklahoma', 'oregon', 'pennsylvania', 'rhode island', 'south carolina', 'south dakota', 'tennessee', 'texas', 'utah', 'vermont', 'virginia', 'west virginia', 'wisconsin', 'wyoming', 'catalonia', 'catalunya', 'cataluña', 'andalusia', 'andalucia', 'andalucía', 'ontario', 'quebec', 'québec', 'british columbia', 'alberta', 'manitoba', 'saskatchewan', 'nova scotia', 'england', 'scotland', 'wales', 'northern ireland', 'punjab', 'sindh', 'balochistan', 'khyber pakhtunkhwa', 'kpk', 'ile-de-france', 'île-de-france', 'bavaria', 'bayern', 'karnataka', 'maharashtra', 'tamil nadu', 'telangana', 'haryana', 'new south wales', 'nsw', 'victoria', 'queensland', 'western australia', 'south australia', 'gauteng', 'limpopo', 'kwazulu-natal', 'western cape', 'eastern cape', 'mpumalanga', 'free state', 'north west', 'northern cape', 'home based', 'home', 'remote', 'hybrid', 'others', 'other') then null
       when place = upper(place) and length(place) > 3 then initcap(place) else place end as city,
  posted_date, date_trunc('month', posted_date)::date as posted_month, pay_text is not null or salary_min is not null or salary_max is not null as has_pay,
  salary_currency, salary_period, salary_min, salary_max
from a
