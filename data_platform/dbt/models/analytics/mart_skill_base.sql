{# How many ads have at least one skill in their own text: the base for "share of ads that ask for a skill". #}
select country, job_field, state, count(*) as ads from {{ ref('int_ad_features') }} f
where exists (select 1 from {{ source('wh', 'bridge_ad_skill') }} b where b.ad_key = f.ad_key and b.origin = 'stated')
group by 1, 2, 3
