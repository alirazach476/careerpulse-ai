{# Skills of real ads. ads_stated = the word is in the ad's own text or skill list; ads_ai = suggested by AI from the title.
   Only ads_stated can be read as demand, and not where often_boilerplate is true: those words mostly come from standard
   paragraphs ("we do not use AI in hiring", "adjustments in the recruitment process"), seen in samples on 2026-12-27.
   Telling the two uses apart needs the text analysis of Phase 4. #}
select s.skill_key, s.name as skill, coalesce(a.country, 'not stated') as country,
  s.skill_norm in ('ai', 'artificial intelligence', 'recruitment', 'recruiting', 'talent acquisition') as often_boilerplate,
  count(*) filter (where b.origin = 'stated') as ads_stated,
  count(*) filter (where b.origin = 'ai') as ads_ai,
  count(*) filter (where b.origin = 'unknown') as ads_origin_unknown
from {{ source('wh', 'bridge_ad_skill') }} b
join {{ ref('int_real_ads') }} a on a.ad_key = b.ad_key and a.is_canonical
join {{ source('wh', 'dim_skill') }} s using (skill_key)
group by 1, 2, 3, 4
