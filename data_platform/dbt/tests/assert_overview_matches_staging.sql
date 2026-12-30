select 1 from (
  select (select sum(jobs_total) from {{ ref('mart_market_overview') }} where source_id <> '__all__') as a,
         (select count(*) from {{ ref('stg_jobs') }}) as b) x
where a <> b
