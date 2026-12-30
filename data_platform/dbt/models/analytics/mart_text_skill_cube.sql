{# Skills read from the ad's own text (employer-written only). Only skills found with confidence 0.6 or more, outside company introductions.
   Skills in fewer than 20 ads are left out. level: required, preferred or mentioned. #}
with f as (
  select k.name as skill, k.category, k.often_boilerplate, s.level, a.country, a.job_field, a.state, count(*) as ads
  from {{ source('nlp', 'ad_skill') }} s join {{ source('nlp', 'skill') }} k using (skill_id)
  join {{ ref('int_ad_features') }} a using (ad_key)
  where s.confidence >= 0.6 group by 1, 2, 3, 4, 5, 6, 7
)
select * from (select f.*, sum(ads) over (partition by skill) as total from f) x where total >= 20
