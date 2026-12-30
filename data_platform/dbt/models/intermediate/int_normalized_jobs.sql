select j.*, {{ normalize_title('j.title') }} as title_normalized,
       (j.work_mode = 'remote') as is_remote
from {{ ref('stg_jobs') }} j
