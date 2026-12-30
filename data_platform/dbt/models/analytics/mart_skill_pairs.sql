{# Skills that appear together in the same ad. lift = how many times more often than if the two were unrelated. #}
with s as (
  select f.ad_key, f.job_field, d.name as skill from {{ source('wh', 'bridge_ad_skill') }} b join {{ source('wh', 'dim_skill') }} d using (skill_key)
  join {{ ref('int_ad_features') }} f using (ad_key)
  where b.origin = 'stated' and d.skill_norm not in ('ai', 'artificial intelligence', 'recruitment', 'recruiting', 'talent acquisition')
), n as (select job_field, count(distinct ad_key)::numeric as base from s group by 1),
c as (select job_field, skill, count(*) as ads from s group by 1, 2 having count(*) >= 200),
k as (select s.* from s join c using (job_field, skill)),
p as (select x.job_field, x.skill as skill_a, y.skill as skill_b, count(*) as together from k x join k y on x.ad_key = y.ad_key and x.skill < y.skill group by 1, 2, 3 having count(*) >= 100)
select p.job_field, skill_a, skill_b, together, a.ads as ads_a, b.ads as ads_b, n.base::int as base_ads, round(together * n.base / (a.ads::numeric * b.ads), 2) as lift
from p join n using (job_field) join c a on a.job_field = p.job_field and a.skill = skill_a join c b on b.job_field = p.job_field and b.skill = skill_b
