{# work_mode 'unknown' means the source did not state it - NOT on-site. #}
select source_id, work_mode, count(*) as jobs,
  round(count(*)::numeric / sum(count(*)) over (partition by source_id), 4) as share_of_source
from {{ ref('int_deduplicated_jobs') }} where is_canonical
group by 1, 2
