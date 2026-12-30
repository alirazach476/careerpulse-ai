{# Every unique real ad is in the features table and in both cubes exactly once (a title without features would drop out here). #}
select 1 from (select (select count(*) from {{ ref('int_real_ads') }} where is_canonical) as a, (select count(*) from {{ ref('int_ad_features') }}) as b,
  (select sum(ads) from {{ ref('mart_ad_cube') }}) as c, (select sum(ads) from {{ ref('mart_employer_cube') }}) as d) x
where a <> b or a <> c or a <> d
