select sn.job_key, d.full_date as snapshot_date, sn.content_hash
from {{ source('wh', 'fact_job_daily_snapshots') }} sn
join {{ source('wh', 'dim_date') }} d using (date_key)
