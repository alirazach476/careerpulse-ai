{# Skills written in the ad itself (AI suggestions left out). Skills seen in under 20 ads are left out. #}
with b as (
  select s.name as skill, s.skill_norm, b.ad_key from {{ source('wh', 'bridge_ad_skill') }} b
  join {{ source('wh', 'dim_skill') }} s using (skill_key) where b.origin = 'stated'
), f as (
  select skill, skill_norm in ('ai', 'artificial intelligence', 'recruitment', 'recruiting', 'talent acquisition') as often_boilerplate,
    country, job_field, state, count(*) as ads
  from b join {{ ref('int_ad_features') }} using (ad_key) group by 1, 2, 3, 4, 5
)
select * from (select f.*, sum(ads) over (partition by skill) as total from f) x where total >= 20
