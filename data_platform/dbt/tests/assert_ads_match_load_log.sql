{# What is in the table must equal what the latest load of each dataset says it stored. #}
with log as (select distinct on (dataset) dataset, rows_loaded from {{ source('raw', 'master_loads') }} order by dataset, load_id desc),
held as (select dataset, rows_total from {{ ref('mart_ads_by_dataset') }})
select * from log full join held using (dataset) where rows_loaded is distinct from rows_total
