{# Repeated ads found by the text and meaning stages, per country. kept = one ad of each group. family = the same post in other places. #}
select coalesce(a.country, 'Not stated') as country, count(*) as ads_checked, count(*) filter (where not u.is_kept) as repeated,
  count(*) filter (where u.group_size > 1) as in_repeat_groups, count(*) filter (where u.family_size > 1) as in_families
from {{ source('nlp', 'dup') }} u join {{ ref('int_ad_features') }} a using (ad_key) group by 1
