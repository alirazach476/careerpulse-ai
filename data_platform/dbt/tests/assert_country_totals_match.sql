{# Country totals must add up to the unique real ads, so nothing is lost or counted twice. #}
select 1 from (select (select sum(real_ads) from {{ ref('mart_ads_by_country') }}) as a,
  (select sum(real_ads_unique) from {{ ref('mart_ads_by_dataset') }}) as b,
  (select count(*) from {{ ref('int_real_ads') }} where is_canonical) as c) x
where a <> b or b <> c
