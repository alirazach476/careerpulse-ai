{# Stage-1 (exact) duplicate detection. Duplicate = identical content_hash (title+company+description)
   AND identical location. Location is part of the key on purpose: the same role advertised in several
   cities may be distinct vacancies and must not be merged. Fuzzy/semantic stages arrive in Phase 4.
   Canonical = earliest-created job_key in the group. #}
select n.*,
  min(job_key) over w as canonical_job_key,
  count(*) over w as duplicate_group_size,
  job_key = min(job_key) over w as is_canonical
from {{ ref('int_normalized_jobs') }} n
window w as (partition by content_hash, coalesce(location_raw, ''))
