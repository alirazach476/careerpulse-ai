select sn.job_key from {{ ref('stg_job_snapshots') }} sn
join {{ ref('stg_jobs') }} j using (job_key)
where sn.snapshot_date < j.first_seen_at::date
