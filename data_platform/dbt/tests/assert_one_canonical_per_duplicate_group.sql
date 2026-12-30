select canonical_job_key from {{ ref('int_deduplicated_jobs') }}
group by 1 having count(*) filter (where is_canonical) <> 1
