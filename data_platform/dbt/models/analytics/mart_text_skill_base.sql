{# Ads whose own text was read, and how many of them yielded at least one skill: the base for "share of ads that ask for a skill". #}
select a.country, a.job_field, a.state, count(*) as ads_read, count(*) filter (where t.skills_conf > 0) as ads_with_skill
from {{ source('nlp', 'ad_text') }} t join {{ ref('int_ad_features') }} a using (ad_key)
group by 1, 2, 3
